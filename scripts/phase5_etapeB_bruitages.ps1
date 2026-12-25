# LOCAL AI VIDEO STUDIO - Phase 5, step B : sound effects from video with LTX-2.5 (no download) + full mix.
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONIOENCODING = 'utf-8'
& (Join-Path $PSScriptRoot 'arreter_studio.ps1')
& 'D:\AI\ComfyUI\.venv\Scripts\python.exe' (Join-Path $root 'engine\test_bruitages.py')
