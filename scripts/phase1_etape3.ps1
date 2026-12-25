# LOCAL AI VIDEO STUDIO - Phase 1, step 3
# Creates an isolated Python 3.12 environment (.venv) with uv and installs PyTorch CUDA 12.8.
# Does NOT touch the existing Python 3.11. Download size: about 3 GB.
# Writes ..\reports\phase1_etape3_log.txt and ..\reports\phase1_torch.json
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$logPath  = Join-Path $root 'reports\phase1_etape3_log.txt'
$jsonPath = Join-Path $root 'reports\phase1_torch.json'
Start-Transcript -Path $logPath -Force | Out-Null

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

Step "1/4 Installation de Python 3.12 (gere par uv)" { uv python install 3.12 }
Step "2/4 Creation de l'environnement .venv" { uv venv --python 3.12 --allow-existing .venv }
Step "3/4 Installation de PyTorch CUDA 12.8 (environ 3 Go, patience)" {
    uv pip install --python .venv\Scripts\python.exe torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
}

$check = @'
import json, sys, time
out = {"python": sys.version.split()[0]}
try:
    import torch
    out["torch"] = torch.__version__
    out["torch_cuda"] = torch.version.cuda
    out["cudnn"] = torch.backends.cudnn.version()
    out["cuda_available"] = torch.cuda.is_available()
    if torch.cuda.is_available():
        out["device"] = torch.cuda.get_device_name(0)
        out["capability"] = list(torch.cuda.get_device_capability(0))
        out["arch_list"] = torch.cuda.get_arch_list()
        out["sm_120_supported"] = "sm_120" in torch.cuda.get_arch_list()
        free, total = torch.cuda.mem_get_info()
        out["vram_total_gb"] = round(total / 1024**3, 2)
        out["vram_free_gb"] = round(free / 1024**3, 2)
        out["bf16_supported"] = torch.cuda.is_bf16_supported()
        n = 8192
        for dt in (torch.float16, torch.bfloat16):
            a = torch.randn(n, n, device="cuda", dtype=dt)
            b = torch.randn(n, n, device="cuda", dtype=dt)
            torch.cuda.synchronize()
            for _ in range(3): a @ b
            torch.cuda.synchronize()
            t = time.time(); it = 20
            for _ in range(it): c = a @ b
            torch.cuda.synchronize()
            dt_s = time.time() - t
            out[f"matmul_{str(dt).split('.')[-1]}_tflops"] = round(2 * n**3 * it / dt_s / 1e12, 1)
        out["result_finite"] = bool(torch.isfinite(c.float()).all().item())
        out["max_mem_allocated_gb"] = round(torch.cuda.max_memory_allocated() / 1024**3, 2)
except Exception as e:
    out["error"] = repr(e)
print(json.dumps(out, indent=2))
'@
$tmp = Join-Path $env:TEMP 'lais_torch_check.py'
Set-Content -Path $tmp -Value $check -Encoding ASCII
Step "4/4 Test du GPU avec PyTorch" {
    $res = & .\.venv\Scripts\python.exe $tmp
    $res | Set-Content -Path $jsonPath -Encoding UTF8
    $res | Write-Host
}
Remove-Item $tmp -ErrorAction SilentlyContinue
Stop-Transcript | Out-Null
Write-Host ""
Write-Host "Termine. Revenez dans Claude et ecrivez : c'est fait" -ForegroundColor Yellow
