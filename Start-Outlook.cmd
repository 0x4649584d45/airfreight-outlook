@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python app\server.py --port 0 --open
) else (
  py -3 app\server.py --port 0 --open
)
if errorlevel 1 pause
