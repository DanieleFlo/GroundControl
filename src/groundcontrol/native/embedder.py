"""Runs the text part of google/embeddinggemma-2 with the C library (S083)."""

from __future__ import annotations

import ctypes
import json
import weakref
from collections.abc import Callable, Sequence
from pathlib import Path

from groundcontrol.native.library import load

LONGEST_TEXT = 2048  # In tokens, as in model.h.
CARD_TOKENS = 256  # With less work, the processor ends before a graphics card.
_KERNELS = Path(__file__).with_name("embed.cl")
_HIDDEN, _INNER, _HEADS, _VECTOR, _LAYERS = 512, 2048, 4, 768, 24
_LOCAL_DIM, _FULL_DIM, _FULL_EVERY = 256, 512, 6
_LOCAL_THETA, _FULL_THETA = 10_000.0, 1_000_000.0
_HEADER_SIZE = 8  # The bytes that give the length of the JSON header of a safetensors file.


def _shapes(vocabulary: int) -> dict[str, list[int]]:
    """Name every weight with the shape that the C code expects, in its order."""
    shapes = {
        "embed_tokens.weight": [vocabulary, _HIDDEN],
        "embedding_projection.weight": [_VECTOR, _HIDDEN],
        "norm.weight": [_HIDDEN],
        "ple.per_layer_model_projection.weight": [_LAYERS * _HIDDEN, _HIDDEN],
        "ple.per_layer_projection_norm.weight": [_HIDDEN],
    }
    for index in range(_LAYERS):
        full = index % _FULL_EVERY == _FULL_EVERY - 1
        dim, key_heads = (_FULL_DIM, 1) if full else (_LOCAL_DIM, 2)
        layer = {
            "input_layernorm.weight": [_HIDDEN],
            "post_attention_layernorm.weight": [_HIDDEN],
            "pre_feedforward_layernorm.weight": [_HIDDEN],
            "post_feedforward_layernorm.weight": [_HIDDEN],
            "ple_block.post_per_layer_input_norm.weight": [_HIDDEN],
            "self_attn.q_proj.weight": [_HEADS * dim, _HIDDEN],
            "self_attn.k_proj.weight": [key_heads * dim, _HIDDEN],
            "self_attn.v_proj.weight": [key_heads * dim, _HIDDEN],
            "self_attn.o_proj.weight": [_HIDDEN, _HEADS * dim],
            "mlp.gate_proj.weight": [_INNER, _HIDDEN],
            "mlp.up_proj.weight": [_INNER, _HIDDEN],
            "mlp.down_proj.weight": [_HIDDEN, _INNER],
            "ple_block.per_layer_input_gate.weight": [_HIDDEN, _HIDDEN],
            "ple_block.per_layer_projection.weight": [_HIDDEN, _HIDDEN],
            "self_attn.q_norm.weight": [dim],
            "self_attn.k_norm.weight": [dim],
            "layer_scalar": [1],
        }
        shapes |= {f"layers.{index}.{name}": shape for name, shape in layer.items()}
    return {f"language_model.{name}": shape for name, shape in shapes.items()}


def _places(file: Path) -> tuple[list[int], int] | None:
    """Find the first byte of every weight, and the size of the vocabulary. None means another model."""
    with file.open("rb") as stream:
        size = int.from_bytes(stream.read(_HEADER_SIZE), "little")
        header = json.loads(stream.read(size))
    start, end = _HEADER_SIZE + size, file.stat().st_size
    try:
        vocabulary = header["language_model.embed_tokens.weight"]["shape"][0]
        places = []
        for name, shape in _shapes(vocabulary).items():
            first, last = header[name]["data_offsets"]
            numbers = shape[0] * (shape[1] if len(shape) > 1 else 1)
            known = header[name]["dtype"] == "BF16" and header[name]["shape"] == shape
            if not known or first < 0 or last - first != 2 * numbers or start + last > end:
                return None
            places.append(start + first)
    except KeyError:
        return None
    return places, vocabulary


def _frequencies() -> list[float]:
    """Say how fast each pair of numbers turns with the position, for local and then for full layers."""
    kinds = ((_LOCAL_THETA, _LOCAL_DIM), (_FULL_THETA, _FULL_DIM))
    return [theta ** (-pair / dim) for theta, dim in kinds for pair in range(0, dim, 2)]


class CardError(RuntimeError):
    """The graphics card did not do its work, for example because its memory is full."""


class _Engine:
    """One open model, on the processor or on a graphics card. One call at a time."""

    def __init__(self, handle: int, run: Callable[..., int], close: Callable[[int], None]) -> None:
        self._handle = handle
        self._run = run
        # At the end of the program the system frees everything, and a thread may still be working.
        self.close = weakref.finalize(self, close, handle)
        self.close.atexit = False

    def embed(self, texts: Sequence[Sequence[int]]) -> list[list[float]]:
        lengths = [len(tokens) for tokens in texts]
        joined = [token for tokens in texts for token in tokens]
        vectors = (ctypes.c_float * (_VECTOR * len(texts)))()
        problem = self._run(
            self._handle,
            (ctypes.c_uint32 * len(joined))(*joined),
            (ctypes.c_uint32 * len(lengths))(*lengths),
            len(texts),
            vectors,
        )
        if problem == 1:
            raise ValueError(f"A text is empty, has an unknown token or more than {LONGEST_TEXT} tokens.")
        if problem:
            raise CardError("The graphics card failed.")
        return [vectors[first : first + _VECTOR] for first in range(0, len(vectors), _VECTOR)]


class Embedder:
    """Computes vectors on the processor, and larger work on a graphics card if there is a fast one."""

    def __init__(self, processor: _Engine, open_card: Callable[[], _Engine | None]) -> None:
        self._processor = processor
        self._open_card = open_card
        self._card: _Engine | None = None
        self._card_is_open = False

    def embed(self, texts: Sequence[Sequence[int]]) -> list[list[float]]:
        """Return one normalized vector for each list of tokens."""
        if sum(map(len, texts)) >= CARD_TOKENS and (card := self._fast_card()):
            try:
                return card.embed(texts)
            except CardError:
                card.close()
                self._card = None
        return self._processor.embed(texts)

    def _fast_card(self) -> _Engine | None:
        """Open the card at the first large work, because a search alone does not need it."""
        if not self._card_is_open:
            self._card_is_open = True
            self._card = self._open_card()
        return self._card


def open_embedder(file: Path, threads: int, *, card: bool = True, shared_card: bool = False) -> Embedder:
    """Open the weights of the model.

    `shared_card` chooses a card that shares the memory of the processor, which is usually slower than it.
    """
    library = load()
    if library is None:
        raise ValueError("The C library of the local model is missing. `spec native build` says why.")
    found = _places(file)
    if found is None:
        raise ValueError(f"{file} does not contain the expected model.")
    places, vocabulary = found
    frequencies = _frequencies()
    model = (
        str(file),
        (ctypes.c_uint64 * len(places))(*places),
        vocabulary,
        (ctypes.c_float * len(frequencies))(*frequencies),
    )

    def open_card() -> _Engine | None:
        handle = card and library.gc_gpu_open(*model, _KERNELS.read_bytes(), shared_card)
        return _Engine(handle, library.gc_gpu_run, library.gc_gpu_close) if handle else None

    handle = library.gc_embed_open(*model, threads)
    if not handle:
        raise ValueError("The local model needs a processor with AVX2 and FMA, or an ARM one with 64 bits.")
    return Embedder(_Engine(handle, library.gc_embed_run, library.gc_embed_close), open_card)
