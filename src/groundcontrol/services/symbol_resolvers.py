"""Pluggable non-Python static symbol resolvers (C/C++/CUDA/Metal and web frontend assets)."""

from __future__ import annotations

import bisect
import hashlib
import posixpath
import re
from pathlib import Path
from typing import Any, Protocol

_C_KEYWORDS = frozenset(
    {
        "if",
        "else",
        "for",
        "while",
        "switch",
        "catch",
        "return",
        "sizeof",
        "alignof",
        "decltype",
        "static_assert",
        "typedef",
        "using",
    }
)

# Attributes take parentheses, as a function does, but stand before its name.
_C_ATTRIBUTES = frozenset({"__declspec", "__attribute__", "__attribute", "alignas", "_Alignas"})

_C_LANGUAGE_BY_EXT: dict[str, str] = {
    ".c": "c",
    ".h": "c",
    ".cc": "cpp",
    ".cpp": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".hh": "cpp",
    ".hxx": "cpp",
    ".cu": "cuda",
    ".cuh": "cuda",
    ".m": "objc",
    ".mm": "objc",
}

C_FAMILY_EXTENSIONS: frozenset[str] = frozenset(_C_LANGUAGE_BY_EXT)

_WEB_LANGUAGE_BY_EXT: dict[str, str] = {
    ".js": "javascript",
    ".css": "css",
    ".html": "html",
}

WEB_ASSET_EXTENSIONS: frozenset[str] = frozenset(_WEB_LANGUAGE_BY_EXT)

_TYPE_DECL_RE = re.compile(
    r"\b(struct|class|union|enum)\b(?:\s+(?:class|struct)\b)?(?:\s+([A-Za-z_]\w*))?"
)
_NAMESPACE_RE = re.compile(r"^(?:inline\s+)?namespace(?:\s+([A-Za-z_][\w:]*))?$")
_FUNC_NAME_RE = re.compile(r"([A-Za-z_~][\w:]*)\s*$")
_ACCESS_LABEL_RE = re.compile(r"(?:public|private|protected)\s*:\s*")


def sha256_prefixed(text: str, *, prefix: str) -> str:
    return hashlib.sha256(f"{prefix}\0{text}".encode()).hexdigest()


class SymbolResolver(Protocol):
    """Protocol for language-specific static symbol discovery and fingerprinting."""

    def discover(self, source: str, rel_path: str) -> list[dict[str, Any]]: ...

    def fingerprint(self, snippet: str, symbol: dict[str, Any]) -> tuple[str, str, str]: ...


def _mask_c_source(source: str, *, mask_strings: bool) -> str:
    """Blank out comments (and optionally string/char literals) while preserving line numbers."""
    out: list[str] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            while i < n and source[i] != "\n":
                out.append(" ")
                i += 1
        elif ch == "/" and nxt == "*":
            out.extend((" ", " "))
            i += 2
            while i < n and not (source[i] == "*" and i + 1 < n and source[i + 1] == "/"):
                out.append("\n" if source[i] == "\n" else " ")
                i += 1
            if i + 1 < n:
                out.extend((" ", " "))
                i += 2
        elif ch in ('"', "'"):
            quote = ch
            out.append(" " if mask_strings else ch)
            i += 1
            while i < n:
                cur = source[i]
                if cur == "\\" and i + 1 < n:
                    out.extend((" ", " ") if mask_strings else (cur, source[i + 1]))
                    i += 2
                    continue
                out.append(("\n" if cur == "\n" else " ") if mask_strings else cur)
                i += 1
                if cur == quote:
                    break
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _strip_preprocessor(masked: str) -> str:
    """Replace `#...` preprocessor directive lines with spaces while keeping line breaks."""
    lines = masked.splitlines(keepends=True)
    result: list[str] = []
    continuing = False
    for line in lines:
        stripped = line.lstrip()
        if continuing or stripped.startswith("#"):
            ending = "\n" if line.endswith("\n") else ""
            result.append(" " * (len(line) - len(ending)) + ending)
            continuing = line.rstrip().endswith("\\")
        else:
            result.append(line)
    return "".join(result)


