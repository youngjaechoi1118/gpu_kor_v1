# G1 — `data/raw/<SEC>/` output schema

This schema is what the `hdmap-extractor` agent writes for every section; it
is the single contract G2 (`scene-builder`) reads. All artifacts are in a
**local Cartesian frame** (meters), with z preserved from B110 (타원체고,
ellipsoid). The local frame may use either:

1. **Per-section origin** — `aoi.json.origin_mode == "section_centroid"`. The
   origin is the HDMap bbox centroid of that section (lon/lat in `aoi.json`).
2. **Shared origin** — `aoi.json.origin_mode == "shared"`. All sections share
   a single anchor (default `lon=127.074659 lat=37.499640`, the union-bbox
   centroid across SEC001..SEC034). This lets G4 stitch multiple sections
   without re-projecting — just translate the local frames.

## Files

```
data/raw/SEC<NNN>/
├── aoi.json                  # AOI metadata + origin
├── lanes.geojson             # A2_LINK + LineString features (lane segments / centerlines)
├── nodes.geojson             # A1_NODE point features (lane nodes)
├── road_edges.geojson        # C3_VEHICLEPROTECTIONSAFETY + C5_HEIGHTBARRIER
├── lane_marks.geojson        # B2_SURFACELINEMARK (paint lines)
├── surface_marks.geojson     # B3_SURFACEMARK (polygons: crosswalk, arrows…)
├── driveway.geojson          # A3_DRIVEWAYSECTION + A4_SUBSIDIARYSECTION polygons
├── signs.geojson             # B1_SAFETYSIGN polygons
├── traffic_lights.geojson    # C1_TRAFFICLIGHT points (with mount-z heuristic)
├── post_points.geojson       # C6_POSTPOINT
├── trajectory.geojson        # GNSS-INS smoothed → 10 Hz LineString + per-record properties
└── extract_report.json       # counts, bbox, dropped/null totals, version
```

GeoJSON files use a *non-standard* but simple convention so we don't lose z:

- `crs` member on each FeatureCollection: `{ "type": "name", "properties":
  { "name": "local-meters" } }`. (We deliberately do not use a real EPSG so
  GIS tools won't try to reproject.)
- Geometries store local meters as the X/Y; Z is the third coordinate
  (`Position` per RFC 7946 §3.1.1 — optional altitude).
- Properties always carry the **B110 ID** (`hdmap_id`) so G2 can rejoin
  topology and we can round-trip back to the source.

### `aoi.json`

```json
{
  "section": "SEC001",
  "folder": "SEC001_도곡로7길_역삼로8길",
  "origin_mode": "shared",
  "origin_wgs84": [127.074659, 37.499640],
  "origin_utm52n_epsg32652": [<x>, <y>],
  "origin_epsg5179": [<x>, <y>],
  "bbox_local_m": [xmin, ymin, xmax, ymax],
  "bbox_local_m_padded": [xmin-200, ymin-200, xmax+200, ymax+200],
  "bbox_utm52n":  [xmin, ymin, xmax, ymax],
  "bbox_wgs84":   [lon_min, lat_min, lon_max, lat_max],
  "centroid_local_m": [cx, cy],
  "centroid_wgs84": [lon, lat],
  "z_range_m": [zmin, zmax],
  "source": {
    "hdmap_variant": "HDMap_UTM52N_타원체고",
    "hdmap_crs": "EPSG:32652",
    "section_root": "/abs/path/to/SEC<NNN>_…"
  },
  "generator": {
    "agent": "G1 hdmap-extractor",
    "av_simulator_index": "logs/av_simulator_index.md",
    "borrow_index": "logs/g1_av_sim_borrow.md",
    "version": "0.1"
  }
}
```

### Feature property conventions

| layer | properties |
|---|---|
| `lanes.geojson` (A2_LINK) | `hdmap_id`, `from_node`, `to_node`, `lane_no`, `road_rank`, `road_type`, `link_type`, `length_m`, `its_link_id`, `r_link_id`, `l_link_id` |
| `nodes.geojson` (A1_NODE) | `hdmap_id`, `node_type`, `its_node_id` |
| `road_edges.geojson` (C3+C5) | `hdmap_id`, `kind` (`vehicle_protection`, `height_barrier`), `type`, `is_central`, `low_high`, `link_id` |
| `lane_marks.geojson` (B2) | `hdmap_id`, `line_type` (= Kind), `mark_type` (= Type), `r_link_id`, `l_link_id` |
| `surface_marks.geojson` (B3) | `hdmap_id`, `mark_kind` (= Kind), `type`, `link_id` |
| `driveway.geojson` (A3+A4) | `hdmap_id`, `kind` (= `driveway` or `subsidiary`), `sub_type`, `name`, `direction` |
| `signs.geojson` (B1) | `hdmap_id`, `type`, `link_id`, `ref_lane`, `post_id` |
| `traffic_lights.geojson` (C1) | `hdmap_id`, `signal_type` (= Type), `link_id`, `ref_lane`, `mount_z_m`, `is_pedestrian` |
| `post_points.geojson` (C6) | `hdmap_id`, `type` |
| `trajectory.geojson` (GNSS-INS) | One LineString feature `track` with per-vertex aux properties via `properties.points`: list of `{t_gps, lon, lat, x, y, h_ell, heading_deg}`. Plus top-level `properties.first_t_gps`, `properties.last_t_gps`, `properties.dist_m`, `properties.n_records`. |

### `extract_report.json`

```json
{
  "section": "SEC001",
  "origin_mode": "shared",
  "counts": { "A2_LINK": 154, ... },
  "dropped": { "GNSS_null": 0, "GNSS_non_wgs84": 0 },
  "bbox_local_m": [xmin, ymin, xmax, ymax],
  "duration_s": 1234.5,
  "elapsed_s": 12.3
}
```

## Shared-origin convention details

When `--shared-origin LON,LAT` is supplied, G1:

1. Constructs `CoordService(origin_wgs84=[lat, lon, 0])` — same constructor
   semantics as `core/coord_service.py:29-39`.
2. Projects every UTM52N vertex via `utm52n_to_local` (file:line
   `core/coord_service.py:54-57`); the local frame's `(0,0)` falls at the
   shared lon/lat.
3. For SEC001's HDMap bbox `[xmin..xmax, ymin..ymax]` the local extents are
   typically thousands of meters away from `(0,0)` — that's expected, and
   GPUDrive renders fine with translated frames.

When `--shared-origin` is omitted, G1 uses the section centroid as the
per-section origin, and `(0,0)` is at the HDMap bbox center. G4 must convert
between the two via simple translation when stitching.
