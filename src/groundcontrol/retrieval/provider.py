"""What every embedding provider offers to the searches (S009)."""

from __future__ import annotations

import math
from array import array
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from groundcontrol.native.library import cosines


class EmbeddingTask(StrEnum):
    """How a text is going to be compared. Some models read each kind differently."""

    document = "document"
    query = "query"
    similarity = "similarity"


class EmbeddingProvider(Protocol):
    """Protocol for embedding backends (the local model, Google Gemini or test doubles)."""

    private: bool = False  # Texts stay on this computer, so they can be sent without asking.
    inline_limit: int | None = None  # More new texts than this are left to the background.

    @property
    def model_name(self) -> str: ...

    @property
    def dimensions(self) -> int: ...

    def is_available(self) -> tuple[bool, str]: ...

    def embed_texts(
        self, texts: Sequence[str], task: EmbeddingTask = EmbeddingTask.document
    ) -> list[list[float]]: ...

    def start(self, project_root: Path) -> None:
        """Prepare the provider in the background. Most providers have nothing to prepare."""


def l2_normalize(vector: Sequence[float]) -> list[float]:
    """L2-normalize an embedding vector (recommended when using MRL truncated dimensions)."""
    norm = math.sqrt(math.sumprod(vector, vector))
    if norm == 0.0:
        return [0.0 for _ in vector]
    return [float(x) / norm for x in vector]


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if not a or len(a) != len(b):
        return 0.0
    norms = math.sqrt(math.sumprod(a, a) * math.sumprod(b, b))
    return math.sumprod(a, b) / norms if norms else 0.0


def cosine_similarities(wanted: Sequence[float], vectors: Sequence[bytes]) -> list[float]:
    """Compare a vector with many others, stored as 32-bit numbers. Another size gives zero."""
    size = len(wanted) * array("f").itemsize
    if all(len(vector) == size for vector in vectors) and (found := cosines(wanted, vectors)) is not None:
        return found
    return [cosine_similarity(wanted, array("f", vector)) for vector in vectors]
