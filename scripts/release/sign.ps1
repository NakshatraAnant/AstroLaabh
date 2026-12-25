<#
  Signs a finished release build with AstroLaabh's own key, and checks the result.
  Usage: powershell -ExecutionPolicy Bypass -File scripts\release\sign.ps1 -Apk <unsigned or test-signed file> [-Out release\AstroLaabh-Intelligence-1.0.0.apk]

  The key and its passwords are read from .runtime\android-signing.properties. They never leave this computer and are never printed.
#>
param([Parameter(Mandatory)][string]$Apk, [string]$Out = 'release\AstroLaabh-Intelligence-1.0.0.apk', [string]$Signing = '.runtime\android-signing.properties')
. (Join-Path $PSScriptRoot '..\lib\common.ps1')
Set-Location $Root
$tools = Get-ChildItem (Join-Path $Toolchain 'android-sdk\build-tools') -Directory | Sort-Object { [version]$_.Name } | Select-Object -Last 1
if (-not $tools) { throw 'The Android tools are missing. Run scripts\setup\setup-android.ps1 first.' }
$env:JAVA_HOME = Join-Path $Toolchain 'jdk'
$apksigner = Join-Path $tools.FullName 'apksigner.bat'
$zipalign = Join-Path $tools.FullName 'zipalign.exe'
$values = @{}
foreach ($line in Get-Content -LiteralPath $Signing) { if ($line -match '^\s*(\w+)\s*=\s*(.*?)\s*$') { $values[$Matches[1]] = $Matches[2] } }
$key = $values.storeFile
if (-not [IO.Path]::IsPathRooted($key)) {
    $key = @((Join-Path (Split-Path (Resolve-Path $Signing)) $key), (Join-Path $Root $key), (Join-Path $Root "android\$key"), (Join-Path $Root "android\app\$key")) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (-not $key -or -not (Test-Path -LiteralPath $key)) { throw 'The signing key was not found.' }
$target = if ([IO.Path]::IsPathRooted($Out)) { $Out } else { Join-Path $Root $Out }
New-Folder (Split-Path $target)
$aligned = "$target.aligned"
& $zipalign -f -P 16 4 $Apk $aligned
if ($LASTEXITCODE -ne 0) { throw 'The file could not be prepared.' }
$env:ASTRO_STORE_PASSWORD = $values.storePassword
$env:ASTRO_KEY_PASSWORD = $values.keyPassword
try {
    & $apksigner sign --ks $key --ks-key-alias $values.keyAlias --ks-pass env:ASTRO_STORE_PASSWORD --key-pass env:ASTRO_KEY_PASSWORD --v1-signing-enabled false --v2-signing-enabled true --v3-signing-enabled true --v4-signing-enabled false --out $target $aligned
    if ($LASTEXITCODE -ne 0) { throw 'Signing failed.' }
} finally {
    Remove-Item Env:ASTRO_STORE_PASSWORD, Env:ASTRO_KEY_PASSWORD -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $aligned -ErrorAction SilentlyContinue
}
$report = & $apksigner verify --print-certs $target
if ($LASTEXITCODE -ne 0) { throw 'The signature is not valid.' }
$certificate = ($report | Select-String 'certificate SHA-256 digest: ([0-9a-f]{64})' | Select-Object -First 1).Matches[0].Groups[1].Value
$hash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLower()
[IO.File]::WriteAllText((Join-Path (Split-Path $target) 'certificate-sha256.txt'), "$certificate`n")
[IO.File]::WriteAllText("$target.sha256", "$hash  $(Split-Path $target -Leaf)`n")
Write-Host "Signed: $target"
Write-Host "SHA-256 of the file:        $hash"
Write-Host "SHA-256 of the certificate: $certificate"
