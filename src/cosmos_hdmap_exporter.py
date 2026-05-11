"""G5: Render Cosmos Transfer v3 HDMap conditioning images for GPUDrive Gangnam (per-SEC and merged).

Produces hdmap/, bbox/, and combined/ channel images for each of 7 Cosmos camera slots
at 1920x1536 from ego GNSS-INS poses + HD map GeoJSON layers + GPUDrive scenario objects.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

# ---------------------------------------------------------------------------
# Constants — borrowed verbatim from /tmp/av-simulator/export/cosmos_v3.py:15-36
# (internal AV-Simulator; no external license declared)
# ---------------------------------------------------------------------------

V3_HDMAP = {
    "lane_line":     (249, 183, 98),   # BGR
    "B2_laneline":   (249, 183, 98),
    "road_edge":     (232,   1, 253),
    "C3_guardrail":  (232,   1, 253),
    "stop_line":     ( 59, 179, 108),
    "B3_surfacemark":(255,  93, 139),
}

V3_BBOX = {
    "car":        {"dark": (136,  46,   0), "light": (255, 206, 126)},
    "pedestrian": {"dark": ( 62,   0, 148), "light": (171, 124, 255)},
}

# Cosmos Transfer v3 folder convention.
# Borrowed from /tmp/av-simulator/export/cosmos_v3.py:29-36
# "front" physical camera fills both front_wide and front_tele slots.
COSMOS_CAM_NAMES: dict[str, list[str]] = {
    "front":       ["front_wide", "front_tele"],
    "front_right": ["cross_right"],
    "rear_right":  ["rear_right"],
    "rear":        ["rear"],
    "rear_left":   ["rear_left"],
    "front_left":  ["cross_left"],
}

# Canonical 7-slot order required by Cosmos Transfer v3 spec
COSMOS_SLOTS_ORDERED = [
    "front_wide", "cross_right", "rear_right",
    "rear", "rear_left", "cross_left", "front_tele",
]

# ---------------------------------------------------------------------------
# Camera rig — borrowed verbatim from
# /home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/tools/camera_renderer.py:20-51
# Convention: ego body frame, origin = rear axle center; x=forward, y=left, z=up.
# T = [x, y, z] meters; rpy = [roll, pitch, yaw] degrees.
# ---------------------------------------------------------------------------

_DEFAULT_6CAM_RIG = [
    {"name": "front",       "T": [ 2.270,  0.015, 1.323], "rpy": [-0.3,  0.0,   0.0]},
    {"name": "front_left",  "T": [ 1.685,  0.615, 1.534], "rpy": [ 0.0,  0.0,  60.0]},
    {"name": "front_right", "T": [ 1.672, -0.606, 1.527], "rpy": [ 1.52, 0.0, -60.0]},
    {"name": "rear",        "T": [-0.270,  0.010, 1.376], "rpy": [ 1.02, 0.0, 180.0]},
    {"name": "rear_left",   "T": [ 0.605,  0.630, 1.550], "rpy": [ 0.43, 0.0, 135.0]},
    {"name": "rear_right",  "T": [ 0.595, -0.625, 1.596], "rpy": [ 0.0,  0.0,-134.0]},
]

# Per-camera calibrated intrinsics (OpenCV rational distortion model).
# Borrowed from camera_renderer.py:38-51
_CAM_INTRINSICS: dict[str, dict] = {
    "front":       {"fx": 1192.512, "fy": 1192.421, "cx":  957.902, "cy": 769.733,
                    "width": 1920, "height": 1536,
                    "dist": [0.8315, 0.0046, -0.0001314, 0.0000393, -0.0120, 1.2595, 0.2446, -0.0388]},
    "front_left":  {"fx": 1189.052, "fy": 1189.016, "cx":  957.894, "cy": 770.428,
                    "width": 1920, "height": 1536,
                    "dist": [0.3735, -0.2075, -0.0001292, 0.0001009, -0.0186, 0.8005, -0.1612, -0.0892]},
    "front_right": {"fx": 1190.235, "fy": 1190.210, "cx":  961.638, "cy": 771.063,
                    "width": 1920, "height": 1536,
                    "dist": [0.4376, -0.1742, -0.0000304, 0.0001276, -0.0168, 0.8649, -0.1010, -0.0794]},
    "rear":        {"fx": 1191.104, "fy": 1191.194, "cx":  962.102, "cy": 769.457,
                    "width": 1920, "height": 1536,
                    "dist": [10.0061, 6.6495, -0.0000428, 0.0000886, 0.4399, 10.4303, 10.8134, 2.2033]},
    "rear_left":   {"fx": 1189.618, "fy": 1189.655, "cx":  956.084, "cy": 769.861,
                    "width": 1920, "height": 1536,
                    "dist": [28.6072, 16.5681, -0.0000327, -0.0000040, 0.8578, 29.0417, 28.6373, 4.8697]},
    "rear_right":  {"fx": 1191.369, "fy": 1191.457, "cx":  964.940, "cy": 768.878,
                    "width": 1920, "height": 1536,
                    "dist": [0.6960, -0.0875, -0.0000813, 0.0001079, -0.0175, 1.1238, 0.0946, -0.0683]},
}

# Fallback pinhole when calibration is unavailable (neutral 90-deg HFOV)
_FALLBACK_INTRINSIC = {
    "fx": 960.0, "fy": 960.0, "cx": 960.0, "cy": 768.0,
    "width": 1920, "height": 1536,
}

CAM_W, CAM_H = 1920, 1536  # Cosmos v3 output resolution


# ---------------------------------------------------------------------------
# Output path convention
# ---------------------------------------------------------------------------

def output_path(out_root: str | Path, key: str, layer: str, cam: str, frame_idx: int) -> Path:
    """Return absolute path for a single conditioning frame.

    Layout:
        <out_root>/<key>/cosmos_v3/<layer>/<cam>/<frame_idx:06d>.jpg

    Args:
        out_root: e.g. "data/processed/cosmos"
        key:      "SEC003" or "_merged"
        layer:    one of "hdmap", "bbox", "combined"
        cam:      Cosmos slot name, e.g. "front_wide"
        frame_idx: 0-based index within the chunk

    Returns:
        Absolute Path object (parent dirs are NOT created here).
    """
    return Path(out_root).resolve() / key / "cosmos_v3" / layer / cam / f"{frame_idx:06d}.jpg"


# ---------------------------------------------------------------------------
# Camera rig helpers
# ---------------------------------------------------------------------------

def _rpy_to_rotation_matrix(roll_deg: float, pitch_deg: float, yaw_deg: float) -> np.ndarray:
    """RPY (degrees) to 3x3 rotation matrix. Rz(yaw)·Ry(pitch)·Rx(roll).

    Borrowed from camera_renderer.py:82-92.
    """
    r = math.radians(roll_deg)
    p = math.radians(pitch_deg)
    y = math.radians(yaw_deg)
    cr, sr = math.cos(r), math.sin(r)
    cp, sp = math.cos(p), math.sin(p)
    cy, sy = math.cos(y), math.sin(y)
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    return Rz @ Ry @ Rx


def _compute_world_to_cam(
    ego_translation: list[float],
    ego_rotation_wxyz: list[float],
    cam_def: dict,
    intrinsic: dict,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute world-to-camera K and 4x4 extrinsic matrix.

    Borrowed from camera_renderer.py:101-158.

    Args:
        ego_translation: [x, y, z] UTM/local metres
        ego_rotation_wxyz: [w, x, y, z] quaternion (roll/pitch assumed 0)
        cam_def: dict with "T" [x,y,z] and "rpy" [roll,pitch,yaw deg]
        intrinsic: dict with "fx","fy","cx","cy"

    Returns:
        K: (3,3) intrinsic matrix
        world_to_cam: (4,4) extrinsic (world -> camera OpenCV frame)
    """
    tx, ty, tz = ego_translation
    qw, _qx, _qy, qz = ego_rotation_wxyz
    yaw = 2 * math.atan2(qz, qw)
    c, s = math.cos(yaw), math.sin(yaw)
    R_ego = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    T_ego = np.array([tx, ty, tz])

    R_cam_rel = _rpy_to_rotation_matrix(*cam_def["rpy"])
    T_cam_rel = np.array(cam_def["T"])

    R_cam_world = R_ego @ R_cam_rel
    T_cam_world = T_ego + R_ego @ T_cam_rel

    R_inv = R_cam_world.T
    T_inv = -R_inv @ T_cam_world

    # Body -> OpenCV axis swap: cv_x=-body_y, cv_y=-body_z, cv_z=body_x
    cv_from_body = np.array([
        [ 0, -1,  0],
        [ 0,  0, -1],
        [ 1,  0,  0],
    ], dtype=np.float64)
    R_final = cv_from_body @ R_inv
    T_final = cv_from_body @ T_inv

    world_to_cam = np.eye(4, dtype=np.float64)
    world_to_cam[:3, :3] = R_final
    world_to_cam[:3, 3] = T_final

    K = np.array([
        [intrinsic["fx"], 0, intrinsic["cx"]],
        [0, intrinsic["fy"], intrinsic["cy"]],
        [0, 0, 1],
    ], dtype=np.float64)

    return K, world_to_cam


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_scenario(path: str | Path) -> dict[str, Any]:
    """Load a GPUDrive scenario JSON (per-SEC).

    GPUDrive tfrecord_SECXXX.json schema:
        objects[]: list of agent tracks, each with:
            id, type, mark_as_expert (bool — True for SDC/ego)
            position: [{x,y,z}] length = horizon (91 for SEC003)
            heading: [float rad] length = horizon
            velocity: [{x,y}] length = horizon
            valid: [bool] length = horizon
            width, length, height: scalars
        metadata.sdc_track_index: int (index of ego in objects[])
        metadata.step_dt: float (seconds per step, 0.1 = 10 Hz)

    Returns:
        dict with:
            "objects": list of agent tracks (raw from JSON)
            "ego_idx": int — index into objects that is SDC
            "sec": str — "SEC003"
            "step_dt": float — seconds between scenario frames
            "horizon": int — number of frames in scenario
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Scenario JSON not found: {path}")
    with open(path) as f:
        raw = json.load(f)
    required = ("objects", "metadata")
    for k in required:
        if k not in raw:
            raise ValueError(f"Scenario JSON missing key '{k}': {path}")
    meta = raw["metadata"]
    ego_idx = meta.get("sdc_track_index", 0)
    step_dt = meta.get("step_dt", 0.1)
    horizon = meta.get("horizon", len(raw["objects"][0]["position"]))
    return {
        "objects": raw["objects"],
        "ego_idx": ego_idx,
        "sec": meta.get("section", "UNKNOWN"),
        "step_dt": step_dt,
        "horizon": horizon,
    }


def load_trajectory(path: str | Path) -> list[dict[str, Any]]:
    """Load GNSS-INS trajectory from trajectory.geojson.

    The SEC003 trajectory.geojson is a FeatureCollection with a single
    LineString feature whose coordinates are [x_local, y_local, z_alt]
    at 10 Hz. There is no per-point timestamp property; timestamps are
    reconstructed as i * (1/hz) seconds starting at t=0.

    Heading is computed from consecutive coordinate differences (forward
    direction = atan2(dy, dx) in the local coordinate frame).

    Returns:
        List of pose dicts sorted ascending by timestamp_us:
            "timestamp_us": int (microseconds from start)
            "translation": [x, y, z]
            "yaw_rad": float
            "rotation": [w, 0, 0, sin(yaw/2)]  (yaw-only quaternion)
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Trajectory GeoJSON not found: {path}")
    with open(path) as f:
        raw = json.load(f)
    features = raw.get("features", [])
    if not features:
        raise ValueError(f"Trajectory GeoJSON has no features: {path}")
    geom = features[0]["geometry"]
    if geom["type"] != "LineString":
        raise ValueError(f"Expected LineString geometry, got {geom['type']}: {path}")
    coords = geom["coordinates"]
    props = features[0].get("properties", {})
    hz = props.get("hz", 10)
    if len(coords) < 2:
        raise ValueError(f"Trajectory has fewer than 2 points: {path}")

    dt_us = int(1_000_000 / hz)
    pts = np.array(coords, dtype=np.float64)  # (N, 3)

    # Compute heading from finite differences.
    # For all interior points: atan2(dy, dx) of the segment ahead.
    # For the last point: use the preceding segment heading.
    yaws = np.zeros(len(pts))
    dx = np.diff(pts[:, 0])
    dy = np.diff(pts[:, 1])
    seg_yaws = np.arctan2(dy, dx)
    yaws[:-1] = seg_yaws
    yaws[-1] = seg_yaws[-1]

    poses = []
    for i, (pt, yaw) in enumerate(zip(pts, yaws)):
        half_yaw = yaw / 2.0
        poses.append({
            "timestamp_us": i * dt_us,
            "translation": [float(pt[0]), float(pt[1]), float(pt[2])],
            "yaw_rad": float(yaw),
            "rotation": [math.cos(half_yaw), 0.0, 0.0, math.sin(half_yaw)],
        })
    return poses


