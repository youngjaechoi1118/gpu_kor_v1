# G1 Inventory — B110 강남구 (SEC001..SEC034)
Source root: `/home/youngjae/Downloads/(B110)정밀도로지도_서울특별시_강남구 (4)`
HD map variant scanned: `HDMap_UTM52N_타원체고` (CRS EPSG:32652 / UTM52N).
Sections discovered: **34**

## Coordinate frames
- HDMap shapefiles ship in EPSG:32652 (WGS84 / UTM zone 52N), 3D linestrings/polygons.
- HDMap_UTMK_정표고 / HDMap_UTMK_타원체고 mirror the same data in EPSG:5179 (Korea 2000 / Unified CS) — kept on disk only as alternates.
- GNSS-INS `.ie.txt` is fixed-width WGS84 (lon/lat in DMS, ellipsoid height).

## Per-section summary
| SEC | name | rows(A2) | UTM52N span (m) | centroid lon/lat | GNSS rows~ | duration(s) |
|---|---|---:|---|---|---:|---:|
| SEC001 | 도곡로7길_역삼로8길 | 30 | 142 × 381 | 127.03423, 37.49250 | 2586267 | 20690.0 |
| SEC002 | 역삼로7길_테헤란로8길 | 43 | 206 × 552 | 127.03223, 37.49642 | 2586267 | 20690.0 |
| SEC003 | 논현로_1 | 142 | 695 × 1160 | 127.04686, 37.47677 | 2586267 | 20690.0 |
| SEC004 | 논현로_2 | 346 | 758 × 2803 | 127.03844, 37.49467 | 2586267 | 20690.0 |
| SEC005 | 논현로_3 | 20 | 477 × 1006 | 127.02582, 37.52907 | 4123392 | 32987.0 |
| SEC006 | 선릉로_1 | 301 | 1795 × 3497 | 127.05438, 37.49457 | 2705142 | 21641.0 |
| SEC007 | 선릉로_2 | 9 | 122 × 346 | 127.04121, 37.52917 | 4123392 | 32987.0 |
| SEC008 | 삼성로 | 538 | 1432 × 3399 | 127.06177, 37.49767 | 4123392 | 32987.0 |
| SEC009 | 테헤란로87길_봉은사로86길 | 105 | 275 × 603 | 127.05787, 37.51068 | 4123392 | 32987.0 |
| SEC010 | 테헤란로98길 | 6 | 57 × 115 | 127.06241, 37.50772 | 4123392 | 32987.0 |
| SEC011 | 테헤란로115길_봉은사로113길 | 14 | 62 × 128 | 127.06629, 37.51598 |  |  |
| SEC012 | 일원로 | 72 | 242 × 629 | 127.08070, 37.49113 | 4040767 | 32326.0 |
| SEC013 | 양재대로55길_개포로140길 | 38 | 217 × 587 | 127.08710, 37.49317 | 4040767 | 32326.0 |
| SEC014 | 헌릉로757길 | 127 | 778 × 1406 | 127.11690, 37.47455 |  |  |
| SEC015 | 헌릉로718길_성남대로 | 33 | 710 × 138 | 127.12221, 37.46691 |  |  |
| SEC016 | 밤고개로21길 | 110 | 917 × 168 | 127.11185, 37.47372 |  |  |
| SEC017 | 자곡로_1 | 252 | 1302 × 1146 | 127.09887, 37.47032 |  |  |
| SEC018 | 자곡로_2 | 69 | 681 × 309 | 127.11029, 37.47691 |  |  |
| SEC019 | 광평로_1 | 296 | 2338 × 526 | 127.08882, 37.48488 | 4040767 | 32326.0 |
| SEC020 | 광평로_2 | 61 | 682 × 262 | 127.10521, 37.48844 | 4040767 | 32326.0 |
| SEC021 | 마방로_개포로 | 294 | 3101 × 1916 | 127.05576, 37.48255 | 5521517 | 44172.0 |
| SEC022 | 개포로 | 100 | 1504 × 568 | 127.08095, 37.49398 | 5521517 | 44172.0 |
| SEC023 | 양재천로 | 88 | 2892 × 2195 | 127.05498, 37.48574 | 5521517 | 44172.0 |
| SEC024 | 도곡로_1 | 607 | 3265 × 1218 | 127.04960, 37.49529 | 4040767 | 32326.0 |
| SEC025 | 도곡로_2 | 140 | 1085 × 616 | 127.07313, 37.50377 | 4040767 | 32326.0 |
| SEC026 | 역삼로 | 181 | 3096 × 1288 | 127.04755, 37.49914 | 1184143 | 9473.0 |
| SEC027 | 삼성로86길_영동대로85길 | 35 | 568 × 222 | 127.06036, 37.50644 | 4040767 | 32326.0 |
| SEC028 | 봉은사로_1 | 75 | 801 × 307 | 127.02927, 37.50593 | 4040767 | 32326.0 |
| SEC029 | 봉은사로_2 | 34 | 350 × 150 | 127.03603, 37.50796 | 4040767 | 32326.0 |
| SEC030 | 봉은사로_3 | 72 | 431 × 174 | 127.04129, 37.50952 | 4040767 | 32326.0 |
| SEC031 | 봉은사로_4 | 131 | 810 × 306 | 127.04856, 37.51165 | 4040767 | 32326.0 |
| SEC032 | 봉은사로_5 | 96 | 561 × 139 | 127.05664, 37.51361 | 4040767 | 32326.0 |
| SEC033 | 봉은사로_6 | 14 | 285 × 49 | 127.06832, 37.51559 |  |  |
| SEC034 | 선릉로190길 | 44 | 1083 × 406 | 127.04795, 37.52885 | 440142 | 3521.0 |

## Per-section detail

### SEC001 — SEC001_도곡로7길_역삼로8길
- HDMap UTM52N bbox: (326147.7, 4151132.9) → (326290.1, 4151514.4)
- HDMap WGS84 bbox: (127.033467, 37.490764) → (127.034988, 37.494227)
- HDMap centroid lon/lat: (127.034227, 37.492495)
- Layers:
  - `A1_NODE`: rows=26, z=[41.28..49.75]
  - `A2_LINK`: rows=30, z=[41.16..49.87]
  - `A3_DRIVEWAYSECTION`: rows=1, z=[42.05..49.92]
  - `A4_SUBSIDIARYSECTION`: rows=8, z=[41.30..50.22]
  - `B1_SAFETYSIGN`: rows=59, z=[44.86..54.80]
  - `B2_SURFACELINEMARK`: rows=73, z=[41.13..49.92]
  - `B3_SURFACEMARK`: rows=27, z=[41.04..50.10]
  - `C1_TRAFFICLIGHT`: rows=23, z=[44.12..55.14]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=14, z=[41.15..49.81]
  - `C6_POSTPOINT`: rows=34, z=[41.17..50.03]
