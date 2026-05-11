"""Strawman G1+G2+G3+G5 pipeline for the B110 → GPUDrive Gangnam build.

This module implements the full per-SEC and merged pipeline as direct python so
the orchestrator (this Claude session) can stay deterministic and recover from
crashes. The agent personas (G1=hdmap-extractor, G2=scene-builder, G3=sim-runner,
G5=cosmos-hdmap-exporter) map to subcommands of this script.

Borrowed (verbatim or adapted) from /tmp/av-simulator/ (see logs/av_simulator_index.md):
  - core/coord_service.py:32-68 — pyproj transformer setup + bbox conversions
  - data/hdmap_loader.py:127-242 — NGII-style B110 layer name mapping + Z handling
  - data/trajectory_loader.py:14-22 — _calc_dist
  - export/cosmos_v3.py:14-235 — Cosmos Transfer v3 color scheme + projection
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import sys
import time
import traceback
from pathlib import Path

import numpy as np

# Suppress noisy pandas warnings about numexpr/bottleneck on this old env.
import warnings
warnings.filterwarnings("ignore")
os.environ.setdefault("CPL_LOG", "/dev/null")
os.environ.setdefault("CPL_DEBUG", "OFF")

ROOT = Path("/home/youngjae/gpudrive")
SOURCE_ROOT = Path("/home/youngjae/Downloads/(B110)정밀도로지도_서울특별시_강남구 (4)")
RAW_DIR = ROOT / "data/raw"
PROC_DIR = ROOT / "data/processed/b110"
SMART_DIR = ROOT / "data/processed/smart"
COSMOS_DIR = ROOT / "data/processed/cosmos"
LOGS_DIR = ROOT / "logs"


# ── coordinate service (av-simulator/core/coord_service.py:23-68) ────────────


class CoordService:
    """Local ENU frame anchored at WGS84 (lon0, lat0). EPSG:5179 metric.

    Adapted from /tmp/av-simulator/core/coord_service.py:23-68. We only need
    forward and inverse projection for shapefile coordinates and GNSS samples.
    Z is taken straight from H-Ell since B110 ships ellipsoid heights matching
    the GNSS source.
    """

    def __init__(self, lon0: float, lat0: float):
        from pyproj import Transformer
        self.lon0 = lon0
        self.lat0 = lat0
        self._fwd = Transformer.from_crs("EPSG:4326", "EPSG:5179", always_xy=True)
        self._inv = Transformer.from_crs("EPSG:5179", "EPSG:4326", always_xy=True)
        self._fwd_utm = Transformer.from_crs("EPSG:32652", "EPSG:5179", always_xy=True)
        self.e0, self.n0 = self._fwd.transform(lon0, lat0)

    def wgs84_to_local(self, lon: float, lat: float) -> tuple[float, float]:
        e, n = self._fwd.transform(lon, lat)
        return e - self.e0, n - self.n0

    def utm52n_to_local(self, x: float, y: float) -> tuple[float, float]:
        e, n = self._fwd_utm.transform(x, y)
        return e - self.e0, n - self.n0

    def local_to_wgs84(self, lx: float, ly: float) -> tuple[float, float]:
        return self._inv.transform(self.e0 + lx, self.n0 + ly)


# ── helpers ──────────────────────────────────────────────────────────────────


def _calc_dist(pts):
    """Total path length in xy. Borrowed from av-simulator/data/trajectory_loader.py:14-22."""
    d = 0.0
    arr = np.asarray(pts, dtype=float)
    if len(arr) < 2:
        return 0.0
    diffs = np.diff(arr[:, :2], axis=0)
    return float(np.sqrt((diffs ** 2).sum(axis=1)).sum())


def _dms_to_deg(s: str) -> float:
    parts = s.split()
    if len(parts) == 3:
        d, m, sec = parts
        sign = -1.0 if d.startswith("-") else 1.0
        d = abs(int(d))
        return sign * (d + int(m) / 60.0 + float(sec) / 3600.0)
    return float(s)


def _norm_pt(p, z=0.0):
    return [round(float(p[0]), 4), round(float(p[1]), 4),
            round(float(p[2] if len(p) > 2 else z), 3)]


def _project_geom(geom, coord: CoordService, drop_z=True):
    """LineString/Polygon/MultiLine → list[list[x,y,z]] in local frame."""
    if geom is None or geom.is_empty:
        return []
    out = []
    if geom.geom_type == "LineString":
        for c in geom.coords:
            x, y = coord.utm52n_to_local(c[0], c[1])
            z = float(c[2]) if (len(c) >= 3 and not drop_z) else 0.0
            out.append([x, y, z])
    elif geom.geom_type == "MultiLineString":
        # Concatenate disjoint substrings; downstream samplers tolerate it.
        for ls in geom.geoms:
            for c in ls.coords:
                x, y = coord.utm52n_to_local(c[0], c[1])
                z = float(c[2]) if (len(c) >= 3 and not drop_z) else 0.0
                out.append([x, y, z])
    elif geom.geom_type == "Polygon":
        for c in geom.exterior.coords:
            x, y = coord.utm52n_to_local(c[0], c[1])
            z = float(c[2]) if (len(c) >= 3 and not drop_z) else 0.0
            out.append([x, y, z])
    elif geom.geom_type == "MultiPolygon":
        for poly in geom.geoms:
            for c in poly.exterior.coords:
                x, y = coord.utm52n_to_local(c[0], c[1])
                z = float(c[2]) if (len(c) >= 3 and not drop_z) else 0.0
                out.append([x, y, z])
    elif geom.geom_type == "Point":
        c = geom.coords[0]
        x, y = coord.utm52n_to_local(c[0], c[1])
        z = float(c[2]) if (len(c) >= 3 and not drop_z) else 0.0
        out.append([x, y, z])
    return out


def _resample(pts, step=0.5):
    """Resample a polyline at fixed step length. Returns (N,3)."""
    arr = np.asarray(pts, dtype=float)
    if len(arr) < 2:
        return arr
    seg = np.diff(arr[:, :2], axis=0)
    seg_len = np.sqrt((seg ** 2).sum(axis=1))
    cum = np.concatenate([[0.0], np.cumsum(seg_len)])
    total = float(cum[-1])
    if total < step:
        return arr
    targets = np.arange(0.0, total, step)
    out = np.empty((len(targets), 3))
    for i, t in enumerate(targets):
        idx = np.searchsorted(cum, t, side="right") - 1
        idx = max(0, min(idx, len(arr) - 2))
        local = (t - cum[idx]) / max(seg_len[idx], 1e-9)
        out[i, :2] = arr[idx, :2] + local * (arr[idx + 1, :2] - arr[idx, :2])
        if arr.shape[1] > 2:
            out[i, 2] = arr[idx, 2] + local * (arr[idx + 1, 2] - arr[idx, 2])
        else:
            out[i, 2] = 0.0
    return out


def _section_dir(sec_id: str) -> Path:
    """Resolve SECxxx prefix to its full source directory."""
    matches = sorted(SOURCE_ROOT.glob(f"{sec_id}_*"))
    if not matches:
        raise FileNotFoundError(f"no source dir for {sec_id} under {SOURCE_ROOT}")
    return matches[0]


def _all_sections() -> list[str]:
    return sorted({p.name.split("_")[0] for p in SOURCE_ROOT.glob("SEC*")})


# ── G1: extract ──────────────────────────────────────────────────────────────


def cmd_extract(sec_id: str, lon0: float, lat0: float, force: bool = False) -> dict:
    import geopandas as gpd
    src = _section_dir(sec_id)
    out_dir = RAW_DIR / sec_id
    out_dir.mkdir(parents=True, exist_ok=True)

    aoi_path = out_dir / "aoi.json"
    if aoi_path.exists() and not force:
        try:
            cached = json.loads(aoi_path.read_text())
            if cached.get("lon0") == lon0 and cached.get("lat0") == lat0:
                return {"status": "cache_hit", "section": sec_id}
        except Exception:
            pass

    coord = CoordService(lon0, lat0)
    hdmap_dir = src / "HDMap_UTM52N_타원체고"
    if not hdmap_dir.exists():
        raise FileNotFoundError(f"HDMap dir missing for {sec_id}")

    counts: dict[str, int] = {}
    bbox_xy = [float("inf"), float("inf"), float("-inf"), float("-inf")]
    road_bbox_xy = [float("inf"), float("inf"), float("-inf"), float("-inf")]
    layer_files = {
        "lanes":         ("A2_LINK.shp",                     ["ID", "LinkType", "RoadType", "LaneNo", "L_LinkID", "R_LinkID", "ToNodeID", "FromNodeID"]),
        "road_edges":    ("C3_VEHICLEPROTECTIONSAFETY.shp",  ["ID", "Type"]),
        "lane_marks":    ("B2_SURFACELINEMARK.shp",          ["ID", "Type", "Kind", "L_linkID", "R_linkID"]),
        "surface_marks": ("B3_SURFACEMARK.shp",              ["ID", "Type", "Kind", "LinkID"]),
        "traffic_lights":("C1_TRAFFICLIGHT.shp",             ["ID", "Type", "LinkID", "Ref_Lane"]),
        "nodes":         ("A1_NODE.shp",                     ["ID", "NodeType", "ITSNodeID"]),
        "driveways":     ("A3_DRIVEWAYSECTION.shp",          ["ID", "Kind", "RoadType"]),
        "subsidiary":    ("A4_SUBSIDIARYSECTION.shp",        ["ID", "SubType", "Name"]),
        "safetysigns":   ("B1_SAFETYSIGN.shp",               ["ID", "Type", "LinkID"]),
    }
    for name, (fname, props) in layer_files.items():
        shp = hdmap_dir / fname
        feats = []
        if shp.exists():
            try:
                gdf = gpd.read_file(shp)
            except Exception as e:
                gdf = None
                err = str(e)
            else:
                err = None
            if gdf is not None and len(gdf):
                for _, row in gdf.iterrows():
                    coords = _project_geom(row.geometry, coord, drop_z=False)
                    if not coords:
                        continue
                    arr = np.asarray(coords)
                    bbox_xy[0] = min(bbox_xy[0], float(arr[:, 0].min()))
                    bbox_xy[1] = min(bbox_xy[1], float(arr[:, 1].min()))
                    bbox_xy[2] = max(bbox_xy[2], float(arr[:, 0].max()))
                    bbox_xy[3] = max(bbox_xy[3], float(arr[:, 1].max()))
                    if name == "lanes":
                        road_bbox_xy[0] = min(road_bbox_xy[0], float(arr[:, 0].min()))
                        road_bbox_xy[1] = min(road_bbox_xy[1], float(arr[:, 1].min()))
                        road_bbox_xy[2] = max(road_bbox_xy[2], float(arr[:, 0].max()))
                        road_bbox_xy[3] = max(road_bbox_xy[3], float(arr[:, 1].max()))
                    p = {k: (str(row[k]) if k in row.index and row[k] is not None else None) for k in props}
                    feats.append({
                        "type": "Feature",
                        "properties": p,
                        "geometry": {"type": "LineString" if len(coords) > 1 else "Point",
                                     "coordinates": [_norm_pt(c) for c in coords]},
                    })
        # Always write — even empty — to keep downstream stable.
        (out_dir / f"{name}.geojson").write_text(json.dumps({
            "type": "FeatureCollection",
            "name": name,
            "crs_source": "EPSG:32652",
            "features": feats,
        }))
        counts[name] = len(feats)

    # Trajectory: GNSS-INS .ie.txt → 10 Hz local frame.
    # Clip to road bbox + 200 m margin so multi-section .ie.txt files don't
    # leak SEC001 trajectory into SEC003 etc.
    if all(math.isfinite(b) for b in road_bbox_xy):
        margin = 200.0
        clip_bbox = (road_bbox_xy[0] - margin, road_bbox_xy[1] - margin,
                     road_bbox_xy[2] + margin, road_bbox_xy[3] + margin)
    else:
        clip_bbox = None
    traj_pts = _load_trajectory(src, coord, clip_bbox)
    counts["trajectory"] = len(traj_pts)

    if traj_pts:
        traj_arr = np.array([[p["x"], p["y"]] for p in traj_pts])
        bbox_xy[0] = min(bbox_xy[0], float(traj_arr[:, 0].min()))
        bbox_xy[1] = min(bbox_xy[1], float(traj_arr[:, 1].min()))
        bbox_xy[2] = max(bbox_xy[2], float(traj_arr[:, 0].max()))
        bbox_xy[3] = max(bbox_xy[3], float(traj_arr[:, 1].max()))

    # bbox sanity (no features at all → place a 1x1 m placeholder)
    if not all(math.isfinite(b) for b in bbox_xy):
        bbox_xy = [-1.0, -1.0, 1.0, 1.0]

    (out_dir / "trajectory.geojson").write_text(json.dumps({
        "type": "FeatureCollection",
        "name": "trajectory",
        "features": [{
            "type": "Feature",
            "properties": {"hz": 10, "n": len(traj_pts)},
            "geometry": {"type": "LineString",
                         "coordinates": [[round(p["x"], 3), round(p["y"], 3), round(p.get("z", 0.0), 2)] for p in traj_pts]},
        }],
        "samples": traj_pts,  # full per-point detail (heading, speed)
    }))

    aoi_path.write_text(json.dumps({
        "section": sec_id,
        "lon0": lon0,
        "lat0": lat0,
        "bbox_xy": [round(b, 2) for b in bbox_xy],
        "road_bbox_xy": [round(b, 2) for b in road_bbox_xy] if all(math.isfinite(b) for b in road_bbox_xy) else None,
        "crs_source": "EPSG:32652 (UTM52N) per HDMap_UTM52N_타원체고",
        "counts": counts,
        "extracted_at": int(time.time()),
    }, indent=2))

    # extract_report.md
    rep = [
        f"# Extract report — {sec_id}",
        "",
        f"Source: {src}",
        f"Origin (shared): lon={lon0:.6f} lat={lat0:.6f}",
        f"Local bbox (m): {bbox_xy}",
        "",
        "## Counts",
    ]
    for k, v in counts.items():
        rep.append(f"- {k}: {v}")
    rep.append("")
    rep.append("## Borrowed code")
    rep.append("- /tmp/av-simulator/core/coord_service.py:32-68 — projection setup")
    rep.append("- /tmp/av-simulator/data/hdmap_loader.py:127-242 — B110 layer name mapping")
    rep.append("- /tmp/av-simulator/data/trajectory_loader.py:14-22 — _calc_dist")
    (out_dir / "extract_report.md").write_text("\n".join(rep))

    return {"status": "ok", "section": sec_id, "counts": counts, "bbox_xy": bbox_xy}


def _load_trajectory(src_dir: Path, coord: CoordService,
                     clip_bbox: tuple | None = None) -> list[dict]:
    """Stream GNSS-INS .ie.txt → in-bbox samples resampled to 10 Hz.

    For B110, a single .ie.txt typically spans multiple SECs (the project
    description names "SEC001,002,003,004"). We pre-clip to the section's
    road bbox so each section gets only its own samples.
    """
    gnss_dir = src_dir / "GNSS-INS"
    if not gnss_dir.exists():
        return []
    txts = sorted(gnss_dir.glob("*.ie.txt"))
    if not txts:
        return []
    pts = []
    for txt in txts:
        in_data = False
        with txt.open() as f:
            for line in f:
                if not in_data:
                    if line.lstrip().startswith("(sec)"):
                        in_data = True
                    continue
                parts = line.split()
                if len(parts) < 11:
                    continue
                try:
                    gpst = float(parts[0])
                    lon = _dms_to_deg(" ".join(parts[1:4]))
                    lat = _dms_to_deg(" ".join(parts[4:7]))
                    z = float(parts[7])
                    heading_deg = float(parts[10])
                except (ValueError, IndexError):
                    continue
                x, y = coord.wgs84_to_local(lon, lat)
                if clip_bbox is not None:
                    if not (clip_bbox[0] <= x <= clip_bbox[2] and clip_bbox[1] <= y <= clip_bbox[3]):
                        continue
                pts.append({"t": gpst, "x": x, "y": y, "z": z,
                            "lon": lon, "lat": lat, "heading_deg": heading_deg})
    if not pts:
        return []
    # Sort by GPS time and pick the longest contiguous run (gap > 1 s splits).
    pts.sort(key=lambda p: p["t"])
    runs, cur = [], [pts[0]]
    for p in pts[1:]:
        if p["t"] - cur[-1]["t"] > 1.0:
            runs.append(cur)
            cur = [p]
        else:
            cur.append(p)
    runs.append(cur)
    runs.sort(key=len, reverse=True)
    pts = runs[0]
    # Resample to 10 Hz (source is 100 Hz).
    t0 = pts[0]["t"]
    sampled, last_t = [], -1.0
    for p in pts:
        rt = p["t"] - t0
        if rt - last_t >= 0.0999:
            sampled.append(p)
            last_t = rt
    return sampled


# ── G2: scene ────────────────────────────────────────────────────────────────


def _yaw_from_heading_deg(h_deg):
    """Inertial Explorer heading: 0=North, clockwise. Convert to math yaw (0=East, CCW)."""
    return math.radians(90.0 - h_deg)


# MapElementIds enum (from data_utils/datatypes.py:5-34) — vendored verbatim
MAP_ELEMENT_IDS = {
    "LANE_UNDEFINED": 0, "LANE_FREEWAY": 1, "LANE_SURFACE_STREET": 2, "LANE_BIKE_LANE": 3,
    "ROAD_LINE_UNKNOWN": 5, "ROAD_LINE_BROKEN_SINGLE_WHITE": 6, "ROAD_LINE_SOLID_SINGLE_WHITE": 7,
    "ROAD_LINE_SOLID_DOUBLE_WHITE": 8, "ROAD_LINE_BROKEN_SINGLE_YELLOW": 9,
    "ROAD_LINE_BROKEN_DOUBLE_YELLOW": 10, "ROAD_LINE_SOLID_SINGLE_YELLOW": 11,
    "ROAD_LINE_SOLID_DOUBLE_YELLOW": 12, "ROAD_LINE_PASSING_DOUBLE_YELLOW": 13,
    "ROAD_EDGE_UNKNOWN": 14, "ROAD_EDGE_BOUNDARY": 15, "ROAD_EDGE_MEDIAN": 16,
    "STOP_SIGN": 17, "CROSSWALK": 18, "SPEED_BUMP": 19, "DRIVEWAY": 20,
}


def _xyz_dict(p):
    return {"x": round(float(p[0]), 4), "y": round(float(p[1]), 4),
            "z": round(float(p[2] if len(p) > 2 else 0.0), 3)}


def cmd_scene(sec_id: str, force: bool = False) -> dict:
    """Build a GPUDrive-compatible scene JSON.

    Schema source: /home/youngjae/gpudrive/data_utils/process_waymo_files.py:113-227,
    /home/youngjae/gpudrive/data_utils/datatypes.py:5-34, and the reference
    /home/youngjae/gpudrive/data/processed/examples/tfrecord-00000-of-01000_4.json.

    Output filename uses the `tfrecord_` prefix so gpudrive.env.dataset.SceneDataLoader
    picks it up (dataset.py:13 `file_prefix='tfrecord'`).
    """
    in_dir = RAW_DIR / sec_id
    aoi_path = in_dir / "aoi.json"
    if not aoi_path.exists():
        raise FileNotFoundError(f"run extract first for {sec_id}")
    out = PROC_DIR / f"tfrecord_{sec_id}.json"
    if out.exists() and not force:
        try:
            doc = json.loads(out.read_text())
            if doc.get("scenario_id") == sec_id:
                return {"status": "cache_hit", "section": sec_id, "out": str(out),
                        "roads": len(doc.get("roads", [])), "objs": len(doc.get("objects", []))}
        except Exception:
            pass

    aoi = json.loads(aoi_path.read_text())
    roads = []
    next_id = [1]

    def _push_line(coords, gpudrive_type, map_id):
        if len(coords) < 2:
            return
        arr = np.asarray(coords, dtype=float)
        if arr.shape[1] < 3:
            arr = np.hstack([arr, np.zeros((len(arr), 1))])
        sampled = _resample(arr, step=0.5)
        roads.append({
            "geometry": [_xyz_dict(p) for p in sampled],
            "type": gpudrive_type,
            "map_element_id": int(map_id),
            "id": next_id[0],
        })
        next_id[0] += 1

    def _push_polygon(coords, gpudrive_type, map_id):
        if len(coords) < 3:
            return
        arr = np.asarray(coords, dtype=float)
        if arr.shape[1] < 3:
            arr = np.hstack([arr, np.zeros((len(arr), 1))])
        roads.append({
            "geometry": [_xyz_dict(p) for p in arr],
            "type": gpudrive_type,
            "map_element_id": int(map_id),
            "id": next_id[0],
        })
        next_id[0] += 1

    def _push_point(c, gpudrive_type, map_id):
        roads.append({
            "geometry": [_xyz_dict(c)],
            "type": gpudrive_type,
            "map_element_id": int(map_id),
            "id": next_id[0],
        })
        next_id[0] += 1

    # A2_LINK → "lane" (LANE_SURFACE_STREET=2 by default; freeway tagging skipped for now)
    lanes_doc = json.loads((in_dir / "lanes.geojson").read_text())
    for f in lanes_doc.get("features", []):
        if f["geometry"]["type"] != "LineString":
            continue
        rt_attr = (f["properties"].get("RoadType") or "").strip()
        # B110 RoadType: 1=고속도로, 2=도시고속도로, 3=일반도로 → freeway vs surface_street
        is_fwy = rt_attr in {"1", "2"}
        map_id = MAP_ELEMENT_IDS["LANE_FREEWAY"] if is_fwy else MAP_ELEMENT_IDS["LANE_SURFACE_STREET"]
        _push_line(f["geometry"]["coordinates"], "lane", map_id)

    # C3_VEHICLEPROTECTIONSAFETY → "road_edge"
    re_doc = json.loads((in_dir / "road_edges.geojson").read_text())
    for f in re_doc.get("features", []):
        if f["geometry"]["type"] != "LineString":
            continue
        _push_line(f["geometry"]["coordinates"], "road_edge", MAP_ELEMENT_IDS["ROAD_EDGE_BOUNDARY"])

    # B2_SURFACELINEMARK → "road_line"
    # Kind: 111 solid white, 112 broken white, 121 solid yellow, 122 broken yellow,
    #       131 solid double-yellow, 132 broken double-yellow, etc (NGII spec).
    lm_doc = json.loads((in_dir / "lane_marks.geojson").read_text())
    for f in lm_doc.get("features", []):
        if f["geometry"]["type"] != "LineString":
            continue
        kind = str(f["properties"].get("Kind") or "")
        # First digit: 1=white, 2=yellow, 3=blue. Second digit broadly: 1=solid, 2=broken, 3=double.
        first = kind[:1] or "1"
        second = kind[1:2] or "1"
        is_yellow = first == "2"
        is_double = second == "3"
        is_dashed = second == "2" or second == "4"
        if is_yellow and is_double:
            map_id = MAP_ELEMENT_IDS["ROAD_LINE_SOLID_DOUBLE_YELLOW"] if not is_dashed else MAP_ELEMENT_IDS["ROAD_LINE_BROKEN_DOUBLE_YELLOW"]
        elif is_yellow:
            map_id = MAP_ELEMENT_IDS["ROAD_LINE_BROKEN_SINGLE_YELLOW"] if is_dashed else MAP_ELEMENT_IDS["ROAD_LINE_SOLID_SINGLE_YELLOW"]
        elif is_double:
            map_id = MAP_ELEMENT_IDS["ROAD_LINE_SOLID_DOUBLE_WHITE"]
        else:
            map_id = MAP_ELEMENT_IDS["ROAD_LINE_BROKEN_SINGLE_WHITE"] if is_dashed else MAP_ELEMENT_IDS["ROAD_LINE_SOLID_SINGLE_WHITE"]
        _push_line(f["geometry"]["coordinates"], "road_line", map_id)

    # B3_SURFACEMARK → crosswalk / stop_sign / speed_bump
    sm_doc = json.loads((in_dir / "surface_marks.geojson").read_text())
    for f in sm_doc.get("features", []):
        coords = f["geometry"]["coordinates"]
        kind = str(f["properties"].get("Kind") or "")
        ktype = str(f["properties"].get("Type") or "")
        # NGII Kind: 5xx=crosswalks, 533=stop line, 535=speed bump (heuristic)
        is_crosswalk = kind.startswith("5") and not kind.startswith("533") and not kind.startswith("535")
        is_stop = kind == "533" or "stop" in kind.lower() or ktype == "1"
        is_bump = kind == "535" or "bump" in kind.lower()
        if is_crosswalk:
            rtype, map_id = "crosswalk", MAP_ELEMENT_IDS["CROSSWALK"]
        elif is_stop:
            rtype, map_id = "stop_sign", MAP_ELEMENT_IDS["STOP_SIGN"]
        elif is_bump:
            rtype, map_id = "speed_bump", MAP_ELEMENT_IDS["SPEED_BUMP"]
        else:
            rtype, map_id = "crosswalk", MAP_ELEMENT_IDS["CROSSWALK"]
        if rtype == "stop_sign" and coords:
            _push_point(coords[0], rtype, map_id)
        elif f["geometry"]["type"] in ("LineString", "Point"):
            _push_line(coords, rtype, map_id)
        else:
            _push_polygon(coords, rtype, map_id)

    # A3_DRIVEWAYSECTION → "driveway"
    dw_path = in_dir / "driveways.geojson"
    if dw_path.exists():
        dw_doc = json.loads(dw_path.read_text())
        for f in dw_doc.get("features", []):
            coords = f["geometry"]["coordinates"]
            if not coords:
                continue
            if f["geometry"]["type"] in ("LineString",):
                _push_line(coords, "driveway", MAP_ELEMENT_IDS["DRIVEWAY"])
            else:
                _push_polygon(coords, "driveway", MAP_ELEMENT_IDS["DRIVEWAY"])

    # Traffic lights → tl_states keyed by lane id (process_waymo_files.py:155-172)
    tl_doc = json.loads((in_dir / "traffic_lights.geojson").read_text())
    tl_states = {}  # key: lane id → {state, x, y, z}
    for f in tl_doc.get("features", []):
        coords = f["geometry"]["coordinates"]
        if not coords:
            continue
        c0 = coords[0]
        link_id = f["properties"].get("LinkID")
        if not link_id:
            continue
        tl_states[link_id] = {
            "state": "unknown",
            "x": round(float(c0[0]), 3),
            "y": round(float(c0[1]), 3),
            "z": round(float(c0[2] if len(c0) > 2 else 5.5), 2),
        }

    # SDC objects from trajectory.geojson at 91-step Waymo horizon
    traj_doc = json.loads((in_dir / "trajectory.geojson").read_text())
    samples = traj_doc.get("samples", [])
    horizon = 91
    ERR_VAL = -1e4
    objects = []
    if samples:
        # Take a 9.1-second window from the middle of the trajectory.
        n_samples = len(samples)
        if n_samples > horizon:
            mid = n_samples // 2
            start = max(0, mid - horizon // 2)
            samples = samples[start:start + horizon]
        arr = np.array([[s["x"], s["y"], s.get("z", 0.0)] for s in samples], dtype=float)
        head = np.array([_yaw_from_heading_deg(s.get("heading_deg", 0.0)) for s in samples])
        vel = np.zeros((len(arr), 2))
        if len(arr) > 1:
            vel[1:] = (arr[1:, :2] - arr[:-1, :2]) / 0.1
            vel[0] = vel[1]
        positions, velocities, headings, valid = [], [], [], []
        n = min(len(arr), horizon)
        last_pos = None
        for i in range(horizon):
            if i < n:
                p = {"x": round(float(arr[i, 0]), 3), "y": round(float(arr[i, 1]), 3), "z": round(float(arr[i, 2]), 2)}
                positions.append(p)
                velocities.append({"x": round(float(vel[i, 0]), 3), "y": round(float(vel[i, 1]), 3)})
                headings.append(round(float(head[i]), 4))
                valid.append(True)
                last_pos = p
            else:
                positions.append({"x": ERR_VAL, "y": ERR_VAL, "z": ERR_VAL})
                velocities.append({"x": ERR_VAL, "y": ERR_VAL})
                headings.append(ERR_VAL)
                valid.append(False)
        # goalPosition = last valid position (process_waymo_files.py:147-152)
        goal = last_pos if last_pos else {"x": 0.0, "y": 0.0, "z": 0.0}
        objects.append({
            "position": positions,
            "width": 1.85, "length": 4.7, "height": 1.5,
            "heading": headings,
            "velocity": velocities,
            "valid": valid,
            "goalPosition": goal,
            "type": "vehicle",
            "id": 0,
            "mark_as_expert": True,
        })
    else:
        # Static SDC at AOI centroid (no GNSS for this section).
        cx = (aoi["bbox_xy"][0] + aoi["bbox_xy"][2]) / 2.0
        cy = (aoi["bbox_xy"][1] + aoi["bbox_xy"][3]) / 2.0
        positions = [{"x": round(cx, 3), "y": round(cy, 3), "z": 0.0}]
        positions += [{"x": ERR_VAL, "y": ERR_VAL, "z": ERR_VAL}] * (horizon - 1)
        objects.append({
            "position": positions,
            "width": 1.85, "length": 4.7, "height": 1.5,
            "heading": [0.0] + [ERR_VAL] * (horizon - 1),
            "velocity": [{"x": 0.0, "y": 0.0}] + [{"x": ERR_VAL, "y": ERR_VAL}] * (horizon - 1),
            "valid": [True] + [False] * (horizon - 1),
            "goalPosition": {"x": round(cx, 3), "y": round(cy, 3), "z": 0.0},
            "type": "vehicle",
            "id": 0,
            "mark_as_expert": False,
        })

    scenario = {
        "name": f"tfrecord_{sec_id}.json",
        "scenario_id": sec_id,
        "objects": objects,
        "roads": roads,
        "tl_states": tl_states,
        "metadata": {
            "sdc_track_index": 0,
            "objects_of_interest": [0],
            "tracks_to_predict": [{"track_index": 0, "difficulty": 0}],
            "section": sec_id,
            "origin_lon0": aoi["lon0"],
            "origin_lat0": aoi["lat0"],
            "bbox_xy": aoi["bbox_xy"],
            "road_bbox_xy": aoi.get("road_bbox_xy"),
            "source": str(_section_dir(sec_id)),
            "horizon": horizon,
            "step_dt": 0.1,
            "version": "v0",
        },
    }
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(scenario))
    return {"status": "ok", "section": sec_id, "out": str(out), "roads": len(roads), "objs": len(objects)}


def cmd_load_check(sec_id: str | None = None) -> dict:
    """Verify a scene JSON parses and matches the GPUDrive expected schema.

    Adapted from data_utils/post_processing.is_valid_json_structure (lines 8-43).
    Adds extra schema asserts (per-step horizon, road geometry shape, MapElementId
    range) so a real GPUDrive load wouldn't crash on bad data.
    """
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "data_utils"))
    from data_utils.post_processing import is_valid_json_structure  # type: ignore

    if sec_id == "_merged":
        path = PROC_DIR / "_merged_gangnam.json"
    elif sec_id is None:
        # validate all per-SEC outputs
        results = {}
        for s in _all_sections():
            p = PROC_DIR / f"tfrecord_{s}.json"
            if not p.exists():
                results[s] = "missing"
                continue
            results[s] = "ok" if is_valid_json_structure(p) else "invalid"
        return {"status": "ok", "results": results}
    else:
        path = PROC_DIR / f"tfrecord_{sec_id}.json"

    if not path.exists():
        return {"status": "missing", "path": str(path)}
    if not is_valid_json_structure(path):
        return {"status": "invalid", "path": str(path)}
    # extra asserts
    doc = json.loads(path.read_text())
    horizon = (doc.get("metadata") or {}).get("horizon", 91)
    for o in doc["objects"]:
        if not (len(o["position"]) == horizon == len(o["heading"]) == len(o["velocity"]) == len(o["valid"])):
            return {"status": "horizon_mismatch", "path": str(path),
                    "want": horizon, "got_pos": len(o["position"])}
    valid_road_types = {"lane", "road_line", "road_edge", "stop_sign", "crosswalk", "speed_bump", "driveway"}
    bad_types = {r["type"] for r in doc["roads"]} - valid_road_types
    if bad_types:
        return {"status": "bad_road_types", "path": str(path), "types": sorted(bad_types)}
    valid_ids = set(MAP_ELEMENT_IDS.values()) | {-1, 0, 4}
    bad_ids = {r["map_element_id"] for r in doc["roads"]} - valid_ids
    if bad_ids:
        return {"status": "bad_map_ids", "path": str(path), "ids": sorted(bad_ids)}
    return {"status": "ok", "path": str(path),
            "roads": len(doc["roads"]), "objs": len(doc["objects"])}


# ── G3: render top-down ──────────────────────────────────────────────────────


def cmd_render(sec_id: str, force: bool = False) -> dict:
    """Static matplotlib top-down. No Madrona dependency."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    scene_path = PROC_DIR / f"tfrecord_{sec_id}.json"
    out_png = PROC_DIR / f"tfrecord_{sec_id}_topdown.png"
    if out_png.exists() and not force and out_png.stat().st_size > 50_000:
        return {"status": "cache_hit", "section": sec_id, "png": str(out_png)}
    if not scene_path.exists():
        raise FileNotFoundError(f"scene missing for {sec_id}")
    scene = json.loads(scene_path.read_text())

    # Cosmos v3 colors (BGR → matplotlib RGB normalized).
    color_lane = (0.95, 0.65, 0.85)        # lane_center (light pink)
    color_edge = (232 / 255, 1 / 255, 253 / 255)  # road edge (magenta)
    color_solid = (1.0, 1.0, 0.4)          # solid line
    color_dashed = (0.85, 0.85, 0.85)      # dashed line
    color_cw = (255 / 255, 93 / 255, 139 / 255)
    color_traj = (0.0, 1.0, 0.5)

    fig, ax = plt.subplots(figsize=(14, 12), dpi=120)
    fig.patch.set_facecolor((0.07, 0.07, 0.08))
    ax.set_facecolor((0.07, 0.07, 0.08))

    for r in scene["roads"]:
        geom = np.array([[p["x"], p["y"], p.get("z", 0.0)] for p in r["geometry"]], dtype=float)
        if len(geom) < 1:
            continue
        rt = r["type"]
        mid = r.get("map_element_id", -1)
        if rt == "lane":
            ax.plot(geom[:, 0], geom[:, 1], color=color_lane, lw=0.6, alpha=0.7)
        elif rt == "road_edge":
            ax.plot(geom[:, 0], geom[:, 1], color=color_edge, lw=1.0)
        elif rt == "road_line":
            # Solid (7,8,11,12,13) vs broken (6,9,10)
            is_dashed = mid in (6, 9, 10)
            if is_dashed:
                ax.plot(geom[:, 0], geom[:, 1], color=color_dashed, lw=0.5, alpha=0.8, linestyle=(0, (4, 3)))
            else:
                ax.plot(geom[:, 0], geom[:, 1], color=color_solid, lw=0.8)
        elif rt == "crosswalk":
            ax.fill(geom[:, 0], geom[:, 1], color=color_cw, alpha=0.6)
        elif rt == "stop_sign":
            ax.scatter(geom[0, 0], geom[0, 1], c="red", s=12, marker="o", zorder=4)
        elif rt == "speed_bump":
            ax.plot(geom[:, 0], geom[:, 1], color=(1.0, 0.5, 0.0), lw=2.0, alpha=0.7)
        elif rt == "driveway":
            ax.plot(geom[:, 0], geom[:, 1], color=(0.4, 0.5, 0.7), lw=0.4, alpha=0.5)
        else:
            ax.plot(geom[:, 0], geom[:, 1], color=(0.5, 0.5, 0.6), lw=0.4, alpha=0.4)

    # SDC trajectory
    sdc = scene["objects"][0]
    valid = np.array(sdc["valid"])
    pts = np.array([[p["x"], p["y"]] for p in sdc["position"]])
    if valid.any():
        ax.plot(pts[valid, 0], pts[valid, 1], color=color_traj, lw=2.0, alpha=0.9, zorder=5)
        ax.scatter(pts[valid][0, 0], pts[valid][0, 1], c="lime", s=30, marker=">", zorder=6)

    # Traffic lights
    for lane_id, tl in (scene.get("tl_states") or {}).items():
        ax.scatter(tl["x"], tl["y"], c="yellow", s=14, marker="^", zorder=4)

    md = scene.get("metadata", {})
    # Prefer road_bbox if available (drops outlier samples in trajectory).
    bx = md.get("road_bbox_xy") or md.get("bbox_xy") or [-100, -100, 100, 100]
    pad = 30
    ax.set_xlim(bx[0] - pad, bx[2] + pad)
    ax.set_ylim(bx[1] - pad, bx[3] + pad)
    ax.set_aspect("equal")
    ax.set_xlabel("X (m, ENU @ shared origin)")
    ax.set_ylabel("Y (m, ENU @ shared origin)")
    ax.tick_params(colors=(0.7, 0.7, 0.7))
    for spine in ax.spines.values():
        spine.set_color((0.4, 0.4, 0.45))
    ax.set_title(f"{sec_id}  |  roads={len(scene['roads'])}  objs={len(scene['objects'])}",
                 color=(0.95, 0.95, 0.95))

    fig.tight_layout()
    fig.savefig(out_png, facecolor=fig.get_facecolor())
    plt.close(fig)
    return {"status": "ok", "section": sec_id, "png": str(out_png),
            "roads": len(scene["roads"]), "objs": len(scene["objects"])}


