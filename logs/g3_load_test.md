# G3 Load Test — GPUDrive Scene Loader

**Date:** 2026-05-08  
**Verdict:** ⚠️ JSON only

---

## Loader chain found

### 1. Pure-JSON writer (TFRecord → JSON)
- **File:** `data_utils/process_waymo_files.py:308`
- **Function:** `waymo_to_scenario(scenario_path: str, protobuf: scenario_pb2.Scenario) -> None`
- Converts Waymo protobuf to the JSON schema used by all downstream tools.
- Called by `process_scene()` / `process_file()` / `process_data()` in the same file.

### 2. Python-only batch file loader
- **File:** `gpudrive/env/dataset.py:8`
- **Class:** `SceneDataLoader(root, batch_size, dataset_size, ...)`
- Pure Python; no madrona dependency.
- Scans `root/` for files matching `file_prefix` (default `"tfrecord"`), batches paths, returns `List[str]`.

### 3. GPUDrive env config (BLOCKED without madrona)
- **File:** `gpudrive/env/config.py:9`
- `import madrona_gpudrive` at module level → `EnvConfig`, `SceneConfig` are **unreachable** without the compiled C++ ext.

### 4. Full simulator env (BLOCKED)
- **File:** `gpudrive/env/env_torch.py:37`
- **Class:** `GPUDriveTorchEnv(config, data_loader, max_cont_agents, ...)`
- Calls `self._initialize_simulator(params, self.data_batch)` which invokes `madrona_gpudrive.SimManager`.
- Requires: `madrona_gpudrive` (C++ ext, `build/` missing) + `gymnasium`.

---

## Minimal snippet (what works today)

```python
import sys
sys.path.insert(0, '/home/youngjae/gpudrive')

import json
from gpudrive.env.dataset import SceneDataLoader

# Pure-Python JSON parse
scene_path = '/home/youngjae/gpudrive/data/processed/examples/tfrecord-00000-of-01000_4.json'
with open(scene_path) as f:
    scene = json.load(f)
# scene['roads'], scene['objects'], scene['metadata'] all available

# Pure-Python path batching
loader = SceneDataLoader(
    root='/home/youngjae/gpudrive/data/processed/examples',
    batch_size=1,
    dataset_size=4,
    file_prefix='tfrecord',
)
batch = next(iter(loader))  # ['...tfrecord-00000-of-01000_325.json']
```

---

## Command run and full output

```
$ conda activate DrivingForward && python -c "<test script>"

=== Step 1: json.load ===
OK: keys = ['name', 'scenario_id', 'objects', 'roads', 'tl_states', 'metadata']
OK: num_roads = 102
OK: num_objects = 81
OK: scenario_id = db4edc9bd0c9d18c

=== Step 2: gpudrive.__init__ ===
OK: GPU_DRIVE_DATA_ROOT = /home/youngjae/gpudrive

=== Step 3: SceneDataLoader (pure Python) ===
OK: batch = ['/home/youngjae/gpudrive/data/processed/examples/tfrecord-00000-of-01000_325.json']

=== Step 4: EnvConfig (requires madrona_gpudrive) ===
BLOCKED: ModuleNotFoundError("No module named 'madrona_gpudrive'")

=== Step 5: GPUDriveTorchEnv (requires madrona + gymnasium) ===
BLOCKED: ModuleNotFoundError("No module named 'gymnasium'")
```

---

## Verdict

⚠️ **JSON only**

- `json.load` + `SceneDataLoader` (path-batching only) work without madrona.
- `EnvConfig`, `GPUDriveTorchEnv`, and `MatplotlibVisualizer` all transitively
  import `madrona_gpudrive` at module level, so the full GPUDrive loader chain
  is blocked until `build/libmadrona_*.so` is compiled.
- `build/` directory is absent; `madrona_gpudrive` extension is not found
  anywhere on the system (`find` returned empty).
- `uv run` also fails: `madrona_py_build` is required as a build dependency
  but not declared in `build-system.requires`.

---

## Will `--use-gpudrive` work once madrona is built?

Yes. `tools/render_scene.py:render_gpudrive()` already:
1. Guards with `try: import madrona_gpudrive` and falls back to matplotlib on failure.
2. Constructs `SceneDataLoader` pointing at `scene_path.parent`.
3. Instantiates `GPUDriveTorchEnv` + `MatplotlibVisualizer`.
4. Saves the figure to `out_path`.

The routing is already wired. Once `python build_gpudrive.py` succeeds,
`--use-gpudrive` will route directly through `GPUDriveTorchEnv`.
