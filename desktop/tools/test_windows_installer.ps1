param(
    [Parameter(Mandatory=$true)][string]$Installer,
    [string]$BaselineInstaller = ""
)
$ErrorActionPreference = "Stop"
$installerPath = (Resolve-Path $Installer).Path
$installDir = Join-Path $env:RUNNER_TEMP "SenecaInstallerQA"
$logDir = Join-Path $PWD "qa"
New-Item -ItemType Directory -Force $logDir | Out-Null
$checks = @()
function Install-Candidate([string]$Path, [string]$LogName) {
    $installArgs = @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", ('/DIR="{0}"' -f $installDir), ('/LOG="{0}"' -f (Join-Path $logDir $LogName)))
    $install = Start-Process $Path -ArgumentList $installArgs -PassThru -Wait
    if ($install.ExitCode -ne 0) { throw "Installer failed with $($install.ExitCode)." }
}
$app = Join-Path $installDir "Seneca.exe"
$sentinel = Join-Path $installDir "qa-user-note.txt"
if ($BaselineInstaller) {
    Install-Candidate (Resolve-Path $BaselineInstaller).Path "windows-baseline-install.log"
    & "$PSScriptRoot/check_windows_package.ps1" -Executable $app -Output "qa/windows-baseline-package.json"
    $baseline = Get-Content "qa/windows-baseline-package.json" -Raw | ConvertFrom-Json
    Set-Content $sentinel "INSTALLER QA FIXTURE ONLY" -NoNewline
    $checks += "prior version installed and its actual EXE checked"
    if ([version]$baseline.version -ge [version]"0.7.2") {
        $migrationProfile = Join-Path $env:RUNNER_TEMP ("SenecaProfileQA-" + [guid]::NewGuid().ToString("N"))
        $env:SENECA_QA_PROFILE_DIR = $migrationProfile
        $env:SENECA_QA_PROFILE_PHASE = "seed"
        & "$PSScriptRoot/check_windows_package.ps1" -Executable $app -Output "qa/windows-baseline-profile.json" -Mode "--profile-smoke"
        $migrationHash = (Get-FileHash (Join-Path $migrationProfile "profile.dat") -Algorithm SHA256).Hash
    }
}
Install-Candidate $installerPath "windows-install.log"
if (-not (Test-Path $app)) { throw "Installed executable missing." }
& "$PSScriptRoot/check_windows_package.ps1" -Executable $app -Output "qa/windows-installed-package.json"
$current = Get-Content "qa/windows-installed-package.json" -Raw | ConvertFrom-Json
$expected = python -c "from seneca_desktop import __version__; print(__version__)"
if ($LASTEXITCODE -ne 0 -or $current.version -ne $expected) { throw "Installed version does not match the candidate." }
$checks += @("silent per-user install", "actual installed EXE package check and version match")
if ($BaselineInstaller) {
    if ([version]$current.version -le [version]$baseline.version) { throw "Candidate must be newer than the upgrade baseline." }
    if (-not (Test-Path $sentinel) -or (Get-Content $sentinel -Raw) -ne "INSTALLER QA FIXTURE ONLY") { throw "Upgrade changed an untracked user-file fixture." }
    $checks += "in-place upgrade from $($baseline.version) to $($current.version) preserved untracked note"
}
if ($migrationProfile) {
    if ((Get-FileHash (Join-Path $migrationProfile "profile.dat") -Algorithm SHA256).Hash -ne $migrationHash) { throw "Installer changed the older saved profile." }
    $env:SENECA_QA_PROFILE_DIR = $migrationProfile
    $env:SENECA_QA_PROFILE_PHASE = "verify"
    & "$PSScriptRoot/check_windows_package.ps1" -Executable $app -Output "qa/windows-profile-migration.json" -Mode "--profile-smoke"
    $migration = Get-Content qa/windows-profile-migration.json -Raw | ConvertFrom-Json
    if ($baseline.version -eq "0.7.2" -and ($migration.loaded_schema -ne 1 -or $migration.saved_schema -ne 2)) { throw "Legacy profile did not migrate from schema 1 to 2." }
    $checks += "actual older EXE profile migrated with key/chat/draft/preferences intact"
}
# Seed a real Windows-encrypted profile outside the app directory. Relaunch,
# reinstall the same candidate, then verify another separate process restores it.
$env:SENECA_QA_PROFILE_DIR = Join-Path $env:RUNNER_TEMP ("SenecaProfileQA-" + [guid]::NewGuid().ToString("N"))
$env:SENECA_QA_PROFILE_PHASE = "seed"
& "$PSScriptRoot/check_windows_package.ps1" -Executable $app -Output "qa/windows-profile-seed.json" -Mode "--profile-smoke"
$env:SENECA_QA_PROFILE_PHASE = "verify"
& "$PSScriptRoot/check_windows_package.ps1" -Executable $app -Output "qa/windows-profile-relaunch.json" -Mode "--profile-smoke"
$profileHash = (Get-FileHash (Join-Path $env:SENECA_QA_PROFILE_DIR "profile.dat") -Algorithm SHA256).Hash
Install-Candidate $installerPath "windows-profile-reinstall.log"
if ((Get-FileHash (Join-Path $env:SENECA_QA_PROFILE_DIR "profile.dat") -Algorithm SHA256).Hash -ne $profileHash) { throw "Installer changed saved profile bytes." }
& "$PSScriptRoot/check_windows_package.ps1" -Executable $app -Output "qa/windows-profile-after-install.json" -Mode "--profile-smoke"
$checks += "encrypted key/chat/draft/preferences survived separate EXE launches and installer replacement"
# A disposable user-file fixture proves uninstall does not wipe untracked notes.
Set-Content $sentinel "INSTALLER QA FIXTURE ONLY" -NoNewline
$startupKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$previousStartup = Get-ItemProperty -Path $startupKey -Name Seneca -ErrorAction SilentlyContinue
if ($null -ne $previousStartup) { throw "QA modes unexpectedly registered a sign-in startup entry." }
New-Item -Path $startupKey -Force | Out-Null
Set-ItemProperty -Path $startupKey -Name Seneca -Value ('"{0}"' -f $app)
$uninstaller = Join-Path $installDir "unins000.exe"
$uninstall = Start-Process $uninstaller -ArgumentList @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", ('/LOG="{0}"' -f (Join-Path $logDir "windows-uninstall.log"))) -PassThru -Wait
if ($uninstall.ExitCode -ne 0) { throw "Uninstaller failed with $($uninstall.ExitCode)." }
if (Test-Path $app) { throw "Uninstall did not remove Seneca.exe." }
if (-not (Test-Path $sentinel)) { throw "Uninstall removed an untracked user-file fixture." }
if (-not (Test-Path (Join-Path $env:SENECA_QA_PROFILE_DIR "profile.dat"))) { throw "Uninstall deleted saved profile." }
if ($null -ne (Get-ItemProperty -Path $startupKey -Name Seneca -ErrorAction SilentlyContinue)) { throw "Uninstall left the Seneca sign-in entry." }
if ($migrationProfile -and -not (Test-Path (Join-Path $migrationProfile "profile.dat"))) { throw "Uninstall deleted the migrated profile." }
$checks += @("Seneca-only sign-in registry fixture removed on uninstall", "silent uninstall", "untracked note fixture preserved", "Windows-protected profile retained after uninstall")
@{
    status = "passed"
    version = $current.version
    platform = "Windows Server 2022 runner"
    checks = $checks
} | ConvertTo-Json | Set-Content "qa/windows-installer.json"
