"""tools/gps_match.py — lat/lon ↔ local xy ↔ road segment matcher
against the merged Gangnam scene.

Borrowed code:
- /tmp/av-simulator/core/coord_service.py:32-68  EPSG:4326 ↔ EPSG:5179 transformer setup
- /tmp/av-simulator/data/region_loader.py:200    cKDTree pattern over local-XY points
- /home/youngjae/gpudrive/data_utils/process_waymo_files.py:196-227 expected road schema

Usage:
    python tools/gps_match.py --lat-lon 37.499640 127.074659     # forward match
    python tools/gps_match.py --xy 123.4 567.8                   # reverse match
    python tools/gps_match.py --jsonl path/to/coords.jsonl       # batch
    python tools/gps_match.py --csv samples.csv --out match.csv   # CSV batch

Outputs (stdout, JSON one per input or pretty for single):
    {"lon": ..., "lat": ..., "x": ..., "y": ..., "z": ...,
     "road_id": ..., "section": ..., "type": ...,
     "distance_m": ..., "k_nearest": [...]}
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools._origin import load_shared_origin  # noqa: E402


class _Index:
    """Build once: KDTree over every road polyline vertex in the merged scene."""

    def __init__(self, scene_path: Path | None = None):
        repo = Path(__file__).resolve().parent.parent
        self.lon0, self.lat0 = load_shared_origin(repo)
        self._fwd = Transformer.from_crs("EPSG:4326", "EPSG:5179", always_xy=True)
        self._inv = Transformer.from_crs("EPSG:5179", "EPSG:4326", always_xy=True)
        self.e0, self.n0 = self._fwd.transform(self.lon0, self.lat0)

        scene_path = scene_path or repo / "data/processed/b110/_merged_gangnam.json"
        if not scene_path.exists():
            raise FileNotFoundError(scene_path)
        doc = json.loads(scene_path.read_text())
        self.bbox = doc.get("metadata", {}).get("bbox_xy", [0, 0, 0, 0])

        pts, meta = [], []
        for r in doc.get("roads", []):
            for p in r.get("geometry", []):
                pts.append([p["x"], p["y"]])
                meta.append({
                    "road_id": r.get("id"),
                    "type": r.get("type"),
                    "section": r.get("section"),
                    "z": p.get("z", 0.0),
                })
        if not pts:
            raise ValueError("merged scene has no road points")
        self.points = np.asarray(pts, dtype=float)
        self.meta = meta
        self.tree = cKDTree(self.points)

    def wgs84_to_local(self, lon: float, lat: float) -> tuple[float, float]:
        e, n = self._fwd.transform(lon, lat)
        return e - self.e0, n - self.n0

    def local_to_wgs84(self, x: float, y: float) -> tuple[float, float]:
        return self._inv.transform(self.e0 + x, self.n0 + y)

    def match(self, x: float, y: float, k: int = 5) -> dict:
        dists, idxs = self.tree.query([x, y], k=k)
        if k == 1:
            dists, idxs = [float(dists)], [int(idxs)]
        else:
            dists = [float(d) for d in dists]
            idxs = [int(i) for i in idxs]
        nearest = self.meta[idxs[0]]
        np_pt = self.points[idxs[0]]
        lon, lat = self.local_to_wgs84(np_pt[0], np_pt[1])
        return {
            "input_xy": [round(float(x), 3), round(float(y), 3)],
            "matched_xy": [round(float(np_pt[0]), 3), round(float(np_pt[1]), 3)],
            "matched_lonlat": [round(lon, 7), round(lat, 7)],
            "distance_m": round(dists[0], 3),
            "z_m": round(nearest["z"], 3),
            "road_id": nearest["road_id"],
            "road_type": nearest["type"],
            "section": nearest["section"],
            "k_nearest": [
                {"d_m": round(d, 3),
                 "road_id": self.meta[i]["road_id"],
                 "type": self.meta[i]["type"],
                 "section": self.meta[i]["section"]}
                for d, i in zip(dists, idxs)
            ],
        }


def match_point(lon: float, lat: float, idx: _Index | None = None) -> dict:
    """Project (lon, lat) → nearest road segment in the merged Gangnam map."""
    idx = idx or _Index()
    x, y = idx.wgs84_to_local(lon, lat)
    res = idx.match(x, y)
    res["input_lonlat"] = [round(lon, 7), round(lat, 7)]
    return res


def reverse_match(x: float, y: float, idx: _Index | None = None) -> dict:
    """Reverse: (local x, y) → (lon, lat) plus nearest road segment."""
    idx = idx or _Index()
    res = idx.match(x, y)
    lon, lat = idx.local_to_wgs84(x, y)
    res["input_lonlat"] = [round(lon, 7), round(lat, 7)]
    return res


def _cli() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--lat-lon", nargs=2, type=float, metavar=("LAT", "LON"))
    g.add_argument("--xy", nargs=2, type=float, metavar=("X", "Y"))
    g.add_argument("--jsonl", type=Path)
    g.add_argument("--csv", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument(
        "--scene",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data/processed/b110/_merged_gangnam.json",
    )
    p.add_argument("--k", type=int, default=5)
    args = p.parse_args()

    if not args.scene.exists():
        print(f"# scene not yet built ({args.scene}); skeleton exit 0", file=sys.stderr)
        return 0

    idx = _Index(args.scene)

    if args.lat_lon is not None:
        lat, lon = args.lat_lon
        print(json.dumps(match_point(lon=lon, lat=lat, idx=idx), indent=2, ensure_ascii=False))
        return 0
    if args.xy is not None:
        x, y = args.xy
        print(json.dumps(reverse_match(x=x, y=y, idx=idx), indent=2, ensure_ascii=False))
        return 0

    out_writer = None
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        out_f = args.out.open("w")
    else:
        out_f = sys.stdout

    try:
        if args.jsonl is not None:
            for line in args.jsonl.read_text().splitlines():
                line = line.strip()
                if not line:
                    continue
                d = json.loads(line)
                if "lat" in d and "lon" in d:
                    res = match_point(d["lon"], d["lat"], idx)
                elif "x" in d and "y" in d:
                    res = reverse_match(d["x"], d["y"], idx)
                else:
                    continue
                print(json.dumps(res), file=out_f)
        elif args.csv is not None:
            rows = list(csv.DictReader(args.csv.open()))
            results = []
            for r in rows:
                if "lat" in r and "lon" in r:
                    res = match_point(float(r["lon"]), float(r["lat"]), idx)
                elif "x" in r and "y" in r:
                    res = reverse_match(float(r["x"]), float(r["y"]), idx)
                else:
                    continue
                merged = {**r, **{f"match_{k}": v for k, v in res.items() if k != "k_nearest"}}
                results.append(merged)
            if results:
                if args.out:
                    w = csv.DictWriter(out_f, fieldnames=list(results[0].keys()))
                    w.writeheader()
                    w.writerows(results)
                else:
                    for o in results:
                        print(json.dumps(o), file=out_f)
    finally:
        if args.out:
            out_f.close()
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
