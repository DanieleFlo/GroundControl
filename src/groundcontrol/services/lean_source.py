"""Static scan of Lean files for incomplete proofs and custom axioms."""

import re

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


def _comment_end(source: str, start: int) -> int:
    """Return the end of the block comment opened at `start`. Lean block comments can be nested."""
    depth = 0
    for edge in _COMMENT_EDGE.finditer(source, start):
        depth += 1 if edge[0] == "/-" else -1
        if depth == 0:
            return edge.end()
    return len(source)


def lean_code(source: str) -> str:
    """Blank the comments and plain literals of Lean source, keeping every line in place."""
    parts: list[str] = []
    position = 0
    while match := _LITERAL_OR_COMMENT.search(source, position):
        end = _comment_end(source, match.start()) if match["block"] else match.end()
        text = source[match.start() : end]
        parts += source[position : match.start()], text if match["keep"] else re.sub(r"[^\n]", " ", text)
        position = end
    return "".join([*parts, source[position:]])


def scan_lean_files(repo: SpecRepository) -> list[Diagnostic]:
    """Report `sorry` (E302) and every declared axiom (E303): only Lean's own axioms are allowed."""
    diagnostics: list[Diagnostic] = []
    for path in repo.list_formal_files():
        rel = repo.relative_posix(path)
        code = lean_code(path.read_text(encoding="utf-8", errors="replace"))
        if re.search(r"\bsorry\b", code):
            diagnostics.append(
                Diagnostic(
                    code="E302",
                    severity="error",
                    reason="REQUIRED_PROOF_MISSING_OR_INCOMPLETE",
                    message=f"Incomplete proof (`sorry`) detected in '{rel}'.",
                    location=rel,
                )
            )
        for axiom in _AXIOM.finditer(code):
            line = code.count("\n", 0, axiom.start()) + 1
            diagnostics.append(
                Diagnostic(
                    code="E303",
                    severity="error",
                    reason="CUSTOM_AXIOM_DECLARED",
                    message=f"Custom axiom '{axiom[1]}' declared in '{rel}', line {line}.",
                    location=rel,
                    suggested_action="Prove the statement as a theorem, or make it a hypothesis.",
                )
            )
    return diagnostics
