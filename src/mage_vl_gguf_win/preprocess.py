"""Run the official codec preprocessing.

The `cv-preinfer` entry point comes from the codec-video-prep fork, which links a
locally built FFmpeg. The parameters mirror the Mage-VL processor call.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

DEFAULTS = {
    "target_canvas": 32,
    "images_per_group": 4,
    "group_size": 32,
    "patch": 16,
    "max_pixels": 150000,
}


def num_sampled_frames(target_canvas: int = 32, images_per_group: int = 4, group_size: int = 32) -> int:
    """The reference formula: groups * group_size."""
    return (int(target_canvas) // int(images_per_group)) * int(group_size)


def find_cv_preinfer() -> str:
    exe = shutil.which("cv-preinfer")
    if not exe:
        raise RuntimeError(
            "cv-preinfer not found. Install the codec-video-prep fork: "
            "scripts/bootstrap.ps1"
        )
    return exe


def run(
    video: Path,
    out_dir: Path,
    *,
    target_canvas: int = DEFAULTS["target_canvas"],
    images_per_group: int = DEFAULTS["images_per_group"],
    group_size: int = DEFAULTS["group_size"],
    patch: int = DEFAULTS["patch"],
    max_pixels: int = DEFAULTS["max_pixels"],
    thread_type: str | None = "frame",
    extra: list[str] | None = None,
) -> Path:
    """Run cv-preinfer and return the output directory."""
    video = Path(video).resolve()
    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    n_frames = num_sampled_frames(target_canvas, images_per_group, group_size)
    cmd = [
        find_cv_preinfer(),
        "--video", str(video),
        "--out_dir", str(out_dir),
        "--num_sampled_frames", str(n_frames),
        "--grouping_mode", "readiness",
        "--group_size", str(group_size),
        "--images_per_group", str(images_per_group),
        "--patch", str(patch),
        "--max_pixels", str(max_pixels),
        "--readiness_sum_threshold", "0",
        "--min_group_frames", "8",
        "--max_group_frames", "64",
        "--avoid_keyframes",
        "--canvas_format", "jpg",
    ]
    if thread_type:
        cmd += ["--thread_type", thread_type]
    if extra:
        cmd += list(extra)

    env = dict(os.environ)
    # keep runs comparable: one decode thread unless asked otherwise
    env.setdefault("CV_READER_FAST_THREAD_COUNT", "1")
    proc = subprocess.run(cmd, env=env, text=True, capture_output=True)
    (out_dir / "cv-preinfer.log").write_text(proc.stdout + proc.stderr, encoding="utf-8")
    if proc.returncode != 0:
        tail = (proc.stdout + proc.stderr).strip().splitlines()[-8:]
        raise RuntimeError("cv-preinfer failed:\n" + "\n".join(tail))
    return out_dir
