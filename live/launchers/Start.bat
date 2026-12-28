@echo off
cd /d "%~dp0"
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" 2>nul
if errorlevel 1 (
  echo Install Python 3 from python.org first, then open this again.
  pause
  exit /b 1
)
if exist .venv\ready goto run
echo First run: installing, about a minute...
py -3 -m venv .venv
.venv\Scripts\python -m pip install -q -r live\requirements.txt
if errorlevel 1 (
  echo Install failed.
  pause
  exit /b 1
)
echo ok> .venv\ready
:run
.venv\Scripts\python live\run.py start
pause
