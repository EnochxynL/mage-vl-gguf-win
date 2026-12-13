# Bootstrap a full working environment on Windows.
#
# The codec-video-prep extension links a locally built FFmpeg, and the fork's
# setup.py expects build_ffmpeg_install/ to exist before it is installed. That is
# why the dependency cannot simply be resolved by `uv sync`: this script builds
# FFmpeg first, then installs the fork, then syncs the rest.
#
# Usage:  powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Vendor = Join-Path $Root ".vendor"
$Fork = Join-Path $Vendor "codec-video-prep"
$ForkUrl = "https://github.com/EnochxynL/codec-video-prep"
$Bash = "C:\msys64\usr\bin\bash.exe"

if (-not (Test-Path $Bash)) {
    throw "MSYS2 bash not found at $Bash"
}

Push-Location $Root
try {
    Write-Host "== 1/4 clone the fork"
    New-Item -ItemType Directory -Force -Path $Vendor | Out-Null
    if (-not (Test-Path (Join-Path $Fork ".git"))) {
        git clone --branch windows $ForkUrl $Fork
    } else {
        git -C $Fork fetch origin windows
        git -C $Fork checkout windows
        git -C $Fork pull --ff-only
    }

    Write-Host "== 2/4 build the patched ffmpeg (takes about 10 minutes)"
    $script = Join-Path $Fork "scripts/build_win_ffmpeg.sh"
    if (-not (Test-Path $script)) { $script = Join-Path $Fork "build_pixel_ffmpeg.sh" }
    & $Bash ($script -replace '\\', '/')
    if ($LASTEXITCODE -ne 0) { throw "ffmpeg build failed" }

    Write-Host "== 3/4 create the environment"
    if (-not (Test-Path (Join-Path $Root ".venv"))) {
        uv venv
    }
    Write-Host "== 4/4 install"
    # the fork needs --no-build-isolation so it sees the current numpy headers
    uv pip install --no-build-isolation -e $Fork
    uv sync --no-install-package codec-video-prep

    Write-Host ""
    Write-Host "ready. try:"
    Write-Host "  uv run magevl-prep --video clip.mp4 --out out"
    Write-Host "  uv run magevl-export --dir out"
}
finally {
    Pop-Location
}
