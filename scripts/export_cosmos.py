"""Stage 4: G5 cosmos-hdmap-exporter.

Render Cosmos Transfer v3 6-camera HDMap + bbox conditioning frames for each
SEC trajectory played against the merged Gangnam HDMap. 20-second chunks, 10 Hz.

Borrowed verbatim:
- /tmp/av-simulator/export/cosmos_v3.py:14-235 — V3_HDMAP / V3_BBOX colors,
  COSMOS_CAM_NAMES, projection algorithm.
- Stub camera rig: scripts/cosmos_camera_renderer.py (this repo) — neutral
  1920×1536 90° HFOV pinhole at z=1.5 m, 6-cam ring per agent spec.

Output:
  data/processed/cosmos/<SEC | _merged>/cosmos_v3/{hdmap,bbox,combined}/<cam>/<frame>.jpg
  + chunk_meta.json describing per-chunk start_pose, end_pose, sec.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cosmos_camera_renderer import DEFAULT_6CAM_RIG, CAM_INTRINSICS, compute_world_to_cam

ROOT = Path("/home/youngjae/gpudrive")
PROC = ROOT / "data/processed/b110"
COSMOS_OUT = ROOT / "data/processed/cosmos"
RAW = ROOT / "data/raw"

# Cosmos v3 color scheme — verbatim from /tmp/av-simulator/export/cosmos_v3.py:14-24.
V3_HDMAP = {
    "lane":       (249, 183, 98),    # was lane_line in AV-Sim; we use GPUDrive type
    "road_edge":  (232,   1, 253),
    "road_line":  (255, 255, 255),
    "stop_sign":  ( 59, 179, 108),
    "crosswalk":  (255,  93, 139),
    "speed_bump": (255,  93, 139),
    "driveway":   (180, 180, 180),
}
V3_BBOX = {
    "vehicle":    {"dark": (136, 46,   0), "light": (255, 206, 126)},
    "pedestrian": {"dark": ( 62,  0, 148), "light": (171, 124, 255)},
    "cyclist":    {"dark": ( 62,  0, 148), "light": (171, 124, 255)},
}
# Map our 6 cams → Cosmos Transfer v3 7-cam folder layout (front duplicates into wide+tele).
COSMOS_CAM_NAMES = {
    "front":       ["front_wide", "front_tele"],
    "front_right": ["cross_right"],
    "rear_right":  ["rear_right"],
    "rear":        ["rear"],
    "rear_left":   ["rear_left"],
    "front_left":  ["cross_left"],
}

CHUNK_S = 20.0
HZ = 10
CHUNK_LEN = int(CHUNK_S * HZ)  # 200


def _project_lines(img, lines, w2c, K, color, max_dist):
    """Project hdmap polylines to 2D and draw."""
    cam_w, cam_h = img.shape[1], img.shape[0]
    md2 = max_dist * max_dist
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
    for elem in lines:
        pts3d = elem.get("geometry", [])
        if len(pts3d) < 2:
            continue
        # Quick distance filter: skip if midpoint > max_dist from camera center.
        pmid = pts3d[len(pts3d) // 2]
        # Camera origin = column of -R^T t in world, but easier: cam_center = -R^T t.
        # We don't have it here cheaply; use w2c to test the midpoint directly.
        mid_h = np.array([pmid["x"], pmid["y"], pmid.get("z", 0.0), 1.0])
        if (w2c @ mid_h)[2] < -max_dist:
            continue
        pts = np.array([[p["x"], p["y"], p.get("z", 0.0)] for p in pts3d])
        ones = np.ones((len(pts), 1))
        pts_h = np.hstack([pts, ones])
        cam_pts = (w2c @ pts_h.T).T
        valid = cam_pts[:, 2] > 0.5
        if not np.any(valid):
            continue
        z = np.where(valid, cam_pts[:, 2], 1.0)
        px = (fx * cam_pts[:, 0] / z + cx).astype(int)
        py = (fy * cam_pts[:, 1] / z + cy).astype(int)
        for i in range(len(pts) - 1):
            if not (valid[i] and valid[i + 1]):
                continue
            p0 = (int(px[i]), int(py[i]))
            p1 = (int(px[i + 1]), int(py[i + 1]))
            if (0 <= p0[0] < cam_w and 0 <= p0[1] < cam_h
                    and 0 <= p1[0] < cam_w and 0 <= p1[1] < cam_h):
                cv2.line(img, p0, p1, color, 2, cv2.LINE_AA)


def _project_bboxes(img, npcs, w2c, K):
    """Project 3D NPC bboxes' edges (cosmos_v3.py:177-222 verbatim)."""
    cam_w, cam_h = img.shape[1], img.shape[0]
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
    for npc in npcs:
        npc_type = npc.get("type", "vehicle")
        bbox_colors = V3_BBOX.get(npc_type, V3_BBOX["vehicle"])
        nx, ny, nz = npc["translation"]
        nyaw = npc["yaw_rad"]
        if npc_type == "pedestrian":
            hl, hw, hh = 0.25, 0.2, 0.875
        elif npc_type == "cyclist":
            hl, hw, hh = 1.0, 0.4, 0.875
        else:
            hl, hw, hh = 2.3, 0.925, 0.725
        c_y, s_y = math.cos(nyaw), math.sin(nyaw)
        corners = []
        for dz in [0, hh * 2]:
            for dl, dw in [(-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw)]:
                rx = dl * c_y - dw * s_y + nx
                ry = dl * s_y + dw * c_y + ny
                corners.append([rx, ry, nz + dz])
        corners = np.array(corners, dtype=np.float64)
        cam_c = (w2c @ np.hstack([corners, np.ones((8, 1))]).T).T
        vis = cam_c[:, 2] > 0.5
        if not np.any(vis):
            continue
        z = np.where(vis, cam_c[:, 2], 1.0)
        cpx = (fx * cam_c[:, 0] / z + cx).astype(int)
        cpy = (fy * cam_c[:, 1] / z + cy).astype(int)
        edges = [(0, 1), (1, 2), (2, 3), (3, 0),
                 (4, 5), (5, 6), (6, 7), (7, 4),
                 (0, 4), (1, 5), (2, 6), (3, 7)]
        for ei, (a, b) in enumerate(edges):
            if not (vis[a] and vis[b]):
                continue
            p0 = (int(cpx[a]), int(cpy[a]))
            p1 = (int(cpx[b]), int(cpy[b]))
            color = bbox_colors["dark"] if ei < 4 else bbox_colors["light"]
            if (0 <= p0[0] < cam_w and 0 <= p0[1] < cam_h
                    and 0 <= p1[0] < cam_w and 0 <= p1[1] < cam_h):
                cv2.line(img, p0, p1, color, 2, cv2.LINE_AA)


