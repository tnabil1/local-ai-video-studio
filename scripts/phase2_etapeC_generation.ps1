# LOCAL AI VIDEO STUDIO - Phase 2, step C : first real LTX-2.5 generation (no download).
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONIOENCODING = 'utf-8'
& 'D:\AI\ComfyUI\.venv\Scripts\python.exe' (Join-Path $root 'engine\test_ltx25_generation.py') @args
