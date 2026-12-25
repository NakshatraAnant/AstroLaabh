<#
  Makes a backup of the database and the stored files, and checks it.
  Usage: powershell -ExecutionPolicy Bypass -File scripts\backup.ps1 [-Folder D:\backups] [-Keep 14]
#>
param([string]$Folder, [int]$Keep = 0)
. (Join-Path $PSScriptRoot 'lib\common.ps1')
$env:PYTHONUTF8 = '1'
$call = @('-m', 'app.backup', 'create', '--keep', $Keep)
if ($Folder) { $call += @('--folder', $Folder) }
Push-Location (Join-Path $Root 'backend')
try { & (Join-Path $Toolchain 'venv\Scripts\python.exe') @call; if ($LASTEXITCODE -ne 0) { throw 'The backup did not finish.' } } finally { Pop-Location }
