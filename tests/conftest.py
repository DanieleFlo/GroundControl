"""Keep every test away from the real embedding model, its download and its process."""

from __future__ import annotations

import asyncio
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
def patient_user(monkeypatch):
    """Let a simulated user wait for a busy computer. A test that finds its text at once is not slower."""
    from nicegui.testing import User

    see, not_see, open_page = User.should_see, User.should_not_see, User.open

    async def open_built(self, *args, built=True, **options):
        """Open a page and, unless a test is about loading, wait until its content replaces the skeleton."""
        client = await open_page(self, *args, **options)
        for _ in range(1500 if built else 0):
            if not any(element.props.get("aria-busy") == "true" for element in client.elements.values()):
                break
            await asyncio.sleep(0.01)
        return client

    async def should_see(self, *args, retries=0, **filters):
        try:
            await see(self, *args, retries=max(retries, 150), **filters)
        except AssertionError as error:
            raise AssertionError(f"{error}\nNotifications: {self.notify.messages}") from None

    async def should_not_see(self, *args, retries=0, **filters):
        await not_see(self, *args, retries=max(retries, 300), **filters)

    monkeypatch.setattr(User, "open", open_built)
    monkeypatch.setattr(User, "should_see", should_see)
    monkeypatch.setattr(User, "should_not_see", should_not_see)


@pytest.fixture(autouse=True)
def own_activity(monkeypatch, tmp_path_factory):
    """Keep the commands of tests about this repository out of its Live Activity."""
    from groundcontrol.storage.activity import ActivityStore

    repository, create = Path(__file__).resolve().parent.parent, ActivityStore.__init__

    def create_store(self, root: Path) -> None:
        create(self, tmp_path_factory.mktemp("activity") if Path(root).resolve() == repository else root)

    monkeypatch.setattr(ActivityStore, "__init__", create_store)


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
