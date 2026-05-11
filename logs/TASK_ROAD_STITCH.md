# 도로 끊김 (disconnected road) 진단 + 수정

## 현상
`data/processed/b110/_merged_gangnam.json` 와 섹션별 `tfrecord_SEC*.json` 에서 도로 centerline 들이 이어져야 할 곳에 dangling endpoint (다른 road 와 매칭 안 되는 끝점) 가 있다. 통합 맵에서 가장 두드러진다고 추정.

## 진단 (필수)
1. road graph 연결성 분석:
   - 각 road segment 의 첫/끝 endpoint 추출
   - endpoint 끼리 KD-tree 또는 BallTree 로 nearest-neighbor 거리 계산
   - 거리 임계 (예: 0.1, 0.5, 1.0, 2.0 m) 별 dangling 카운트
2. 끊김 패턴 분류:
   - **(a) 같은 SEC 내** → G2 의 lane→road 변환 / merging 로직 누락
   - **(b) SEC 경계** → G4 의 통합 합성에서 namespace 만 붙이고 endpoint 매칭 미수행
   - **(c) GeoJSON 자체 결함** → G1 단계 또는 B110 원본 데이터 한계
3. 시각화: `logs/_merged/road_connectivity.png` — 끊긴 endpoint = 빨간 점, 매칭 후보 = 노란선

## 수정
- threshold (튜닝, default 0.5 m) 이내 endpoint 끼리 stitch
- WOMD road 스키마의 `entry_lanes` / `exit_lanes` (또는 `next_road_ids` 류 필드) 정확히 채우기
- 같은 lane 의 SEC 경계 분할 → 한 road 로 머지하는 옵션 제공

## 산출
- `logs/_merged/road_connectivity_audit.md` — before/after 표 + 패턴별 카운트
- `tools/road_stitch.py` — CLI: `--input <merged.json> --output <stitched.json> --threshold <m>`
- `data/processed/b110/_merged_gangnam_stitched.json` — 수정본 (원본 보존)
- 수정 후 GPUDrive 풀 재로드 검증 통과해야 ✅

## 환경
```
PYTHONPATH=/home/youngjae/gpudrive/build /home/youngjae/gpudrive/.venv/bin/python ...
```

## 끝낼 때
`G4-DONE: stitch dangling=<before>→<after> file=data/processed/b110/_merged_gangnam_stitched.json`
