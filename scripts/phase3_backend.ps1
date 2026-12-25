# LOCAL AI VIDEO STUDIO - Phase 3 : install backend deps, run automated tests, then a real generation via the API.
# Download: a few small Python packages (FastAPI, Uvicorn, SQLAlchemy...), no model.
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONIOENCODING = 'utf-8'
$py = Join-Path $root '.venv\Scripts\python.exe'
$log = Join-Path $root 'reports\phase3_log.txt'
Start-Transcript -Path $log -Force | Out-Null

Write-Host "=== 1/3 Installation des dependances du backend ===" -ForegroundColor Cyan
uv pip install --python $py -r backend\requirements.txt
if ($LASTEXITCODE -ne 0) { Write-Host "ECHEC installation" -ForegroundColor Red; Stop-Transcript | Out-Null; exit 1 }

Write-Host ""
Write-Host "=== 2/3 Tests automatiques (moteur simule, sans GPU) ===" -ForegroundColor Cyan
Push-Location backend
& $py -B -m pytest -q -p no:cacheprovider
$code = $LASTEXITCODE
Pop-Location
if ($code -ne 0) { Write-Host "ECHEC des tests automatiques" -ForegroundColor Red; Stop-Transcript | Out-Null; exit 1 }

Write-Host ""
Write-Host "=== 3/3 Generation reelle lancee par l'API ===" -ForegroundColor Cyan
& $py -B (Join-Path $root 'scripts\phase3_test_api_reel.py')
Stop-Transcript | Out-Null