def _matching_close(text: str, open_idx: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    for idx in range(open_idx, len(text)):
        if text[idx] == open_ch:
            depth += 1
        elif text[idx] == close_ch:
            depth -= 1
            if depth == 0:
                return idx
    return -1


def _line_number(line_starts: list[int], offset: int) -> int:
    return bisect.bisect_right(line_starts, offset)


def _extract_callable_name(header: str) -> str | None:
    """Extract the identifier before the parameter list `(...)` of a C/C++ function header."""
    idx = 0
    raw_name: str | None = None
    n = len(header)
    while idx < n:
        if header[idx] == "(":
            close_idx = _matching_close(header, idx, "(", ")")
            if close_idx == -1:
                return None
            before = header[:idx].rstrip()
            match = _FUNC_NAME_RE.search(before) if "=" not in before else None
            if match and match.group(1) not in _C_ATTRIBUTES:
                raw_name = match.group(1)
                break
            idx = close_idx + 1
            continue
        idx += 1
    if not raw_name or raw_name.rsplit("::", 1)[-1] in _C_KEYWORDS:
        return None
    return raw_name


def _scan_c_scope(
    clean: str,
    start: int,
    end: int,
    scope: list[str],
    in_type: bool,
    language: str,
    line_starts: list[int],
    out: list[dict[str, Any]],
) -> None:
    i = start
    while i < end:
        while i < end and clean[i] in " \t\r\n;":
            i += 1
        if i >= end:
            break
        access = _ACCESS_LABEL_RE.match(clean, i)
        if access and access.end() <= end:
            i = access.end()
            continue

        stmt_start = i
        paren = 0
        bracket = 0
        delim = -1
        while i < end:
            ch = clean[i]
            if ch == "(":
                paren += 1
            elif ch == ")" and paren > 0:
                paren -= 1
            elif ch == "[":
                bracket += 1
            elif ch == "]" and bracket > 0:
                bracket -= 1
            elif paren == 0 and bracket == 0 and ch in ("{", ";"):
                delim = i
                break
            i += 1
        if delim == -1:
            break

        header = clean[stmt_start:delim].strip()
        if clean[delim] == ";":
            i = delim + 1
            if "(" in header and ")" in header:
                raw_name = _extract_callable_name(header)
                if raw_name:
                    qname = "::".join([*scope, raw_name])
                    out.append(
                        {
                            "name": raw_name.rsplit("::", 1)[-1],
                            "qualified_name": qname,
                            "local_name": qname,
                            "kind": "method" if in_type else "function",
                            "language": language,
                            "signature": " ".join(header.split()),
                            "is_definition": False,
                            "lineno": _line_number(line_starts, stmt_start),
                            "end_lineno": _line_number(line_starts, delim),
                        }
                    )
            continue

        close_idx = _matching_close(clean, delim, "{", "}")
        if close_idx == -1 or close_idx >= end:
            break
        i = close_idx + 1

        ns_match = _NAMESPACE_RE.match(header)
        if ns_match:
            ns_parts = ns_match.group(1).split("::") if ns_match.group(1) else []
            _scan_c_scope(
                clean, delim + 1, close_idx, scope + ns_parts, False, language, line_starts, out
            )
            continue

        if header == "extern":
            _scan_c_scope(clean, delim + 1, close_idx, scope, in_type, language, line_starts, out)
            continue

        type_match = _TYPE_DECL_RE.search(header) if "(" not in header else None
        if type_match:
            raw_kind = type_match.group(1)
            kind = "struct" if raw_kind == "union" else raw_kind
            type_name = type_match.group(2) or ""
            stmt_end = close_idx
            semi = clean.find(";", close_idx + 1, end)
            alias = ""
            if semi != -1:
                tail = clean[close_idx + 1 : semi].strip()
                if re.fullmatch(r"[A-Za-z_]\w*", tail):
                    alias = tail
                stmt_end = semi
                i = semi + 1
            primary = type_name or alias
            if primary:
                qname = "::".join([*scope, primary])
                out.append(
                    {
                        "name": primary,
                        "qualified_name": qname,
                        "local_name": qname,
                        "kind": kind,
                        "language": language,
                        "signature": " ".join(header.split()),
                        "is_definition": True,
                        "lineno": _line_number(line_starts, stmt_start),
                        "end_lineno": _line_number(line_starts, stmt_end),
                    }
                )
                if kind in ("struct", "class"):
                    _scan_c_scope(
                        clean, delim + 1, close_idx, scope + [primary], True, language, line_starts, out
                    )
            continue

        raw_name = _extract_callable_name(header)
        if raw_name:
            qname = "::".join([*scope, raw_name])
            out.append(
                {
                    "name": raw_name.rsplit("::", 1)[-1],
                    "qualified_name": qname,
                    "local_name": qname,
                    "kind": "method" if (in_type or "::" in raw_name) else "function",
                    "language": language,
                    "signature": " ".join(header.split()),
                    "is_definition": True,
                    "lineno": _line_number(line_starts, stmt_start),
                    "end_lineno": _line_number(line_starts, close_idx),
                }
            )


class CFamilySymbolResolver:
    """Zero-dependency static symbol resolver for C, C++, CUDA, and Objective-C/Metal sources."""

    def discover(self, source: str, rel_path: str) -> list[dict[str, Any]]:
        ext = Path(rel_path).suffix.lower()
        language = _C_LANGUAGE_BY_EXT.get(ext, "c")
        masked = _mask_c_source(source, mask_strings=True)
        clean = _strip_preprocessor(masked)
        line_starts = [0]
        for idx, ch in enumerate(clean):
            if ch == "\n":
                line_starts.append(idx + 1)
        raw_symbols: list[dict[str, Any]] = []
        _scan_c_scope(clean, 0, len(clean), [], False, language, line_starts, raw_symbols)

        defined_names = {s["qualified_name"] for s in raw_symbols if s["is_definition"]}
        return [
            s
            for s in raw_symbols
            if s["is_definition"] or s["qualified_name"] not in defined_names
        ]

    def fingerprint(self, snippet: str, symbol: dict[str, Any]) -> tuple[str, str, str]:
        normalized_body = " ".join(_mask_c_source(snippet, mask_strings=False).split())
        normalized_sig = " ".join(str(symbol.get("signature", "")).split())
        return (
            sha256_prefixed(snippet, prefix="source-v1"),
            sha256_prefixed(normalized_body, prefix="c-ast-v1"),
            sha256_prefixed(normalized_sig, prefix="c-sig-v1"),
        )


class WebAssetSymbolResolver:
    """File-level static resolver and fingerprinter for web frontend assets (.js, .css, .html)."""

    def discover(self, source: str, rel_path: str) -> list[dict[str, Any]]:
        norm = posixpath.normpath(rel_path.replace("\\", "/")).lstrip("/")
        language = _WEB_LANGUAGE_BY_EXT.get(Path(norm).suffix.lower(), "text")
        end_lineno = max(1, len(source.splitlines()))
        return [
            {
                "name": Path(norm).name,
                "qualified_name": norm,
                "local_name": norm,
                "kind": "asset",
                "language": language,
                "signature": f"asset:{language}:{norm}",
                "is_definition": True,
                "lineno": 1,
                "end_lineno": end_lineno,
            }
        ]

    def fingerprint(self, snippet: str, symbol: dict[str, Any]) -> tuple[str, str, str]:
        normalized = "\n".join(line.strip() for line in snippet.splitlines() if line.strip())
        return (
            sha256_prefixed(snippet, prefix="source-v1"),
            sha256_prefixed(normalized, prefix="web-ast-v1"),
            sha256_prefixed(str(symbol.get("signature", "")), prefix="web-sig-v1"),
        )


def build_symbol_resolver_registry(python_resolver: SymbolResolver) -> dict[str, SymbolResolver]:
    """Build the default per-extension static symbol resolver registry."""
    c_resolver = CFamilySymbolResolver()
    web_resolver = WebAssetSymbolResolver()
    return {
        ".py": python_resolver,
        **{ext: c_resolver for ext in C_FAMILY_EXTENSIONS},
        **{ext: web_resolver for ext in WEB_ASSET_EXTENSIONS},
    }


def preview_language_for_path(path: str) -> str:
    """Return a NiceGUI/Prism syntax-highlighting language name for a source file path."""
    ext = Path(path).suffix.lower()
    if ext == ".py":
        return "python"
    if ext in (".c", ".h", ".m"):
        return "c"
    if ext in C_FAMILY_EXTENSIONS:
        return "cpp"
    if ext in _WEB_LANGUAGE_BY_EXT:
        return _WEB_LANGUAGE_BY_EXT[ext]
    return "text"