- ControlPoint: GCP_Ground_Survey=3, GCP_Laser_Measure=1, LCP_Laser_Measure=4, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC001_001.ie.txt` — size=587.0 MB, ~2586267 rows, duration≈20690.0s, first=([127.07406643333333, 37.51316012777778]), last=([127.07399876388888, 37.513308441666666])
- META xlsx: `META_서울특별시_강남구_도곡로7길_역삼로8길.xlsx`

### SEC002 — SEC002_역삼로7길_테헤란로8길
- HDMap UTM52N bbox: (325948.5, 4151486.9) → (326154.8, 4152038.4)
- HDMap WGS84 bbox: (127.031131, 37.493915) → (127.033333, 37.498922)
- HDMap centroid lon/lat: (127.032232, 37.496419)
- Layers:
  - `A1_NODE`: rows=33, z=[41.11..51.91]
  - `A2_LINK`: rows=43, z=[40.99..51.91]
  - `A4_SUBSIDIARYSECTION`: rows=10, z=[41.12..52.46]
  - `B1_SAFETYSIGN`: rows=55, z=[43.89..57.82]
  - `B2_SURFACELINEMARK`: rows=72, z=[40.99..51.94]
  - `B3_SURFACEMARK`: rows=36, z=[40.94..52.32]
  - `C1_TRAFFICLIGHT`: rows=21, z=[44.08..57.22]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=10, z=[40.96..51.89]
  - `C6_POSTPOINT`: rows=32, z=[41.14..51.46]
- ControlPoint: GCP_Ground_Survey=3, GCP_Laser_Measure=1, LCP_Laser_Measure=4, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC002_001.ie.txt` — size=587.0 MB, ~2586267 rows, duration≈20690.0s, first=([127.07406643333333, 37.51316012777778]), last=([127.07399876388888, 37.513308441666666])
- META xlsx: `META_서울특별시_강남구_역삼로7길_테헤란로8길.xlsx`

### SEC003 — SEC003_논현로_1
- HDMap UTM52N bbox: (326952.4, 4148975.6) → (327647.2, 4150135.6)
- HDMap WGS84 bbox: (127.043072, 37.471481) → (127.050654, 37.482060)
- HDMap centroid lon/lat: (127.046862, 37.476771)
- Layers:
  - `A1_NODE`: rows=120, z=[40.41..61.19]
  - `A2_LINK`: rows=142, z=[39.21..61.20]
  - `A3_DRIVEWAYSECTION`: rows=2, z=[44.56..45.36]
  - `A4_SUBSIDIARYSECTION`: rows=32, z=[39.24..61.46]
  - `B1_SAFETYSIGN`: rows=75, z=[42.56..64.97]
  - `B2_SURFACELINEMARK`: rows=235, z=[39.41..61.19]
  - `B3_SURFACEMARK`: rows=102, z=[39.19..61.47]
  - `C1_TRAFFICLIGHT`: rows=40, z=[42.54..55.71]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=68, z=[39.19..61.04]
  - `C5_HEIGHTBARRIER`: rows=2, z=[52.87..53.31]
  - `C6_POSTPOINT`: rows=61, z=[39.72..60.78]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=20, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC003_001.ie.txt` — size=587.0 MB, ~2586267 rows, duration≈20690.0s, first=([127.07406643333333, 37.51316012777778]), last=([127.07399876388888, 37.513308441666666])
- META xlsx: `META_서울특별시_강남구_논현로_1.xlsx`

### SEC004 — SEC004_논현로_2
- HDMap UTM52N bbox: (326217.2, 4150155.6) → (326975.2, 4152958.2)
- HDMap WGS84 bbox: (127.034484, 37.481973) → (127.042393, 37.507362)
- HDMap centroid lon/lat: (127.038438, 37.494668)
- Layers:
  - `A1_NODE`: rows=309, z=[39.37..80.99]
  - `A2_LINK`: rows=346, z=[39.35..80.99]
  - `A4_SUBSIDIARYSECTION`: rows=52, z=[39.43..80.80]
  - `B1_SAFETYSIGN`: rows=201, z=[42.23..86.96]
  - `B2_SURFACELINEMARK`: rows=650, z=[39.28..80.17]
  - `B3_SURFACEMARK`: rows=409, z=[39.33..80.49]
  - `C1_TRAFFICLIGHT`: rows=99, z=[42.97..85.72]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=81, z=[39.28..80.58]
  - `C6_POSTPOINT`: rows=112, z=[39.61..80.15]
- ControlPoint: GCP_Ground_Survey=5, GCP_Laser_Measure=2, LCP_Laser_Measure=10, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC004_001.ie.txt` — size=587.0 MB, ~2586267 rows, duration≈20690.0s, first=([127.07406643333333, 37.51316012777778]), last=([127.07399876388888, 37.513308441666666])
- META xlsx: `META_서울특별시_강남구_논현로_2.xlsx`

### SEC005 — SEC005_논현로_3
- HDMap UTM52N bbox: (325322.8, 4154894.3) → (325799.5, 4155900.8)
- HDMap WGS84 bbox: (127.023248, 37.524492) → (127.028401, 37.533648)
- HDMap centroid lon/lat: (127.025824, 37.529070)
- Layers:
  - `A1_NODE`: rows=14, z=[48.52..52.55]
  - `A2_LINK`: rows=20, z=[40.95..56.84]
  - `A3_DRIVEWAYSECTION`: rows=4, z=[40.91..56.99]
  - `B1_SAFETYSIGN`: rows=26, z=[46.41..59.96]
  - `B2_SURFACELINEMARK`: rows=38, z=[26.10..56.94]
  - `B3_SURFACEMARK`: rows=3, z=[52.12..52.41]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=24, z=[40.91..56.99]
  - `C6_POSTPOINT`: rows=14, z=[45.07..55.32]
- ControlPoint: GCP_Ground_Survey=3, GCP_Laser_Measure=1, LCP_Laser_Measure=16, MMP_Laser_Measure=2, MMP_Vector_Measure=2
- GNSS `GNSS-INS_서울특별시_강남구_SEC005_001.ie.txt` — size=935.9 MB, ~4123392 rows, duration≈32987.0s, first=([127.07406084444445, 37.51316478333333]), last=([127.07401840277777, 37.51321140277778])
- META xlsx: `META_서울특별시_강남구_논현로_3.xlsx`

