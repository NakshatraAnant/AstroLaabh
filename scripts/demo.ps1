<#
  Loads or removes the sample conversations. Start the server first with scripts\start.ps1 -Demo
  Safe to stop and to run again: it adds what is missing and repeats what failed.
  Usage: powershell -ExecutionPolicy Bypass -File scripts\demo.ps1 [-Clear] [-Only wa02,ca01]
#>
param([switch]$Clear, [string]$Only, [int]$Port = 8443)
. (Join-Path $PSScriptRoot 'lib\common.ps1')
$env:PYTHONUTF8 = '1'
$call = if ($Clear) { @('-m', 'app.demo', 'clear') } else { @('-m', 'app.demo', 'load', '--server', "https://127.0.0.1:$Port") }
if ($Only) { $call += @('--only', $Only) }
Push-Location (Join-Path $Root 'backend')
try { & (Join-Path $Toolchain 'venv\Scripts\python.exe') @call; if ($LASTEXITCODE -ne 0) { throw 'This did not finish.' } } finally { Pop-Location }
