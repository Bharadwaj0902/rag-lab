@echo off
cd /d "%~dp0"
setlocal
set PYTHONUTF8=1
".venv\Scripts\python.exe" run.py lecturelens %1
if errorlevel 1 (
  if "%~1"=="" pause
  exit /b 1
)
