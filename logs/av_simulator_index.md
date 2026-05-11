# AV-Simulator → GPUDrive Pipeline Index

Source repo: `https://github.com/dasoljeong-motif/AV-Simulator.git` (cloned to `/tmp/av-simulator/`)

This file is the single source of truth for which AV-Simulator code each downstream
agent (G1, G2, G3, G5) must read **before** generating logic from scratch. Every
agent must cite the `<file>:<line>` ranges it borrows from in its own report.

---

## Coordinate / projection (used by G1, G5)

`/tmp/av-simulator/core/coord_service.py:23-69` — `CoordService`
- 5179 ↔ 32652 ↔ 4326 transformer setup (lines 32-36)
- WGS84 origin → EPSG:5179 anchor (lines 38)
- `wgs84_to_local`, `utm52n_to_local`, `local_to_wgs84`, `local_bbox_to_utm52n`
  (lines 49-68)

`/tmp/av-simulator/core/coord_service.py:72-159` — Z calibration + snap
- `set_original_centerline`, `set_full_centerline`, `calibrate_z`, `snap_z`,
  `snap_z_batch`, `snap_z_pts`. **G1 should reuse these verbatim.** Korea
  HDMap stores ellipsoid (타원체고) in UTM52N folder vs orthometric (정표고)
  in UTMK folder — calibrate_z handles the offset against original centerline.

## Shapefile parsing (used by G1)

`/tmp/av-simulator/data/hdmap_loader.py:12-20` — `ALIASES` dict mapping
B110 layer names (`A2_link`, `B2_laneline`, `B3_surfacemark`, `C3_guardrail`,
`C1_trafficlight`, `A3_driveway`, `A4_subsidiary`) to semantic keys.

`/tmp/av-simulator/data/hdmap_loader.py:68-269` — `load_ngii_hdmap`
- bbox-based per-section SHP filter (`local_bbox_to_utm52n`, lines 117-120)
- per-layer NGII directory walk (lines 178-246)
- Z calibration sample pass (lines 137-167)
- Korean encoding fallback `gpd.read_file(shp, encoding='euc-kr')` (lines 145, 188)
- B110 layer names: `A2_Link, B2_SURFACELINEMARK, B3_SURFACEMARK,
  C3_Vehicleprotectionsafety, A3_DRIVEWAYSECTION, A4_SUBSIDIARYSECTION,
  C1_TRAFFICLIGHT` (lines 127-135)
- Lane-line attribute extraction `Kind`/`Type` → `line_type`/`mark_type` (lines 222-229)
- TL mount height `Type<10 → 5.5 m, Type≥10 → 2.8 m` (lines 230-237)

## Section / region scanning (used by G1, G4 stitching)

`/tmp/av-simulator/data/region_loader.py:23-141` — `RegionLoader` class
- 200 m margin around trajectory bbox (lines 92-94)
- Pre-mutation snapshot of `before` layer counts to render only diffs (lines 108-110)

`/tmp/av-simulator/data/region_loader.py:173-231` — `_anchor_region_z`
- Median Δz between new centerline and trajectory; subtract from new elements
  to keep the region grounded with the existing scene.

`/tmp/av-simulator/data/session_scanner.py:36-86` — `_scan_session`, `scan_path`
- Walks the raw_data tree finding `perception_sensor_data`/`gps` leaf dirs.

`/tmp/av-simulator/data/session_scanner.py:272-339` — `load_session_gps_trajectory`
- WGS84 lat/lon JSON → local frame via `coord_service.wgs84_to_local`
- Sample diagnostic counters for null / non-WGS84 entries.

## Trajectory loading (used by G1, G2)

`/tmp/av-simulator/data/trajectory_loader.py:14-22` — `_calc_dist`

`/tmp/av-simulator/data/trajectory_loader.py:27-150+` — `smooth_trajectory`
- dedup → speed cap → heading filter → savgol → centerline snap ±1.8 m
- Stationary cluster snap (lines 86-139): when speed < 0.5 m/s, snap to
  cluster median while distributing along link forward direction.
- G1 should call this on raw GNSS-INS to produce 10 Hz smoothed
  trajectories suitable for Waymo's 9.1 s × 10 Hz schema.

