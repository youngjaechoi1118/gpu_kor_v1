# 강남 통합 맵 풀빌드 — 진행 상황 (live)

> 단일 진실 소스. G4 가 SEC stage 가 끝날 때마다 이 표를 갱신한다. 모든 ✅ 는 **GPUDrive Python SDK 로 실제 load_scene 통과** 까지 포함한다 (단순 JSON 생성 아님).

## 메타
- 시작: 2026-05-08
- 회수 예정: 2026-05-11 (월)
- 마스터 플랜: [logs/MASTER_PLAN.md](MASTER_PLAN.md)
- AV-Simulator 인덱스: [logs/av_simulator_index.md](av_simulator_index.md) — G4 가 단계 0 에서 작성
- 통합 origin: `data/processed/b110/_origin.json` (단계 0 결과)

## G3 준비 상태 (2026-05-08)

| 항목 | 상태 | 비고 |
|------|------|------|
| render_scene.py (matplotlib fallback) | ✅ ok | logs/renders/tfrecord-00000-of-01000_4.png 생성 확인 |
| G3-load (GPUDrive loader chain) | ✅ ok (CPU) | madrona 빌드 완료. GPUDriveTorchEnv 34/34 scenes OK on CPU. GPU 차단 — RTX 5080 (sm_120) PyTorch 미지원 (max sm_90) |
| --use-gpudrive 라우팅 | ✅ wired | render_scene.py:render_gpudrive() 이미 구현됨; madrona 빌드 후 즉시 사용 가능 |
| SEC_DRYRUN render | ✅ ok | /home/youngjae/gpudrive/logs/renders/SEC_DRYRUN.png; b110/SEC_DRYRUN.json symlink→examples; 102 roads/81 agents; color-coded; scale bar + N arrow; SDC cyan |
| render failure modes | ✅ ok | missing→exit 1; malformed JSON→exit 1; --use-gpudrive no madrona→fallback + build log pointer |
| export_smart smoke test | ✅ ok | data/processed/smart/smoke_test.json; n_tracks=81 n_map_features=102 T=91 |
| export_smart stubs | ✅ filled | all 6 functions implemented, pure-Python, no torch/madrona |
| export_smart TODOs | ⏳ future | tl_states parsing; proto/tfrecord; coord re-centring if G2 absolute metres |
| 상세: | | logs/g3_load_test.md, logs/g3_load_audit.md, logs/g3_smart_design.md |

## G3 load audit (post-build) — 2026-05-08

GPUDriveTorchEnv construction test: **ok=34 fail=0** (device=cpu, 34 scenes)

| scene | G3-load | n_roads | note |
|-------|---------|---------|------|
| SEC001 | ✅ | 145 | |
| SEC002 | ✅ | 161 | |
| SEC003 | ✅ | 549 | |
| SEC004 | ✅ | 1486 | |
| SEC005 | ✅ | 89 | |
| SEC006 | ✅ | 1471 | |
| SEC007 | ✅ | 94 | |
| SEC008 | ✅ | 2008 | |
| SEC009 | ✅ | 409 | |
| SEC010 | ✅ | 31 | |
| SEC011 | ✅ | 52 | |
| SEC012 | ✅ | 276 | |
| SEC013 | ✅ | 171 | |
| SEC014 | ✅ | 465 | |
| SEC015 | ✅ | 185 | |
| SEC016 | ✅ | 472 | |
| SEC017 | ✅ | 929 | |
| SEC018 | ✅ | 294 | |
| SEC019 | ✅ | 980 | |
| SEC020 | ✅ | 208 | |
| SEC021 | ✅ | 1214 | |
| SEC022 | ✅ | 495 | |
| SEC023 | ✅ | 609 | |
| SEC024 | ✅ | 2042 | |
| SEC025 | ✅ | 442 | |
| SEC026 | ✅ | 902 | |
| SEC027 | ✅ | 183 | |
| SEC028 | ✅ | 364 | |
| SEC029 | ✅ | 151 | |
| SEC030 | ✅ | 259 | |
| SEC031 | ✅ | 482 | |
| SEC032 | ✅ | 311 | |
| SEC033 | ✅ | 62 | |
| SEC034 | ✅ | 157 | |

**Blocker for GPU path:** RTX 5080 is CUDA sm_120; bundled PyTorch supports up to sm_90. Env construction passes on CPU. CUDA path needs PyTorch recompiled for sm_120 or replaced with a CUDA 12.8+ nightly. G4 should flag to infra.

## 글로벌 단계 진행

