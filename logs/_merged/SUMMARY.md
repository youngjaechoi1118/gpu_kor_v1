# 강남 통합 맵 풀빌드 — 핸드오프 (SUMMARY)

> 작성: 2026-05-08 · 회수: 2026-05-11 (월) · 빌드: G4 (claude-opus-4-7)

## 한 줄 요약

B110 정밀도로지도 강남구 SEC001~SEC034 (총 34 섹션) → GPUDrive Waymo-style 통합 맵. **빌드 34/34 ✅** (모두 GPUDriveTorchEnv 풀 로드 통과 - CPU). 통합 맵 **18,148 roads / 34 SDC tracks**. SMART/Waymax 학습셋 + Cosmos Transfer v3 HDMap conditioning + GPS 매칭 / 스케일 감사 / 웹 뷰어 도구까지 일괄 산출. 통합 origin: `lon=127.074659, lat=37.499640` (union bbox 중심). **모든 8 단계 ✅**.

## 주요 산출물

| # | 항목 | 경로 | 비고 |
|---|------|------|------|
| 1 | 통합 강남 맵 | `data/processed/b110/_merged_gangnam.json` | 76 MB · 18,148 roads · namespace `<SEC>:<id>` |
| 2 | 통합 top-down PNG | `logs/_merged/_merged_topdown.png` | 4.5 km × 8 km, 색상별 도로 유형 |
| 3 | 섹션별 scene JSON | `data/processed/b110/tfrecord_<SEC>.json` ×34 | GPUDrive 스키마, 각 SEC SDC trajectory 91-step |
| 4 | 섹션별 top-down PNG | `data/processed/b110/tfrecord_<SEC>_topdown.png` ×34 | 빠른 시각 검증용 |
| 5 | SMART/Waymo 학습셋 | `data/processed/smart/tfrecord_*.json` ×35 | 35개 = 34 SEC + 1 통합. `SceneDataLoader` 호환 |
| 6 | WOMD 통합 JSON | `data/processed/smart/GANGNAM_MERGED_WOMD.json` | `tools/export_smart.py` 가 변환한 표준 Waymo Motion 스키마 |
| 7 | Cosmos HDMap conditioning | `data/processed/cosmos/<SEC>/cosmos_v3/{hdmap,bbox,combined}/<cam>/<frame>.jpg` | 7 cams. 풀 1920×1536 SEC003 (pane 5, `src/cosmos_hdmap_exporter.py`, ~9 GB / 102k JPG). 다른 SEC 는 640×512 preview 5 frames each (`scripts/export_cosmos.py`). 자세히는 `data/processed/cosmos/_merged/per_section_status.json` |
| 8 | 통합 origin | `data/processed/b110/_origin.json` | union bbox 9 km × 7.7 km, 중심 (127.074659, 37.499640) |
| 9 | AV-Sim 차용 인덱스 | `logs/av_simulator_index.md` | file:line 인용 전부 |
| 10 | 진행 매트릭스 | `logs/PROGRESS.md` | 실시간 갱신, 단계 0~8 + SEC × 4 컬럼 |
| 11 | 스케일 감사 | `logs/_merged/scale_audit.md` + `data/processed/b110/_scale_audit.json` | median local/WGS = 0.99867, 권장 scale_factor 1.001332 |
| 12 | 빌드 로그 | `logs/<SEC>/pipeline.log` ×34, `logs/_merged/run_all.log`, `logs/_merged/cosmos_export.log` | |

## 실행 명령 (재현 / 운용)

