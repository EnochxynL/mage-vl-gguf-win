"""Locate the Mage-VL model code.

The processor and modelling code ship inside the Hugging Face repository, not in a
wheel, so it is fetched on first use and cached locally. Weights are never
downloaded here: preprocessing only needs code and tokenizer files.
"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ID = "microsoft/Mage-VL"

# code and tokenizer only, no safetensors
CODE_PATTERNS = [
    "*.py",
    "*.json",
    "*.jinja",
    "*.txt",
    "*.model",
    "*.yaml",
]
IGNORE_PATTERNS = ["*.safetensors", "*.bin", "*.pt", "*.pth"]


def model_root() -> Path:
    """Directory holding the model code."""
    return Path(os.environ.get("MAGEVL_MODEL_DIR", Path.cwd() / "models" / "Mage-VL"))


def ensure_model_code(root: Path | None = None, *, offline: bool | None = None) -> Path:
    """Return a directory with the model code, downloading it if needed."""
    root = Path(root) if root else model_root()
    if (root / "processing_mage_vl.py").is_file():
        return root

    from huggingface_hub import snapshot_download

    if offline is None:
        offline = os.environ.get("HF_HUB_OFFLINE", "0") not in ("", "0", "False", "false")

    root.mkdir(parents=True, exist_ok=True)
    snapshot_download(
        repo_id=REPO_ID,
        local_dir=str(root),
        allow_patterns=CODE_PATTERNS,
        ignore_patterns=IGNORE_PATTERNS,
        local_files_only=bool(offline),
    )
    if not (root / "processing_mage_vl.py").is_file():
        raise RuntimeError(f"{root} does not contain the Mage-VL processor code")
    return root


def load_processor(root: Path | None = None):
    """Build the official processor with trust_remote_code."""
    from transformers import AutoProcessor

    path = ensure_model_code(root)
    return AutoProcessor.from_pretrained(str(path), trust_remote_code=True)
