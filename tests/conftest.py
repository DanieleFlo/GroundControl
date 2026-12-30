"""Keep every test away from the real embedding model, its download and its process."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

# Commands that a test runs as separate programs read these before they look for the model.
_EMPTY = Path(tempfile.gettempdir()) / "groundcontrol-tests"
os.environ["HF_HUB_CACHE"] = str(_EMPTY / "models")
os.environ["XDG_CACHE_HOME"] = str(_EMPTY / "state")
os.environ["HF_HUB_OFFLINE"] = "1"


@pytest.fixture(autouse=True)
def started_processes(monkeypatch, tmp_path_factory):
    """Record the starts of the embedding process instead of performing them."""
    from groundcontrol.retrieval.local import process, weights

    folder = tmp_path_factory.mktemp("embedding-process")
    starts: list[list[str]] = []
    monkeypatch.setattr(process, "_spawn", starts.append)
    monkeypatch.setattr(process, "_START_SECONDS", 0)  # Nothing starts, so there is nothing to wait for.
    monkeypatch.setattr(process, "state_folder", lambda: folder)
    monkeypatch.setattr(weights, "_model_folder", lambda: folder / "model")
    return starts
