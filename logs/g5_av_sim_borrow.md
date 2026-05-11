# G5 AV-Simulator Borrow Analysis

Generated: 2026-05-08  
Purpose: Document what is borrowed line-by-line from the AV-Simulator reference for the GPUDrive Gangnam Cosmos Transfer v3 HDMap exporter.

---

## a) Summary

The AV-Simulator cosmos v3 exporter (`/tmp/av-simulator/export/cosmos_v3.py`) renders HD map polylines and 3D bounding-box wireframes from 6 physical camera viewpoints and writes three image channels per camera per frame: `hdmap/`, `bbox/`, and `combined/`. Frames are stored as `{cam}/{frame:06d}.jpg` at 1920×1536 resolution. The exporter already implements the exact Cosmos Transfer v3 color scheme, pinhole projection math, and 12-edge 3D bbox rendering.

The companion module `camera_renderer.py` (found at `/home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/tools/camera_renderer.py`) provides `DEFAULT_6CAM_RIG`, `CAM_INTRINSICS`, and `compute_world_to_cam` — all directly reusable in the GPUDrive context. The parts that require adaptation for GPUDrive are: (1) the ego pose source changes from AV-Simulator's `frames` list (dict with `translation`/`rotation`/`npcs`) to GPUDrive's scenario JSON `objects[*]` track keyed by GNSS-INS timestamps; (2) the NPC `npcs` list must be reconstructed from GPUDrive's `objects` array filtered to non-ego agents; (3) the HD map dict must be loaded from per-SEC GeoJSON files rather than AV-Simulator's internal `hdmap` dict; and (4) the 20-second chunking logic does not exist in `cosmos_v3.py` — it must be implemented in GPUDrive's exporter. The elevation-snapping dependencies (`mesh_builder._build_elevation_tree`, `_snap_z_to_road`) are AV-Simulator-internal and will be replaced by a simple Z=0 passthrough or a lightweight KD-tree built from the GeoJSON centerline layer.

---

## b) Constants

### V3_HDMAP
Source: `/tmp/av-simulator/export/cosmos_v3.py:15-20`

```python
V3_HDMAP = {
    "lane_line": (249, 183, 98), "B2_laneline": (249, 183, 98),
    "road_edge": (232, 1, 253), "C3_guardrail": (232, 1, 253),
    "stop_line": (59, 179, 108),
    "B3_surfacemark": (255, 93, 139),
}
```

All values are BGR tuples for OpenCV.

### V3_BBOX
Source: `/tmp/av-simulator/export/cosmos_v3.py:21-24`

```python
V3_BBOX = {
    "car": {"dark": (136, 46, 0), "light": (255, 206, 126)},
    "pedestrian": {"dark": (62, 0, 148), "light": (171, 124, 255)},
}
```

The `camera_renderer.py` expands this with truck/cyclist/motorcycle in `VEHICLE_COLORS` / `VEHICLE_COLORS_LIGHT` at `/home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/tools/camera_renderer.py:213-229`.

### COSMOS_CAM_NAMES
Source: `/tmp/av-simulator/export/cosmos_v3.py:29-36`

```python
COSMOS_CAM_NAMES = {
    "front":       ["front_wide", "front_tele"],
    "front_right": ["cross_right"],
    "rear_right":  ["rear_right"],
    "rear":        ["rear"],
    "rear_left":   ["rear_left"],
    "front_left":  ["cross_left"],
}
```

The `front` camera is duplicated into both `front_wide` and `front_tele` Cosmos slots. This mapping is the authoritative Cosmos Transfer v3 folder convention.

---

## c) export_cosmos_v3 Signature

Source: `/tmp/av-simulator/export/cosmos_v3.py:76-89`

```python
def export_cosmos_v3(out_dir, frames, hdmap, det_frames=None, det_ego_xy=None):
```

