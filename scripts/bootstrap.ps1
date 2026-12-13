# Bootstrap a full working environment on Windows.
#
# The codec-video-prep extension links a locally built FFmpeg and the fork's
# setup.py expects build_ffmpeg_install/ to exist before it is installed, so the
# fork is cloned and built first. pyproject.toml points [tool.uv.sources] at that
# clone, which is why a plain `uv sync` works after this script.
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
    Write-Host "== 1/3 clone the fork"
    New-Item -ItemType Directory -Force -Path $Vendor | Out-Null
    if (-not (Test-Path (Join-Path $Fork ".git"))) {
        git clone --branch windows $ForkUrl $Fork
    } else {
        git -C $Fork fetch origin windows
        git -C $Fork checkout windows
        git -C $Fork pull --ff-only
    }

    Write-Host "== 2/3 build the patched ffmpeg (about ten minutes)"
    $script = Join-Path $Fork "scripts/build_win_ffmpeg.sh"
    if (-not (Test-Path $script)) { $script = Join-Path $Fork "build_pixel_ffmpeg.sh" }
    & $Bash ($script -replace '\\', '/')
    if ($LASTEXITCODE -ne 0) { throw "ffmpeg build failed" }

    Write-Host "== 3/3 create the environment and install"
    if (-not (Test-Path (Join-Path $Root ".venv"))) {
        uv venv
    }
    uv sync
    # an editable install keeps the dlls in the build tree, put them next to the pyd
    & (Join-Path $Root ".venv\Scripts\python.exe") (Join-Path $Root "scripts\fix_runtime_dlls.py")
    if ($LASTEXITCODE -ne 0) { throw "runtime dll setup failed" }

    Write-Host ""
    Write-Host "ready. try:"
    Write-Host "  uv run magevl-prep --video clip.mp4 --out out"
    Write-Host "  uv run magevl-export --dir out"
}
finally {
    Pop-Location
}