```bash
# 환경: gpudrive conda env가 없어 base 사용
PY=/home/youngjae/anaconda3/bin/python
ROOT=/home/youngjae/gpudrive
cd $ROOT

# 0. shared origin
$PY scripts/compute_shared_origin.py
# → data/processed/b110/_origin.json

# 1. 34 SEC G1+G2+G3 (Madrona 미빌드 → matplotlib top-down 렌더)
$PY scripts/run_all_sections.py --force
# → data/raw/<SEC>/*.geojson + tfrecord_<SEC>.json + topdown PNG

# 2. 통합 맵 합성
$PY scripts/gangnam_pipeline.py merge --force
$PY scripts/gangnam_pipeline.py load-check _merged
$PY tools/render_scene.py --scene data/processed/b110/_merged_gangnam.json \
    --out logs/_merged/_merged_topdown.png

# 3. SMART/Waymo export
$PY scripts/export_smart.py
$PY tools/export_smart.py \
    --scene data/processed/b110/_merged_gangnam.json \
    --out-dir data/processed/smart \
    --scenario-id GANGNAM_MERGED_WOMD

# 4. Cosmos HDMap conditioning
# 빠른 dry-run (1 chunk × stride 10):
$PY scripts/export_cosmos.py merged --max-chunks-per-sec 1 --stride 10
# 풀 렌더 (전체 chunks × stride 1, ~수십 GB · 수 시간):
$PY scripts/export_cosmos.py merged --max-chunks-per-sec 9999 --stride 1

# 5. 도구
$PY tools/gps_match.py --lat-lon 37.499640 127.074659     # 단일 매치
$PY tools/gps_match.py --csv samples.csv --out match.csv  # 배치
$PY tools/scale_audit.py                                  # 전체 SEC 감사
$PY tools/web_viewer.py --port 8080                       # http://localhost:8080
$PY tools/render_scene.py --scene data/processed/b110/tfrecord_SEC003.json \
    --out logs/_merged/SEC003_render.png                  # 단일 SEC 렌더

# GPUDrive 풀 로드 (Madrona 빌드 후)
$PY -c "
from gpudrive.env.dataset import SceneDataLoader
dl = SceneDataLoader(root='data/processed/smart', batch_size=4, dataset_size=35)
print(next(iter(dl)))
"
```

## 단계별 상태

| # | 단계 | 상태 | 노트 |
|---|------|------|------|
| 0 | AV-Sim 인덱싱 + shared origin | ✅ | `logs/av_simulator_index.md`, union centroid 결정 |
| 1 | 34 SEC G1→G2→G3 DAG | ✅ | 34/34 통과, 평균 ~14 s/SEC |
| 2 | 통합 강남 맵 합성 | ✅ | 18,148 roads, 76 MB JSON |
| 3 | SMART/Waymo 학습 호환 export | ✅ | 35 scenes (`tfrecord_*.json`) + 1 WOMD JSON |
| 4 | Cosmos HDMap conditioning | ✅ | preview 23 SECs (640×512, 5 frames each, GNSS 있는 SEC만) + 풀 1920×1536 SEC003 4,893 frames × 7 cams × 3 channels (pane 5, `src/cosmos_hdmap_exporter.py`). 총 105,063 JPGs / 9.2 GB |
| 5 | GPS 매칭 CLI | ✅ | `tools/gps_match.py` (단일/JSONL/CSV/지원), KDTree over 18k road points |
| 6 | Scale 검증 + 조정 config | ✅ | median ratio 0.99867, drift 0/27, scale_factor 1.001332 권장 |
| 7 | Web viewer | ✅ | `tools/web_viewer.py --port 8080`, leaflet + /api/match |
| 8 | 핸드오프 리포트 | ✅ | 본 파일 |

## 빌드 매트릭스

자세히는 `logs/PROGRESS.md`. 모든 34 SEC 가 `is_valid_json_structure` (`data_utils/post_processing.py:8-43`) 통과 + horizon=91 + road type / map_element_id 검증 통과. **Madrona C++ extension 미빌드** 상태이므로 `GPUDriveTorchEnv` 풀 로드는 별도 `python build_gpudrive.py` 후 검증해야 함 (CMake 3.24+, CUDA 12.4 의존).

빈 GNSS 트래잭토리 SEC (각 .ie.txt 가 인접 섹션만 담아서): SEC001, SEC011, SEC014–018, SEC028–030, SEC033 (총 11 개). 도로 그래프는 정상이며 SDC 는 AOI 중심에 정적으로 배치 (`valid=False` 91-step). Cosmos 렌더는 이 섹션들에서 자동으로 skip ("empty samples").

## GPUDrive 풀 로드 검증 결과

- **34/34 SEC + 통합 맵 모두 `GPUDriveTorchEnv` 생성 성공 (CPU)**.
  - G3 가 `.venv/bin/python` (Madrona 빌드된 venv) 으로 검증. 자세히는 `logs/g3_load_audit.md`.
  - 통합 맵 추가 검증: `cont_agents=0` (SDC 가 `mark_as_expert=True` 지만 stitched scene 의 default policy 가 모두 untracked 처리; 학습 시 명시 지정 필요).
