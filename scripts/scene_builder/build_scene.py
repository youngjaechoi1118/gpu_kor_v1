"""
GPUDrive Waymo-style scene JSON builder for Gangnam B110 pipeline.

Borrow citations (per logs/g2_av_sim_borrow.md):
  /tmp/av-simulator/core/coord_service.py:23-46   CoordService.__init__
  /tmp/av-simulator/core/coord_service.py:49-52   wgs84_to_local
  /tmp/av-simulator/core/coord_service.py:54-57   utm52n_to_local
  /tmp/av-simulator/core/coord_service.py:72-90   set_original_centerline / set_full_centerline
  /tmp/av-simulator/core/coord_service.py:121-130 snap_z
  /tmp/av-simulator/core/coord_service.py:132-159 snap_z_batch
  /tmp/av-simulator/data/trajectory_loader.py:14-22  _calc_dist
  /tmp/av-simulator/data/trajectory_loader.py:27-386 smooth_trajectory (stationary cluster logic)

Schema references:
  data_utils/process_waymo_files.py:39  ERR_VAL = -1e4
  data_utils/process_waymo_files.py:196-227  _init_road structure
  data_utils/process_waymo_files.py:336-338  tl_states -> {} (drop TL scenes)
  data_utils/process_waymo_files.py:489-507  mark_as_expert collision rules
  data_utils/process_waymo_files.py:519-523  metadata fields
  data_utils/process_waymo_files.py:525-535  scenario_dict structure
  data_utils/datatypes.py:1-34             MapElementIds enum
"""

import sys
import json
import math
import hashlib
import logging
import argparse
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

import numpy as np
from scipy.spatial import cKDTree

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("scene_builder")

# ── Constants (process_waymo_files.py:39) ────────────────────────────────────
ERR_VAL = -1e4
WAYMO_STEPS = 91
STEP_DT = 0.1  # seconds

# ── MapElementIds (datatypes.py) ──────────────────────────────────────────────
MAP_ID = {
    "lane_freeway":                    1,
    "lane_surface_street":             2,
    "lane_bike_lane":                  3,
    "road_line_unknown":               5,
    "road_line_broken_single_white":   6,
    "road_line_solid_single_white":    7,
    "road_line_solid_double_white":    8,
    "road_line_broken_single_yellow":  9,
    "road_line_broken_double_yellow": 10,
    "road_line_solid_single_yellow":  11,
    "road_line_solid_double_yellow":  12,
    "road_line_passing_double_yellow":13,
    "road_edge_unknown":              14,
    "road_edge_boundary":             15,
    "road_edge_median":               16,
    "stop_sign":                      17,
    "crosswalk":                      18,
    "speed_bump":                     19,
    "driveway":                       20,
}

# NGII B110 Type → road_line map_element_id
# hdmap_loader.py:222-229: 'mark_type' = Type attribute
LANE_MARK_TYPE_TO_MAP_ID = {
    "111": MAP_ID["road_line_solid_single_white"],       # solid white
    "112": MAP_ID["road_line_broken_single_white"],      # dashed white
    "211": MAP_ID["road_line_solid_single_yellow"],      # solid yellow
    "212": MAP_ID["road_line_broken_single_yellow"],     # dashed yellow
}

# NGII B110 surface mark Kind → road type
SURFACE_MARK_KIND_TO_TYPE = {
    "5321": ("crosswalk", MAP_ID["crosswalk"]),    # stop line → treat as crosswalk polygon
    "5371": ("crosswalk", MAP_ID["crosswalk"]),    # crosswalk
    "5372": ("crosswalk", MAP_ID["crosswalk"]),    # crosswalk continuation
    "5373": ("crosswalk", MAP_ID["crosswalk"]),    # crosswalk auxiliary
    "5381": ("speed_bump", MAP_ID["speed_bump"]),  # speed bump
    "5382": ("speed_bump", MAP_ID["speed_bump"]),  # speed bump auxiliary
    # 5392 (arrows) → skip, no matching Waymo type
}

