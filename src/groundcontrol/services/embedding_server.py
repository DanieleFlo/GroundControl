"""The one local process of a user that prepares and holds the embedding model (S073)."""

from __future__ import annotations

import json
import logging
import queue
import secrets
import sys
import threading
import time
from collections.abc import Sequence
from multiprocessing import AuthenticationError
from multiprocessing.connection import Connection, Listener
from pathlib import Path
from typing import Any

from groundcontrol.native import library
from groundcontrol.retrieval.local import process, weights
from groundcontrol.retrieval.local.model import Encoder, load_encoder
from groundcontrol.retrieval.local.provider import LocalEmbeddingProvider
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.native_build import build_native_library
from groundcontrol.storage.repository import SpecRepository

IDLE_SECONDS = 15 * 60
_LOCK_SECONDS = 1  # A client may hold the lock for a moment to test it.
_BATCH = 16
_WARM_UP = {"op": "embed", "texts": ["warm up"], "wait": True}
_log = logging.getLogger(__name__)


class EmbeddingServer:
    """Answers local requests for vectors and keeps the vectors of projects up to date."""

    def __init__(self, *, idle_seconds: float = IDLE_SECONDS) -> None:
        self.idle_seconds = idle_seconds
        self._projects: queue.Queue[str] = queue.Queue()
        self._waiting: set[str] = set()
        self._model_lock = threading.Lock()
        self._encoder: Encoder | None = None
        self._last_use = time.monotonic()

    def encode(self, texts: Sequence[str], root: Path | None = None) -> list[list[float]]:
        """Embed texts in small batches, so that a search does not wait for a whole index.

        The texts of a project are not worth the work once its folder `root` is gone.
        """
        order = sorted(range(len(texts)), key=lambda position: len(texts[position]))
        vectors: list[list[float]] = [[]] * len(texts)
        for first in range(0, len(order), _BATCH):
            if root is not None and not root.is_dir():
                raise FileNotFoundError(f"The project {root} was removed.")
            positions = order[first : first + _BATCH]
            with self._model_lock:
                batch = self._loaded()([texts[position] for position in positions])
            self._last_use = time.monotonic()
            for position, vector in zip(positions, batch, strict=True):
                vectors[position] = vector
            time.sleep(0.005)  # Let a waiting search take the model.
        return vectors

    def _loaded(self) -> Encoder:
        if self._encoder is None:
            folder = weights.weights_folder()
            if folder is None:
                raise ValueError("The local model is still being downloaded.")
            self._encoder = load_encoder(folder)
        return self._encoder

    def add_project(self, root: str) -> None:
        """Plan one update of a project, however many times it is asked for."""
        if root not in self._waiting:
            self._waiting.add(root)
            self._projects.put(root)

    def answer(self, message: dict[str, Any]) -> dict[str, Any]:
        """Handle one request."""
        if message["op"] == "index":
            self.add_project(message["project"])
            return {}
        if self._encoder is None and not message["wait"]:
            threading.Thread(target=self.answer, args=(_WARM_UP,), daemon=True).start()
            return {"error": process.STARTING}
        try:
            return {"vectors": self.encode(message["texts"])}
        except Exception as exc:
            _log.exception("Texts not embedded")
            return {"error": str(exc)}

    def _talk(self, link: Connection) -> None:
        with link:
            try:
                link.send_bytes(json.dumps(self.answer(json.loads(link.recv_bytes()))).encode())
            except (OSError, EOFError):
                _log.warning("A client left before its answer")

    def _listen(self, listener: Listener) -> None:
        while True:
            try:
                link = listener.accept()
            except (AuthenticationError, EOFError, ConnectionError):
                continue
            except OSError:  # The listener is closed.
                return
            threading.Thread(target=self._talk, args=(link,), daemon=True).start()

    def index_project(self, root: str) -> None:
        """Update every vector of one project, while its folder exists."""
        folder = Path(root)
        if not folder.is_dir():
            return
        config = SpecRepository(folder).load_config().embedding
        provider = LocalEmbeddingProvider(config, lambda texts: self.encode(texts, folder))
        GroundControlEngine(root, embedding_provider=provider).update_vectors()

    def _work(self) -> None:
        """Update the projects that ask for it, until nobody has used the process for a while."""
        while (left := self._last_use + self.idle_seconds - time.monotonic()) > 0:
            try:
                root = self._projects.get(timeout=left)
            except queue.Empty:
                continue
            self._waiting.discard(root)
            try:
                self.index_project(root)
            except Exception:
                _log.exception("Vectors of %s not updated", root)

    def run(self, projects: Sequence[str] = ()) -> None:
        """Serve until idle. Return at once if another process already does it."""
        from filelock import FileLock, Timeout

        folder = process.state_folder()
        folder.mkdir(parents=True, exist_ok=True)
        try:
            lock = FileLock(folder / "server.lock").acquire(timeout=_LOCK_SECONDS)
        except Timeout:
            for project in projects:
                process.request({"op": "index", "project": project})
            return
        key = secrets.token_bytes(32)
        with lock, Listener(("127.0.0.1", 0), authkey=key) as listener:
            target = {"port": listener.address[1], "key": key.hex()}
            process.address_file().unlink(missing_ok=True)
            process.address_file().touch(mode=0o600)  # Only this user may read the key.
            process.address_file().write_text(json.dumps(target), encoding="utf-8")
            threading.Thread(target=self._listen, args=(listener,), daemon=True).start()
            process.failure_file().unlink(missing_ok=True)
            try:
                if not library.library_file().is_file():
                    build_native_library()  # First, because without it the download is useless.
                if weights.weights_folder() is None:
                    weights.download_weights()
            except Exception as exc:
                _log.exception("Model not prepared")
                reason = (str(exc) or repr(exc)).splitlines()[0].rstrip(".") + "."
                process.failure_file().write_text(reason, encoding="utf-8")
                return
            self._last_use = time.monotonic()
            for project in projects:
                self.add_project(project)
            self._work()


def main() -> None:
    """Run the process for the projects named on the command line."""
    logging.basicConfig(level=logging.INFO)
    EmbeddingServer().run(sys.argv[1:])


if __name__ == "__main__":  # pragma: no cover
    main()
