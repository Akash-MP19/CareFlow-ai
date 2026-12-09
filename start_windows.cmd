@echo off
setlocal
cd /d "%~dp0"
set "CF_PY="
if exist ".venv\Scripts\python.exe" set "CF_PY=.venv\Scripts\python.exe"
if not defined CF_PY if exist "..\CareFlow_AI_v031\.venv\Scripts\python.exe" set "CF_PY=..\CareFlow_AI_v031\.venv\Scripts\python.exe"
if not defined CF_PY if exist "..\.venv\Scripts\python.exe" set "CF_PY=..\.venv\Scripts\python.exe"
if not defined CF_PY (echo Run setup_windows.cmd first or use your existing environment's interpreter. & exit /b 1)
set OMP_NUM_THREADS=1
set OPENBLAS_NUM_THREADS=1
set MKL_NUM_THREADS=1
"%CF_PY%" -c "import fastapi,numpy,sklearn,catboost,lightgbm,xgboost" || (echo Selected environment lacks dependencies. Run setup_windows.cmd. & exit /b 1)
"%CF_PY%" -m uvicorn app:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers --no-access-log