def load_hdmap(hdmap_root: str | Path) -> dict[str, Any]:
    """Load HD map GeoJSON layers from a SEC raw directory.

    SEC003 available layers and their mapping to V3_HDMAP keys:
        lanes.geojson       -> "lane_line"  (also aliased as "B2_laneline")
        road_edges.geojson  -> "road_edge"  (also aliased as "C3_guardrail")
        lane_marks.geojson  -> "stop_line"  (Type 211/212 = stop markings)
        surface_marks.geojson -> "B3_surfacemark"

    Each layer is converted to the AV-Simulator hdmap dict format:
        layer_key -> {"elements": [{"points": [[x,y,z], ...]}, ...]}

    For polygon geometries (Polygon/MultiPolygon) each ring is converted
    to a "points" polyline so the rendering loop can treat them uniformly.

    Returns:
        dict of layer_name -> {"elements": [...]}
    """
    hdmap_root = Path(hdmap_root)
    hdmap: dict[str, dict] = {}

    def _geojson_to_elements(path: Path) -> list[dict]:
        if not path.exists():
            return []
        with open(path) as f:
            raw = json.load(f)
        elements = []
        for feat in raw.get("features", []):
            geom = feat["geometry"]
            gtype = geom["type"]
            if gtype == "LineString":
                coords = geom["coordinates"]
                if len(coords) >= 2:
                    # Ensure 3D
                    pts = [[c[0], c[1], c[2] if len(c) > 2 else 0.0] for c in coords]
                    elements.append({"points": pts, "props": feat.get("properties", {})})
            elif gtype == "MultiLineString":
                for line in geom["coordinates"]:
                    if len(line) >= 2:
                        pts = [[c[0], c[1], c[2] if len(c) > 2 else 0.0] for c in line]
                        elements.append({"points": pts, "props": feat.get("properties", {})})
            elif gtype == "Polygon":
                for ring in geom["coordinates"]:
                    if len(ring) >= 3:
                        pts = [[c[0], c[1], c[2] if len(c) > 2 else 0.0] for c in ring]
                        elements.append({"points": pts, "props": feat.get("properties", {})})
            elif gtype == "MultiPolygon":
                for poly in geom["coordinates"]:
                    for ring in poly:
                        if len(ring) >= 3:
                            pts = [[c[0], c[1], c[2] if len(c) > 2 else 0.0] for c in ring]
                            elements.append({"points": pts, "props": feat.get("properties", {})})
        return elements

    # Lane centerlines -> lane_line (B2_laneline)
    lane_elems = _geojson_to_elements(hdmap_root / "lanes.geojson")
    if lane_elems:
        hdmap["lane_line"] = {"elements": lane_elems}
        hdmap["B2_laneline"] = {"elements": lane_elems}

    # Road edges -> road_edge (C3_guardrail)
    edge_elems = _geojson_to_elements(hdmap_root / "road_edges.geojson")
    if edge_elems:
        hdmap["road_edge"] = {"elements": edge_elems}
        hdmap["C3_guardrail"] = {"elements": edge_elems}

    # Lane marks -> stop_line (all types rendered as stop_line color)
    mark_elems = _geojson_to_elements(hdmap_root / "lane_marks.geojson")
    if mark_elems:
        hdmap["stop_line"] = {"elements": mark_elems}

    # Surface marks -> B3_surfacemark
    surf_elems = _geojson_to_elements(hdmap_root / "surface_marks.geojson")
    if surf_elems:
        hdmap["B3_surfacemark"] = {"elements": surf_elems}

    total = sum(len(v["elements"]) for v in hdmap.values())
    print(f"  [HDMap] Loaded {len(hdmap)} layers, {total} elements from {hdmap_root}")
    return hdmap


