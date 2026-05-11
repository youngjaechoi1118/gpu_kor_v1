"""tools/web_viewer.py — Flask top-down viewer for the merged Gangnam scene.

Vanilla-canvas + vanilla-JS frontend (no leaflet / no GL). Renders roads,
lane edges, lane lines, crosswalks, and ego trajectories from
`data/processed/b110/_merged_gangnam.json`. Click the canvas (or use the
lat/lon form) to call `tools.gps_match.match_point`; the matched road
segment is highlighted and the distance is displayed.

Borrowed:
- /tmp/av-simulator/web_server.py:1-35 — Flask + arg parsing scaffold.
- /tmp/av-simulator/frontend/{index.html,main.js,style.css} — single-page
  layout idea (sidebar + viewport).
- tools/gps_match.py:38-103 — `_Index` / `match_point` / `reverse_match`.

Usage:
    PYTHONPATH=/home/youngjae/gpudrive/build /home/youngjae/gpudrive/.venv/bin/python \
        -m tools.web_viewer --port 8080

Endpoints:
    GET /                          → frontend HTML
    GET /main.js, /style.css       → frontend assets
    GET /api/origin                → {lon, lat, bbox_xy}
    GET /api/scene                 → slim scene JSON (roads + ego trajectories)
    GET /api/match?lat=..&lon=..   → tools.gps_match.match_point
    GET /api/match?x=..&y=..       → tools.gps_match.reverse_match
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.gps_match import _Index, match_point, reverse_match  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
PROC = REPO / "data/processed/b110"
RAW = REPO / "data/raw"
FRONTEND_DIR = REPO / "tools/web_viewer_frontend"

# Color palette mirrored on both server (for road tagging) and frontend.
ROAD_COLORS = {
    "lane":          "#5aa9ff",
    "lane_centerline": "#5aa9ff",
    "road_edge":     "#dadada",
    "road_line":     "#f0d63a",
    "lane_line":     "#f0d63a",
    "edge":          "#dadada",
    "crosswalk":     "#9bf09b",
    "stop_sign":     "#ff6f6f",
    "speed_bump":    "#ff8c00",
    "driveway":      "#9b9b9b",
    "speed_limit":   "#ff8c00",
    "default":       "#7aa0c4",
}
TRAJECTORY_COLOR = "#ff5252"


# ── Slim scene serialisation ────────────────────────────────────────────────


def build_scene(idx: _Index) -> dict:
    """Return a frontend-friendly slim scene.

    Coordinates are rounded to 0.1 m to shrink the payload (~3-5 MB → ~1 MB).
    The frontend renders strictly in local meters; the canvas pan/zoom is
    derived from `bbox_xy`.
    """
    merged_path = PROC / "_merged_gangnam.json"
    doc = json.loads(merged_path.read_text())

    bbox = doc.get("metadata", {}).get("bbox_xy", [0, 0, 1, 1])
    roads_out = []
    for r in doc.get("roads", []):
        coords = r.get("geometry") or []
        if not coords:
            continue
        # Compact: list of [x, y] pairs (drop z; 2D rendering only).
        xs_ys = [[round(p["x"], 1), round(p["y"], 1)] for p in coords]
        roads_out.append({
            "t": r.get("type", "default"),
            "i": r.get("id"),
            "s": r.get("section"),
            "c": xs_ys,
        })

    traj_out = []
    for o in doc.get("objects", []):
        pos = o.get("position") or []
        if not pos:
            continue
        valid = o.get("valid") or [True] * len(pos)
        coords = []
        for p, v in zip(pos, valid):
            if not v:
                continue
            x = p.get("x") if isinstance(p, dict) else p[0]
            y = p.get("y") if isinstance(p, dict) else p[1]
            if x is None or y is None:
                continue
            coords.append([round(float(x), 1), round(float(y), 1)])
        if len(coords) < 2:
            continue
        traj_out.append({
            "section": o.get("section"),
            "id": o.get("id"),
            "type": o.get("type"),
            "coords": coords,
        })

    return {
        "origin": {"lon": idx.lon0, "lat": idx.lat0},
        "bbox_xy": [float(v) for v in bbox],
        "n_sections": doc.get("metadata", {}).get("n_sections"),
        "section_status": doc.get("metadata", {}).get("section_status", {}),
        "roads": roads_out,
        "trajectories": traj_out,
        "road_colors": ROAD_COLORS,
        "trajectory_color": TRAJECTORY_COLOR,
    }


def build_fallback_scene(idx: _Index) -> dict:
    """If the merged JSON is missing, stitch together whatever's in
    `data/raw/SEC*/` so the viewer still renders something.
    """
    sections = sorted([d for d in RAW.iterdir() if d.is_dir() and d.name.startswith("SEC")])
    roads_out = []
    traj_out = []
    xs_all, ys_all = [], []
    for sec_dir in sections:
        for layer, t in (
            ("lanes", "lane"),
            ("road_edges", "road_edge"),
            ("lane_marks", "lane_line"),
            ("surface_marks", "crosswalk"),
        ):
            p = sec_dir / f"{layer}.geojson"
            if not p.exists():
                continue
            try:
                fc = json.loads(p.read_text())
            except Exception:
                continue
            for f in fc.get("features", []):
                geom = f.get("geometry") or {}
                gtype = geom.get("type")
                co = geom.get("coordinates") or []
                if gtype == "LineString":
                    coords = [[round(c[0], 1), round(c[1], 1)] for c in co]
                elif gtype == "Polygon":
                    coords = [[round(c[0], 1), round(c[1], 1)] for c in co[0]]
                else:
                    continue
                if len(coords) < 2:
                    continue
                roads_out.append({"t": t, "i": f.get("properties", {}).get("hdmap_id"),
                                  "s": sec_dir.name, "c": coords})
                xs_all.extend(c[0] for c in coords)
                ys_all.extend(c[1] for c in coords)
        traj_p = sec_dir / "trajectory.geojson"
        if traj_p.exists():
            try:
                fc = json.loads(traj_p.read_text())
                feat = fc["features"][0]
                co = feat["geometry"]["coordinates"]
                # Subsample to keep payload bounded
                stride = max(1, len(co) // 1500)
                coords = [[round(c[0], 1), round(c[1], 1)] for c in co[::stride]]
                traj_out.append({"section": sec_dir.name, "type": "vehicle",
                                 "id": feat.get("properties", {}).get("track_id"),
                                 "coords": coords})
            except Exception:
                pass

    if xs_all and ys_all:
        bbox = [min(xs_all), min(ys_all), max(xs_all), max(ys_all)]
    else:
        bbox = [-100.0, -100.0, 100.0, 100.0]

    return {
        "origin": {"lon": idx.lon0, "lat": idx.lat0},
        "bbox_xy": bbox,
        "n_sections": len(sections),
        "section_status": {},
        "roads": roads_out,
        "trajectories": traj_out,
        "road_colors": ROAD_COLORS,
        "trajectory_color": TRAJECTORY_COLOR,
        "fallback": True,
    }


# ── Server ─────────────────────────────────────────────────────────────────


def serve(port: int):
    try:
        from flask import Flask, jsonify, request, send_from_directory, Response
    except ImportError:
        print("flask not installed; install with: "
              "/home/youngjae/gpudrive/.venv/bin/pip3 install flask",
              file=sys.stderr)
        sys.exit(1)

    write_frontend()  # idempotent; ensures latest assets on disk

    merged_path = PROC / "_merged_gangnam.json"
    if merged_path.exists():
        idx = _Index(merged_path)
        scene = build_scene(idx)
        scene_source = str(merged_path)
    else:
        # Build a stub Index so /api/match still works; it will use raw lanes.
        # If `_origin.json` is missing we fall back to the stub origin in tools/_origin.py.
        print(f"[viewer] WARN: {merged_path} missing — falling back to data/raw/")
        from tools._origin import load_shared_origin
        lon0, lat0 = load_shared_origin(REPO)
        # Build a barebones _Index from the fallback scene roads
        idx = _make_fallback_index(lon0, lat0)
        scene = build_fallback_scene(idx)
        scene_source = "data/raw/SEC*/"

    scene_bytes = json.dumps(scene, ensure_ascii=False).encode("utf-8")
    scene_gz = gzip.compress(scene_bytes, compresslevel=6)
    print(f"[viewer] scene cached: {len(scene_bytes):,}B raw / {len(scene_gz):,}B gz "
          f"(roads={len(scene['roads'])} trajectories={len(scene['trajectories'])}) "
          f"source={scene_source}")

    app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")

    @app.route("/")
    def index():
        return send_from_directory(str(FRONTEND_DIR), "index.html")

    @app.route("/main.js")
    def main_js():
        return send_from_directory(str(FRONTEND_DIR), "main.js")

    @app.route("/style.css")
    def style_css():
        return send_from_directory(str(FRONTEND_DIR), "style.css")

    @app.route("/api/origin")
    def api_origin():
        return jsonify({"lon": idx.lon0, "lat": idx.lat0, "bbox_xy": getattr(idx, "bbox", None)})

    @app.route("/api/scene")
    def api_scene():
        accept = request.headers.get("Accept-Encoding", "")
        body = scene_gz if "gzip" in accept else scene_bytes
        resp = Response(body, mimetype="application/json")
        resp.headers["Content-Length"] = str(len(body))
        if "gzip" in accept:
            resp.headers["Content-Encoding"] = "gzip"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/api/match")
    def api_match():
        lat = request.args.get("lat", type=float)
        lon = request.args.get("lon", type=float)
        x = request.args.get("x", type=float)
        y = request.args.get("y", type=float)
        if lat is not None and lon is not None:
            res = match_point(lon, lat, idx)
        elif x is not None and y is not None:
            res = reverse_match(x, y, idx)
        else:
            return jsonify({"error": "supply lat&lon or x&y"}), 400
        return jsonify(res)

    print(f"[viewer] listening on http://0.0.0.0:{port}/  (open in browser)")
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


def _make_fallback_index(lon0: float, lat0: float):
    """When `_merged_gangnam.json` is missing, build an index over whatever
    raw lanes we have so /api/match still returns sensible answers.
    """
    import numpy as np
    from pyproj import Transformer
    from scipy.spatial import cKDTree

    class _StubIdx:
        pass

    stub = _StubIdx()
    stub.lon0 = lon0
    stub.lat0 = lat0
    stub._fwd = Transformer.from_crs("EPSG:4326", "EPSG:5179", always_xy=True)
    stub._inv = Transformer.from_crs("EPSG:5179", "EPSG:4326", always_xy=True)
    stub.e0, stub.n0 = stub._fwd.transform(lon0, lat0)
    pts, meta = [], []
    for sec_dir in sorted(RAW.glob("SEC*")):
        p = sec_dir / "lanes.geojson"
        if not p.exists():
            continue
        fc = json.loads(p.read_text())
        for f in fc.get("features", []):
            geom = f.get("geometry") or {}
            if geom.get("type") != "LineString":
                continue
            for c in geom["coordinates"]:
                pts.append([c[0], c[1]])
                meta.append({"road_id": f.get("properties", {}).get("hdmap_id"),
                             "type": "lane", "section": sec_dir.name,
                             "z": c[2] if len(c) > 2 else 0.0})
    if not pts:
        # Last-resort: a single dummy point at origin
        pts = [[0.0, 0.0]]
        meta = [{"road_id": "stub", "type": "stub", "section": None, "z": 0.0}]
    stub.points = np.asarray(pts, dtype=float)
    stub.meta = meta
    stub.tree = cKDTree(stub.points)
    stub.bbox = [
        float(stub.points[:, 0].min()), float(stub.points[:, 1].min()),
        float(stub.points[:, 0].max()), float(stub.points[:, 1].max()),
    ]

    def _wgs84_to_local(lon, lat):
        e, n = stub._fwd.transform(lon, lat)
        return e - stub.e0, n - stub.n0

    def _local_to_wgs84(x, y):
        return stub._inv.transform(stub.e0 + x, stub.n0 + y)

    def _match(x, y, k=5):
        dists, idxs = stub.tree.query([x, y], k=min(k, len(stub.points)))
        if k == 1 or not hasattr(dists, "__len__"):
            dists, idxs = [float(dists)], [int(idxs)]
        else:
            dists = [float(d) for d in dists]
            idxs = [int(i) for i in idxs]
        nearest = stub.meta[idxs[0]]
        np_pt = stub.points[idxs[0]]
        lon, lat = _local_to_wgs84(np_pt[0], np_pt[1])
        return {
            "input_xy": [round(float(x), 3), round(float(y), 3)],
            "matched_xy": [round(float(np_pt[0]), 3), round(float(np_pt[1]), 3)],
            "matched_lonlat": [round(lon, 7), round(lat, 7)],
            "distance_m": round(dists[0], 3),
            "z_m": round(nearest["z"], 3),
            "road_id": nearest["road_id"],
            "road_type": nearest["type"],
            "section": nearest["section"],
            "k_nearest": [
                {"d_m": round(d, 3),
                 "road_id": stub.meta[i]["road_id"],
                 "type": stub.meta[i]["type"],
                 "section": stub.meta[i]["section"]}
                for d, i in zip(dists, idxs)
            ],
        }

    stub.wgs84_to_local = _wgs84_to_local
    stub.local_to_wgs84 = _local_to_wgs84
    stub.match = _match
    return stub


# ── Frontend assets ────────────────────────────────────────────────────────


def write_frontend():
    FRONTEND_DIR.mkdir(parents=True, exist_ok=True)
    (FRONTEND_DIR / "index.html").write_text(_HTML)
    (FRONTEND_DIR / "main.js").write_text(_JS)
    (FRONTEND_DIR / "style.css").write_text(_CSS)


_HTML = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>강남 GPUDrive 통합 맵 — top-down</title>
<link rel="stylesheet" href="style.css" />
</head>
<body>
<div id="loading">
  <div class="loading-card">
    <div class="loading-title">강남 통합 맵 로딩 중…</div>
    <div class="loading-status" id="loading-status">scene 다운로드 시작</div>
    <progress id="loading-progress" value="0" max="100"></progress>
  </div>
</div>

<aside id="sidebar">
  <h1>강남 GPUDrive top-down</h1>
  <p class="muted">B110 SEC001..SEC034 — merged Gangnam scene.</p>

  <h2>GPS 좌표 매칭</h2>
  <form id="match-form" autocomplete="off">
    <label>lat <input id="in-lat" type="number" step="0.000001" placeholder="37.499640" /></label>
    <label>lon <input id="in-lon" type="number" step="0.000001" placeholder="127.074659" /></label>
    <button type="submit">match</button>
  </form>
  <p class="muted small">또는 캔버스를 클릭하세요.</p>

  <div id="info">
    <em>아직 매칭 결과 없음.</em>
  </div>

  <h2>레이어</h2>
  <ul id="layers"></ul>

  <h2>섹션 상태</h2>
  <ul id="section-list" class="small"></ul>
</aside>

<canvas id="canvas"></canvas>
<div id="hud">
  <div><b>줌</b> 휠 / pinch</div>
  <div><b>팬</b> 드래그</div>
  <div><b>매치</b> 클릭</div>
  <div><b>리셋</b> 더블 클릭</div>
  <div id="hud-cursor"></div>
</div>
<script src="main.js"></script>
</body>
</html>
"""


