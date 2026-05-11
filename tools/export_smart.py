"""
export_smart.py — export a B110 G2 scenario JSON to WOMD-schema JSON for SMART.

SMART (arxiv 2405.15677) ingests Waymo Open Motion Dataset scenarios.
This script converts our pipeline's scenario JSON (written by G2) into
the WOMD JSON intermediate accepted by SMART's preprocessing scripts.

Usage (single):
    python tools/export_smart.py \
        --scene data/processed/b110/tfrecord_SEC024.json \
        --out-dir data/processed/smart/per_sec/ \
        --scenario-id SEC024

Usage (batch):
    python tools/export_smart.py \
        --batch-glob "data/processed/b110/tfrecord_SEC*.json" \
        --out-dir data/processed/smart/per_sec/

Usage (merged):
    python tools/export_smart.py \
        --scene data/processed/b110/_merged_gangnam.json \
        --out-dir data/processed/smart/ \
        --scenario-id gangnam_merged
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Type mappings
# ---------------------------------------------------------------------------

# B110 object type string → WOMD object_type string
# WOMD enum: TYPE_UNSET=0, TYPE_VEHICLE=1, TYPE_PEDESTRIAN=2, TYPE_CYCLIST=3, TYPE_OTHER=4
OBJECT_TYPE_MAP: dict[str, str] = {
    "vehicle":    "TYPE_VEHICLE",
    "pedestrian": "TYPE_PEDESTRIAN",
    "cyclist":    "TYPE_CYCLIST",
    "other":      "TYPE_OTHER",
}

# B110 road type string → WOMD MapFeature type string
# WOMD enum: UNKNOWN=0, FREEWAY=1, SURFACE_STREET=2, BIKE_LANE=3,
#            ROAD_LINE=6, ROAD_EDGE=15, STOP_SIGN=17, CROSSWALK=18,
#            SPEED_BUMP=19, DRIVEWAY=20 (not all forks have DRIVEWAY → map to ROAD_EDGE)
ROAD_TYPE_MAP: dict[str, str] = {
    "lane":       "TYPE_LANE",
    "road_edge":  "TYPE_ROAD_EDGE",
    "road_line":  "TYPE_ROAD_LINE",
    "crosswalk":  "TYPE_CROSSWALK",
    "stop_sign":  "TYPE_STOP_SIGN",
    "driveway":   "TYPE_ROAD_EDGE",   # no DRIVEWAY in baseline WOMD; nearest match
    "speed_bump": "TYPE_SPEED_BUMP",
}

SENTINEL = -9999.0
DEFAULT_T = 91
DEFAULT_HEIGHT = 1.6
DEFAULT_LENGTH = 4.6
DEFAULT_WIDTH = 2.0


# ---------------------------------------------------------------------------
# Argparse
# ---------------------------------------------------------------------------

def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Convert B110 G2 scenario JSON → WOMD-schema JSON for SMART."
    )
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--scene", type=Path,
                      help="Input B110 scenario JSON path (single mode).")
    mode.add_argument("--batch-glob", type=str,
                      help='Glob pattern for batch mode, e.g. "data/processed/b110/tfrecord_SEC*.json".')

    p.add_argument("--out-dir", default="data/processed/smart/", type=Path,
                   help="Output directory for WOMD JSON (default: data/processed/smart/).")
    p.add_argument("--scenario-id", default=None,
                   help="Override scenario_id (single mode only); defaults to stem of --scene filename.")
    p.add_argument("--current-time-index", type=int, default=10,
                   help="Index marking the 'current' timestep (default: 10 = 1.0 s).")
    p.add_argument("--format", choices=["json", "tfrecord"], default="json",
                   help="Output format. 'tfrecord' is a stub and raises NotImplementedError.")
    return p.parse_args()


def _derive_scenario_id(scene_path: Path) -> str:
    """Derive deterministic scenario_id from filename.

    tfrecord_SEC024.json  → SEC024
    _merged_gangnam.json  → gangnam_merged
    anything_else.json    → stem
    """
    stem = scene_path.stem
    # Match tfrecord_SEC<NNN> pattern
    m = re.match(r"tfrecord_(SEC\d+)$", stem, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    # Merged file
    if stem == "_merged_gangnam":
        return "gangnam_merged"
    return stem


# ---------------------------------------------------------------------------
# Core functions
# ---------------------------------------------------------------------------

def load_b110_scene(scene_path: Path) -> dict[str, Any]:
    """Load and validate a B110 G2 scenario JSON file.

    Validates: presence of 'objects' and 'roads'; each object has non-empty
    'position' list; scene is a dict. Does not enforce exactly 91 timesteps
    since B110 clips may be shorter.

    Raises FileNotFoundError if path absent, ValueError on schema mismatch.
    """
    if not scene_path.exists():
        raise FileNotFoundError(f"Scene not found: {scene_path}")
    with open(scene_path) as f:
        try:
            scene = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Malformed JSON in {scene_path}: {e}") from e
    if not isinstance(scene, dict):
        raise ValueError(f"JSON root must be an object, got {type(scene).__name__}")
    if "objects" not in scene:
        raise ValueError("Missing required key 'objects'")
    if "roads" not in scene:
        raise ValueError("Missing required key 'roads'")
    for i, obj in enumerate(scene["objects"]):
        if not obj.get("position"):
            raise ValueError(f"objects[{i}] has empty 'position'")
    return scene


def build_tracks(scene: dict[str, Any]) -> list[dict[str, Any]]:
    """Build WOMD-style track list from scene['objects'].

    Each track: {id, object_type (WOMD string), states[T]}.
    Each state: {center_x, center_y, center_z, length, width, height,
                 heading, velocity_x, velocity_y, valid}.

    Coordinates are passed through as-is (scenario-centred metres from G2).
    sentinel −10000 positions are mapped to valid=False.

    If only 1 object exists (SDC-only B110 clip), a dummy static background
    agent is appended at (0, 0) with valid=False for all timesteps so SMART
    has >= 2 tracks.

    Type mapping: vehicle->TYPE_VEHICLE, pedestrian->TYPE_PEDESTRIAN,
    cyclist->TYPE_CYCLIST, other/unknown->TYPE_OTHER.
    """
    objects = scene.get("objects", [])
    T = max((len(o.get("position", [])) for o in objects), default=DEFAULT_T)
    T = T or DEFAULT_T

    tracks: list[dict[str, Any]] = []
    for obj in objects:
        positions = obj.get("position", [])
        headings = obj.get("heading", [0.0] * T)
        velocities = obj.get("velocity", [{"x": 0.0, "y": 0.0}] * T)
        valids = obj.get("valid", [True] * T)
        length = float(obj.get("length", DEFAULT_LENGTH))
        width = float(obj.get("width", DEFAULT_WIDTH))
        height = float(obj.get("height", DEFAULT_HEIGHT))
        obj_id = int(obj.get("id", len(tracks)))
        otype = OBJECT_TYPE_MAP.get(str(obj.get("type", "other")).lower(), "TYPE_OTHER")

        states: list[dict[str, Any]] = []
        for t in range(T):
            if t < len(positions):
                pos = positions[t]
                cx = float(pos.get("x", SENTINEL))
                cy = float(pos.get("y", SENTINEL))
                cz = float(pos.get("z", 0.0))
            else:
                cx, cy, cz = SENTINEL, SENTINEL, 0.0

            if t < len(headings):
                hdg = float(headings[t]) if headings[t] is not None else 0.0
            else:
                hdg = 0.0

            if t < len(velocities):
                vel = velocities[t]
                vx = float(vel.get("x", 0.0)) if isinstance(vel, dict) else 0.0
                vy = float(vel.get("y", 0.0)) if isinstance(vel, dict) else 0.0
            else:
                vx, vy = 0.0, 0.0

            if t < len(valids):
                raw_valid = valids[t]
            else:
                raw_valid = False

            # Sentinel check overrides valid flag
            is_sentinel = (cx < SENTINEL + 1) or (cy < SENTINEL + 1)
            valid = bool(raw_valid) and not is_sentinel

            # Clamp non-finite floats
            cx = cx if math.isfinite(cx) and not is_sentinel else 0.0
            cy = cy if math.isfinite(cy) and not is_sentinel else 0.0
            cz = cz if math.isfinite(cz) else 0.0
            hdg = hdg if math.isfinite(hdg) else 0.0
            vx = vx if math.isfinite(vx) else 0.0
            vy = vy if math.isfinite(vy) else 0.0

            states.append({
                "center_x":  cx,
                "center_y":  cy,
                "center_z":  cz,
                "length":    length,
                "width":     width,
                "height":    height,
                "heading":   hdg,
                "velocity_x": vx,
                "velocity_y": vy,
                "valid":     valid,
            })

        tracks.append({"id": obj_id, "object_type": otype, "states": states})

    # SMART requires >= 2 tracks; append dummy if only SDC present
    if len(tracks) == 1:
        dummy_states = [
            {"center_x": 0.0, "center_y": 0.0, "center_z": 0.0,
             "length": DEFAULT_LENGTH, "width": DEFAULT_WIDTH, "height": DEFAULT_HEIGHT,
             "heading": 0.0, "velocity_x": 0.0, "velocity_y": 0.0, "valid": False}
            for _ in range(T)
        ]
        tracks.append({"id": -1, "object_type": "TYPE_OTHER", "states": dummy_states})

    return tracks


def build_map_features(
    scene: dict[str, Any],
    unknown_type_counter: Counter | None = None,
) -> list[dict[str, Any]]:
    """Build WOMD-style map feature list from scene['roads'].

    For lane/road_edge/road_line/driveway: emits 'polyline' list of {x,y,z}.
    For crosswalk: emits 'polygon' list of {x,y,z} (closed ring).
    For stop_sign: emits 'position' {x,y,z} (single point).

    Filters out any polyline point with x or y equal to SENTINEL.
    Assigns sequential integer id if the road entry lacks one.

    B110->WOMD type mapping documented in ROAD_TYPE_MAP above.
    Unknown types are routed to TYPE_ROAD_EDGE with a warning counter.
    O(n) in number of roads.
    """
    features: list[dict[str, Any]] = []
    for seq_id, road in enumerate(scene.get("roads", [])):
        rtype = str(road.get("type", "unknown")).lower()
        if rtype in ROAD_TYPE_MAP:
            womd_type = ROAD_TYPE_MAP[rtype]
        else:
            womd_type = "TYPE_ROAD_EDGE"
            if unknown_type_counter is not None:
                unknown_type_counter[rtype] += 1

        fid = int(road.get("id", road.get("map_element_id", seq_id)))

        pts = [
            {"x": float(p["x"]), "y": float(p["y"]), "z": float(p.get("z", 0.0))}
            for p in road.get("geometry", [])
            if p.get("x", SENTINEL) > SENTINEL and p.get("y", SENTINEL) > SENTINEL
        ]

        if rtype == "stop_sign":
            if not pts:
                continue
            features.append({"id": fid, "type": womd_type, "position": pts[0]})
        elif rtype == "crosswalk":
            if len(pts) < 2:
                continue
            features.append({"id": fid, "type": womd_type, "polygon": pts})
        else:
            if len(pts) < 2:
                continue
            features.append({"id": fid, "type": womd_type, "polyline": pts})

    return features


def build_dynamic_map_states(scene: dict[str, Any]) -> list[dict[str, Any]]:
    """Emit one empty lane_states dict per timestep.

    B110 has no traffic light data. If scene['tl_states'] is a non-empty
    dict or list in future pipeline output, parse it here.

    Returns list of length T where T = len of first track's states, or
    DEFAULT_T (91) if no objects present.
    """
    objects = scene.get("objects", [])
    T = len(objects[0]["position"]) if objects else DEFAULT_T

    # Future: parse scene.get("tl_states", {}) into per-timestep lane states
    return [{"lane_states": []} for _ in range(T)]


def assemble_scenario(
    scene: dict[str, Any],
    scenario_id: str,
    tracks: list[dict],
    map_features: list[dict],
    dynamic_map_states: list[dict],
    current_time_index: int,
) -> dict[str, Any]:
    """Assemble the top-level WOMD scenario dict.

    Derives sdc_track_index, objects_of_interest, tracks_to_predict from
    scene['metadata']. Falls back to sdc=0, empty lists if metadata absent.
    If tracks_to_predict is absent in metadata, defaults to all non-SDC tracks
    at difficulty LEVEL_1.

    timestamps_seconds: [0.0, 0.1, ..., (T-1)*0.1]
    """
    T = len(tracks[0]["states"]) if tracks else DEFAULT_T
    assert len(dynamic_map_states) == T, (
        f"dynamic_map_states length {len(dynamic_map_states)} != T={T}"
    )

    meta = scene.get("metadata", {})
    sdc_idx = int(meta.get("sdc_track_index", 0))
    objects_of_interest = [int(x) for x in meta.get("objects_of_interest", [])]

    raw_ttp = meta.get("tracks_to_predict", None)
    if raw_ttp:
        tracks_to_predict = [
            {"track_index": int(e["track_index"]), "difficulty": int(e.get("difficulty", 1))}
            for e in raw_ttp
        ]
    else:
        tracks_to_predict = [
            {"track_index": i, "difficulty": 1}
            for i in range(len(tracks)) if i != sdc_idx
        ]

    timestamps = [round(i * 0.1, 1) for i in range(T)]

    return {
        "scenario_id":         scenario_id,
        "timestamps_seconds":  timestamps,
        "current_time_index":  current_time_index,
        "sdc_track_index":     sdc_idx,
        "objects_of_interest": objects_of_interest,
        "tracks_to_predict":   tracks_to_predict,
        "tracks":              tracks,
        "map_features":        map_features,
        "dynamic_map_states":  dynamic_map_states,
    }


def write_output(scenario: dict[str, Any], out_dir: Path, scenario_id: str) -> Path:
    """Write scenario dict to <out_dir>/<scenario_id>.json.

    Creates out_dir if missing. Returns absolute output path.
    Future proto step: parse into scenario_pb2.Scenario via json_format.Parse.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = (out_dir / f"{scenario_id}.json").resolve()
    with open(out_path, "w") as f:
        json.dump(scenario, f, indent=2, allow_nan=False)
    return out_path


