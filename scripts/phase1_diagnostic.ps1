# LOCAL AI VIDEO STUDIO - Phase 1 diagnostic (READ ONLY)
# This script installs nothing and changes nothing on the system.
# It writes a report to ..\reports\phase1_diagnostic.txt and .json
# Usage (PowerShell):  powershell -ExecutionPolicy Bypass -File .\scripts\phase1_diagnostic.ps1

$ErrorActionPreference = 'SilentlyContinue'
$root    = Split-Path -Parent $PSScriptRoot
$outDir  = Join-Path $root 'reports'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$txtPath = Join-Path $outDir 'phase1_diagnostic.txt'
$jsonPath= Join-Path $outDir 'phase1_diagnostic.json'

$r = [ordered]@{}
function Run($exe, $argList) {
    $cmd = Get-Command $exe -ErrorAction SilentlyContinue
    if (-not $cmd) { return $null }
    try { return ((& $exe @argList 2>&1) | Out-String).Trim() } catch { return "ERROR: $_" }
}
function Where-All($exe) {
    $c = Get-Command $exe -All -ErrorAction SilentlyContinue
    if ($c) { return ($c | ForEach-Object { $_.Source }) } else { return @() }
}

Write-Host "Diagnostic en cours (30 s a 1 min)..." -ForegroundColor Cyan

# --- System ---
$os  = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$cs  = Get-CimInstance Win32_ComputerSystem
$r.os = [ordered]@{
    caption = $os.Caption; version = $os.Version; build = $os.BuildNumber
    arch = $os.OSArchitecture
}
$r.cpu = [ordered]@{ name = $cpu.Name.Trim(); cores = $cpu.NumberOfCores; threads = $cpu.NumberOfLogicalProcessors }
$r.ram_gb = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)
$r.ram_free_gb = [math]::Round($os.FreePhysicalMemory * 1KB / 1GB, 1)
$pf = Get-CimInstance Win32_PageFileUsage
$r.pagefile = @($pf | ForEach-Object { [ordered]@{ path = $_.Name; allocated_mb = $_.AllocatedBaseSize } })
$r.pagefile_auto = $cs.AutomaticManagedPagefile

# --- Disks ---
$r.disks = @(Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | ForEach-Object {
    [ordered]@{ drive = $_.DeviceID; size_gb = [math]::Round($_.Size/1GB,1); free_gb = [math]::Round($_.FreeSpace/1GB,1); fs = $_.FileSystem }
})

# --- Power ---
$bat = Get-CimInstance Win32_Battery
if ($bat) {
    $r.power = [ordered]@{
        battery_percent = $bat.EstimatedChargeRemaining
        on_ac_power = ($bat.BatteryStatus -eq 2 -or $bat.BatteryStatus -ge 6)
        battery_status_code = $bat.BatteryStatus
    }
}
$r.power_plan = Run 'powercfg' @('/getactivescheme')

# --- GPUs (Windows view) ---
$r.video_controllers = @(Get-CimInstance Win32_VideoController | ForEach-Object {
    [ordered]@{ name = $_.Name; driver_version = $_.DriverVersion; driver_date = "$($_.DriverDate)" }
})

# --- NVIDIA ---
$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if (-not $smi) {
    $cand = "$env:SystemRoot\System32\nvidia-smi.exe"
    if (Test-Path $cand) { $smi = Get-Item $cand }
}
if ($smi) {
    $smiExe = if ($smi.Source) { $smi.Source } else { $smi.FullName }
    $q = 'name,driver_version,memory.total,memory.used,compute_cap,power.limit,power.max_limit,temperature.gpu,pcie.link.gen.current,pcie.link.width.current,pstate'
    $r.nvidia_smi_query = ((& $smiExe "--query-gpu=$q" '--format=csv' 2>&1) | Out-String).Trim()
    $r.nvidia_smi_header = (((& $smiExe 2>&1) | Select-Object -First 12) | Out-String).Trim()
} else {
    $r.nvidia_smi_query = 'NOT FOUND'
}

