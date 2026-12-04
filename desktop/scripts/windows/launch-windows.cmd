@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist ".venv\Scripts\pythonw.exe" (
  echo Run setup-windows.cmd first.
  pause
  exit /b 1
)
start "Seneca" ".venv\Scripts\pythonw.exe" -m seneca_desktop