def build_camera_rig(
    rig_override: list[dict] | None = None,
    intrinsics_override: dict | None = None,
) -> tuple[list[dict], dict]:
    """Return (cam_rig, cam_intrinsics) ready for projection.

    Falls back to _DEFAULT_6CAM_RIG / _CAM_INTRINSICS (from calibration in
    camera_renderer.py) if no overrides are provided.

    Args:
        rig_override: list of cam defs (same schema as DEFAULT_6CAM_RIG);
                      if None, uses the calibrated 6-cam rig.
        intrinsics_override: dict of cam_name -> intrinsic dict;
                             if None, uses _CAM_INTRINSICS.

    Returns:
        rig: list of camera definition dicts
        intrinsics: dict of cam_name -> intrinsic dict
    """
    rig = rig_override if rig_override is not None else _DEFAULT_6CAM_RIG
    intrinsics = intrinsics_override if intrinsics_override is not None else _CAM_INTRINSICS
    return rig, intrinsics


def render_hdmap_lines(
    hdmap: dict[str, Any],
    cam_def: dict,
    ego_translation: list[float],
    ego_rotation_wxyz: list[float],
    max_dist_m: float = 80.0,
) -> "np.ndarray":
    """Render HD map polylines into a black 1920x1536 BGR image.

    Projects B2_laneline, C3_guardrail, B3_surfacemark (and their
    canonical aliases) through the pinhole camera model.

    Projection logic ported from cosmos_v3.py:143-174 (AV-Simulator internal).
    No distortion applied (pinhole only) for speed; consistent with
    export_cosmos_v3 in av-sim which also uses undistorted K projection.

    Args:
        hdmap: dict of layer_name -> {"elements": [{"points": [...]} | {"polygon": [...]}]}
        cam_def: camera definition dict (name, T, rpy)
        ego_translation: [x, y, z] metres
        ego_rotation_wxyz: [w, x, y, z] quaternion
        max_dist_m: skip elements whose midpoint is farther than this

    Returns:
        BGR uint8 image (CAM_H, CAM_W, 3)
    """
    import cv2
    intr = _CAM_INTRINSICS.get(cam_def["name"], _FALLBACK_INTRINSIC)
    K, w2c = _compute_world_to_cam(ego_translation, ego_rotation_wxyz, cam_def, intr)
    img = np.zeros((CAM_H, CAM_W, 3), dtype=np.uint8)
    ego_x, ego_y = ego_translation[0], ego_translation[1]
    max_dist2 = max_dist_m * max_dist_m

    for layer_name, color in V3_HDMAP.items():
        layer_data = hdmap.get(layer_name, {})
        elements = layer_data.get("elements", [])
        for elem in elements:
            pts3d = elem.get("points", elem.get("polygon", []))
            if len(pts3d) < 2:
                continue
            # Distance filter on midpoint — borrowed from cosmos_v3.py:149-151
            pmid = pts3d[len(pts3d) // 2]
            if (pmid[0] - ego_x) ** 2 + (pmid[1] - ego_y) ** 2 > max_dist2:
                continue
            pts = np.array(pts3d, dtype=np.float64)
            if pts.shape[1] < 3:
                pts = np.hstack([pts, np.zeros((len(pts), 1))])
            # Project: world -> cam -> pixel — cosmos_v3.py:160-174
            pts_h = np.hstack([pts[:, :3], np.ones((len(pts), 1))])
            cam_pts = (w2c @ pts_h.T).T  # (N, 4)
            valid = cam_pts[:, 2] > 0.5
            if not np.any(valid):
                continue
            px = (K[0, 0] * cam_pts[:, 0] / cam_pts[:, 2] + K[0, 2]).astype(int)
            py = (K[1, 1] * cam_pts[:, 1] / cam_pts[:, 2] + K[1, 2]).astype(int)
            for i in range(len(pts) - 1):
                if valid[i] and valid[i + 1]:
                    p0 = (int(px[i]), int(py[i]))
                    p1 = (int(px[i + 1]), int(py[i + 1]))
                    if (0 <= p0[0] < CAM_W and 0 <= p0[1] < CAM_H and
                            0 <= p1[0] < CAM_W and 0 <= p1[1] < CAM_H):
                        cv2.line(img, p0, p1, color, 2, cv2.LINE_AA)
    return img


def project_bboxes(
    objects: list[dict[str, Any]],
    ego_idx: int,
    frame_idx_in_scenario: int | None,
    cam_def: dict,
    ego_translation: list[float],
    ego_rotation_wxyz: list[float],
    max_dist_m: float = 80.0,
) -> "np.ndarray":
    """Project 3D bounding boxes of non-ego agents into camera image.

    Renders 12-edge wireframe per agent (dark bottom / light top) per
    V3_BBOX color spec. Ported from cosmos_v3.py:176-222 (AV-Simulator).

    The GPUDrive scenario JSON has only one object (the SDC itself, which
    is the ego). When frame_idx_in_scenario is None or there are no
    non-ego objects visible at this frame, returns a blank image.

    Args:
        objects: list of object track dicts from scenario JSON
        ego_idx: index of ego vehicle in objects
        frame_idx_in_scenario: scenario frame index (0-based within horizon)
                                None if this trajectory frame is outside scenario
        cam_def: camera definition dict
        ego_translation: [x, y, z] metres
        ego_rotation_wxyz: [w, x, y, z] quaternion
        max_dist_m: skip agents farther than this from ego

    Returns:
        BGR uint8 image (CAM_H, CAM_W, 3)
    """
    import cv2
    intr = _CAM_INTRINSICS.get(cam_def["name"], _FALLBACK_INTRINSIC)
    K, w2c = _compute_world_to_cam(ego_translation, ego_rotation_wxyz, cam_def, intr)
    img = np.zeros((CAM_H, CAM_W, 3), dtype=np.uint8)
    ego_x, ego_y = ego_translation[0], ego_translation[1]
    max_dist2 = max_dist_m * max_dist_m

    if frame_idx_in_scenario is None:
        return img  # outside scenario window — no NPC data

    for oi, obj in enumerate(objects):
        if oi == ego_idx:
            continue
        valid_list = obj.get("valid", [])
        if not valid_list:
            continue
        fi = min(frame_idx_in_scenario, len(valid_list) - 1)
        if not valid_list[fi]:
            continue
        pos_list = obj.get("position", [])
        if fi >= len(pos_list):
            continue
        pos = pos_list[fi]
        nx, ny, nz = pos["x"], pos["y"], pos["z"]
        if (nx - ego_x) ** 2 + (ny - ego_y) ** 2 > max_dist2:
            continue

        heading_list = obj.get("heading", [])
        nyaw = float(heading_list[fi]) if fi < len(heading_list) else 0.0
        obj_type = obj.get("type", "vehicle")
        npc_type = "pedestrian" if "ped" in obj_type.lower() else "car"
        bbox_colors = V3_BBOX.get(npc_type, V3_BBOX["car"])

        hl = obj.get("length", 4.6) / 2.0
        hw = obj.get("width", 1.85) / 2.0
        hh = obj.get("height", 1.5) / 2.0

        # 3D bbox corners — cosmos_v3.py:191-199
        c_y, s_y = math.cos(nyaw), math.sin(nyaw)
        corners = []
        for dz in [0, hh * 2]:
            for dl, dw in [(-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw)]:
                rx = dl * c_y - dw * s_y + nx
                ry = dl * s_y + dw * c_y + ny
                corners.append([rx, ry, nz + dz])
        corners = np.array(corners, dtype=np.float64)  # (8, 3)

        # Project — cosmos_v3.py:201-222
        corners_h = np.hstack([corners, np.ones((8, 1))])
        cam_c = (w2c @ corners_h.T).T
        vis = cam_c[:, 2] > 0.5
        if not np.any(vis):
            continue
        cpx = (K[0, 0] * cam_c[:, 0] / cam_c[:, 2] + K[0, 2]).astype(int)
        cpy = (K[1, 1] * cam_c[:, 1] / cam_c[:, 2] + K[1, 2]).astype(int)

        edges = [(0, 1), (1, 2), (2, 3), (3, 0),      # bottom (dark)
                 (4, 5), (5, 6), (6, 7), (7, 4),      # top (light)
                 (0, 4), (1, 5), (2, 6), (3, 7)]      # vertical (light)
        for ei, (a, b) in enumerate(edges):
            if not (vis[a] and vis[b]):
                continue
            p0 = (int(cpx[a]), int(cpy[a]))
            p1 = (int(cpx[b]), int(cpy[b]))
            color = bbox_colors["dark"] if ei < 4 else bbox_colors["light"]
            if (0 <= p0[0] < CAM_W and 0 <= p0[1] < CAM_H and
                    0 <= p1[0] < CAM_W and 0 <= p1[1] < CAM_H):
                cv2.line(img, p0, p1, color, 2, cv2.LINE_AA)
    return img


def composite_combined(hdmap_img: "np.ndarray", bbox_img: "np.ndarray") -> "np.ndarray":
    """Additive composite of hdmap and bbox layers (cv2.add — saturates at 255).

    Args:
        hdmap_img: BGR uint8 (CAM_H, CAM_W, 3)
        bbox_img:  BGR uint8 (CAM_H, CAM_W, 3)

    Returns:
        combined BGR uint8 (CAM_H, CAM_W, 3)
    """
    try:
        import cv2
        return cv2.add(hdmap_img, bbox_img)
    except ImportError:
        return np.clip(hdmap_img.astype(np.int32) + bbox_img.astype(np.int32), 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------
# Main export entry point
# ---------------------------------------------------------------------------

def _object_position_to_traj(obj: dict, step_dt: float = 0.1) -> list[dict]:
    """Convert a GPUDrive scenario object's position/heading lists to pose dicts.

    This is the GPUDrive-native trajectory source for merged exports:
    each object's position[] is the 91-step scenario window for that SEC.
    Adapts the AV-Simulator 'frames' list to GPUDrive scene JSON objects[*].position track
    as required by the system prompt.

    Args:
        obj: one entry from scenario["objects"], with:
             position: [{x,y,z}] length=horizon
             heading: [float rad] length=horizon  (yaw in local frame)
             valid: [bool] length=horizon
        step_dt: seconds per step (default 0.1 = 10 Hz)

    Returns:
        List of pose dicts (same schema as load_trajectory output):
            timestamp_us, translation, yaw_rad, rotation
        Only valid frames are included (where valid[i] is True).
    """
    positions = obj.get("position", [])
    headings = obj.get("heading", [])
    valid = obj.get("valid", [True] * len(positions))

    poses = []
    t_us = 0
    for i, pos in enumerate(positions):
        if not valid[i]:
            t_us += int(step_dt * 1_000_000)
            continue
        yaw = float(headings[i]) if i < len(headings) else 0.0
        half_yaw = yaw / 2.0
        poses.append({
            "timestamp_us": t_us,
            "translation": [float(pos["x"]), float(pos["y"]), float(pos["z"])],
            "yaw_rad": yaw,
            "rotation": [math.cos(half_yaw), 0.0, 0.0, math.sin(half_yaw)],
        })
        t_us += int(step_dt * 1_000_000)
    return poses


def _render_sec_frames(
    sec: str,
    traj: list[dict],
    objects: list[dict],
    ego_idx_in_objects: int,
    hdmap: dict,
    cosmos_v3_root: "Path",
    chunk_size: int,
    layers: list[str],
    rig: list[dict],
    global_frame_offset: int,
    chunk_idx_offset: int,
    sanity_done_ref: list[bool],
) -> tuple[int, int]:
    """Render one SEC's trajectory into the merged output tree.

    Produces frame files at:
        <cosmos_v3_root>/<layer>/<cam>/<global_frame_offset + local_fi:06d>.jpg

    Uses per-chunk .done sentinel files to enable resume:
        <cosmos_v3_root>/.sec_{sec}_chunk_{NNN:04d}.done

    Args:
        sec: section name e.g. "SEC003"
        traj: list of pose dicts (output of load_trajectory)
        objects: all objects from merged scenario whose section == sec
        ego_idx_in_objects: index into objects[] of the ego track for this sec
        hdmap: loaded HD map for this sec
        cosmos_v3_root: root Path for _merged/cosmos_v3/
        chunk_size: frames per chunk
        layers: which layers to render
        rig: camera rig definition
        global_frame_offset: first global frame index for this sec
        chunk_idx_offset: first global chunk index for this sec (for sentinel names)
        sanity_done_ref: list[bool] with one element (mutable reference)

    Returns:
        (frames_written, last_chunk_idx)
    """
    import cv2

    n_poses = len(traj)
    n_chunks_sec = math.ceil(n_poses / chunk_size)
    frames_written = 0

    # Find scenario window offset in trajectory
    if objects and ego_idx_in_objects < len(objects):
        ego_obj = objects[ego_idx_in_objects]
        ego_pos0 = ego_obj["position"][0]
        ego_xy0 = np.array([ego_pos0["x"], ego_pos0["y"]])
        traj_xys = np.array([[p["translation"][0], p["translation"][1]] for p in traj])
        dists = np.sqrt(((traj_xys - ego_xy0) ** 2).sum(axis=1))
        sc_traj_offset = int(np.argmin(dists))
        sc_horizon = len(ego_obj.get("position", []))
        print(
            f"  [G5/{sec}] Scenario aligned at traj[{sc_traj_offset}] "
            f"(dist={dists[sc_traj_offset]:.4f}m), horizon={sc_horizon}"
        )
    else:
        sc_traj_offset = 0
        sc_horizon = 0
        print(f"  [G5/{sec}] No objects — rendering without NPCs.")

    # Find sanity frame (first frame within 80m of any HD map element)
    _sec_sanity_frame = None
    if not sanity_done_ref[0]:
        _all_mids = []
        for _ld in hdmap.values():
            for _el in _ld.get("elements", []):
                _pts = _el.get("points", [])
                if _pts:
                    _pm = _pts[len(_pts) // 2]
                    _all_mids.append(np.array([_pm[0], _pm[1]]))
        if _all_mids:
            _mids = np.array(_all_mids)
            _txy = np.array([[p["translation"][0], p["translation"][1]] for p in traj])
            for _fi, _pt in enumerate(_txy):
                if np.sqrt(((_mids - _pt) ** 2).sum(axis=1)).min() <= 80.0:
                    _sec_sanity_frame = _fi
                    break

    for chunk_idx_local in range(n_chunks_sec):
        global_chunk_idx = chunk_idx_offset + chunk_idx_local
        done_flag = cosmos_v3_root / f".sec_{sec}_chunk_{chunk_idx_local:04d}.done"
        if done_flag.exists():
            chunk_start = chunk_idx_local * chunk_size
            chunk_end = min(chunk_start + chunk_size, n_poses)
            frames_written += (chunk_end - chunk_start)
            print(f"  [G5/{sec}] Chunk {chunk_idx_local+1}/{n_chunks_sec}: already done (skipping).")
            continue

        chunk_start = chunk_idx_local * chunk_size
        chunk_end = min(chunk_start + chunk_size, n_poses)
        chunk_poses = traj[chunk_start:chunk_end]
        n_chunk_frames = len(chunk_poses)
        print(
            f"  [G5/{sec}] Chunk {chunk_idx_local+1}/{n_chunks_sec}: "
            f"traj[{chunk_start}:{chunk_end}] ({n_chunk_frames} frames)"
        )

        for local_fi, pose in enumerate(chunk_poses):
            traj_fi = chunk_start + local_fi  # frame index within this SEC's trajectory
            global_fi = global_frame_offset + traj_fi  # global frame index for filename

            ego_t = pose["translation"]
            ego_r = pose["rotation"]

            # Scenario frame mapping
            sc_fi = traj_fi - sc_traj_offset
            sc_fi_valid = (
                objects
                and ego_idx_in_objects < len(objects)
                and 0 <= sc_fi < sc_horizon
            )
            sc_fi_for_render = sc_fi if sc_fi_valid else None

            for cam_def in rig:
                cam_name = cam_def["name"]
                img_hd = None
                img_bx = None
                img_cb = None

                if "hdmap" in layers or "combined" in layers:
                    img_hd = render_hdmap_lines(hdmap, cam_def, ego_t, ego_r)
                if "bbox" in layers or "combined" in layers:
                    img_bx = project_bboxes(
                        objects, ego_idx_in_objects, sc_fi_for_render,
                        cam_def, ego_t, ego_r,
                    )
                if "combined" in layers and img_hd is not None and img_bx is not None:
                    img_cb = composite_combined(img_hd, img_bx)

                cosmos_slots = COSMOS_CAM_NAMES.get(cam_name, [cam_name])
                for cosmos_slot in cosmos_slots:
                    for layer, img in [("hdmap", img_hd), ("bbox", img_bx), ("combined", img_cb)]:
                        if layer not in layers or img is None:
                            continue
                        p = cosmos_v3_root / layer / cosmos_slot / f"{global_fi:06d}.jpg"
                        cv2.imwrite(str(p), img, [cv2.IMWRITE_JPEG_QUALITY, 92])

            # Sanity check: first frame within 80m of any map element
            if (
                not sanity_done_ref[0]
                and _sec_sanity_frame is not None
                and traj_fi == _sec_sanity_frame
            ):
                test_path = cosmos_v3_root / "hdmap" / "front_wide" / f"{global_fi:06d}.jpg"
                if not test_path.exists():
                    raise RuntimeError(
                        f"Sanity FAILED: {test_path} not written (sec={sec}, frame={global_fi})"
                    )
                img_check = cv2.imread(str(test_path))
                if img_check is None:
                    raise RuntimeError(
                        f"Sanity FAILED: cv2 cannot read {test_path}"
                    )
                if img_check.var() == 0:
                    raise RuntimeError(
                        f"Sanity FAILED: frame {global_fi} sec={sec} is all-black. "
                        f"ego_t={ego_t}"
                    )
                print(
                    f"  [G5/{sec}] Sanity PASSED at frame {global_fi}: "
                    f"var={img_check.var():.2f}"
                )
                sanity_done_ref[0] = True

            frames_written += 1

        done_flag.touch()

    return frames_written, chunk_idx_offset + n_chunks_sec


def export_cosmos_v3(args: argparse.Namespace) -> None:
    """Main render entry point: chunk-split + per-cam loop + disk write.

    For --mode=sec: reads scenario + trajectory for args.sec, splits into
    20-second chunks (args.chunk_seconds * args.fps poses each), renders all
    layers per camera per frame, and writes JPEG files to args.out_root.

    For --mode=merged: iterates over each SEC in the merged scenario JSON,
    loading each SEC's own trajectory.geojson and HD map GeoJSON layers.
    Global frame indices increment continuously across all SECs. Global chunk
    sentinel files are named .sec_{SEC}_chunk_{NNN:04d}.done inside
    <cosmos_v3_root>/ to enable per-SEC resume after crash.

    SECs with empty (0-point) trajectory.geojson are skipped with a warning.
    SEC001's raw GPS log (no 'hz' property) is also skipped as it contains
    the full day's drive — only the 10Hz pre-processed trajectories are used.

    Output path per frame:
        <out_root>/<key>/cosmos_v3/<layer>/<cam>/<frame:06d>.jpg
    where <key> is "_merged", <layer> in {hdmap,bbox,combined},
    <cam> is one of COSMOS_SLOTS_ORDERED, and <frame> is the global frame
    index (accumulated across all SECs in order).

    Args:
        args: parsed argparse.Namespace
    """
    import cv2
    t_start = time.time()

    if args.mode == "sec":
        # --- Per-SEC mode (unchanged) ---
        key = args.sec
        scenario_path = Path(args.scenario_root) / f"tfrecord_{key}.json"
        trajectory_path = (
            Path(args.gnss) if args.gnss
            else Path("/home/youngjae/gpudrive/data/raw") / key / "trajectory.geojson"
        )
        hdmap_root = Path("/home/youngjae/gpudrive/data/raw") / key

        out_root = Path(args.out_root).resolve()
        chunk_size = args.chunk_seconds * args.fps
        cosmos_v3_root = out_root / key / "cosmos_v3"

        print(f"[G5] Loading trajectory: {trajectory_path}")
        traj = load_trajectory(trajectory_path)
        n_poses = len(traj)
        n_chunks = math.ceil(n_poses / chunk_size)
        print(f"[G5] Trajectory: {n_poses} poses @ {args.fps}Hz => {n_chunks} chunks x {chunk_size} frames")

        print(f"[G5] Loading scenario: {scenario_path}")
        if scenario_path.exists():
            scenario = load_scenario(scenario_path)
            objects = scenario["objects"]
            ego_idx = scenario["ego_idx"]
            ego_obj = objects[ego_idx]
            ego_pos0 = ego_obj["position"][0]
            ego_xy0 = np.array([ego_pos0["x"], ego_pos0["y"]])
            traj_xys = np.array([[p["translation"][0], p["translation"][1]] for p in traj])
            dists = np.sqrt(((traj_xys - ego_xy0) ** 2).sum(axis=1))
            sc_traj_offset = int(np.argmin(dists))
            print(
                f"[G5] Scenario aligned at traj idx {sc_traj_offset} "
                f"(dist={dists[sc_traj_offset]:.4f}m), horizon={scenario['horizon']}"
            )
        else:
            print(f"[G5] WARNING: Scenario JSON not found at {scenario_path}. Rendering without NPCs.")
            objects = []
            ego_idx = 0
            sc_traj_offset = 0
            scenario = None

        print(f"[G5] Loading HD map from: {hdmap_root}")
        hdmap = load_hdmap(hdmap_root)
        if not hdmap:
            raise RuntimeError(f"No HD map layers found in {hdmap_root}. Cannot render. Aborting.")

        rig, intrinsics = build_camera_rig()

        # --- Dry-run: report stats without rendering ---
        if args.dry_run:
            total_imgs = n_poses * 7 * len(args.layers)
            size_mb = total_imgs * 1920 * 1536 * 3 / (1024 ** 2) * 0.03
            print(
                f"[DRY-RUN] key={key}  poses={n_poses}  chunk_size={chunk_size}  "
                f"chunks={n_chunks}  cams=7  layers={args.layers}  "
                f"total_images={total_imgs}  est_disk={size_mb:.0f}MB (jpg)"
            )
            return

        # --- Full render (per-SEC mode) ---
        cosmos_v3_root.mkdir(parents=True, exist_ok=True)
        for lyr in args.layers:
            for cam_def in rig:
                for slot in COSMOS_CAM_NAMES.get(cam_def["name"], [cam_def["name"]]):
                    (cosmos_v3_root / lyr / slot).mkdir(parents=True, exist_ok=True)

        # Locate first frame with HD map coverage for sanity check
        _sanity_frame_idx = None
        _all_midpoints = []
        for _ld in hdmap.values():
            for _el in _ld.get("elements", []):
                _pts = _el.get("points", [])
                if _pts:
                    _pm = _pts[len(_pts) // 2]
                    _all_midpoints.append(np.array([_pm[0], _pm[1]]))
        if _all_midpoints:
            _mids = np.array(_all_midpoints)
            _txy = np.array([[p["translation"][0], p["translation"][1]] for p in traj])
            for _fi, _pt in enumerate(_txy):
                if np.sqrt(((_mids - _pt) ** 2).sum(axis=1)).min() <= 80.0:
                    _sanity_frame_idx = _fi
                    break
        if _sanity_frame_idx is None:
            print("[G5] WARNING: No frame within 80m of any HD map element.")
        else:
            print(f"[G5] First frame with HD map coverage: traj[{_sanity_frame_idx}]")

        total_frames_written = 0
        sanity_done = False

        for chunk_idx in range(n_chunks):
            chunk_done_flag = cosmos_v3_root / f".chunk_{chunk_idx:04d}.done"
            if chunk_done_flag.exists():
                chunk_start = chunk_idx * chunk_size
                chunk_end = min(chunk_start + chunk_size, n_poses)
                total_frames_written += (chunk_end - chunk_start)
                print(f"[G5] Chunk {chunk_idx+1}/{n_chunks}: already done (skipping).")
                continue

            chunk_start = chunk_idx * chunk_size
            chunk_end = min(chunk_start + chunk_size, n_poses)
            chunk_poses = traj[chunk_start:chunk_end]
            print(
                f"[G5] Chunk {chunk_idx+1}/{n_chunks}: "
                f"traj[{chunk_start}:{chunk_end}] ({len(chunk_poses)} frames)"
            )

            for local_fi, pose in enumerate(chunk_poses):
                global_fi = chunk_start + local_fi
                ego_t = pose["translation"]
                ego_r = pose["rotation"]

                sc_fi = global_fi - sc_traj_offset
                sc_fi_valid = scenario is not None and 0 <= sc_fi < scenario["horizon"]
                sc_fi_for_render = sc_fi if sc_fi_valid else None

                for cam_def in rig:
                    cam_name = cam_def["name"]
                    img_hd = img_bx = img_cb = None
                    if "hdmap" in args.layers or "combined" in args.layers:
                        img_hd = render_hdmap_lines(hdmap, cam_def, ego_t, ego_r)
                    if "bbox" in args.layers or "combined" in args.layers:
                        img_bx = project_bboxes(objects, ego_idx, sc_fi_for_render, cam_def, ego_t, ego_r)
                    if "combined" in args.layers and img_hd is not None and img_bx is not None:
                        img_cb = composite_combined(img_hd, img_bx)
                    for slot in COSMOS_CAM_NAMES.get(cam_name, [cam_name]):
                        for lyr, img in [("hdmap", img_hd), ("bbox", img_bx), ("combined", img_cb)]:
                            if lyr not in args.layers or img is None:
                                continue
                            cv2.imwrite(
                                str(cosmos_v3_root / lyr / slot / f"{global_fi:06d}.jpg"),
                                img, [cv2.IMWRITE_JPEG_QUALITY, 92]
                            )

                if not sanity_done and _sanity_frame_idx is not None and global_fi == _sanity_frame_idx:
                    test_path = cosmos_v3_root / "hdmap" / "front_wide" / f"{global_fi:06d}.jpg"
                    img_check = cv2.imread(str(test_path))
                    if img_check is None or img_check.var() == 0:
                        raise RuntimeError(
                            f"Sanity FAILED: frame {global_fi} all-black or missing. ego_t={ego_t}"
                        )
                    print(f"[G5] Sanity PASSED at frame {global_fi}: var={img_check.var():.2f}")
                    sanity_done = True

                total_frames_written += 1

            chunk_done_flag.touch()
            elapsed = time.time() - t_start
            print(
                f"[G5] Chunk {chunk_idx+1}/{n_chunks} done. "
                f"frames_so_far={total_frames_written}  elapsed={elapsed:.1f}s"
            )

        total_elapsed = time.time() - t_start
        print(
            f"[G5] Export complete. "
            f"key={key}  chunks={n_chunks}  cams=7  frames={total_frames_written}  "
            f"elapsed={total_elapsed:.1f}s"
        )
        return {
            "out_dir": str(cosmos_v3_root),
            "chunks": n_chunks,
            "cams": 7,
            "frames": total_frames_written,
        }

    else:
        # --- Merged mode: iterate over each SEC in the merged scenario ---
        key = "_merged"
        merged_scenario_path = Path(args.merged_scenario).resolve()
        raw_root = Path("/home/youngjae/gpudrive/data/raw")
        out_root = Path(args.out_root).resolve()
        chunk_size = args.chunk_seconds * args.fps
        cosmos_v3_root = out_root / key / "cosmos_v3"

        print(f"[G5] MERGED mode: loading {merged_scenario_path}")
        with open(merged_scenario_path) as _f:
            merged_raw = json.load(_f)
        merged_objects = merged_raw["objects"]

        # Build sec -> object mapping (one ego object per SEC)
        sec_to_obj: dict[str, dict] = {}
        for obj in merged_objects:
            sec_label = obj.get("section", "")
            if sec_label and sec_label not in sec_to_obj:
                sec_to_obj[sec_label] = obj

        # Ordered list of all 34 SECs
        all_secs = [f"SEC{i:03d}" for i in range(1, 35)]

        # Pre-survey: which SECs appear in the merged scenario and have HD maps
        # Merged mode uses each object's position[] track (91 steps) as the ego
        # trajectory, NOT the full trajectory.geojson. This is the GPUDrive-native
        # approach: 'objects[*].position track' per the system prompt.
        # Full trajectory.geojson (463K total pts, 11h render) is deferred to per-SEC exports.
        step_dt = merged_raw.get("metadata", {}).get("step_dt", 0.1)

        valid_secs = []   # (sec, n_valid_frames)
        skipped_secs = []
        for sec in all_secs:
            sec_obj = sec_to_obj.get(sec)
            if sec_obj is None:
                skipped_secs.append((sec, "not in merged scenario objects"))
                continue
            # Check if HD map exists
            if not (raw_root / sec / "lanes.geojson").exists():
                skipped_secs.append((sec, "no HD map (lanes.geojson missing)"))
                continue
            valid_frames = sum(1 for v in sec_obj.get("valid", []) if v)
            if valid_frames == 0:
                skipped_secs.append((sec, "all scenario frames invalid"))
                continue
            valid_secs.append((sec, valid_frames))

        total_pts_estimate = sum(n for _, n in valid_secs)
        print(
            f"[G5] Merged export using scenario-window (objects[*].position) approach:\n"
            f"  {len(valid_secs)} valid SECs / {len(all_secs)} total\n"
            f"  {total_pts_estimate} total valid frames (91 steps/SEC × {len(valid_secs)} SECs)\n"
            f"  Source: GPUDrive merged scenario objects[*].position tracks\n"
            f"  (Full trajectory.geojson export deferred — use --mode=sec per SEC)"
        )
        for sec, n in valid_secs:
            print(f"  {sec}: {n} valid frames")
        if skipped_secs:
            print(f"[G5] Skipped SECs ({len(skipped_secs)}):")
            for sec, reason in skipped_secs:
                print(f"  {sec}: {reason}")

        # --- Dry-run report for merged ---
        if args.dry_run:
            n_chunks_total = sum(math.ceil(n / chunk_size) for _, n in valid_secs)
            total_imgs = total_pts_estimate * 7 * len(args.layers)
            size_mb = total_pts_estimate * 7 * len(args.layers) * 15_000 / 1e6  # 15KB/JPEG avg
            est_min = total_pts_estimate / 11.6 / 60  # ~11.6 frames/sec from SEC003 benchmark
            print(
                f"[DRY-RUN MERGED] valid_secs={len(valid_secs)}  total_frames={total_pts_estimate}  "
                f"chunk_size={chunk_size}  total_chunks={n_chunks_total}  cams=7  "
                f"layers={args.layers}  total_images={total_imgs}  "
                f"est_disk={size_mb:.0f}MB  est_time={est_min:.1f}min"
            )
            return

        rig, _ = build_camera_rig()

        # Pre-create all output directories
        for lyr in args.layers:
            for cam_def in rig:
                for slot in COSMOS_CAM_NAMES.get(cam_def["name"], [cam_def["name"]]):
                    (cosmos_v3_root / lyr / slot).mkdir(parents=True, exist_ok=True)

        total_frames_written = 0
        total_chunks_written = 0
        global_frame_offset = 0
        chunk_idx_cursor = 0
        sanity_done_ref = [False]

        for sec, n_valid in valid_secs:
            print(f"\n[G5] === SEC: {sec} ({n_valid} valid frames) ===")

            # Build ego trajectory from scenario object's position[] track
            sec_obj = sec_to_obj[sec]
            traj = _object_position_to_traj(sec_obj, step_dt=step_dt)
            if not traj:
                print(f"  [G5/{sec}] WARNING: no valid poses in object track — skipping.")
                skipped_secs.append((sec, "no valid poses after filtering"))
                continue

            # Load HD map
            hdmap = load_hdmap(raw_root / sec)
            if not hdmap:
                print(f"  [G5/{sec}] WARNING: no HD map layers — hdmap channel will be all-black.")

            # All objects for this SEC (ego + NPCs)
            sec_objects = [obj for obj in merged_objects if obj.get("section") == sec]
            ego_in_sec_objects = 0
            for _oi, _obj in enumerate(sec_objects):
                if _obj.get("mark_as_expert"):
                    ego_in_sec_objects = _oi
                    break

            print(
                f"  [G5/{sec}] traj_poses={len(traj)}, objects={len(sec_objects)}, "
                f"ego_idx={ego_in_sec_objects}, "
                f"global_frame_offset={global_frame_offset}"
            )

            frames_this_sec, next_chunk_cursor = _render_sec_frames(
                sec=sec,
                traj=traj,
                objects=sec_objects,
                ego_idx_in_objects=ego_in_sec_objects,
                hdmap=hdmap,
                cosmos_v3_root=cosmos_v3_root,
                chunk_size=chunk_size,
                layers=args.layers,
                rig=rig,
                global_frame_offset=global_frame_offset,
                chunk_idx_offset=chunk_idx_cursor,
                sanity_done_ref=sanity_done_ref,
            )

            elapsed = time.time() - t_start
            print(
                f"  [G5/{sec}] Done: frames={frames_this_sec}  "
                f"cumulative={total_frames_written + frames_this_sec}  "
                f"elapsed={elapsed:.1f}s"
            )

            global_frame_offset += len(traj)
            chunk_idx_cursor = next_chunk_cursor
            total_frames_written += frames_this_sec
            total_chunks_written += math.ceil(len(traj) / chunk_size)

        total_elapsed = time.time() - t_start
        print(
            f"\n[G5] Merged export complete. "
            f"secs={len(valid_secs)}  chunks={total_chunks_written}  "
            f"cams=7  frames={total_frames_written}  "
            f"elapsed={total_elapsed:.1f}s"
        )
        return {
            "out_dir": str(cosmos_v3_root),
            "chunks": total_chunks_written,
            "cams": 7,
            "frames": total_frames_written,
        }


def main() -> None:
    """Parse arguments and dispatch to export_cosmos_v3 or dry-run."""
    parser = argparse.ArgumentParser(
        prog="cosmos_hdmap_exporter",
        description=(
            "G5: Cosmos Transfer v3 HDMap conditioning exporter for GPUDrive Gangnam. "
            "Renders hdmap/, bbox/, combined/ JPEG frames for 7 camera slots."
        ),
    )

    parser.add_argument(
        "--mode",
        choices=["sec", "merged"],
        required=True,
        help="'sec' for a single SEC, 'merged' for the full Gangnam merged scenario.",
    )
    parser.add_argument(
        "--sec",
        default=None,
        metavar="SECXXX",
        help="SEC identifier (e.g. SEC003). Required when --mode=sec.",
    )
    parser.add_argument(
        "--merged-scenario",
        default="data/processed/b110/_merged_gangnam.json",
        metavar="PATH",
        help="Path to merged scenario JSON. Used when --mode=merged.",
    )
    parser.add_argument(
        "--scenario-root",
        default="/home/youngjae/gpudrive/data/processed/b110",
        metavar="PATH",
        help="Directory containing per-SEC scenario JSON files (default: data/processed/b110/).",
    )
    parser.add_argument(
        "--gnss",
        default=None,
        metavar="PATH",
        help="Override path to GNSS-INS trajectory file (CSV or Parquet). "
             "If omitted, defaults to data/raw/<SEC>/trajectory.geojson.",
    )
    parser.add_argument(
        "--chunk-seconds",
        type=int,
        default=20,
        metavar="N",
        help="Seconds per output chunk (default: 20).",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=10,
        help="Trajectory sample rate in Hz (default: 10).",
    )
    parser.add_argument(
        "--out-root",
        default="/home/youngjae/gpudrive/data/processed/cosmos",
        metavar="PATH",
        help="Root output directory (default: data/processed/cosmos).",
    )
    parser.add_argument(
        "--layers",
        nargs="+",
        choices=["hdmap", "bbox", "combined"],
        default=["hdmap", "bbox", "combined"],
        help="Which conditioning channels to render (default: all three).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print camera count, chunk count, and expected frame count without rendering.",
    )

    args = parser.parse_args()

    # Validate mode-specific required args
    if args.mode == "sec" and not args.sec:
        parser.error("--sec SECXXX is required when --mode=sec")
    if args.mode == "merged" and not args.merged_scenario:
        parser.error("--merged-scenario PATH is required when --mode=merged")

    export_cosmos_v3(args)


if __name__ == "__main__":
    main()
