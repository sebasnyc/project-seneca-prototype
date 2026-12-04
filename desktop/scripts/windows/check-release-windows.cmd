@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Run setup-windows.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m seneca_desktop --diagnostics
".venv\Scripts\python.exe" -m seneca_desktop --verify-package
if errorlevel 1 (
  echo Source integrity check failed or no manifest is available. No repair or upload was attempted.
) else (
  echo Source integrity matches the included unsigned manifest. This is not a publisher signature or Windows certification.
)
pause
