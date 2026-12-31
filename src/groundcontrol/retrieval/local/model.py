"""The text part of the local model: tokens by the tokenizers library, vectors in C (S073, S083)."""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from pathlib import Path

from groundcontrol.native.embedder import LONGEST_TEXT, open_embedder

Encoder = Callable[[Sequence[str]], list[list[float]]]


def load_encoder(folder: Path) -> Encoder:
    """Load the model from local files only and return the function that embeds a batch of texts."""
    from tokenizers import Tokenizer

    threads = max(1, (os.cpu_count() or 2) // 2)  # Leave room for the user's work.
    embedder = open_embedder(folder / "model.safetensors", threads)
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.no_padding()
    tokenizer.enable_truncation(LONGEST_TEXT)

    def encode(texts: Sequence[str]) -> list[list[float]]:
        return embedder.embed([text.ids for text in tokenizer.encode_batch(list(texts))])

    return encode
