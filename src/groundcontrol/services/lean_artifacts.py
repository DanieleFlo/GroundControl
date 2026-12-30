"""The specification nodes that stand for Lean code, joined with that code (S077)."""

from __future__ import annotations

import re
from collections.abc import Iterable

from groundcontrol.ir.models import NodeKind, NodeStatus, SpecNode
from groundcontrol.services.lean_declarations import Declaration, LeanData

FORMAL_KINDS = (NodeKind.formal_model, NodeKind.theorem)
_NAME_IN_STATEMENT = re.compile(r"\btheorem\s+([\w.']+)")


class LeanArtifacts:
    """The nodes that stand for Lean code, joined with the declarations they name."""

    def __init__(self, nodes: Iterable[SpecNode], data: LeanData) -> None:
        self.data = data
        self.nodes = {n.id: n for n in nodes if n.kind in FORMAL_KINDS and n.status == NodeStatus.active}
        self.models = {
            str(n.payload["module"]): n.id
            for n in self.nodes.values()
            if n.kind == NodeKind.formal_model and n.payload.get("module")
        }
        self.found = {n.id: self._find(n) for n in self.nodes.values() if n.kind == NodeKind.theorem}
        self.declared = {key: found[0] for key, found in self.found.items() if len(found) == 1}
        self.by_name: dict[str, list[str]] = {}
        for key, declaration in self.declared.items():
            self.by_name.setdefault(declaration.name, []).append(key)

    @staticmethod
    def written_name(node: SpecNode) -> str:
        """Return the theorem that a node names, in its own field or inside its statement."""
        if name := str(node.payload.get("lean_theorem") or "").strip():
            return name
        in_statement = _NAME_IN_STATEMENT.search(str(node.payload.get("statement") or ""))
        return in_statement[1] if in_statement else ""

    def _find(self, node: SpecNode) -> list[Declaration]:
        found = self.data.find(self.written_name(node), str(node.payload.get("module") or ""))
        return [declaration for declaration in found if declaration.is_theorem]

    def _of(self, names: Iterable[str]) -> set[str]:
        """Return the nodes that stand for some declarations: their modules and the theorems themselves."""
        found: set[str] = set()
        for name in names:
            found.update(self.by_name.get(name, ()))
            if model := self.models.get(self.data.declarations[name].module):
                found.add(model)
        return found

    def links(self, *, any_distance: bool = False) -> dict[str, set[str]]:
        """Return the nodes that each node really uses. Nodes without known Lean code are left out."""
        links = {}
        for key, declaration in self.declared.items():
            used = self.data.reaches([declaration.name]) if any_distance else declaration.uses
            links[key] = self._of([declaration.name, *used]) - {key}
        for module, key in self.models.items():
            if module in self.data.imports:
                modules = self.data.imported(module) if any_distance else self.data.imports[module]
                links[key] = {self.models[name] for name in modules if name in self.models}
        return links
