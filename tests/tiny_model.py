"""A small file with the shape of google/embeddinggemma-2 and vectors that PyTorch computed from it (S083).

All weights share the same pseudorandom numbers, so the file needs 13 MB and no download.
"""

from __future__ import annotations

import json
import random
import struct
from pathlib import Path

from groundcontrol.native.embedder import _shapes

VOCABULARY = 64
_PERIOD = 4099  # A prime number, so that the rows of a weight are different.
_LONG = 300  # Tokens. More than two texts of this length do not fit in one group.

TEXTS = [
    [2, 5, 1],
    [7],
    [index * 7 % VOCABULARY for index in range(_LONG)],
    [index * 11 % VOCABULARY for index in range(_LONG)],
    [index * index % VOCABULARY for index in range(700)],
]


def weights() -> tuple[dict[str, dict], bytes]:
    """Return the header of the file and its numbers, in bfloat16."""
    source = random.Random(83)
    period = b"".join(struct.pack("<f", source.uniform(-0.05, 0.05))[2:] for _ in range(_PERIOD))
    header, longest = {}, 0
    for index, (name, shape) in enumerate(_shapes(VOCABULARY).items()):
        numbers = shape[0] * (shape[1] if len(shape) > 1 else 1)
        first = 2 * (index * 37 % _PERIOD)
        header[name] = {"dtype": "BF16", "shape": shape, "data_offsets": [first, first + 2 * numbers]}
        longest = max(longest, first + 2 * numbers)
    return header, (period * (longest // len(period) + 1))[:longest]


def write(file: Path, **changed: dict) -> Path:
    """Write the model. `changed` replaces entries of the header, to make a file that does not fit."""
    header, numbers = weights()
    text = json.dumps(header | changed).encode()
    file.write_bytes(len(text).to_bytes(8, "little") + text + numbers)
    return file
