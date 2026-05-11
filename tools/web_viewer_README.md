# `tools/web_viewer.py` — 강남 통합 맵 top-down 뷰어

`data/processed/b110/_merged_gangnam.json`(B110 SEC001..SEC034 합쳐진 맵)을
브라우저 캔버스로 보여주고, GPS 좌표를 가까운 도로 세그먼트와 매칭한다.

## Quick start

```bash
# .venv 에 flask + pyproj + scipy 가 있어야 함 (없으면 다음으로 설치)
/home/youngjae/gpudrive/.venv/bin/pip3 install flask pyproj scipy

# 띄우기
PYTHONPATH=/home/youngjae/gpudrive/build \
    /home/youngjae/gpudrive/.venv/bin/python -m tools.web_viewer --port 8080
# 또는 venv 활성 후
source /home/youngjae/gpudrive/.venv/bin/activate
export PYTHONPATH=/home/youngjae/gpudrive/build
python -m tools.web_viewer --port 8080
```

브라우저에서 `http://localhost:8080/` 열면 강남 맵이 뜬다 (초기 로딩 7 MB
gzip / 30 MB raw).

스카폴드만 갱신하고 서버는 안 띄우려면:

```bash
python -m tools.web_viewer --scaffold-only
```

## 화면 구성

```
┌──────────────────────────────────────────┬─────────────────────┐
│                                          │ ▣ 강남 GPUDrive top-down │
│         <canvas top-down>                │                     │
│  · 회색 100 m 그리드                      │ 📍 GPS 매칭 폼     │
│  · 차선 (lane / lane_centerline)         │   lat / lon 입력    │
│  · 도로 가장자리 (road_edge)              │                     │
│  · 차선 표지 (lane_line / road_line)      │ ℹ︎ info 박스 (입력  │
│  · 횡단보도 (crosswalk)                   │   x/y, 매치 lat/lon, │
│  · 진출입로 (driveway)                    │   거리, 도로 ID,    │
│  · 정지선 / 과속방지턱 등 표지            │   유형, 섹션)       │
│  · ego trajectory (빨강)                  │                     │
│                                          │ 🎚 레이어 토글       │
│  • 클릭 → /api/match                      │ 📋 섹션 상태 (34)   │
└──────────────────────────────────────────┴─────────────────────┘
HUD: 줌(휠) · 팬(드래그) · 매치(클릭) · 리셋(더블클릭)
```

레이어 토글은 사이드바의 색상 점을 클릭. trajectory 도 같은 방식으로 끄고 켤 수 있다.

## API

| route | 설명 |
|---|---|
| `GET /` | `index.html` |
| `GET /main.js`, `/style.css` | 프런트엔드 자산 |
| `GET /api/origin` | `{ lon, lat, bbox_xy }` |
| `GET /api/scene` | 슬림 씬 (`roads`, `trajectories`, `road_colors`, …). gzip 자동 |
| `GET /api/match?lat=&lon=` | `tools.gps_match.match_point(lon, lat)` |
| `GET /api/match?x=&y=` | `tools.gps_match.reverse_match(x, y)` (로컬 m) |

`/api/scene` 응답 schema:

```jsonc
{
  "origin":   { "lon": 127.0746..., "lat": 37.4996... },
  "bbox_xy":  [xmin, ymin, xmax, ymax],          // 로컬 m
  "n_sections": 34,
  "section_status": { "SEC001": "ok", ... },
  "roads": [
    {
      "t": "lane" | "road_edge" | "road_line" | "crosswalk" | "driveway" | ...,
      "i": <int>,                                 // road_id
      "s": "SEC001",                              // 섹션
      "c": [[x, y], ...]                          // 0.1 m 정밀도
    }, ...
  ],
  "trajectories": [
    { "section": "SEC001", "id": 1, "type": "vehicle", "coords": [[x,y], ...] }, ...
  ],
  "road_colors": { "lane": "#5aa9ff", ... },
  "trajectory_color": "#ff5252"
}
```

## 프론트엔드 동작 요약

`tools/web_viewer_frontend/main.js` 는 vanilla JS + `<canvas>` 만 사용한다.

