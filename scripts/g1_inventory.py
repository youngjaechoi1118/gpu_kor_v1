"""Walk B110 강남구 raw download, build inventory of every SEC folder.

For each SEC<NNN>_<name> folder it records:
- HDMap shapefile inventory (UTM52N variant): per-layer file size + row count from
  the shapefile header (no geometry decode needed).
- Aggregate UTM52N bbox over all polyline/polygon/point layers, reprojected to
  EPSG:4326.
- GNSS-INS file(s): byte size, first/last data row epoch + lon/lat (sampled).
- ControlPoint shapefiles (presence + row count).
- META xlsx presence.

The output is two artifacts:
  logs/g1_inventory.md       human-readable table
  logs/g1_inventory.json     structured for downstream agents (G2/G4)

Run with anaconda python (geopandas/pyproj already installed):
  /home/youngjae/anaconda3/bin/python scripts/g1_inventory.py
"""
from __future__ import annotations

import json
import os
import re
import struct
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
os.environ.setdefault("CPL_LOG", "/dev/null")

ROOT = Path("/home/youngjae/Downloads/(B110)정밀도로지도_서울특별시_강남구 (4)")
OUT_MD = Path("/home/youngjae/gpudrive/logs/g1_inventory.md")
OUT_JSON = Path("/home/youngjae/gpudrive/logs/g1_inventory.json")

HDMAP_VARIANT = "HDMap_UTM52N_타원체고"  # canonical
HDMAP_LAYERS = [
    "A1_NODE", "A2_LINK",
    "A3_DRIVEWAYSECTION", "A4_SUBSIDIARYSECTION",
    "B1_SAFETYSIGN", "B2_SURFACELINEMARK", "B3_SURFACEMARK",
    "C1_TRAFFICLIGHT", "C3_VEHICLEPROTECTIONSAFETY",
    "C5_HEIGHTBARRIER", "C6_POSTPOINT",
]


def shp_header(shp_path: Path):
    """Return (n_records, bbox_xyzm) using the shapefile main header (.shp).
    Bbox is (xmin, ymin, xmax, ymax, zmin, zmax). Falls back to (None, None) if absent.
    Avoids decoding individual geometries.
    """
    try:
        size = shp_path.stat().st_size
    except FileNotFoundError:
        return None, None
    if size < 100:
        return None, None
    with shp_path.open("rb") as f:
        header = f.read(100)
    if len(header) < 100:
        return None, None
    file_length_words = struct.unpack(">i", header[24:28])[0]  # 16-bit words
    # No record-count field in the header; we count via the index file (.shx)
    shx = shp_path.with_suffix(".shx")
    n_records = None
    if shx.exists():
        n_records = (shx.stat().st_size - 100) // 8
    xmin, ymin, xmax, ymax = struct.unpack("<dddd", header[36:68])
    zmin, zmax = struct.unpack("<dd", header[68:84])
    bbox = (xmin, ymin, xmax, ymax, zmin, zmax)
    return n_records, bbox


# ── GNSS-INS .ie.txt parsing ─────────────────────────────────────────────────


_DMS_RE = re.compile(r"\s*(-?)\s*(\d+)\s+(\d+)\s+(\d+(?:\.\d+)?)")


def _dms_to_deg(s: str) -> float:
    m = _DMS_RE.match(s)
    if not m:
        return float("nan")
    sign = -1.0 if m.group(1) == "-" else 1.0
    d, mn, sec = int(m.group(2)), int(m.group(3)), float(m.group(4))
    return sign * (d + mn / 60.0 + sec / 3600.0)


def _dms_split_to_deg(d: str, m: str, s: str) -> float:
    df = float(d)
    sign = -1.0 if df < 0 else 1.0
    return sign * (abs(df) + float(m) / 60.0 + float(s) / 3600.0)


def parse_gnss_data_line(line: str):
    """Parse a single GNSS .ie.txt data line via whitespace tokens.

    Columns (post-header rows): GPSTime, lon_d, lon_m, lon_s, lat_d, lat_m,
    lat_s, h_ell, roll, pitch, heading, ...
    """
    tokens = line.split()
    if len(tokens) < 11:
        return None
    try:
        t = float(tokens[0])
    except ValueError:
        return None
    try:
        lon = _dms_split_to_deg(tokens[1], tokens[2], tokens[3])
        lat = _dms_split_to_deg(tokens[4], tokens[5], tokens[6])
        h = float(tokens[7])
    except (ValueError, IndexError):
        return None
    if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
        return None
    return {"t": t, "lon": lon, "lat": lat, "h_ell": h}


def first_gnss_data(path: Path):
    with path.open("r", errors="ignore") as f:
        for line in f:
            d = parse_gnss_data_line(line)
            if d is not None:
                return d
    return None


def last_gnss_data(path: Path, tail_bytes: int = 65536):
    size = path.stat().st_size
    start = max(0, size - tail_bytes)
    with path.open("rb") as f:
        f.seek(start)
        data = f.read().decode("utf-8", errors="ignore")
    last = None
    for line in data.splitlines():
        d = parse_gnss_data_line(line)
        if d is not None:
            last = d
    return last


