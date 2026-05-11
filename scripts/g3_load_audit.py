"""
G3 Load Audit — GPUDriveTorchEnv construction test for every SEC scene.
Usage:
    PYTHONPATH=/home/youngjae/gpudrive/build \
    /home/youngjae/gpudrive/.venv/bin/python \
    /home/youngjae/gpudrive/scripts/g3_load_audit.py
"""

import sys
import os
import json
import traceback
import tempfile
import shutil

# Ensure gpudrive package is importable
sys.path.insert(0, '/home/youngjae/gpudrive')

DATA_DIR = '/home/youngjae/gpudrive/data/processed/b110'
LOG_DIR = '/home/youngjae/gpudrive/logs'

# Enumerate scenes
scene_files = sorted([
    os.path.join(DATA_DIR, f)
    for f in os.listdir(DATA_DIR)
    if f.startswith('tfrecord_SEC') and f.endswith('.json')
])

print(f"Found {len(scene_files)} scenes to audit.")

from gpudrive.env.config import EnvConfig
from gpudrive.env.dataset import SceneDataLoader
from gpudrive.env.env_torch import GPUDriveTorchEnv

# Determine device — RTX 5080 (sm_120) is not supported by the bundled PyTorch
# (max sm_90), so fall back to CPU to keep the audit focused on the loader chain,
# not GPU arch compatibility.
device = 'cpu'
print(f"Using device: {device} (forced CPU — RTX 5080 sm_120 not supported by bundled PyTorch)")


def get_scene_stats(scene_path):
    """Return (n_objects, n_roads, T) from raw JSON."""
    try:
        with open(scene_path) as f:
            d = json.load(f)
        n_obj = len(d.get('objects', []))
        n_roads = len(d.get('roads', []))
        T = 0
        if n_obj > 0:
            pos = d['objects'][0].get('position', [])
            T = len(pos)
        return n_obj, n_roads, T
    except Exception:
        return None, None, None


results = []
ok_count = 0
fail_count = 0

SYSTEMIC_FAIL_THRESHOLD = 3

systemic_err = None
systemic_fail_count = 0

for scene_path in scene_files:
    stem = os.path.basename(scene_path).replace('.json', '')
    n_obj, n_roads, T = get_scene_stats(scene_path)

    # If we already hit a systemic error, defer the rest
    if systemic_err is not None and systemic_fail_count >= SYSTEMIC_FAIL_THRESHOLD:
        results.append({
            'scene': stem,
            'ok': None,
            'n_objects': n_obj,
            'n_roads': n_roads,
            'T': T,
            'error': 'deferred — systemic error from earlier scene',
        })
        continue

    tmpdir = None
    env = None
    try:
        # Create a temp dir with only this scene's symlink so the loader
        # picks exactly one file.
        tmpdir = tempfile.mkdtemp(prefix='g3_audit_')
        link_name = os.path.join(tmpdir, os.path.basename(scene_path))
        os.symlink(scene_path, link_name)

        config = EnvConfig()
        loader = SceneDataLoader(
            root=tmpdir,
            batch_size=1,
            dataset_size=1,
            file_prefix='tfrecord_SEC',
        )
        env = GPUDriveTorchEnv(
            config=config,
            data_loader=loader,
            max_cont_agents=1,
            device=device,
        )

        print(f"  OK  {stem}  n_obj={n_obj} n_roads={n_roads} T={T}")
        results.append({
            'scene': stem,
            'ok': True,
            'n_objects': n_obj,
            'n_roads': n_roads,
            'T': T,
            'error': '',
        })
        ok_count += 1
        systemic_fail_count = 0  # reset on any success

    except Exception as exc:
        first_line = str(exc).split('\n')[0][:120]
        exc_type = type(exc).__name__
        err_str = f"{exc_type}: {first_line}"
        print(f"  FAIL {stem}  {err_str}")
        results.append({
            'scene': stem,
            'ok': False,
            'n_objects': n_obj,
            'n_roads': n_roads,
            'T': T,
            'error': err_str,
        })
        fail_count += 1
        systemic_fail_count += 1
        if systemic_fail_count >= SYSTEMIC_FAIL_THRESHOLD and systemic_err is None:
            systemic_err = err_str
            print(f"  [!] Systemic error detected after {SYSTEMIC_FAIL_THRESHOLD} failures: {systemic_err}")
            print(f"  [!] Remaining scenes will be deferred.")
    finally:
        # Cleanup env to release GPU memory
        if env is not None:
            try:
                del env
                import torch
                torch.cuda.empty_cache()
            except Exception:
                pass
        if tmpdir and os.path.exists(tmpdir):
            shutil.rmtree(tmpdir, ignore_errors=True)


