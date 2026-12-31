"""Embedding provider that asks the local process for its vectors (S073)."""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from pathlib import Path

from groundcontrol.config.project import embedding as defaults
from groundcontrol.ir.models import EmbeddingConfig
from groundcontrol.native import library
from groundcontrol.retrieval.local import process, weights
from groundcontrol.retrieval.local.model import Encoder
from groundcontrol.retrieval.provider import EmbeddingProvider, EmbeddingTask, l2_normalize

_INLINE_TEXTS = 16  # About three seconds without a GPU.
_PREFIXES = {
    EmbeddingTask.document: "title: none | text: ",
    EmbeddingTask.query: "task: search result | query: ",
    EmbeddingTask.similarity: "task: sentence similarity | query: ",
}


def _ask_process(texts: Sequence[str], *, wait: bool) -> list[list[float]]:
    message = {"op": "embed", "texts": list(texts), "wait": wait}
    answer = process.request_started(message, wait=wait)
    if "vectors" not in answer:
        raise ValueError(answer["error"])
    return answer["vectors"]


class LocalEmbeddingProvider(EmbeddingProvider):
    """Embeds texts on this computer. Without its own encoder it uses the shared local process.

    With `wait=False`, a page never waits for the model to load or for new texts to be embedded.
    """

    private = True

    def __init__(
        self, config: EmbeddingConfig, encoder: Encoder | None = None, *, wait: bool = True
    ) -> None:
        self.config = config
        self.inline_limit = None if encoder else _INLINE_TEXTS * wait
        self._encode = encoder or partial(_ask_process, wait=wait)

    @property
    def model_name(self) -> str:
        return defaults.LOCAL_MODEL

    @property
    def dimensions(self) -> int:
        return self.config.output_dimensionality

    def _problem(self) -> str:
        """Say why the settings or the installation exclude the local model."""
        if not self.config.enabled:
            return "Semantic embeddings are disabled in `.spec/config.json`."
        if self.config.model != defaults.LOCAL_MODEL:
            return f"The local provider works only with `{defaults.LOCAL_MODEL}`."
        if self.dimensions not in defaults.LOCAL_DIMENSIONS:
            sizes = ", ".join(map(str, defaults.LOCAL_DIMENSIONS))
            return f"The local model supports these vector sizes: {sizes}."
        if weights.missing_libraries():
            return "The local model needs optional libraries (install `groundcontrol[local]`)."
        if library.is_switched_off():
            return f"The local model needs the C library, which `{library.SWITCH}=0` switches off."
        return ""

    def is_available(self) -> tuple[bool, str]:
        if problem := self._problem():
            return False, problem
        downloaded, built = weights.weights_folder() is not None, library.library_file().is_file()
        if downloaded and built:
            return True, "Ready"
        if process.is_running():
            if downloaded:
                return False, "The local model is being compiled."
            return False, f"The local model is being downloaded ({weights.downloaded_percent()}%)."
        try:
            reason = process.failure_file().read_text(encoding="utf-8")
        except OSError:
            return False, "The local model will be prepared at the next start of the dashboard."
        return False, f"The local model could not be prepared: {reason} The next start tries again."

    def start(self, project_root: Path) -> None:
        """Prepare what is missing and update the vectors in the background."""
        if not self._problem():
            process.start(project_root)

    def embed_texts(
        self, texts: Sequence[str], task: EmbeddingTask = EmbeddingTask.document
    ) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._encode([_PREFIXES[task] + text for text in texts])
        return [l2_normalize(vector[: self.dimensions]) for vector in vectors]
