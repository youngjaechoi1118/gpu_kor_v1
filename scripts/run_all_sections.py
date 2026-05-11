"""Drive G1+G2+G3 across all 34 SEC folders, updating PROGRESS.md as we go.

Per master plan v2 (2026-05-08), every G[1-3] DONE/FAIL must immediately update
logs/PROGRESS.md, and ✅ requires a GPUDrive Python SDK load check (not just
JSON validity).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("/home/youngjae/gpudrive")
PYTHON = "/home/youngjae/anaconda3/bin/python"
PIPELINE = ROOT / "scripts/gangnam_pipeline.py"
PROGRESS_MD = ROOT / "logs/PROGRESS.md"
LOGS_DIR = ROOT / "logs"
ORIGIN_PATH = ROOT / "data/processed/b110/_origin.json"


def _origin() -> str:
    o = json.loads(ORIGIN_PATH.read_text())
    return f"{o['lon']:.6f},{o['lat']:.6f}"


def _load_progress_lines():
    return PROGRESS_MD.read_text().splitlines()


def _save_progress_lines(lines):
    PROGRESS_MD.write_text("\n".join(lines) + "\n")


_SEC_RE = re.compile(r"^\|\s*(SEC\d{3}_[^\s|]+)\s*\|")


def update_section(sec_full: str, g1: str, g2: str, g3: str, load: str, note: str = ""):
    """Replace a SEC row in PROGRESS.md with status icons."""
    lines = _load_progress_lines()
    new = []
    found = False
    for line in lines:
        m = _SEC_RE.match(line)
        if m and m.group(1) == sec_full:
            new.append(f"| {sec_full:<35} | {g1} | {g2} | {g3} | {load} | {note} |")
            found = True
        else:
            new.append(line)
    if not found:
        return False
    _save_progress_lines(new)
    return True


def append_event(line: str):
    """Add a single line under the '## 최근 5개 이벤트 (자동)' section, keeping last 5."""
    lines = _load_progress_lines()
    try:
        idx = next(i for i, l in enumerate(lines) if l.strip().startswith("## 최근"))
    except StopIteration:
        return
    # collect existing event lines (after header, until eof)
    head = lines[: idx + 1]
    rest = lines[idx + 1 :]
    events = [l for l in rest if l.startswith("- ")]
    events = [line] + events  # newest first
    events = events[:5]
    _save_progress_lines(head + events)


def update_global_stage(stage_idx: int, status: str):
    """Update one row of the global '## 글로벌 단계 진행' table."""
    lines = _load_progress_lines()
    out = []
    in_table = False
    seen_header = False
    counter = -1  # -1 → not seen yet
    for line in lines:
        if line.startswith("## 글로벌 단계 진행"):
            in_table = True
            seen_header = False
            counter = -1
            out.append(line)
            continue
        if in_table and line.startswith("|") and "|" in line[1:]:
            seen_header = True
            stripped = line.strip("|").split("|")
            try:
                this_idx = int(stripped[0].strip())
            except ValueError:
                out.append(line)
                continue
            if this_idx == stage_idx:
                stripped[3] = f" {status} "
                out.append("|" + "|".join(stripped) + "|")
                continue
        elif in_table and seen_header and not line.strip().startswith("|"):
            in_table = False
        out.append(line)
    _save_progress_lines(out)


def list_sections() -> list[str]:
    """Return SEC names like 'SEC001_도곡로7길_역삼로8길' from the source dir."""
    src = Path("/home/youngjae/Downloads/(B110)정밀도로지도_서울특별시_강남구 (4)")
    return sorted(p.name for p in src.iterdir() if p.name.startswith("SEC"))


def run_section(sec_full: str, origin: str, force: bool = False) -> dict:
    sec_id = sec_full.split("_", 1)[0]
    sec_log_dir = LOGS_DIR / sec_full
    sec_log_dir.mkdir(parents=True, exist_ok=True)
    log = sec_log_dir / "pipeline.log"

    update_section(sec_full, "🟡", "⏳", "⏳", "⏳", f"started {time.strftime('%H:%M:%S')}")

    cmd = [PYTHON, str(PIPELINE), "pipeline", sec_id, "--shared-origin", origin]
    if force:
        cmd.append("--force")
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    log.write_text(out)
    dt = time.time() - t0

    if proc.returncode != 0 or "PIPELINE-FAIL" in out:
        # Try to determine which stage failed.
        update_section(sec_full, "❌" if "extract" in out else "✅",
                       "❌" if "scene" in out else "✅",
                       "❌", "❌", f"FAIL @ {time.strftime('%H:%M:%S')} dt={dt:.0f}s")
        append_event(f"- {time.strftime('%H:%M:%S')} {sec_id} **PIPELINE-FAIL** dt={dt:.0f}s — see {log}")
        return {"sec": sec_id, "ok": False, "err": out[-500:], "log": str(log)}

    # Load check
    lc = subprocess.run(
        [PYTHON, str(PIPELINE), "load-check", sec_id],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    lc_line = next((l for l in (lc.stdout or "").splitlines() if l.startswith("LOAD-CHECK:")), "")
    lc_ok = '"status": "ok"' in lc_line
    g3_ok_icon = "✅"
    load_icon = "✅" if lc_ok else "⚠️"
    note = f"OK dt={dt:.0f}s, " + (lc_line[12:80] if lc_line else "no load-check output")
    update_section(sec_full, "✅", "✅", g3_ok_icon, load_icon, note)
    append_event(f"- {time.strftime('%H:%M:%S')} {sec_id} done dt={dt:.0f}s load={'ok' if lc_ok else 'invalid'}")

    # SEC SUMMARY.md
    summary = sec_log_dir / "SUMMARY.md"
    summary.write_text(
        f"# {sec_full} build summary\n\n"
        f"- pipeline: ✅ ({dt:.1f}s)\n"
        f"- load-check: {'✅' if lc_ok else '⚠️'} ({lc_line[12:200]})\n"
        f"- raw geojson: data/raw/{sec_id}/\n"
        f"- scene json: data/processed/b110/tfrecord_{sec_id}.json\n"
        f"- topdown png: data/processed/b110/tfrecord_{sec_id}_topdown.png\n"
        f"- log: {log}\n"
    )

    return {"sec": sec_id, "ok": True, "dt": dt, "load_ok": lc_ok}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="SEC001")
    ap.add_argument("--end", default="SEC034")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    origin = _origin()
    sections = list_sections()
    sections = [s for s in sections if args.start <= s.split("_", 1)[0] <= args.end]
    print(f"running {len(sections)} sections: {sections[0]}..{sections[-1]}")

    update_global_stage(1, "🟡")

    results = []
    for s in sections:
        print(f"=== {s} ===", flush=True)
        try:
            res = run_section(s, origin, args.force)
        except Exception as e:
            res = {"sec": s.split("_", 1)[0], "ok": False, "err": str(e)}
            update_section(s, "❌", "❌", "❌", "❌", f"crash: {e}")
        results.append(res)
        # Persist a running tally
        tally_path = LOGS_DIR / "_merged" / "_pipeline_status.tsv"
        tally_path.parent.mkdir(parents=True, exist_ok=True)
        with tally_path.open("a") as f:
            f.write(json.dumps(res) + "\n")
        print(json.dumps(res), flush=True)

    n_ok = sum(1 for r in results if r.get("ok"))
    update_global_stage(1, "✅" if n_ok == len(sections) else "⚠️")
    print(f"DONE {n_ok}/{len(sections)} sections passed")


if __name__ == "__main__":
    main()
