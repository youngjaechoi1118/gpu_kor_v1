"""Stage-0 helper: scan all SECxxx A2_LINK shapefiles, compute the union bbox,
and write the WGS84 centroid to data/processed/b110/_origin.json.

Source: AV-Simulator's region_loader._do_load uses a 200 m margin around the
trajectory bbox (data/region_loader.py:92-94). Here we use the bare union bbox
since SECxxx folders already cover the full Gangnam corridor.
"""
import json
from pathlib import Path

import geopandas as gpd
from pyproj import Transformer

ROOT = Path("/home/youngjae/Downloads/(B110)정밀도로지도_서울특별시_강남구 (4)")
OUT_DIR = Path("/home/youngjae/gpudrive/data/processed/b110")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# UTM52N (EPSG:32652) per .prj. AV-Simulator core/coord_service.py:33.
to_wgs = Transformer.from_crs("EPSG:32652", "EPSG:4326", always_xy=True)
to_5179 = Transformer.from_crs("EPSG:32652", "EPSG:5179", always_xy=True)

per_sec = {}
xmin = ymin = float("inf")
xmax = ymax = float("-inf")

for sec_dir in sorted(p for p in ROOT.iterdir() if p.name.startswith("SEC")):
    a2 = sec_dir / "HDMap_UTM52N_타원체고" / "A2_LINK.shp"
    if not a2.exists():
        per_sec[sec_dir.name] = {"error": "missing A2_LINK.shp"}
        continue
    try:
        gdf = gpd.read_file(a2)
    except Exception as e:
        per_sec[sec_dir.name] = {"error": str(e)}
        continue
    bx = gdf.total_bounds  # minx, miny, maxx, maxy in UTM52N
    per_sec[sec_dir.name] = {
        "utm52n_bbox": [float(bx[0]), float(bx[1]), float(bx[2]), float(bx[3])],
        "n_links": int(len(gdf)),
    }
    xmin, xmax = min(xmin, bx[0]), max(xmax, bx[2])
    ymin, ymax = min(ymin, bx[1]), max(ymax, bx[3])

cx_utm = (xmin + xmax) / 2.0
cy_utm = (ymin + ymax) / 2.0
lon0, lat0 = to_wgs.transform(cx_utm, cy_utm)
e0_5179, n0_5179 = to_5179.transform(cx_utm, cy_utm)

origin = {
    "lon": float(lon0),
    "lat": float(lat0),
    "utm52n_centroid": [float(cx_utm), float(cy_utm)],
    "epsg5179_centroid": [float(e0_5179), float(n0_5179)],
    "union_utm52n_bbox": [float(xmin), float(ymin), float(xmax), float(ymax)],
    "n_sections": sum(1 for v in per_sec.values() if "error" not in v),
    "per_section": per_sec,
    "crs_source": "EPSG:32652 (UTM52N) per HDMap_UTM52N_타원체고/*.prj",
}

(OUT_DIR / "_origin.json").write_text(json.dumps(origin, indent=2, ensure_ascii=False))
print(f"wrote {OUT_DIR/'_origin.json'}")
print(f"  shared_origin lon={lon0:.6f} lat={lat0:.6f}")
print(f"  union span ≈ {xmax-xmin:.0f} m × {ymax-ymin:.0f} m, {origin['n_sections']}/34 sections")
