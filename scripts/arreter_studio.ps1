# LOCAL AI VIDEO STUDIO : stop everything left running (API on port 8000, ComfyUI on port 8188).
# Useful when the studio window was closed without Ctrl+C: ComfyUI may keep running in the background.
$found = $false
$denied = $false
Get-NetTCPConnection -LocalPort 8000,8188 -State Listen -ErrorAction SilentlyContinue |
    Select-Object -Property LocalPort, OwningProcess -Unique | ForEach-Object {
        $p = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
        if ($p) {
            Write-Host "Arret de $($p.ProcessName) (PID $($p.Id)) sur le port $($_.LocalPort)" -ForegroundColor Yellow
            try {
                Stop-Process -Id $p.Id -Force -ErrorAction Stop
                $script:found = $true
            } catch {
                Write-Host "Acces refuse : ce programme a ete lance depuis un PowerShell administrateur." -ForegroundColor Red
                Write-Host "Relancez ce script dans un PowerShell ouvert avec 'Executer en tant qu'administrateur'." -ForegroundColor Red
                $script:denied = $true
            }
        }
    }
if ($denied) { exit 1 }
if (-not $found) { Write-Host "Rien a arreter : ni l'API ni ComfyUI ne tournent." -ForegroundColor Green }
else { Start-Sleep 2; Write-Host "Studio arrete." -ForegroundColor Green }
