# 강남 통합 맵 풀빌드 — 마스터 플랜 (월요일 2026-05-11 회수)

이 파일은 G4 pipeline-orchestrator 가 사용자(tmux-main)로부터 받은 풀빌드 명령의 단일 진실 소스입니다. 사용자는 일요일 밤까지 자율 진행을 원합니다 — 토큰 비용 무관, 품질 우선.

## 목적 한 줄
B110 정밀도로지도 SEC001 ~ SEC034 (총 34 섹션) 을 GPUDrive Waymo-style 통합 강남 맵으로 빌드하고, SMART 등 scalable multi-agent 학습용 데이터셋 + Cosmos Transfer v3 HDMap conditioning 까지 한 번에 산출. GPS 매칭과 scale 조정도 가능해야 함. AV-Simulator (`/tmp/av-simulator/`) 를 prior art 로 line-by-line 차용.

## 사이드바 에이전트
- **pane 1 / G1** hdmap-extractor — B110 shapefile → GeoJSON + aoi.json (per-SEC)
- **pane 2 / G2** scene-builder — GeoJSON → GPUDrive Waymo-style scene JSON
- **pane 3 / G3** sim-runner — GPUDrive 로드 + top-down PNG + Waymo/SMART export
- **pane 4 / G4** pipeline-orchestrator — DAG 관리, 본 문서를 따라 디스패치
- **pane 5 / G5** cosmos-hdmap-exporter — 6-cam HDMap + bbox conditioning 렌더 (NEW)

## 디스패치 컨벤션
```bash
tmux send-keys -t gpudrive:main.<idx> "<task>" Enter
tmux capture-pane -t gpudrive:main.<idx> -p | tail -80 | grep -m1 "G[1-5]-DONE:"
```
DONE 센티넬:
- G1-DONE: <summary>
- G2-DONE: <output> roads=<N> objs=<M>
- G3-DONE: <png-path>
- G4-DONE: <summary>
- G5-DONE: cosmos=<out_dir> chunks=<N> cams=7 frames=<F>

## 파이프라인 DAG

```
              ┌──► G1 SEC001 ──► G2 SEC001 ──► G3 SEC001 ─┐
              ├──► G1 SEC002 ──► G2 SEC002 ──► G3 SEC002 ─┤
G4 dispatch ──┤   ...                                      ├──► merge → _merged_gangnam.json
              └──► G1 SEC034 ──► G2 SEC034 ──► G3 SEC034 ─┘
                                                                    │
                                       ┌────────────────────────────┤
                                       ▼                            ▼
                  Waymo/SMART export (G3)              G5 Cosmos HDMap conditioning
                  data/processed/smart/                 data/processed/cosmos/_merged/
                                       │                            │
                                       └────────► tools/{gps_match.py, scale_audit.py, web_viewer.py}
                                                                    │
                                                                    ▼
                                                  logs/_merged/SUMMARY.md (handoff)
```

## 단계 0 — 준비 (G4 우선 처리)
1. `/tmp/av-simulator/` 인덱싱 → `logs/av_simulator_index.md` 작성. 다음 모듈 file:line 기록 필수:
   - `data/hdmap_loader.py` — shapefile 파서
   - `data/region_loader.py`, `data/session_scanner.py` — SECxxx 폴더 스캔
   - `data/trajectory_loader.py` — GNSS-INS 궤적
   - `core/coord_service.py` — EPSG 5179/UTM52N 변환
   - `core/types.py` — 스키마
   - `export/cosmos_v3.py` — 6-cam HDMap conditioning (G5 가 그대로 차용)
   - `web_server.py` + `frontend/` — Flask + SocketIO (web viewer 참고)
2. 모든 SEC 의 bbox 를 빠르게 스캔해 union bbox 의 중심 (lon0, lat0) 결정 → `data/processed/b110/_origin.json` 저장. 모든 G1 호출에 `--shared-origin <lon0,lat0>` 로 전달.
3. 데이터 디렉토리 생성: `data/raw/`, `data/processed/b110/`, `data/processed/smart/`, `data/processed/cosmos/`.

## 단계 1 — 34 SEC 파이프라인 (자동 반복)
각 SEC 에 대해 (SEC001 부터 SEC034 까지 차례로):
1. `tmux send-keys -t gpudrive:main.1 "extract <SEC> --shared-origin $(cat data/processed/b110/_origin.json | jq -r '.lon, .lat' | paste -sd,)" Enter`
2. G1-DONE 센티넬 폴링 (최대 600s).
3. `tmux send-keys -t gpudrive:main.2 "build scene <SEC>" Enter`
4. G2-DONE 폴링.
5. `tmux send-keys -t gpudrive:main.3 "render <SEC>" Enter`
6. G3-DONE 폴링. PNG 가 비정상이면 (e.g. <50KB) 자동 재시도 1회.
7. `logs/<SEC>/SUMMARY.md` 작성 후 다음 SEC.

실패 SEC 은 `logs/_merged/FAILED_SEC.txt` 에 추가하고 계속 진행.

