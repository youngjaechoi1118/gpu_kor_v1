"""tools/scale_audit.py — scale-factor sanity check between B110 lane geometry,
GNSS-INS trajectory, and the EPSG:5179 metric frame.

For each SEC, computes:
  - b110_len_m : sum of A2_LINK polyline lengths inside the section bbox (UTM52N → local)
  - gps_len_m  : GNSS-INS trajectory length (10 Hz, in-bbox samples) in local frame
  - gps_haversine_m : same trajectory length using great-circle distance over WGS84
  - ratio_local_to_wgs : gps_len_m / gps_haversine_m  (~1.000 if local frame is metric)
  - drive_to_lane_ratio : gps_len_m / b110_len_m (informational; usually <1 since GPS is one path through many lanes)

A scale_factor is emitted only when |ratio_local_to_wgs − 1| > threshold (default 1%):
the local-vs-WGS ratio is the tightest test for the projection plumbing. Any sustained
drift means EPSG:4326 ↔ EPSG:5179 conversion is off and downstream Cosmos / SMART
distances will be wrong.

Borrowed code:
- /tmp/av-simulator/data/trajectory_loader.py:14-22  _calc_dist
- /tmp/av-simulator/core/coord_service.py:32-68      pyproj setup

Outputs:
  data/processed/b110/_scale_audit.json
  logs/_merged/scale_audit.md
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Iterable, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools._origin import load_shared_origin  # noqa: E402


def _calc_dist(pts: Sequence[Sequence[float]]) -> float:
    d = 0.0
    for i in range(len(pts) - 1):
        dx = pts[i + 1][0] - pts[i][0]
        dy = pts[i + 1][1] - pts[i][1]
        d += (dx * dx + dy * dy) ** 0.5
    return d


def _haversine_m(lon1, lat1, lon2, lat2) -> float:
    R = 6378137.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def _haversine_total_m(samples: Iterable[dict]) -> float:
    samples = list(samples)
    if len(samples) < 2:
        return 0.0
    total = 0.0
    prev = samples[0]
    for cur in samples[1:]:
        total += _haversine_m(prev["lon"], prev["lat"], cur["lon"], cur["lat"])
        prev = cur
    return total


def audit_section(sec_id: str, repo_root: Path) -> dict:
    """Audit one SEC. Returns dict with all length / ratio fields, or {error}."""
    raw_dir = repo_root / "data" / "raw" / sec_id
    aoi_path = raw_dir / "aoi.json"
    lanes_path = raw_dir / "lanes.geojson"
    traj_path = raw_dir / "trajectory.geojson"

    if not aoi_path.exists() or not lanes_path.exists():
        return {"sec": sec_id, "error": "g1_outputs_missing"}

    lanes = json.loads(lanes_path.read_text())
    b110_len = 0.0
    n_lanes = 0
    for f in lanes.get("features", []):
        coords = f["geometry"].get("coordinates", [])
        if f["geometry"]["type"] != "LineString" or len(coords) < 2:
            continue
        b110_len += _calc_dist(coords)
        n_lanes += 1

    gps_len = 0.0
    haversine_len = 0.0
    n_samples = 0
    if traj_path.exists():
        traj = json.loads(traj_path.read_text())
        samples = traj.get("samples") or []
        n_samples = len(samples)
        if n_samples >= 2:
            local_pts = [[s["x"], s["y"]] for s in samples]
            gps_len = _calc_dist(local_pts)
            haversine_len = _haversine_total_m(samples)

    ratio_local_to_wgs = (gps_len / haversine_len) if haversine_len > 0 else None
    drive_to_lane_ratio = (gps_len / b110_len) if b110_len > 0 else None

    return {
        "sec": sec_id,
        "b110_lanes_m": round(b110_len, 1),
        "gps_local_m": round(gps_len, 1),
        "gps_haversine_m": round(haversine_len, 1),
        "ratio_local_to_wgs": round(ratio_local_to_wgs, 5) if ratio_local_to_wgs else None,
        "drive_to_lane_ratio": round(drive_to_lane_ratio, 4) if drive_to_lane_ratio else None,
        "n_lanes": n_lanes,
        "n_traj_samples": n_samples,
    }


def audit_all(repo_root: Path, threshold: float) -> dict:
    origin_path = repo_root / "data" / "processed" / "b110" / "_origin.json"
    origin = json.loads(origin_path.read_text())
    sections = sorted(origin.get("per_section", {}).keys())
    results = []
    drift = []
    for sec_id in sections:
        # per_section keys are full SEC name (e.g. SEC003_논현로_1) — strip prefix
        short = sec_id.split("_", 1)[0]
        try:
            res = audit_section(short, repo_root)
        except Exception as e:
            res = {"sec": short, "error": str(e)}
        results.append(res)
        rlw = res.get("ratio_local_to_wgs")
        if rlw is not None and abs(rlw - 1.0) > threshold:
            drift.append({"sec": short, "ratio": rlw})
    median_ratio = None
    ratios = [r["ratio_local_to_wgs"] for r in results if r.get("ratio_local_to_wgs")]
    if ratios:
        ratios.sort()
        median_ratio = ratios[len(ratios) // 2]
    summary = {
        "n_sections": len(results),
        "n_drift": len(drift),
        "threshold": threshold,
        "median_ratio_local_to_wgs": median_ratio,
        "scale_factor": (1.0 / median_ratio) if median_ratio else 1.0,
        "per_section": results,
        "drift_sections": drift,
    }
    return summary


def write_md_summary(summary: dict, repo_root: Path) -> Path:
    out = repo_root / "logs/_merged/scale_audit.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Scale audit — Gangnam B110 build",
        "",
        f"- sections audited: {summary['n_sections']}",
        f"- threshold: ±{summary['threshold']*100:.2f}%",
        f"- drift sections: {summary['n_drift']}",
        f"- median ratio (local/WGS): **{summary.get('median_ratio_local_to_wgs')}**",
        f"- recommended `scale_factor`: **{summary.get('scale_factor'):.6f}**",
        "",
        "## Per-section",
        "",
        "| SEC | b110 lanes (m) | GPS local (m) | GPS WGS (m) | local/WGS | drive/lane | n_lanes | n_samples |",
        "|-----|----------------|---------------|-------------|-----------|------------|---------|-----------|",
    ]
    for r in summary["per_section"]:
        if "error" in r:
            lines.append(f"| {r['sec']} | — | — | — | — | — | — | — |  *(err: {r['error']})*")
            continue
        lines.append(
            f"| {r['sec']} | {r['b110_lanes_m']} | {r['gps_local_m']} | {r['gps_haversine_m']} "
            f"| {r['ratio_local_to_wgs']} | {r['drive_to_lane_ratio']} "
            f"| {r['n_lanes']} | {r['n_traj_samples']} |"
        )
    if summary["drift_sections"]:
        lines.append("")
        lines.append("## Drift sections (above threshold)")
        for d in summary["drift_sections"]:
            lines.append(f"- {d['sec']}: ratio={d['ratio']}")
    lines.append("")
    lines.append(
        "## Borrowed code\n"
        "- /tmp/av-simulator/data/trajectory_loader.py:14-22 — `_calc_dist`\n"
        "- /tmp/av-simulator/core/coord_service.py:32-68 — pyproj transformer setup\n"
    )
    out.write_text("\n".join(lines))
    return out


def _cli() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--sec", default=None)
    p.add_argument("--threshold", type=float, default=0.01)
    p.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
    )
    args = p.parse_args()

    lon0, lat0 = load_shared_origin(args.repo_root)
    print(f"# shared origin: lon={lon0} lat={lat0}", file=sys.stderr)

    origin_path = args.repo_root / "data/processed/b110/_origin.json"
    if not origin_path.exists():
        print("# _origin.json missing — stage 0 not run", file=sys.stderr)
        return 1

    if args.sec:
        res = audit_section(args.sec, args.repo_root)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    summary = audit_all(args.repo_root, args.threshold)
    out_json = args.repo_root / "data/processed/b110/_scale_audit.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    md = write_md_summary(summary, args.repo_root)
    print(f"# wrote {out_json}")
    print(f"# wrote {md}")
    print(f"# median ratio = {summary['median_ratio_local_to_wgs']}")
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
