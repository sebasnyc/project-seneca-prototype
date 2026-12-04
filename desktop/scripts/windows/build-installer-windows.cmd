@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist "dist\Seneca\Seneca.exe" (
  echo Run build-windows.cmd first.
  pause
  exit /b 1
)
set "SENECA_ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%SENECA_ISCC%" (
  echo Install Inno Setup 6 from https://jrsoftware.org/isinfo.php and try again.
  pause
  exit /b 1
)
for /f "delims=" %%V in ('.venv\Scripts\python.exe -c "import seneca_desktop; print(seneca_desktop.__version__)"') do set "SENECA_VERSION=%%V"
if not defined SENECA_VERSION goto :failed
"%SENECA_ISCC%" /DAppVersion=%SENECA_VERSION% installer\Seneca.iss
if errorlevel 1 goto :failed
echo Built installer\output\Seneca-%SENECA_VERSION%-Windows-x64-Setup.exe
echo This installer is unsigned. Review WINDOWS_PACKAGING.md and WINDOWS_ACCEPTANCE.md.
pause
exit /b 0
:failed
echo Installer build failed.
pause
exit /b 1