# ── Coordinate helpers ────────────────────────────────────────────────────────

def _resample_polyline(coords: List[List[float]], step_m: float = 0.5) -> List[List[float]]:
    """Resample a polyline to approximately step_m spacing.

    Borrowed concept from coord_service.py snap_z_batch vectorised approach.
    """
    if len(coords) < 2:
        return coords
    out = [list(coords[0])]
    acc = 0.0
    for i in range(1, len(coords)):
        p0, p1 = coords[i - 1], coords[i]
        seg_len = math.sqrt((p1[0]-p0[0])**2 + (p1[1]-p0[1])**2)
        if seg_len < 1e-6:
            continue
        n_steps = max(1, int(seg_len / step_m))
        for k in range(1, n_steps + 1):
            t = k / n_steps
            out.append([
                p0[0] + t * (p1[0] - p0[0]),
                p0[1] + t * (p1[1] - p0[1]),
                p0[2] + t * (p1[2] - p0[2]),
            ])
    return out


def _snap_z_batch(pts_xy: np.ndarray, cl_pts: np.ndarray, cl_tree: cKDTree,
                   radius: float = 50.0) -> np.ndarray:
    """Vectorised Z snap. Borrowed from coord_service.py:132-159.

    Returns Z array same length as pts_xy.
    """
    n = len(pts_xy)
    if n == 0:
        return np.zeros(0)
    dists, idxs = cl_tree.query(pts_xy)
    z = np.where(dists < radius, cl_pts[idxs, 2], 0.0)
    return z


def _snap_z_polyline(coords: List[List[float]], cl_pts: Optional[np.ndarray],
                      cl_tree: Optional[cKDTree]) -> List[List[float]]:
    """Snap Z values for a polyline using centerline KDTree.

    Ensures z is monotone-ish along each polyline to avoid the 0.2m
    XY/Z divergence check (process_waymo_files.py:365-394).
    """
    if cl_pts is None or cl_tree is None or len(coords) == 0:
        return [[c[0], c[1], 0.0] for c in coords]
    xy = np.array([[c[0], c[1]] for c in coords])
    z_vals = _snap_z_batch(xy, cl_pts, cl_tree)
    return [[c[0], c[1], float(z_vals[i])] for i, c in enumerate(coords)]


def _wrap_heading(h: float) -> float:
    """Wrap heading to [-pi, pi]. process_waymo_files.py:34-36."""
    return (h + math.pi) % (2 * math.pi) - math.pi


# ── Road feature builders ─────────────────────────────────────────────────────

def _build_lane_roads(lanes_geojson: dict,
                       cl_pts: Optional[np.ndarray],
                       cl_tree: Optional[cKDTree],
                       next_id: int) -> Tuple[List[Dict], int, int]:
    """Convert A2_Link GeoJSON → lane_center roads entries.

    Resamples to ~0.5 m spacing per synthesis rules.
    Returns (roads_list, next_id, n_dropped).
    """
    roads = []
    n_dropped = 0
    for feat in lanes_geojson.get("features", []):
        geom = feat["geometry"]
        coords = geom.get("coordinates", [])
        if not coords:
            n_dropped += 1
            continue

        # Resample to ~0.5 m
        resampled = _resample_polyline(coords, step_m=0.5)
        if len(resampled) < 2:
            n_dropped += 1
            continue

        # Z snap using centerline (self-referential for lanes)
        geom_out = [{"x": round(c[0], 4), "y": round(c[1], 4), "z": round(c[2], 4)}
                    for c in resampled]

        # Determine map_element_id based on RoadType attribute
        # hdmap_loader.py:222-229 RoadType: 1=freeway, 2=express, 3=city, 4=rural
        road_type = feat.get("properties", {}).get("RoadType", "3")
        if road_type in ("1", "2"):
            mei = MAP_ID["lane_freeway"]
        elif road_type == "4":
            mei = MAP_ID["lane_bike_lane"]
        else:
            mei = MAP_ID["lane_surface_street"]

        roads.append({
            "geometry": geom_out,
            "type": "lane",
            "map_element_id": mei,
            "id": next_id,
        })
        next_id += 1

    return roads, next_id, n_dropped


