# G1 — AV-Simulator borrow index

This file records exactly which functions G1 (`hdmap-extractor`) lifts or
adapts from the AV-Simulator clone at `/tmp/av-simulator/`. The downstream
extract script (`scripts/g1_extract_section.py`) cites these line ranges in
its docstring.

The mother index is `logs/av_simulator_index.md` — read that first for the
project-wide picture. This document is *only* the G1 slice.

---

## 1. `core/coord_service.py` — coordinate service

| function | file:line | how G1 uses it |
|---|---|---|
| `CoordService.__init__` | `core/coord_service.py:29-39` | Build the same five `pyproj.Transformer` instances (4326↔5179, 32652↔5179, 4326↔32652) and anchor `(e0, n0)` from the **shared origin** `lon=127.074659, lat=37.499640`. |
| `wgs84_to_local` | `core/coord_service.py:49-52` | Project GNSS-INS lon/lat (DMS-decoded) to local meters. Verbatim. |
| `utm52n_to_local` | `core/coord_service.py:54-57` | Project every HDMap shapefile vertex (EPSG:32652) to local meters. We pin `z_offset=0` because B110 (타원체고) is consistent across the pipeline — no NGII overlay to reconcile. |
| `local_to_wgs84` | `core/coord_service.py:59-62` | Used to write `aoi.json.bbox_wgs84` for downstream agents. |
| `local_bbox_to_utm52n` | `core/coord_service.py:64-68` | Reused only for the ROI debug print; we do not pre-filter SHPs because each SECxxx folder already covers its section. |

We **do not** invoke `set_original_centerline / set_full_centerline / calibrate_z / snap_z` in G1. The extract output is the raw 3D B110 height; G2/G3 can call the same routine on the merged scenario when needed (and Cosmos export in G5 already does so verbatim).

## 2. `data/hdmap_loader.py` — shapefile parsing

| function | file:line | how G1 uses it |
|---|---|---|
| `ALIASES` | `data/hdmap_loader.py:12-20` | Reused as the canonical layer→semantic mapping. We extend it with `B1_SAFETYSIGN→safety_sign` and `C5_HEIGHTBARRIER→height_barrier` and `C6_POSTPOINT→post_point` (B110 fields not present in the AV-Simulator NGII path). |
| `load_ngii_hdmap` (per-layer SHP walk) | `data/hdmap_loader.py:178-246` | We borrow the structure: `gpd.read_file(shp, encoding="euc-kr")` fallback, geom_type branch (`LineString` / `MultiLineString` / `Polygon` / `Point`), and the `local_pts = _utm_to_local(coords)` element shape. We *drop* the NGII sample-bbox filter because each SEC folder is already cropped. |
| Lane-line attrs | `data/hdmap_loader.py:222-229` | Verbatim mapping of `Kind→line_type`, `Type→mark_type` for B2_SURFACELINEMARK. |
| TL mount-height heuristic | `data/hdmap_loader.py:230-237` | Verbatim: `int(tl_type) >= 10 → 2.8 m (pedestrian)`, else `5.5 m (vehicle)`. We surface both `position` (with mount offset) and `points` (raw) so G3/G5 can choose. |
| Surface-mark `Kind` attr | `data/hdmap_loader.py:238-243` | Verbatim. |

## 3. `data/region_loader.py` — bbox-margin pattern

| function | file:line | how G1 uses it |
|---|---|---|
| `_do_load` margin computation | `data/region_loader.py:84-95` | We adopt the **+200 m margin** around the union of (HDMap bbox ∪ trajectory bbox) when writing `aoi.json.bbox_local` so the GPUDrive scene has framing slack. |
| `_anchor_region_z` | `data/region_loader.py:173-231` | NOT used by G1 (single-section extract; no z drift to reconcile). Listed here so G4 / G2 know to call it when stitching sections together. |

## 4. `data/session_scanner.py` — GPS aggregation

| function | file:line | how G1 uses it |
|---|---|---|
| `load_session_gps_trajectory` (lat/lon JSON walk + projection + diagnostics) | `data/session_scanner.py:272-339` | The **logic** is borrowed: read every record, drop null/non-WGS84, project via `coord.wgs84_to_local`, accumulate `dist_m`. The *input format* is different — we parse `GNSS-INS_*.ie.txt` fixed-width DMS instead of per-frame `*.json`, but every line maps to one record in the same output schema (`local_pts`, `dist_m`, `n_navi_frames`). |
| `_FRAME_RE`, `load_session_cam_frames`, 3DOD helpers | `data/session_scanner.py:91-269` | Not used by G1 (no per-clip camera/annotation step in the GPUDrive pipeline). |

## 5. Functions G1 does **not** borrow

These were considered and intentionally skipped:

- `data/region_loader.py:233-543` (mesh-builder helpers, OSM overlay): only relevant to G3 viewer / G5 Cosmos export, not the data extract.
- `core/coord_service.py:92-117` (`calibrate_z`): no NGII overlay → nothing to calibrate.
- `data/hdmap_loader.py:23-65` (`load_rds_hdmap`): the project-wide RDS-HQ JSON pose layout (NVidia/Cosmos format) does not exist in the B110 dataset; we use B110's GNSS-INS instead.

---

## File:line map (machine-readable)

```
core/coord_service.py:29-39     CoordService.__init__
core/coord_service.py:49-52     wgs84_to_local
core/coord_service.py:54-57     utm52n_to_local
core/coord_service.py:59-62     local_to_wgs84
core/coord_service.py:64-68     local_bbox_to_utm52n
data/hdmap_loader.py:12-20      ALIASES
data/hdmap_loader.py:178-246    layer SHP walk
data/hdmap_loader.py:222-229    lane line attrs
data/hdmap_loader.py:230-237    TL mount height
data/region_loader.py:84-95     200m margin
data/session_scanner.py:272-339 GPS aggregation
```
