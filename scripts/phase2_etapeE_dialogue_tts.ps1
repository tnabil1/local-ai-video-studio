# LOCAL AI VIDEO STUDIO - Phase 2, step E : TTS dialogue (Qwen3-TTS VoiceDesign) -> audio-driven LTX-2.5 video
# Downloads: Qwen3-TTS 1.7B VoiceDesign (about 4.5 GB) + Python packages (PyTorch reused from uv cache).
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$log = Join-Path $root 'reports\phase2_etapeE_log.txt'
Start-Transcript -Path $log -Force | Out-Null
$env:HF_HOME = 'D:\AI\hf_cache'
$env:PYTHONIOENCODING = 'utf-8'
$TtsPy = 'D:\AI\tts\.venv\Scripts\python.exe'
$ModelDir = 'D:\AI\models\qwen3-tts-1.7b-voicedesign'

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

Step "1/5 Environnement Python 3.12 pour les voix (D:\AI\tts)" {
    New-Item -ItemType Directory -Force -Path 'D:\AI\tts' | Out-Null
    uv venv --python 3.12 --allow-existing 'D:\AI\tts\.venv'
}
Step "2/5 PyTorch CUDA 12.8 + qwen-tts" {
    uv pip install --python $TtsPy torch torchaudio --index-url https://download.pytorch.org/whl/cu128
    if ($LASTEXITCODE -ne 0) { return }
    uv pip install --python $TtsPy qwen-tts soundfile numpy --extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match
    if ($LASTEXITCODE -ne 0) { return }
    & $TtsPy -c "import torch, qwen_tts; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())"
}
Step "3/5 Telechargement de Qwen3-TTS 1.7B VoiceDesign (environ 4,5 Go)" {
    & 'D:\AI\ComfyUI\.venv\Scripts\hf.exe' download Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign --local-dir $ModelDir
}
Step "4/5 Generation du dialogue en francais" {
    & $TtsPy (Join-Path $root 'engine\tts_dialogue_test.py')
}
$info = Get-Content (Join-Path $root 'reports\phase2E_tts.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$dur = [math]::Round([double]$info.fin_parole_s + 0.6, 2)
Step "5/5 Video LTX-2.5 pilotee par le dialogue ($dur s, 1280x704, deux passes)" {
    & 'D:\AI\ComfyUI\.venv\Scripts\python.exe' (Join-Path $root 'engine\test_ltx25_generation.py') `
        --mode standard --width 1280 --height 704 --duration $dur `
        --prompt-file (Join-Path $root 'engine\prompts\scene_bibliotheque.txt') --audio dialogue_test.wav
}
Stop-Transcript | Out-Null
