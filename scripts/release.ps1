<#
.SYNOPSIS
    ShadowBuster 统一双轨发布入口（Inno 独立安装器 + THE SHADOW Manager 分包）。
.DESCRIPTION
    遵循 THE SHADOW 全家桶统一打包规范：
      -Target standalone : 串联 build_shell.ps1 -> runtime_sync.ps1 -Flavor cpu -> ISCC installer.iss（可选 -IncludeGpuEnv）+ SHA256SUMS.txt
      -Target manager    : 调用 packaging/package_manager.ps1 产出 app 及可选 cpu-runtime / gpu-runtime Zip64 分卷包与 .report.json
      -Target all        : 一次外壳构建同时产出 standalone 与 manager（默认）
#>
[CmdletBinding()]
param(
    [ValidateSet('standalone', 'manager', 'all')]
    [string]$Target = 'all',

    [string]$OutDir,
    [string]$ManagerOutDir,
    [string]$ShadowPackExe,
    [switch]$IncludeCpuRuntime,
    [switch]$IncludeGpuRuntime,
    [switch]$IncludeGpuEnv,
    [switch]$SkipBuild,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$RepoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$PackagingDir = Join-Path $RepoRoot 'packaging'

$backendText = Get-Content -LiteralPath (Join-Path $RepoRoot 'studio_backend.py') -Raw
if ($backendText -notmatch 'APP_VERSION\s*=\s*"([^"]+)"') {
    throw '无法从 studio_backend.py 解析 APP_VERSION'
}
$Version = $Matches[1]
$GpuVer = if ($backendText -match 'GPU_ENV_VERSION\s*=\s*"([^"]+)"') { $Matches[1] } else { $Version }

$issText = Get-Content -LiteralPath (Join-Path $PackagingDir 'installer.iss') -Raw
if ($issText -notmatch '#define\s+MyAppVersion\s+"([^"]+)"' -or $Matches[1] -ne $Version) {
    throw "packaging/installer.iss 版本号与 studio_backend.py ($Version) 不一致"
}

if ([string]::IsNullOrWhiteSpace($OutDir)) {
    $OutDir = Join-Path $RepoRoot "dist-release\v$Version"
} else {
    $OutDir = [System.IO.Path]::GetFullPath($OutDir)
}

$StandaloneOut = Join-Path $OutDir 'standalone'
$ManagerOut = Join-Path $OutDir 'manager'

if ([string]::IsNullOrWhiteSpace($ShadowPackExe)) {
    $candidates = @(
        $env:SHADOW_PACK_EXE,
        (Join-Path (Split-Path -Parent $RepoRoot) 'shadowstarter\src-tauri\target\release\shadow-pack.exe'),
        'C:\_MY_WORK\shadowstarter\src-tauri\target\release\shadow-pack.exe'
    ) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }
    $ShadowPackExe = ($candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1)
}

function Find-Iscc {
    $candidates = @(
        $env:ISCC_EXE,
        (Get-Command ISCC.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue),
        'C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
        'C:\Program Files\Inno Setup 6\ISCC.exe',
        (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe')
    ) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }
    return ($candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1)
}

function Write-Sha256Sums([string]$Directory) {
    $files = Get-ChildItem -LiteralPath $Directory -File | Where-Object { $_.Name -ne 'SHA256SUMS.txt' } | Sort-Object Name
    $lines = foreach ($f in $files) {
        $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $f.FullName).Hash.ToLowerInvariant()
        "$hash *$($f.Name)"
    }
    [System.IO.File]::WriteAllLines(
        (Join-Path $Directory 'SHA256SUMS.txt'),
        [string[]]$lines,
        [System.Text.UTF8Encoding]::new($false)
    )
}

$isccExe = Find-Iscc
Write-Host "[shadowbuster] version=$Version gpuVer=$GpuVer target=$Target out=$OutDir skipBuild=$SkipBuild dryRun=$DryRun"

if ($DryRun) {
    if ($Target -in @('standalone', 'all')) {
        Write-Host "[DryRun] standalone -> packaging/build_shell.ps1 -> packaging/runtime_sync.ps1 -Flavor cpu -> ISCC packaging/installer.iss -> $StandaloneOut\ShadowBuster-Setup-$Version.exe (ISCC=$isccExe)"
        if ($IncludeGpuEnv) {
            Write-Host "[DryRun] standalone -> packaging/runtime_sync.ps1 -Flavor gpu -> packaging/build_gpu_env.ps1 -> $StandaloneOut\gpu-env\"
        }
    }
    if ($Target -in @('manager', 'all')) {
        Write-Host "[DryRun] manager    -> packaging/package_manager.ps1 (cpu=$IncludeCpuRuntime, gpu=$IncludeGpuRuntime) -> $ManagerOut (shadow-pack=$ShadowPackExe)"
        if ($ManagerOutDir) { Write-Host "[DryRun] sync       -> $ManagerOutDir" }
    }
    exit 0
}

