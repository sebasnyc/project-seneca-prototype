@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Run setup-windows.cmd first.
  pause
  exit /b 1
)
if exist RELEASE_MANIFEST.json (
  ".venv\Scripts\python.exe" -m seneca_desktop --verify-package
  if errorlevel 1 goto :failed
)
".venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m PyInstaller --noconfirm Seneca.spec
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m tools.portable_readme windows "dist\Seneca\README.txt"
if errorlevel 1 goto :failed
copy /y "LICENSE.md" "dist\Seneca\LICENSE.md" >nul
copy /y "NOTICE.txt" "dist\Seneca\NOTICE.txt" >nul
xcopy /e /i /y "THIRD_PARTY_LICENSES" "dist\Seneca\THIRD_PARTY_LICENSES" >nul
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" tools\collect_dependency_notices.py dist\Seneca\THIRD_PARTY_LICENSES\python
if errorlevel 1 goto :failed
echo Built dist\Seneca\Seneca.exe. Keep the entire Seneca folder together.
echo Run the Windows acceptance checks before sharing this unsigned candidate.
echo To create an installer, run build-installer-windows.cmd with Inno Setup 6 installed.
pause
exit /b 0
:failed
echo Build failed. Review the message above.
pause
exit /b 1
