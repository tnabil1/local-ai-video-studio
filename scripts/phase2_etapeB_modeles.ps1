# LOCAL AI VIDEO STUDIO - Phase 2, step B
# Downloads the minimal LTX-2.5 set (about 36 GB) into D:\AI\models\ltx-2.5
# Resumable: if interrupted, run the same command again, it continues where it stopped.
# Writes ..\reports\phase2_etapeB_modeles.txt
$ErrorActionPreference = 'Continue'
$root    = Split-Path -Parent $PSScriptRoot
$report  = Join-Path $root 'reports\phase2_etapeB_modeles.txt'
$Models  = 'D:\AI\models\ltx-2.5'
$hf      = 'D:\AI\ComfyUI\.venv\Scripts\hf.exe'
$env:HF_HOME = 'D:\AI\hf_cache'
$env:HF_HUB_DISABLE_TELEMETRY = '1'

$files = [ordered]@{
    'diffusion_models/ltx-2.5-22b-distilled-transformer-nvfp4.safetensors'          = 18721548408
    'text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors'      = 15372969374
    'vae/ltx-2.5-video-vae-conv-bf16.safetensors'                                    = 1452269922
    'vae/ltx-2.5-audio-vae-bf16.safetensors'                                         = 364866540
}
$total = ($files.Values | Measure-Object -Sum).Sum
$free = (Get-PSDrive D).Free
Write-Host ("A telecharger : {0:N1} Go | Libre sur D: : {1:N1} Go" -f ($total/1GB), ($free/1GB)) -ForegroundColor Cyan
if ($free -lt ($total + 20GB)) { Write-Host "ECHEC : espace insuffisant sur D:" -ForegroundColor Red; exit 1 }

$i = 0
foreach ($f in $files.Keys) {
    $i++
    Write-Host ""
    Write-Host ("=== {0}/{1} {2} ({3:N1} Go) ===" -f $i, $files.Count, $f, ($files[$f]/1GB)) -ForegroundColor Cyan
    $tries = 0
    do {
        $tries++
        & $hf download lightricks/ltx-2.5 $f --local-dir $Models
        $ok = ($LASTEXITCODE -eq 0)
        if (-not $ok) { Write-Host "Nouvelle tentative dans 15 s ($tries/3)..." -ForegroundColor Yellow; Start-Sleep 15 }
    } while (-not $ok -and $tries -lt 3)
}

Write-Host ""
Write-Host "=== Verification des fichiers ===" -ForegroundColor Cyan
$lines = @()
$allOk = $true
foreach ($f in $files.Keys) {
    $p = Join-Path $Models ($f -replace '/', '\')
    if (Test-Path $p) {
        $sz = (Get-Item $p).Length
        $st = if ($sz -eq $files[$f]) { 'OK' } else { $allOk = $false; "TAILLE INCORRECTE (attendu $($files[$f]))" }
        $lines += "$st | $sz | $f"
    } else { $allOk = $false; $lines += "MANQUANT | 0 | $f" }
}
$lines += "global: $(if ($allOk) {'OK'} else {'INCOMPLET'})"
$lines += "free_D_gb: $([math]::Round((Get-PSDrive D).Free/1GB,1))"
$lines += "generated_at: $((Get-Date).ToString('s'))"
$lines | Set-Content -Path $report -Encoding UTF8
$lines | ForEach-Object { Write-Host $_ }
Write-Host ""
if ($allOk) { Write-Host "Termine : tous les fichiers sont complets." -ForegroundColor Green }
else { Write-Host "Incomplet : relancez la meme commande pour reprendre." -ForegroundColor Red }
Write-Host "Revenez dans Claude et ecrivez : c'est fait" -ForegroundColor Yellow