### SEC006 — SEC006_선릉로_1
- HDMap UTM52N bbox: (327107.5, 4149768.3) → (328902.8, 4153265.1)
- HDMap WGS84 bbox: (127.044639, 37.478651) → (127.064119, 37.510486)
- HDMap centroid lon/lat: (127.054377, 37.494569)
- Layers:
  - `A1_NODE`: rows=268, z=[36.55..64.73]
  - `A2_LINK`: rows=301, z=[36.54..64.83]
  - `A3_DRIVEWAYSECTION`: rows=11, z=[36.46..56.45]
  - `A4_SUBSIDIARYSECTION`: rows=75, z=[33.54..65.00]
  - `B1_SAFETYSIGN`: rows=224, z=[38.81..68.38]
  - `B2_SURFACELINEMARK`: rows=598, z=[36.52..64.76]
  - `B3_SURFACEMARK`: rows=273, z=[36.48..65.30]
  - `C1_TRAFFICLIGHT`: rows=131, z=[39.43..70.66]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=288, z=[36.46..64.71]
  - `C5_HEIGHTBARRIER`: rows=3, z=[42.98..43.39]
  - `C6_POSTPOINT`: rows=159, z=[36.44..65.12]
- ControlPoint: GCP_Ground_Survey=6, GCP_Laser_Measure=1, LCP_Laser_Measure=20, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC006_001.ie.txt` — size=614.0 MB, ~2705142 rows, duration≈21641.0s, first=([126.89965325833334, 37.52603453611111]), last=([126.89927035833334, 37.52668393611111])
- META xlsx: `META_서울특별시_강남구_선릉로_1.xlsx`

### SEC007 — SEC007_선릉로_2
- HDMap UTM52N bbox: (326859.8, 4155207.5) → (326982.2, 4155553.6)
- HDMap WGS84 bbox: (127.040559, 37.527603) → (127.041861, 37.530744)
- HDMap centroid lon/lat: (127.041210, 37.529173)
- Layers:
  - `A1_NODE`: rows=7, z=[42.64..42.74]
  - `A2_LINK`: rows=9, z=[42.59..46.23]
  - `A4_SUBSIDIARYSECTION`: rows=13, z=[42.53..46.72]
  - `B1_SAFETYSIGN`: rows=31, z=[44.77..53.43]
  - `B2_SURFACELINEMARK`: rows=62, z=[42.51..46.23]
  - `B3_SURFACEMARK`: rows=14, z=[42.57..46.08]
  - `C1_TRAFFICLIGHT`: rows=13, z=[45.58..52.02]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=9, z=[42.42..46.22]
  - `C6_POSTPOINT`: rows=20, z=[42.78..46.69]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=8, MMP_LASER_MEASURE=2, MMP_VECTOR_MEASURE=2
- GNSS `GNSS-INS_서울특별시_강남구_SEC007_001.ie.txt` — size=935.9 MB, ~4123392 rows, duration≈32987.0s, first=([127.07406084444445, 37.51316478333333]), last=([127.07401840277777, 37.51321140277778])
- META xlsx: `META_서울특별시_강남구_선릉로_2.xlsx`

### SEC008 — SEC008_삼성로
- HDMap UTM52N bbox: (327949.4, 4150147.6) → (329381.5, 4153547.0)
- HDMap WGS84 bbox: (127.054067, 37.482225) → (127.069468, 37.513115)
- HDMap centroid lon/lat: (127.061766, 37.497670)
- Layers:
  - `A1_NODE`: rows=483, z=[34.42..61.21]
  - `A2_LINK`: rows=538, z=[34.41..63.33]
  - `A3_DRIVEWAYSECTION`: rows=3, z=[35.40..45.48]
  - `A4_SUBSIDIARYSECTION`: rows=138, z=[0.00..63.24]
  - `B1_SAFETYSIGN`: rows=330, z=[36.91..67.96]
  - `B2_SURFACELINEMARK`: rows=877, z=[34.32..61.24]
  - `B3_SURFACEMARK`: rows=486, z=[34.36..61.79]
  - `C1_TRAFFICLIGHT`: rows=151, z=[37.56..67.03]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=104, z=[34.34..62.99]
  - `C6_POSTPOINT`: rows=211, z=[34.49..61.96]
- ControlPoint: GCP_Ground_Survey=6, GCP_Laser_Measure=1, LCP_Laser_Measure=18, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC008_001.ie.txt` — size=935.9 MB, ~4123392 rows, duration≈32987.0s, first=([127.07406084444445, 37.51316478333333]), last=([127.07401840277777, 37.51321140277778])
- META xlsx: `META_서울특별시_강남구_삼성로.xlsx`

### SEC009 — SEC009_테헤란로87길_봉은사로86길
- HDMap UTM52N bbox: (328213.1, 4152996.4) → (328488.4, 4153599.0)
- HDMap WGS84 bbox: (127.056383, 37.507937) → (127.059356, 37.513417)
- HDMap centroid lon/lat: (127.057869, 37.510677)
- Layers:
  - `A1_NODE`: rows=100, z=[41.63..45.17]
  - `A2_LINK`: rows=105, z=[41.50..45.59]
  - `A4_SUBSIDIARYSECTION`: rows=17, z=[41.60..45.90]
  - `B1_SAFETYSIGN`: rows=37, z=[43.97..51.40]
  - `B2_SURFACELINEMARK`: rows=189, z=[41.47..45.55]
  - `B3_SURFACEMARK`: rows=92, z=[41.50..45.83]
  - `C1_TRAFFICLIGHT`: rows=26, z=[45.85..50.31]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=23, z=[41.46..45.62]
  - `C6_POSTPOINT`: rows=19, z=[41.84..45.25]
- ControlPoint: GCP_Ground_Survey=3, GCP_Laser_Measure=1, LCP_Laser_Measure=6, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC009_001.ie.txt` — size=935.9 MB, ~4123392 rows, duration≈32987.0s, first=([127.07406084444445, 37.51316478333333]), last=([127.07401840277777, 37.51321140277778])
- META xlsx: `META_서울특별시_강남구_테헤란로87길_봉은사로86길.xlsx`

### SEC010 — SEC010_테헤란로98길
- HDMap UTM52N bbox: (328717.4, 4152904.3) → (328773.9, 4153019.1)
- HDMap WGS84 bbox: (127.062107, 37.507202) → (127.062719, 37.508246)
- HDMap centroid lon/lat: (127.062413, 37.507724)
- Layers:
  - `A1_NODE`: rows=6, z=[40.84..42.88]
  - `A2_LINK`: rows=6, z=[40.80..43.05]
  - `A4_SUBSIDIARYSECTION`: rows=5, z=[40.79..43.27]
  - `B1_SAFETYSIGN`: rows=4, z=[43.99..45.54]
  - `B2_SURFACELINEMARK`: rows=14, z=[40.76..43.05]
  - `B3_SURFACEMARK`: rows=4, z=[40.81..43.18]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=7, z=[40.79..43.02]
  - `C6_POSTPOINT`: rows=2, z=[40.88..41.78]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=4, MMP_Laser_Measure=2, MMP_Vector_Measure=2
- GNSS `GNSS-INS_서울특별시_강남구_SEC010_001.ie.txt` — size=935.9 MB, ~4123392 rows, duration≈32987.0s, first=([127.07406084444445, 37.51316478333333]), last=([127.07401840277777, 37.51321140277778])
- META xlsx: `META_서울특별시_강남구_테헤란로98길.xlsx`

### SEC011 — SEC011_테헤란로115길_봉은사로113길
- HDMap UTM52N bbox: (329076.4, 4153806.7) → (329138.4, 4153934.3)
- HDMap WGS84 bbox: (127.065957, 37.515397) → (127.066628, 37.516558)
- HDMap centroid lon/lat: (127.066292, 37.515977)
- Layers:
  - `A1_NODE`: rows=10, z=[43.53..43.74]
  - `A2_LINK`: rows=14, z=[43.25..44.48]
  - `A4_SUBSIDIARYSECTION`: rows=4, z=[43.35..44.08]
  - `B1_SAFETYSIGN`: rows=0
  - `B2_SURFACELINEMARK`: rows=25, z=[43.33..44.60]
  - `B3_SURFACEMARK`: rows=6, z=[43.53..44.29]
  - `C1_TRAFFICLIGHT`: rows=0
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=7, z=[43.32..44.56]
  - `C6_POSTPOINT`: rows=0
- ControlPoint: GCP_Ground_Survey=3, GCP_Laser_Measure=1, LCP_Laser_Measure=22, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC011_001.ie.txt` — size=237.7 MB, ~None rows, duration≈Nones, first=(None), last=(None)
- META xlsx: `META_서울특별시_강남구_테헤란로115길_봉은사로113길.xlsx`