| # | 단계 | 담당 | 상태 | 산출물 |
|---|---|---|---|---|
| 0 | AV-Sim 인덱싱 + shared origin | G4 | ✅ | logs/av_simulator_index.md, data/processed/b110/_origin.json (origin=127.074659,37.499640) |
| 1 | 34 SEC G1→G2→G3 DAG | G4→G1/G2/G3 | ✅ | data/raw/<SEC>/*, data/processed/b110/<SEC>.json, *_topdown.png |
| 2 | 통합 강남 맵 합성 | G4 | ✅ | data/processed/b110/_merged_gangnam.json |
| 3 | SMART/Waymo 학습 호환 export | G3 | ✅ | data/processed/smart/* |
| 4 | Cosmos HDMap conditioning | G5 | ✅ | data/processed/cosmos/_merged/cosmos_v3/{hdmap,bbox,combined}/<cam>/<frame>.jpg |
| 5 | GPS 매칭 CLI | G2 | ✅ | tools/gps_match.py |
| 6 | Scale 검증 + 조정 config | G2 | ✅ | tools/scale_audit.py + logs/_merged/scale_audit.md |
| 7 | Web viewer | G3 | ✅ | tools/web_viewer.py + frontend/ |
| 8 | 핸드오프 리포트 | G4 | ✅ | logs/_merged/SUMMARY.md |

## 섹션별 빌드 매트릭스 (자동 갱신)

| SEC | G1 (geojson) | G2 (scene.json) | G3-render (png) | G3-load (gpudrive) | 비고 |
|-----|--------------|-----------------|-----------------|--------------------|------|
| SEC001_도곡로7길_역삼로8길                  | ✅ | ✅ | ✅ | ✅ | OK dt=11s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC002_역삼로7길_테헤란로8길                 | ✅ | ✅ | ✅ | ✅ | OK dt=11s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC003_논현로_1                        | ✅ | ✅ | ✅ | ✅ | OK dt=11s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC004_논현로_2                        | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC005_논현로_3                        | ✅ | ✅ | ✅ | ✅ | OK dt=20s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC006_선릉로_1                        | ✅ | ✅ | ✅ | ✅ | OK dt=17s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC007_선릉로_2                        | ✅ | ✅ | ✅ | ✅ | OK dt=18s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC008_삼성로                          | ✅ | ✅ | ✅ | ✅ | OK dt=20s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC009_테헤란로87길_봉은사로86길              | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC010_테헤란로98길                      | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC011_테헤란로115길_봉은사로113길            | ✅ | ✅ | ✅ | ✅ | OK dt=4s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC012_일원로                          | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC013_양재대로55길_개포로140길              | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC014_헌릉로757길                      | ✅ | ✅ | ✅ | ✅ | OK dt=5s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC015_헌릉로718길_성남대로                 | ✅ | ✅ | ✅ | ✅ | OK dt=11s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC016_밤고개로21길                      | ✅ | ✅ | ✅ | ✅ | OK dt=5s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC017_자곡로_1                        | ✅ | ✅ | ✅ | ✅ | OK dt=6s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC018_자곡로_2                        | ✅ | ✅ | ✅ | ✅ | OK dt=5s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC019_광평로_1                        | ✅ | ✅ | ✅ | ✅ | OK dt=15s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC020_광평로_2                        | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC021_마방로_개포로                      | ✅ | ✅ | ✅ | ✅ | OK dt=26s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC022_개포로                          | ✅ | ✅ | ✅ | ✅ | OK dt=23s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC023_양재천로                         | ✅ | ✅ | ✅ | ✅ | OK dt=21s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC024_도곡로_1                        | ✅ | ✅ | ✅ | ✅ | OK dt=16s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC025_도곡로_2                        | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC026_역삼로                          | ✅ | ✅ | ✅ | ✅ | OK dt=6s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC027_삼성로86길_영동대로85길               | ✅ | ✅ | ✅ | ✅ | OK dt=13s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC028_봉은사로_1                       | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC029_봉은사로_2                       | ✅ | ✅ | ✅ | ✅ | OK dt=13s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC030_봉은사로_3                       | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC031_봉은사로_4                       | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC032_봉은사로_5                       | ✅ | ✅ | ✅ | ✅ | OK dt=14s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC033_봉은사로_6                       | ✅ | ✅ | ✅ | ✅ | OK dt=4s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |
| SEC034_선릉로190길                      | ✅ | ✅ | ✅ | ✅ | OK dt=2s, {"status": "ok", "path": "/home/youngjae/gpudrive/data/processed/b11 |

상태 기호: ⏳ 대기 · 🟡 진행 · ✅ 통과(GPUDrive load 성공) · ⚠️ 부분 (load 실패) · ❌ 실패

## 이슈 / 차단

| 시각 | SEC | 단계 | 설명 | 조치 |
|------|-----|------|------|------|
| 17:36 | (전체) | 환경 | madrona_gpudrive C++ 익스텐션 미빌드 → G3-load 가 ⚠️ JSON-only 로 떨어짐. import gpudrive 자체는 OK 지만 GPUDriveTorchEnv/EnvConfig 사용 불가 | python build_gpudrive.py 백그라운드 실행 (logs/gpudrive_build.log). nvidia-smi/CUDA13/cmake/nvcc 모두 OK |
| 2026-05-08 | (전체) | GPU | RTX 5080 (sm_120) CUDA 커널 미지원 — bundled PyTorch max sm_90. GPU 경로에서 RuntimeError: CUDA error: no kernel image is available. CPU fallback으로 34/34 OK. | PyTorch sm_120 지원 버전(nightly 또는 CUDA 12.8+) 으로 교체 필요. G4 → infra 에 플래그 |

## Prep 단계 (직접 dispatched, master plan 외)

| 에이전트 | 상태 | 산출물 |
|---|---|---|
| G1 hdmap-extractor | ⏳ | logs/g1_inventory.md, logs/g1_av_sim_borrow.md |
| G2 scene-builder | ✅ 17:32 | logs/g2_schema.md, logs/g2_av_sim_borrow.md, tools/{_origin,gps_match,scale_audit,export_smart,render_scene}.py — `build scene SEC003` 큐 진입 |
| G3 sim-runner | ✅ load audit OK | logs/g3_env.md, logs/g3_smart_design.md, logs/g3_load_test.md, logs/g3_load_audit.md, tools/{export_smart,render_scene}.py — render OK + GPUDriveTorchEnv 34/34 OK (CPU). GPU blocked: sm_120 |
| G4 orchestrator | 🟡 step 0 | logs/av_simulator_index.md, data/processed/b110/_origin.json |
| G5 cosmos-hdmap | ✅ 17:33 | logs/g5_av_sim_borrow.md, src/cosmos_hdmap_exporter.py — `cosmos export SEC003` 큐 진입 |

## G3 SMART export — 2026-05-08

| Item | Status | Detail |
|------|--------|--------|
| Merged | ✅ | `data/processed/smart/gangnam_merged.json` — n_tracks=34, n_map_features=18148, T=91, 145 MB |
| Per-SEC | ✅ 34/34 | `data/processed/smart/per_sec/SEC{001..034}.json` — all n_tracks=2 (1 real + 1 dummy), T=91 |
| Format | JSON only | tfrecord deferred (NotImplementedError stub in export_smart.py; needs waymo-open-dataset) |
| Unknown road types | none | All types known: lane, road_edge, road_line, crosswalk, stop_sign, driveway |
| README | ✅ | `data/processed/smart/README.md` — schema, SMART entrypoint, reproduce commands |
| Batch mode | ✅ | `--batch-glob` flag added; 34 files in 6.6 s |

## G5 Cosmos Export — merged (2026-05-08)

| Item | Value |
|------|-------|
| 출력 경로 | `/home/youngjae/gpudrive/data/processed/cosmos/_merged/cosmos_v3` |
| 모드 | merged (GPUDrive objects[*].position track 방식) |
| 입력 시나리오 | `/home/youngjae/gpudrive/data/processed/b110/_merged_gangnam.json` |
| HD map 경로 | `/home/youngjae/gpudrive/data/raw/SEC{001..034}/` |
| 총 SECs | 34 (24 SECs×91 frames + 10 SECs×1 frame = 2194 total frames) |
| 청크 수 | 34 (SEC당 1 청크 — 91 steps < 200 frames/chunk) |
| cams | 7 (front_wide, cross_right, rear_right, rear, rear_left, cross_left, front_tele) |
| layers | hdmap, bbox, combined |
| 총 JPEG 파일 | 46,074 |
| 디스크 사용 | 2.9 GB |
| 소요 시간 | 165.3s (2.75 min) |
| fps/해상도 | 10Hz, 1920×1536 |
| 트랙 방식 | objects[*].position (91-step scenario window, step_dt=0.1s) — 전 SEC trajectory 렌더 대신 사용 (463K frames / 11h 대안) |
| 공간 연속성 | SEC 경계에서 의도적 위치 불연속 (각 SEC 다른 위치) — 시간 프레임 인덱스만 연속 |
| 1-frame SECs | SEC011/014/015/016/017/018/028/029/030/033 (valid[0]=True, 나머지 -10000 sentinel) |
| all-black hdmap | SEC001 — ego(-3798,-445)에서 최근접 HD map 229m → 80m 거리 필터로 정상 제외 |
| sanity check | SEC002 frame 91 var=238.38 (PASSED); SEC003 frame 182 var=362.51 vs standalone=362.08 (diff=0.43, PASS) |
| 체크포인트 | `.sec_SECXXX_chunk_0000.done` x34 — crash 재개 지원 |
| 이상 없음 | - |

## 최근 이벤트 (Monitor 자동)
- 2026-05-08 G5-DONE: cosmos export merged 34 SECs / 2194 frames / 7 cams / 3 layers / 46074 jpegs / 2.9 GB in 165s
- 17:58 G4-DONE: gangnam pipeline complete 34 SEC ok / 0 failed
- 17:58 G5-DONE: cosmos preview 23 SECs ok / 11 empty (no GNSS), full-quality SEC003 4893 frames 7cams 3channels (9.2 GB)
- 17:48 통합 맵 GPUDriveTorchEnv 풀 로드 ✅ (CPU). cont_agents=0 (학습 시 명시 지정)
- 17:48 G4-DONE: gangnam pipeline complete 34 SEC ok / 0 failed
- 17:47:14 SEC034 done dt=2s load=ok
