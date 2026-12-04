@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
py -3.12 --version >nul 2>&1
if errorlevel 1 (
  echo Install Python 3.12 for Windows from python.org, including the Python launcher.
  echo Then run this file again. Administrator access is not required.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto :failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failed
echo.
echo Setup finished. Run launch-windows.cmd to start Seneca.
pause
exit /b 0
:failed
echo Setup failed. Review the message above.
pause
exit /b 1
