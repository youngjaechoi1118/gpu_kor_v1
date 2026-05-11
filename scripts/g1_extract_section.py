"""G1 — extract a single B110 SEC<NNN> folder into data/raw/SEC<NNN>/.

Mirrors AV-Simulator's coord/loader logic (see logs/g1_av_sim_borrow.md):
  * core/coord_service.py:29-39, 49-68  → CoordService transforms
  * data/hdmap_loader.py:12-20, 178-246 → ALIASES + per-layer SHP walk
  * data/region_loader.py:84-95         → +200 m bbox margin
  * data/session_scanner.py:272-339     → GPS aggregation pattern

Usage:
    python scripts/g1_extract_section.py SEC001 \
        --src "/home/youngjae/Downloads/(B110)…/SEC001_도곡로7길_역삼로8길" \
        --shared-origin 127.074659,37.499640

Output schema: see logs/g1_output_schema.md.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
os.environ.setdefault("CPL_LOG", "/dev/null")

# Repo paths
REPO = Path("/home/youngjae/gpudrive")
DATA_RAW = REPO / "data/raw"

# Layer manifest (B110 layer name → semantic alias), borrowed from
# data/hdmap_loader.py:12-20 and extended for the B110-only layers G1 needs.
LAYER_TO_OUT = {
    "A2_LINK": "lanes",
    "A1_NODE": "nodes",
    "C3_VEHICLEPROTECTIONSAFETY": "road_edges",
    "C5_HEIGHTBARRIER": "road_edges",       # merged into road_edges
    "B2_SURFACELINEMARK": "lane_marks",
    "B3_SURFACEMARK": "surface_marks",
    "A3_DRIVEWAYSECTION": "driveway",
    "A4_SUBSIDIARYSECTION": "driveway",     # merged into driveway
    "B1_SAFETYSIGN": "signs",
    "C1_TRAFFICLIGHT": "traffic_lights",
    "C6_POSTPOINT": "post_points",
}


# ── CoordService (port of AV-Simulator core/coord_service.py:29-68) ─────────


class CoordService:
    def __init__(self, origin_lon: float, origin_lat: float):
        from pyproj import Transformer
        self.origin_wgs84 = (origin_lon, origin_lat)
        self._t_4326_5179 = Transformer.from_crs("EPSG:4326", "EPSG:5179", always_xy=True)
        self._t_32652_5179 = Transformer.from_crs("EPSG:32652", "EPSG:5179", always_xy=True)
        self._t_5179_4326 = Transformer.from_crs("EPSG:5179", "EPSG:4326", always_xy=True)
        self._t_4326_32652 = Transformer.from_crs("EPSG:4326", "EPSG:32652", always_xy=True)
        # Anchor in EPSG:5179
        self.e0, self.n0 = self._t_4326_5179.transform(origin_lon, origin_lat)
        # Anchor in EPSG:32652 (used to write back in aoi.json)
        self.ux0, self.uy0 = self._t_4326_32652.transform(origin_lon, origin_lat)

    def wgs84_to_local(self, lon: float, lat: float):
        e, n = self._t_4326_5179.transform(lon, lat)
        return [e - self.e0, n - self.n0]

    def utm52n_to_local(self, x: float, y: float, z: float = 0.0):
        e5, n5 = self._t_32652_5179.transform(x, y)
        return [e5 - self.e0, n5 - self.n0, z]

    def utm52n_to_local_arr(self, xs: np.ndarray, ys: np.ndarray):
        es, ns = self._t_32652_5179.transform(xs, ys)
        return np.column_stack([es - self.e0, ns - self.n0])

    def local_to_wgs84(self, lx: float, ly: float):
        return self._t_5179_4326.transform(self.e0 + lx, self.n0 + ly)


# ── HD map shapefile → GeoJSON (port of data/hdmap_loader.py:178-246) ────────


def _coords_from_geom(geom):
    """Return list[tuple(x, y, z)] in source CRS for any 2D/3D shapely geom."""
    if geom is None or geom.is_empty:
        return []
    gt = geom.geom_type
    if gt == "Point":
        return [tuple(geom.coords[0])]
    if gt == "LineString":
        return [tuple(c) for c in geom.coords]
    if gt == "MultiLineString":
        out = []
        for ls in geom.geoms:
            out.extend(tuple(c) for c in ls.coords)
        return out
    if gt == "Polygon":
        return [tuple(c) for c in geom.exterior.coords]
    if gt == "MultiPolygon":
        out = []
        for poly in geom.geoms:
            out.extend(tuple(c) for c in poly.exterior.coords)
        return out
    return []


def _geom_kind(geom):
    if geom is None:
        return None
    g = geom.geom_type
    if g.startswith("Multi"):
        g = g[5:]
    return g  # Point / LineString / Polygon


def _to_local_coords(coord_service: CoordService, coords):
    """Convert list of (x, y, z?) in EPSG:32652 to local meters.

    Vectorized path (single transformer call) since per-vertex pyproj calls
    were the dominant cost in AV-Simulator's loader.
    """
    if not coords:
        return []
    arr = np.asarray(coords, dtype=float)
    if arr.shape[1] >= 3:
        zs = arr[:, 2]
    else:
        zs = np.zeros(len(arr))
    local_xy = coord_service.utm52n_to_local_arr(arr[:, 0], arr[:, 1])
    return [[float(local_xy[i, 0]), float(local_xy[i, 1]), float(zs[i])]
            for i in range(len(arr))]


def _row_props(layer: str, row, hdmap_id: str) -> dict:
    """Layer-specific property extraction. Mirrors the attribute logic in
    data/hdmap_loader.py:222-243 with extensions per logs/g1_output_schema.md.
    """
    p = {"hdmap_id": hdmap_id, "source_layer": layer}
    if layer == "A2_LINK":
        p.update({
            "from_node": _safe_str(row, "FromNodeID"),
            "to_node": _safe_str(row, "ToNodeID"),
            "lane_no": _safe_int(row, "LaneNo"),
            "road_rank": _safe_str(row, "RoadRank"),
            "road_type": _safe_str(row, "RoadType"),
            "road_no": _safe_str(row, "RoadNo"),
            "link_type": _safe_str(row, "LinkType"),
            "length_m": _safe_float(row, "Length"),
            "its_link_id": _safe_str(row, "ITSLinkID"),
            "r_link_id": _safe_str(row, "R_LinkID"),
            "l_link_id": _safe_str(row, "L_LinKID"),
            "section_id": _safe_str(row, "SectionID"),
        })
    elif layer == "A1_NODE":
        p.update({
            "node_type": _safe_str(row, "NodeType"),
            "its_node_id": _safe_str(row, "ITSNodeID"),
        })
    elif layer in ("C3_VEHICLEPROTECTIONSAFETY", "C5_HEIGHTBARRIER"):
        p.update({
            "kind": "vehicle_protection" if layer == "C3_VEHICLEPROTECTIONSAFETY" else "height_barrier",
            "type": _safe_str(row, "Type"),
            "is_central": _safe_str(row, "IsCentral"),
            "low_high": _safe_str(row, "LowHigh"),
            "link_id": _safe_str(row, "LinkID") or _safe_str(row, "Ref_ID"),
        })
    elif layer == "B2_SURFACELINEMARK":
        # data/hdmap_loader.py:222-229 — Kind→line_type, Type→mark_type
        p.update({
            "line_type": _safe_str(row, "Kind"),
            "mark_type": _safe_str(row, "Type"),
            "r_link_id": _safe_str(row, "R_linkID"),
            "l_link_id": _safe_str(row, "L_linkID"),
        })
    elif layer == "B3_SURFACEMARK":
        # data/hdmap_loader.py:238-243
        p.update({
            "mark_kind": _safe_str(row, "Kind"),
            "type": _safe_str(row, "Type"),
            "link_id": _safe_str(row, "LinkID"),
        })
    elif layer in ("A3_DRIVEWAYSECTION", "A4_SUBSIDIARYSECTION"):
        p.update({
            "kind": "driveway" if layer == "A3_DRIVEWAYSECTION" else "subsidiary",
            "sub_type": _safe_str(row, "SubType"),
            "name": _safe_str(row, "Name"),
            "direction": _safe_str(row, "Direction"),
        })
    elif layer == "B1_SAFETYSIGN":
        p.update({
            "type": _safe_str(row, "Type"),
            "link_id": _safe_str(row, "LinkID"),
            "ref_lane": _safe_int(row, "Ref_Lane"),
            "post_id": _safe_str(row, "PostID"),
        })
    elif layer == "C1_TRAFFICLIGHT":
        # data/hdmap_loader.py:230-237 — vehicle TL @ 5.5m, ped TL (Type≥10) @ 2.8m
        sig = _safe_str(row, "Type")
        try:
            is_ped = int(sig) >= 10
        except (TypeError, ValueError):
            is_ped = False
        p.update({
            "signal_type": sig,
            "link_id": _safe_str(row, "LinkID"),
            "ref_lane": _safe_int(row, "Ref_Lane"),
            "post_id": _safe_str(row, "PostID"),
            "mount_z_m": 2.8 if is_ped else 5.5,
            "is_pedestrian": is_ped,
        })
    elif layer == "C6_POSTPOINT":
        p.update({"type": _safe_str(row, "Type")})
    return p


def _safe_str(row, key):
    if key not in row.index:
        return None
    v = row[key]
    if v is None:
        return None
    try:
        if isinstance(v, float) and (v != v):  # NaN
            return None
    except Exception:
        pass
    s = str(v).strip()
    return s if s else None


def _safe_int(row, key):
    s = _safe_str(row, key)
    if s is None:
        return None
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return None


def _safe_float(row, key):
    s = _safe_str(row, key)
    if s is None:
        return None
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def extract_hdmap(
    sec_dir: Path,
    coord: CoordService,
    out_dir: Path,
):
    """Walk HDMap_UTM52N_타원체고 layers, write GeoJSON files keyed by output bucket.
    Returns counts dict and bbox_local list.
    """
    import geopandas as gpd

    hd_dir = sec_dir / "HDMap_UTM52N_타원체고"
    if not hd_dir.is_dir():
        raise FileNotFoundError(f"HDMap dir missing: {hd_dir}")

    bucket_features: dict[str, list] = {v: [] for v in set(LAYER_TO_OUT.values())}
    counts: dict[str, int] = {}
    z_range = [None, None]
    xy_min = [float("inf"), float("inf")]
    xy_max = [float("-inf"), float("-inf")]

    for layer_name, out_bucket in LAYER_TO_OUT.items():
        shp = hd_dir / f"{layer_name}.shp"
        if not shp.exists():
            counts[layer_name] = 0
            continue
        try:
            gdf = gpd.read_file(str(shp), encoding="euc-kr")
        except Exception:
            gdf = gpd.read_file(str(shp))
        n_rows = 0
        for _, row in gdf.iterrows():
            geom = row.geometry
            kind = _geom_kind(geom)
            coords = _coords_from_geom(geom)
            if not coords:
                continue
            local_pts = _to_local_coords(coord, coords)
            if not local_pts:
                continue
            for p in local_pts:
                if p[0] < xy_min[0]: xy_min[0] = p[0]
                if p[1] < xy_min[1]: xy_min[1] = p[1]
                if p[0] > xy_max[0]: xy_max[0] = p[0]
                if p[1] > xy_max[1]: xy_max[1] = p[1]
                z = p[2]
                if z != 0:
                    if z_range[0] is None or z < z_range[0]: z_range[0] = z
                    if z_range[1] is None or z > z_range[1]: z_range[1] = z

            hdmap_id = _safe_str(row, "ID") or f"{layer_name}_{n_rows}"
            props = _row_props(layer_name, row, hdmap_id)

            if kind == "Point":
                geom_geojson = {"type": "Point", "coordinates": local_pts[0]}
                # Add mount-z for traffic_light per data/hdmap_loader.py:230-237
                if layer_name == "C1_TRAFFICLIGHT":
                    p0 = local_pts[0]
                    props["position"] = [p0[0], p0[1], p0[2] + props.get("mount_z_m", 5.5)]
            elif kind == "LineString":
                geom_geojson = {"type": "LineString", "coordinates": local_pts}
            elif kind == "Polygon":
                # Close the ring per RFC 7946 §3.1.6
                ring = local_pts[:]
                if ring[0] != ring[-1]:
                    ring.append(ring[0])
                geom_geojson = {"type": "Polygon", "coordinates": [ring]}
            else:
                continue

            bucket_features[out_bucket].append({
                "type": "Feature",
                "properties": props,
                "geometry": geom_geojson,
            })
            n_rows += 1
        counts[layer_name] = n_rows

    # Write GeoJSONs
    for bucket, feats in bucket_features.items():
        out_path = out_dir / f"{bucket}.geojson"
        out_path.write_text(json.dumps({
            "type": "FeatureCollection",
            "name": bucket,
            "crs": {"type": "name", "properties": {"name": "local-meters"}},
            "features": feats,
        }, ensure_ascii=False))

    bbox_local = [xy_min[0], xy_min[1], xy_max[0], xy_max[1]] if xy_min[0] != float("inf") else None
    return counts, bbox_local, z_range


# ── GNSS-INS .ie.txt → trajectory.geojson (port of data/session_scanner.py:272-339) ─


def _dms_to_deg(d: str, m: str, s: str) -> float:
    df = float(d)
    sign = -1.0 if df < 0 else 1.0
    return sign * (abs(df) + float(m) / 60.0 + float(s) / 3600.0)


def parse_gnss_records(path: Path, downsample: int = 10):
    """Yield dicts {t, lon, lat, h_ell, heading} from a `GNSS-INS_*.ie.txt`.

    Source format (B110): fixed-width with whitespace separators. Columns:
      [GPSTime, lon_d, lon_m, lon_s, lat_d, lat_m, lat_s, h_ell, roll, pitch,
       heading, pdop, hdop, vdop, ns, gp, gl, ga, bd, ambStatus,
       sd_e, sd_n, sd_h, rollSD, pitchSD, hdngSD]

    `downsample` keeps every Nth record (1 = all). Default 10 → 100 Hz → 10 Hz
    (Waymo-style cadence; see logs/av_simulator_index.md §"Deviations").
    """
    n_total = 0
    n_kept = 0
    n_null = 0
    n_non_wgs84 = 0
    last_yielded_t = None
    with path.open("r", errors="ignore") as f:
        for line in f:
            tokens = line.split()
            if len(tokens) < 11:
                continue
            try:
                t = float(tokens[0])
            except ValueError:
                continue
            n_total += 1
            try:
                lon = _dms_to_deg(tokens[1], tokens[2], tokens[3])
                lat = _dms_to_deg(tokens[4], tokens[5], tokens[6])
                h_ell = float(tokens[7])
                heading = float(tokens[10])
            except (ValueError, IndexError):
                n_null += 1
                continue
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                n_non_wgs84 += 1
                continue
            if downsample > 1 and (n_total - 1) % downsample != 0:
                continue
            n_kept += 1
            yield {
                "t": t,
                "lon": lon,
                "lat": lat,
                "h_ell": h_ell,
                "heading": heading,
            }
            last_yielded_t = t
    parse_gnss_records.stats = {
        "n_total": n_total,
        "n_kept": n_kept,
        "n_null": n_null,
        "n_non_wgs84": n_non_wgs84,
        "last_t": last_yielded_t,
    }


def write_trajectory(
    sec_dir: Path,
    coord: CoordService,
    out_dir: Path,
    downsample: int = 10,
):
    """Read the `GNSS-INS_*.ie.txt`, project to local frame, write trajectory.geojson."""
    gnss_dir = sec_dir / "GNSS-INS"
    candidates = sorted(gnss_dir.glob("GNSS-INS_*.ie.txt"))
    if not candidates:
        # fall back to any .txt in the folder
        candidates = sorted(gnss_dir.glob("*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No GNSS-INS file found in {gnss_dir}")
    src = candidates[0]
    print(f"  [GPS] {src.name} (downsample 1/{downsample})")

    pts = []
    coords_local = []
    first_t = None
    for rec in parse_gnss_records(src, downsample=downsample):
        if first_t is None:
            first_t = rec["t"]
        local_xy = coord.wgs84_to_local(rec["lon"], rec["lat"])
        x, y = float(local_xy[0]), float(local_xy[1])
        coords_local.append([x, y, rec["h_ell"]])
        pts.append({
            "t_gps": rec["t"],
            "lon": rec["lon"],
            "lat": rec["lat"],
            "x": x,
            "y": y,
            "h_ell": rec["h_ell"],
            "heading_deg": rec["heading"],
        })

    stats = getattr(parse_gnss_records, "stats", {})
    if not coords_local:
        raise RuntimeError(f"GNSS file produced 0 records: {src}")

    dist_m = 0.0
    for i in range(1, len(coords_local)):
        dx = coords_local[i][0] - coords_local[i - 1][0]
        dy = coords_local[i][1] - coords_local[i - 1][1]
        dist_m += float(np.hypot(dx, dy))

    feature = {
        "type": "Feature",
        "properties": {
            "track_id": "ego",
            "first_t_gps": pts[0]["t_gps"],
            "last_t_gps": pts[-1]["t_gps"],
            "duration_s": round(pts[-1]["t_gps"] - pts[0]["t_gps"], 3),
            "n_records": len(pts),
            "dist_m": round(dist_m, 2),
            "downsample": downsample,
            "source_file": src.name,
            "points": pts,
        },
        "geometry": {
            "type": "LineString",
            "coordinates": coords_local,
        },
    }
    out_path = out_dir / "trajectory.geojson"
    out_path.write_text(json.dumps({
        "type": "FeatureCollection",
        "name": "trajectory",
        "crs": {"type": "name", "properties": {"name": "local-meters"}},
        "features": [feature],
    }, ensure_ascii=False))
    return {
        "n_records": len(pts),
        "dist_m": round(dist_m, 2),
        "duration_s": round(pts[-1]["t_gps"] - pts[0]["t_gps"], 3),
        "first_t_gps": pts[0]["t_gps"],
        "last_t_gps": pts[-1]["t_gps"],
        "stats": stats,
    }


# ── Driver ──────────────────────────────────────────────────────────────────


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("section", help="e.g. SEC001")
    ap.add_argument("--src", required=True, help="Absolute path to the SEC<NNN>_… folder")
    ap.add_argument("--shared-origin", default=None,
                    help="lon,lat shared origin (default: section centroid)")
    ap.add_argument("--downsample", type=int, default=10,
                    help="GNSS subsample stride (1=keep all)")
    ap.add_argument("--out-root", default=str(DATA_RAW),
                    help="Root for data/raw/<SEC>/ output")
    args = ap.parse_args()

    sec_dir = Path(args.src)
    if not sec_dir.is_dir():
        print(f"Source not found: {sec_dir}", file=sys.stderr)
        sys.exit(2)

    out_dir = Path(args.out_root) / args.section
    out_dir.mkdir(parents=True, exist_ok=True)

    # Origin selection
    if args.shared_origin:
        lon_s, lat_s = args.shared_origin.split(",")
        origin_lon, origin_lat = float(lon_s), float(lat_s)
        origin_mode = "shared"
    else:
        # Fall back to section centroid using HDMap bbox via geopandas total_bounds
        import geopandas as gpd
        a2 = sec_dir / "HDMap_UTM52N_타원체고/A2_LINK.shp"
        gdf = gpd.read_file(str(a2))
        b = gdf.total_bounds  # xmin, ymin, xmax, ymax in EPSG:32652
        cx, cy = 0.5 * (b[0] + b[2]), 0.5 * (b[1] + b[3])
        from pyproj import Transformer
        tr = Transformer.from_crs("EPSG:32652", "EPSG:4326", always_xy=True)
        origin_lon, origin_lat = tr.transform(cx, cy)
        origin_mode = "section_centroid"

    print(f"  [G1] section={args.section} origin_mode={origin_mode} origin=({origin_lon:.6f}, {origin_lat:.6f})")
    coord = CoordService(origin_lon, origin_lat)

    t0 = time.time()
    counts, bbox_local, z_range = extract_hdmap(sec_dir, coord, out_dir)
    t_hd = time.time() - t0
    print(f"  [HD] {sum(counts.values())} features across {len([k for k, v in counts.items() if v])} layers ({t_hd:.1f}s)")

    t0 = time.time()
    traj = write_trajectory(sec_dir, coord, out_dir, downsample=args.downsample)
    t_gps = time.time() - t0
    print(f"  [GPS] {traj['n_records']} records, {traj['dist_m']:.1f} m, duration {traj['duration_s']:.1f}s ({t_gps:.1f}s)")

    # Compute padded bbox + WGS84 bbox
    bbox_padded = None
    bbox_wgs84 = None
    centroid_local = None
    centroid_wgs84 = None
    if bbox_local is not None:
        margin = 200.0  # data/region_loader.py:84-95
        bbox_padded = [bbox_local[0] - margin, bbox_local[1] - margin,
                       bbox_local[2] + margin, bbox_local[3] + margin]
        cx_l = 0.5 * (bbox_local[0] + bbox_local[2])
        cy_l = 0.5 * (bbox_local[1] + bbox_local[3])
        centroid_local = [cx_l, cy_l]
        cx_lon, cx_lat = coord.local_to_wgs84(cx_l, cy_l)
        centroid_wgs84 = [cx_lon, cx_lat]
        sw_lon, sw_lat = coord.local_to_wgs84(bbox_local[0], bbox_local[1])
        ne_lon, ne_lat = coord.local_to_wgs84(bbox_local[2], bbox_local[3])
        bbox_wgs84 = [sw_lon, sw_lat, ne_lon, ne_lat]

    # AOI metadata
    aoi = {
        "section": args.section,
        "folder": sec_dir.name,
        "origin_mode": origin_mode,
        "origin_wgs84": [origin_lon, origin_lat],
        "origin_utm52n_epsg32652": [coord.ux0, coord.uy0],
        "origin_epsg5179": [coord.e0, coord.n0],
        "bbox_local_m": bbox_local,
        "bbox_local_m_padded": bbox_padded,
        "bbox_wgs84": bbox_wgs84,
        "centroid_local_m": centroid_local,
        "centroid_wgs84": centroid_wgs84,
        "z_range_m": z_range if z_range[0] is not None else None,
        "trajectory": {
            "n_records": traj["n_records"],
            "duration_s": traj["duration_s"],
            "dist_m": traj["dist_m"],
            "first_t_gps": traj["first_t_gps"],
            "last_t_gps": traj["last_t_gps"],
        },
        "source": {
            "hdmap_variant": "HDMap_UTM52N_타원체고",
            "hdmap_crs": "EPSG:32652",
            "section_root": str(sec_dir),
        },
        "generator": {
            "agent": "G1 hdmap-extractor",
            "av_simulator_index": "logs/av_simulator_index.md",
            "borrow_index": "logs/g1_av_sim_borrow.md",
            "schema": "logs/g1_output_schema.md",
            "version": "0.1",
        },
    }
    (out_dir / "aoi.json").write_text(json.dumps(aoi, ensure_ascii=False, indent=2))

    report = {
        "section": args.section,
        "origin_mode": origin_mode,
        "origin_wgs84": [origin_lon, origin_lat],
        "counts": counts,
        "out_buckets": {bucket: int(0) for bucket in set(LAYER_TO_OUT.values())},
        "bbox_local_m": bbox_local,
        "bbox_wgs84": bbox_wgs84,
        "trajectory": traj,
        "elapsed_s": {"hdmap": round(t_hd, 2), "gnss": round(t_gps, 2)},
    }
    # Recompute per-bucket feature counts from the GeoJSON files (for sanity)
    for bucket in set(LAYER_TO_OUT.values()):
        p = out_dir / f"{bucket}.geojson"
        if p.exists():
            doc = json.loads(p.read_text())
            report["out_buckets"][bucket] = len(doc.get("features", []))
    (out_dir / "extract_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))

    print(f"  [G1] OK → {out_dir}")
    return report


if __name__ == "__main__":
    main()
