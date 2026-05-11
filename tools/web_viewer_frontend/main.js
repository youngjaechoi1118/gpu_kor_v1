(() => {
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
