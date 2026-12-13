"""Turn the preprocessing artifacts into the inputs llama.cpp expects.

Two conversions, both matching the reference behaviour:

* position sidecars: the vision graph reorders patch tokens into 2x2 blocks before
  RoPE, so the position table must use that order.
* timestamp parts: the reference splits one canvas's tokens by timestamp run and
  puts "<X.X seconds>" between them.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

PATCH = 16
MERGE = 2
# 2x2 patches share one decoder token
TOKENS_PER_BLOCK = MERGE * MERGE


def block_order_index(h: int, w: int) -> np.ndarray:
    """Raster index order after grouping into 2x2 blocks."""
    idx = np.arange(h * w).reshape(h, w)
    return idx.reshape(h // 2, 2, w // 2, 2).transpose(0, 2, 1, 3).reshape(-1)


def load_run(out_dir: Path) -> tuple[np.ndarray, list[str], float, int]:
    """Read positions, canvas names, fps and the grid of one canvas."""
    out_dir = Path(out_dir)
    pos = np.load(out_dir / "src_patch_position.npy")
    meta = json.loads((out_dir / "meta.json").read_text(encoding="utf-8"))
    names = meta["canvas_files"]
    fps = float(meta["fps"])
    per = len(pos) // len(names)
    w_px, h_px = Image.open(out_dir / names[0]).size
    h, w = h_px // PATCH, w_px // PATCH
    if h * w != per:
        raise ValueError(f"grid {h}x{w} does not match {per} positions per canvas")
    return pos, names, fps, per


def export_positions(out_dir: Path) -> int:
    """Write one block-order sidecar per canvas, in llama.cpp layout."""
    out_dir = Path(out_dir)
    pos, names, _fps, per = load_run(out_dir)
    # derive h, w from the canvas size rather than guessing
    w_px, h_px = Image.open(out_dir / names[0]).size
    h, w = h_px // PATCH, w_px // PATCH
    order = block_order_index(h, w)

    written = 0
    for i, name in enumerate(names):
        blk = pos[i * per:(i + 1) * per][order]
        t, ph, pw = blk[:, 0], blk[:, 1], blk[:, 2]
        flat = np.concatenate([t, ph, pw, np.zeros_like(t)]).astype(np.int32)
        target = out_dir / (Path(name).stem + ".pos.bin")
        np.asarray([4, per], dtype=np.int32).tofile(target)
        with open(target, "ab") as f:
            f.write(flat.tobytes())
        written += 1
    return written


def export_parts(out_dir: Path) -> int:
    """Write one text-part file per canvas: "<n_tokens>\\t<timestamp text>"."""
    out_dir = Path(out_dir)
    pos, names, fps, per = load_run(out_dir)
    w_px, h_px = Image.open(out_dir / names[0]).size
    h, w = h_px // PATCH, w_px // PATCH
    order = block_order_index(h, w)
    expected = per // TOKENS_PER_BLOCK

    written = 0
    for i, name in enumerate(names):
        blk = pos[i * per:(i + 1) * per][order]
        t = blk[:, 0]
        runs: list[tuple[int, int]] = []
        start = 0
        for k in range(1, len(t) + 1):
            if k == len(t) or t[k] != t[start]:
                runs.append((int(t[start]), k - start))
                start = k

        lines = []
        total = 0
        for frame, count in runs:
            if frame < 0:
                continue
            if count % TOKENS_PER_BLOCK != 0:
                raise ValueError(f"{name}: run of {count} patches is not a multiple of {TOKENS_PER_BLOCK}")
            n_tok = count // TOKENS_PER_BLOCK
            lines.append(f"{n_tok}\t<{frame / fps:.1f} seconds>")
            total += n_tok
        if total != expected:
            raise ValueError(f"{name}: {total} tokens from runs, expected {expected}")
        (out_dir / (Path(name).stem + ".parts.txt")).write_text("\n".join(lines) + "\n", encoding="utf-8")
        written += 1
    return written


def export_all(out_dir: Path) -> tuple[int, int]:
    """Write both artifact kinds."""
    return export_positions(out_dir), export_parts(out_dir)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(reference: Path, fresh: Path) -> list[str]:
    """Compare two preprocessing runs; returns a list of problems."""
    reference, fresh = Path(reference), Path(fresh)
    problems: list[str] = []

    ref_imgs = sorted(reference.glob("canvas_*.jpg"))
    new_imgs = sorted(fresh.glob("canvas_*.jpg"))
    if len(ref_imgs) != len(new_imgs):
        problems.append(f"canvas count {len(ref_imgs)} vs {len(new_imgs)}")
        return problems
    for a, b in zip(ref_imgs, new_imgs):
        if a.name != b.name:
            problems.append(f"name mismatch {a.name} vs {b.name}")
            break
        if _sha256(a) != _sha256(b):
            problems.append(f"canvas differs: {a.name}")

    a = np.load(reference / "src_patch_position.npy")
    b = np.load(fresh / "src_patch_position.npy")
    if a.shape != b.shape or not np.array_equal(a, b):
        problems.append(f"positions differ: {a.shape} vs {b.shape}")
    return problems
