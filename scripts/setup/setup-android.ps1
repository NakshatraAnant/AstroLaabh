<#
  Installs everything needed to build the APK into .toolchain (nothing is installed system-wide).
  Usage: powershell -ExecutionPolicy Bypass -File scripts\setup\setup-android.ps1 -AcceptAndroidSdkLicense
  Read the Android SDK licence first: https://developer.android.com/studio/terms
#>
param([switch]$AcceptAndroidSdkLicense, [switch]$WithEmulator)
. (Join-Path $PSScriptRoot '..\lib\common.ps1')
if (-not $AcceptAndroidSdkLicense) { throw 'Read https://developer.android.com/studio/terms and re-run with -AcceptAndroidSdkLicense' }

$jdk = Get-VerifiedFile 'https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jdk_x64_windows_hotspot_21.0.13.1_2.zip' 'jdk21.zip' 'bbebea1469996b276683c9299c227b294f85c847039c82633218186a4ad4fbf2'
Expand-Into $jdk (Join-Path $Toolchain 'jdk') -StripTop
$gradle = Get-VerifiedFile 'https://services.gradle.org/distributions/gradle-9.9.4-bin.zip' 'gradle-9.9.4-bin.zip' 'b2e9488498a2495d12f499d55c9a16fc48b1961ef051d384e13276e333de9f9b'
Expand-Into $gradle (Join-Path $Toolchain 'gradle') -StripTop

$sdk = Join-Path $Toolchain 'android-sdk'
$cli = Join-Path $sdk 'cmdline-tools\latest'
if (-not (Test-Path (Join-Path $cli '.installed'))) {
    # Google publishes SHA-1 for this archive; it is checked here before use.
    $zip = Join-Path $Downloads 'cmdline-tools.zip'
    New-Folder $Downloads
    & curl.exe -fL -sS --retry 5 -C - -o $zip 'https://dl.google.com/android/repository/commandlinetools-win-17093898_latest.zip'
    if ($LASTEXITCODE -ne 0) { throw 'Android command-line tools download failed' }
    [xml]$repo = (& curl.exe -fsSL 'https://dl.google.com/android/repository/repository2-3.xml') -join "`n"
    $node = $repo.SelectNodes("//*[local-name()='complete']") | Where-Object { $_.url -eq 'commandlinetools-win-17093898_latest.zip' } | Select-Object -First 1
    $want = if ($node.checksum -is [string]) { $node.checksum } else { $node.checksum.'#text' }
    if ((Get-FileHash $zip -Algorithm SHA1).Hash -ne $want.ToUpper()) { throw 'Checksum mismatch for Android command-line tools' }
    Write-Host 'verified cmdline-tools.zip'
    Expand-Into $zip $cli -StripTop
}

$env:JAVA_HOME = Join-Path $Toolchain 'jdk'
$env:ANDROID_HOME = $sdk
$env:ANDROID_USER_HOME = Join-Path $Toolchain 'android-home'
New-Folder $env:ANDROID_USER_HOME
$android = Join-Path $cli 'bin\android.exe'  # replaces sdkmanager, which Google has deprecated
$packages = @('platform-tools', 'platforms;android-37.1', 'build-tools;37.0.0')
if ($WithEmulator) { $packages += @('emulator', 'system-images;android-34;default;x86_64') }
foreach ($package in $packages) {
    $folder = Join-Path $sdk ($package -replace ';', '\')
    if (Test-Path (Join-Path $folder 'package.xml')) { Write-Host "present  $package"; continue }
    for ($i = 1; $i -le 4; $i++) {
        & cmd.exe /c "`"$android`" --sdk=`"$sdk`" sdk install `"$package`" 2>&1" | Select-Object -Last 2
        if (Test-Path (Join-Path $folder 'package.xml')) { break }
        if ($i -eq 4) { throw "Could not install $package" }
        Start-Sleep -Seconds (5 * $i)
    }
    Write-Host "installed $package"
}
Write-Host "Android toolchain ready in $Toolchain"