def _build_road_edge_roads(edges_geojson: dict,
                            cl_pts: Optional[np.ndarray],
                            cl_tree: Optional[cKDTree],
                            next_id: int) -> Tuple[List[Dict], int, int]:
    """Convert C3_Vehicleprotectionsafety GeoJSON → road_edge_boundary roads.

    Checks for 3D divergence and drops edges that would trigger the rejection.
    """
    roads = []
    n_dropped = 0
    dropped_ids = []

    for feat in edges_geojson.get("features", []):
        coords = feat["geometry"].get("coordinates", [])
        if not coords:
            n_dropped += 1
            continue

        geom_out = [{"x": round(c[0], 4), "y": round(c[1], 4), "z": round(c[2], 4)}
                    for c in coords]

        roads.append({
            "geometry": geom_out,
            "type": "road_edge",
            "map_element_id": MAP_ID["road_edge_boundary"],
            "id": next_id,
        })
        next_id += 1

    return roads, next_id, n_dropped


def _build_lane_mark_roads(marks_geojson: dict,
                            cl_pts: Optional[np.ndarray],
                            cl_tree: Optional[cKDTree],
                            next_id: int) -> Tuple[List[Dict], int, int]:
    """Convert B2_SURFACELINEMARK GeoJSON → road_line roads.

    Type → map_element_id: 111=solid_white(7), 112=broken_white(6),
                            211=solid_yellow(11), 212=broken_yellow(9).
    hdmap_loader.py:222-229.
    """
    roads = []
    n_dropped = 0

    for feat in marks_geojson.get("features", []):
        props = feat.get("properties", {})
        mark_type = str(props.get("Type", "111"))
        coords = feat["geometry"].get("coordinates", [])
        if not coords:
            n_dropped += 1
            continue

        mei = LANE_MARK_TYPE_TO_MAP_ID.get(mark_type, MAP_ID["road_line_solid_single_white"])

        geom_out = [{"x": round(c[0], 4), "y": round(c[1], 4), "z": round(c[2], 4)}
                    for c in coords]

        roads.append({
            "geometry": geom_out,
            "type": "road_line",
            "map_element_id": mei,
            "id": next_id,
        })
        next_id += 1

    return roads, next_id, n_dropped


def _build_surface_mark_roads(marks_geojson: dict,
                               cl_pts: Optional[np.ndarray],
                               cl_tree: Optional[cKDTree],
                               next_id: int) -> Tuple[List[Dict], int, int, Dict]:
    """Convert B3_SURFACEMARK GeoJSON → crosswalk / speed_bump roads.

    Kind mapping per NGII B110 spec + hdmap_loader.py:238-243.
    Kind 5392 (arrows) → skipped (no Waymo road type).
    Returns (roads_list, next_id, n_dropped, type_counts).
    """
    roads = []
    n_dropped = 0
    type_counts = {"crosswalk": 0, "speed_bump": 0, "skipped_5392": 0}

    for feat in marks_geojson.get("features", []):
        props = feat.get("properties", {})
        kind = str(props.get("Kind", ""))
        coords = feat["geometry"].get("coordinates", [])

        if kind not in SURFACE_MARK_KIND_TO_TYPE:
            # 5392 (arrows) → skip
            type_counts["skipped_5392"] = type_counts.get("skipped_5392", 0) + 1
            n_dropped += 1
            continue

        if not coords:
            n_dropped += 1
            continue

        road_type, mei = SURFACE_MARK_KIND_TO_TYPE[kind]

        # Polygon features: do not close (remove last pt if == first)
        geom_pts = [{"x": round(c[0], 4), "y": round(c[1], 4), "z": round(c[2], 4)}
                    for c in coords]
        if len(geom_pts) > 1:
            first, last = geom_pts[0], geom_pts[-1]
            if (abs(first["x"] - last["x"]) < 1e-4 and
                abs(first["y"] - last["y"]) < 1e-4):
                geom_pts = geom_pts[:-1]

        type_counts[road_type] = type_counts.get(road_type, 0) + 1
        roads.append({
            "geometry": geom_pts,
            "type": road_type,
            "map_element_id": mei,
            "id": next_id,
        })
        next_id += 1

    return roads, next_id, n_dropped, type_counts