### SEC012 — SEC012_일원로
- HDMap UTM52N bbox: (330203.5, 4150772.4) → (330445.9, 4151401.4)
- HDMap WGS84 bbox: (127.079404, 37.488271) → (127.081999, 37.493981)
- HDMap centroid lon/lat: (127.080701, 37.491126)
- Layers:
  - `A1_NODE`: rows=65, z=[45.26..48.95]
  - `A2_LINK`: rows=72, z=[45.10..48.95]
  - `A3_DRIVEWAYSECTION`: rows=5, z=[45.21..47.94]
  - `A4_SUBSIDIARYSECTION`: rows=19, z=[45.17..49.21]
  - `B1_SAFETYSIGN`: rows=62, z=[48.58..55.33]
  - `B2_SURFACELINEMARK`: rows=110, z=[45.04..48.98]
  - `B3_SURFACEMARK`: rows=49, z=[45.10..48.78]
  - `C1_TRAFFICLIGHT`: rows=39, z=[48.71..54.37]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=40, z=[45.01..48.98]
  - `C6_POSTPOINT`: rows=43, z=[45.27..48.76]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=10, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC012_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_일원로.xlsx`

### SEC013 — SEC013_양재대로55길_개포로140길
- HDMap UTM52N bbox: (330786.5, 4151008.7) → (331003.6, 4151596.0)
- HDMap WGS84 bbox: (127.085940, 37.490506) → (127.088261, 37.495837)
- HDMap centroid lon/lat: (127.087100, 37.493172)
- Layers:
  - `A1_NODE`: rows=33, z=[41.73..43.47]
  - `A2_LINK`: rows=38, z=[41.71..43.55]
  - `A3_DRIVEWAYSECTION`: rows=1, z=[42.23..43.49]
  - `A4_SUBSIDIARYSECTION`: rows=11, z=[41.77..43.70]
  - `B1_SAFETYSIGN`: rows=62, z=[44.19..49.90]
  - `B2_SURFACELINEMARK`: rows=94, z=[41.63..43.54]
  - `B3_SURFACEMARK`: rows=22, z=[41.59..43.48]
  - `C1_TRAFFICLIGHT`: rows=26, z=[44.60..49.50]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=16, z=[41.59..43.42]
  - `C6_POSTPOINT`: rows=40, z=[41.62..43.66]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=8, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC013_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_양재대로55길_개포로140길.xlsx`

### SEC014 — SEC014_헌릉로757길
- HDMap UTM52N bbox: (333099.2, 4148480.6) → (333877.3, 4149886.1)
- HDMap WGS84 bbox: (127.112661, 37.468152) → (127.121138, 37.480955)
- HDMap centroid lon/lat: (127.116899, 37.474553)
- Layers:
  - `A1_NODE`: rows=108, z=[41.56..45.95]
  - `A2_LINK`: rows=127, z=[41.55..46.02]
  - `A4_SUBSIDIARYSECTION`: rows=11, z=[12.55..46.02]
  - `B1_SAFETYSIGN`: rows=49, z=[43.93..52.22]
  - `B2_SURFACELINEMARK`: rows=224, z=[41.46..45.94]
  - `B3_SURFACEMARK`: rows=101, z=[41.57..45.70]
  - `C1_TRAFFICLIGHT`: rows=48, z=[44.58..51.58]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=13, z=[41.43..45.77]
  - `C6_POSTPOINT`: rows=48, z=[41.61..45.84]
- ControlPoint: GCP_Ground_Survey=5, GCP_Laser_Measure=2, LCP_Laser_Measure=34, MMP_Laser_Measure=2, MMP_Vector_Measure=2
- GNSS `GNSS-INS_서울특별시_강남구_SEC014_001.ie.txt` — size=278.6 MB, ~None rows, duration≈Nones, first=(None), last=(None)
- META xlsx: `META_서울특별시_강남구_헌릉로757길.xlsx`

### SEC015 — SEC015_헌릉로718길_성남대로
- HDMap UTM52N bbox: (333585.6, 4148257.5) → (334295.7, 4148395.1)
- HDMap WGS84 bbox: (127.118209, 37.466230) → (127.126204, 37.467598)
- HDMap centroid lon/lat: (127.122206, 37.466914)
- Layers:
  - `A1_NODE`: rows=32, z=[40.87..46.31]
  - `A2_LINK`: rows=33, z=[40.76..46.32]
  - `A3_DRIVEWAYSECTION`: rows=1, z=[45.75..46.30]
  - `A4_SUBSIDIARYSECTION`: rows=13, z=[23.01..46.42]
  - `B1_SAFETYSIGN`: rows=10, z=[44.10..52.31]
  - `B2_SURFACELINEMARK`: rows=118, z=[40.72..46.36]
  - `B3_SURFACEMARK`: rows=6, z=[41.20..45.84]
  - `C1_TRAFFICLIGHT`: rows=18, z=[46.48..51.70]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=27, z=[40.69..46.31]
  - `C5_HEIGHTBARRIER`: rows=4, z=[46.81..53.52]
  - `C6_POSTPOINT`: rows=8, z=[40.88..45.81]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=10, MMP_Laser_Measure=2, MMP_Vector_Measure=2
