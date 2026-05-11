# tools/ — Cross-cutting utilities for the Gangnam B110 build

Master-plan §5 reference. All tools share one origin via `tools/_origin.py` →
`data/processed/b110/_origin.json`. Run with the anaconda Python (system Python's
scipy/numpy is mismatched):

```bash
PY=/home/youngjae/anaconda3/bin/python
```

## gps_match.py — lat/lon ↔ local xy ↔ road segment

Builds a cKDTree over every road polyline vertex in
`data/processed/b110/_merged_gangnam.json` (18 148 roads across 34 sections),
projects WGS84 ↔ EPSG:5179 ↔ local-metric via pyproj, and returns the nearest
matched road segment with its `<SEC>` and `road_id`.

### Forward (GPS → road)

```bash
$PY tools/gps_match.py --lat-lon 37.4769435 127.0452931
```

```jsonc
{
  "input_xy":       [-2607.867, -2505.876],
  "matched_xy":     [-2607.92, -2505.86],
  "matched_lonlat": [127.0452925, 37.4769436],
  "distance_m":     0.055,
  "z_m":            41.686,
  "road_id":        439,
  "road_type":      "lane",
  "section":        "SEC003",
  "k_nearest":      [
    {"d_m": 0.055, "road_id": 439, "type": "lane",      "section": "SEC003"},
    {"d_m": 0.456, "road_id": 439, "type": "lane",      "section": "SEC003"},
    ...
  ],
  "input_lonlat":   [127.0452931, 37.4769435]
}
```

The 5.5 cm distance proves the projection plumbing is sound (input was a real
GNSS-INS sample from `data/raw/SEC003/trajectory.geojson`).

### Reverse (local xy → GPS + road)

```bash
$PY tools/gps_match.py --xy -2607.85 -2505.89
```

Returns the same shape with `input_xy` echoed and `input_lonlat` re-derived.

### Batch (JSONL)

One JSON object per line, either `{lat, lon}` or `{x, y}`:

```bash
$PY tools/gps_match.py --jsonl coords.jsonl > matches.jsonl
```

Mixing both keys in the same file is fine; each row is dispatched on which keys
are present. Lines without `lat`/`lon` or `x`/`y` are silently skipped.

### Batch (CSV)

```bash
$PY tools/gps_match.py --csv coords.csv --out matches.csv
```

The output CSV preserves all input columns and adds `match_<field>` columns for
each top-level result key (excluding `k_nearest`). Without `--out` the CSV mode
prints JSON-per-line on stdout.

### Flags

| Flag        | Description |
| ----------- | ----------- |
| `--lat-lon LAT LON` | Single point; pretty-prints JSON. |
| `--xy X Y`          | Single point in local metres. |
| `--jsonl PATH`      | Newline-delimited JSON batch. |
| `--csv PATH`        | CSV batch. Use with `--out` for CSV output. |
| `--out PATH`        | Output file (otherwise stdout). |
| `--scene PATH`      | Override merged scene path (default `data/processed/b110/_merged_gangnam.json`). |
| `--k N`             | k-nearest road points to return (default 5). |

## scale_audit.py — projection + lane-vs-GNSS sanity check

For every SEC listed in `_origin.json`, computes the trajectory length in
two ways and the lane network length:

- `b110_lanes_m` — sum of every A2_LINK polyline (from `data/raw/<SEC>/lanes.geojson`).
- `gps_local_m`  — GNSS-INS trajectory length in local metres (`samples[].x,y`).
- `gps_haversine_m` — same trajectory using great-circle distance over WGS84.
- `ratio_local_to_wgs` — `gps_local_m / gps_haversine_m` (should be ≈ 1.000).
- `drive_to_lane_ratio` — `gps_local_m / b110_lanes_m` (informational).

A `scale_factor` is emitted only when `|ratio_local_to_wgs − 1| > threshold`
(default 1%). The local-vs-WGS ratio is the sharpest test for projection
plumbing — sustained drift means EPSG:4326 ↔ EPSG:5179 conversion is off and
downstream Cosmos / SMART distances will be wrong.

```bash
$PY tools/scale_audit.py                         # all 34 SECs, write summary + .md
$PY tools/scale_audit.py --sec SEC003             # single SEC, JSON to stdout
$PY tools/scale_audit.py --threshold 0.005        # tighten to ±0.5 %
```

### Outputs

- `data/processed/b110/_scale_audit.json` — full per-SEC numbers + `scale_factor`.
- `logs/_merged/scale_audit.md` — markdown table for the hand-off bundle.

### Latest run summary (Gangnam build, 2026-05-08)

- Sections audited: **34**
- Drift sections (>1 %): **0**
- Median local/WGS ratio: **0.99867**
- Recommended `scale_factor`: **1.001332**

22 SECs have GNSS-INS samples; the other 12 (SEC001, SEC011, 14–18, 28–30, 33)
have no recorded trajectory and are skipped — `scale_factor` is computed from the
median of the 22 with samples.

## _origin.py — shared-origin loader

Both tools call `tools._origin.load_shared_origin()` to read
`data/processed/b110/_origin.json` (or fall back to the master-plan stub
lon=127.07466 / lat=37.49964 when stage 0 hasn't run). `make_coord_service()`
hands back an AV-Simulator `CoordService` bound to the same origin for code that
needs `snap_z` / `wgs84_to_local` and is OK importing `/tmp/av-simulator`.

## Borrow citations

- `coord_service.py:32-68` — pyproj transformer setup (4326 ↔ 5179).
- `region_loader.py:200`   — cKDTree pattern over local-XY points.
- `trajectory_loader.py:14-22` — `_calc_dist` polyline length.
- `process_waymo_files.py:196-227` — expected road `geometry`/`type`/`id` schema.