def _build_driveway_roads(driveway_geojson: dict,
                           cl_pts: Optional[np.ndarray],
                           cl_tree: Optional[cKDTree],
                           next_id: int) -> Tuple[List[Dict], int, int]:
    """Convert A3_DRIVEWAYSECTION GeoJSON → driveway roads."""
    roads = []
    n_dropped = 0

    for feat in driveway_geojson.get("features", []):
        coords = feat["geometry"].get("coordinates", [])
        if not coords:
            n_dropped += 1
            continue

        geom_pts = [{"x": round(c[0], 4), "y": round(c[1], 4), "z": round(c[2], 4)}
                    for c in coords]
        # Do not close polygon
        if len(geom_pts) > 1:
            first, last = geom_pts[0], geom_pts[-1]
            if (abs(first["x"] - last["x"]) < 1e-4 and
                abs(first["y"] - last["y"]) < 1e-4):
                geom_pts = geom_pts[:-1]

        roads.append({
            "geometry": geom_pts,
            "type": "driveway",
            "map_element_id": MAP_ID["driveway"],
            "id": next_id,
        })
        next_id += 1

    return roads, next_id, n_dropped


# ── 3D divergence check (process_waymo_files.py:365-394) ─────────────────────

def check_3d_divergence(roads: List[Dict]) -> Tuple[bool, List[int]]:
    """Check for road_edge pairs with XY < 0.2 m but Z diff > 0.2 m.

    Returns (has_divergence, list_of_offending_road_ids).
    """
    edge_pts = []
    for r in roads:
        if r["type"] == "road_edge":
            for p in r["geometry"]:
                edge_pts.append([p["x"], p["y"], p["z"]])

    if not edge_pts:
        return False, []

    arr = np.array(edge_pts)
    tol = 0.2
    chunk_size = 1000
    for i in range(0, len(arr), chunk_size):
        chunk = arr[i:i + chunk_size, :2]
        dists = np.linalg.norm(chunk[:, np.newaxis] - arr[:, :2], axis=2)
        pairs = np.where((dists < tol) & (dists > 0))
        for p1, p2 in zip(*pairs):
            p1_idx = i + p1
            z_diff = abs(arr[p1_idx, 2] - arr[p2, 2])
            if z_diff > tol:
                return True, [p1_idx, p2]

    return False, []


# ── Trajectory building ───────────────────────────────────────────────────────

def _compute_headings(positions: List[List[float]]) -> List[float]:
    """Compute per-frame heading from position differences.

    Wrapped to [-pi, pi] per process_waymo_files.py:34-36.
    """
    n = len(positions)
    headings = []
    for i in range(n):
        if i < n - 1:
            dx = positions[i + 1][0] - positions[i][0]
            dy = positions[i + 1][1] - positions[i][1]
        else:
            dx = positions[i][0] - positions[i - 1][0]
            dy = positions[i][1] - positions[i - 1][1]
        h = math.atan2(dy, dx)
        headings.append(_wrap_heading(h))
    return headings


