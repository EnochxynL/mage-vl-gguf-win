"""Command line entry points."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import artifacts, model, preprocess


def cmd_prep(argv: list[str] | None = None) -> int:
    """Run the codec preprocessing (cv-preinfer) on a video."""
    p = argparse.ArgumentParser(prog="magevl-prep", description=cmd_prep.__doc__)
    p.add_argument("--video", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--target-canvas", type=int, default=preprocess.DEFAULTS["target_canvas"])
    p.add_argument("--images-per-group", type=int, default=preprocess.DEFAULTS["images_per_group"])
    p.add_argument("--group-size", type=int, default=preprocess.DEFAULTS["group_size"])
    p.add_argument("--patch", type=int, default=preprocess.DEFAULTS["patch"])
    p.add_argument("--max-pixels", type=int, default=preprocess.DEFAULTS["max_pixels"])
    p.add_argument("--thread-type", default="frame",
                   help="frame or slice; frame is the reproducible choice")
    args = p.parse_args(argv)

    out = preprocess.run(
        Path(args.video), Path(args.out),
        target_canvas=args.target_canvas,
        images_per_group=args.images_per_group,
        group_size=args.group_size,
        patch=args.patch,
        max_pixels=args.max_pixels,
        thread_type=args.thread_type,
    )
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    print(f"canvases={len(meta['canvas_files'])} out={out}")
    return 0


def cmd_export(argv: list[str] | None = None) -> int:
    """Write the llama.cpp position and text-part files."""
    p = argparse.ArgumentParser(prog="magevl-export", description=cmd_export.__doc__)
    p.add_argument("--dir", required=True, help="output of magevl-prep")
    args = p.parse_args(argv)
    positions, parts = artifacts.export_all(Path(args.dir))
    print(f"positions={positions} parts={parts}")
    return 0


def cmd_verify(argv: list[str] | None = None) -> int:
    """Compare two preprocessing runs."""
    p = argparse.ArgumentParser(prog="magevl-verify", description=cmd_verify.__doc__)
    p.add_argument("--reference", required=True)
    p.add_argument("--fresh", required=True)
    args = p.parse_args(argv)
    problems = artifacts.verify(Path(args.reference), Path(args.fresh))
    if problems:
        for line in problems[:20]:
            print(line)
        return 1
    print("identical")
    return 0


def cmd_model(argv: list[str] | None = None) -> int:
    """Print (and fetch if needed) the model code directory."""
    p = argparse.ArgumentParser(prog="magevl-model", description=cmd_model.__doc__)
    p.add_argument("--dir", default=None)
    args = p.parse_args(argv)
    print(model.ensure_model_code(Path(args.dir) if args.dir else None))
    return 0
