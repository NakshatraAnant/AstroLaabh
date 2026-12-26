<#
  Follows the README on a Windows PC and checks every step: set up, start, analyse samples, read the reports, back up, stop, start again.
  Runs on GitHub on a computer that has nothing of this project. It only works in a fresh copy of the project, so that it never touches a server in use.
  Usage: powershell -ExecutionPolicy Bypass -File scripts\check.ps1 [-SkipModels] [-Samples wa02,ca02] [-Out folder]
#>
param([switch]$SkipModels, [string]$Samples = 'wa02,ca02', [string]$Out)
. (Join-Path $PSScriptRoot 'lib\common.ps1')
if (Test-Path -LiteralPath $Runtime) { throw 'A server was already set up in this folder. This check only runs in a fresh copy of the project.' }
if (-not $Out) { $Out = Join-Path ([IO.Path]::GetTempPath()) 'astrolaabh-check' }
New-Folder $Out
$shell = 'powershell -NoProfile -ExecutionPolicy Bypass -File'
$script:number = 0

function Invoke-Step([string]$Title, [string]$Call) {
    $script:number++
    $log = Join-Path $Out ('{0:00}-{1}.log' -f $script:number, ($Title -replace '[^A-Za-z0-9]+', '-').ToLower())
    Write-Host "`n== $Title`n   > $Call"
    $clock = [Diagnostics.Stopwatch]::StartNew()
    # Into a file, and started without a pipe: the server that a step starts would keep a pipe open, and this script would wait for ever
    $process = Start-Process cmd.exe -ArgumentList "/d /c ""$Call > ""$log"" 2>&1""" -WorkingDirectory $Root -NoNewWindow -PassThru
    $null = $process.Handle  # without this, Windows PowerShell forgets the exit code
    $process.WaitForExit()
    $code = $process.ExitCode
    $text = @(Get-Content -LiteralPath $log -Encoding UTF8)
    $text | Select-Object -Last 25 | ForEach-Object { Write-Host "   $_" }
    Write-Host ('   took {0:N0} s' -f $clock.Elapsed.TotalSeconds)
    if ($code -ne 0) { throw "$Title failed with code $code. The whole text is in $log" }
    return ($text -join "`n")
}

function Test-Reports([string]$Title, [string]$Folder) {
    $target = Join-Path $Out $Folder
    Invoke-Step $Title "cd /d backend && ..\.toolchain\venv\Scripts\python.exe -m app.demo export --to ""$target""" | Out-Null
    foreach ($sample in $Samples.Split(',')) {
        $report = Join-Path $target "$sample\internal-report.pdf"
        if (-not (Test-Path -LiteralPath $report) -or (Get-Item -LiteralPath $report).Length -lt 5000) { throw "There is no report for the sample $sample" }
    }
    $rulesOnly = (Get-Content -LiteralPath (Join-Path $target 'README.md') -Raw -Encoding UTF8) -like '*language model: fixed rules only*'
    if ($rulesOnly -ne [bool]$SkipModels) { throw "Fixed rules only: $rulesOnly. Expected: $([bool]$SkipModels)" }
}

$env:PYTHONUTF8 = '1'
if ($SkipModels) { $env:ASTRO_LANGUAGE_MODEL = 'false' }  # otherwise the analysis stops and says that the model is missing
Push-Location $Root
try {
    Invoke-Step 'Set up' "$shell scripts\setup\setup-backend.ps1$(if ($SkipModels) { ' -SkipModels' })" | Out-Null
    $said = Invoke-Step 'Start' "$shell scripts\start.ps1 -Demo"
    if ($said -notlike '*AstroLaabh Intelligence is running.*' -or $said -notmatch '([0-9A-F]{2}:){31}[0-9A-F]{2}') { throw 'The start script does not say that the server runs, or shows no certificate code' }
    $said = Invoke-Step 'Analyse samples' "$shell scripts\demo.ps1 -Only $Samples"
    if ($said -notmatch 'sample conversations? loaded' -or $said -match '\d+ failed') { throw 'Not all samples were analysed' }
    Test-Reports 'Read the reports' 'reports'
    Invoke-Step 'Back up' "$shell scripts\backup.ps1" | Out-Null
    Invoke-Step 'Stop' "$shell scripts\stop.ps1" | Out-Null
    Start-Sleep -Seconds 3
    $left = @(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($Toolchain, 'OrdinalIgnoreCase') })
    if ($left) { throw "Still running after the stop: $(($left | ForEach-Object { $_.Name }) -join ', ')" }
    Invoke-Step 'Start again' "$shell scripts\start.ps1" | Out-Null
    Test-Reports 'Everything is still there' 'reports-after-restart'
    Write-Host "`nEvery step of the README works on this PC."
} catch {
    Get-ChildItem -LiteralPath (Join-Path $Runtime 'logs') -Filter *.log -ErrorAction SilentlyContinue | ForEach-Object {
        Write-Host "`n-- $($_.Name)"; Get-Content -LiteralPath $_.FullName -Tail 30 -Encoding UTF8 | ForEach-Object { Write-Host "   $_" }
        Copy-Item -LiteralPath $_.FullName -Destination $Out -ErrorAction SilentlyContinue
    }
    throw
} finally {
    if (Test-Path -LiteralPath $Runtime) { & cmd.exe /d /c "$shell scripts\stop.ps1 > nul 2>&1" }
    Pop-Location
}
