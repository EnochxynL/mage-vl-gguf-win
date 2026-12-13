"""Copy the runtime DLLs next to the codec_video_prep extension.

The extension links a locally built FFmpeg and the mingw runtime, and Windows only
resolves those from the extension's own directory. An editable install leaves them
in the build tree, so this step puts them where the import finds them.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from pathlib import Path

RUNTIME_DLLS = [
    "libwinpthread-1",
    "libgcc_s_seh-1",
    "libstdc++-6",
    "libiconv-2",
    "liblzma-5",
    "libz-1",
    "libbz2-1",
]


def package_dir() -> Path:
    spec = importlib.util.find_spec("codec_video_prep")
    if spec is None or not spec.submodule_search_locations:
        raise SystemExit("codec_video_prep is not importable; run uv sync first")
    return Path(list(spec.submodule_search_locations)[0])


def ffmpeg_bin() -> Path | None:
    """The patched ffmpeg build tree, from the fork checkout."""
    candidates = [
        os.environ.get("CVR_FFMPEG_INSTALL"),
        Path.cwd() / ".vendor" / "codec-video-prep" / "build_ffmpeg_install" / "bin",
    ]
    for c in candidates:
        if not c:
            continue
        p = Path(c)
        if p.is_dir() and any(p.glob("*.dll")):
            return p
    return None


def mingw_bin() -> Path | None:
    env = os.environ.get("MINGW_BIN")
    if env and Path(env).is_dir():
        return Path(env)
    for cand in (Path(r"C:\msys64\mingw64\bin"),):
        if cand.is_dir():
            return cand
    return None


def main() -> int:
    target = package_dir()
    copied = 0

    src = ffmpeg_bin()
    if src is None:
        print("warning: patched ffmpeg build not found (set CVR_FFMPEG_INSTALL)", file=sys.stderr)
    else:
        for dll in sorted(src.glob("*.dll")):
            shutil.copy2(dll, target / dll.name)
            copied += 1

    mingw = mingw_bin()
    if mingw is None:
        print("warning: mingw runtime directory not found (set MINGW_BIN)", file=sys.stderr)
    else:
        for name in RUNTIME_DLLS:
            dll = mingw / f"{name}.dll"
            if dll.is_file():
                shutil.copy2(dll, target / dll.name)
                copied += 1

    print(f"copied {copied} dlls to {target}")
    if copied == 0:
        return 1

    import codec_video_prep.cv_reader_fast as ext  # noqa: F401
    print("extension imports")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
