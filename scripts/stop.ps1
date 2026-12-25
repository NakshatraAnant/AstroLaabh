<# Stops the server, the worker and the local database that scripts\start.ps1 started. Other programs are not touched. #>
. (Join-Path $PSScriptRoot 'lib\common.ps1')
$running = Get-RunningParts
foreach ($part in 'server', 'worker') {
    if ($running.$part) {
        & taskkill.exe /PID $running.$part /T /F | Out-Null  # also ends the speech and language model processes it started
        Write-Host "stopped the $part"
    }
    $file = Join-Path $Runtime "$part.pid"
    if (Test-Path $file) { Remove-Item -LiteralPath $file }
}
Push-Location (Join-Path $Root 'backend')
try { & (Join-Path $Toolchain 'venv\Scripts\python.exe') -m app.localenv stop-db } finally { Pop-Location }