def estimate_gnss_count(path: Path) -> int | None:
    """Average bytes-per-line × file-size approximation; fast for huge files."""
    size = path.stat().st_size
    sample_lines = []
    with path.open("rb") as f:
        f.seek(min(size, 4 * 1024 * 1024))  # 4 MB in
        f.readline()
        while len(sample_lines) < 200:
            l = f.readline()
            if not l:
                break
            if parse_gnss_data_line(l.decode("utf-8", errors="ignore")):
                sample_lines.append(len(l))
    if not sample_lines:
        return None
    avg = sum(sample_lines) / len(sample_lines)
    return int(size / avg)


# ── Reprojection helpers ────────────────────────────────────────────────────


def make_transformer():
    from pyproj import Transformer
    return Transformer.from_crs("EPSG:32652", "EPSG:4326", always_xy=True)


# ── Main scan ───────────────────────────────────────────────────────────────


def scan_section(sec_dir: Path, transformer) -> dict:
    name = sec_dir.name
    sec_id = name.split("_", 1)[0] if "_" in name else name
    out = {
        "section": sec_id,
        "folder": name,
        "path": str(sec_dir),
        "hdmap": {},
        "controlpoint": {},
        "gnss_ins": [],
        "meta_xlsx": None,
    }

    hd_dir = sec_dir / HDMAP_VARIANT
    if hd_dir.is_dir():
        layers = {}
        bbox_union = None
        for layer in HDMAP_LAYERS:
            shp = hd_dir / f"{layer}.shp"
            if not shp.exists():
                continue
            n, b = shp_header(shp)
            entry = {"rows": n}
            if b is not None and not (b[0] == b[2] == 0):
                entry["bbox_utm52n"] = [b[0], b[1], b[2], b[3]]
                entry["z_range_m"] = [b[4], b[5]] if b[4] != b[5] else [b[4], b[5]]
                if bbox_union is None:
                    bbox_union = list(b[:4])
                else:
                    bbox_union[0] = min(bbox_union[0], b[0])
                    bbox_union[1] = min(bbox_union[1], b[1])
                    bbox_union[2] = max(bbox_union[2], b[2])
                    bbox_union[3] = max(bbox_union[3], b[3])
            layers[layer] = entry
        out["hdmap"]["variant"] = HDMAP_VARIANT
        out["hdmap"]["crs"] = "EPSG:32652"
        out["hdmap"]["layers"] = layers
        if bbox_union is not None:
            out["hdmap"]["bbox_utm52n"] = bbox_union
            (lon_min, lat_min) = transformer.transform(bbox_union[0], bbox_union[1])
            (lon_max, lat_max) = transformer.transform(bbox_union[2], bbox_union[3])
            out["hdmap"]["bbox_wgs84"] = [lon_min, lat_min, lon_max, lat_max]
            cx_utm = 0.5 * (bbox_union[0] + bbox_union[2])
            cy_utm = 0.5 * (bbox_union[1] + bbox_union[3])
            cx_lon, cx_lat = transformer.transform(cx_utm, cy_utm)
            out["hdmap"]["centroid_wgs84"] = [cx_lon, cx_lat]
            out["hdmap"]["span_m"] = [bbox_union[2] - bbox_union[0],
                                      bbox_union[3] - bbox_union[1]]

    cp_dir = sec_dir / "ControlPoint"
    if cp_dir.is_dir():
        cp_layers = {}
        for shp in sorted(cp_dir.glob("*.shp")):
            n, _ = shp_header(shp)
            cp_layers[shp.stem] = {"rows": n}
        out["controlpoint"]["layers"] = cp_layers

    gnss_dir = sec_dir / "GNSS-INS"
    if gnss_dir.is_dir():
        # Prefer files starting with GNSS-INS_ (canonical naming); record duplicates too.
        for f in sorted(gnss_dir.glob("*.txt")):
            try:
                first = first_gnss_data(f)
                last = last_gnss_data(f)
            except Exception as e:
                first, last = None, None
            est = estimate_gnss_count(f)
            duration_s = None
            if first and last and "t" in first and "t" in last:
                duration_s = round(last["t"] - first["t"], 2)
            out["gnss_ins"].append({
                "file": f.name,
                "size_mb": round(f.stat().st_size / 1024 / 1024, 1),
                "approx_records": est,
                "first_epoch_gpstime": first["t"] if first else None,
                "last_epoch_gpstime": last["t"] if last else None,
                "duration_s": duration_s,
                "first_lon_lat": [first["lon"], first["lat"]] if first else None,
                "last_lon_lat": [last["lon"], last["lat"]] if last else None,
                "first_h_ell": first["h_ell"] if first else None,
            })

    meta_files = sorted(sec_dir.glob("META_*.xlsx"))
    if meta_files:
        out["meta_xlsx"] = meta_files[0].name

    return out


