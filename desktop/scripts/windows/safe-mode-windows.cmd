@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist ".venv\Scripts\pythonw.exe" (
  echo Run setup-windows.cmd first.
  pause
  exit /b 1
)
echo Safe mode pauses motion and cancels pending work. A fresh launch uses software graphics.
echo If Seneca is already running, its session enters quiet recovery; quit and relaunch for software graphics.
start "Seneca Safe Mode" ".venv\Scripts\pythonw.exe" -m seneca_desktop --safe-mode
