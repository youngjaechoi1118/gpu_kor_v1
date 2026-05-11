# G3 Load Audit — GPUDriveTorchEnv construction test

**Date:** 2026-05-08
**Device:** cpu
**Total scenes:** 34
**ok=34  fail=0  deferred=0**

## Results table

| scene | ok? | n_objects | n_roads | T | error |
|-------|-----|-----------|---------|---|-------|
| tfrecord_SEC001 | ✅ | 1 | 145 | 91 |  |
| tfrecord_SEC002 | ✅ | 1 | 161 | 91 |  |
| tfrecord_SEC003 | ✅ | 1 | 549 | 91 |  |
| tfrecord_SEC004 | ✅ | 1 | 1486 | 91 |  |
| tfrecord_SEC005 | ✅ | 1 | 89 | 91 |  |
| tfrecord_SEC006 | ✅ | 1 | 1471 | 91 |  |
| tfrecord_SEC007 | ✅ | 1 | 94 | 91 |  |
| tfrecord_SEC008 | ✅ | 1 | 2008 | 91 |  |
| tfrecord_SEC009 | ✅ | 1 | 409 | 91 |  |
| tfrecord_SEC010 | ✅ | 1 | 31 | 91 |  |
| tfrecord_SEC011 | ✅ | 1 | 52 | 91 |  |
| tfrecord_SEC012 | ✅ | 1 | 276 | 91 |  |
| tfrecord_SEC013 | ✅ | 1 | 171 | 91 |  |
| tfrecord_SEC014 | ✅ | 1 | 465 | 91 |  |
| tfrecord_SEC015 | ✅ | 1 | 185 | 91 |  |
| tfrecord_SEC016 | ✅ | 1 | 472 | 91 |  |
| tfrecord_SEC017 | ✅ | 1 | 929 | 91 |  |
| tfrecord_SEC018 | ✅ | 1 | 294 | 91 |  |
| tfrecord_SEC019 | ✅ | 1 | 980 | 91 |  |
| tfrecord_SEC020 | ✅ | 1 | 208 | 91 |  |
| tfrecord_SEC021 | ✅ | 1 | 1214 | 91 |  |
| tfrecord_SEC022 | ✅ | 1 | 495 | 91 |  |
| tfrecord_SEC023 | ✅ | 1 | 609 | 91 |  |
| tfrecord_SEC024 | ✅ | 1 | 2042 | 91 |  |
| tfrecord_SEC025 | ✅ | 1 | 442 | 91 |  |
| tfrecord_SEC026 | ✅ | 1 | 902 | 91 |  |
| tfrecord_SEC027 | ✅ | 1 | 183 | 91 |  |
| tfrecord_SEC028 | ✅ | 1 | 364 | 91 |  |
| tfrecord_SEC029 | ✅ | 1 | 151 | 91 |  |
| tfrecord_SEC030 | ✅ | 1 | 259 | 91 |  |
| tfrecord_SEC031 | ✅ | 1 | 482 | 91 |  |
| tfrecord_SEC032 | ✅ | 1 | 311 | 91 |  |
| tfrecord_SEC033 | ✅ | 1 | 62 | 91 |  |
| tfrecord_SEC034 | ✅ | 1 | 157 | 91 |  |

## Python harness used

```python
# PYTHONPATH=/home/youngjae/gpudrive/build \
# /home/youngjae/gpudrive/.venv/bin/python scripts/g3_load_audit.py

import sys, os, tempfile, shutil
sys.path.insert(0, "/home/youngjae/gpudrive")

from gpudrive.env.config import EnvConfig
from gpudrive.env.dataset import SceneDataLoader
from gpudrive.env.env_torch import GPUDriveTorchEnv

# For each scene_path:
tmpdir = tempfile.mkdtemp()
os.symlink(scene_path, os.path.join(tmpdir, os.path.basename(scene_path)))
config = EnvConfig()
loader = SceneDataLoader(
    root=tmpdir,
    batch_size=1,
    dataset_size=1,
    file_prefix="tfrecord_SEC",
)
env = GPUDriveTorchEnv(
    config=config,
    data_loader=loader,
    max_cont_agents=1,
    device=device,
)
del env  # release GPU mem
shutil.rmtree(tmpdir)
```

## Failure patterns
No failures — all scenes loaded successfully on CPU.

## GPU path blocker (not a scene-level failure)

The first run attempted `device='cuda'` and all 3 initial tests produced:

```
RuntimeError: CUDA error: no kernel image is available for execution on the device
```

Root cause: the machine has an NVIDIA RTX 5080 (compute capability sm_120). The bundled
PyTorch supports sm_50 through sm_90 only. This is a **host environment issue**, not a
scene-schema issue.

**Workaround applied:** re-ran with `device='cpu'` — all 34 scenes pass.

**Fix required for GPU path:** install a PyTorch build that includes sm_120 support
(CUDA 12.8+ nightly or official release once sm_120 is mainlined). No scene JSON changes needed.

G4 flag: infra needs PyTorch >= cu128 nightly to unlock CUDA execution on this machine.

## Aggregate
ok=34  fail=0  deferred=0  total=34
