"""Suggests to share Lean code when a new theorem or type repeats or ignores what is there (S077)."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping

from groundcontrol.ir.models import Diagnostic, EdgeType, SpecEdge
from groundcontrol.services.lean_artifacts import LeanArtifacts
from groundcontrol.services.lean_declarations import Declaration, LeanData
from groundcontrol.services.lean_source import KEPT_SEPARATE, find_notes
from groundcontrol.services.neighbors import LINKS

_NAMED = 5


def _shape(declaration: Declaration) -> str:
    """Return what a declaration says, without its own name."""
    name = re.escape(declaration.name.rsplit(".", 1)[-1])
    return " ".join(re.sub(rf"(?<![\w.']){name}(?![\w'])", "_", declaration.statement).split())


def equal_declarations(data: LeanData) -> dict[str, list[str]]:
    """Return the declarations that say the same thing as others, with the names of the others."""
    alike: dict[tuple[str, str], list[str]] = defaultdict(list)
    for declaration in data.declarations.values():
        alike[declaration.kind, _shape(declaration)].append(declaration.name)
    return {
        name: [other for other in names if other != name]
        for names in alike.values()
        if len(names) > 1
        for name in names
    }


class LeanAdvice:
    """Advice about sharing. It never blocks, and a reason written in the comment of the code ends it."""

    def __init__(self, artifacts: LeanArtifacts, edges: Iterable[SpecEdge]) -> None:
        self.artifacts = artifacts
        self.data = artifacts.data
        self.equal = equal_declarations(self.data)
        self.specs: dict[str, set[str]] = defaultdict(set)
        self.linked: dict[str, set[str]] = defaultdict(set)
        for edge in edges:
            if edge.type == EdgeType.formalizes:
                self.specs[edge.source].add(edge.target)
            elif edge.type in LINKS:
                self.linked[edge.source].add(edge.target)
                self.linked[edge.target].add(edge.source)

    def _explained(self, name: str) -> bool:
        notes = find_notes(self.data.declarations[name].comment)
        return any(note["kind"] == KEPT_SEPARATE for note in notes)

    def not_shared(self, key: str) -> list[str]:
        """Return the code that the theorems about close specifications share and this one ignores."""
        own = {self.artifacts.declared[key].name}
        own |= self.data.reaches(own)
        close = self.specs[key].union(*(self.linked[sid] for sid in self.specs[key]))
        common: Counter[str] = Counter()
        for other, declaration in self.artifacts.declared.items():
            if other != key and self.specs[other] & close:
                common.update({declaration.name} | self.data.reaches([declaration.name]))
        if not common or own & common.keys():
            return []
        return [name for name, _ in common.most_common() if not self.data.declarations[name].is_theorem][:_NAMED]

    def about(self, key: str) -> list[str]:
        """Return the advice for one artifact, as sentences."""
        declaration = self.artifacts.declared.get(key)
        if declaration is None:
            return []
        found = [
            f"'{name}' says the same as '{other}'. Use one of them for both."
            for name in sorted({declaration.name} | self.data.reaches([declaration.name]))
            for other in self.equal.get(name, ())
            if not (self._explained(name) or self._explained(other))
        ]
        if not self._explained(declaration.name) and (names := self.not_shared(key)):
            found.append(
                f"'{declaration.name}' shares no Lean code with the theorems about close specifications, "
                f"which use {', '.join(names)}."
            )
        return found

    def problems(self, verified: Mapping[str, str]) -> list[Diagnostic]:
        """Report the advice about the code that is new or different since the last verified run."""
        found = []
        for key, declaration in self.artifacts.declared.items():
            if verified.get(declaration.name) == declaration.fingerprint:
                continue
            found += [_advice(message, [key], declaration.path) for message in self.about(key)]
        return found


def _advice(message: str, refs: list[str], location: str) -> Diagnostic:
    return Diagnostic(
        code="W304",
        severity="warning",
        reason="LEAN_CODE_NOT_SHARED",
        message=message,
        entity_refs=refs,
        location=location,
        suggested_action="Read `spec formal neighbors <ID>` and reuse that code, or write "
        f"`{KEPT_SEPARATE}: <reason>` in the comment of this one.",
    )
