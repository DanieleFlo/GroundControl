"""Static scan of Lean files for incomplete proofs, custom axioms and quoted requirements."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from groundcontrol.ir.models import Diagnostic
from groundcontrol.storage.repository import SpecRepository

# Interpolated strings (after `!`) are matched to find their end, but kept: they can contain code.
_LITERAL_OR_COMMENT = re.compile(
    r"""(?P<keep>!"(?:\\[\s\S]|[^"\\])*")"""
    r"""|(?<![\w'])'(?:\\.[^']*|[^\\'\n])'"""
    r"""|(?<!\w)r(?P<hashes>\#*)"[\s\S]*?"(?P=hashes)"""
    r"""|"(?:\\[\s\S]|[^"\\])*"|--[^\n]*|(?P<block>/-)"""
)
_COMMENT_EDGE = re.compile(r"/-|-/")
# `axiom` is a Lean keyword, so outside comments and strings it always declares one.
_AXIOM = re.compile(r"(?<![\w.«])axiom\s+([^\s:({\[]+)")
_INCOMPLETE = re.compile(r"(?<![\w.«])(sorry|admit)(?![\w'»])")
_NATIVE = re.compile(r"(?<![\w.«])(native_decide)(?![\w'»])")
_QUOTED = re.compile(
    r"\[(?P<spec>[A-Za-z][\w-]*\d)(?:\s+(?P<requirement>[\w-]+))?\]:?(?P<quotes>(?:[\s,]*«[^»]*»)+)"
)

KEPT_SEPARATE = "Kept separate"
_NOTES = f"Reading adopted|Not modelled|{KEPT_SEPARATE}"
_NOTE = re.compile(rf"\b({_NOTES}):\s*((?:(?!-/|\n\s*\n|(?:{_NOTES}):)[\s\S])+)")


def _comment_end(source: str, start: int) -> int:
    """Return the end of the block comment opened at `start`. Lean block comments can be nested."""
    depth = 0
    for edge in _COMMENT_EDGE.finditer(source, start):
        depth += 1 if edge[0] == "/-" else -1
        if depth == 0:
            return edge.end()
    return len(source)


def _apart(source: str) -> Iterator[tuple[int, int, bool]]:
    """Return where the comments and plain literals are, and whether each one is a comment."""
    position = 0
    while match := _LITERAL_OR_COMMENT.search(source, position):
        position = _comment_end(source, match.start()) if match["block"] else match.end()
        if not match["keep"]:
            yield match.start(), position, match[0].startswith(("--", "/-"))


def lean_code(source: str) -> str:
    """Blank the comments and plain literals of Lean source, keeping every line in place."""
    parts: list[str] = []
    position = 0
    for start, end, _ in _apart(source):
        parts += source[position:start], re.sub(r"[^\n]", " ", source[start:end])
        position = end
    return "".join([*parts, source[position:]])


def incomplete_proof(message: str, location: str) -> Diagnostic:
    return Diagnostic(
        code="E302",
        severity="error",
        reason="REQUIRED_PROOF_MISSING_OR_INCOMPLETE",
        message=message,
        location=location,
        suggested_action="Complete the proof.",
    )


def forbidden_axiom(message: str, location: str) -> Diagnostic:
    return Diagnostic(
        code="E303",
        severity="error",
        reason="CUSTOM_AXIOM_DECLARED",
        message=message,
        location=location,
        suggested_action="Prove the statement as a theorem, or make it a hypothesis.",
    )


def scan_lean_files(repo: SpecRepository) -> list[Diagnostic]:
    """Report `sorry` and `admit` (E302), and what adds an axiom to those of Lean (E303)."""
    diagnostics: list[Diagnostic] = []
    for path in repo.list_formal_files():
        rel = repo.relative_posix(path)
        code = lean_code(path.read_text(encoding="utf-8", errors="replace"))

        def place(found: re.Match[str], code: str = code, rel: str = rel) -> str:
            return f"in '{rel}', line {code.count(chr(10), 0, found.start(1)) + 1}."

        for word in _INCOMPLETE.finditer(code):
            diagnostics.append(incomplete_proof(f"Incomplete proof (`{word[1]}`) {place(word)}", rel))
        for word in _NATIVE.finditer(code):
            message = f"`{word[1]}` trusts the compiler and not only the Lean kernel, {place(word)}"
            diagnostics.append(forbidden_axiom(message, rel))
        for axiom in _AXIOM.finditer(code):
            message = f"Custom axiom '{axiom[1]}' declared {place(axiom)}"
            diagnostics.append(forbidden_axiom(message, rel))
    return diagnostics


@dataclass(frozen=True)
class Quotation:
    """Words of a requirement that a Lean comment repeats, as `[S001 REQ-01] «words»`."""

    spec_id: str
    requirement: str
    words: str
    path: str
    line: int


def find_quotations(path: str, text: str) -> list[Quotation]:
    """Return the quotations in the comments of a Lean file. `[…]` stands for words left out."""
    comments = [(start, end) for start, end, is_comment in _apart(text) if is_comment]
    return [
        Quotation(tag["spec"], tag["requirement"] or "", words, path, text.count("\n", 0, tag.start()) + 1)
        for tag in _QUOTED.finditer(text)
        if any(start <= tag.start() < end for start, end in comments)
        for words in re.findall(r"«([^»]*)»", tag["quotes"])
    ]


def is_quoted(words: str, text: str) -> bool:
    """Tell whether a text contains the quoted words in order, whatever its spaces and line ends."""
    present, position = " ".join(text.split()), 0
    for part in re.split(r"\[(?:…|\.\.\.)\]", words):
        wanted = " ".join(part.split())
        position = present.find(wanted, position)
        if position < 0:
            return False
        position += len(wanted)
    return True


def find_notes(comment: str) -> list[dict[str, str]]:
    """Return the choices of reading, the limits and the reasons that a Lean comment declares."""
    return [{"kind": kind, "text": " ".join(text.split())} for kind, text in _NOTE.findall(comment)]
