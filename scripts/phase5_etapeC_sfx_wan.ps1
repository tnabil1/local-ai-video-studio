# LOCAL AI VIDEO STUDIO - Phase 5, step C
#  1) Stable Audio 3 Small SFX (about 3.4 GB) + sound effects test + full mix
#  2) Wan 2.2 14B text-to-video FP8 + 4-step LoRAs (about 38 GB) + first video test
# Downloads are resumable: if interrupted, run the same command again.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:HF_HOME = 'D:\AI\hf_cache'
$env:PYTHONIOENCODING = 'utf-8'
$hf = 'D:\AI\ComfyUI\.venv\Scripts\hf.exe'
$py = 'D:\AI\ComfyUI\.venv\Scripts\python.exe'
$yaml = 'D:\AI\ComfyUI\extra_model_paths.yaml'
Start-Transcript -Path (Join-Path $root 'reports\phase5C_log.txt') -Force | Out-Null

function Get-Files($repo, $dir, $files) {
    # $files : ordered hashtable relative path -> exact size (0 = only check that it is larger than 1 GB)
    foreach ($f in $files.Keys) {
        $p = Join-Path $dir ($f -replace '/', '\')
        $want = $files[$f]
        $ok = (Test-Path $p) -and ( ($want -gt 0 -and (Get-Item $p).Length -eq $want) -or ($want -eq 0 -and (Get-Item $p).Length -gt 1GB) )
        if (-not $ok) {
            Write-Host "Telechargement : $f" -ForegroundColor Cyan
            for ($i = 1; $i -le 3 -and -not $ok; $i++) {
                & $hf download $repo $f --local-dir $dir 2>&1 | Out-Host
                $ok = (Test-Path $p) -and ( ($want -gt 0 -and (Get-Item $p).Length -eq $want) -or ($want -eq 0 -and (Get-Item $p).Length -gt 1GB) )
                if (-not $ok) { Start-Sleep 10 }
            }
        }
        if (-not $ok) { Write-Host "ECHEC : $f absent ou incomplet. Relancez la meme commande." -ForegroundColor Red; return $false }
        Write-Host ("OK  {0}  ({1:N2} Go)" -f $f, ((Get-Item $p).Length / 1GB)) -ForegroundColor Green
    }
    return $true
}
function Add-Yaml($key, $text) {
    if (-not (Select-String -Path $yaml -Pattern "^${key}:" -Quiet)) { Add-Content -Path $yaml -Encoding ASCII -Value "`r`n$text" }
}

& (Join-Path $PSScriptRoot 'arreter_studio.ps1')

Write-Host "`n=== 1/4 Stable Audio 3 Small SFX (3,4 Go) ===" -ForegroundColor Cyan
$sa = [ordered]@{ 'checkpoints/stable_audio_3_small_sfx.safetensors' = 2270384940; 'text_encoders/t5gemma_b_b_ul2.safetensors' = 0 }
if (-not (Get-Files 'Comfy-Org/stable-audio-3' 'D:\AI\models\stable-audio-3' $sa)) { Stop-Transcript | Out-Null; exit 1 }
Add-Yaml 'stableaudio' "stableaudio:`r`n    base_path: D:\AI\models\stable-audio-3`r`n    checkpoints: checkpoints`r`n    text_encoders: text_encoders`r`n"

Write-Host "`n=== 2/4 Test des bruitages + mixage complet ===" -ForegroundColor Cyan
& $py -B (Join-Path $root 'engine\test_sfx_sa3.py')

Write-Host "`n=== 3/4 Wan 2.2 14B texte vers video (environ 38 Go) ===" -ForegroundColor Cyan
$wan = [ordered]@{
    'split_files/diffusion_models/wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors' = 14293923632
    'split_files/diffusion_models/wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors'  = 14293923632
    'split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors'              = 6735906897
    'split_files/vae/wan_2.1_vae.safetensors'                                      = 253815318
    'split_files/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors' = 1226977424
    'split_files/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors'  = 1226977424
}
if (-not (Get-Files 'Comfy-Org/Wan_2.2_ComfyUI_Repackaged' 'D:\AI\models\wan2.2' $wan)) { Stop-Transcript | Out-Null; exit 1 }
Add-Yaml 'wan22' "wan22:`r`n    base_path: D:\AI\models\wan2.2\split_files`r`n    diffusion_models: diffusion_models`r`n    text_encoders: text_encoders`r`n    vae: vae`r`n    loras: loras`r`n"

Write-Host "`n=== 4/4 Premier test Wan 2.2 (1280x720, 5 s) ===" -ForegroundColor Cyan
& $py -B (Join-Path $root 'engine\test_wan22.py')
Stop-Transcript | Out-Null
Write-Host "`nTermine. Revenez dans Claude et ecrivez : c'est fait" -ForegroundColor Yellow
