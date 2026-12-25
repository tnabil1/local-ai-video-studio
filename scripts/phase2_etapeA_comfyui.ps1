# LOCAL AI VIDEO STUDIO - Phase 2, step A
# Installs ComfyUI (headless engine) in D:\AI\ComfyUI with its own Python 3.12 venv + PyTorch cu128,
# configures it to read models from D:\AI\models, and checks access to the LTX-2.5 repository.
# Downloads: ComfyUI code (small) + Python packages (PyTorch is reused from the uv cache when possible).
# Writes ..\reports\phase2_etapeA_log.txt
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$logPath = Join-Path $root 'reports\phase2_etapeA_log.txt'
Start-Transcript -Path $logPath -Force | Out-Null

$AI      = 'D:\AI'
$Comfy   = Join-Path $AI 'ComfyUI'
$Models  = Join-Path $AI 'models\ltx-2.5'
$Py      = Join-Path $Comfy '.venv\Scripts\python.exe'

function Step($title, [scriptblock]$block) {
    Write-Host ""
    Write-Host "=== $title ===" -ForegroundColor Cyan
    & $block
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ECHEC a l'etape : $title (code $LASTEXITCODE)" -ForegroundColor Red
        Stop-Transcript | Out-Null
        exit 1
    }
}

Step "1/6 Creation des dossiers D:\AI" {
    New-Item -ItemType Directory -Force -Path $AI, $Models, (Join-Path $AI 'hf_cache') | Out-Null
    $global:LASTEXITCODE = 0
}
Step "2/6 Recuperation de ComfyUI (git)" {
    if (Test-Path (Join-Path $Comfy '.git')) { git -C $Comfy pull --ff-only }
    else { git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git $Comfy }
}
Step "3/6 Environnement Python 3.12 de ComfyUI" { uv venv --python 3.12 --allow-existing (Join-Path $Comfy '.venv') }
Step "4/6 PyTorch CUDA 12.8 + dependances ComfyUI" {
    uv pip install --python $Py torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
    if ($LASTEXITCODE -ne 0) { return }
    uv pip install --python $Py -r (Join-Path $Comfy 'requirements.txt') "huggingface_hub[hf_xet]" --extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match
}
Step "5/6 Configuration des chemins de modeles" {
@"
ltx25:
    base_path: $Models
    diffusion_models: diffusion_models
    text_encoders: text_encoders
    vae: vae
    latent_upscale_models: latent_upscale_models
    loras: loras
"@ | Set-Content -Path (Join-Path $Comfy 'extra_model_paths.yaml') -Encoding ASCII
    Get-Content (Join-Path $Comfy 'extra_model_paths.yaml')
    $global:LASTEXITCODE = 0
}
Step "6/6 Test de demarrage de ComfyUI (sans interface)" {
    Push-Location $Comfy
    & $Py main.py --quick-test-for-ci 2>&1 | Select-Object -Last 25
    $code = $LASTEXITCODE
    Pop-Location
    $global:LASTEXITCODE = $code
}

Write-Host ""
Write-Host "=== Verification de l'acces au depot LTX-2.5 (fichier README, quelques Ko) ===" -ForegroundColor Cyan
$env:HF_HOME = Join-Path $AI 'hf_cache'
$hf = Join-Path $Comfy '.venv\Scripts\hf.exe'
& $hf download lightricks/ltx-2.5 README.md --local-dir $Models 2>&1 | Select-Object -Last 10
if ($LASTEXITCODE -eq 0) { Write-Host "ACCES LTX-2.5 : OK" -ForegroundColor Green }
else { Write-Host "ACCES LTX-2.5 : REFUSE (licence a accepter ou connexion requise)" -ForegroundColor Red }

Stop-Transcript | Out-Null
Write-Host ""
Write-Host "Termine. Revenez dans Claude et ecrivez : c'est fait" -ForegroundColor Yellow
