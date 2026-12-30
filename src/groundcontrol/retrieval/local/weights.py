"""Where the weights of the local model are, and how they are downloaded (S073)."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

from groundcontrol.config.project import embedding as defaults

LIBRARIES = ("torch", "transformers", "huggingface_hub")
_WEIGHTS = "model.safetensors"
_FILES = ("config.json", "tokenizer.json", "tokenizer_config.json", _WEIGHTS)
_SPARE_BYTES = 500_000_000


def missing_libraries() -> list[str]:
    """Name the optional libraries that are not installed, without importing them."""
    return [name for name in LIBRARIES if importlib.util.find_spec(name) is None]


def _model_folder() -> Path:
    from huggingface_hub.constants import HF_HUB_CACHE

    return Path(HF_HUB_CACHE) / f"models--{defaults.LOCAL_MODEL.replace('/', '--')}"


def weights_folder() -> Path | None:
    """Return the folder of the complete model, or None while a file is missing or incomplete."""
    folder = _model_folder() / "snapshots" / defaults.LOCAL_REVISION
    if not all((folder / name).is_file() for name in _FILES):
        return None
    return folder if (folder / _WEIGHTS).stat().st_size == defaults.LOCAL_WEIGHTS_BYTES else None


def downloaded_percent() -> int:
    """Estimate the progress from the size of the partial files."""
    partial = sum(path.stat().st_size for path in (_model_folder() / "blobs").glob("*.incomplete"))
    return min(99, partial * 100 // defaults.LOCAL_WEIGHTS_BYTES)


def download_weights() -> None:
    """Download the missing files of the fixed revision. An interrupted download continues."""
    from huggingface_hub import snapshot_download

    folder = _model_folder()
    folder.mkdir(parents=True, exist_ok=True)
    needed = defaults.LOCAL_WEIGHTS_BYTES + _SPARE_BYTES
    if shutil.disk_usage(folder).free < needed:
        raise OSError(f"The model needs {needed / 1e9:.1f} GB of free disk space")
    snapshot_download(
        defaults.LOCAL_MODEL, revision=defaults.LOCAL_REVISION, allow_patterns=list(_FILES)
    )
    if weights_folder() is None:
        raise OSError("The downloaded model is not complete")