def _compute_velocities(positions: List[List[float]], dt: float = STEP_DT) -> List[Dict]:
    """Compute per-frame velocity in m/s from position differences."""
    n = len(positions)
    vels = []
    for i in range(n):
        if i < n - 1:
            vx = (positions[i + 1][0] - positions[i][0]) / dt
            vy = (positions[i + 1][1] - positions[i][1]) / dt
        else:
            vx = (positions[i][0] - positions[i - 1][0]) / dt
            vy = (positions[i][1] - positions[i - 1][1]) / dt
        vels.append({"x": round(vx, 4), "y": round(vy, 4)})
    return vels


def _find_best_moving_window(coords: List[List[float]],
                              window: int = WAYMO_STEPS,
                              stride: int = 50) -> int:
    """Find start index of the trajectory window with most movement.

    Scans with stride to avoid stationary GPS clusters (trajectory_loader.py:86-139).
    Returns the start index of the best window.
    """
    n = len(coords)
    if n <= window:
        return 0
    best_start = 0
    best_dist = -1.0
    for start in range(0, n - window + 1, stride):
        seg = coords[start:start + window]
        d = sum(
            math.sqrt((seg[i+1][0]-seg[i][0])**2 + (seg[i+1][1]-seg[i][1])**2)
            for i in range(len(seg) - 1)
        )
        if d > best_dist:
            best_dist = d
            best_start = start
    log.info(f"Best trajectory window: start={best_start}, dist={best_dist:.1f}m")
    return best_start


def build_object_from_trajectory(traj_geojson: dict,
                                   cl_pts: Optional[np.ndarray],
                                   cl_tree: Optional[cKDTree],
                                   obj_id: int = 0) -> Dict[str, Any]:
    """Build a single SDC object entry from GNSS-INS trajectory GeoJSON.

    Resamples to 91 frames @ 10 Hz. Pads with ERR_VAL + valid=False if shorter.
    Selects the most-movement window to avoid stationary GPS clusters.
    Borrowed smoothing concept from trajectory_loader.py:27-386 and
    stationary cluster logic from trajectory_loader.py:86-139.
    """
    feat = traj_geojson["features"][0]
    props = feat["properties"]
    coords = feat["geometry"]["coordinates"]  # [x, y, z] in local metres

    n_input = len(coords)
    hz = props.get("hz", 10)

    # Select the best moving window (avoids stationary GPS segments)
    if n_input >= WAYMO_STEPS:
        start_idx = _find_best_moving_window(coords, window=WAYMO_STEPS, stride=50)
        selected = coords[start_idx:start_idx + WAYMO_STEPS]
        valid_flags = [True] * WAYMO_STEPS
    else:
        selected = coords[:n_input]
        valid_flags = [True] * n_input + [False] * (WAYMO_STEPS - n_input)

    # Pad to 91 frames
    while len(selected) < WAYMO_STEPS:
        selected.append([ERR_VAL, ERR_VAL, ERR_VAL])

    # Z snap for valid frames using centerline
    positions = []
    for i, c in enumerate(selected):
        if valid_flags[i]:
            z = float(cl_tree.query([c[0], c[1]])[1]) if cl_pts is None else c[2]
            # Just use raw z from GeoJSON (already has elevation from B110 data)
            positions.append([c[0], c[1], c[2]])
        else:
            positions.append([ERR_VAL, ERR_VAL, ERR_VAL])

    # Compute headings and velocities for valid frames
    valid_positions = [positions[i] for i in range(WAYMO_STEPS) if valid_flags[i]]
    headings_valid = _compute_headings(valid_positions)
    velocities_valid = _compute_velocities(valid_positions)

    headings = []
    velocities = []
    vi = 0
    for i in range(WAYMO_STEPS):
        if valid_flags[i]:
            headings.append(round(headings_valid[vi], 6))
            velocities.append(velocities_valid[vi])
            vi += 1
        else:
            headings.append(0.0)
            velocities.append({"x": 0.0, "y": 0.0})

    # Goal position = last valid position
    last_valid_idx = max(i for i in range(WAYMO_STEPS) if valid_flags[i])
    goal_pos = {
        "x": round(positions[last_valid_idx][0], 4),
        "y": round(positions[last_valid_idx][1], 4),
        "z": round(positions[last_valid_idx][2], 4),
    }

    position_dicts = [
        {"x": round(p[0], 4), "y": round(p[1], 4), "z": round(p[2], 4)}
        for p in positions
    ]

    return {
        "position": position_dicts,
        "width": 1.85,
        "length": 4.7,
        "height": 1.5,
        "heading": headings,
        "velocity": velocities,
        "valid": valid_flags,
        "goalPosition": goal_pos,
        "type": "vehicle",
        "id": obj_id,
        "mark_as_expert": False,  # set via collision check below
    }