| Argument | Type | Meaning |
|---|---|---|
| `out_dir` | `str \| Path` | Root output dir; `cosmos_v3/` sub-dir is created inside |
| `frames` | `list[dict]` | Ego pose sequence: each dict must have `"translation"` [x,y,z], `"rotation"` [w,x,y,z] quaternion, and optionally `"npcs"` list |
| `hdmap` | `dict` | Layer-name → layer-data dict; each value has `"elements"` list; each element has `"points"` or `"polygon"` |
| `det_frames` | unused | Reserved for external detection frames (not used) |
| `det_ego_xy` | unused | Reserved (not used) |

For GPUDrive adaptation: `frames` will be constructed from the GNSS-INS trajectory (pose per timestamp), and `hdmap` will be loaded from GeoJSON files.

---

## d) Camera Rig

Source: `/home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/tools/camera_renderer.py:20-51`

### DEFAULT_6CAM_RIG (line 20)
Convention: ego body frame, origin = rear axle center; x=forward, y=left, z=up.  
T = [x, y, z] translation in meters relative to ego.  
rpy = [roll, pitch, yaw] in degrees.

| name | T [x, y, z] | rpy [roll, pitch, yaw] |
|---|---|---|
| front | [2.270, 0.015, 1.323] | [-0.3, 0.0, 0.0] |
| front_left | [1.685, 0.615, 1.534] | [0.0, 0.0, 60.0] |
| front_right | [1.672, -0.606, 1.527] | [1.52, 0.0, -60.0] |
| rear | [-0.270, 0.010, 1.376] | [1.02, 0.0, 180.0] |
| rear_left | [0.605, 0.630, 1.550] | [0.43, 0.0, 135.0] |
| rear_right | [0.595, -0.625, 1.596] | [0.0, 0.0, -134.0] |

### DEFAULT_INTRINSIC (line 30)
Fallback for all cams: fx=fy=1192.0, cx=960, cy=770, 1920×1536.

### CAM_INTRINSICS (line 38)
Per-camera calibrated intrinsics (OpenCV rational distortion model, 8 coefficients).

| name | fx | fy | cx | cy |
|---|---|---|---|---|
| front | 1192.512 | 1192.421 | 957.902 | 769.733 |
| front_left | 1189.052 | 1189.016 | 957.894 | 770.428 |
| front_right | 1190.235 | 1190.210 | 961.638 | 771.063 |
| rear | 1191.104 | 1191.194 | 962.102 | 769.457 |
| rear_left | 1189.618 | 1189.655 | 956.084 | 769.861 |
| rear_right | 1191.369 | 1191.457 | 964.940 | 768.878 |

All cameras: width=1920, height=1536. Effective HFOV ≈ 90.9° (2·atan(960/1192)).

### compute_world_to_cam (line 101)
Signature: `compute_world_to_cam(ego_translation, ego_rotation_wxyz, cam_def, intrinsic) -> (K, world_to_cam)`

Computes the 4×4 world→camera extrinsic matrix using:
- Ego translation + yaw extracted from wxyz quaternion (roll/pitch assumed zero)
- Camera-relative RPY applied via `Rz(yaw)·Ry(pitch)·Rx(roll)`
- OpenCV convention axis-swap: cv_x = -body_y, cv_y = -body_z, cv_z = body_x

---

## e) HD Map Line Render / BBox Projection Key Functions

| Function | File | Line | Purpose |
|---|---|---|---|
| `export_cosmos_v3` | `/tmp/av-simulator/export/cosmos_v3.py` | 76 | Main render loop: per-frame × per-cam projection + write |
| `render_v3_one_cam_preview` | `/tmp/av-simulator/export/cosmos_v3.py` | 242 | Lightweight single-cam preview variant (thumbnail size) |
| `compute_world_to_cam` | `.../tools/camera_renderer.py` | 101 | World→camera 4×4 extrinsic; quaternion ego pose in, matrix out |
| `project_points` | `.../tools/camera_renderer.py` | 161 | (N,3) world pts → (N,2) pixels + valid mask; optional distortion |
| `render_camera_view` | `.../tools/camera_renderer.py` | 265 | Full HD map + NPC render for a single camera |
| `_project_box_edges` | `.../tools/camera_renderer.py` | 232 | 3D box corners → projected 2D edge pairs with vis mask |
| `render_6cam_grid` | `.../tools/camera_renderer.py` | 398 | Render all 6 cams into 3×2 grid image |

