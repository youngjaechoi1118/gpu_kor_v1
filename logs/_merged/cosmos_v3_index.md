# G5 Cosmos v3 Export Index — Gangnam _merged

Generated: 2026-05-08

## Output

```
/home/youngjae/gpudrive/data/processed/cosmos/_merged/cosmos_v3/
  hdmap/<cam>/<frame:06d>.jpg       — lane line / road edge / stop line / surface mark
  bbox/<cam>/<frame:06d>.jpg        — 3D bbox wireframes
  combined/<cam>/<frame:06d>.jpg    — hdmap + bbox composite
```

Cameras (7 Cosmos Transfer v3 slots): front_wide, cross_right, rear_right, rear, rear_left, cross_left, front_tele

## Statistics

| Metric | Value |
|--------|-------|
| SECs | 34 (all in merged scenario) |
| Frames total | 2194 |
| Chunks | 34 (1 per SEC; each SEC has ≤91 frames < 200-frame chunk) |
| JPEG files | 46,074 |
| Disk | 2.9 GB |
| Render time | 165.3 s |
| Resolution | 1920×1536 |
| FPS | 10 Hz |

## Input Sources

| Input | Path |
|-------|------|
| Merged scenario | `/home/youngjae/gpudrive/data/processed/b110/_merged_gangnam.json` |
| Per-SEC HD map | `/home/youngjae/gpudrive/data/raw/SEC{001..034}/` |
| Trajectory source | `objects[*].position` (91-step scenario window per SEC) |

## Code Provenance (borrowed line-by-line)

| Symbol | Source | Lines |
|--------|--------|-------|
| `V3_HDMAP` | `/tmp/av-simulator/export/cosmos_v3.py` | 15 |
| `V3_BBOX` | `/tmp/av-simulator/export/cosmos_v3.py` | 21 |
| `COSMOS_CAM_NAMES` | `/tmp/av-simulator/export/cosmos_v3.py` | 29 |
| `export_cosmos_v3` signature | `/tmp/av-simulator/export/cosmos_v3.py` | 76 |
| `_DEFAULT_6CAM_RIG` | `/home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/tools/camera_renderer.py` | 20 |
| `_CAM_INTRINSICS` | `/home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/tools/camera_renderer.py` | 38 |
| `_compute_world_to_cam` | `/home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/tools/camera_renderer.py` | 101 |
| Projection loop | `/home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/tools/camera_renderer.py` | 161 |
| Bbox render | `/home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/tools/camera_renderer.py` | 232 |
| Full render loop | `/home/youngjae/omniversedigitaltwin/third_party/AV-Simulator/tools/camera_renderer.py` | 265 |

Exporter implementation: `/home/youngjae/gpudrive/src/cosmos_hdmap_exporter.py`

## Color Spec (invariant)

```
lane_line / B2_laneline:  (249, 183,  98) BGR
road_edge / C3_guardrail: (232,   1, 253)
stop_line:                ( 59, 179, 108)
B3_surfacemark:           (255,  93, 139)
car bbox dark/light:      (136,  46,   0) / (255, 206, 126)
ped bbox dark/light:      ( 62,   0, 148) / (171, 124, 255)
```

## Frame Index Mapping

| Global frame range | SEC | Valid frames | Notes |
|-------------------|-----|-------------|-------|
| 0–90 | SEC001 | 91 | All-black hdmap (ego 229m from nearest map, 80m filter) |
| 91–181 | SEC002 | 91 | hdmap var≥238 |
| 182–272 | SEC003 | 91 | hdmap var≥362 |
| 273–363 | SEC004 | 91 | |
| 364–454 | SEC005 | 91 | |
| 455–545 | SEC006 | 91 | |
| 546–636 | SEC007 | 91 | |
| 637–727 | SEC008 | 91 | |
| 728–818 | SEC009 | 91 | |
| 819–909 | SEC010 | 91 | |
| 910 | SEC011 | 1 | valid[0] only |
| 911–1001 | SEC012 | 91 | |
| 1002–1092 | SEC013 | 91 | |
| 1093 | SEC014 | 1 | valid[0] only |
| 1094 | SEC015 | 1 | valid[0] only |
| 1095 | SEC016 | 1 | valid[0] only |
| 1096 | SEC017 | 1 | valid[0] only |
| 1097 | SEC018 | 1 | valid[0] only |
| 1098–1188 | SEC019 | 91 | |
| 1189–1279 | SEC020 | 91 | |
| 1280–1370 | SEC021 | 91 | |
| 1371–1461 | SEC022 | 91 | |
| 1462–1552 | SEC023 | 91 | |
| 1553–1643 | SEC024 | 91 | |
| 1644–1734 | SEC025 | 91 | |
| 1735–1825 | SEC026 | 91 | |
| 1826–1916 | SEC027 | 91 | |
| 1917 | SEC028 | 1 | valid[0] only |
| 1918 | SEC029 | 1 | valid[0] only |
| 1919 | SEC030 | 1 | valid[0] only |
| 1920–2010 | SEC031 | 91 | |
| 2011–2101 | SEC032 | 91 | |
| 2102 | SEC033 | 1 | valid[0] only |
| 2103–2193 | SEC034 | 91 | |

Note: SEC boundaries represent intentional spatial discontinuities (different GPS locations per SEC).
The frame index is continuous; the position is not.

## Sanity Check Results

| Check | Result |
|-------|--------|
| All 7 cams x 3 layers present at frame 182 | PASS |
| Frame sequence 0-2193 continuous, no gaps | PASS |
| SEC002 frame 91 hdmap front_wide var=238.38 | PASS (non-black) |
| SEC003 frame 182 var=362.51 vs standalone=362.08 | PASS (diff=0.43, same ego pose) |
| SEC001 all-black hdmap | EXPECTED (ego 229m from any map element; 80m filter correct) |
| Chunk sentinels (.sec_*_chunk_0000.done) | 34/34 written |

## Reproduce

```bash
cd /home/youngjae/gpudrive
python3 -m src.cosmos_hdmap_exporter \
    --mode merged \
    --merged-scenario /home/youngjae/gpudrive/data/processed/b110/_merged_gangnam.json \
    --out-root /home/youngjae/gpudrive/data/processed/cosmos \
    --chunk-seconds 20 --fps 10 \
    --layers hdmap bbox combined
```

Dry-run (no rendering):
```bash
python3 -m src.cosmos_hdmap_exporter --mode merged \
    --merged-scenario /home/youngjae/gpudrive/data/processed/b110/_merged_gangnam.json \
    --out-root /home/youngjae/gpudrive/data/processed/cosmos --dry-run
```
