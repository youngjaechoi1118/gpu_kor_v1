"""Stage 3: produce SMART/Waymo-trainer-compatible scene set.

SMART (and the broader Waymo Motion Dataset stack) reads JSON files prefixed
with `tfrecord_` in a directory pointed at by `SceneDataLoader(root=...)`
(see /home/youngjae/gpudrive/gpudrive/env/dataset.py:13). Our per-SEC outputs
already follow that convention, so this script:

  1. Symlinks every per-SEC `tfrecord_<SEC>.json` into data/processed/smart/
  2. Saves the merged Gangnam scene as `tfrecord_GANGNAM_MERGED.json`
  3. Writes a README with trainer entrypoints (gpudrive.env.dataset.SceneDataLoader)
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

ROOT = Path("/home/youngjae/gpudrive")
PROC = ROOT / "data/processed/b110"
OUT = ROOT / "data/processed/smart"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    n = 0
    for src in sorted(PROC.glob("tfrecord_*.json")):
        if "topdown" in src.name:
            continue
        dst = OUT / src.name
        if dst.exists() or dst.is_symlink():
            try:
                dst.unlink()
            except FileNotFoundError:
                pass
        os.symlink(src.resolve(), dst)
        n += 1

    # Merged scene needs to be in OUT too. _merged_gangnam.json doesn't have the
    # tfrecord_ prefix; symlink under tfrecord_GANGNAM_MERGED.json so SceneDataLoader
    # picks it up.
    merged = PROC / "_merged_gangnam.json"
    merged_dst = OUT / "tfrecord_GANGNAM_MERGED.json"
    if merged.exists():
        if merged_dst.exists() or merged_dst.is_symlink():
            merged_dst.unlink()
        os.symlink(merged.resolve(), merged_dst)
        n += 1
    else:
        print("warning: _merged_gangnam.json not found — run scripts/gangnam_pipeline.py merge first.")

    # README with trainer entrypoint.
    readme = OUT / "README.md"
    readme.write_text(
        "# Gangnam SMART/Waymo training set\n\n"
        f"This directory holds {n} `tfrecord_*.json` scenes synthesised from B110\n"
        "정밀도로지도 (강남구) for use with SMART, Waymax, GPUDrive and any other\n"
        "Waymo Motion Dataset compatible trainer.\n\n"
        "## Schema\n\n"
        "Each file follows the GPUDrive JSON layout produced by\n"
        "`/home/youngjae/gpudrive/data_utils/process_waymo_files.py:113-227`:\n"
        "```\n"
        "{\n"
        "  name: str,\n"
        "  scenario_id: str,\n"
        "  objects: [{position, width, length, height, heading, velocity, valid, goalPosition, type, id, mark_as_expert}],\n"
        "  roads:   [{geometry: [{x,y,z}], type, map_element_id, id}],\n"
        "  tl_states: {lane_id: {state, x, y, z}},\n"
        "  metadata: {sdc_track_index, objects_of_interest, tracks_to_predict, horizon, step_dt, ...}\n"
        "}\n"
        "```\n\n"
        "## Loading with GPUDrive\n\n"
        "```python\n"
        "from gpudrive.env.dataset import SceneDataLoader\n"
        "loader = SceneDataLoader(\n"
        "    root='/home/youngjae/gpudrive/data/processed/smart',\n"
        "    batch_size=4,\n"
        "    dataset_size=64,\n"
        "    shuffle=True,\n"
        ")\n"
        "for batch in loader:\n"
        "    print(batch)  # list of absolute paths\n"
        "```\n\n"
        "## Loading with SMART (community trainer)\n\n"
        "Most SMART forks accept either Waymo `.tfrecord` or pre-processed JSON.\n"
        "Point the trainer's `data_dir` at this folder; the file naming convention\n"
        "(`tfrecord_*.json`) is identical to the GPUDrive expected layout.\n\n"
        "## File list\n\n"
        f"{n} scene files including the merged Gangnam scene (`tfrecord_GANGNAM_MERGED.json`).\n"
        "Per-SEC scenes use the same `tfrecord_<SEC>.json` naming so they slot into\n"
        "any Waymo-compatible loader unchanged.\n\n"
        "## Origin\n\n"
        "All scenes share the local ENU frame anchored at\n"
        "`(lon, lat) = (127.074659, 37.499640)` (union bbox centroid of SEC001–034).\n"
    )
    print(f"SMART export: {n} scenes → {OUT}")


if __name__ == "__main__":
    main()