Key projection pattern (from `export_cosmos_v3`, lines 160-174):
1. Homogeneous stack: `pts_h = np.hstack([pts[:, :3], np.ones((N, 1))])`
2. Camera coordinates: `cam_pts = (w2c @ pts_h.T).T`
3. Depth filter: `valid = cam_pts[:, 2] > 0.5`
4. Pixel project: `px = K[0,0] * cam_pts[:,0] / cam_pts[:,2] + K[0,2]`
5. Bounds check and `cv2.line` draw

---

## f) Chunk Splitting (20-second)

**AV-Simulator does NOT implement chunking.** The `export_cosmos_v3` function renders all frames in a single pass without any concept of 20-second segments. There is no chunk loop, no checkpoint logic, and no per-chunk output directory.

**GPUDrive side must implement this from scratch.** Required logic:
- Receive a full pose list at 10 Hz
- Split into 200-pose (= 20 s × 10 Hz) windows
- For each chunk: run `export_cosmos_v3`-equivalent loop, write output under `cosmos_v3/{hdmap,bbox,combined}/<cam>/<frame:06d>.jpg` where `frame` is the chunk-local frame index
- Checkpoint file (e.g., `.chunk_N.done`) written after each chunk so crashes resume from the next chunk

---

## g) GPUDrive Gangnam Build Input Mapping

| cosmos_v3.py argument | GPUDrive source | Notes |
|---|---|---|
| `frames[i]["translation"]` | GNSS-INS trajectory: `[easting, northing, alt]` (UTM) | One pose per 0.1 s at 10 Hz |
| `frames[i]["rotation"]` | GNSS-INS heading → wxyz quaternion `[cos(yaw/2), 0, 0, sin(yaw/2)]` | Roll/pitch = 0 assumed |
| `frames[i]["npcs"]` | `objects[*]` in merged scenario JSON, filtered to non-ego, interpolated at frame time | Need `translation`, `yaw_rad`, `dims`, `type` fields |
| `hdmap["B2_laneline"]` | `data/raw/<SEC>/B2_laneline.geojson` elements | Converted to `{"elements": [{"points": [[x,y,z], ...]}]}` format |
| `hdmap["C3_guardrail"]` | `data/raw/<SEC>/C3_guardrail.geojson` | Same |
| `hdmap["B3_surfacemark"]` | `data/raw/<SEC>/B3_surfacemark.geojson` | Polygon elements: `{"polygon": [[x,y,z], ...]}` |
| `out_dir` | `data/processed/cosmos/<SEC|_merged>/` | `cosmos_v3/` sub-dir created inside |

Merged scenario: `data/processed/b110/_merged_gangnam.json`  
Per-SEC scenario: `data/processed/b110/<SEC>.json`  
GNSS trajectory: `data/raw/<SEC>/trajectory.geojson`

---

## h) License / Copyright

No `LICENSE` file was found in `/tmp/av-simulator/` (only a README with one line: "# AV-Simulator"). The canonical copy at `/home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/` also has no LICENSE file — only a `.gitignore`.

**Attribution requirement:** License type is unknown / not declared. Since this is an internal proprietary repo within the same organization (yscompany18@gmail.com / Motif), treat all borrowed code as internal IP. Attribution comment per borrowed block is sufficient:

```python
# Borrowed from /tmp/av-simulator/export/cosmos_v3.py (internal, no external license)
```

If this exporter is ever published externally, consult the AV-Simulator repo owner for a formal license header before release.
