"""Finds the Lean code worth reusing for a specification or a theorem (S077)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from groundcontrol.config.project import lean as defaults
from groundcontrol.ir.models import EdgeType, NodeKind, SpecNode
from groundcontrol.retrieval.ranking import join_rankings, rank_by_words
from groundcontrol.retrieval.semantic import RAGService
from groundcontrol.retrieval.text_vectors import TextVectors
from groundcontrol.services.lean_artifacts import LeanArtifacts
from groundcontrol.services.lean_declarations import Declaration, LeanData
from groundcontrol.services.lean_project import LeanProject
from groundcontrol.services.neighbors import Candidate, NeighborService, comparable_text
from groundcontrol.storage.repository import SpecRepository

_WORDS_IN_NAME = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
_LINKS_AWAY = 2
_STARTING_POINTS = 10
_MOST_USED = 40  # Beyond these, code used by a close theorem is mostly made for that theorem alone.


def words_of_names(text: str) -> str:
    """Split the names in a text into words, so that `resolvePolicy` is found by "policy"."""
    return " ".join(_WORDS_IN_NAME.findall(text))


def declaration_text(declaration: Declaration) -> str:
    """Return what a declaration is about, in words."""
    name = words_of_names(declaration.name.rsplit(".", 1)[-1])
    return "\n".join([name, declaration.comment, words_of_names(declaration.statement)])


@dataclass(frozen=True)
class LeanNeighbors:
    """Lean declarations in order of usefulness, with the reasons of each one."""

    data: LeanData
    reasons: dict[str, list[str]]
    about_this: list[str] = field(default_factory=list)  # What already proves something about it.
    left_out: int = 0
    by_meaning: bool = False
    fallback_reason: str | None = None


class LeanNeighborService:
    """Joins the graph of the specifications, that of the proofs and the search by words and meaning."""

    def __init__(
        self, repo: SpecRepository, lean: LeanProject, neighbors: NeighborService, rag: RAGService
    ) -> None:
        self.repo = repo
        self.lean = lean
        self.neighbors = neighbors
        self.rag = rag

    def _vectors(self) -> TextVectors:
        return self.rag.text_vectors(self.repo.cache_dir / "lean_vectors.db")

    def update_vectors(self) -> None:
        """Embed the declarations that changed since the last search."""
        found = self.lean.current().declarations.values()
        self._vectors().update([declaration_text(declaration) for declaration in found])

    def _code_of_specifications(self, artifacts: LeanArtifacts) -> dict[str, list[str]]:
        """Return the declarations that prove something about each specification."""
        found: dict[str, list[str]] = {}
        for edge in self.repo.list_edges():
            if edge.type == EdgeType.formalizes and (declaration := artifacts.declared.get(edge.source)):
                found.setdefault(edge.target, []).append(declaration.name)
        return found

    def _close_specifications(self, candidate: Candidate, by_meaning: bool) -> dict[str, str]:
        """Return the specifications whose Lean code can be useful, the closest first, with the reason."""
        own = candidate.id or ""
        steps = self.neighbors.related(own, _LINKS_AWAY)
        steps |= dict.fromkeys(candidate.linked_ids, 1)
        found = {own: f"about {own}"} if own else {}
        found |= {sid: f"about {sid}, linked to this" for sid, step in steps.items() if step == 1}
        for sid, reasons in self.neighbors.find(candidate, by_meaning=by_meaning).reasons.items():
            found.setdefault(sid, f"about {sid}, {reasons[0]}")
        for sid in steps:
            found.setdefault(sid, f"about {sid}, {_LINKS_AWAY} links away")
        return found

    def _by_text(
        self, query: str, declarations: Sequence[Declaration], by_meaning: bool
    ) -> tuple[list[list[str]], bool, str | None]:
        texts = [declaration_text(declaration) for declaration in declarations]
        rankings, used, fallback = [rank_by_words(words_of_names(query), texts)], False, None
        if by_meaning and texts:
            try:
                ranking, late = self._vectors().rank(query, texts, limit=len(texts))
                fallback = late or None
                if not late:  # A partial ranking would favor the texts that are ready.
                    rankings.append(ranking)
                    used = True
            except Exception as exc:  # Each provider has its own errors, and BM25 still works.
                fallback = str(exc)
        return [[declarations[at].name for at in ranking] for ranking in rankings], used, fallback

    def _candidate(
        self, node: SpecNode | Candidate, artifacts: LeanArtifacts
    ) -> tuple[Candidate, str, set[str]]:
        """Return what to compare, the words to search and the declarations that are its own."""
        if isinstance(node, Candidate):
            return node, comparable_text(node.title, node.payload), set()
        if node.kind != NodeKind.theorem:
            candidate = self.neighbors.candidate(node)
            return candidate, comparable_text(node.title, node.payload), set()
        own = artifacts.declared.get(node.id)
        specs = [
            edge.target
            for edge in self.repo.list_edges()
            if edge.type == EdgeType.formalizes and edge.source == node.id
        ]
        query = f"{node.title}\n{node.payload.get('statement', '')}"
        about = next((found for sid in specs if (found := self.repo.get_node(sid))), None)
        if about is None:
            return Candidate(node.title, {"intent": query}), query, {own.name} if own else set()
        candidate = self.neighbors.candidate(about, linked_ids=specs[1:])
        return candidate, query, {own.name} if own else set()

    def find(
        self,
        target: SpecNode | Candidate,
        *,
        by_meaning: bool = True,
        limit: int | None = None,
        data: LeanData | None = None,
    ) -> LeanNeighbors:
        """Return the declarations to read before writing Lean code about a specification or a theorem."""
        limit = defaults.NEIGHBOR_LIMIT if limit is None else limit
        data = data or self.lean.read()
        artifacts = LeanArtifacts(self.repo.list_nodes(), data)
        candidate, query, own = self._candidate(target, artifacts)
        reasons: dict[str, list[str]] = {}

        def note(names: Iterable[str], reason: str) -> list[str]:
            fresh = [name for name in names if name not in own]
            for name in fresh:
                if reason not in reasons.setdefault(name, []):
                    reasons[name].append(reason)
            return fresh

        proved = self._code_of_specifications(artifacts)
        near: list[str] = []
        for sid, why in self._close_specifications(candidate, by_meaning).items():
            near += note(proved.get(sid, ()), why)
        others = [d for name, d in sorted(data.declarations.items()) if name not in own]
        texts, used, fallback = self._by_text(query, others, by_meaning)
        for ranking, reason in zip(texts, ("similar words", "similar meaning"), strict=False):
            note(ranking[:limit], reason)
        users = [name for theorem in near for name in data.declarations[theorem].uses]
        first = join_rankings([list(dict.fromkeys(users)), near, *texts])[:_STARTING_POINTS]
        most_used = sorted(data.used_by, key=lambda name: -len(data.used_by[name]))[:_MOST_USED]
        near_uses: set[str] = set()
        for name in first:
            near_uses.update(note(data.declarations[name].uses, f"used by {name}"))
        shared = [name for name in most_used if name in near_uses]
        order = join_rankings([shared, *texts])
        chosen = {name: reasons.get(name, ["similar text"]) for name in order[:limit]}
        about = [name for name in proved.get(candidate.id or "", ()) if name not in own]
        return LeanNeighbors(data, chosen, about, len(order) - len(chosen), used, fallback)

    def for_context(self, ids: Iterable[str], *, room: int) -> list[dict[str, Any]]:
        """Return the best Lean code for some nodes, as far as it fits in a number of characters."""
        chosen: dict[str, dict[str, Any]] = {}
        for node in filter(None, map(self.repo.get_node, ids)):
            found = self.find(node, by_meaning=False, data=self.lean.current())
            for declaration in self.describe(found)["declarations"]:
                chosen.setdefault(declaration["name"], declaration)
        fitting = []
        for declaration in chosen.values():
            room -= len(str(declaration))
            if room < 0:
                break
            fitting.append(declaration)
        return fitting

    def describe(self, found: LeanNeighbors) -> dict[str, Any]:
        """Return the declarations ready to be read, without their proofs."""
        artifacts = LeanArtifacts(self.repo.list_nodes(), found.data)
        return {
            "declarations": [
                self._describe(found.data.declarations[name], why, artifacts)
                for name, why in found.reasons.items()
            ],
            "about_this": found.about_this,
            "left_out": found.left_out,
            "semantic_used": found.by_meaning,
            "fallback_reason": found.fallback_reason,
            "problem": found.data.problem,
        }

    @staticmethod
    def _describe(declaration: Declaration, why: list[str], artifacts: LeanArtifacts) -> dict[str, Any]:
        return {
            "name": declaration.name,
            "kind": declaration.kind,
            "import": declaration.module,
            "location": f"{declaration.path}:{declaration.line}",
            "statement": declaration.statement,
            "comment": declaration.comment,
            "artifacts": artifacts.by_name.get(declaration.name, []),
            "used_by": len(artifacts.data.used_by.get(declaration.name, ())),
            "why": why[:3],
        }