- **로딩**: `fetch('/api/scene')` 의 `ReadableStream` 으로 진행률을 읽어 카드의
  `<progress>` 에 표시 (`scene gzip 1234/7058 kB (17%)` 식으로). 다운로드가 끝나면
  파싱 단계도 별도 메시지로 안내한 뒤 카드를 fade-out.
- **렌더**: 화면에 보이는 영역만 100 m 그리드로 깔고, 도로는 종류별로 한 번씩
  `ctx.beginPath` → `stroke` 로 그어 5만+ 세그먼트도 60 fps 로 처리.
- **줌**: 휠 → 커서 위치를 앵커로 `Math.exp(-deltaY * 0.0015)` 배율 적용.
- **팬**: 좌클릭 드래그.
- **매치**:
  - 캔버스 클릭 (드래그가 4 px 미만일 때만) → `canvasToLocal` → `/api/match?x=&y=`.
  - 사이드바 폼의 lat/lon 입력 → `/api/match?lat=&lon=`.
  - 응답 좌표를 노란 원 + 점선으로 표시, info 박스에 거리/도로 ID/섹션을 채움.
- **레이어 토글**: `state.layerVisible` 딕셔너리로 도로 종류별/궤적 on/off.
- **리셋**: 캔버스 더블클릭 → `fitToBBox()`.

## 데이터 의존성

기본 시나리오: `data/processed/b110/_merged_gangnam.json`이 있어야 풀 강남 맵.

해당 파일이 없으면 자동으로 `data/raw/SEC*/{lanes,road_edges,lane_marks,
surface_marks,trajectory}.geojson` 를 모아서 폴백 씬을 만든다 (G2 가 아직 안 돈
초기 단계에서도 viewer 가 뜨도록). 응답에 `"fallback": true` 가 붙는다.

`/api/match` 도 같은 폴백 인덱스를 사용한다 — 거리/근방 K 도로 답이 같은 형식
(`tools/gps_match._Index.match()`)으로 돌아온다.

## 빌린 코드 출처

- `/tmp/av-simulator/web_server.py:1-35` — Flask + 인자 파싱 골격.
- `/tmp/av-simulator/frontend/{index.html,main.js,style.css}` — 단일 페이지
  (사이드바 + 뷰포트) 레이아웃 패턴. ModernGL/EGL 스트리밍 부분은 빼고
  `<canvas>` 직접 그리기로 단순화 (per `logs/av_simulator_index.md` §"Web viewer").
- `tools/gps_match.py:38-103` — `_Index` / `match_point` / `reverse_match`
  (KDTree + EPSG:4326↔EPSG:5179 transformer).
- `tools/_origin.py:23-33` — 공유 origin 로딩 (없으면 stub `(127.0747, 37.4996)`).

## 환경

`logs/ENVIRONMENT.md` 의 GPUDrive 환경 규칙을 따른다:

- 인터프리터: `/home/youngjae/gpudrive/.venv/bin/python` (Python 3.11.5)
- `PYTHONPATH=/home/youngjae/gpudrive/build` (madrona import 용; viewer 자체는
  안 쓰지만 같은 venv 의 다른 GPUDrive 도구와 일관성 있게 유지).
- 추가 패키지: `flask`, `pyproj`, `scipy` (이미 설치됨).

## 트러블슈팅

| 증상 | 원인 / 해결 |
|---|---|
| `ModuleNotFoundError: No module named 'flask'` | `.venv/bin/pip3 install flask pyproj scipy` |
| `flask` 는 OK 인데 `gps_match` import 가 실패 | `pyproj` 또는 `scipy` 미설치. 위 줄로 같이 설치. |
| `scene 다운로드 시작` 에서 멈춤 | `data/processed/b110/_merged_gangnam.json` 미존재. 폴백 자동 동작이지만 큰 raw set 도 없으면 빈 씬. `data/raw/SEC*/` 가 있는지 확인. |
| 빈 캔버스 (회색만) | bbox 가 비정상 (`fallback`+raw 도 없음). `/api/origin` 으로 bbox 확인. |
| 매칭 결과가 항상 한 섹션만 | merged 파일 갱신 안 된 상태. 폴백 인덱스는 lane 만 보므로 `_merged_gangnam.json` 다시 빌드 권장. |
