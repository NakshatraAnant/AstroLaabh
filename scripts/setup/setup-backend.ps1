<#
  Installs Python, the backend's dependencies, llama.cpp and the AI models into this folder.
  Usage: powershell -ExecutionPolicy Bypass -File scripts\setup\setup-backend.ps1 [-SkipModels] [-Dev]
#>
param([switch]$SkipModels, [switch]$Dev)
. (Join-Path $PSScriptRoot '..\lib\common.ps1')

$uvZip = Get-VerifiedFile 'https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip' 'uv-0.14.0.zip' '4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f'
Expand-Into $uvZip (Join-Path $Toolchain 'uv')
$uv = Join-Path $Toolchain 'uv\uv.exe'
$env:UV_CACHE_DIR = Join-Path $Toolchain 'uv-cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $Toolchain 'python'
$env:UV_PYTHON_PREFERENCE = 'only-managed'
$venv = Join-Path $Toolchain 'venv'
$python = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $python)) {
    & $uv python install 3.12 --no-bin
    if ($LASTEXITCODE -ne 0) { throw 'Python install failed' }
    & $uv venv $venv --python 3.12
    if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed' }
}
$backend = Join-Path $Root 'backend'
$name = if ($Dev) { 'requirements-dev' } else { 'requirements' }
$lock = Join-Path $backend "$name.lock"
if (-not (Test-Path $lock)) {
    & $uv pip compile (Join-Path $backend "$name.in") --override (Join-Path $backend 'overrides.txt') --universal --python-version 3.12 --generate-hashes --quiet -o $lock
    if ($LASTEXITCODE -ne 0) { throw 'Dependency resolution failed' }
}
& $uv pip install --python $python --require-hashes -r $lock
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }

$llama = Get-VerifiedFile 'https://github.com/ggml-org/llama.cpp/releases/download/b13691/llama-b13691-bin-win-cpu-x64.zip' 'llama-b13691-cpu.zip' '0634dfecdbce421aea94c35b7e4bc0be5f0f60600f2314ae67aaab139de26b6d'
Expand-Into $llama (Join-Path $Toolchain 'llama')

if (-not $SkipModels) {
    & $python (Join-Path $Root 'scripts\setup\fetch_models.py') --stage runtime build
    if ($LASTEXITCODE -ne 0) { throw 'Model download failed' }
}
Write-Host 'Backend toolchain ready'
