# LOCAL AI VIDEO STUDIO - Phase 2, step D
# 1) Downloads the LTX-2.5 latent spatial upscaler x2 (about 1.0 GB) - resumable
# 2) Runs the two-pass "standard" test: 1280x704, 5 s, with the end-of-shot silence hint
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:HF_HOME = 'D:\AI\hf_cache'
$env:PYTHONIOENCODING = 'utf-8'
$f = 'latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors'
$dest = 'D:\AI\models\ltx-2.5\latent_upscale_models\ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors'
$expected = 995778752

Write-Host "=== 1/2 Telechargement de l'upscaler (1,0 Go) ===" -ForegroundColor Cyan
if (-not ((Test-Path $dest) -and ((Get-Item $dest).Length -eq $expected))) {
    & 'D:\AI\ComfyUI\.venv\Scripts\hf.exe' download lightricks/ltx-2.5 $f --local-dir 'D:\AI\models\ltx-2.5'
}
if (-not ((Test-Path $dest) -and ((Get-Item $dest).Length -eq $expected))) {
    Write-Host "ECHEC : upscaler absent ou incomplet. Relancez la meme commande." -ForegroundColor Red
    exit 1
}
Write-Host "Upscaler OK ($expected octets)" -ForegroundColor Green

Write-Host ""
Write-Host "=== 2/2 Generation en deux passes (1280x704, 5 s) ===" -ForegroundColor Cyan
& 'D:\AI\ComfyUI\.venv\Scripts\python.exe' (Join-Path $root 'engine\test_ltx25_generation.py') --mode standard --width 1280 --height 704 --duration 5 --end-silence