- GNSS `GNSS-INS_서울특별시_강남구_SEC015_001.ie.txt` — size=665.8 MB, ~None rows, duration≈Nones, first=(None), last=(None)
- META xlsx: `META_서울특별시_강남구_헌릉로718길_성남대로.xlsx`

### SEC016 — SEC016_밤고개로21길
- HDMap UTM52N bbox: (332582.0, 4149016.1) → (333498.6, 4149184.3)
- HDMap WGS84 bbox: (127.106693, 37.472883) → (127.117016, 37.474564)
- HDMap centroid lon/lat: (127.111854, 37.473723)
- Layers:
  - `A1_NODE`: rows=96, z=[41.45..45.30]
  - `A2_LINK`: rows=110, z=[41.44..45.33]
  - `A3_DRIVEWAYSECTION`: rows=5, z=[41.36..45.28]
  - `A4_SUBSIDIARYSECTION`: rows=39, z=[41.55..45.55]
  - `B1_SAFETYSIGN`: rows=111, z=[43.53..51.96]
  - `B2_SURFACELINEMARK`: rows=230, z=[41.38..45.34]
  - `B3_SURFACEMARK`: rows=105, z=[41.52..45.35]
  - `C1_TRAFFICLIGHT`: rows=65, z=[44.78..51.26]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=22, z=[41.36..45.26]
  - `C6_POSTPOINT`: rows=80, z=[41.59..45.44]
- ControlPoint: GCP_Ground_Survey=3, GCP_Laser_Measure=1, LCP_Laser_Measure=27, MMP_Laser_Measure=2, MMP_Vector_Measure=2
- GNSS `GNSS-INS_서울특별시_강남구_SEC016_001.ie.txt` — size=278.6 MB, ~None rows, duration≈Nones, first=(None), last=(None)
- META xlsx: `META_서울특별시_강남구_밤고개로21길.xlsx`

### SEC017 — SEC017_자곡로_1
- HDMap UTM52N bbox: (331233.6, 4148173.1) → (332536.0, 4149318.6)
- HDMap WGS84 bbox: (127.091645, 37.465043) → (127.106104, 37.475600)
- HDMap centroid lon/lat: (127.098874, 37.470321)
- Layers:
  - `A1_NODE`: rows=219, z=[43.05..75.97]
  - `A2_LINK`: rows=252, z=[42.02..75.97]
  - `A3_DRIVEWAYSECTION`: rows=23, z=[48.09..76.01]
  - `A4_SUBSIDIARYSECTION`: rows=47, z=[27.57..76.12]
  - `B1_SAFETYSIGN`: rows=257, z=[45.61..82.90]
  - `B2_SURFACELINEMARK`: rows=439, z=[41.79..75.97]
  - `B3_SURFACEMARK`: rows=170, z=[41.79..75.92]
  - `C1_TRAFFICLIGHT`: rows=126, z=[45.07..81.45]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=45, z=[41.78..76.00]
  - `C5_HEIGHTBARRIER`: rows=2, z=[73.17..76.62]
  - `C6_POSTPOINT`: rows=150, z=[42.02..75.83]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=16, MMP_Laser_Measure=2, MMP_Vector_Measure=2
- GNSS `GNSS-INS_서울특별시_강남구_SEC017_001.ie.txt` — size=278.6 MB, ~None rows, duration≈Nones, first=(None), last=(None)
- META xlsx: `META_서울특별시_강남구_자곡로_1.xlsx`

### SEC018 — SEC018_자곡로_2
- HDMap UTM52N bbox: (332568.7, 4149301.5) → (333249.4, 4149610.6)
- HDMap WGS84 bbox: (127.106478, 37.475452) → (127.114103, 37.478359)
- HDMap centroid lon/lat: (127.110290, 37.476905)
- Layers:
  - `A1_NODE`: rows=60, z=[40.87..45.33]
  - `A2_LINK`: rows=69, z=[40.15..45.39]
  - `A4_SUBSIDIARYSECTION`: rows=15, z=[40.20..45.49]
  - `B1_SAFETYSIGN`: rows=31, z=[43.45..52.02]
  - `B2_SURFACELINEMARK`: rows=145, z=[40.10..45.40]
  - `B3_SURFACEMARK`: rows=69, z=[40.17..45.47]
  - `C1_TRAFFICLIGHT`: rows=27, z=[43.58..50.98]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=11, z=[40.02..45.30]
  - `C6_POSTPOINT`: rows=25, z=[40.38..45.52]
- ControlPoint: GCP_Ground_Survey=3, GCP_Laser_Measure=2, LCP_Laser_Measure=16, MMP_Laser_Measure=2, MMP_Vector_Measure=2
- GNSS `GNSS-INS_서울특별시_강남구_SEC018_001.ie.txt` — size=278.6 MB, ~None rows, duration≈Nones, first=(None), last=(None)
- META xlsx: `META_서울특별시_강남구_자곡로_2.xlsx`

### SEC019 — SEC019_광평로_1
- HDMap UTM52N bbox: (329859.7, 4150116.0) → (332197.4, 4150641.9)
- HDMap WGS84 bbox: (127.075669, 37.482294) → (127.101976, 37.487459)
- HDMap centroid lon/lat: (127.088822, 37.484877)
- Layers:
  - `A1_NODE`: rows=270, z=[41.88..79.92]
  - `A2_LINK`: rows=296, z=[41.81..79.92]
  - `A3_DRIVEWAYSECTION`: rows=2, z=[66.39..74.98]
  - `A4_SUBSIDIARYSECTION`: rows=27, z=[41.62..80.14]
  - `B1_SAFETYSIGN`: rows=234, z=[44.18..86.38]
  - `B2_SURFACELINEMARK`: rows=444, z=[41.69..79.67]
  - `B3_SURFACEMARK`: rows=196, z=[41.67..79.77]
  - `C1_TRAFFICLIGHT`: rows=92, z=[44.78..85.55]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=42, z=[41.66..79.72]
  - `C6_POSTPOINT`: rows=115, z=[42.08..79.90]
- ControlPoint: GCP_Ground_Survey=5, GCP_Laser_Measure=1, LCP_Laser_Measure=24, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `2023-MAY-17_202305180540M21.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- GNSS `GNSS-INS_서울특별시_강남구_SEC019_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_광평로_1.xlsx`

### SEC020 — SEC020_광평로_2
- HDMap UTM52N bbox: (332144.4, 4150614.3) → (332826.6, 4150876.3)
- HDMap WGS84 bbox: (127.101383, 37.487201) → (127.109036, 37.489685)
- HDMap centroid lon/lat: (127.105209, 37.488443)
- Layers:
  - `A1_NODE`: rows=54, z=[42.11..48.71]
  - `A2_LINK`: rows=61, z=[42.01..51.17]
  - `A3_DRIVEWAYSECTION`: rows=1, z=[42.86..51.03]
  - `A4_SUBSIDIARYSECTION`: rows=5, z=[42.16..51.37]
  - `B1_SAFETYSIGN`: rows=13, z=[44.56..55.33]
  - `B2_SURFACELINEMARK`: rows=101, z=[41.98..51.19]
  - `B3_SURFACEMARK`: rows=36, z=[41.98..50.89]
  - `C1_TRAFFICLIGHT`: rows=10, z=[44.80..48.46]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=9, z=[41.99..51.03]
  - `C6_POSTPOINT`: rows=7, z=[42.41..50.73]
- ControlPoint: GCP_Ground_Survey=3, GCP_Laser_Measure=1, LCP_Laser_Measure=6, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC020_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_광평로_2.xlsx`