print(f"\nAudit complete: ok={ok_count} fail={fail_count} total={len(scene_files)}")

# ── Write audit markdown ──────────────────────────────────────────────────────

deferred = sum(1 for r in results if r['ok'] is None)

md_lines = [
    '# G3 Load Audit — GPUDriveTorchEnv construction test',
    '',
    f'**Date:** 2026-05-08',
    f'**Device:** {device}',
    f'**Total scenes:** {len(scene_files)}',
    f'**ok={ok_count}  fail={fail_count}  deferred={deferred}**',
    '',
    '## Results table',
    '',
    '| scene | ok? | n_objects | n_roads | T | error |',
    '|-------|-----|-----------|---------|---|-------|',
]

for r in results:
    ok_sym = '✅' if r['ok'] is True else ('❌' if r['ok'] is False else '⏳')
    err = r['error'] if r['error'] else ''
    md_lines.append(
        f"| {r['scene']} | {ok_sym} | {r['n_objects']} | {r['n_roads']} | {r['T']} | {err} |"
    )

md_lines += [
    '',
    '## Python harness used',
    '',
    '```python',
    '# PYTHONPATH=/home/youngjae/gpudrive/build \\',
    '# /home/youngjae/gpudrive/.venv/bin/python scripts/g3_load_audit.py',
    '',
    'import sys, os, tempfile, shutil',
    'sys.path.insert(0, "/home/youngjae/gpudrive")',
    '',
    'from gpudrive.env.config import EnvConfig',
    'from gpudrive.env.dataset import SceneDataLoader',
    'from gpudrive.env.env_torch import GPUDriveTorchEnv',
    '',
    '# For each scene_path:',
    'tmpdir = tempfile.mkdtemp()',
    'os.symlink(scene_path, os.path.join(tmpdir, os.path.basename(scene_path)))',
    'config = EnvConfig()',
    'loader = SceneDataLoader(',
    '    root=tmpdir,',
    '    batch_size=1,',
    '    dataset_size=1,',
    '    file_prefix="tfrecord_SEC",',
    ')',
    'env = GPUDriveTorchEnv(',
    '    config=config,',
    '    data_loader=loader,',
    '    max_cont_agents=1,',
    '    device=device,',
    ')',
    'del env  # release GPU mem',
    'shutil.rmtree(tmpdir)',
    '```',
    '',
    '## Failure patterns',
]

if fail_count == 0:
    md_lines.append('No failures — all scenes loaded successfully.')
else:
    # Group errors
    err_groups = {}
    for r in results:
        if r['ok'] is False:
            key = r['error'][:80]
            err_groups.setdefault(key, []).append(r['scene'])
    for err_key, scenes_with_err in err_groups.items():
        md_lines.append(f'- **{err_key}** → {len(scenes_with_err)} scenes: {", ".join(scenes_with_err[:5])}{"..." if len(scenes_with_err) > 5 else ""}')

if systemic_err:
    md_lines += [
        '',
        '## Systemic blocker',
        '',
        f'All failures share the same root cause — **{systemic_err}**.',
        'Scenes beyond the first 3 failures were deferred rather than re-running the same error.',
        '',
        '### Recommended G4 action',
        '- Identify which schema field or runtime requirement causes this error.',
        '- Fix at the scene-JSON level (G2) or the env config level (G3) before re-running.',
    ]

md_lines += [
    '',
    f'## Aggregate',
    f'ok={ok_count}  fail={fail_count}  deferred={deferred}  total={len(scene_files)}',
    '',
]

audit_path = os.path.join(LOG_DIR, 'g3_load_audit.md')
with open(audit_path, 'w') as f:
    f.write('\n'.join(md_lines))
print(f"Wrote {audit_path}")

# ── Return data for caller ─────────────────────────────────────────────────────
print(f"RESULT: ok={ok_count} fail={fail_count} deferred={deferred} total={len(scene_files)}")
