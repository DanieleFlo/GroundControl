"""Readers of files that are not code: TOML and JSON by section, other text as a whole (S076)."""

from __future__ import annotations

import json
import posixpath
import re
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from groundcontrol.services.symbol_resolvers import sha256_prefixed

Key = tuple[str, ...]
Spans = dict[Key, tuple[int, int]]

_LANGUAGE_BY_EXT = {".toml": "toml", ".json": "json"}
SECTION_EXTENSIONS = frozenset(_LANGUAGE_BY_EXT)
_BARE_KEY = re.compile(r"[A-Za-z0-9_-]+")
_JSON_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[{}\[\],\n]')
_CLOSING = ("]", "}", '"""', "'''")


def dotted(key: Key) -> str:
    """Write a key as TOML does: `tool.shop`, or `tool."a.b"` when a part is not a plain word."""
    return ".".join(part if _BARE_KEY.fullmatch(part) else json.dumps(part, ensure_ascii=False) for part in key)


def place_of(path: str, symbol: str) -> str:
    """Name what a binding points to: a file, or one section of a TOML or JSON file."""
    path = path.replace("\\", "/")
    has_sections = Path(path).suffix.lower() in SECTION_EXTENSIONS
    return f"{path}#{symbol}" if has_sections and symbol != path else path


def share_place(first: str, second: str) -> bool:
    """Tell whether two places are the same, or one contains the other (S075)."""
    short, long = sorted((first, second), key=len)
    return long == short or long.startswith(f"{short}{'.' if '#' in short else '#'}")


def _entries(value: Any, key: Key = ()) -> Iterator[tuple[Key, Any]]:
    if isinstance(value, dict):
        for name, inner in value.items():
            yield (*key, name), inner
            yield from _entries(inner, (*key, name))


def _mark(spans: Spans, key: Key, start: int, end: int) -> None:
    for size in range(1, len(key) + 1):
        first, last = spans.get(key[:size], (start, end))
        spans[key[:size]] = (min(first, start), max(last, end))


def _statement(lines: list[str], start: int) -> tuple[int, dict[str, Any]]:
    """Return the last line of the TOML statement that begins on a line, and what it says."""
    for end in range(start, len(lines)):
        if end == start or any(mark in lines[end] for mark in _CLOSING):
            try:
                return end, tomllib.loads("\n".join(lines[start : end + 1]))
            except tomllib.TOMLDecodeError:
                continue
    raise ValueError("Unfinished TOML statement")


def _toml_spans(source: str) -> Spans:
    spans: Spans = {}
    lines = source.split("\n")
    table: Key = ()
    index = 0
    while index < len(lines):
        end, found = _statement(lines, index)
        if lines[index].lstrip().startswith("["):
            table = ()
            while isinstance(found, dict) and found:
                name, inner = next(iter(found.items()))
                table = (*table, name)
                found = inner
            _mark(spans, table, index + 1, end + 1)
        else:
            for key, _ in _entries(found, table):
                _mark(spans, key, index + 1, end + 1)
        index = end + 1
    return spans


def _json_spans(source: str) -> Spans:
    spans: Spans = {}
    line = 1
    stack: list[dict[str, Any]] = []
    for match in _JSON_TOKEN.finditer(source):
        token = match[0]
        if token == "\n":
            line += 1
            continue
        if token in "}]":
            stack.pop()
        elif stack and stack[-1]["object"] and stack[-1]["wants_key"] and token.startswith('"'):
            stack[-1].update(key=json.loads(token), wants_key=False)
        key: Key = ()
        for frame in stack:
            if frame["key"] is None:
                break
            key = (*key, frame["key"])
        _mark(spans, key, line, line)
        if token == ",":
            stack[-1]["wants_key"] = True
        elif token in "{[":
            stack.append({"object": token == "{", "wants_key": True, "key": None})
    return spans


def _canonical(value: Any) -> str:
    """Write parsed values so that only their content counts, not their order or their layout."""
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, default=lambda other: f"{type(other).__name__}:{other}"
    )


def _file_symbol(path: str, kind: str, language: str, source: str, **more: Any) -> dict[str, Any]:
    norm = posixpath.normpath(path.replace("\\", "/")).lstrip("/")
    return {
        "name": Path(norm).name,
        "qualified_name": norm,
        "local_name": norm,
        "kind": kind,
        "language": language,
        "lineno": 1,
        "end_lineno": max(1, len(source.splitlines())),
        **more,
    }


class SectionResolver:
    """Resolves a TOML or JSON file as a whole, and each of its sections by dotted key."""

    def discover(self, source: str, rel_path: str) -> list[dict[str, Any]]:
        source = source.removeprefix("\ufeff")
        language = _LANGUAGE_BY_EXT[Path(rel_path).suffix.lower()]
        toml = language == "toml"
        value = tomllib.loads(source) if toml else json.loads(source)
        entries = list(_entries(value))
        spans = (_toml_spans(source) if toml else _json_spans(source)) if entries else {}
        top = [dotted((name,)) for name in value] if isinstance(value, dict) else []
        whole = _file_symbol(rel_path, "config", language, source, value=value, parts=top)
        return [
            whole,
            *(
                {
                    "name": dotted(key),
                    "qualified_name": dotted(key),
                    "local_name": dotted(key),
                    "kind": "section",
                    "language": language,
                    "lineno": spans[key][0],
                    "end_lineno": spans[key][1],
                    "value": inner,
                    "parts": [dotted((*key, name)) for name in inner] if isinstance(inner, dict) else [],
                }
                for key, inner in entries
            ),
        ]

    def fingerprint(self, snippet: str, symbol: dict[str, Any]) -> tuple[str, str, str]:
        text = _canonical(symbol["value"])
        return (
            sha256_prefixed(text, prefix="config-source-v1"),
            sha256_prefixed(text, prefix="config-value-v1"),
            sha256_prefixed(symbol["qualified_name"], prefix="config-key-v1"),
        )


class TextFileResolver:
    """Resolves any other text file as a whole. Indentation counts, because it can have a meaning."""

    def discover(self, source: str, rel_path: str) -> list[dict[str, Any]]:
        return [_file_symbol(rel_path, "file", Path(rel_path).suffix[1:].lower() or "text", source)]

    def fingerprint(self, snippet: str, symbol: dict[str, Any]) -> tuple[str, str, str]:
        text = "\n".join(line.rstrip() for line in snippet.splitlines()).strip("\n")
        return (
            sha256_prefixed(text, prefix="source-v1"),
            sha256_prefixed(text, prefix="text-v1"),
            sha256_prefixed(symbol["qualified_name"], prefix="text-path-v1"),
        )
