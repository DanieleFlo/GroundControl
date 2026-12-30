"""Checks the Lean files of a project: what is proved, what it is tied to and what changed (S014, S077)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any

from groundcontrol.ir.models import (
    CheckStatus,
    Diagnostic,
    EdgeType,
    Lockfile,
    ProjectConfig,
    SpecNode,
)
from groundcontrol.services.lean_advice import LeanAdvice
from groundcontrol.services.lean_artifacts import FORMAL_KINDS, LeanArtifacts
from groundcontrol.services.lean_declarations import Declaration, LeanData, from_text
from groundcontrol.services.lean_project import LakeMissing, LeanError, LeanProject
from groundcontrol.services.lean_source import (
    Quotation,
    find_quotations,
    forbidden_axiom,
    incomplete_proof,
    is_quoted,
    scan_lean_files,
)
from groundcontrol.storage.repository import SpecRepository

_QUOTABLE = ("intent", "property", "rule", "decision", "requirements", "scenarios", "preconditions", "postconditions")

LeanStatus = tuple[CheckStatus, CheckStatus, CheckStatus]


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif value:
        yield str(value)


def requirement_text(node: SpecNode, requirement: str) -> str | None:
    """Return the words of one requirement, or of the whole specification when none is named."""
    if not requirement:
        return "\n".join([node.title, *_strings([node.payload.get(name) for name in _QUOTABLE])])
    for item in node.payload.get("requirements") or []:
        if isinstance(item, dict) and item.get("id") == requirement:
            return str(item.get("statement", ""))
    return None


class LeanVerifier:
    """Decides what counts as proved, and reports what moved away from the specifications."""

    def __init__(self, repo: SpecRepository, lean: LeanProject) -> None:
        self.repo = repo
        self.lean = lean

    def links(self) -> dict[str, set[str]]:
        """Return the real links between the nodes, when the compiled files have been read."""
        if not self.repo.has_lakefile():
            return {}
        data = self.lean.current()
        return LeanArtifacts(self.repo.list_nodes(), data).links() if data.compiled else {}

    def verify(self, config: ProjectConfig) -> tuple[LeanStatus, list[Diagnostic]]:
        """Build the project and check every proof with the kernel."""
        formal = any(node.kind in FORMAL_KINDS for node in self.repo.list_nodes())
        if not self.repo.has_lakefile():
            return self._without_project(config, formal)
        try:
            data = self.lean.compile()
        except LakeMissing as exc:
            required = config.require_lean
            state = CheckStatus.error if required else CheckStatus.not_configured
            problem = Diagnostic(
                code="E301",
                severity="error" if required else "warning",
                reason="LEAN_BUILD_FAILED",
                message=str(exc),
                suggested_action="Install Lean 4 / elan toolchain to verify formal models.",
            )
            return (state, CheckStatus.blocked, CheckStatus.blocked), [problem]
        except LeanError as exc:
            state = CheckStatus.error if exc.__cause__ else CheckStatus.failed
            problem = Diagnostic(
                code="E301", severity="error", reason="LEAN_BUILD_FAILED", message=str(exc)
            )
            return (state, CheckStatus.blocked, CheckStatus.blocked), [problem]
        found = self.problems(data)
        codes = {problem.code for problem in found}
        # An incomplete proof rests on the axiom `sorryAx`, so it fails both checks.
        return (
            CheckStatus.passed,
            CheckStatus.failed if codes & {"E302", "E304"} else CheckStatus.passed,
            CheckStatus.failed if codes & {"E302", "E303"} else CheckStatus.passed,
        ), found

    @staticmethod
    def _without_project(config: ProjectConfig, formal: bool) -> tuple[LeanStatus, list[Diagnostic]]:
        if config.require_lean:
            problem = Diagnostic(
                code="E701",
                severity="error",
                reason="REQUIRED_CHECK_NOT_CONFIGURED",
                message=f"Lean project not configured under '{config.formal_dir}'.",
                suggested_action="Initialize a Lake project or disable `require_lean`.",
            )
            return (CheckStatus.not_configured, CheckStatus.blocked, CheckStatus.blocked), [problem]
        state = CheckStatus.not_configured if formal else CheckStatus.not_required
        return (state, CheckStatus.not_required, CheckStatus.not_required), []

    def inspect(self) -> tuple[list[Diagnostic], bool]:
        """Return what can be seen without starting Lean, and whether the kernel had checked these files."""
        if not self.repo.has_lakefile():
            return [*scan_lean_files(self.repo), *self._wrong_quotations()], False
        data = self.lean.current()
        return self.problems(data), data.compiled

    def problems(self, data: LeanData) -> list[Diagnostic]:
        """Report every problem of the declarations, the quotations and the recorded links."""
        nodes = self.repo.list_nodes()
        artifacts = LeanArtifacts(nodes, data)
        found = [
            *scan_lean_files(self.repo),
            *self._unchecked_files(data),
            *self._unnamed_theorems(artifacts),
            *self._wrong_quotations(),
        ]
        if data.compiled:
            found += self._forbidden_axioms(data, found)
            found += self._unconfirmed_links(artifacts)
            found += self._changes(artifacts, self.repo.load_lockfile())
        return found

    @staticmethod
    def _forbidden_axioms(data: LeanData, seen: Iterable[Diagnostic]) -> list[Diagnostic]:
        """Report what the kernel says about each proof, except what the text already showed."""
        known = {(problem.code, problem.location) for problem in seen}
        found = []
        for declaration in data.declarations.values():
            where = f"'{declaration.path}', line {declaration.line}"
            for axiom in declaration.axioms:
                incomplete = axiom == "sorryAx"
                if ("E302" if incomplete else "E303", declaration.path) in known:
                    continue
                if incomplete:
                    message = f"'{declaration.name}' in {where}, has an incomplete proof."
                    found.append(incomplete_proof(message, declaration.path))
                else:
                    message = f"'{declaration.name}' in {where}, rests on the axiom '{axiom}'."
                    found.append(forbidden_axiom(message, declaration.path))
        reported = {axiom for declaration in data.declarations.values() for axiom in declaration.axioms}
        for axiom in sorted(set(data.axioms) - reported):
            found.append(forbidden_axiom(f"A library used by the project rests on the axiom '{axiom}'.", ""))
        return found

    def _unchecked_files(self, data: LeanData) -> list[Diagnostic]:
        """Report the files with theorems that Lake never compiles, so that Lean never checks them."""
        texts = {
            path: self.repo.resolve_project_path(path).read_text(encoding="utf-8", errors="replace")
            for path in data.outside
        }
        return [
            _unchecked(
                f"'{path}' states theorems, but no target of the Lake project contains it.",
                path,
                "Move the file into a library of the lakefile, or import it from there.",
            )
            for path, text in texts.items()
            if any(d.is_theorem for d in from_text({path: ("", text)}).values())
        ]

    @staticmethod
    def _unnamed_theorems(artifacts: LeanArtifacts) -> list[Diagnostic]:
        problems = []
        for key, found in artifacts.found.items():
            if len(found) == 1:
                continue
            name = artifacts.written_name(artifacts.nodes[key])
            if not name:
                message = f"{key} does not name its Lean theorem, so nothing shows that it is proved."
            elif found:
                message = f"{key} names '{name}', which can be {' or '.join(d.name for d in found)}."
            else:
                message = f"{key} names the theorem '{name}', which the Lean files do not contain."
            action = f"Run `spec node update {key} --patch '{{\"payload\": {{\"lean_theorem\": \"<full name>\"}}}}'`."
            problem = _unchecked(message, str(artifacts.nodes[key].payload.get("path") or ""), action)
            problem.entity_refs = [key]
            problems.append(problem)
        return problems

    def quotations(self) -> list[Quotation]:
        """Return every quotation of a specification in the Lean files."""
        return [
            quotation
            for path in self.repo.list_formal_files()
            for quotation in find_quotations(
                self.repo.relative_posix(path), path.read_text(encoding="utf-8", errors="replace")
            )
        ]

    def _wrong_quotations(self) -> list[Diagnostic]:
        """Report the quoted words that the requirement does not contain, now or any more."""
        nodes = {node.id: node for node in self.repo.list_nodes()}
        found = []
        for quotation in self.quotations():
            target = f"{quotation.spec_id} {quotation.requirement}".strip()
            node = nodes.get(quotation.spec_id)
            text = requirement_text(node, quotation.requirement) if node else None
            if text is not None and is_quoted(quotation.words, text):
                continue
            why = "does not exist" if text is None else f"does not say «{quotation.words}»"
            found.append(
                Diagnostic(
                    code="E305",
                    severity="error",
                    reason="LEAN_QUOTATION_OUTDATED",
                    message=f"{target}, quoted in '{quotation.path}', line {quotation.line}, {why}.",
                    entity_refs=[node.id] if node else [],
                    location=quotation.path,
                    suggested_action="Read the requirement again, then correct the Lean code and its quotation.",
                )
            )
        return found

    def _unconfirmed_links(self, artifacts: LeanArtifacts) -> list[Diagnostic]:
        """Report the links recorded between Lean nodes that their code does not have."""
        real = artifacts.links(any_distance=True)
        return [
            Diagnostic(
                code="W302",
                severity="warning",
                reason="LEAN_LINK_NOT_CONFIRMED",
                message=f"{edge.source} is recorded as using {edge.target}, but its Lean code does not.",
                entity_refs=[edge.source, edge.target],
                suggested_action=f"Run `spec edge remove {edge.id}`. Links are read from the proofs.",
            )
            for edge in self.repo.list_edges()
            if edge.type == EdgeType.depends_on
            and edge.source in real
            and edge.target in artifacts.nodes
            and edge.target not in real[edge.source]
        ]

    def fingerprints(self) -> dict[str, str]:
        """Return what each declaration says now, to compare it after the next change."""
        data = self.lean.current() if self.repo.has_lakefile() else LeanData(problem="No Lean project.")
        return {d.name: d.fingerprint for d in data.declarations.values()} if data.compiled else {}

    def _changes(self, artifacts: LeanArtifacts, lock: Lockfile) -> list[Diagnostic]:
        """Report the theorems whose meaning changed since the last verified run, and new ones without a quotation."""
        data = artifacts.data
        if not lock.lean_hashes or lock.lean_toolchain != data.toolchain:
            return []  # Another version of Lean calculates other fingerprints.
        changed = {
            name
            for name, declaration in data.declarations.items()
            if lock.lean_hashes.get(name, declaration.fingerprint) != declaration.fingerprint
        }
        formalizes: dict[str, list[str]] = {}
        for edge in self.repo.list_edges():
            if edge.type == EdgeType.formalizes:
                formalizes.setdefault(edge.source, []).append(edge.target)
        found = []
        affected = {key: ({d.name} | data.meaning(d.name)) & changed for key, d in artifacts.declared.items()}
        for name in sorted(changed):
            theorems = sorted(key for key, names in affected.items() if name in names)
            if theorems:
                found.append(self._changed(data.declarations[name], theorems, formalizes))
        quoted = [(q.path, q.line) for q in self.quotations()]
        for key, declaration in artifacts.declared.items():
            is_new = lock.lean_hashes.get(declaration.name) != declaration.fingerprint
            if is_new and not has_quotation(declaration, quoted):
                found.append(
                    Diagnostic(
                        code="W303",
                        severity="warning",
                        reason="LEAN_QUOTATION_MISSING",
                        message=f"{key} proves '{declaration.name}' without quoting the requirement.",
                        entity_refs=[key],
                        location=declaration.path,
                        suggested_action="Write `[S001 REQ-01] «exact words»` in the comment of the theorem.",
                    )
                )
        return found + LeanAdvice(artifacts, self.repo.list_edges()).problems(lock.lean_hashes)

    @staticmethod
    def _changed(
        declaration: Declaration, theorems: list[str], formalizes: dict[str, list[str]]
    ) -> Diagnostic:
        specs = sorted({spec for key in theorems for spec in formalizes.get(key, ())})
        about = f", about {', '.join(specs)}" if specs else ""
        return Diagnostic(
            code="W301",
            severity="warning",
            reason="LEAN_MEANING_CHANGED",
            message=f"'{declaration.name}' changed since the last verified run. "
            f"It gives its meaning to {', '.join(theorems)}{about}.",
            entity_refs=[*theorems, *specs],
            location=declaration.path,
            suggested_action="Read these theorems again: they are still proved, but can say something else.",
        )


def has_quotation(declaration: Declaration, places: Iterable[tuple[str, int]]) -> bool:
    """Tell whether one of some places in the files belongs to a declaration or to its comment."""
    return any(
        path == declaration.path and declaration.first_line <= line <= declaration.last_line
        for path, line in places
    )


def _unchecked(message: str, location: str, action: str) -> Diagnostic:
    return Diagnostic(
        code="E304",
        severity="error",
        reason="LEAN_THEOREM_NOT_CHECKED",
        message=message,
        location=location or None,
        suggested_action=action,
    )
