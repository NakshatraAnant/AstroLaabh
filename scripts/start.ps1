<#
  Starts everything on this computer: database, server and background worker. Safe to run again.
  Usage: powershell -ExecutionPolicy Bypass -File scripts\start.ps1 [-Demo] [-ThisComputerOnly] [-AdminEmail you@example.com]

    -Demo              also creates demo accounts and loads sample knowledge (see scripts\demo.ps1 for conversations)
    -ThisComputerOnly  phones on the network cannot connect
    -AdminEmail        creates the first administrator; the first password is written to .runtime\first-logins.txt
#>
param([switch]$Demo, [switch]$ThisComputerOnly, [string]$AdminEmail, [string]$AdminName = 'Administrator', [int]$Port = 8443)
. (Join-Path $PSScriptRoot 'lib\common.ps1')
$python = Join-Path $Toolchain 'venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'The backend is not installed yet. Run scripts\setup\setup-backend.ps1 first.' }
$backend = Join-Path $Root 'backend'
$logs = Join-Path $Runtime 'logs'
New-Folder $logs
$env:PYTHONUTF8 = '1'
Push-Location $backend
try {
    & $python -m app.localenv start-db
    if ($LASTEXITCODE -ne 0) { throw 'The database did not start.' }
    & $python -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'The database could not be prepared.' }
    $seed = @('-m', 'app.seed')
    if ($AdminEmail) { $seed += @('--admin-email', $AdminEmail, '--admin-name', $AdminName) }
    if ($Demo) { $seed += '--demo' }
    & $python @seed
    if ($LASTEXITCODE -ne 0) { throw 'The first-time setup did not finish.' }
    $fingerprint = & $python -m app.localenv certificate

    $running = Get-RunningParts
    $address = if ($ThisComputerOnly) { '127.0.0.1' } else { '0.0.0.0' }
    if (-not $running.server) {
        $server = Start-Process $python -ArgumentList '-m', 'app.server', '--host', $address, '--port', $Port -WorkingDirectory $backend -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'server.log') -RedirectStandardError (Join-Path $logs 'server-errors.log')
        Set-Content -LiteralPath (Join-Path $Runtime 'server.pid') -Value $server.Id -Encoding ascii
    }
    if (-not $running.worker) {
        $worker = Start-Process $python -ArgumentList '-m', 'app.worker.runner' -WorkingDirectory $backend -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'worker.log') -RedirectStandardError (Join-Path $logs 'worker-errors.log')
        Set-Content -LiteralPath (Join-Path $Runtime 'worker.pid') -Value $worker.Id -Encoding ascii
    }
    $ready = $false
    for ($i = 0; $i -lt 60 -and -not $ready; $i++) {
        $state = & curl.exe -sk --max-time 3 "https://127.0.0.1:$Port/ready"
        $ready = "$state" -like '*"ready"*'
        if (-not $ready) { Start-Sleep -Milliseconds 700 }
    }
    if (-not $ready) { throw "The server did not become ready. See $logs\server-errors.log" }

    Write-Host ''
    Write-Host 'AstroLaabh Intelligence is running.'
    if ($ThisComputerOnly) { Write-Host "Address:     127.0.0.1:$Port (this computer only)" }
    else { foreach ($a in (& $python -m app.localenv addresses)) { Write-Host "Address for the app:  ${a}:$Port" } }
    Write-Host 'Certificate fingerprint, to compare in the app at the first sign-in:'
    Write-Host "  $fingerprint"
    if (Test-Path (Join-Path $Runtime 'first-logins.txt')) { Write-Host "First sign-in details: $Runtime\first-logins.txt" }
    Write-Host 'Stop everything with scripts\stop.ps1'
} finally { Pop-Location }