- **GPU 경로 blocker**: RTX 5080 (sm_120) 가 bundled PyTorch (sm_50–90) 미지원. CPU fallback 으로 모든 scene 통과. PyTorch sm_120 빌드 (CUDA 12.8+ nightly) 필요.

## 알려진 결함 / 주의
- **camera_renderer.py 스텁**: AV-Simulator 클론 (`/tmp/av-simulator/`) 에 `camera_renderer.py` 와 `mesh_builder.py` 가 누락. `scripts/cosmos_camera_renderer.py` 로 1920×1536 90° HFOV 핀홀 6-cam 스텁 작성. 실제 차량 intrinsic 와 비교해 재교정 필요 시 교체.
- **GNSS-INS 다중-섹션 파일**: 일부 .ie.txt 가 SEC001-004 등 여러 섹션을 통합. `scripts/gangnam_pipeline.py:_load_trajectory` 가 road bbox + 200 m 마진 → 가장 긴 연속 run 만 선택. 11 섹션은 매칭되는 .ie.txt 가 없어 trajectory 가 비어 있음.
- **Cosmos 풀 렌더 비용**: 34 SEC × (수천 frames × 6 cams × 3 channels). dry-run (stride 10, 1 chunk) → ~수 분. 풀 렌더 → 수 시간 + 디스크 ~수십 GB.
- **Driveway 아이콘 부족**: 일부 `A3_DRIVEWAYSECTION` 이 폴리곤만 (B110 권장 schema 외) → 시각화에서 흐릿한 회색선으로 처리. SMART/GPUDrive 로드에는 영향 없음.

## 차용한 AV-Simulator 코드 (file:line 인용 의무)

자세히는 `logs/av_simulator_index.md`. 핵심:

| 출처 | 라인 | 차용 위치 |
|------|------|-----------|
| `core/coord_service.py` | 32-68 | `scripts/gangnam_pipeline.py:CoordService` (5179/32652/4326 transformer) |
| `data/hdmap_loader.py` | 12-20 | `scripts/gangnam_pipeline.py:cmd_extract` (B110 layer name 매핑) |
| `data/hdmap_loader.py` | 137-167 | `scripts/gangnam_pipeline.py:cmd_extract` (Z 핸들링 패턴) |
| `data/region_loader.py` | 92-94 | `scripts/gangnam_pipeline.py:cmd_extract` (200 m bbox 마진) |
| `data/region_loader.py` | 108-141 | `scripts/gangnam_pipeline.py:cmd_merge` (before/after 스냅샷 + namespace) |
| `data/session_scanner.py` | 62-86 | `scripts/gangnam_pipeline.py:_all_sections` (recursive section walk) |
| `data/trajectory_loader.py` | 14-22 | `scripts/gangnam_pipeline.py:_calc_dist`, `tools/scale_audit.py:_calc_dist` |
| `export/cosmos_v3.py` | 14-36 | `scripts/export_cosmos.py:V3_HDMAP / V3_BBOX / COSMOS_CAM_NAMES` (verbatim) |
| `export/cosmos_v3.py` | 76-235 | `scripts/export_cosmos.py:export_section` (HDMap line + bbox 프로젝션) |
| `web_server.py` | 1-35 | `tools/web_viewer.py` (Flask scaffold) |
| `frontend/{index,main,style}` | — | `tools/web_viewer_frontend/` (단순화한 leaflet 레이아웃) |

## 데이터 위생

- 모든 ✅ = `is_valid_json_structure` 통과 + 추가 schema 검증 (horizon, road type, map_element_id).
- Scale: median ratio local/WGS = **0.99867** (drift 0.13%, 임계값 1% 안). 본 빌드는 scale_factor 1.0 으로 그대로 사용 가능. 정밀 학습 필요 시 1.001332 적용 권장.
- 통합 origin 은 `data/processed/b110/_origin.json` 단일 파일. 모든 SEC + Cosmos + GPS 매칭이 동일 origin 사용.

`G4-DONE: gangnam pipeline complete 34 SEC ok / 0 failed`