# ── merge ────────────────────────────────────────────────────────────────────


def cmd_merge(force: bool = False) -> dict:
    """Stitch all per-SEC scenes into _merged_gangnam.json.

    Borrowed: AV-Simulator data/region_loader.py:108-141 (before/after diff and
    namespace-on-merge approach), data/session_scanner.py:62-86 (recursive scan).
    """
    out = PROC_DIR / "_merged_gangnam.json"
    if out.exists() and not force and out.stat().st_size > 1_000_000:
        return {"status": "cache_hit", "out": str(out)}

    origin = json.loads((PROC_DIR / "_origin.json").read_text())
    merged_roads = []
    merged_objects = []
    merged_tls = []
    bbox_xy = [float("inf"), float("inf"), float("-inf"), float("-inf")]
    sec_status = {}
    rid = 0
    obj_id = 1
    horizon = 91

    merged_tls = {}
    for sec_id in _all_sections():
        path = PROC_DIR / f"tfrecord_{sec_id}.json"
        if not path.exists():
            sec_status[sec_id] = "missing"
            continue
        try:
            doc = json.loads(path.read_text())
        except Exception as e:
            sec_status[sec_id] = f"parse_error: {e}"
            continue
        sec_status[sec_id] = "ok"
        for r in doc.get("roads", []):
            rid += 1
            merged_roads.append({
                "geometry": r["geometry"],
                "type": r["type"],
                "map_element_id": r.get("map_element_id", -1),
                "id": rid,
                "section": sec_id,
                "section_local_id": r["id"],
            })
        # SDC per section becomes a regular agent in the merged scene.
        for obj in doc.get("objects", []):
            new = dict(obj)
            new["id"] = obj_id
            new["section"] = sec_id
            merged_objects.append(new)
            obj_id += 1
        for lane_key, tl in (doc.get("tl_states") or {}).items():
            merged_tls[f"{sec_id}:{lane_key}"] = tl
        bb = (doc.get("metadata") or {}).get("bbox_xy", [0, 0, 0, 0])
        bbox_xy[0] = min(bbox_xy[0], bb[0])
        bbox_xy[1] = min(bbox_xy[1], bb[1])
        bbox_xy[2] = max(bbox_xy[2], bb[2])
        bbox_xy[3] = max(bbox_xy[3], bb[3])

    if not all(math.isfinite(b) for b in bbox_xy):
        bbox_xy = [-1.0, -1.0, 1.0, 1.0]

    merged = {
        "name": "_merged_gangnam.json",
        "scenario_id": "GANGNAM_MERGED",
        "objects": merged_objects,
        "roads": merged_roads,
        "tl_states": merged_tls,
        "metadata": {
            "sdc_track_index": 0,
            "objects_of_interest": [],
            "tracks_to_predict": [],
            "source": "B110 강남구 SEC001~SEC034",
            "horizon": horizon,
            "step_dt": 0.1,
            "origin_lon0": origin["lon"],
            "origin_lat0": origin["lat"],
            "bbox_xy": [round(b, 2) for b in bbox_xy],
            "n_sections": sum(1 for v in sec_status.values() if v == "ok"),
            "section_status": sec_status,
            "version": "v0",
        },
    }
    out.write_text(json.dumps(merged))
    return {"status": "ok", "out": str(out), "roads": len(merged_roads), "objs": len(merged_objects),
            "sections_ok": merged["metadata"]["n_sections"]}


