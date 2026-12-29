@echo off
cd /d "%~dp0"
python scripts\run_app.py gui
if errorlevel 1 (
  echo Please install Python and the packages in requirements.txt.
  pause
)
