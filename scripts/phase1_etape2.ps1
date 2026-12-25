# LOCAL AI VIDEO STUDIO - Phase 1, step 2
# 1) Checks that Git and FFmpeg are installed (read only)
# 2) Enables Windows long paths (LongPathsEnabled = 1) - requires Administrator
# Writes ..\reports\phase1_etape2.txt
$root = Split-Path -Parent $PSScriptRoot
$out  = Join-Path $root 'reports\phase1_etape2.txt'
$log  = @()

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$log += "admin: $isAdmin"

foreach ($t in @('git','ffmpeg','ffprobe')) {
    $c = Get-Command $t -ErrorAction SilentlyContinue
    if ($c) {
        $v = ((& $t $(if ($t -eq 'git') {'--version'} else {'-version'}) 2>&1) | Select-Object -First 1 | Out-String).Trim()
        $log += "${t}: OK | $($c.Source) | $v"
    } else { $log += "${t}: NOT FOUND" }
}
if (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
    $nv = ((& ffmpeg -hide_banner -encoders 2>&1) | Select-String 'nvenc' | ForEach-Object { ($_ -split '\s+')[2] }) -join ', '
    $log += "ffmpeg nvenc encoders: $nv"
}

$key = 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem'
$before = (Get-ItemProperty $key -Name LongPathsEnabled -ErrorAction SilentlyContinue).LongPathsEnabled
$log += "long_paths_before: $before"
if ($isAdmin) {
    New-ItemProperty -Path $key -Name LongPathsEnabled -Value 1 -PropertyType DWORD -Force | Out-Null
} else {
    $log += "long_paths: NOT CHANGED (PowerShell is not running as Administrator)"
}
$after = (Get-ItemProperty $key -Name LongPathsEnabled -ErrorAction SilentlyContinue).LongPathsEnabled
$log += "long_paths_after: $after"
$log += "generated_at: $((Get-Date).ToString('s'))"

$log | Set-Content -Path $out -Encoding UTF8
$log | ForEach-Object { Write-Host $_ }
Write-Host ""
Write-Host "Termine. Revenez dans Claude et ecrivez : c'est fait" -ForegroundColor Yellow