_CSS = """* { box-sizing: border-box; }
html, body { margin: 0; height: 100%; font-family: ui-sans-serif, system-ui, sans-serif;
             background: #0a0e18; color: #d8e2f0; }

#canvas { position: absolute; top: 0; left: 0; width: 100%; height: 100%;
          background: linear-gradient(180deg, #0a0e18 0%, #07101e 100%); }

#sidebar { position: absolute; top: 0; right: 0; width: 320px; height: 100vh;
           padding: 16px 18px; background: rgba(13, 19, 32, 0.92);
           border-left: 1px solid #1d2a44; overflow-y: auto;
           backdrop-filter: blur(6px); z-index: 4; }
#sidebar h1 { font-size: 17px; margin: 0 0 4px; color: #6ee7ff; }
#sidebar h2 { font-size: 13px; margin: 16px 0 6px; color: #ffd28a;
              text-transform: uppercase; letter-spacing: 0.04em; }
#sidebar p, #sidebar ul, #sidebar form { font-size: 13px; line-height: 1.5; }
#sidebar p.muted { color: #9aa6bb; margin: 0 0 8px; }
#sidebar p.small { font-size: 11px; opacity: 0.6; }
#sidebar .small { font-size: 11px; }

#match-form { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; align-items: end; }
#match-form button { grid-column: span 2; padding: 6px 10px; cursor: pointer;
                     background: #1f4068; color: #fff; border: 1px solid #6ee7ff;
                     border-radius: 4px; }
#match-form label { display: flex; flex-direction: column; font-size: 11px; color: #9aa6bb; }
#match-form input { background: #07101e; color: #d8e2f0; border: 1px solid #2a3a5a;
                    padding: 6px; border-radius: 3px; font: inherit; }

#info { background: #07101e; padding: 8px; border: 1px solid #1d2a44;
        border-radius: 4px; min-height: 60px; font-size: 12px; word-break: break-all; }
.kv { display: flex; gap: 6px; padding: 1px 0; }
.kv b { color: #ffd28a; min-width: 88px; font-weight: 500; }

#layers { list-style: none; padding: 0; margin: 0; }
#layers li { display: flex; align-items: center; gap: 6px; padding: 2px 0; cursor: pointer;
             user-select: none; }
#layers li.off { opacity: 0.35; }
#layers .swatch { width: 12px; height: 4px; border-radius: 2px; }

#section-list { list-style: none; padding: 0; margin: 0; max-height: 220px;
                overflow-y: auto; columns: 2; }
#section-list li { font-variant-numeric: tabular-nums; padding-right: 6px; }

#hud { position: fixed; left: 16px; bottom: 16px; padding: 8px 12px;
       background: rgba(13, 19, 32, 0.85); border: 1px solid #1d2a44;
       border-radius: 6px; font-size: 12px; line-height: 1.6;
       color: #9aa6bb; z-index: 3; }
#hud b { color: #ffd28a; margin-right: 4px; }
#hud-cursor { color: #6ee7ff; margin-top: 4px; font-variant-numeric: tabular-nums; }

#loading { position: fixed; inset: 0; background: rgba(7, 16, 30, 0.95);
           display: flex; align-items: center; justify-content: center; z-index: 99;
           transition: opacity 0.3s ease; }
.loading-card { background: #0e1729; padding: 28px 32px; border-radius: 8px;
                border: 1px solid #1d2a44; min-width: 320px; }
.loading-title { font-size: 16px; color: #6ee7ff; margin-bottom: 12px; }
.loading-status { font-size: 12px; color: #9aa6bb; margin-bottom: 8px;
                  font-variant-numeric: tabular-nums; }
#loading-progress { width: 100%; height: 8px; }
"""


