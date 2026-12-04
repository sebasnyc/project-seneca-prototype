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
".venv\Scripts\python.exe" -m seneca_desktop.dev_main --smoke-test qa\windows-native-smoke.json %*
if errorlevel 1 goto :failed
echo Student integration checks use a clearly labeled local protocol fixture, NOT a real AI model.
".venv\Scripts\python.exe" -m seneca_desktop --student-smoke qa\windows-student-smoke.json %*
if errorlevel 1 goto :failed
echo Voice checks use synthetic audio and do not open your microphone.
".venv\Scripts\python.exe" -m seneca_desktop --voice-smoke qa\windows-voice-smoke.json %*
if errorlevel 1 goto :failed
echo Tools checks use disposable files and a synthetic launcher, not user files or a real app launch.
".venv\Scripts\python.exe" -m seneca_desktop --tools-smoke qa\windows-tools-smoke.json %*
if errorlevel 1 goto :failed
echo Readiness checks simulate renderer failure and use a local fixture.
".venv\Scripts\python.exe" -m seneca_desktop --health-smoke qa\windows-health-smoke.json %*
if errorlevel 1 goto :failed
echo Prototype checks passed. Reports are in qa\. Real-model quality requires separate review.
pause
exit /b 0
:failed
echo A check failed. Review the output and any QA report.
pause
exit /b 1