$shellBuiltHere = $false
Push-Location $RepoRoot
try {
    if ($Target -in @('standalone', 'all')) {
        if (-not $isccExe) {
            throw '未找到 Inno Setup 编译器 ISCC.exe，请安装 Inno Setup 6 或设置环境变量 ISCC_EXE'
        }
        $shellExe = Join-Path $RepoRoot 'dist\ShadowBuster\ShadowBuster.exe'
        if (-not $SkipBuild -or -not (Test-Path -LiteralPath $shellExe -PathType Leaf)) {
            & (Join-Path $PackagingDir 'build_shell.ps1')
            if ($LASTEXITCODE -ne 0) { throw "build_shell.ps1 失败 (exit=$LASTEXITCODE)" }
            $shellBuiltHere = $true
        }
        $cpuPy = Join-Path $PackagingDir 'stage\runtime\env\python.exe'
        if (-not $SkipBuild -or -not (Test-Path -LiteralPath $cpuPy -PathType Leaf)) {
            & (Join-Path $PackagingDir 'runtime_sync.ps1') -Flavor cpu
            if ($LASTEXITCODE -ne 0) { throw "runtime_sync.ps1 -Flavor cpu 失败 (exit=$LASTEXITCODE)" }
        }
        & $isccExe (Join-Path $PackagingDir 'installer.iss')
        if ($LASTEXITCODE -ne 0) { throw "ISCC installer.iss 失败 (exit=$LASTEXITCODE)" }

        $setupExe = Join-Path $PackagingDir "out\ShadowBuster-Setup-$Version.exe"
        if (-not (Test-Path -LiteralPath $setupExe -PathType Leaf)) {
            throw "未找到 Inno 安装程序: $setupExe"
        }
        New-Item -ItemType Directory -Force -Path $StandaloneOut | Out-Null
        Copy-Item -LiteralPath $setupExe -Destination (Join-Path $StandaloneOut (Split-Path -Leaf $setupExe)) -Force

        if ($IncludeGpuEnv) {
            & (Join-Path $PackagingDir 'runtime_sync.ps1') -Flavor gpu
            if ($LASTEXITCODE -ne 0) { throw "runtime_sync.ps1 -Flavor gpu 失败 (exit=$LASTEXITCODE)" }
            & (Join-Path $PackagingDir 'build_gpu_env.ps1')
            if ($LASTEXITCODE -ne 0) { throw "build_gpu_env.ps1 失败 (exit=$LASTEXITCODE)" }
            $gpuOutSrc = Join-Path $PackagingDir 'out\gpu-env'
            $gpuOutDst = Join-Path $StandaloneOut 'gpu-env'
            New-Item -ItemType Directory -Force -Path $gpuOutDst | Out-Null
            Copy-Item -Path (Join-Path $gpuOutSrc '*') -Destination $gpuOutDst -Recurse -Force
        }

        Write-Sha256Sums -Directory $StandaloneOut
        Write-Host "[shadowbuster] standalone OK -> $StandaloneOut"
    }

    if ($Target -in @('manager', 'all')) {
        if ([string]::IsNullOrWhiteSpace($ShadowPackExe) -or -not (Test-Path -LiteralPath $ShadowPackExe -PathType Leaf)) {
            throw '找不到 shadow-pack.exe，请先在 shadowstarter 运行 scripts/release.ps1 -Target tools'
        }
        New-Item -ItemType Directory -Force -Path $ManagerOut | Out-Null
        $mgrArgs = @{
            OutDir = $ManagerOut
            ShadowPackExe = $ShadowPackExe
        }
        if ($SkipBuild -or $shellBuiltHere) { $mgrArgs['SkipShellBuild'] = $true }
        if ($IncludeCpuRuntime) { $mgrArgs['IncludeCpuRuntime'] = $true }
        if ($IncludeGpuRuntime) { $mgrArgs['IncludeGpuRuntime'] = $true }

        & (Join-Path $PackagingDir 'package_manager.ps1') @mgrArgs
        if ($LASTEXITCODE -ne 0) { throw "package_manager.ps1 失败 (exit=$LASTEXITCODE)" }
        Write-Host "[shadowbuster] manager OK -> $ManagerOut"

        if (-not [string]::IsNullOrWhiteSpace($ManagerOutDir)) {
            $syncDir = [System.IO.Path]::GetFullPath($ManagerOutDir)
            if ($syncDir -ne [System.IO.Path]::GetFullPath($ManagerOut)) {
                New-Item -ItemType Directory -Force -Path $syncDir | Out-Null
                Get-ChildItem -LiteralPath $ManagerOut -File | Where-Object {
                    $_.Name -like "shadowbuster-*"
                } | ForEach-Object {
                    Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $syncDir $_.Name) -Force
                }
                Write-Host "[shadowbuster] manager synced -> $syncDir"
            }
        }
    }
} finally {
    Pop-Location
}
