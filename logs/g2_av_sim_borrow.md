# G2 ← AV-Simulator Borrow Index

Single-source-of-truth list of `<file>:<line>` ranges G2 (scene-builder) reuses verbatim
or in spirit. This complements `logs/av_simulator_index.md` (G1 + G5 focused) by recording
the G2-specific symbols.

---

## Coordinate / projection (verbatim reuse)

- **`/tmp/av-simulator/core/coord_service.py:23-46`** — `CoordService.__init__`
  - Transformer setup: 4326↔5179, 32652↔5179, 4326↔32652
  - Origin anchor stored as `(e0, n0)` in EPSG:5179 metres
  - **G2 use**: instantiate once per pipeline invocation, share with G1's GeoJSON loader.

- **`/tmp/av-simulator/core/coord_service.py:49-52`** — `wgs84_to_local`
  - **G2 use**: lat/lon → local xy when seeding `objects[].position` from GNSS-INS.
  - Powers `tools/gps_match.py` lat/lon → xy direction.

- **`/tmp/av-simulator/core/coord_service.py:54-57`** — `utm52n_to_local`
  - **G2 use**: B110 EPSG:32652 shapefile vertices → local xy when G1 hands off
    GeoJSON keyed in UTM. (G1's GeoJSON should already be local; this is the fallback.)

- **`/tmp/av-simulator/core/coord_service.py:59-62`** — `local_to_wgs84`
  - **G2 use**: powers `tools/gps_match.py` reverse lookup (xy → lat/lon for clicked
    road segment).

- **`/tmp/av-simulator/core/coord_service.py:121-130`** — `snap_z(x, y)`
  - **G2 use**: assign z to every road geometry vertex and every object position before
    writing the scene JSON. Avoids the 0.2 m XY/Z divergence rejection in
    `process_waymo_files.py:371-394`.

- **`/tmp/av-simulator/core/coord_service.py:132-159`** — `snap_z_batch(xy_array)`
  - **G2 use**: vectorised version for whole-polyline z assignment (much faster on the
    larger A2_Link layers, e.g. SEC024 with 607 links).

- **`/tmp/av-simulator/core/coord_service.py:72-90`** — `set_original_centerline` /
  `set_full_centerline`
  - **G2 use**: load A2_Link centerline once per SEC (or once per merged map at stage 2),
    then call `snap_z*` repeatedly. cKDTree is built inside the setter.

- **`/tmp/av-simulator/core/coord_service.py:92-117`** — `calibrate_z`
  - **G2 use**: when GNSS-INS records carry orthometric z but B110 carries ellipsoid,
    pass GNSS samples to calibrate the offset before snapping. Required ≥10 close
    matches; otherwise no-op (stays at z_offset=0).

---

## Trajectory shaping (verbatim reuse, partial)

- **`/tmp/av-simulator/data/trajectory_loader.py:14-22`** — `_calc_dist`
  - **G2 use**: used by `tools/scale_audit.py` to compute traj polyline length pre/post
    rescale. Deterministic, no deps.

- **`/tmp/av-simulator/data/trajectory_loader.py:27-386`** — `smooth_trajectory`
  - **G2 use**: feed raw GPS points into this before resampling to Waymo's 10 Hz / 91 steps.
    Stationary cluster detection (lines 86-139) prevents the GPS jitter ring at red lights
    from polluting the heading channel — critical because Waymo's `heading[]` is consumed
    directly by SMART without re-derivation.
  - G2 wraps the call: takes `pts` (list of `[x,y,z]` in local m), returns same shape; pads to 91 frames downstream.

- **`/tmp/av-simulator/data/trajectory_loader.py:389-566`** — `load_navi_trajectories`
  - **G2 use**: pattern reference only. We do not call this directly because B110 GNSS
    layout differs from RDS-HQ navi/. We mirror the stationary-cluster pre-process and
    cam-frame attachment pattern (lines 420-466) when G3 wires up the web viewer.

---

## Schema field name conventions (reference, not verbatim)

- **`/tmp/av-simulator/core/types.py:5-15`** — `Trajectory` dataclass
  - Fields: `name, type, local_pts, dist_m, cam_frames, n_navi_frames, n_scenes, segments`
  - **G2 use**: on the *intermediate* trajectory record (between G1 GeoJSON and the final
    Waymo-style scene JSON). The final scene JSON uses Waymo's flat schema
    (`position[]`, `heading[]`, `velocity[]`, `valid[]`) — **not** this dataclass.

- **`/tmp/av-simulator/core/types.py:17-28`** — `DetectionFrame` dataclass
  - **G2 use**: not used. (G2 has no perception path; objects come from GNSS-INS replay
    only. Future detection-fed scenes may use this when we ingest Cosmos detections.)

---

## Region / SEC stitching (used at stage 2 merge, not per-SEC)

- **`/tmp/av-simulator/data/region_loader.py:23-141`** — `RegionLoader.load_region`
  - **G2 use**: stage 2 merge (G4-direct), not per-SEC. The 200 m bbox margin (lines 92-94)
    is the model for stitching neighbouring SEC bboxes; G4 will compute the union and
    G2 doesn't act per-SEC.

- **`/tmp/av-simulator/data/region_loader.py:173-231`** — `_anchor_region_z`
  - **G2 use**: stage 2 merge. When two SECs disagree on z at a shared edge (different
    GPS altitudes from different drive sessions), apply median-Δz anchor.

---

## Cross-cutting tools (G2 owns per master plan §5)

### `tools/gps_match.py`

- Input lat/lon (single point or list).
- Convert via `coord_service.wgs84_to_local` (coord_service.py:49-52).
- Find nearest road segment via cKDTree on combined `roads[]` polyline vertices
  (mirror `_orig_cl_tree` build in coord_service.py:82).
- Return `{xy: [x,y], road_id, segment_idx, distance_m, lon, lat}`.

### `tools/scale_audit.py`

- Pull a sample of N GNSS-INS points and the matched B110 centerline.
- Compute scale factor `mean(dist_b110) / mean(dist_gps)` and report median ratio.
- If `|1 − ratio| > 1%`: emit `scale_factor` in `data/processed/b110/_scale_audit.json`
  for downstream G3/G5 consumption.
- Reuse `trajectory_loader._calc_dist` (line 14-22) for both numerator and denominator
  to keep the metric symmetric.

Both tools instantiate `CoordService(origin_wgs84=[lat, lon, 0])` from the unified
`data/processed/b110/_origin.json`.

---

## Things G2 does NOT borrow

- `data/hdmap_loader.py` — owned by G1; G2 only reads G1's GeoJSON output.
- `data/region_loader.py:_run_overlay_*` — overlay rendering is G3/G5's concern.
- `data/session_scanner.py` — G1 scopes raw_data discovery.
- `export/cosmos_v3.py` — G5-only; G2 has no projection / camera dependency.
- `web_server.py`, `frontend/*` — G3 owns the web viewer.

---

## Deltas vs AV-Simulator

1. **Single shared origin** (per MASTER_PLAN.md:55). AV-Simulator picks a per-clip origin
   from RDS-HQ pose JSON; we lock to the union-bbox centroid.
2. **Waymo flat schema** instead of `Trajectory` dataclass. The dataclass is for the
   intermediate G1→G2 hand-off; the on-disk artefact is Waymo-style flat JSON.
3. **Per-SEC `roads[].id` namespace**: G2 emits `<int>` only; stage-2 merge re-keys to
   `<SEC>:<orig_id>`. AV-Simulator never collides because all data is in one region.