### SEC021 — SEC021_마방로_개포로
- HDMap UTM52N bbox: (326549.5, 4149223.1) → (329650.6, 4151138.7)
- HDMap WGS84 bbox: (127.038460, 37.473635) → (127.073068, 37.491468)
- HDMap centroid lon/lat: (127.055762, 37.482553)
- Layers:
  - `A1_NODE`: rows=238, z=[41.19..47.46]
  - `A2_LINK`: rows=294, z=[41.16..47.50]
  - `A3_DRIVEWAYSECTION`: rows=6, z=[41.14..47.56]
  - `A4_SUBSIDIARYSECTION`: rows=47, z=[41.23..47.84]
  - `B1_SAFETYSIGN`: rows=330, z=[43.63..54.21]
  - `B2_SURFACELINEMARK`: rows=524, z=[41.08..47.56]
  - `B3_SURFACEMARK`: rows=169, z=[41.11..47.73]
  - `C1_TRAFFICLIGHT`: rows=179, z=[44.16..53.39]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=221, z=[0.00..47.46]
  - `C5_HEIGHTBARRIER`: rows=6, z=[48.43..54.15]
  - `C6_POSTPOINT`: rows=211, z=[41.39..48.02]
- ControlPoint: GCP_Ground_Survey=5, GCP_Laser_Measure=1, LCP_Laser_Measure=12, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC021_001.ie.txt` — size=1253.2 MB, ~5521517 rows, duration≈44172.0s, first=([127.07406155277778, 37.513216475]), last=([127.07584860555555, 37.51514618611111])
- META xlsx: `META_서울특별시_강남구_마방로_개포로.xlsx`

### SEC022 — SEC022_개포로
- HDMap UTM52N bbox: (329601.7, 4151119.3) → (331105.3, 4151687.7)
- HDMap WGS84 bbox: (127.072520, 37.491285) → (127.089389, 37.496681)
- HDMap centroid lon/lat: (127.080954, 37.493984)
- Layers:
  - `A1_NODE`: rows=86, z=[40.38..47.62]
  - `A2_LINK`: rows=100, z=[37.88..47.62]
  - `A3_DRIVEWAYSECTION`: rows=1, z=[23.36..47.71]
  - `A4_SUBSIDIARYSECTION`: rows=21, z=[37.95..49.13]
  - `B1_SAFETYSIGN`: rows=136, z=[42.08..54.39]
  - `B2_SURFACELINEMARK`: rows=204, z=[37.86..47.71]
  - `B3_SURFACEMARK`: rows=127, z=[37.90..46.43]
  - `C1_TRAFFICLIGHT`: rows=61, z=[44.01..53.41]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=63, z=[37.87..47.68]
  - `C5_HEIGHTBARRIER`: rows=1, z=[45.68..45.76]
  - `C6_POSTPOINT`: rows=93, z=[37.82..47.89]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=8, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC022_001.ie.txt` — size=1253.2 MB, ~5521517 rows, duration≈44172.0s, first=([127.07406155277778, 37.513216475]), last=([127.07584860555555, 37.51514618611111])
- META xlsx: `META_서울특별시_강남구_개포로.xlsx`

### SEC023 — SEC023_양재천로
- HDMap UTM52N bbox: (326592.2, 4149438.1) → (329483.8, 4151633.5)
- HDMap WGS84 bbox: (127.038892, 37.475580) → (127.071068, 37.495896)
- HDMap centroid lon/lat: (127.054977, 37.485739)
- Layers:
  - `A1_NODE`: rows=74, z=[37.22..43.62]
  - `A2_LINK`: rows=88, z=[37.08..44.09]
  - `A3_DRIVEWAYSECTION`: rows=1, z=[37.17..39.00]
  - `A4_SUBSIDIARYSECTION`: rows=51, z=[37.20..44.45]
  - `B1_SAFETYSIGN`: rows=262, z=[38.84..48.61]
  - `B2_SURFACELINEMARK`: rows=387, z=[37.05..44.13]
  - `B3_SURFACEMARK`: rows=73, z=[37.17..44.34]
  - `C1_TRAFFICLIGHT`: rows=52, z=[40.58..49.02]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=60, z=[37.03..44.05]
  - `C5_HEIGHTBARRIER`: rows=11, z=[42.15..44.97]
  - `C6_POSTPOINT`: rows=157, z=[37.08..44.05]
- ControlPoint: GCP_Ground_Survey=6, GCP_Laser_Measure=1, LCP_Laser_Measure=12, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC023_001.ie.txt` — size=1253.2 MB, ~5521517 rows, duration≈44172.0s, first=([127.07406155277778, 37.513216475]), last=([127.07584860555555, 37.51514618611111])
- META xlsx: `META_서울특별시_강남구_양재천로.xlsx`

### SEC024 — SEC024_도곡로_1
- HDMap UTM52N bbox: (325951.6, 4150997.1) → (329216.6, 4152214.9)
- HDMap WGS84 bbox: (127.031283, 37.489503) → (127.067912, 37.501083)
- HDMap centroid lon/lat: (127.049596, 37.495295)
- Layers:
  - `A1_NODE`: rows=535, z=[38.07..58.13]
  - `A2_LINK`: rows=607, z=[38.05..59.59]
  - `A3_DRIVEWAYSECTION`: rows=3, z=[40.95..41.99]
  - `A4_SUBSIDIARYSECTION`: rows=86, z=[-3745194030963157933202686904277154480831961098125788061170287062092603506099265644721854541199733481173547633681101831478053240580248758388138697680656371264206435458348091326589038642621202323578426577713959788657736811658809227392080434061176568598314045175924281473007139824160406418605060003706336968704.00..59.79]
  - `B1_SAFETYSIGN`: rows=401, z=[40.28..65.41]
  - `B2_SURFACELINEMARK`: rows=876, z=[37.99..59.60]
  - `B3_SURFACEMARK`: rows=472, z=[38.05..59.48]
  - `C1_TRAFFICLIGHT`: rows=149, z=[41.20..64.02]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=84, z=[37.99..59.43]
  - `C6_POSTPOINT`: rows=231, z=[38.23..59.59]
- ControlPoint: GCP_Ground_Survey=6, GCP_Laser_Measure=1, LCP_Laser_Measure=10, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC024_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_도곡로_1.xlsx`

