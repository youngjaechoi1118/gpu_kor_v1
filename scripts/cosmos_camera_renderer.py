"""Stub `camera_renderer` for Cosmos v3 export when AV-Simulator's tools/ tree is unavailable.

Provides DEFAULT_6CAM_RIG, CAM_INTRINSICS, compute_world_to_cam matching the
calling convention at /tmp/av-simulator/export/cosmos_v3.py:90,137. Per the
agent spec (`.claude/agents/cosmos-hdmap-exporter.md` lines 32-34), fall back
to a neutral 1920×1536 90° HFOV pinhole at ego z=1.5 m with the standard
6-cam ring offsets.
"""
from __future__ import annotations

import math

import numpy as np


# 6 cameras at z=1.5 m above ego.
# yaw_deg measured CCW from forward (=ego heading). Pitch slightly down (-5°)
# to capture the road. Roll 0.
DEFAULT_6CAM_RIG = [
    {"name": "front",       "yaw_deg":   0.0, "pitch_deg": -5.0, "roll_deg": 0.0, "z": 1.5},
    {"name": "front_left",  "yaw_deg":  60.0, "pitch_deg": -5.0, "roll_deg": 0.0, "z": 1.5},
    {"name": "front_right", "yaw_deg": -60.0, "pitch_deg": -5.0, "roll_deg": 0.0, "z": 1.5},
    {"name": "rear_left",   "yaw_deg": 120.0, "pitch_deg": -5.0, "roll_deg": 0.0, "z": 1.5},
    {"name": "rear_right",  "yaw_deg": -120.0, "pitch_deg": -5.0, "roll_deg": 0.0, "z": 1.5},
    {"name": "rear",        "yaw_deg": 180.0, "pitch_deg": -5.0, "roll_deg": 0.0, "z": 1.5},
]

# 90° HFOV at 1920×1536 → fx ≈ 960. (90° HFOV → tan(45°)=1 → fx = W/2).
CAM_INTRINSICS = {
    cam["name"]: {"fx": 960.0, "fy": 960.0, "cx": 960.0, "cy": 768.0}
    for cam in DEFAULT_6CAM_RIG
}


def _yaw_to_R(yaw_rad: float) -> np.ndarray:
    """3D rotation about Z (CCW positive)."""
    c, s = math.cos(yaw_rad), math.sin(yaw_rad)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=np.float64)


def _R_xyz(yaw, pitch, roll) -> np.ndarray:
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    return Rz @ Ry @ Rx


def compute_world_to_cam(ego_t, ego_r, cam_def, intr) -> tuple[np.ndarray, np.ndarray]:
    """Build a (3,4) world→cam matrix for a single camera attached to the ego.

    `ego_t` = [x, y, z] world ego center (we lift z by cam_def['z'] for cam height).
    `ego_r` = ego yaw in **radians** (math frame: 0=East, CCW). cosmos_v3.py passes
    a quaternion-like dict in production; we accept either.

    Returns (K, w2c) where w2c is 4×4. Cosmos cosmos_v3.py:137 only uses w2c.
    """
    # Accept either scalar yaw or dict with 'yaw'/'qx,qy,qz,qw'
    if isinstance(ego_r, dict):
        yaw = ego_r.get("yaw")
        if yaw is None and "qz" in ego_r:
            qx, qy, qz, qw = ego_r.get("qx", 0), ego_r.get("qy", 0), ego_r.get("qz", 0), ego_r.get("qw", 1)
            yaw = math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))
        yaw = float(yaw or 0.0)
    else:
        yaw = float(ego_r)

    cam_yaw = yaw + math.radians(cam_def.get("yaw_deg", 0.0))
    cam_pitch = math.radians(cam_def.get("pitch_deg", -5.0))
    cam_roll = math.radians(cam_def.get("roll_deg", 0.0))
    R_world_cam = _R_xyz(cam_yaw, cam_pitch, cam_roll)

    # Camera center in world (slight forward bias 1.5 m so we see the road).
    forward = np.array([math.cos(cam_yaw), math.sin(cam_yaw), 0.0])
    cam_z = float(cam_def.get("z", 1.5))
    cam_center = np.array([float(ego_t[0]), float(ego_t[1]), float(ego_t[2] if len(ego_t) > 2 else 0.0) + cam_z]) + 1.5 * forward

    # Standard pinhole convention: cam X right, cam Y down, cam Z forward.
    # Convert from "world: x fwd, y left, z up" frame → standard cam frame.
    R_world_to_world_axis = R_world_cam  # ego → camera-yawed world
    flip = np.array([
        [0, -1, 0],   # cam_x = -world_y
        [0,  0, -1],  # cam_y = -world_z
        [1,  0,  0],  # cam_z =  world_x
    ], dtype=np.float64)
    R = flip @ R_world_to_world_axis.T
    t = -R @ cam_center

    w2c = np.eye(4)
    w2c[:3, :3] = R
    w2c[:3, 3] = t

    K = np.array([
        [intr.get("fx", 960.0), 0, intr.get("cx", 960.0)],
        [0, intr.get("fy", 960.0), intr.get("cy", 768.0)],
        [0, 0, 1],
    ], dtype=np.float64)
    return K, w2c