def main():
    transformer = make_transformer()
    sections = []
    for sec_dir in sorted(p for p in ROOT.iterdir() if p.is_dir() and p.name.startswith("SEC")):
        print(f"  scanning {sec_dir.name} ...", file=sys.stderr)
        try:
            sections.append(scan_section(sec_dir, transformer))
        except Exception as e:
            sections.append({
                "section": sec_dir.name.split("_", 1)[0],
                "folder": sec_dir.name,
                "path": str(sec_dir),
                "error": str(e),
            })

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(sections, ensure_ascii=False, indent=2))

    # Markdown report
    lines = []
    lines.append("# G1 Inventory — B110 강남구 (SEC001..SEC034)\n")
    lines.append(f"Source root: `{ROOT}`\n")
    lines.append(f"HD map variant scanned: `{HDMAP_VARIANT}` (CRS EPSG:32652 / UTM52N).\n")
    lines.append(f"Sections discovered: **{len(sections)}**\n\n")

    # Quick CRS / variant note
    lines.append("## Coordinate frames\n")
    lines.append("- HDMap shapefiles ship in EPSG:32652 (WGS84 / UTM zone 52N), 3D linestrings/polygons.\n")
    lines.append("- HDMap_UTMK_정표고 / HDMap_UTMK_타원체고 mirror the same data in EPSG:5179 (Korea 2000 / Unified CS) — kept on disk only as alternates.\n")
    lines.append("- GNSS-INS `.ie.txt` is fixed-width WGS84 (lon/lat in DMS, ellipsoid height).\n\n")

    # Summary table — bbox + centroid + GNSS span
    lines.append("## Per-section summary\n")
    lines.append("| SEC | name | rows(A2) | UTM52N span (m) | centroid lon/lat | GNSS rows~ | duration(s) |\n")
    lines.append("|---|---|---:|---|---|---:|---:|\n")
    for s in sections:
        if "error" in s:
            lines.append(f"| {s['section']} | {s['folder']} | ERR | {s['error']} |  |  |  |\n")
            continue
        a2 = s["hdmap"].get("layers", {}).get("A2_LINK", {}).get("rows")
        span = s["hdmap"].get("span_m")
        cent = s["hdmap"].get("centroid_wgs84")
        gnss = s["gnss_ins"][0] if s["gnss_ins"] else {}
        lines.append(
            f"| {s['section']} | {s['folder'].split('_', 1)[1]} | {a2 or ''} | "
            f"{span[0]:.0f} × {span[1]:.0f} | {cent[0]:.5f}, {cent[1]:.5f} | "
            f"{gnss.get('approx_records') or ''} | {gnss.get('duration_s') or ''} |\n"
            if span and cent else
            f"| {s['section']} | {s['folder'].split('_', 1)[1]} | {a2 or ''} | | | "
            f"{gnss.get('approx_records') or ''} | {gnss.get('duration_s') or ''} |\n"
        )

    # Per-section detail blocks
    lines.append("\n## Per-section detail\n")
    for s in sections:
        lines.append(f"\n### {s['section']} — {s['folder']}\n")
        if "error" in s:
            lines.append(f"- error: {s['error']}\n")
            continue
        hd = s.get("hdmap", {})
        if hd:
            bbox = hd.get("bbox_utm52n")
            wgs = hd.get("bbox_wgs84")
            if bbox:
                lines.append(f"- HDMap UTM52N bbox: ({bbox[0]:.1f}, {bbox[1]:.1f}) → ({bbox[2]:.1f}, {bbox[3]:.1f})\n")
            if wgs:
                lines.append(f"- HDMap WGS84 bbox: ({wgs[0]:.6f}, {wgs[1]:.6f}) → ({wgs[2]:.6f}, {wgs[3]:.6f})\n")
            cent = hd.get("centroid_wgs84")
            if cent:
                lines.append(f"- HDMap centroid lon/lat: ({cent[0]:.6f}, {cent[1]:.6f})\n")
            layers = hd.get("layers", {})
            lines.append("- Layers:\n")
            for name in HDMAP_LAYERS:
                e = layers.get(name)
                if not e:
                    continue
                rows = e.get("rows")
                z = e.get("z_range_m")
                z_str = f", z=[{z[0]:.2f}..{z[1]:.2f}]" if z and (z[0] != z[1]) else ""
                lines.append(f"  - `{name}`: rows={rows}{z_str}\n")
        cp = s.get("controlpoint", {}).get("layers", {})
        if cp:
            cp_str = ", ".join(f"{k}={v['rows']}" for k, v in cp.items())
            lines.append(f"- ControlPoint: {cp_str}\n")
        gnss_list = s.get("gnss_ins", [])
        for g in gnss_list:
            lines.append(
                f"- GNSS `{g['file']}` — size={g['size_mb']} MB, ~{g['approx_records']} rows, "
                f"duration≈{g['duration_s']}s, first=({g['first_lon_lat']}), last=({g['last_lon_lat']})\n"
            )
        meta = s.get("meta_xlsx")
        if meta:
            lines.append(f"- META xlsx: `{meta}`\n")

    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("".join(lines))
    print(f"wrote {OUT_MD} and {OUT_JSON}")


if __name__ == "__main__":
    main()
