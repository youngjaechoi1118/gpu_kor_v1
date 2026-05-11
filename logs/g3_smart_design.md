# G3 SMART / WOMD Export Design — 2026-05-08

## 1. WOMD Protobuf schema essentials

Source: Waymo Open Motion Dataset (WOMD) scenario proto + SMART paper
(arxiv 2405.15677).

**Scenario-level fields**

| Field | Type | Notes |
|-------|------|-------|
| `scenario_id` | string | Unique per clip |
| `timestamps_seconds` | float[91] | 0.0 … 9.0 at 0.1 s increments (10 Hz) |
| `current_time_index` | int | Default 10 (1 s into clip is t=0 for prediction) |
| `sdc_track_index` | int | Index into `tracks[]` for the SDC / ego |
| `objects_of_interest` | int[] | Track IDs worth evaluating |
| `tracks_to_predict` | TrackToPredict[] | `{track_index, difficulty}` |

**Track (per agent)**

| Field | Type |
|-------|------|
| `id` | int |
| `object_type` | enum {TYPE_VEHICLE=1, TYPE_PEDESTRIAN=2, TYPE_CYCLIST=3, TYPE_OTHER=4} |
| `states[91]` | ObjectState[] |

**ObjectState**

| Field | Notes |
|-------|-------|
| `center_x`, `center_y`, `center_z` | metres, scenario-centred |
| `length`, `width`, `height` | metres |
| `heading` | radians CCW from +x |
| `velocity_x`, `velocity_y` | m/s |
| `valid` | bool |

**MapFeature**

| Field | Notes |
|-------|-------|
| `id` | int64 |
| `type` | enum: LANE, ROAD_LINE, ROAD_EDGE, STOP_SIGN, CROSSWALK, SPEED_BUMP |
| lane / road_line / road_edge | polyline of MapPoint {x,y,z} |
| stop_sign | position MapPoint |
| crosswalk / speed_bump | polygon of MapPoint |

**DynamicMapState (per timestep)**

| Field | Notes |
|-------|-------|
| `lane_states[t]` | list of LaneState {lane_id, state (unknown/stop/caution/go), stop_point} |

---

## 2. B110 → WOMD field mapping

| B110 / pipeline field | WOMD field | Gap / note |
|-----------------------|-----------|------------|
| `scenario_id` / section name | `scenario_id` | direct |
| trajectory at 10 Hz (91 pts) | `tracks[sdc].states[].center_x/y/heading/velocity_x/y/valid` | direct; z from GNSS ellipsoid height |
| lane polylines from GeoJSON | `map_features[].lane.polyline` | direct; convert to scenario-centered metres |
| road edge polylines | `map_features[].road_edge.boundary` | direct |
| lane-mark polylines (`B2_SURFACELINEMARK`) | `map_features[].road_line.polyline` | mark_type → WOMD line_type (broken/solid/double) |
| vehicle dimensions (none in GNSS log) | `tracks[].states[].length/width/height` | use defaults: 4.6 m × 2.0 m × 1.6 m |
| no multi-agent tracks | `tracks[]` | single SDC track; no synthetic agents unless added |
| no traffic lights | `dynamic_map_states[t].lane_states[]` | emit empty list per timestep |
| no stop-sign locations | `map_features[].stop_sign` | omit unless C1_TRAFFICLIGHT proxy used |
| section bbox centroid | scenario world origin | subtract to get local-metres coords |

### Confirmed present in GPUDrive JSON (B110 output schema)

The GPUDrive scenario JSON (`data/processed/examples/*.json`) already uses:

```
objects[i].position[t]  {x,y,z}          ← maps to states[t].center_x/y/z
objects[i].velocity[t]  {x,y}            ← maps to states[t].velocity_x/y
objects[i].heading[t]   float            ← maps to states[t].heading
objects[i].valid[t]     bool
objects[i].type         str vehicle/…    ← maps to object_type enum
objects[i].length/width/height
roads[i].geometry       [{x,y,z}]        ← maps to map_features polyline
roads[i].type           str lane/…       ← maps to MapFeature.type enum
metadata.sdc_track_index
metadata.objects_of_interest
metadata.tracks_to_predict
```

This schema is directly compatible with what G2 should emit.  G3 does
not need a separate conversion step IF G2 follows this schema.

---

## 3. Export format recommendation: JSON intermediate

SMART's official repo ingests WOMD `tf.train.Example` tfrecords.  Multiple
research forks (and the SMART preprocessing scripts) accept a JSON
"scenario dict" that mirrors the proto layout.

**Recommended path for our pipeline:**

```
G2 scene JSON  →  tools/export_smart.py  →  data/processed/smart/<SEC>.json
                                             (WOMD-schema JSON, one file per scenario)
               →  [optional downstream]  →  tfrecord via waymo-open-dataset lib
```

The JSON intermediate avoids the `waymo_open_dataset` protobuf dependency at
export time (heavy TF install).  The tfrecord conversion is a one-liner once
a Waymo-compatible environment is available:

```python
# downstream tfrecord step (NOT done here)
from waymo_open_dataset.protos import scenario_pb2
import tensorflow as tf
scenario = scenario_pb2.Scenario()
json_format.Parse(json_str, scenario)
with tf.io.TFRecordWriter(out_path) as writer:
    writer.write(scenario.SerializeToString())
```

---

## 4. Coordinate frame

WOMD uses **scenario-centred local metres** (not ego-centred).  The origin is
typically the median position of all agent positions at `current_time_index`.

For B110:
- Use `data/processed/b110/_origin.json` (lon=127.074659, lat=37.499640) as
  the section anchor.
- Convert all GeoJSON coordinates (already in local metres from G1's
  CoordService, EPSG:5179 → local) to this origin.
- Subtract the scenario centroid of the ego trajectory at `current_time_index=10`
  so the frame is scenario-centred.

Heading convention: CCW from East (+x axis), radians — matches WOMD.

---

## 5. Sampling rate

WOMD: 10 Hz, 91 timesteps, 9.1 s total.
`current_time_index = 10` → 1.0 s of past context, 8.1 s future.

B110 GNSS-INS: variable rate; G1 should resample to 10 Hz (100 ms intervals).
If trajectory is shorter than 9.1 s, pad tail with `valid=false`.

---

## 6. Open questions / unknowns

| ID | Question | Impact |
|----|----------|--------|
| Q1 | What is the actual per-frame heading sign convention in G1 output? | may need ± flip |
| Q2 | Does G2 populate `velocity_x/y` or leave zeros? | SMART uses velocity for tokenisation |
| Q3 | Are lane `turn_direction` / `speed_limit` attributes extractable from B110 HDMap? | enriches SMART scene tokens |
| Q4 | Do we need synthetic background agents? SMART paper requires ≥ 1 non-SDC track. | may need dummy static agent |
| Q5 | SMART uses 1 s past / 8 s future split; does B110 clip start at t=0 or at some offset? | `current_time_index` must be set correctly |
| Q6 | Crosswalk polygons in B110 GeoJSON — are they area features or centerlines? | affects MapFeature polygon vs polyline |
