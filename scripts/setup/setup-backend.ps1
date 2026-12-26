<#
  Installs Python, PostgreSQL, the backend's packages, llama.cpp and the AI models into this folder.
  Usage: powershell -ExecutionPolicy Bypass -File scripts\setup\setup-backend.ps1 [-SkipModels] [-Dev]

    -SkipModels  no AI models. Pictures and recordings cannot be read then, and exported chats only with fixed rules: set ASTRO_LANGUAGE_MODEL=false
    -Dev         also what the tests need
#>
param([switch]$SkipModels, [switch]$Dev)
. (Join-Path $PSScriptRoot '..\lib\common.ps1')

# The AI parts need Microsoft's C++ runtime. Most PCs have it from other programs. It is the only thing that cannot be put into this folder.
$missing = @('msvcp140.dll', 'msvcp140_1.dll', 'vcruntime140.dll', 'vcruntime140_1.dll') | Where-Object { -not (Test-Path (Join-Path ([Environment]::SystemDirectory) $_)) }
if ($missing) {
    throw "This PC does not have the Microsoft Visual C++ runtime (missing: $($missing -join ', ')). Install it from Microsoft, https://aka.ms/vc14/vc_redist.x64.exe, and run this script again."
}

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
# requirements-local adds the private PostgreSQL. A server with containers does not need it, so it is not in requirements.
$packages = if ($Dev) { @('requirements-dev') } else { @('requirements', 'requirements-local') }
$lists = foreach ($name in $packages) { '-r'; Join-Path $backend "$name.lock" }
& $uv pip install --python $python --require-hashes @lists
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }

$llama = Get-VerifiedFile 'https://github.com/ggml-org/llama.cpp/releases/download/b13691/llama-b13691-bin-win-cpu-x64.zip' 'llama-b13691-cpu.zip' '0634dfecdbce421aea94c35b7e4bc0be5f0f60600f2314ae67aaab139de26b6d'
Expand-Into $llama (Join-Path $Toolchain 'llama')

if (-not $SkipModels) {
    & $python (Join-Path $Root 'scripts\setup\fetch_models.py') --stage runtime build
    if ($LASTEXITCODE -ne 0) { throw 'Model download failed' }
}

# Better to notice here than at the first conversation that something does not start on this PC
& $python -c 'import av, ctranslate2, cv2, faster_whisper, onnxruntime, pixeltable_pgserver, psycopg, sherpa_onnx, tokenizers'
if ($LASTEXITCODE -ne 0) { throw 'A package was installed but does not start on this PC. The message above says which one.' }
& (Join-Path $Toolchain 'llama\llama-server.exe') --version
if ($LASTEXITCODE -ne 0) { throw "llama.cpp was installed but does not start on this PC (code $LASTEXITCODE)." }
Write-Host 'Backend toolchain ready'