## Cosmos Transfer v3 export (used by G5 verbatim)

`/tmp/av-simulator/export/cosmos_v3.py:14-36` — Constants
- `V3_HDMAP` BGR colors (lines 15-20). **DO NOT change.**
- `V3_BBOX` car/pedestrian dark+light (lines 21-24)
- `COSMOS_CAM_NAMES` mapping our 6 cams → Cosmos Transfer's 7-cam folder
  layout (front duplicated into `front_wide` and `front_tele`) (lines 29-36)

`/tmp/av-simulator/export/cosmos_v3.py:39-73` — `save_chunk_first_rgb`
- 20 s chunks, copy raw RGB into `chunk_dir/first_frame_rgb/<cam>.jpg`.

`/tmp/av-simulator/export/cosmos_v3.py:76-235` — `export_cosmos_v3`
- Writes `cosmos_v3/{hdmap,bbox,combined}/<cam>/<frame>.jpg` at 1920×1536.
- HD map line projection with surface_mark Z snap (lines 144-174)
- 3D bbox edge projection with dark-bottom/light-top gradient (lines 176-222)
- `cv2.add(img_hdmap, img_bbox)` for combined channel (line 227)

`/tmp/av-simulator/export/cosmos_v3.py:242-362` — `render_v3_one_cam_preview`
- Smaller (320×256) variant for live preview.

### Camera rig dependency (NOT in clone — must be vendored or stubbed by G5)

`camera_renderer.py` and `mesh_builder.py` are imported from the parent
project's `tools/` dir but absent in `/tmp/av-simulator/`. Specific symbols
needed:
- `DEFAULT_6CAM_RIG`, `CAM_INTRINSICS`, `compute_world_to_cam`
  (referenced at `export/cosmos_v3.py:90`)
- `_build_elevation_tree`, `_snap_z_to_road` (`export/cosmos_v3.py:114`)

**G5 must write a fallback module under `gpudrive/scripts/cosmos/` providing a
neutral 1920×1536 90° HFOV pinhole at ego z=1.5 m and a 6-cam rig with yaw
offsets `{front:0°, front_left:60°, front_right:-60°, rear:180°,
rear_left:120°, rear_right:-120°}` per the agent spec.**

## Web viewer reference (used by G3)

`/tmp/av-simulator/web_server.py:1-35` — argparse + flask/socketio scaffolding.
G3 should reuse the static layout but replace ModernGL EGL with a static
leaflet/canvas top-down (no GPU dependency at handoff time).

`/tmp/av-simulator/frontend/index.html`, `main.js`, `style.css` — vanilla JS UI
(no React build step). Borrow the camera-strip / minimap layout for the
top-down + GPS-match panel.

## Type conventions (used by all)

`/tmp/av-simulator/core/types.py:1-28` — `Trajectory`, `DetectionFrame`
dataclasses. GPUDrive's Waymo-style scenario JSON does not need these
verbatim, but the field names (`local_pts`, `dist_m`, `cam_frames`,
`n_navi_frames`) are reused in our extract reports for cross-system
cross-checking.

---

## Deviations our pipeline forces

1. **Single shared origin** across all 34 sections (`data/processed/b110/_origin.json`)
   — AV-Simulator computes a per-clip origin from the RDS-HQ pose JSON. We
   anchor at the union-bbox centroid: `lon=127.074659 lat=37.499640`.

2. **No NGII fallback layer**: B110 `HDMap_UTM52N_타원체고` already provides
   the road/lane shapes we need. AV-Simulator's NGII overlay is for adding
   surrounding context outside the recorded clip footprint, which we don't
   need here.

3. **Waymo 9.1 s × 10 Hz schema** for trajectories instead of AV-Simulator's
   variable-length `Trajectory.local_pts`. G1 produces `trajectory.geojson`
   with one point per 100 ms; G2 pads with `valid=false` if shorter.

4. **`gpudrive` conda env does not exist**; use `/home/youngjae/anaconda3/bin/python`
   (base env has geopandas 1.1.3 + pyproj 3.7.2 + shapely).
