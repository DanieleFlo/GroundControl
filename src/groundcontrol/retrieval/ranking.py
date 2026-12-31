"""Ranks short texts by their words, and joins several rankings into one (S009)."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Hashable, Iterable, Sequence
from contextlib import closing

_RRF_K = 60


def rank_by_words(query: str, texts: Sequence[str]) -> list[int]:
    """Return the positions of the texts that share words with the query, the best BM25 match first."""
    terms = sorted(set(re.findall(r"\w+", query.lower())))
    if not terms or not texts:
        return []
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE texts USING fts5(body, tokenize='porter unicode61')")
        db.executemany("INSERT INTO texts(rowid, body) VALUES (?, ?)", enumerate(texts))
        pattern = " OR ".join(f'"{term}"' for term in terms)
        found = db.execute("SELECT rowid FROM texts WHERE texts MATCH ? ORDER BY rank, rowid", (pattern,))
        return [position for (position,) in found]


def join_rankings[T: Hashable](rankings: Iterable[Sequence[T]]) -> list[T]:
    """Join rankings with Reciprocal Rank Fusion. Equal scores keep the order of the first ranking."""
    scores: dict[T, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0) + 1 / (_RRF_K + rank)
    return sorted(scores, key=lambda item: -scores[item])
