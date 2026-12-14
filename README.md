# mage-vl-gguf-win

Run Mage-VL's codec-native preprocessing on Windows and export what llama.cpp
needs: packed canvases, 2x2 block-order position sidecars, and the timestamp text
parts for `mtmd_bitmap_set_text_parts()`.

This is the delivery repository. The experiments, instrumented comparisons and
root-cause notes live in the companion `magevl-codec-preprocess` repository.

## What it wraps

| Piece | Source | Role |
|---|---|---|
| preprocessing | `codec-video-prep` fork, `windows` branch | reads the bitstream, selects blocks, packs canvases |
| model code | `microsoft/Mage-VL` on Hugging Face | processor code, fetched on first use (no weights) |
| conversions | this package | block-order positions and timestamp parts |

The processor and modelling code are not a Python package: they ship inside the
Hugging Face repository and are loaded with `trust_remote_code`. They are fetched
on demand into `models/Mage-VL` (override with `MAGEVL_MODEL_DIR`), code and
tokenizer files only.

## Bootstrap

`codec-video-prep` compiles a native extension against a locally built FFmpeg, so
the fork has to be built before it is installed. This is the same ordering the
upstream manylinux build uses (`build_pixel_ffmpeg.sh`, then the wheel); it is not
Windows specific, end users of the published wheel never see it because the wheel
is prebuilt.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1
```

The script clones the fork into `.vendor/`, builds the patched FFmpeg (about ten
minutes), then runs `uv sync`. `pyproject.toml` keeps the git URL on the
dependency and points `[tool.uv.sources]` at that checkout, so resolution uses
the tree where FFmpeg exists.

One extra step runs after the install: `scripts/fix_runtime_dlls.py` copies the
FFmpeg and mingw runtime DLLs next to the extension. An editable install leaves
them in the build tree, and Windows only resolves them from the extension
directory.

## Verified

Run on a 60 second clip, `target_canvas=32`, `thread_type=frame`:

| Step | Result |
|---|---|
| `magevl-prep` | 36 canvases |
| `magevl-export` | 36 position sidecars, 36 text-part files |
| `magevl-verify` against an independent run | identical |
| llama.cpp with those artifacts | coherent description of the clip |

Model code was fetched on demand: 56 files, no weights, `MageVLProcessor` loaded
from that directory with `trust_remote_code`.

## Use

```powershell
# 1) preprocessing: canvases + positions + meta
uv run magevl-prep --video clip.mp4 --out out

# 2) llama.cpp inputs: block-order .pos.bin and .parts.txt next to each canvas
uv run magevl-export --dir out

# optional: check a rerun against a reference
uv run magevl-verify --reference ref_out --fresh out

# optional: fetch the model code without running anything
uv run magevl-model
```

Defaults follow the reference pipeline: `target_canvas=32`,
`images_per_group=4`, `group_size=32`, so `num_sampled_frames=256`.

## Thread type matters

Use `--thread-type frame` (the default here). The two thread modes do not agree:
the published 0.2.5 reader decodes some frames differently in slice mode, while a
build from current sources does not. Frame mode is the reproducible choice and is
byte-identical to the published package. Details:
`magevl-codec-preprocess/docs/final-root-cause.md`.

## Feeding llama.cpp

```powershell
llama-mtmd-positions.exe -m Mage-VL-Q4_K_M.gguf --mmproj mmproj-Mage-VL-BF16.gguf `
  --image "$(Get-ChildItem out/canvas_*.jpg | % FullName) -join ','" `
  --image-positions "$(Get-ChildItem out/canvas_*.pos.bin | % FullName) -join ','" `
  --image-parts "$(Get-ChildItem out/canvas_*.parts.txt | % FullName) -join ','" `
  --chat-template --temp 0 -p "Summarize this video."
```

(adjust the list syntax to your shell)

## Known upstream issue

Tracked as [microsoft/Mage#38](https://github.com/microsoft/Mage/issues/38).

`microsoft/Mage-VL` derives the number of images from the count of `<|vision_start|>`
markers. Codec prompts emit one such marker per timestamp run, so a 36-canvas prompt
carries 229 markers and `generate(num_beams=2)` fails with `split_with_sizes` in
`_expand_inputs_for_generation`.

This package is not affected: it only uses the processor, never the model, and never
calls `generate`. If you run the official model next to it, keep the decoder greedy or
patch the modelling code.

## Licensing

This package is MIT. It downloads `microsoft/Mage-VL` (Apache-2.0 model,
MIT code) and depends on the `codec-video-prep` fork, whose FFmpeg patches
remain LGPL. Nothing here redistributes FFmpeg binaries or model weights.