# --- CUDA toolkit (optional) ---
$r.nvcc = Run 'nvcc' @('--version')
$r.cuda_path_env = $env:CUDA_PATH
$r.cuda_toolkits = @(Get-ChildItem 'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA' -Directory -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })

# --- Python ---
$r.py_launcher = Run 'py' @('-0p')
$r.python_paths = @(Where-All 'python')
$r.python_version = Run 'python' @('--version')
$r.pip_version = Run 'python' @('-m','pip','--version')
$torchTest = @'
import json, sys
out = {"python": sys.version}
try:
    import torch
    out["torch"] = torch.__version__
    out["torch_cuda"] = torch.version.cuda
    out["cuda_available"] = torch.cuda.is_available()
    if torch.cuda.is_available():
        out["device"] = torch.cuda.get_device_name(0)
        out["capability"] = list(torch.cuda.get_device_capability(0))
        out["arch_list"] = torch.cuda.get_arch_list()
        free, total = torch.cuda.mem_get_info()
        out["vram_total_gb"] = round(total / 1024**3, 2)
        out["vram_free_gb"] = round(free / 1024**3, 2)
        a = torch.randn(2048, 2048, device="cuda", dtype=torch.float16)
        b = (a @ a).sum().item()
        out["matmul_test"] = "OK"
except Exception as e:
    out["error"] = repr(e)
print(json.dumps(out))
'@
$tmpPy = Join-Path $env:TEMP 'lais_torch_check.py'
Set-Content -Path $tmpPy -Value $torchTest -Encoding ASCII
$r.system_python_torch = Run 'python' @($tmpPy)
Remove-Item $tmpPy -ErrorAction SilentlyContinue

# --- Tools ---
$r.git     = Run 'git' @('--version')
$r.ffmpeg  = (Run 'ffmpeg' @('-hide_banner','-version')) -split "`n" | Select-Object -First 1
$r.ffmpeg_nvenc = if (Get-Command ffmpeg -ErrorAction SilentlyContinue) { ((& ffmpeg -hide_banner -encoders 2>&1) | Select-String 'nvenc' | Out-String).Trim() } else { $null }
$r.node    = Run 'node' @('--version')
$r.npm     = Run 'npm.cmd' @('--version')
$r.uv      = Run 'uv' @('--version')
$r.conda   = Run 'conda' @('--version')
$r.ollama  = Run 'ollama' @('--version')
$r.winget  = Run 'winget' @('--version')

# --- Visual Studio Build Tools (needed by some CUDA extensions) ---
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (Test-Path $vswhere) {
    $r.msvc = ((& $vswhere -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property displayName 2>&1) | Out-String).Trim()
} else { $r.msvc = 'vswhere not found' }

# --- Windows settings relevant to AI tooling ---
$r.long_paths_enabled = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' -Name LongPathsEnabled).LongPathsEnabled
$r.hw_gpu_scheduling  = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers' -Name HwSchMode).HwSchMode
$r.documents_path = [Environment]::GetFolderPath('MyDocuments')
$r.onedrive_env = $env:OneDrive
$r.hf_home_env = $env:HF_HOME
$r.wsl = Run 'wsl.exe' @('--status')

$r.generated_at = (Get-Date).ToString('s')

# --- Write report ---
$r | ConvertTo-Json -Depth 6 | Set-Content -Path $jsonPath -Encoding UTF8
$lines = foreach ($k in $r.Keys) { "== $k ==`r`n$(($r[$k] | Out-String).Trim())`r`n" }
$lines | Set-Content -Path $txtPath -Encoding UTF8

Write-Host ""
Write-Host "Termine. Rapport ecrit dans :" -ForegroundColor Green
Write-Host "  $txtPath"
Write-Host "  $jsonPath"
Write-Host "Vous pouvez revenir dans Claude et ecrire : c'est fait" -ForegroundColor Yellow
