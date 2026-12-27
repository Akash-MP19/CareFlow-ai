@echo off
setlocal
cd /d "%~dp0"
if not exist requirements.txt (echo Missing requirements.txt & exit /b 1)
if not exist .venv\Scripts\python.exe (
  where python >nul 2>&1 || (echo Install 64-bit Python 3.12 from python.org first. & exit /b 1)
  python -c "import sys,struct; assert sys.version_info[:2] in ((3,11),(3,12),(3,13)) and struct.calcsize('P')==8, 'Use Python 3.11-3.13 x64'" || exit /b 1
  python -m venv .venv || exit /b 1
)
.venv\Scripts\python.exe -c "import sys,struct; print(sys.version); assert sys.version_info[:2] in ((3,11),(3,12),(3,13)) and struct.calcsize('P')==8" || exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements.txt || (echo Dependency setup failed. Check your Python version and the installation output. & exit /b 1)
.venv\Scripts\python.exe -m pip check || exit /b 1
echo Setup complete. Run start_windows.cmd.