## 단계 2 — 통합 맵 합성 (G4 직접)
- `data/processed/b110/<SEC>.json` 들의 `roads[]` 를 `<SEC>:<orig_id>` 네임스페이스로 통합.
- 단일 origin 사용 (단계 0 에서 결정).
- 출력: `data/processed/b110/_merged_gangnam.json`.
- AV-Simulator 의 stitching 로직 (`data/region_loader.py`, `data/session_scanner.py`) 차용 시 file:line 인용.

## 단계 3 — Waymo/SMART 학습 호환 export (G3 위임)
- `tmux send-keys -t gpudrive:main.3 "export smart" Enter`
- G3 가 `data_utils/process_waymo_files.py` 와 `data_utils/datatypes.py` 를 참고해 `_merged_gangnam.json` → SMART trainer 가 받는 Waymo-style scenario (tfrecord 또는 동등 JSON) 변환.
- 출력: `data/processed/smart/gangnam_*.tfrecord` (또는 `.json`).
- README: `data/processed/smart/README.md` 에 SMART trainer 진입점 명시.

## 단계 4 — Cosmos HDMap conditioning (G5)
- `tmux send-keys -t gpudrive:main.5 "cosmos export merged" Enter`
- G5 가 `_merged_gangnam.json` + 각 SEC GNSS trajectory 로 6-cam HDMap + bbox 렌더, 20s 청크, Cosmos Transfer v3 spec 준수.
- 출력: `data/processed/cosmos/_merged/cosmos_v3/{hdmap,bbox,combined}/<cam>/<frame>.jpg`.

## 단계 5 — 크로스컷팅 유틸 (G2, G3 분담)
G4 는 단계 1 끝나는대로 다음 작업을 G2/G3 에 분배:
- **G2 위임**: `tools/gps_match.py` (lat/lon ↔ local xy ↔ road segment 가장 가까운 점) + `tools/scale_audit.py` (scale 자동검증 + `scale_factor` config). 둘 다 통합 origin 사용.
- **G3 위임**: `tools/web_viewer.py` (Flask + SocketIO 또는 정적 leaflet 기반 top-down 뷰어. AV-Simulator `web_server.py` + `frontend/{index.html,main.js,style.css}` 참고). 클릭한 GPS 좌표 → gps_match 호출 → 매칭된 road segment 하이라이트.

각 도구 사용법은 `data/processed/b110/_merged_README.md` 에 정리.

## 단계 6 — 핸드오프 (G4 마무리)
- `logs/_merged/SUMMARY.md`: 34 SEC 빌드 상태 (✅/❌), 통합 맵 경로, SMART 데이터 경로, Cosmos 출력 경로, GPS 매칭/scale audit/web viewer 실행 명령, 알려진 결함.
- `logs/_merged/scale_audit.md`: scale 검증 결과.
- `logs/av_simulator_index.md`: 차용한 모든 코드 file:line.
- 마지막 한 줄: `G4-DONE: gangnam pipeline complete <count> SEC ok / <fail> failed`.

## 품질 가드레일
- 검증/렌더 생략 금지. 빠른 출력보다 정확한 출력.
- destructive op (rm -rf 외부, push, force-push) 금지.
- 막힌 SEC 은 skip 하되 BLOCKERS 에 명시.
- 모든 차용 코드는 출력 파일 주석 + 인덱스 둘 다에 인용.

## 추가 규칙 (2026-05-08 보강)

### MD 진행상황 지속 업데이트 (G4 의무)
- **`logs/PROGRESS.md`** 가 단일 진실 소스. SEC 별 매트릭스 + 글로벌 단계 표.
- 모든 stage 완료 (G[1-5]-DONE) 와 실패 (G[1-5]-FAIL) 마다 G4 가 즉시 PROGRESS.md 의 해당 row 를 갱신해야 함. 단순 tmux pane 출력 의존 금지.
- per-SEC `logs/<SEC>/SUMMARY.md` 도 매번 업데이트.
- 이슈/차단은 PROGRESS.md "이슈 / 차단" 표에 timestamp 와 함께 추가.

### GPUDrive 실제 로드 검증 필수
- ✅ 표기 조건 = GPUDrive Python SDK 로 실제 load 통과. 단순 JSON 생성만으로는 ⚠️.
- G3 가 SEC 렌더 후 다음 코드로 load 검증:
  ```python
  import gpudrive  # /home/youngjae/gpudrive/gpudrive/__init__.py 확인됨
  # 실제 진입점은 G3 가 data_utils/process_waymo_files.py + datatypes.py + 예시 examples/*.json 보고 결정
  ```
- 통합 맵 `_merged_gangnam.json` 도 동일 load 통과해야 G4-DONE.
- load 실패 시 PROGRESS.md "G3-load" 컬럼에 ❌, 비고에 에러 메시지.

### DONE / FAIL 센티넬 포맷
- 성공: `G<n>-DONE: <summary>` (line 시작)
- 실패: `G<n>-FAIL: <reason>` (line 시작) — 실패해도 다음 SEC 으로 진행, 누적 후 마지막에 재시도 큐 보고.
