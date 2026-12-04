@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Run setup-windows.cmd first.
  pause
  exit /b 1
)
echo Starting Seneca with visible diagnostics. Close Seneca to return here.
".venv\Scripts\python.exe" -m seneca_desktop %*
pause