def _frames_from_traj(samples: list, hdmap_lines: list) -> list[dict]:
    """Convert 10 Hz GNSS-INS samples → per-frame dicts the renderer needs."""
    frames = []
    for s in samples:
        yaw = math.radians(90.0 - s.get("heading_deg", 0.0))  # match cmd_scene
        frames.append({
            "translation": [s["x"], s["y"], s.get("z", 0.0)],
            "yaw_rad": yaw,
            "npcs": [],
        })
    return frames


def export_section(sec_id: str, hdmap_lines: list, max_chunks: int | None = None,
                   stride: int = 1, cam_w: int | None = None, cam_h: int | None = None,
                   max_frames_per_chunk: int | None = None):
    """Render Cosmos v3 frames for one SEC's trajectory.

    max_chunks: cap chunks (debug). None → all.
    stride: only emit every Nth frame (1 = full 10 Hz, 5 = 2 Hz). Used to keep
    the merged Gangnam render under a few hours.
    cam_w/h: override resolution (default 1920×1536 per Cosmos v3 spec).
    max_frames_per_chunk: optional hard cap (default = CHUNK_LEN=200).
    """
    traj_path = RAW / sec_id / "trajectory.geojson"
    if not traj_path.exists():
        return {"sec": sec_id, "ok": False, "err": "no trajectory.geojson"}
    samples = (json.loads(traj_path.read_text()).get("samples") or [])
    if not samples:
        return {"sec": sec_id, "ok": False, "err": "empty samples"}
    samples = samples[::stride]
    frames = _frames_from_traj(samples, hdmap_lines)

    out_dir = COSMOS_OUT / sec_id / "cosmos_v3"
    hdmap_dir = out_dir / "hdmap"
    bbox_dir = out_dir / "bbox"
    combined_dir = out_dir / "combined"
    if cam_w is None or cam_h is None:
        cam_w, cam_h = 1920, 1536
    chunk_len = max_frames_per_chunk if max_frames_per_chunk is not None else CHUNK_LEN
    n_chunks_total = (len(frames) + chunk_len - 1) // chunk_len
    n_chunks = n_chunks_total if max_chunks is None else min(max_chunks, n_chunks_total)
    chunk_meta = []
    n_written = 0
    for chunk_i in range(n_chunks):
        start = chunk_i * chunk_len
        end = min(start + chunk_len, len(frames))
        chunk_meta.append({"chunk": chunk_i, "start_pose": start, "end_pose": end,
                            "sec": sec_id})
        for fi in range(start, end):
            frame = frames[fi]
            ego_t = frame["translation"]
            ego_yaw = frame["yaw_rad"]
            npcs = frame.get("npcs", [])
            for cam_def in DEFAULT_6CAM_RIG:
                # Scale intrinsics from the spec 1920x1536 → actual cam_w x cam_h.
                base = CAM_INTRINSICS[cam_def["name"]]
                sx, sy = cam_w / 1920.0, cam_h / 1536.0
                intr = {"fx": base["fx"] * sx, "fy": base["fy"] * sy,
                        "cx": base["cx"] * sx, "cy": base["cy"] * sy}
                K, w2c = compute_world_to_cam(ego_t, ego_yaw, cam_def, intr)
                img_hdmap = np.zeros((cam_h, cam_w, 3), dtype=np.uint8)
                img_bbox = np.zeros_like(img_hdmap)
                # Group elements by GPUDrive type, draw each batch in its v3 color.
                by_type: dict[str, list] = {}
                for el in hdmap_lines:
                    by_type.setdefault(el["type"], []).append(el)
                for tname, elems in by_type.items():
                    color = V3_HDMAP.get(tname)
                    if color is None:
                        continue
                    _project_lines(img_hdmap, elems, w2c, K, color, max_dist=80.0)
                _project_bboxes(img_bbox, npcs, w2c, K)

                combined = cv2.add(img_hdmap, img_bbox)
                for cn in COSMOS_CAM_NAMES.get(cam_def["name"], [cam_def["name"]]):
                    for chan_dir in (hdmap_dir, bbox_dir, combined_dir):
                        (chan_dir / cn).mkdir(parents=True, exist_ok=True)
                    cv2.imwrite(str(hdmap_dir / cn / f"{fi:06d}.jpg"), img_hdmap,
                                [cv2.IMWRITE_JPEG_QUALITY, 75])
                    cv2.imwrite(str(bbox_dir / cn / f"{fi:06d}.jpg"), img_bbox,
                                [cv2.IMWRITE_JPEG_QUALITY, 75])
                    cv2.imwrite(str(combined_dir / cn / f"{fi:06d}.jpg"), combined,
                                [cv2.IMWRITE_JPEG_QUALITY, 75])
            n_written += 1
        # Write chunk meta after each chunk so a crash leaves a usable resume point.
        (out_dir / "chunk_meta.json").write_text(json.dumps(chunk_meta, indent=2))

    return {"sec": sec_id, "ok": True, "out_dir": str(out_dir),
            "chunks": len(chunk_meta), "frames": n_written,
            "cams": 7, "fps": HZ // stride}


def load_merged_hdmap() -> list:
    p = PROC / "_merged_gangnam.json"
    if not p.exists():
        raise FileNotFoundError("merged scene not found; run gangnam_pipeline.py merge first")
    doc = json.loads(p.read_text())
    return [r for r in doc["roads"] if r["type"] in V3_HDMAP]


def load_section_hdmap(sec_id: str) -> list:
    p = PROC / f"tfrecord_{sec_id}.json"
    if not p.exists():
        raise FileNotFoundError(p)
    doc = json.loads(p.read_text())
    return [r for r in doc["roads"] if r["type"] in V3_HDMAP]


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("section")
    p1.add_argument("sec_id")
    p1.add_argument("--max-chunks", type=int, default=1)
    p1.add_argument("--stride", type=int, default=5)
    p2 = sub.add_parser("merged")
    p2.add_argument("--max-chunks-per-sec", type=int, default=1)
    p2.add_argument("--stride", type=int, default=10)
    p2.add_argument("--width", type=int, default=1920)
    p2.add_argument("--height", type=int, default=1536)
    p2.add_argument("--frames-per-chunk", type=int, default=200)
    p3 = sub.add_parser("preview")
    p3.add_argument("sec_id")
    args = ap.parse_args()

    if args.cmd == "section":
        hdmap_lines = load_section_hdmap(args.sec_id)
        res = export_section(args.sec_id, hdmap_lines, args.max_chunks, args.stride)
        print(f"G5-DONE: cosmos={res.get('out_dir')} chunks={res.get('chunks',0)} cams=7 frames={res.get('frames',0)}")
    elif args.cmd == "preview":
        hdmap_lines = load_section_hdmap(args.sec_id)
        res = export_section(args.sec_id, hdmap_lines, max_chunks=1, stride=10)
        print(f"G5-DONE: cosmos={res.get('out_dir')} chunks={res.get('chunks',0)} cams=7 frames={res.get('frames',0)}")
    elif args.cmd == "merged":
        # For each section, render against the merged HDMap (one chunk each, decimated 1 Hz).
        from gangnam_pipeline import _all_sections
        merged_hdmap = load_merged_hdmap()
        out_total_frames = 0
        out_total_chunks = 0
        per_sec = {}
        for sec_id in _all_sections():
            try:
                res = export_section(sec_id, merged_hdmap, args.max_chunks_per_sec, args.stride,
                                     cam_w=args.width, cam_h=args.height,
                                     max_frames_per_chunk=args.frames_per_chunk)
            except Exception as e:
                res = {"sec": sec_id, "ok": False, "err": str(e)}
            per_sec[sec_id] = res
            if res.get("ok"):
                out_total_frames += res.get("frames", 0)
                out_total_chunks += res.get("chunks", 0)
            print(json.dumps(res), flush=True)
        # Aggregate to _merged
        merged_dir = COSMOS_OUT / "_merged"
        merged_dir.mkdir(parents=True, exist_ok=True)
        (merged_dir / "per_section_status.json").write_text(json.dumps(per_sec, indent=2))
        print(f"G5-DONE: cosmos={merged_dir} chunks={out_total_chunks} cams=7 frames={out_total_frames}")


if __name__ == "__main__":
    main()
