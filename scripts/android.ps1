<#
  Runs a Gradle task of the Android app with the tools in this folder.
  Usage: powershell -ExecutionPolicy Bypass -File scripts\android.ps1 :app:testDebugUnitTest
#>
. (Join-Path $PSScriptRoot 'lib\common.ps1')
$env:JAVA_HOME = Join-Path $Toolchain 'jdk'
$env:ANDROID_HOME = Join-Path $Toolchain 'android-sdk'
$env:ANDROID_USER_HOME = Join-Path $Toolchain 'android-home'
$env:GRADLE_USER_HOME = Join-Path $Toolchain 'gradle-home'
if (-not (Test-Path $env:JAVA_HOME)) { throw 'The Android tools are missing. Run scripts\setup\setup-android.ps1 first.' }
& (Join-Path $Root 'android\gradlew.bat') -p (Join-Path $Root 'android') @args
exit $LASTEXITCODE
