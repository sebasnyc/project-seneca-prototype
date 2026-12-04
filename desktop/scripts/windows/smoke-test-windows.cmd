@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Run setup-windows.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m unittest discover -s tests -v
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m seneca_desktop.dev_main --smoke-test qa\windows-native-smoke.json
if errorlevel 1 goto :failed
echo Native smoke test passed. Results: qa\windows-native-smoke.json
pause
exit /b 0
:failed
echo A check failed. Review the output and the QA report if present.
pause
exit /b 1
