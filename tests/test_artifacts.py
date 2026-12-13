"""Unit checks that need no video data."""

from __future__ import annotations

import json

import numpy as np
import pytest

from mage_vl_gguf_win import artifacts, preprocess


def test_num_sampled_frames_matches_reference_formula():
    # (32 / 4) * 32
    assert preprocess.num_sampled_frames(32, 4, 32) == 256


def test_block_order_is_a_permutation_within_blocks():
    order = artifacts.block_order_index(18, 32)
    assert sorted(order.tolist()) == list(range(18 * 32))
    # the first 2x2 block maps to its four raster neighbours
    assert order[:4].tolist() == [0, 1, 32, 33]


def _write_fake_run(tmp_path, h=2, w=4, n_canvas=1, fps=25.0):
    """One canvas, two timestamps, 2x2 blocks so h and w are even."""
    per = h * w
    names = []
    rows = []
    for c in range(n_canvas):
        for y in range(h):
            for x in range(w):
                # left half frame 10, right half frame 20
                t = 10 if x < w // 2 else 20
                rows.append((t, y * 2, x * 2))
        name = f"canvas_{c:03d}.jpg"
        names.append(name)
        from PIL import Image
        Image.new("RGB", (w * artifacts.PATCH, h * artifacts.PATCH)).save(tmp_path / name)
    np.save(tmp_path / "src_patch_position.npy", np.asarray(rows, dtype=np.int32))
    (tmp_path / "meta.json").write_text(
        json.dumps({"canvas_files": names, "fps": fps}), encoding="utf-8"
    )
    return per


def test_export_writes_parts_matching_run_lengths(tmp_path):
    per = _write_fake_run(tmp_path)
    positions, parts = artifacts.export_all(tmp_path)
    assert (positions, parts) == (1, 1)

    lines = (tmp_path / "canvas_000.parts.txt").read_text(encoding="utf-8").strip().splitlines()
    # h=2, w=4 gives two 2x2 blocks, so each timestamp run is one token
    assert lines == ["1\t<0.4 seconds>", "1\t<0.8 seconds>"]

    blob = np.fromfile(tmp_path / "canvas_000.pos.bin", dtype=np.int32)
    assert blob[0] == 4 and blob[1] == per
    assert blob.size == 2 + 4 * per


def test_export_rejects_partial_block(tmp_path):
    # w = 2 gives one block per row region; make a run of 4 patches then a run of
    # 2, which cannot be split into 2x2 tokens
    per = _write_fake_run(tmp_path, h=2, w=2)
    pos = np.load(tmp_path / "src_patch_position.npy")
    pos[:, 0] = [10, 10, 10, 20]  # 3 + 1 patches
    np.save(tmp_path / "src_patch_position.npy", pos)
    with pytest.raises(ValueError):
        artifacts.export_parts(tmp_path)
