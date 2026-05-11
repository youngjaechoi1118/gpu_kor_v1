# GPUDrive 실행 환경 (verified 2026-05-08 18:05)

> 모든 GPUDrive 관련 명령은 이 환경에서 실행해야 합니다. 단순 `python ...` 으로는 madrona import 실패.

## Quick start

```bash
cd /home/youngjae/gpudrive
PYTHONPATH=/home/youngjae/gpudrive/build /home/youngjae/gpudrive/.venv/bin/python <스크립트>.py
```

또는 venv 활성 후:

```bash
source .venv/bin/activate
export PYTHONPATH=/home/youngjae/gpudrive/build
python <스크립트>.py
```

## 검증된 import 체인

```python
import madrona_gpudrive          # /home/youngjae/gpudrive/build/madrona_gpudrive.cpython-311-x86_64-linux-gnu.so
import gpudrive                  # /home/youngjae/gpudrive/gpudrive/__init__.py
from gpudrive.env.env_torch import GPUDriveTorchEnv   # OK
```

## 빌드 절차 (재빌드 필요 시)

```bash
cd /home/youngjae/gpudrive
source .venv/bin/activate           # Python 3.11.5 .venv 활성 (uv sync 로 만든 거)
rm -rf build                        # 이전 .so 정리
export CMAKE_POLICY_VERSION_MINIMUM=3.5    # meshoptimizer 의 cmake_minimum_required 워크어라운드
python build_gpudrive.py            # ~10 분
ls build/madrona_gpudrive*.so       # cpython-311 .so 확인
```

## 함정 / 주의

1. **시스템 Python (3.12) 으로 빌드하지 말 것**: `which python` 이 `/usr/bin/python3.12` 면 .so 가 cpython-312 로 만들어져 .venv (3.11) 에서 import 안 됨.
2. **CMAKE_POLICY_VERSION_MINIMUM 안 주면 fail**: `external/madrona/external/meshoptimizer/CMakeLists.txt` 의 `cmake_minimum_required` 가 너무 옛날 버전 (CMake 4.x 와 호환 안 됨).
3. **PYTHONPATH 빼먹으면 import error**: build/ 가 site-packages 에 설치되지 않으니 매번 PYTHONPATH 로 지정.

## 의존성 (uv sync 로 일괄 설치)

```
gymnasium, torch, geopandas (1.1.3), pyproj (3.7.2), numpy, pandas, pygame, ...
```

총 ~167 패키지. 자세한 목록은 `pyproject.toml` + `uv.lock`.
