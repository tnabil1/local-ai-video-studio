# LOCAL AI VIDEO STUDIO - Phase 5, step A : ACE-Step 1.5 (music) download + test + first voice/music mix.
# Download: ace_step_1.5_turbo_aio.safetensors (10.0 GB), resumable.
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:HF_HOME = 'D:\AI\hf_cache'
$env:PYTHONIOENCODING = 'utf-8'
$Dir = 'D:\AI\models\ace-step'
$File = Join-Path $Dir 'checkpoints\ace_step_1.5_turbo_aio.safetensors'
$Expected = 10025478736

Write-Host "=== 1/3 Telechargement d'ACE-Step 1.5 turbo (10,0 Go) ===" -ForegroundColor Cyan
if (-not ((Test-Path $File) -and ((Get-Item $File).Length -eq $Expected))) {
    & 'D:\AI\ComfyUI\.venv\Scripts\hf.exe' download Comfy-Org/ace_step_1.5_ComfyUI_files checkpoints/ace_step_1.5_turbo_aio.safetensors --local-dir $Dir
}
if (-not ((Test-Path $File) -and ((Get-Item $File).Length -eq $Expected))) {
    Write-Host "ECHEC : fichier absent ou incomplet. Relancez la meme commande pour reprendre." -ForegroundColor Red; exit 1
}
Write-Host "ACE-Step OK ($Expected octets)" -ForegroundColor Green

Write-Host ""
Write-Host "=== 2/3 Declaration du dossier dans ComfyUI ===" -ForegroundColor Cyan
$yaml = 'D:\AI\ComfyUI\extra_model_paths.yaml'
if (-not (Select-String -Path $yaml -Pattern 'acestep:' -Quiet)) {
    Add-Content -Path $yaml -Encoding ASCII -Value "`r`nacestep:`r`n    base_path: $Dir`r`n    checkpoints: checkpoints`r`n"
}
Get-Content $yaml

Write-Host ""
Write-Host "=== 3/3 Musique de test + mixage voix/musique ===" -ForegroundColor Cyan
& 'D:\AI\ComfyUI\.venv\Scripts\python.exe' (Join-Path $root 'engine\test_musique.py')