### SEC025 — SEC025_도곡로_2
- HDMap UTM52N bbox: (329141.4, 4152195.7) → (330226.2, 4152812.0)
- HDMap WGS84 bbox: (127.067067, 37.500896) → (127.079189, 37.506648)
- HDMap centroid lon/lat: (127.073128, 37.503773)
- Layers:
  - `A1_NODE`: rows=132, z=[37.34..45.53]
  - `A2_LINK`: rows=140, z=[37.34..45.57]
  - `A3_DRIVEWAYSECTION`: rows=3, z=[40.87..45.62]
  - `A4_SUBSIDIARYSECTION`: rows=27, z=[37.35..45.71]
  - `B1_SAFETYSIGN`: rows=57, z=[39.67..51.88]
  - `B2_SURFACELINEMARK`: rows=201, z=[37.30..45.61]
  - `B3_SURFACEMARK`: rows=69, z=[37.30..42.22]
  - `C1_TRAFFICLIGHT`: rows=30, z=[40.58..50.72]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=29, z=[37.26..45.62]
  - `C5_HEIGHTBARRIER`: rows=2, z=[54.55..55.05]
  - `C6_POSTPOINT`: rows=39, z=[37.45..45.57]
- ControlPoint: GCP_Ground_Survey=4, GCP_Laser_Measure=1, LCP_Laser_Measure=10, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC025_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_도곡로_2.xlsx`

### SEC026 — SEC026_역삼로
- HDMap UTM52N bbox: (325864.3, 4151392.6) → (328959.9, 4152680.8)
- HDMap WGS84 bbox: (127.030203, 37.493050) → (127.064901, 37.505233)
- HDMap centroid lon/lat: (127.047550, 37.499143)
- Layers:
  - `A1_NODE`: rows=137, z=[40.65..64.36]
  - `A2_LINK`: rows=181, z=[40.59..66.29]
  - `A3_DRIVEWAYSECTION`: rows=2, z=[44.35..61.28]
  - `A4_SUBSIDIARYSECTION`: rows=73, z=[40.65..66.61]
  - `B1_SAFETYSIGN`: rows=290, z=[42.92..73.18]
  - `B2_SURFACELINEMARK`: rows=455, z=[40.49..66.30]
  - `B3_SURFACEMARK`: rows=167, z=[40.59..66.13]
  - `C1_TRAFFICLIGHT`: rows=154, z=[43.72..72.37]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=97, z=[40.49..66.42]
  - `C6_POSTPOINT`: rows=186, z=[40.65..66.53]
- ControlPoint: GCP_Ground_Survey=6, GCP_Laser_Measure=1, LCP_Laser_Measure=8, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC026_001.ie.txt` — size=268.8 MB, ~1184143 rows, duration≈9473.0s, first=([127.07400953333332, 37.513405266666666]), last=([127.14703161111112, 37.610644630555555])
- META xlsx: `META_서울특별시_강남구_역삼로.xlsx`

### SEC027 — SEC027_삼성로86길_영동대로85길
- HDMap UTM52N bbox: (328277.8, 4152712.5) → (328845.4, 4152934.4)
- HDMap WGS84 bbox: (127.057181, 37.505392) → (127.063547, 37.507497)
- HDMap centroid lon/lat: (127.060364, 37.506444)
- Layers:
  - `A1_NODE`: rows=32, z=[43.05..46.81]
  - `A2_LINK`: rows=35, z=[42.88..47.09]
  - `A4_SUBSIDIARYSECTION`: rows=15, z=[42.87..47.14]
  - `B1_SAFETYSIGN`: rows=15, z=[46.63..52.40]
  - `B2_SURFACELINEMARK`: rows=92, z=[42.93..47.04]
  - `B3_SURFACEMARK`: rows=30, z=[43.10..47.72]
  - `C1_TRAFFICLIGHT`: rows=5, z=[50.80..51.55]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=26, z=[42.85..47.16]
  - `C6_POSTPOINT`: rows=10, z=[43.35..46.17]
- ControlPoint: GCP_Ground_Survey=3, GCP_Laser_Measure=1, LCP_Laser_Measure=0, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC027_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_삼성로86길_영동대로85길.xlsx`

### SEC028 — SEC028_봉은사로_1
- HDMap UTM52N bbox: (325411.7, 4152669.7) → (326212.6, 4152976.8)
- HDMap WGS84 bbox: (127.024782, 37.504469) → (127.033765, 37.507386)
- HDMap centroid lon/lat: (127.029274, 37.505928)
- Layers:
  - `A1_NODE`: rows=65, z=[45.26..74.46]
  - `A2_LINK`: rows=75, z=[45.20..74.46]
  - `A4_SUBSIDIARYSECTION`: rows=17, z=[47.31..74.78]
  - `B1_SAFETYSIGN`: rows=48, z=[48.26..80.95]
  - `B2_SURFACELINEMARK`: rows=155, z=[45.19..74.28]
  - `B3_SURFACEMARK`: rows=106, z=[44.79..74.54]
  - `C1_TRAFFICLIGHT`: rows=27, z=[47.67..79.78]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=28, z=[45.22..74.31]
  - `C6_POSTPOINT`: rows=32, z=[44.88..74.38]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=12, MMP_Laser_Measure=5, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC028_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_봉은사로_1.xlsx`

### SEC029 — SEC029_봉은사로_2
- HDMap UTM52N bbox: (326239.0, 4152961.7) → (326588.8, 4153111.6)
- HDMap WGS84 bbox: (127.034067, 37.507255) → (127.037988, 37.508672)
- HDMap centroid lon/lat: (127.036028, 37.507963)
- Layers:
  - `A1_NODE`: rows=29, z=[60.18..64.12]
  - `A2_LINK`: rows=34, z=[59.59..64.12]
  - `A4_SUBSIDIARYSECTION`: rows=9, z=[59.59..64.62]
  - `B1_SAFETYSIGN`: rows=16, z=[62.45..69.64]
  - `B2_SURFACELINEMARK`: rows=69, z=[59.59..64.13]
  - `B3_SURFACEMARK`: rows=40, z=[59.51..63.95]
  - `C1_TRAFFICLIGHT`: rows=6, z=[64.36..67.10]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=8, z=[59.58..63.98]
  - `C6_POSTPOINT`: rows=14, z=[59.96..64.18]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=12, MMP_Laser_Measure=1, MMP_Vector_Measure=1
- GNSS `GNSS-INS_서울특별시_강남구_SEC029_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_봉은사로_2.xlsx`