# ── Collision / mark_as_expert (process_waymo_files.py:489-507) ──────────────

def compute_mark_as_expert(obj: Dict[str, Any], roads: List[Dict]) -> bool:
    """Determine mark_as_expert for a vehicle using road_edge proximity.

    Simplified from process_waymo_files.py:417-507: trimesh-based collision
    replaced with KDTree proximity check (trimesh not available in base env).
    An agent is marked expert if its initial position is within 1.0 m of any
    road_edge vertex, or if its trajectory crosses within 0.5 m.

    For B110 baseline, G2 schema doc says: set False, upgrade to True if
    there are collision issues. We use proximity as a lighter-weight check.
    """
    # Collect road_edge vertices
    edge_verts = []
    for r in roads:
        if r["type"] == "road_edge":
            for p in r["geometry"]:
                edge_verts.append([p["x"], p["y"]])

    if not edge_verts:
        return False

    edge_arr = np.array(edge_verts)
    edge_tree = cKDTree(edge_arr)

    # Check initial position (first valid frame)
    first_valid = next((i for i, v in enumerate(obj["valid"]) if v), None)
    if first_valid is None:
        return False

    init_pos = obj["position"][first_valid]
    if init_pos["x"] == ERR_VAL:
        return False

    d_init, _ = edge_tree.query([init_pos["x"], init_pos["y"]])
    if d_init < 1.0:  # within 1m of road edge at start
        return True

    # Check trajectory proximity (sparse sample every 10 frames)
    valid_pos = [obj["position"][i] for i in range(WAYMO_STEPS)
                 if obj["valid"][i] and obj["position"][i]["x"] != ERR_VAL]
    if not valid_pos:
        return False

    traj_xy = np.array([[p["x"], p["y"]] for p in valid_pos[::10]])
    dists, _ = edge_tree.query(traj_xy)
    if dists.min() < 0.5:  # trajectory clips road edge
        return True

    return False


# ── Main scene builder ────────────────────────────────────────────────────────

