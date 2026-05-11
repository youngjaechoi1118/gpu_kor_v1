# GPUDrive Waymo-style Scene JSON — G2 Schema Reference

Sources read:
- `data_utils/datatypes.py` — `MapElementIds` enum (lines 1–34)
- `data_utils/process_waymo_files.py` — `waymo_to_scenario` (lines 308–535)
  and helpers `_init_road` (196), `_init_object` (175), `_parse_object_state` (113), `_init_tl_object` (155)
- `data/processed/examples/tfrecord-00000-of-01000_4.json` (probed via Python)

All scenes G2 emits go to `data/processed/b110/<SEC>.json` and must round-trip through
`process_waymo_files.py`-style schema so SMART/Waymax can ingest them.

---

## Top-level keys (required)

```jsonc
{
  "name":         "<SEC>.json",          // process_waymo_files.py:526
  "scenario_id":  "<16-hex>",            // process_waymo_files.py:527
  "objects":      [ ObjectDict, ... ],   // tracks (vehicles/peds/cyclists)
  "roads":        [ RoadDict, ... ],     // map features
  "tl_states":    { lane_id: TLDict },   // empty {} if no TLs
  "metadata":     { ... }                // see below
}
```

Loader expectation (G3 / SMART): `objects[]` and `roads[]` are flat arrays.
`tl_states` is a dict keyed by lane id (defaultdict in proto pipeline). G2 emits `{}`
for B110 since C1_TRAFFICLIGHT geometry alone has no temporal phase.

---

## `roads[]` — RoadDict (process_waymo_files.py:_init_road, 196–227)

```jsonc
{
  "geometry":       [{"x": float, "y": float, "z": float}, ...],
  "type":           "lane" | "road_edge" | "road_line" | "stop_sign" | "crosswalk" | "speed_bump" | "driveway",
  "map_element_id": int (MapElementIds enum),
  "id":             int (unique within scene)
}
```

### Type → MapElementIds mapping (datatypes.py + process_waymo_files.py:62–84)

| `type`        | `map_element_id` | feature_data oneof in proto |
| ------------- | ---------------- | --------------------------- |
| `lane`        | 1 freeway / 2 surface_street / 3 bike (we use 2 for B110 A2_Link) | `LaneCenter` |
| `road_line`   | 5–13 (white/yellow broken/solid)                                  | `RoadLine`   |
| `road_edge`   | 14 unknown / 15 boundary / 16 median                              | `RoadEdge`   |
| `stop_sign`   | 17                                                                | scalar `position` |
| `crosswalk`   | 18                                                                | `polygon` not polyline |
| `speed_bump`  | 19                                                                | `polygon` not polyline |
| `driveway`    | 20 (v1.2.0)                                                       | `polygon` |

### Geometry rules (must follow to satisfy G3 ingest)

- **Polyline features** (`lane`, `road_line`, `road_edge`): list of polyline vertices.
- **Polygon features** (`crosswalk`, `speed_bump`, `driveway`): list of polygon vertices,
  closed implicitly (do not repeat first point as last).
- **Stop sign**: single-point list `[{x,y,z}]`.
- All coordinates in **local metres** (origin = `data/processed/b110/_origin.json`).
  z = elevation snapped to road centerline (use `coord_service.snap_z`-style fallback).
- Vertices should be ≥0.2 m apart (process_waymo_files.py uses 1e-6 min-segment filter at 231;
  finer than 0.2 m wastes file size and loader time).
- 3-D detector at lines 365–394 will **drop the entire scenario** if two edge points land
  within 0.2 m XY but >0.2 m Z apart. G2 must keep z monotone along a road; flatten
  overlapping bridge/tunnel z to a single layer or skip the bridge feature.

### Per-section `id` collisions

`id` is `map_feature.id` from Waymo proto, scoped per scenario. For B110 we already have
`<SEC>_<orig_id>` namespacing in stage 2 merge (MASTER_PLAN line 71). Within a single
SEC, G2 emits monotone integer `id` starting at 1.

---