_JS = r"""(() => {
  'use strict';

  const canvas = document.getElementById('canvas');
  const ctx = canvas.getContext('2d');
  const hudCursor = document.getElementById('hud-cursor');
  const info = document.getElementById('info');
  const sectionList = document.getElementById('section-list');
  const layersUL = document.getElementById('layers');
  const loadingDiv = document.getElementById('loading');
  const loadingStatus = document.getElementById('loading-status');
  const loadingProgress = document.getElementById('loading-progress');

  // ── State ────────────────────────────────────────────────────────────────
  const state = {
    scene: null,
    layerVisible: {},
    view: { tx: 0, ty: 0, scale: 1.0 },  // canvas pixels per local meter
    bbox: [-1, -1, 1, 1],
    dpr: window.devicePixelRatio || 1,
    matched: null,
    clicked: null,
    needsRender: false,
  };

  // ── Loading w/ progress ──────────────────────────────────────────────────
  async function fetchSceneWithProgress() {
    const t0 = performance.now();
    const resp = await fetch('/api/scene', { headers: { 'Accept-Encoding': 'gzip' } });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const ce = resp.headers.get('Content-Encoding');
    const total = parseInt(resp.headers.get('Content-Length') || '0', 10);
    const reader = resp.body.getReader();
    let received = 0;
    const chunks = [];
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      chunks.push(value);
      received += value.length;
      const pct = total ? Math.round(received / total * 100) : 0;
      loadingProgress.value = pct;
      loadingStatus.textContent = total
        ? `scene ${ce === 'gzip' ? 'gzip ' : ''}${(received/1024).toFixed(0)}/${(total/1024).toFixed(0)} kB (${pct}%)`
        : `scene ${(received/1024).toFixed(0)} kB`;
      await new Promise(r => setTimeout(r, 0));
    }
    const buf = new Uint8Array(received);
    let off = 0;
    for (const c of chunks) { buf.set(c, off); off += c.length; }
    loadingStatus.textContent = `scene 파싱 (${(received/1024/1024).toFixed(2)} MB)…`;
    await new Promise(r => setTimeout(r, 0));
    const text = new TextDecoder('utf-8').decode(buf);
    const parsed = JSON.parse(text);
    const t1 = performance.now();
    loadingStatus.textContent = `${parsed.roads.length} roads, ${parsed.trajectories.length} trajectories (${(t1-t0).toFixed(0)} ms)`;
    return parsed;
  }

  function dismissLoader() {
    loadingDiv.style.opacity = 0;
    setTimeout(() => loadingDiv.style.display = 'none', 320);
  }

  // ── Layer toggles ────────────────────────────────────────────────────────
  function buildLayerControls() {
    const types = new Set();
    for (const r of state.scene.roads) types.add(r.t);
    for (const t of types) state.layerVisible[t] = true;
    state.layerVisible.trajectory = true;
    layersUL.innerHTML = '';
    const ordered = [...types].sort();
    ordered.push('trajectory');
    for (const t of ordered) {
      const li = document.createElement('li');
      li.dataset.layer = t;
      const sw = document.createElement('span');
      sw.className = 'swatch';
      sw.style.background = (t === 'trajectory'
        ? state.scene.trajectory_color
        : (state.scene.road_colors[t] || state.scene.road_colors.default));
      const lbl = document.createElement('span');
      lbl.textContent = t;
      li.appendChild(sw);
      li.appendChild(lbl);
      li.onclick = () => {
        state.layerVisible[t] = !state.layerVisible[t];
        li.classList.toggle('off', !state.layerVisible[t]);
        requestRender();
      };
      layersUL.appendChild(li);
    }
  }

  function buildSectionList() {
    const status = state.scene.section_status || {};
    sectionList.innerHTML = '';
    const secs = Object.keys(status);
    if (!secs.length) {
      const li = document.createElement('li');
      li.textContent = '(no merged status)';
      sectionList.appendChild(li);
      return;
    }
    for (const sec of secs.sort()) {
      const li = document.createElement('li');
      const ok = status[sec] === 'ok';
      li.textContent = `${sec} ${ok ? '✓' : '·'}`;
      li.style.color = ok ? '#9bf09b' : '#ffae6f';
      sectionList.appendChild(li);
    }
  }

  // ── Camera math ──────────────────────────────────────────────────────────
  function fitToBBox() {
    const [xmin, ymin, xmax, ymax] = state.bbox;
    const Wfull = canvas.clientWidth;
    const W = Math.max(1, Wfull - 320);          // viewport carve-out for sidebar
    const H = canvas.clientHeight;
    const pad = 30;
    const sx = (W - 2 * pad) / Math.max(1, xmax - xmin);
    const sy = (H - 2 * pad) / Math.max(1, ymax - ymin);
    const s = Math.min(sx, sy);
    const cx = 0.5 * (xmin + xmax);
    const cy = 0.5 * (ymin + ymax);
    state.view.scale = s;
    state.view.tx = W / 2 - s * cx;              // center horizontally in viewport
    state.view.ty = H / 2 + s * cy;              // y axis flipped (canvas y grows down)
    requestRender();
  }

  function localToCanvas(x, y) {
    return [state.view.tx + x * state.view.scale,
            state.view.ty - y * state.view.scale];
  }

  function canvasToLocal(px, py) {
    return [(px - state.view.tx) / state.view.scale,
            (state.view.ty - py) / state.view.scale];
  }

  // ── Render ───────────────────────────────────────────────────────────────
  function resizeCanvas() {
    const dpr = state.dpr;
    canvas.width = Math.floor(window.innerWidth * dpr);
    canvas.height = Math.floor(window.innerHeight * dpr);
    canvas.style.width = window.innerWidth + 'px';
    canvas.style.height = window.innerHeight + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    requestRender();
  }

  function requestRender() {
    if (state.needsRender) return;
    state.needsRender = true;
    requestAnimationFrame(() => {
      state.needsRender = false;
      render();
    });
  }

  function render() {
    const W = canvas.clientWidth;
    const H = canvas.clientHeight;
    ctx.clearRect(0, 0, W, H);

    // Background grid every 100m
    ctx.strokeStyle = 'rgba(110, 231, 255, 0.06)';
    ctx.lineWidth = 1;
    const grid = 100;
    const [xmin, ymin] = canvasToLocal(0, H);
    const [xmax, ymax] = canvasToLocal(W, 0);
    ctx.beginPath();
    for (let x = Math.floor(xmin / grid) * grid; x < xmax; x += grid) {
      const [px,] = localToCanvas(x, 0);
      ctx.moveTo(px, 0); ctx.lineTo(px, H);
    }
    for (let y = Math.floor(ymin / grid) * grid; y < ymax; y += grid) {
      const [, py] = localToCanvas(0, y);
      ctx.moveTo(0, py); ctx.lineTo(W, py);
    }
    ctx.stroke();

    const { scene, view } = state;
    const colors = scene.road_colors;

    // Roads grouped by type for one stroke style each
    const buckets = {};
    for (const r of scene.roads) {
      if (!state.layerVisible[r.t]) continue;
      (buckets[r.t] ||= []).push(r);
    }
    const orderedTypes = Object.keys(buckets).sort((a, b) => {
      // Edges first, then lanes, then lines on top
      const score = { road_edge: 0, edge: 0, driveway: 1, lane: 2,
                      lane_centerline: 2, road_line: 3, lane_line: 3,
                      crosswalk: 4, stop_sign: 5, speed_bump: 5 };
      return (score[a] ?? 9) - (score[b] ?? 9);
    });
    for (const t of orderedTypes) {
      ctx.strokeStyle = colors[t] || colors.default;
      ctx.lineWidth = (t === 'lane' || t === 'lane_centerline') ? 1.0 : 1.4;
      ctx.globalAlpha = (t === 'lane' || t === 'lane_centerline') ? 0.85 : 0.95;
      ctx.beginPath();
      for (const r of buckets[t]) {
        const c = r.c;
        const [x0, y0] = localToCanvas(c[0][0], c[0][1]);
        ctx.moveTo(x0, y0);
        for (let i = 1; i < c.length; i++) {
          const [x, y] = localToCanvas(c[i][0], c[i][1]);
          ctx.lineTo(x, y);
        }
      }
      ctx.stroke();
    }

    // Trajectories
    if (state.layerVisible.trajectory) {
      ctx.strokeStyle = scene.trajectory_color;
      ctx.lineWidth = 1.6;
      ctx.globalAlpha = 0.85;
      ctx.beginPath();
      for (const tr of scene.trajectories) {
        const c = tr.coords;
        if (c.length < 2) continue;
        const [x0, y0] = localToCanvas(c[0][0], c[0][1]);
        ctx.moveTo(x0, y0);
        for (let i = 1; i < c.length; i++) {
          const [x, y] = localToCanvas(c[i][0], c[i][1]);
          ctx.lineTo(x, y);
        }
      }
      ctx.stroke();
    }

    ctx.globalAlpha = 1.0;

    // Click marker + matched highlight
    if (state.clicked) {
      const [px, py] = localToCanvas(state.clicked[0], state.clicked[1]);
      ctx.fillStyle = '#ff5252';
      ctx.beginPath(); ctx.arc(px, py, 6, 0, Math.PI * 2); ctx.fill();
    }
    if (state.matched && state.matched.matched_xy) {
      const [px, py] = localToCanvas(state.matched.matched_xy[0], state.matched.matched_xy[1]);
      ctx.strokeStyle = '#ffeb3b';
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(px, py, 10, 0, Math.PI * 2); ctx.stroke();

      if (state.clicked) {
        const [a, b] = localToCanvas(state.clicked[0], state.clicked[1]);
        const [c, d] = localToCanvas(state.matched.matched_xy[0], state.matched.matched_xy[1]);
        ctx.strokeStyle = 'rgba(255, 235, 59, 0.8)';
        ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(a, b); ctx.lineTo(c, d); ctx.stroke();
        ctx.setLineDash([]);
      }
    }
  }

  // ── Interaction ──────────────────────────────────────────────────────────
  let dragging = null;
  canvas.addEventListener('mousedown', e => {
    if (e.button !== 0) return;
    dragging = { px: e.clientX, py: e.clientY, tx: state.view.tx, ty: state.view.ty, moved: 0 };
  });
  canvas.addEventListener('mousemove', e => {
    const [lx, ly] = canvasToLocal(e.clientX, e.clientY);
    hudCursor.textContent = `x=${lx.toFixed(1)}m  y=${ly.toFixed(1)}m`;
    if (dragging) {
      state.view.tx = dragging.tx + (e.clientX - dragging.px);
      state.view.ty = dragging.ty + (e.clientY - dragging.py);
      dragging.moved += Math.hypot(e.clientX - dragging.px, e.clientY - dragging.py);
      requestRender();
    }
  });
  canvas.addEventListener('mouseup', async e => {
    const wasDrag = dragging && dragging.moved > 4;
    dragging = null;
    if (wasDrag) return;
    if (e.clientX > window.innerWidth - 320) return;  // ignore sidebar
    const [lx, ly] = canvasToLocal(e.clientX, e.clientY);
    await runMatchByLocal(lx, ly);
  });
  canvas.addEventListener('dblclick', () => fitToBBox());

  canvas.addEventListener('wheel', e => {
    e.preventDefault();
    const [lx, ly] = canvasToLocal(e.clientX, e.clientY);
    const factor = Math.exp(-e.deltaY * 0.0015);
    state.view.scale *= factor;
    // Re-anchor so the cursor stays over (lx, ly)
    const [px, py] = localToCanvas(lx, ly);
    state.view.tx += (e.clientX - px);
    state.view.ty += (e.clientY - py);
    requestRender();
  }, { passive: false });

  document.getElementById('match-form').addEventListener('submit', async e => {
    e.preventDefault();
    const lat = parseFloat(document.getElementById('in-lat').value);
    const lon = parseFloat(document.getElementById('in-lon').value);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
      info.innerHTML = '<em>유효한 lat/lon 을 입력하세요.</em>';
      return;
    }
    await runMatchByLatLon(lat, lon);
  });

  async function runMatchByLatLon(lat, lon) {
    const r = await fetch(`/api/match?lat=${lat}&lon=${lon}`);
    const m = await r.json();
    state.matched = m;
    state.clicked = m.input_xy ? [m.input_xy[0], m.input_xy[1]] : null;
    renderInfo(m, { lat, lon });
    requestRender();
  }

  async function runMatchByLocal(x, y) {
    const r = await fetch(`/api/match?x=${x}&y=${y}`);
    const m = await r.json();
    state.matched = m;
    state.clicked = [x, y];
    const ll = m.input_lonlat;
    renderInfo(m, ll ? { lat: ll[1], lon: ll[0] } : null);
    requestRender();
  }

  function renderInfo(m, input) {
    const rows = [];
    if (input) {
      rows.push(['입력 lat/lon', `${input.lat.toFixed(6)}, ${input.lon.toFixed(6)}`]);
    }
    rows.push(['입력 x/y (m)', m.input_xy ? `${m.input_xy[0]}, ${m.input_xy[1]}` : '-']);
    rows.push(['매치 x/y (m)', m.matched_xy ? `${m.matched_xy[0]}, ${m.matched_xy[1]}` : '-']);
    rows.push(['매치 lat/lon', m.matched_lonlat ? `${m.matched_lonlat[1].toFixed(6)}, ${m.matched_lonlat[0].toFixed(6)}` : '-']);
    rows.push(['거리', `${m.distance_m} m`]);
    rows.push(['도로 ID', `${m.road_id ?? '-'}`]);
    rows.push(['유형', `${m.road_type ?? '-'}`]);
    rows.push(['섹션', `${m.section ?? '-'}`]);
    info.innerHTML = rows.map(([k, v]) => `<div class='kv'><b>${k}</b><span>${v}</span></div>`).join('');
  }

  // ── Boot ─────────────────────────────────────────────────────────────────
  window.addEventListener('resize', resizeCanvas);
  resizeCanvas();

  fetchSceneWithProgress().then(scene => {
    state.scene = scene;
    state.bbox = scene.bbox_xy;
    buildLayerControls();
    buildSectionList();
    fitToBBox();
    requestRender();
    setTimeout(dismissLoader, 200);
  }).catch(err => {
    loadingStatus.textContent = `로딩 실패: ${err.message}`;
    console.error(err);
  });
})();
"""


def _cli() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--scaffold-only", action="store_true",
                    help="write frontend files but don't start the server")
    args = ap.parse_args()
    write_frontend()
    if args.scaffold_only:
        print(f"# wrote frontend to {FRONTEND_DIR}")
        return 0
    serve(args.port)
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
