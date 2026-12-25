# LOCAL AI VIDEO STUDIO : start the backend API on http://127.0.0.1:8000 (Ctrl+C to stop).
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONIOENCODING = 'utf-8'
Write-Host "API : http://127.0.0.1:8000   Documentation : http://127.0.0.1:8000/docs" -ForegroundColor Green
& (Join-Path $root '.venv\Scripts\python.exe') -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