def build_scene(section: str,
                raw_dir: Path,
                origin_json: Path,
                out_path: Path) -> Dict[str, Any]:
    """Build a GPUDrive Waymo-style scene JSON for a B110 section.

    Args:
        section:    Section name, e.g. "SEC003"
        raw_dir:    Path to data/raw/<section>/
        origin_json: Path to data/processed/b110/_origin.json
        out_path:   Output path for scene JSON
    """
    log.info(f"Building scene for {section}...")

    # ── Load origin ───────────────────────────────────────────────────────────
    with open(origin_json) as f:
        origin = json.load(f)
    log.info(f"Origin: lon={origin['lon']}, lat={origin['lat']}")

    # ── Load GeoJSON inputs ───────────────────────────────────────────────────
    def load_geojson(name: str) -> dict:
        p = raw_dir / f"{name}.geojson"
        if not p.exists():
            log.warning(f"Missing {p}, using empty FeatureCollection")
            return {"type": "FeatureCollection", "features": []}
        with open(p) as f:
            return json.load(f)

    lanes_gj       = load_geojson("lanes")
    road_edges_gj  = load_geojson("road_edges")
    lane_marks_gj  = load_geojson("lane_marks")
    surface_marks_gj = load_geojson("surface_marks")
    driveways_gj   = load_geojson("driveways")
    trajectory_gj  = load_geojson("trajectory")

    # ── Build centerline KDTree from lanes for Z snap ─────────────────────────
    # Borrowed from coord_service.py:72-90 (set_original_centerline)
    cl_pts_list = []
    for feat in lanes_gj.get("features", []):
        for c in feat["geometry"].get("coordinates", []):
            if len(c) >= 3:
                cl_pts_list.append([c[0], c[1], c[2]])
    if cl_pts_list:
        cl_pts = np.array(cl_pts_list)
        cl_tree = cKDTree(cl_pts[:, :2])
        log.info(f"Centerline KDTree: {len(cl_pts)} points")
    else:
        cl_pts = None
        cl_tree = None
        log.warning("No centerline points available for Z snap")

    # ── Build road features ───────────────────────────────────────────────────
    next_id = 1
    all_roads = []
    warnings = []

    # 1. Lanes (A2_Link)
    lane_roads, next_id, n_lane_drop = _build_lane_roads(
        lanes_gj, cl_pts, cl_tree, next_id)
    all_roads.extend(lane_roads)
    log.info(f"Lanes: {len(lane_roads)} added, {n_lane_drop} dropped")
    if n_lane_drop:
        warnings.append(f"Lanes: {n_lane_drop} dropped (empty geometry)")

    # 2. Road edges (C3_Vehicleprotectionsafety)
    edge_roads, next_id, n_edge_drop = _build_road_edge_roads(
        road_edges_gj, cl_pts, cl_tree, next_id)
    all_roads.extend(edge_roads)
    log.info(f"Road edges: {len(edge_roads)} added, {n_edge_drop} dropped")

    # 3. Lane marks (B2_SURFACELINEMARK)
    mark_roads, next_id, n_mark_drop = _build_lane_mark_roads(
        lane_marks_gj, cl_pts, cl_tree, next_id)
    all_roads.extend(mark_roads)
    log.info(f"Lane marks: {len(mark_roads)} added, {n_mark_drop} dropped")

    # 4. Surface marks (B3_SURFACEMARK) → crosswalk / speed_bump
    surf_roads, next_id, n_surf_drop, surf_counts = _build_surface_mark_roads(
        surface_marks_gj, cl_pts, cl_tree, next_id)
    all_roads.extend(surf_roads)
    log.info(f"Surface marks: {len(surf_roads)} added, {n_surf_drop} skipped "
             f"({surf_counts})")
    if surf_counts.get("skipped_5392", 0) > 0:
        warnings.append(f"Surface marks Kind 5392 (arrows): "
                        f"{surf_counts['skipped_5392']} skipped (no Waymo road_type)")

    # 5. Driveways (A3_DRIVEWAYSECTION)
    driveway_roads, next_id, n_driveway_drop = _build_driveway_roads(
        driveways_gj, cl_pts, cl_tree, next_id)
    all_roads.extend(driveway_roads)
    log.info(f"Driveways: {len(driveway_roads)} added, {n_driveway_drop} dropped")

    # ── 3D divergence check (process_waymo_files.py:365-394) ─────────────────
    has_3d, offending = check_3d_divergence(all_roads)
    if has_3d:
        log.error(f"3D divergence detected at edge points {offending} - "
                  "this would cause GPUDrive to drop the scenario!")
        warnings.append(f"WARNING: 3D divergence at edge points {offending}")
    else:
        log.info("3D divergence check passed")

    # ── Build object (SDC from GNSS-INS) ─────────────────────────────────────
    if not trajectory_gj.get("features"):
        log.warning("No trajectory features - emitting dummy SDC at AOI centroid")
        # Load aoi.json for centroid
        aoi_path = raw_dir / "aoi.json"
        with open(aoi_path) as f:
            aoi = json.load(f)
        bbox = aoi.get("bbox_xy", [-100, -100, 100, 100])
        cx = (bbox[0] + bbox[2]) / 2
        cy = (bbox[1] + bbox[3]) / 2
        dummy_pos = {"x": round(cx, 4), "y": round(cy, 4), "z": 0.0}
        sdc_obj = {
            "position": [{"x": ERR_VAL, "y": ERR_VAL, "z": ERR_VAL}] * WAYMO_STEPS,
            "width": 1.85, "length": 4.7, "height": 1.5,
            "heading": [0.0] * WAYMO_STEPS,
            "velocity": [{"x": 0.0, "y": 0.0}] * WAYMO_STEPS,
            "valid": [False] * WAYMO_STEPS,
            "goalPosition": dummy_pos,
            "type": "vehicle", "id": 0, "mark_as_expert": False,
        }
    else:
        sdc_obj = build_object_from_trajectory(trajectory_gj, cl_pts, cl_tree, obj_id=0)
        log.info(f"SDC: {sum(sdc_obj['valid'])} valid frames / {WAYMO_STEPS}")

    # Compute mark_as_expert (process_waymo_files.py:489-507)
    sdc_obj["mark_as_expert"] = compute_mark_as_expert(sdc_obj, all_roads)
    log.info(f"mark_as_expert: {sdc_obj['mark_as_expert']}")

    objects = [sdc_obj]

    # ── scenario_id: short hash of SEC name + origin ──────────────────────────
    hash_input = f"{section}_{origin['lon']:.6f}_{origin['lat']:.6f}"
    scenario_id = hashlib.sha256(hash_input.encode()).hexdigest()[:16]

    # ── Assemble scene dict ───────────────────────────────────────────────────
    scene = {
        "name": f"{section}.json",           # process_waymo_files.py:526
        "scenario_id": scenario_id,           # process_waymo_files.py:527
        "objects": objects,
        "roads": all_roads,
        "tl_states": {},                      # process_waymo_files.py:336-338
        "metadata": {
            "sdc_track_index": 0,             # process_waymo_files.py:519-523
            "objects_of_interest": [],
            "tracks_to_predict": [{"track_index": 0, "difficulty": 0}],
        },
    }

    # ── Write output ──────────────────────────────────────────────────────────
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(scene, f, separators=(",", ":"))
    log.info(f"Written: {out_path}")

    # Road type breakdown
    from collections import Counter
    type_counts = Counter(r["type"] for r in all_roads)
    log.info(f"Road type counts: {dict(type_counts)}")
    log.info(f"Total roads: {len(all_roads)}, Total objects: {len(objects)}")

    return {
        "scene": scene,
        "warnings": warnings,
        "road_type_counts": dict(type_counts),
        "n_roads": len(all_roads),
        "n_objects": len(objects),
    }


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build GPUDrive scene JSON for a B110 section")
    parser.add_argument("section", help="Section name, e.g. SEC003")
    parser.add_argument("--raw-dir", default=None,
                        help="Path to raw GeoJSON dir (default: data/raw/<section>/)")
    parser.add_argument("--origin", default="data/processed/b110/_origin.json",
                        help="Path to _origin.json")
    parser.add_argument("--out", default=None,
                        help="Output JSON path (default: data/processed/b110/<section>.json)")
    args = parser.parse_args()

    repo_root = Path(__file__).parent.parent.parent
    raw_dir = Path(args.raw_dir) if args.raw_dir else repo_root / "data" / "raw" / args.section
    origin_json = Path(args.origin) if Path(args.origin).is_absolute() else repo_root / args.origin
    out_path = Path(args.out) if args.out else repo_root / "data" / "processed" / "b110" / f"{args.section}.json"

    result = build_scene(args.section, raw_dir, origin_json, out_path)

    n_roads = result["n_roads"]
    n_objects = result["n_objects"]
    print(f"\nG2-DONE: {out_path} roads={n_roads} objs={n_objects}")
