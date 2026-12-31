"""Reads what is directly below a specification, one step at a time, down to the source lines (S085)."""

from __future__ import annotations

from typing import Any

from groundcontrol.ir.models import (
    BindingRecord,
    BindingStatus,
    EdgeType,
    NodeKind,
    NodeStatus,
    SpecNode,
)
from groundcontrol.services.binding import BindingService
from groundcontrol.services.lean_artifacts import FORMAL_KINDS
from groundcontrol.services.levels import below
from groundcontrol.storage.repository import SpecRepository

_NOT_BELOW = (*FORMAL_KINDS, NodeKind.test)


def _link_name(binding: BindingRecord) -> str:
    """Name a linked part inside its file, without the module that the file already tells."""
    if binding.qualified_name == binding.path:
        return "Whole file"
    if binding.kind == "values":
        return "Module values"
    module = binding.path.removeprefix("src/").rpartition(".")[0].replace("/", ".").removesuffix(".__init__")
    return binding.qualified_name.removeprefix(f"{module}.")


def _files(links: list[BindingRecord]) -> list[dict[str, Any]]:
    """Group links by file, in the order in which they appear in it."""
    files: dict[str, list[dict[str, Any]]] = {}
    for link in sorted(links, key=lambda item: (item.path, item.line_start or 0, item.qualified_name)):
        files.setdefault(link.path, []).append(
            {
                "id": link.id,
                "name": _link_name(link),
                "kind": link.kind,
                "line_start": link.line_start,
                "line_end": link.line_end,
                "found": link.status == BindingStatus.resolved,
            }
        )
    return [{"path": path, "links": found} for path, found in files.items()]


class SpecDescent:
    """The steps from a specification to its code. Every call reads the present state of the project."""

    def __init__(self, repo: SpecRepository, bindings: BindingService) -> None:
        self._repo = repo
        self._bindings = bindings

    def step(self, spec_id: str) -> dict[str, Any]:
        """Return one specification with everything directly below it."""
        nodes = {node.id: node for node in self._repo.list_nodes()}
        node = nodes.get(spec_id)
        if node is None or node.kind in _NOT_BELOW:
            return {"id": spec_id, "exists": False}
        edges = self._repo.list_edges()
        specs = [
            sid for sid, item in nodes.items() if item.kind not in _NOT_BELOW and item.status != NodeStatus.deprecated
        ]
        children = below({*specs, spec_id}, edges)
        parts = {edge.target for edge in edges if edge.type == EdgeType.parent_of and edge.source == spec_id}
        links: dict[str, list[BindingRecord]] = {}
        for binding in self._repo.list_bindings():
            links.setdefault(binding.spec_id, []).append(binding)

        def summary(child: SpecNode) -> dict[str, Any]:
            files = {link.path for link in links.get(child.id, [])}
            return {
                "id": child.id,
                "title": child.title,
                "part": child.id in parts,
                "count": len(children[child.id]) + len(files),
            }

        return {
            "id": spec_id,
            "exists": True,
            "title": node.title,
            "kind": node.kind.value,
            "status": node.status.value,
            "revision": node.revision,
            "intent": str(node.payload.get("intent", "")).strip(),
            # Parts first, then what refines it.
            "specs": sorted(
                (summary(nodes[sid]) for sid in children[spec_id]), key=lambda item: (not item["part"], item["id"])
            ),
            "files": _files(links.get(spec_id, [])),
            "proofs": sum(edge.type == EdgeType.formalizes and edge.target == spec_id for edge in edges),
        }

    def source(self, binding_id: str) -> dict[str, Any]:
        """Return the source lines of a link, or the reason why they cannot be shown."""
        binding = self._repo.get_binding(binding_id)
        if binding is None:
            return {"ok": False, "error": "This link no longer exists."}
        if binding.status != BindingStatus.resolved:
            return {"ok": False, "error": f"The linked code was not found in {binding.path}."}
        return self._bindings.read_binding_preview(binding)