## `objects[]` — ObjectDict (process_waymo_files.py:_init_object, _parse_object_state)

```jsonc
{
  "position":       [{"x": float, "y": float, "z": float}, ...],   // length = T (=91 in WOMD)
  "width":          float,            // metres
  "length":         float,            // metres
  "height":         float,            // metres
  "heading":        [float, ...],     // length T, radians in [-pi, pi] (wrap_yaws at line 34)
  "velocity":       [{"x": float, "y": float}, ...],               // length T, m/s
  "valid":          [bool, ...],      // length T
  "goalPosition":   {"x": float, "y": float, "z": float},          // last valid state
  "type":           "vehicle" | "pedestrian" | "cyclist" | "other" | "unset",
  "id":             int (track id),
  "mark_as_expert": bool              // True if collides with road edge / agent at init / trajectory
}
```

### WOMD timeline — 91 steps × 0.1 s = 9.1 s

The example scene has `len(position) = 91`. SMART trainers expect this exact length.
G2 from B110 GNSS-INS:
- Resample input GPS to 10 Hz.
- Pad with `valid=false`, `position={ERR_VAL,ERR_VAL,ERR_VAL}` (`ERR_VAL = -1e4`,
  process_waymo_files.py:39) when input clip is shorter than 91 frames.
- Per-frame heading wrapped to `[-pi, pi]` via `(h + pi) % (2*pi) - pi`.

### `mark_as_expert` semantics (process_waymo_files.py:489–507)

- True if the agent collides with road_edge mesh at step 0 OR another agent's box at step 0
  OR its trajectory polyline crosses any road_edge.
- Non-vehicle / non-cyclist agents (pedestrian, other) get `mark_as_expert=False` unconditionally.
- For B110 G2 baseline: set `False` for all GNSS-INS replay agents, then upgrade to `True`
  via the same collision pass once we have working road_edge geometry.

---

## `tl_states` — DynamicMapState dict (process_waymo_files.py:_init_tl_object, 155–172)

```jsonc
{
  "<lane_id>": {
    "state":      ["go" | "stop" | "caution" | ...],   // T entries, defaultdict-list
    "x":          [float, ...],
    "y":          [float, ...],
    "z":          [float, ...],
    "time_index": [int, ...]
  }
}
```

NB: process_waymo_files.py at lines 336–338 **drops** any scenario that has any TL state.
G2 emits `tl_states = {}` for B110 SECxxx; matching the example file behaviour.

---

## `metadata` (process_waymo_files.py:519–523)

```jsonc
{
  "sdc_track_index":    int,                 // index into objects[] of the self-driving car
  "objects_of_interest": [int, ...],         // track ids
  "tracks_to_predict":  [{"track_index": int, "difficulty": int}, ...]
}
```

For B110 SECxxx replay seeded from a single GNSS-INS log:
- `sdc_track_index` = 0 (the ego is the single seeded vehicle).
- `objects_of_interest` = `[]`.
- `tracks_to_predict` = `[{"track_index": 0, "difficulty": 0}]`.

---

## Coordinate / origin contract

- All scene coordinates are **local metres** with origin from `data/processed/b110/_origin.json`:
  - WGS84: `lon=127.07465921226502, lat=37.49963984736954`
  - EPSG:5179 anchor: `(962403.825, 1944571.318)`
  - Path 5179→local: subtract anchor easting/northing.
- Z = NGII-style ellipsoid height pulled from B110 centerline; G2 must snap object Z to
  nearest centerline z (CoordService.snap_z, /tmp/av-simulator/core/coord_service.py:121).

---

## Sentinel + error values

- `ERR_VAL = -1e4` (process_waymo_files.py:39) — pad value for invalid object frames.
- Filter min-segment 1e-6 m (process_waymo_files.py:231).
- Z divergence threshold 0.2 m → drop scenario (process_waymo_files.py:371–394).

---

## Output filename convention

`data/processed/b110/<SEC>.json` per MASTER_PLAN.md:71. SMART export later renames to
`gangnam_<SEC>.tfrecord` (stage 3). Internal `name` field = the local filename.