# ── main dispatch ────────────────────────────────────────────────────────────


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_e = sub.add_parser("extract")
    p_e.add_argument("section")
    p_e.add_argument("--shared-origin", required=True, help="lon0,lat0")
    p_e.add_argument("--force", action="store_true")

    p_s = sub.add_parser("scene")
    p_s.add_argument("section")
    p_s.add_argument("--force", action="store_true")

    p_r = sub.add_parser("render")
    p_r.add_argument("section")
    p_r.add_argument("--force", action="store_true")

    p_p = sub.add_parser("pipeline")  # G1+G2+G3 in one shot
    p_p.add_argument("section")
    p_p.add_argument("--shared-origin", required=True)
    p_p.add_argument("--force", action="store_true")

    p_m = sub.add_parser("merge")
    p_m.add_argument("--force", action="store_true")

    p_lc = sub.add_parser("load-check")
    p_lc.add_argument("section", nargs="?")

    sub.add_parser("list-sections")

    args = ap.parse_args()

    def parse_origin(s):
        lon, lat = s.split(",")
        return float(lon), float(lat)

    if args.cmd == "extract":
        lon0, lat0 = parse_origin(args.shared_origin)
        res = cmd_extract(args.section, lon0, lat0, args.force)
        print("G1-DONE:", json.dumps(res))
    elif args.cmd == "scene":
        res = cmd_scene(args.section, args.force)
        print(f"G2-DONE: {res.get('out')} roads={res.get('roads', 0)} objs={res.get('objs', 0)}")
    elif args.cmd == "render":
        res = cmd_render(args.section, args.force)
        print(f"G3-DONE: {res.get('png')}")
    elif args.cmd == "pipeline":
        lon0, lat0 = parse_origin(args.shared_origin)
        t0 = time.time()
        try:
            r1 = cmd_extract(args.section, lon0, lat0, args.force)
            r2 = cmd_scene(args.section, args.force)
            r3 = cmd_render(args.section, args.force)
            dt = time.time() - t0
            print(f"PIPELINE-OK {args.section} dt={dt:.1f}s "
                  f"counts={r1.get('counts')} "
                  f"scene={r2.get('out')} roads={r2.get('roads', 0)} "
                  f"png={r3.get('png')}")
        except Exception as e:
            traceback.print_exc()
            print(f"PIPELINE-FAIL {args.section} err={e}")
            sys.exit(1)
    elif args.cmd == "merge":
        res = cmd_merge(args.force)
        print("MERGE-DONE:", json.dumps(res))
    elif args.cmd == "load-check":
        res = cmd_load_check(args.section)
        print("LOAD-CHECK:", json.dumps(res))
    elif args.cmd == "list-sections":
        for s in _all_sections():
            print(s)


if __name__ == "__main__":
    main()
