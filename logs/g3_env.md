# G3 Env Diagnostic — 2026-05-08

## Summary

**render_env = missing**

`madrona_gpudrive` (the compiled C extension) is not installed in any conda env.
`build/` directory does not exist; `python build_gpudrive.py` has not been run.
The base anaconda3 Python (3.11) has matplotlib 3.10.8, numpy 1.26.4, torch 2.10.0+cu130
and CUDA 13.0 visible — but GPUDrive's C++ backend is absent.

---

## Commands attempted

```
ls /home/youngjae/gpudrive/build/
# → empty (directory does not exist)

/home/youngjae/anaconda3/bin/python -c "import madrona_gpudrive"
# ModuleNotFoundError: No module named 'madrona_gpudrive'

/home/youngjae/anaconda3/bin/python -c "import gpudrive"
# OK — pure-Python package is importable via editable install in base env

find /home/youngjae/anaconda3/envs -name "madrona*"
# no results — not installed in any conda env
```

---

## Available packages (base env)

| package       | version        |
|---------------|----------------|
| Python        | 3.11           |
| torch         | 2.10.0+cu130   |
| CUDA visible  | True           |
| matplotlib    | 3.10.8         |
| numpy         | 1.26.4         |
| gpudrive      | editable (pure Python only) |
| madrona_gpudrive | MISSING     |

---

## Waymo JSON schema confirmed

Example files found at `data/processed/examples/`.
Schema fields:

- `scenario_id` / `name`
- `objects[]` — per-agent: `position[91]`, `velocity[91]`, `heading[91]`, `valid[91]`,
  `width`, `length`, `height`, `type` (vehicle/pedestrian/cyclist),
  `goalPosition`, `id`, `mark_as_expert`
- `roads[]` — per-road feature: `geometry[N]` (list of {x,y,z}), `type`
  (lane/road_edge/road_line/crosswalk/stop_sign/driveway), `map_element_id`, `id`
- `tl_states` — traffic-light states (list)
- `metadata` — `sdc_track_index`, `objects_of_interest`, `tracks_to_predict`

Coordinate frame: scenario-centered local meters, 91 timesteps = 9.1 s at 10 Hz.
x range in sample: [-10000, 1856], y range: [-10000, -2221]
(−10000 sentinel = invalid / out-of-bounds positions).

---

## Gaps / blockers

1. `build/libmadrona_*.so` missing → `GPUDriveTorchEnv` cannot be instantiated.
   Fix: `python build_gpudrive.py` (requires cmake ≥ 3.24, CUDA 12.4 per
   `pyproject.toml`). CUDA 13.0 may need the CMake patch from commit b2f5e14.
2. `gpudrive` conda env does not exist (per `av_simulator_index.md` note #4).
   `madrona_gpudrive` is the blocking import; all visualizer code imports it.
3. The matplotlib fallback in `tools/render_scene.py` works without madrona and
   can sanity-check the JSON schema end-to-end.

---

## Visualizer entrypoint (for when build is available)

`gpudrive/visualize/core.py` → `MatplotlibVisualizer.plot_simulator_state()`
requires a live `sim_object` (madrona sim handle).
Full pipeline: `GPUDriveTorchEnv(config, data_loader, max_cont_agents, device)`.
`SceneConfig(path='data/processed/b110/', batch_size=1, dataset_size=1)`.
