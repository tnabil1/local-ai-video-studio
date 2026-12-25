# LOCAL AI VIDEO STUDIO : start the studio (API + interface) and open it in the browser.
# Close this window or press Ctrl+C to stop. ComfyUI is stopped with it.
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONIOENCODING = 'utf-8'
$py = Join-Path $root '.venv\Scripts\python.exe'
# Stop anything left over from a previous session (window closed without Ctrl+C)
& (Join-Path $PSScriptRoot 'arreter_studio.ps1')
Write-Host "Demarrage de Local AI Video Studio..." -ForegroundColor Cyan
$job = Start-Job -ScriptBlock {
    for ($i = 0; $i -lt 60; $i++) {
        try { Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/api/health -TimeoutSec 2 | Out-Null; Start-Process 'http://127.0.0.1:8000/'; return } catch { Start-Sleep 1 }
    }
}
Write-Host "Interface : http://127.0.0.1:8000/   (Ctrl+C pour arreter)" -ForegroundColor Green
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
Remove-Job $job -Force -ErrorAction SilentlyContinue
