# GPUDrive × B110 정밀도로지도 — Multi-Agent Workspace

목표: `/home/youngjae/Downloads/(B110)정밀도로지도_서울특별시_강남구 (4)` HD-Map + GNSS-INS 데이터를 **GPUDrive**가 로드 가능한 Waymo-style scene JSON으로 변환하고, top-down 시각화로 검증한다.

## 레이아웃

```
┌──────────────────────────┬───────────────────┐
│                          │ G1 hdmap-extractor│ ← B110 shp → GeoJSON
│                          ├───────────────────┤
│                          │ G2 scene-builder  │ ← GeoJSON → scene.json
│   tmux-main (human ↔     ├───────────────────┤
│   pipeline-orchestrator) │ G3 sim-runner     │ ← GPUDrive 로드 + 렌더 + SMART export
│                          ├───────────────────┤
│                          │ G4 orchestrator   │ ← G1→G2→G3→G5 DAG
│                          ├───────────────────┤
│                          │ G5 cosmos-hdmap   │ ← 6-cam HDMap conditioning (Cosmos v3)
└──────────────────────────┴───────────────────┘
```

- **tmux-main (pane 0)**: 사용자가 직접 대화하는 메인. 자연어로 명령 → 사이드바 에이전트 4개에 `tmux send-keys`로 디스패치.
- **G1 hdmap-extractor (pane 1)**: B110 shapefile + GNSS-INS 파싱, 좌표계 변환, GeoJSON 출력.
- **G2 scene-builder (pane 2)**: GeoJSON → GPUDrive Waymo-호환 scene JSON.
- **G3 sim-runner (pane 3)**: GPUDrive 빌드/로드/렌더, top-down PNG 산출.
- **G4 pipeline-orchestrator (pane 4)**: 위 셋의 DAG·캐싱·재시도 관리.
- **G5 cosmos-hdmap-exporter (pane 5)**: 통합 GPUDrive 맵 + GNSS 궤적 → Cosmos Transfer v3 6-cam HDMap line + 3D bbox 콘디셔닝 렌더.

각 에이전트 사양은 [.claude/agents/](.claude/agents/) 안의 6개 마크다운 파일.

## 데이터 경로 컨벤션

| 단계 | 입력 | 출력 |
|---|---|---|
| G1 | `~/Downloads/(B110)정밀도로지도_서울특별시_강남구 (4)/<SEC>/` | `data/raw/<SEC>/*.geojson + aoi.json` |
| G2 | `data/raw/<SEC>/` | `data/processed/b110/<SEC>.json` |
| G3 | `data/processed/b110/<SEC>.json` | `data/processed/b110/<SEC>_topdown.png` |

## 전체 실행 명령어

```bash
# 1) 한 번만: 스크립트 실행 권한
chmod +x /home/youngjae/gpudrive/scripts/start_agents.sh

# 2) 멀티 에이전트 워크스페이스 기동
/home/youngjae/gpudrive/scripts/start_agents.sh

# 3) 새 터미널에서 attach (또는 같은 터미널에서 바로)
tmux attach -t gpudrive
```

세션이 살아있으면 `tmux attach -t gpudrive`로 언제든 재접속.
종료는 `tmux kill-session -t gpudrive`.

## tmux-main에서 자주 쓰는 명령

main pane에서 클로드에게 자연어로:

- `SEC003 한번 끝까지 돌려줘` → orchestrator가 G1→G2→G3 디스패치
- `SEC003만 추출해` → G1만 실행
- `방금 만든 scene render만 다시` → G3만 실행
- `전체 SEC 다 빌드해서 강남 통합 맵 만들어` → G4가 SEC001~SEC034 전부 돌리고 `data/processed/b110/_merged_gangnam.json`으로 합성
- `현재 어디까지 됐는지 정리` → `logs/<SEC>/SUMMARY.md` + `logs/_merged/SUMMARY.md` 요약

## 권한 모드

기본은 `--dangerously-skip-permissions`로 5개 pane 모두 자동승인.
프롬프트를 다시 보고 싶으면:

```bash
NO_SKIP_PERMS=1 /home/youngjae/gpudrive/scripts/start_agents.sh
```

내부적으로 tmux-main은 다음 형태로 사이드 pane에 키를 보낸다:

```bash
tmux send-keys -t gpudrive:main.4 "build SEC003" Enter
```

## 참고 레퍼런스

- 비슷한 작업: <https://github.com/dasoljeong-motif/AV-Simulator.git> — 스키마 결정에서 막히면 G4가 `/tmp/av-simulator/`에 클론하여 변환 로직을 차용한다.
- GPUDrive scene 스키마: `data_utils/process_waymo_files.py`, `data_utils/datatypes.py`, 예시 `data/processed/examples/*.json`.
