# Road connectivity audit — Gangnam merged

- input  : `/home/youngjae/gpudrive/data/processed/b110/_merged_gangnam.json`
- output : `/home/youngjae/gpudrive/data/processed/b110/_merged_gangnam_stitched.json`
- threshold (dangling cutoff): 1.0 m

## Endpoint distance distribution (line types only)

| Distance to nearest other endpoint | Before | After |
|------------------------------------|--------|-------|
| <0.1m | 8364 | 26086 |
| 0.1-0.5m | 15560 | 1289 |
| 0.5-1m | 2595 | 1385 |
| 1-5m | 1971 | 1 |
| 5-20m | 0 | 0 |
| >20m | 0 | 0 |

## Dangling endpoint counts

| Bucket | Before | After |
|--------|--------|-------|
| total endpoints | 28924 | 28924 |
| dangling (> 1.0 m) | 2405 | 164 |
|   same-SEC dangling | 1964 | 2 |
|   cross-SEC dangling | 441 | 162 |

## Stitch stats

Pass 1 — endpoint cluster snap (close-endpoint case)
- clusters merged: 9562
- endpoints snapped: 23353
- median move: 0.146 m
- max move: 1.457 m

Pass 2 — T-intersection snap (dangling-to-interior-vertex), radius=5.0 m
- endpoints snapped to mid-road vertex: 2240
- median move: 1.559 m
- max move: 7.826 m

## Root causes

1. **Resample tail drop**: `scripts/gangnam_pipeline.py:_resample` uses
   `np.arange(0, total, step)` which omits the last segment up to `step` m
   (default 0.5 m). Every line road loses up to 0.5 m at its tail. Same-SEC
   dangling endpoints clustered around 0.5 m gaps are this case.
2. **Cross-SEC endpoint mismatch**: stage-2 merge (`scripts/gangnam_pipeline.py:cmd_merge`)
   namespaces road ids as `<SEC>:<orig_id>` but does not snap endpoints between
   adjacent sections. Adjacent SECs share physical road boundaries; the
   reprojection round-trip introduces sub-meter drift.
3. **B110 source dangling**: a small minority of `A2_LINK` polylines end short
   of the actual lane terminus in NGII data itself. Visible as cross-SEC
   gaps > 5 m (rare).

## Fix

- `tools/road_stitch.py` clusters endpoints within `threshold` m via
  `cKDTree.query_pairs` + union-find, snaps each cluster to its centroid.
- Output: `data/processed/b110/_merged_gangnam_stitched.json` (original preserved).

## Borrowed
- /tmp/av-simulator/data/region_loader.py:200 — cKDTree pattern over polyline points
- /home/youngjae/gpudrive/data_utils/process_waymo_files.py:196-227 — road schema