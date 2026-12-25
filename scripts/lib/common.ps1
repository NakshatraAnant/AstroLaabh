# Shared helpers for the AstroLaabh Intelligence scripts. Works on Windows PowerShell 5.1 and later.
$ErrorActionPreference = 'Stop'
$script:Root      = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$script:Toolchain = Join-Path $Root '.toolchain'
$script:Runtime   = Join-Path $Root '.runtime'
$script:Downloads = Join-Path $Toolchain 'downloads'

function New-Folder([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { New-Item -ItemType Directory -Force -Path $Path | Out-Null }
}

function Get-VerifiedFile {
    # Resumable download that refuses to continue unless the SHA-256 matches.
    param([string]$Url, [string]$Name, [string]$Sha256)
    New-Folder $Downloads
    $dest = Join-Path $Downloads $Name
    if (Test-Path -LiteralPath $dest) {
        if ((Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash -eq $Sha256.ToUpper()) { Write-Host "cached   $Name"; return $dest }
        Remove-Item -LiteralPath $dest -Force
    }
    for ($i = 1; $i -le 6; $i++) {
        & curl.exe -fL -sS --retry 3 --retry-delay 3 --connect-timeout 20 -C - -o "$dest.part" $Url
        if ($LASTEXITCODE -eq 0) { break }
        Write-Host "retry $i  $Name"
        Start-Sleep -Seconds (3 * $i)
        if ($i -eq 6) { throw "Download failed: $Url" }
    }
    $actual = (Get-FileHash -LiteralPath "$dest.part" -Algorithm SHA256).Hash
    if ($actual -ne $Sha256.ToUpper()) { Remove-Item -LiteralPath "$dest.part" -Force; throw "Checksum mismatch for $Name (got $actual)" }
    Move-Item -LiteralPath "$dest.part" -Destination $dest -Force
    Write-Host "verified $Name"
    return $dest
}

function Expand-Into {
    # Extracts an archive into a new folder; -StripTop removes the single top-level directory.
    param([string]$Archive, [string]$Target, [switch]$StripTop)
    if (Test-Path -LiteralPath (Join-Path $Target '.installed')) { Write-Host "present  $(Split-Path $Target -Leaf)"; return }
    $tmp = "$Target.extracting"
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
    New-Folder $tmp
    & "$env:SystemRoot\System32\tar.exe" -xf $Archive -C $tmp
    if ($LASTEXITCODE -ne 0) { throw "Could not extract $Archive" }
    $source = $tmp
    if ($StripTop) {
        $top = @(Get-ChildItem -LiteralPath $tmp -Force)
        if ($top.Count -ne 1) { throw "Expected one top-level folder in $Archive" }
        $source = $top[0].FullName
    }
    if (Test-Path -LiteralPath $Target) { Remove-Item -LiteralPath $Target -Recurse -Force }
    New-Folder (Split-Path $Target -Parent)
    Move-Item -LiteralPath $source -Destination $Target
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
    New-Item -ItemType File -Path (Join-Path $Target '.installed') | Out-Null
    Write-Host "unpacked $(Split-Path $Target -Leaf)"
}

function Get-RunningParts {
    # The server and worker that scripts\start.ps1 started. A saved number only counts when it still belongs to that program.
    $found = @{}
    foreach ($part in @(@('server', 'app.server'), @('worker', 'app.worker.runner'))) {
        $file = Join-Path $Runtime "$($part[0]).pid"
        if (-not (Test-Path -LiteralPath $file)) { continue }
        $id = (Get-Content -LiteralPath $file -TotalCount 1).Trim()
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $id" -ErrorAction SilentlyContinue
        if ($process -and $process.CommandLine -like "*$($part[1])*") { $found[$part[0]] = $id }
    }
    return $found
}
