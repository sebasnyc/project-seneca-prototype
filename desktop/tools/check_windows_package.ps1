param(
    [Parameter(Mandatory=$true)][string]$Executable,
    [Parameter(Mandatory=$true)][string]$Output,
    [string]$Mode = "--package-smoke"
)
$ErrorActionPreference = "Stop"
$executablePath = (Resolve-Path $Executable).Path
$outputPath = [System.IO.Path]::GetFullPath($Output)
New-Item -ItemType Directory -Force (Split-Path $outputPath) | Out-Null
$arguments = @($Mode, ('"{0}"' -f $outputPath), "--software-rendering")
$process = Start-Process -FilePath $executablePath -ArgumentList $arguments -PassThru
if (-not $process.WaitForExit(150000)) {
    & taskkill /PID $process.Id /T /F 2>$null | Out-Null
    throw "Packaged executable check timed out."
}
$process.Refresh()
if ($process.ExitCode -ne 0) { throw "Executable check exited with $($process.ExitCode)." }
if (-not (Test-Path $outputPath)) { throw "Executable did not create its QA report." }
$report = Get-Content $outputPath -Raw | ConvertFrom-Json
if ($report.status -ne "passed") { throw "Executable QA report failed: $($report.error)" }
if ($Mode -eq "--package-smoke" -and -not $report.frozen) { throw "Package QA did not run in the frozen EXE." }
Write-Host "Verified $Mode using the actual executable."
