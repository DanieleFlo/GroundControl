"""Markdown rendering of specification nodes as cross-linked pages of the LLM Wiki."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from typing import Any

from groundcontrol.ir.models import BindingRecord, EffectivePolicy, SpecEdge, SpecNode
from groundcontrol.ir.wiki import Guide
from groundcontrol.services.wiki_sections import RELATION_TITLES, add_chapter_list

_CLAUSES = ("property", "domain", "rule", "rationale", "context", "decision")
_LISTS = (
    "inputs",
    "outputs",
    "preconditions",
    "postconditions",
    "errors",
    "constraints",
    "acceptance_criteria",
    "consequences",
    "alternatives",
)
_CLOSING_LISTS = ("assumptions", "out_of_scope")


def _label(key: str) -> str:
    return key.replace("_", " ").title()


def _bullets(items: Iterable[Any]) -> list[str]:
    return [f"- {item}" for item in items]


def _section(title: str, lines: Iterable[str]) -> list[str]:
    return [f"## {title}", "", *lines, ""]


def _requirement_lines(requirements: list[dict[str, Any]]) -> list[str]:
    if not requirements:
        return []
    lines = ["", "## Requirements", ""]
    for req in requirements:
        heading = f"### Requirement: {req['id']} (`{req.get('pattern', 'ubiquitous')}`)"
        lines += [heading, "", str(req["statement"]), ""]
    return lines


def _scenario_lines(scenarios: list[dict[str, Any]]) -> list[str]:
    if not scenarios:
        return []
    lines = ["## Scenarios", ""]
    for scenario in scenarios:
        lines += [
            f"#### Scenario: {scenario['name']}",
            f"- **GIVEN** {scenario['given']}",
            f"- **WHEN** {scenario['when']}",
            f"- **THEN** {scenario['then']}",
            *(f"- **AND** {extra}" for extra in scenario.get("and_also") or []),
            "",
        ]
    return lines


def _sdd_lines(payload: dict[str, Any]) -> list[str]:
    """Render a payload that follows the SDD v1 schema."""
    lines = [f"- **{_label(key)}:** {payload[key]}" for key in _CLAUSES if payload.get(key)]
    for key in _LISTS:
        if items := payload.get(key):
            lines += ["", f"## {_label(key)}", "", *_bullets(items)]
    lines += _requirement_lines(payload.get("requirements") or [])
    lines += _scenario_lines(payload.get("scenarios") or [])
    for key in _CLOSING_LISTS:
        if items := payload.get(key):
            lines += _section(_label(key), _bullets(items))
    return lines


def _generic_lines(payload: dict[str, Any], intent: str) -> list[str]:
    """Render any other payload field by field, without repeating the intent shown above it."""
    lines: list[str] = []
    for key, value in payload.items():
        if key in ("intent", "rationale") and str(value) == intent:
            continue
        if isinstance(value, list):
            lines += [f"### {_label(key)}", "", *_bullets(value), ""]
        else:
            lines.append(f"- **{_label(key)}:** {value}")
    return _section("Details", lines)


def render_guide(guide: Guide) -> str:
    """Compose the page of a guide from its chapters."""
    lines = ["---", f"id: guide:{guide.id}", "category: guides", "---", "", f"# {guide.title}", ""]
    if guide.summary:
        lines += [guide.summary, ""]
    for chapter in guide.chapters:
        subtitle = [f"> {chapter.subtitle}", ""] if chapter.subtitle else []
        lines += [f"## {chapter.title}", "", *subtitle, chapter.body, ""]
    return add_chapter_list("\n".join(lines), generated=False)


class NodePageRenderer:
    """Renders one page per node, with its code bindings, relations and backlinks."""

    def __init__(
        self,
        nodes: Iterable[SpecNode],
        edges: Iterable[SpecEdge],
        bindings: Iterable[BindingRecord],
        *,
        page_path: Callable[[SpecNode], str],
    ) -> None:
        self.page_path = page_path
        self.nodes = {node.id: node for node in nodes}
        self.outgoing: dict[str, list[SpecEdge]] = defaultdict(list)
        self.incoming: dict[str, list[SpecEdge]] = defaultdict(list)
        self.bindings: dict[str, list[BindingRecord]] = defaultdict(list)
        for edge in edges:
            self.outgoing[edge.source].append(edge)
            self.incoming[edge.target].append(edge)
        for binding in bindings:
            self.bindings[binding.spec_id].append(binding)

    def render(self, node: SpecNode, *, category: str, policy: EffectivePolicy) -> str:
        """Return the complete Markdown page of a node."""
        payload = node.payload
        intent = str(payload.get("intent") or payload.get("rationale") or node.title)
        lines = [
            "---",
            f"id: {node.id}",
            f"kind: {node.kind.value}",
            f"category: {category}",
            f"scope: {node.scope or 'global'}",
            f"revision: {node.revision}",
            f"status: {node.status.value}",
            f"effective_policy: {policy.effective.value}",
            f"policy_source: {policy.source}",
            "---",
            "",
            f"# {node.id} — {node.title}",
            "",
            intent,
            "",
            f"- **Kind:** `{node.kind.value}` | **Status:** `{node.status.value}` | **Revision:** `{node.revision}`",
            f"- **Scope:** `{node.scope or '-'}` | **Effective Policy:** `{policy.effective.value}` (from `{policy.source}`)",
            "",
        ]
        if payload.get("spec_schema") == "sdd-v1":
            lines += _sdd_lines(payload)
        elif payload:
            lines += _generic_lines(payload, intent)
        lines += self._relation_lines(node.id)
        lines += [
            "---",
            "Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)",
            "",
        ]
        return add_chapter_list("\n".join(lines), generated=True)

    def _link(self, node: SpecNode) -> str:
        return f"[{node.id} — {node.title}](../{self.page_path(node)})"

    def _relation_lines(self, node_id: str) -> list[str]:
        """Render the bindings and edges of a node. Edges to unknown nodes are left out."""
        lines: list[str] = []
        code_title, outgoing_title, incoming_title = RELATION_TITLES
        if bindings := self.bindings.get(node_id):
            lines += _section(
                code_title,
                (
                    f"- `{b.id}` → `{b.qualified_name}` in `{b.path}` (`{b.status.value}`)"
                    for b in bindings
                ),
            )
        if outgoing := self.outgoing.get(node_id):
            lines += _section(
                outgoing_title,
                (
                    f"- `{e.type.value}` → {self._link(self.nodes[e.target])}"
                    + (f" ({e.reason})" if e.reason else "")
                    for e in outgoing
                    if e.target in self.nodes
                ),
            )
        if incoming := self.incoming.get(node_id):
            lines += _section(
                incoming_title,
                (
                    f"- {self._link(self.nodes[e.source])} (`{e.type.value}`)"
                    for e in incoming
                    if e.source in self.nodes
                ),
            )
        return lines