def _convert_one(
    scene_path: Path,
    out_dir: Path,
    scenario_id: str | None,
    current_time_index: int,
    unknown_counter: Counter,
) -> tuple[Path, int, int, int]:
    """Convert a single scene file. Returns (out_path, n_tracks, n_map_features, T)."""
    sid = scenario_id or _derive_scenario_id(scene_path)
    scene = load_b110_scene(scene_path)
    tracks = build_tracks(scene)
    map_features = build_map_features(scene, unknown_type_counter=unknown_counter)
    dms = build_dynamic_map_states(scene)
    scenario = assemble_scenario(
        scene=scene,
        scenario_id=sid,
        tracks=tracks,
        map_features=map_features,
        dynamic_map_states=dms,
        current_time_index=current_time_index,
    )
    out_path = write_output(scenario, out_dir, sid)
    T = len(scenario["timestamps_seconds"])
    return out_path, len(tracks), len(map_features), T


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = _parse_args()

    if args.format == "tfrecord":
        raise NotImplementedError(
            "--format tfrecord is not implemented. "
            "To produce TFRecord files, first install the waymo-open-dataset package "
            "(pip install waymo-open-dataset-tf-2-12-0) and use scenario_pb2 + "
            "tf.io.TFRecordWriter to serialise each scenario dict. "
            "This is deferred as a future TODO — current output is JSON only."
        )

    out_dir = Path(args.out_dir).resolve()
    unknown_counter: Counter = Counter()

    if args.batch_glob:
        # Batch mode
        paths = sorted(Path(p) for p in glob.glob(args.batch_glob))
        if not paths:
            print(f"[export_smart] ERROR: no files matched glob: {args.batch_glob}", file=sys.stderr)
            sys.exit(1)
        print(f"[export_smart] batch mode: {len(paths)} files -> {out_dir}")
        t0 = time.time()
        results = []
        for sp in paths:
            try:
                out_path, n_tr, n_mf, T = _convert_one(
                    sp, out_dir, None, args.current_time_index, unknown_counter
                )
                results.append((sp.name, out_path, n_tr, n_mf, T))
                print(f"  {out_path.name}: n_tracks={n_tr} n_map_features={n_mf} T={T}")
            except (FileNotFoundError, ValueError, AssertionError) as e:
                print(f"  [ERROR] {sp.name}: {e}", file=sys.stderr)
        elapsed = time.time() - t0
        print(f"[export_smart] batch done: {len(results)}/{len(paths)} ok in {elapsed:.1f}s")
    else:
        # Single mode
        scene_path = Path(args.scene).resolve()
        scenario_id = args.scenario_id or _derive_scenario_id(scene_path)
        t0 = time.time()
        try:
            out_path, n_tr, n_mf, T = _convert_one(
                scene_path, out_dir, scenario_id, args.current_time_index, unknown_counter
            )
        except (FileNotFoundError, ValueError, AssertionError) as e:
            print(f"[export_smart] ERROR: {e}", file=sys.stderr)
            sys.exit(1)
        elapsed = time.time() - t0
        print(f"[export_smart] wrote {out_path}")
        print(f"[export_smart] n_tracks={n_tr}  n_map_features={n_mf}  T={T}  elapsed={elapsed:.2f}s")

    if unknown_counter:
        print(f"[export_smart] WARNING: unknown road types (mapped to TYPE_ROAD_EDGE): {dict(unknown_counter)}")
    else:
        print("[export_smart] road type histogram: all known types, no unknowns")


if __name__ == "__main__":
    main()
