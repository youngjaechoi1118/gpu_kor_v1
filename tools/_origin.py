"""Shared origin loader for G2 cross-cutting tools.

Borrowed pattern: AV-Simulator's CoordService initialises from a single WGS84 origin.
Source ref: /tmp/av-simulator/core/coord_service.py:23-46.

The unified origin for the Gangnam build is written to data/processed/b110/_origin.json
by the pipeline-orchestrator (G4). If absent (early calls before stage 0), we fall back
to a stub origin = union-bbox centroid of B110 SHP UTM52N (this matches the value G4
will eventually compute deterministically, so re-runs after the file lands are stable).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Tuple

# Stub origin used when data/processed/b110/_origin.json is missing.
# Matches the union-bbox centroid in master plan §0 (lon=127.0747, lat=37.4996).
_STUB_LON = 127.07465921226502
_STUB_LAT = 37.49963984736954


def load_shared_origin(repo_root: Path | None = None) -> Tuple[float, float]:
    """Return (lon, lat) for the unified Gangnam origin.

    Falls back to the master-plan stub if the JSON is missing.
    """
    root = Path(repo_root) if repo_root else Path(__file__).resolve().parent.parent
    p = root / "data" / "processed" / "b110" / "_origin.json"
    if p.exists():
        d = json.loads(p.read_text())
        return float(d["lon"]), float(d["lat"])
    return _STUB_LON, _STUB_LAT


def make_coord_service():
    """Build an AV-Simulator CoordService bound to the shared origin.

    Imports are deferred so callers without pyproj/scipy installed can still
    import this module for the stub-origin lookup.
    """
    import sys
    sys.path.insert(0, "/tmp/av-simulator")
    from simulator.core.coord_service import CoordService  # type: ignore

    lon, lat = load_shared_origin()
    return CoordService(origin_wgs84=[lat, lon, 0.0])
