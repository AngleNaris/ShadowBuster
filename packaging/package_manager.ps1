param(
    [string]$OutDir = "C:\_MY_WORK\shadowstarter\dist-catalog",
    [string]$ShadowPackExe = "C:\_MY_WORK\shadowstarter\src-tauri\target\release\shadow-pack.exe",
    [switch]$SkipShellBuild,
    [switch]$IncludeCpuRuntime,
    [switch]$IncludeGpuRuntime
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

if (-not (Test-Path $ShadowPackExe)) { throw "找不到 shadow-pack.exe: $ShadowPackExe" }

$BackendText = Get-Content (Join-Path $RepoRoot "studio_backend.py") -Raw
if ($BackendText -notmatch 'APP_VERSION\s*=\s*"([^"]+)"') {
    throw "无法从 studio_backend.py 解析 APP_VERSION"
}
$Version = $Matches[1]
$GpuVer = if ($BackendText -match 'GPU_ENV_VERSION\s*=\s*"([^"]+)"') { $Matches[1] } else { $Version }
$GitCommit = (git -C $RepoRoot rev-parse HEAD 2>$null)
if ([string]::IsNullOrWhiteSpace($GitCommit)) { $GitCommit = "local" }

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

# 1. Build PyInstaller GUI shell (app package)
Push-Location $RepoRoot
try {
    if (-not $SkipShellBuild) {
        & (Join-Path $PSScriptRoot "build_shell.ps1")
        if ($LASTEXITCODE -ne 0) { throw "build_shell.ps1 failed" }
    }

    $ShellDir = Join-Path $RepoRoot "dist\ShadowBuster"
    if (-not (Test-Path (Join-Path $ShellDir "ShadowBuster.exe"))) {
        throw "未找到 PyInstaller 产出的 ShadowBuster.exe"
    }

    $StageApp = Join-Path ([System.IO.Path]::GetTempPath()) ("shadowbuster-app-" + [Guid]::NewGuid().ToString("N"))
    try {
        New-Item -ItemType Directory -Force -Path (Join-Path $StageApp "app") | Out-Null
        Copy-Item -Path (Join-Path $ShellDir "*") -Destination (Join-Path $StageApp "app") -Recurse -Force
        $LicSrc = Join-Path $RepoRoot "LICENSE"
        if (Test-Path $LicSrc) {
            Copy-Item $LicSrc (Join-Path $StageApp "app\LICENSE") -Force
        } else {
            Set-Content -Path (Join-Path $StageApp "app\LICENSE") -Value "ShadowBuster v$Version`nThird-party notices included." -Encoding UTF8
        }

        $ProbeFile = Join-Path $StageApp "shadowbuster-probe.json"
        $env:SHADOW_PROBE_REPORT_FILE = $ProbeFile
        $proc = Start-Process -FilePath (Join-Path $StageApp "app\ShadowBuster.exe") -ArgumentList @("--shadow-version", "--json") -WorkingDirectory (Join-Path $StageApp "app") -NoNewWindow -Wait -PassThru
        Remove-Item Env:SHADOW_PROBE_REPORT_FILE -ErrorAction SilentlyContinue
        if ($proc.ExitCode -ne 0) { throw "ShadowBuster --shadow-version 探针失败 (exit=$($proc.ExitCode))" }
        $verOut = if (Test-Path $ProbeFile) { (Get-Content $ProbeFile -Raw).Trim() } else { "" }
        if (-not $verOut) { throw "ShadowBuster --shadow-version 未输出探针 JSON" }
        Write-Host "[shadowbuster] version probe OK: $verOut"

        & $ShadowPackExe pack `
            --product shadowbuster `
            --version $Version `
            --package app `
            --label "主程序" `
            --input $StageApp `
            --license "app/LICENSE" `
            --commit $GitCommit `
            --out $OutDir
        if ($LASTEXITCODE -ne 0) { throw "shadow-pack app failed" }
    } finally {
        if (Test-Path $StageApp) { Remove-Item -Recurse -Force $StageApp }
    }

    # 2. Optional full CPU runtime sync & pack
    if ($IncludeCpuRuntime) {
        & (Join-Path $PSScriptRoot "runtime_sync.ps1") -Flavor cpu
        if ($LASTEXITCODE -ne 0) { throw "runtime_sync.ps1 -Flavor cpu failed" }
        $CpuSrc = Join-Path $RepoRoot "packaging\stage\runtime"
        $StageCpu = Join-Path ([System.IO.Path]::GetTempPath()) ("shadowbuster-cpu-" + [Guid]::NewGuid().ToString("N"))
        try {
            New-Item -ItemType Directory -Force -Path (Join-Path $StageCpu "cpu-runtime") | Out-Null
            Copy-Item -Path (Join-Path $CpuSrc "*") -Destination (Join-Path $StageCpu "cpu-runtime") -Recurse -Force
            Set-Content -Path (Join-Path $StageCpu "cpu-runtime\LICENSE") -Value "ShadowBuster CPU Runtime v$Version" -Encoding UTF8
            & $ShadowPackExe pack `
                --product shadowbuster `
                --version $Version `
                --package cpu-runtime `
                --label "基础音频引擎（必选）" `
                --input $StageCpu `
                --license "cpu-runtime/LICENSE" `
                --commit $GitCommit `
                --split-mb 1400 `
                --out $OutDir
            if ($LASTEXITCODE -ne 0) { throw "shadow-pack cpu-runtime failed" }
        } finally {
            if (Test-Path $StageCpu) { Remove-Item -Recurse -Force $StageCpu }
        }
    }

    # 3. Optional full GPU CUDA runtime sync & split-volume pack
    if ($IncludeGpuRuntime) {
        & (Join-Path $PSScriptRoot "runtime_sync.ps1") -Flavor gpu
        if ($LASTEXITCODE -ne 0) { throw "runtime_sync.ps1 -Flavor gpu failed" }
        $GpuSrc = Join-Path $RepoRoot "packaging\stage\runtime_gpu\env"
        $StageGpu = Join-Path ([System.IO.Path]::GetTempPath()) ("shadowbuster-gpu-" + [Guid]::NewGuid().ToString("N"))
        try {
            New-Item -ItemType Directory -Force -Path (Join-Path $StageGpu "gpu-runtime\env") | Out-Null
            Copy-Item -Path (Join-Path $GpuSrc "*") -Destination (Join-Path $StageGpu "gpu-runtime\env") -Recurse -Force
            Set-Content -Path (Join-Path $StageGpu "gpu-runtime\LICENSE") -Value "ShadowBuster CUDA GPU Runtime v$GpuVer" -Encoding UTF8
            & $ShadowPackExe pack `
                --product shadowbuster `
                --version $Version `
                --package gpu-runtime `
                --package-version $GpuVer `
                --label "显卡加速包（可选）" `
                --optional `
                --input $StageGpu `
                --license "gpu-runtime/LICENSE" `
                --commit $GitCommit `
                --split-mb 1400 `
                --out $OutDir
            if ($LASTEXITCODE -ne 0) { throw "shadow-pack gpu-runtime failed" }
        } finally {
            if (Test-Path $StageGpu) { Remove-Item -Recurse -Force $StageGpu }
        }
    }
} finally {
    Pop-Location
}