### SEC030 — SEC030_봉은사로_3
- HDMap UTM52N bbox: (326667.5, 4153113.1) → (327098.3, 4153286.7)
- HDMap WGS84 bbox: (127.038878, 37.508699) → (127.043708, 37.510344)
- HDMap centroid lon/lat: (127.041293, 37.509522)
- Layers:
  - `A1_NODE`: rows=66, z=[64.51..70.06]
  - `A2_LINK`: rows=72, z=[62.70..70.06]
  - `A4_SUBSIDIARYSECTION`: rows=10, z=[62.65..70.11]
  - `B1_SAFETYSIGN`: rows=18, z=[66.13..76.09]
  - `B2_SURFACELINEMARK`: rows=131, z=[62.54..70.06]
  - `B3_SURFACEMARK`: rows=46, z=[62.76..69.73]
  - `C1_TRAFFICLIGHT`: rows=14, z=[71.38..75.26]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=10, z=[62.52..69.92]
  - `C6_POSTPOINT`: rows=12, z=[62.77..70.10]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=12, MMP_Laser_Measure=1, MMP_Vector_Measure=1
- GNSS `GNSS-INS_서울특별시_강남구_SEC030_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_봉은사로_3.xlsx`

### SEC031 — SEC031_봉은사로_4
- HDMap UTM52N bbox: (327125.3, 4153270.2) → (327935.2, 4153575.9)
- HDMap WGS84 bbox: (127.044018, 37.510201) → (127.053104, 37.513106)
- HDMap centroid lon/lat: (127.048561, 37.511653)
- Layers:
  - `A1_NODE`: rows=127, z=[52.44..66.24]
  - `A2_LINK`: rows=131, z=[52.44..66.32]
  - `A4_SUBSIDIARYSECTION`: rows=16, z=[52.36..66.50]
  - `B1_SAFETYSIGN`: rows=45, z=[56.20..72.73]
  - `B2_SURFACELINEMARK`: rows=233, z=[52.38..66.33]
  - `B3_SURFACEMARK`: rows=99, z=[52.27..66.27]
  - `C1_TRAFFICLIGHT`: rows=25, z=[57.39..71.81]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=19, z=[52.39..66.35]
  - `C6_POSTPOINT`: rows=17, z=[53.22..66.31]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=16, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC031_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_봉은사로_4.xlsx`

### SEC032 — SEC032_봉은사로_5
- HDMap UTM52N bbox: (327968.1, 4153555.2) → (328529.1, 4153694.5)
- HDMap WGS84 bbox: (127.053481, 37.512926) → (127.059793, 37.514285)
- HDMap centroid lon/lat: (127.056637, 37.513606)
- Layers:
  - `A1_NODE`: rows=87, z=[42.00..52.58]
  - `A2_LINK`: rows=96, z=[42.00..52.60]
  - `A4_SUBSIDIARYSECTION`: rows=11, z=[42.11..53.03]
  - `B1_SAFETYSIGN`: rows=28, z=[46.11..59.46]
  - `B2_SURFACELINEMARK`: rows=140, z=[41.90..52.63]
  - `B3_SURFACEMARK`: rows=61, z=[41.41..52.92]
  - `C1_TRAFFICLIGHT`: rows=20, z=[46.50..52.50]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=14, z=[41.88..52.66]
  - `C6_POSTPOINT`: rows=17, z=[43.52..52.77]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=12, MMP_Laser_Measure=4, MMP_Vector_Measure=4
- GNSS `GNSS-INS_서울특별시_강남구_SEC032_001.ie.txt` — size=917.2 MB, ~4040767 rows, duration≈32326.0s, first=([127.07406068611111, 37.5132057]), last=([127.07395239722221, 37.51361538611111])
- META xlsx: `META_서울특별시_강남구_봉은사로_5.xlsx`

### SEC033 — SEC033_봉은사로_6
- HDMap UTM52N bbox: (329143.2, 4153800.0) → (329428.2, 4153848.5)
- HDMap WGS84 bbox: (127.066714, 37.515349) → (127.069925, 37.515839)
- HDMap centroid lon/lat: (127.068320, 37.515594)
- Layers:
  - `A1_NODE`: rows=11, z=[45.17..46.61]
  - `A2_LINK`: rows=14, z=[45.07..46.62]
  - `A3_DRIVEWAYSECTION`: rows=4, z=[45.05..46.65]
  - `A4_SUBSIDIARYSECTION`: rows=4, z=[45.00..46.74]
  - `B1_SAFETYSIGN`: rows=21, z=[47.14..52.67]
  - `B2_SURFACELINEMARK`: rows=23, z=[45.03..46.65]
  - `B3_SURFACEMARK`: rows=11, z=[44.80..46.25]
  - `C1_TRAFFICLIGHT`: rows=5, z=[47.88..50.98]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=10, z=[45.05..46.65]
  - `C5_HEIGHTBARRIER`: rows=3, z=[51.06..54.28]
  - `C6_POSTPOINT`: rows=11, z=[44.98..46.52]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=16, MMP_Laser_Measure=3, MMP_Vector_Measure=3
- GNSS `GNSS-INS_서울특별시_강남구_SEC033_001.ie.txt` — size=237.7 MB, ~None rows, duration≈Nones, first=(None), last=(None)
- META xlsx: `META_서울특별시_강남구_봉은사로_6.xlsx`

### SEC034 — SEC034_선릉로190길
- HDMap UTM52N bbox: (326974.2, 4155129.2) → (328056.9, 4155535.3)
- HDMap WGS84 bbox: (127.041871, 37.526919) → (127.054023, 37.530780)
- HDMap centroid lon/lat: (127.047947, 37.528850)
- Layers:
  - `A1_NODE`: rows=33, z=[40.31..43.87]
  - `A2_LINK`: rows=44, z=[39.68..44.24]
  - `A3_DRIVEWAYSECTION`: rows=2, z=[43.43..43.88]
  - `A4_SUBSIDIARYSECTION`: rows=13, z=[39.60..44.30]
  - `B1_SAFETYSIGN`: rows=62, z=[42.05..50.75]
  - `B2_SURFACELINEMARK`: rows=82, z=[39.65..44.25]
  - `B3_SURFACEMARK`: rows=10, z=[39.67..43.73]
  - `C1_TRAFFICLIGHT`: rows=4, z=[46.42..46.52]
  - `C3_VEHICLEPROTECTIONSAFETY`: rows=19, z=[39.56..44.11]
  - `C6_POSTPOINT`: rows=40, z=[39.71..44.12]
- ControlPoint: GCP_Ground_Survey=2, GCP_Laser_Measure=1, LCP_Laser_Measure=4, MMP_Laser_Measure=2, MMP_Vector_Measure=2
- GNSS `GNSS-INS_서울특별시_강남구_SEC034_001.ie.txt` — size=99.9 MB, ~440142 rows, duration≈3521.0s, first=([127.01767349444444, 37.526520166666664]), last=([127.13413635277779, 37.38338535555555])
- META xlsx: `META_서울특별시_강남구_선릉로190길.xlsx`
