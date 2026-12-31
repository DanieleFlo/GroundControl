"""Vectors of short texts, kept by content so that each text is embedded once (S009)."""

from __future__ import annotations

import hashlib
import sqlite3
from array import array
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

from groundcontrol.retrieval.provider import EmbeddingProvider, EmbeddingTask, cosine_similarities

IN_BACKGROUND = "Many texts have changed. Their vectors are being updated in the background."


class TextVectors:
    """Ranks a list of texts by meaning and remembers their vectors in a local file."""

    def __init__(
        self,
        path: Path,
        provider: EmbeddingProvider,
        project_root: Path,
        *,
        alike: bool = False,
    ) -> None:
        """Compare questions with texts or, when `alike`, texts of the same kind with each other."""
        self.path = path
        self.provider = provider
        self.project_root = project_root
        self._stored = EmbeddingTask.similarity if alike else EmbeddingTask.document
        self._asked = EmbeddingTask.similarity if alike else EmbeddingTask.query

    def _key(self, text: str) -> str:
        source = f"{self.provider.model_name}/{self.provider.dimensions}/{text}"
        return hashlib.sha256(source.encode()).hexdigest()

    def _open(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=30)
        db.execute("CREATE TABLE IF NOT EXISTS text_vectors(key TEXT PRIMARY KEY, vector BLOB)")
        return db

    def _current(self, texts: Sequence[str]) -> list[bytes | None]:
        """Return the vector of each text, or None for new texts that are left to the background."""
        keys = [self._key(text) for text in texts]
        with closing(self._open()) as db:
            known = dict(db.execute("SELECT key, vector FROM text_vectors"))
            missing = {key: text for key, text in zip(keys, texts, strict=True) if key not in known}
            limit = self.provider.inline_limit
            if limit is not None and len(missing) > limit:
                self.provider.start(self.project_root)
                return [known.get(key) for key in keys]
            vectors = self.provider.embed_texts(list(missing.values()), self._stored)
            new = {key: array("f", vector).tobytes() for key, vector in zip(missing, vectors, strict=True)}
            with db:
                db.executemany("INSERT OR REPLACE INTO text_vectors VALUES (?, ?)", new.items())
        known |= new
        return [known[key] for key in keys]

    def rank(self, query: str, texts: Sequence[str], *, limit: int) -> tuple[list[int], str]:
        """Return the positions of the texts, the closest in meaning first, and why some are missing."""
        available, reason = self.provider.is_available()
        if not available:
            raise ValueError(reason)
        vectors = self._current(texts)
        wanted = self.provider.embed_texts([query], self._asked)[0]
        positions = [position for position, vector in enumerate(vectors) if vector is not None]
        found = cosine_similarities(wanted, [vectors[position] for position in positions])
        scores = {position: score for position, score in zip(positions, found, strict=True) if score > 0}
        ranked = sorted(scores, key=lambda position: -scores[position])
        return ranked[:limit], IN_BACKGROUND if None in vectors else ""

    def update(self, texts: Sequence[str]) -> None:
        """Embed the new texts and forget the vectors of texts that no longer exist."""
        self._current(texts)
        kept = {self._key(text) for text in texts}
        with closing(self._open()) as db, db:
            stale = [(key,) for (key,) in db.execute("SELECT key FROM text_vectors") if key not in kept]
            db.executemany("DELETE FROM text_vectors WHERE key = ?", stale)
