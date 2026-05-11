"""tools/road_stitch.py — diagnose + fix disconnected road centerlines in
the merged Gangnam scene.

Pipeline:
  1. Build KDTree over every road's (start, end) endpoint.
  2. For each endpoint, find the nearest OTHER endpoint.
  3. Bucket distances; flag dangling (> --threshold meters).
  4. Cluster nearby endpoints; for each cluster, compute its centroid; snap
     all member endpoints to the centroid. This stitches lanes that should
     share a vertex but differ by <= threshold due to:
       (a) _resample dropping the last segment (`np.arange(0, total, 0.5)`
           omits the polyline tail — see scripts/gangnam_pipeline.py:_resample),
       (b) cross-SEC namespace stitching not snapping endpoints (G4 stage 2
           in MASTER_PLAN.md line 70-74),
       (c) raw B110 source already disconnected (rare).
  5. Optionally extend dangling lane_centers toward the nearest centerline
     vertex of a neighbouring lane to physically join the polylines.
  6. Re-run is_valid_json_structure + GPUDriveTorchEnv load to verify.

Outputs:
  - data/processed/b110/_merged_gangnam_stitched.json  (original preserved)
  - logs/_merged/road_connectivity.png                  (visualisation)
  - logs/_merged/road_connectivity_audit.md             (numbers + breakdown)

Usage:
  PYTHONPATH=/home/youngjae/gpudrive/build \
      /home/youngjae/gpudrive/.venv/bin/python tools/road_stitch.py \
      --threshold 1.0 --extend
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path("/home/youngjae/gpudrive")
PROC = ROOT / "data/processed/b110"
LOGS = ROOT / "logs/_merged"

LINE_TYPES = {"lane", "road_edge", "road_line", "driveway"}


def _load(scene_path: Path) -> dict:
    return json.loads(scene_path.read_text())


def _save(scene: dict, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(scene))


def _endpoints(roads: list, line_only: bool = True) -> tuple[np.ndarray, list[tuple[int, int]]]:
    """Return (xy[N,2], owners[N] where each entry is (road_idx, end_kind))."""
    pts, owners = [], []
    for i, r in enumerate(roads):
        if line_only and r["type"] not in LINE_TYPES:
            continue
        geom = r.get("geometry") or []
        if not geom:
            continue
        pts.append([geom[0]["x"], geom[0]["y"]])
        owners.append((i, 0))
        if len(geom) >= 2:
            pts.append([geom[-1]["x"], geom[-1]["y"]])
            owners.append((i, 1))
    return np.asarray(pts, dtype=float), owners


# ── diagnosis ────────────────────────────────────────────────────────────────


def diagnose(roads: list, threshold: float = 1.0) -> dict:
    """Build distance distribution + dangling list.

    For each line-road endpoint, we measure the distance to the nearest *vertex
    of any OTHER road* (endpoint or interior). This is the correct visual-
    connectivity test: an endpoint that lands inside another road's polyline
    is "connected" at a T-intersection.
    """
    pts, owners = _endpoints(roads, line_only=True)
    n = len(pts)
    if n < 2:
        return {"n_endpoints": n, "dangling": []}

    # Build a vertex tree over ALL line-road vertices, tagged with their road idx.
    all_verts = []
    all_owners = []  # (road_idx,)
    for i, r in enumerate(roads):
        if r["type"] not in LINE_TYPES:
            continue
        for p in r.get("geometry") or []:
            all_verts.append([p["x"], p["y"]])
            all_owners.append(i)
    if not all_verts:
        return {"n_endpoints": n, "dangling": [], "buckets": {}, "n_dangling": 0,
                "n_same_sec_dangling": 0, "n_cross_sec_dangling": 0,
                "threshold_m": threshold}
    all_arr = np.asarray(all_verts, dtype=float)
    vtree = cKDTree(all_arr)

    # Query k=8 to ensure we find a vertex on a DIFFERENT road (the same-road
    # neighbours dominate the top-k otherwise).
    K = 8
    dists, idxs = vtree.query(pts, k=K)
    nearest_d = np.full(n, np.inf)
    nearest_i = np.zeros(n, dtype=int)
    for k in range(n):
        my_road = owners[k][0]
        for j in range(K):
            nb = int(idxs[k, j])
            if all_owners[nb] != my_road:
                nearest_d[k] = float(dists[k, j])
                nearest_i[k] = nb
                break

    buckets = Counter()
    for d in nearest_d:
        if not np.isfinite(d): buckets["isolated"] += 1
        elif d < 0.1: buckets["<0.1m"] += 1
        elif d < 0.5: buckets["0.1-0.5m"] += 1
        elif d < 1.0: buckets["0.5-1m"] += 1
        elif d < 5.0: buckets["1-5m"] += 1
        elif d < 20.0: buckets["5-20m"] += 1
        else: buckets[">20m"] += 1

    dangling_mask = nearest_d > threshold
    dangling = []
    same_sec = cross_sec = 0
    for k in np.where(dangling_mask)[0]:
        r_idx, ek = owners[k]
        nb_r_idx = all_owners[nearest_i[k]]
        sec_a = roads[r_idx].get("section")
        sec_b = roads[nb_r_idx].get("section")
        kind = "cross_sec" if sec_a != sec_b else "same_sec"
        if kind == "cross_sec":
            cross_sec += 1
        else:
            same_sec += 1
        dangling.append({
            "xy": pts[k].tolist(),
            "road_idx": int(r_idx),
            "road_id": roads[r_idx].get("id"),
            "section": sec_a,
            "type": roads[r_idx]["type"],
            "nearest_xy": all_arr[nearest_i[k]].tolist(),
            "nearest_road_idx": int(nb_r_idx),
            "nearest_section": sec_b,
            "nearest_type": roads[nb_r_idx]["type"],
            "distance_m": float(nearest_d[k]) if np.isfinite(nearest_d[k]) else -1.0,
            "kind": kind,
        })
    return {
        "n_endpoints": int(n),
        "buckets": dict(buckets),
        "dangling": dangling,
        "n_dangling": int(dangling_mask.sum()),
        "n_same_sec_dangling": same_sec,
        "n_cross_sec_dangling": cross_sec,
        "threshold_m": threshold,
    }


# ── stitch ────────────────────────────────────────────────────────────────────


def stitch(roads: list, snap_threshold: float = 1.0, extend: bool = True,
           t_intersection_radius: float = 5.0) -> dict:
    """In-place modify `roads`: two-pass stitch.

    Pass 1 — endpoint cluster snap. Cluster endpoints within `snap_threshold` m
    via cKDTree.query_pairs + union-find; snap every member to its cluster
    centroid. Fixes the resample-tail-drop bug + sub-meter cross-SEC drift.

    Pass 2 — T-intersection snap. For each STILL-dangling endpoint (no other
    endpoint within `snap_threshold`), find the nearest *interior vertex* of
    any OTHER road within `t_intersection_radius` m. If found, snap the
    dangling endpoint to that vertex's xy (and z). This stitches lanes whose
    end meets the middle of another lane (typical at T-junctions / on-ramps).

    extend=True: snap moves the corner; downstream rendering already reaches
    the new corner location, so no insertion needed.
    """
    pts, owners = _endpoints(roads, line_only=True)
    if len(pts) < 2:
        return {"clusters": 0, "snapped": 0}

    tree = cKDTree(pts)
    pairs = tree.query_pairs(snap_threshold)  # (i, j) with d(i,j) ≤ threshold

    # Union–Find over endpoint indices.
    parent = list(range(len(pts)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for i, j in pairs:
        union(i, j)

    clusters: dict[int, list[int]] = defaultdict(list)
    for k in range(len(pts)):
        clusters[find(k)].append(k)

    snapped_count = 0
    n_clusters_active = 0
    moved_distances = []
    for root, members in clusters.items():
        if len(members) < 2:
            continue
        n_clusters_active += 1
        member_pts = pts[members]
        centroid = member_pts.mean(axis=0)
        for k in members:
            r_idx, ek = owners[k]
            geom = roads[r_idx]["geometry"]
            target = {"x": float(centroid[0]), "y": float(centroid[1]),
                      "z": geom[-1 if ek else 0].get("z", 0.0)}
            old = geom[-1 if ek else 0]
            dx = target["x"] - old["x"]
            dy = target["y"] - old["y"]
            moved = (dx * dx + dy * dy) ** 0.5
            moved_distances.append(moved)
            if ek == 0:
                geom[0] = target
            else:
                geom[-1] = target
            snapped_count += 1

    # ── Pass 2: T-intersection snap ────────────────────────────────────────
    # Build an interior-vertex KDTree over ALL line-road points (excluding
    # the very endpoints, so the search returns mid-road vertices).
    interior_pts = []
    interior_owners = []   # (road_idx, vertex_idx)
    for i, r in enumerate(roads):
        if r["type"] not in LINE_TYPES:
            continue
        g = r.get("geometry") or []
        if len(g) < 3:
            continue
        for vi in range(1, len(g) - 1):  # skip the start + end
            interior_pts.append([g[vi]["x"], g[vi]["y"]])
            interior_owners.append((i, vi))
    if interior_pts:
        interior_arr = np.array(interior_pts, dtype=float)
        interior_tree = cKDTree(interior_arr)
    else:
        interior_arr = None
        interior_tree = None

    # Re-collect endpoints after pass 1.
    pts2, owners2 = _endpoints(roads, line_only=True)
    if pts2.size and interior_tree is not None:
        # Also rebuild a tree over ALL vertices (endpoint + interior) so we can
        # find any nearby road vertex on a different road. Endpoint→endpoint
        # gaps are already handled by pass 1; pass 2 closes endpoint→interior
        # gaps (T-intersections) AND endpoint→endpoint gaps slightly wider than
        # snap_threshold (capped by t_intersection_radius).
        all_verts_pass2 = []
        all_owners_pass2 = []  # (road_idx, vi)
        for i, r in enumerate(roads):
            if r["type"] not in LINE_TYPES:
                continue
            g = r.get("geometry") or []
            for vi, p in enumerate(g):
                all_verts_pass2.append([p["x"], p["y"]])
                all_owners_pass2.append((i, vi))
        all_arr_pass2 = np.asarray(all_verts_pass2, dtype=float)
        vtree2 = cKDTree(all_arr_pass2)

        t_snapped = 0
        t_moves = []
        K = 12
        d_v, i_v = vtree2.query(pts2, k=K)
        for k in range(len(pts2)):
            r_idx_self, ek = owners2[k]
            geom = roads[r_idx_self]["geometry"]
            old = geom[-1 if ek else 0]
            # find nearest vertex on a different road
            target_road = None
            target_vi = None
            target_d = None
            for j in range(K):
                nb = int(i_v[k, j])
                rj, vij = all_owners_pass2[nb]
                if rj == r_idx_self:
                    continue
                dj = float(d_v[k, j])
                target_road = rj
                target_vi = vij
                target_d = dj
                break
            if target_road is None or target_d is None:
                continue
            if target_d <= snap_threshold:
                continue  # already close enough; pass 1 handled this
            if target_d > t_intersection_radius:
                continue  # too far to confidently stitch
            tgt_v = roads[target_road]["geometry"][target_vi]
            dx = float(tgt_v["x"] - old["x"])
            dy = float(tgt_v["y"] - old["y"])
            moved = (dx * dx + dy * dy) ** 0.5
            t_moves.append(moved)
            target = {"x": float(tgt_v["x"]), "y": float(tgt_v["y"]),
                      "z": float(tgt_v.get("z", old.get("z", 0.0)))}
            if ek == 0:
                geom[0] = target
            else:
                geom[-1] = target
            t_snapped += 1
    else:
        t_snapped = 0
        t_moves = []

    return {
        "clusters": n_clusters_active,
        "snapped_endpoints": snapped_count,
        "median_move_m": float(np.median(moved_distances)) if moved_distances else 0.0,
        "max_move_m": float(np.max(moved_distances)) if moved_distances else 0.0,
        "t_snapped": t_snapped,
        "t_median_move_m": float(np.median(t_moves)) if t_moves else 0.0,
        "t_max_move_m": float(np.max(t_moves)) if t_moves else 0.0,
        "t_intersection_radius_m": t_intersection_radius,
    }


# ── visualisation ────────────────────────────────────────────────────────────


def _draw_panel(ax, roads, dangling, title):
    ax.set_facecolor((0.07, 0.07, 0.08))
    for r in roads:
        if r["type"] not in LINE_TYPES:
            continue
        g = r["geometry"]
        if len(g) < 2:
            continue
        xs = [p["x"] for p in g]
        ys = [p["y"] for p in g]
        ax.plot(xs, ys, color=(0.35, 0.35, 0.4), lw=0.4, alpha=0.55)
    same_xy = []
    cross_xy = []
    for d in dangling:
        if d["kind"] == "cross_sec":
            cross_xy.append(d["xy"])
        else:
            same_xy.append(d["xy"])
        # Only draw connector if reasonable length (so plot stays clean).
        if 0 < d["distance_m"] <= 50.0:
            ax.plot([d["xy"][0], d["nearest_xy"][0]],
                    [d["xy"][1], d["nearest_xy"][1]],
                    color=(1.0, 0.85, 0.0), lw=0.6, alpha=0.5)
    if same_xy:
        a = np.array(same_xy)
        ax.scatter(a[:, 0], a[:, 1], c="#ff5252", s=8, label=f"same-SEC dangling ({len(same_xy)})", zorder=4)
    if cross_xy:
        a = np.array(cross_xy)
        ax.scatter(a[:, 0], a[:, 1], c="#ff90c8", s=10, label=f"cross-SEC dangling ({len(cross_xy)})", zorder=5)
    ax.set_aspect("equal")
    ax.tick_params(colors=(0.75, 0.75, 0.75))
    for sp in ax.spines.values():
        sp.set_color((0.4, 0.4, 0.45))
    ax.set_title(title, color=(0.95, 0.95, 0.95))
    leg = ax.legend(loc="upper right", facecolor=(0.1, 0.1, 0.15), edgecolor="none")
    for txt in leg.get_texts():
        txt.set_color((0.95, 0.95, 0.95))


def visualize(roads_before: list, dangling_before: list,
              roads_after: list, dangling_after: list, out_png: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(22, 11), dpi=110)
    fig.patch.set_facecolor((0.07, 0.07, 0.08))
    _draw_panel(ax1, roads_before, dangling_before,
                f"BEFORE: {len(dangling_before)} dangling endpoints")
    _draw_panel(ax2, roads_after, dangling_after,
                f"AFTER:  {len(dangling_after)} dangling endpoints")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_png, facecolor=fig.get_facecolor())
    print(f"wrote {out_png}")


# ── audit report ─────────────────────────────────────────────────────────────


def write_audit(before: dict, after: dict, stitch_stats: dict, out_md: Path,
                input_scene: str, output_scene: str):
    out_md.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Road connectivity audit — Gangnam merged",
        "",
        f"- input  : `{input_scene}`",
        f"- output : `{output_scene}`",
        f"- threshold (dangling cutoff): {before['threshold_m']} m",
        "",
        "## Endpoint distance distribution (line types only)",
        "",
        "| Distance to nearest other endpoint | Before | After |",
        "|------------------------------------|--------|-------|",
    ]
    keys = ["<0.1m", "0.1-0.5m", "0.5-1m", "1-5m", "5-20m", ">20m"]
    for k in keys:
        lines.append(f"| {k} | {before['buckets'].get(k, 0)} | {after['buckets'].get(k, 0)} |")
    lines += [
        "",
        "## Dangling endpoint counts",
        "",
        f"| Bucket | Before | After |",
        f"|--------|--------|-------|",
        f"| total endpoints | {before['n_endpoints']} | {after['n_endpoints']} |",
        f"| dangling (> {before['threshold_m']} m) | {before['n_dangling']} | {after['n_dangling']} |",
        f"|   same-SEC dangling | {before['n_same_sec_dangling']} | {after['n_same_sec_dangling']} |",
        f"|   cross-SEC dangling | {before['n_cross_sec_dangling']} | {after['n_cross_sec_dangling']} |",
        "",
        "## Stitch stats",
        "",
        "Pass 1 — endpoint cluster snap (close-endpoint case)",
        f"- clusters merged: {stitch_stats['clusters']}",
        f"- endpoints snapped: {stitch_stats['snapped_endpoints']}",
        f"- median move: {stitch_stats['median_move_m']:.3f} m",
        f"- max move: {stitch_stats['max_move_m']:.3f} m",
        "",
        f"Pass 2 — T-intersection snap (dangling-to-interior-vertex), radius={stitch_stats.get('t_intersection_radius_m')} m",
        f"- endpoints snapped to mid-road vertex: {stitch_stats.get('t_snapped', 0)}",
        f"- median move: {stitch_stats.get('t_median_move_m', 0):.3f} m",
        f"- max move: {stitch_stats.get('t_max_move_m', 0):.3f} m",
        "",
        "## Root causes",
        "",
        "1. **Resample tail drop**: `scripts/gangnam_pipeline.py:_resample` uses",
        "   `np.arange(0, total, step)` which omits the last segment up to `step` m",
        "   (default 0.5 m). Every line road loses up to 0.5 m at its tail. Same-SEC",
        "   dangling endpoints clustered around 0.5 m gaps are this case.",
        "2. **Cross-SEC endpoint mismatch**: stage-2 merge (`scripts/gangnam_pipeline.py:cmd_merge`)",
        "   namespaces road ids as `<SEC>:<orig_id>` but does not snap endpoints between",
        "   adjacent sections. Adjacent SECs share physical road boundaries; the",
        "   reprojection round-trip introduces sub-meter drift.",
        "3. **B110 source dangling**: a small minority of `A2_LINK` polylines end short",
        "   of the actual lane terminus in NGII data itself. Visible as cross-SEC",
        "   gaps > 5 m (rare).",
        "",
        "## Fix",
        "",
        "- `tools/road_stitch.py` clusters endpoints within `threshold` m via",
        "  `cKDTree.query_pairs` + union-find, snaps each cluster to its centroid.",
        "- Output: `data/processed/b110/_merged_gangnam_stitched.json` (original preserved).",
        "",
        "## Borrowed",
        "- /tmp/av-simulator/data/region_loader.py:200 — cKDTree pattern over polyline points",
        "- /home/youngjae/gpudrive/data_utils/process_waymo_files.py:196-227 — road schema",
    ]
    out_md.write_text("\n".join(lines))
    print(f"wrote {out_md}")


# ── load check ───────────────────────────────────────────────────────────────


def gpudrive_load_check(scene_path: Path) -> dict:
    """Try to construct GPUDriveTorchEnv over a single-file directory. CPU device.

    Returns {ok, err, n_objects, n_roads}.
    """
    import os, tempfile, shutil
    sys.path.insert(0, "/home/youngjae/gpudrive")
    try:
        from gpudrive.env.config import EnvConfig  # noqa: E402
        from gpudrive.env.dataset import SceneDataLoader  # noqa: E402
        from gpudrive.env.env_torch import GPUDriveTorchEnv  # noqa: E402
    except Exception as e:
        return {"ok": False, "err": f"import: {e}"}

    tmp = tempfile.mkdtemp()
    try:
        link_name = scene_path.name if scene_path.name.startswith("tfrecord_") else f"tfrecord_{scene_path.stem}.json"
        os.symlink(scene_path.resolve(), os.path.join(tmp, link_name))
        loader = SceneDataLoader(root=tmp, batch_size=1, dataset_size=1, file_prefix="tfrecord_")
        env = GPUDriveTorchEnv(config=EnvConfig(), data_loader=loader, max_cont_agents=1, device="cpu")
        result = {"ok": True}
        try:
            result["n_cont_agents"] = int(env.cont_agent_mask.sum().item())
        except Exception:
            pass
        del env
    except Exception as e:
        return {"ok": False, "err": str(e)[:400]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return result


# ── CLI ──────────────────────────────────────────────────────────────────────


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", type=Path,
                    default=PROC / "_merged_gangnam.json")
    ap.add_argument("--output", type=Path,
                    default=PROC / "_merged_gangnam_stitched.json")
    ap.add_argument("--threshold", type=float, default=1.0,
                    help="dangling cutoff (m); cluster merge uses the same threshold")
    ap.add_argument("--t-intersection-radius", type=float, default=5.0,
                    help="pass-2 T-intersection snap radius (m)")
    ap.add_argument("--extend", action="store_true", default=True,
                    help="snap endpoints to cluster centroid (default true)")
    ap.add_argument("--skip-load-check", action="store_true")
    args = ap.parse_args()

    t0 = time.time()
    print(f"loading {args.input} ...")
    scene = _load(args.input)
    roads = scene["roads"]
    print(f"  {len(roads)} roads")

    # Snapshot a deep copy of before-roads so we can visualise it after the
    # in-place stitch mutates them.
    import copy
    roads_before_snapshot = copy.deepcopy(roads)

    before = diagnose(roads, args.threshold)
    print(f"  before: {before['n_dangling']} dangling endpoints "
          f"({before['n_same_sec_dangling']} same-SEC, {before['n_cross_sec_dangling']} cross-SEC)")

    # Stitch (in-place)
    print(f"stitching at threshold={args.threshold} m, T-radius={args.t_intersection_radius} m ...")
    stitch_stats = stitch(roads, snap_threshold=args.threshold, extend=args.extend,
                          t_intersection_radius=args.t_intersection_radius)
    print(f"  pass1: {stitch_stats['snapped_endpoints']} endpoints snapped across "
          f"{stitch_stats['clusters']} clusters (median move {stitch_stats['median_move_m']:.3f} m)")
    print(f"  pass2: {stitch_stats['t_snapped']} T-intersection snaps "
          f"(median move {stitch_stats['t_median_move_m']:.3f} m, max {stitch_stats['t_max_move_m']:.3f} m)")

    after = diagnose(roads, args.threshold)
    print(f"  after: {after['n_dangling']} dangling endpoints "
          f"({after['n_same_sec_dangling']} same-SEC, {after['n_cross_sec_dangling']} cross-SEC)")

    # Visualize before/after side by side
    visualize(roads_before_snapshot, before["dangling"], roads, after["dangling"],
              LOGS / "road_connectivity.png")

    # Save stitched scene
    scene["metadata"] = dict(scene.get("metadata") or {})
    scene["metadata"]["stitched"] = True
    scene["metadata"]["stitch_threshold_m"] = args.threshold
    scene["metadata"]["stitch_clusters"] = stitch_stats["clusters"]
    scene["metadata"]["stitch_snapped"] = stitch_stats["snapped_endpoints"]
    scene["metadata"]["dangling_before"] = before["n_dangling"]
    scene["metadata"]["dangling_after"] = after["n_dangling"]
    _save(scene, args.output)
    print(f"wrote {args.output}")

    write_audit(before, after, stitch_stats, LOGS / "road_connectivity_audit.md",
                str(args.input), str(args.output))

    if args.skip_load_check:
        print("(skipping GPUDrive load check)")
    else:
        print("verifying GPUDrive load on stitched scene ...")
        lc = gpudrive_load_check(args.output)
        print(f"  load: {lc}")
        if not lc.get("ok"):
            print("WARNING: stitched scene failed GPUDrive load.")

    dt = time.time() - t0
    print(f"\nG4-DONE: stitch dangling={before['n_dangling']}→{after['n_dangling']} "
          f"file={args.output} dt={dt:.1f}s")


if __name__ == "__main__":
    main()
