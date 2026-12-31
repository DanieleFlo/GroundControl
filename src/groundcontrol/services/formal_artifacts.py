"""Lean artifacts of a project: their code, their links and what a change in them reaches (S014, S077)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from groundcontrol.ir.models import BindingStatus, EdgeType, NodeKind, NodeStatus, SpecNode
from groundcontrol.services.graph import GraphService
from groundcontrol.services.lean_advice import LeanAdvice
from groundcontrol.services.lean_artifacts import FORMAL_KINDS, LeanArtifacts
from groundcontrol.services.lean_checks import LeanVerifier
from groundcontrol.services.lean_declarations import Declaration, LeanData
from groundcontrol.services.lean_neighbors import LeanNeighborService
from groundcontrol.services.lean_source import find_notes
from groundcontrol.services.specifications import SpecificationService
from groundcontrol.storage.repository import SpecRepository


def _place(declaration: Declaration) -> str:
    return f"{declaration.path}:{declaration.line}"


class FormalArtifactService:
    """Creates and describes the Lean artifacts for both adapters."""

    def __init__(
        self,
        repo: SpecRepository,
        specs: SpecificationService,
        graph: GraphService,
        lean: LeanVerifier,
        neighbors: LeanNeighborService,
    ) -> None:
        self.repo = repo
        self.specs = specs
        self.graph = graph
        self.lean = lean
        self.neighbors = neighbors

    def _artifacts(self, data: LeanData) -> LeanArtifacts:
        return LeanArtifacts(self.repo.list_nodes(), data)

    def list_formal_artifacts(self, *, kind: str | None = None) -> dict[str, Any]:
        """List the Lean models and theorems, and the declarations that no artifact stands for."""
        if kind and kind not in FORMAL_KINDS:
            raise ValueError(f"Unknown formal kind '{kind}'. Use {', '.join(FORMAL_KINDS)}.")
        artifacts = self._artifacts(self.lean.lean.read())
        links = artifacts.links()
        edges = self.specs.list_edges()
        policies = self.graph.effective_policies()
        items: list[dict[str, Any]] = []
        for node in self.specs.list_nodes():
            if node.kind not in FORMAL_KINDS or (kind and node.kind.value != kind):
                continue
            declared = artifacts.declared.get(node.id)
            items.append(
                {
                    "id": node.id,
                    "kind": node.kind.value,
                    "title": node.title,
                    "scope": node.scope,
                    "revision": node.revision,
                    "effective_policy": policies[node.id].effective.value,
                    "path": node.payload.get("path", ""),
                    "module": node.payload.get("module", ""),
                    "declaration": declared.name if declared else "",
                    "uses": sorted(links.get(node.id, ())),
                    "formalizes": [
                        e.target for e in edges if e.source == node.id and e.type == EdgeType.formalizes
                    ],
                }
            )
        return {
            "lean_configured": self.repo.has_lakefile(),
            "toolchain": self.repo.read_lean_toolchain(),
            "problem": artifacts.data.problem,
            "count": len(items),
            "items": items,
            "without_artifact": [
                {"name": d.name, "kind": d.kind, "location": _place(d), "used_by": len(artifacts.data.used_by.get(d.name, ()))}
                for d in artifacts.data.declarations.values()
                if d.name not in artifacts.by_name
            ],
        }

    # --- Creation ---

    def _named_theorem(self, name: str, path: str) -> Declaration:
        """Return the theorem with a full name, or say which full name was meant."""
        target = self.repo.resolve_project_path(path) if path else None
        if path and (target is None or not target.is_file()):
            raise ValueError(f"Lean file '{path}' not found while validating --lean-theorem '{name}'.")
        data = self.lean.lean.read()
        found = data.declarations.get(name)
        if found and found.is_theorem and (target is None or found.path == self.repo.relative_posix(target)):
            return found
        close = sorted(d.name for d in data.find(name.rsplit(".", 1)[-1]) if d.is_theorem)
        meant = f" Write the full name: {' or '.join(close)}." if close else ""
        raise ValueError(f"Lean theorem '{name}' not found in '{path or 'the Lean files'}'.{meant}")

    def create(
        self,
        *,
        kind: str,
        title: str,
        node_id: str | None = None,
        path: str = "",
        module: str = "",
        statement: str = "",
        lean_theorem: str = "",
        parent_id: str | None = None,
        formalizes: Sequence[str] = (),
        depends_on: Sequence[str] = (),
        used_by: Sequence[str] = (),
        status: NodeStatus = NodeStatus.active,
    ) -> dict[str, Any]:
        """Create a Lean artifact, and return the Lean code close to it with the advice about sharing."""
        if kind not in FORMAL_KINDS:
            raise ValueError(f"Invalid formal kind '{kind}'. Expected formal_model|theorem.")
        payload: dict[str, Any] = {"path": path, "module": module, "statement": statement}
        if name := lean_theorem.strip():
            found = self._named_theorem(name, path.strip())
            payload["lean_theorem"] = name
            payload["path"], payload["module"] = path or found.path, module or found.module
        result = self.specs.create_node(
            kind=NodeKind(kind),
            title=title,
            node_id=node_id,
            status=status,
            parent_id=parent_id,
            payload=payload,
            linked_ids=[*formalizes, *depends_on, *used_by],
        )
        key = result["node"]["id"]
        links = [(key, target, EdgeType.formalizes) for target in formalizes]
        links += [(key, target, EdgeType.depends_on) for target in depends_on]
        links += [(user, key, EdgeType.depends_on) for user in used_by]
        for source, target, edge_type in links:
            self.specs.add_edge(source=source, target=target, edge_type=edge_type)
        node = self.specs.get_node(key)
        assert node is not None
        close = self.neighbors.find(node)
        result["grounding"] = self.graph.node_grounding(key)
        result["lean_code"] = self.neighbors.describe(close)
        result["advice"] = LeanAdvice(self._artifacts(close.data), self.repo.list_edges()).about(key)
        return result

    # --- One artifact ---

    def _source(self, node: SpecNode, declared: Declaration | None) -> dict[str, Any]:
        """Return the Lean code of an artifact, with its comment, lines and imports."""
        path = declared.path if declared else str(node.payload.get("path", "")).strip()
        intent = str(node.payload.get("intent", "")).strip()
        target = self.repo.resolve_project_path(path) if path else None
        lines = target.read_text(encoding="utf-8").splitlines() if target and target.is_file() else []
        found = {
            "lean_source": str(node.payload.get("statement", "")).strip() if not lines or not declared else "",
            "lean_source_line_start": None,
            "lean_source_line_end": None,
            "lean_docstring": intent,
            "lean_imports": [line.split()[1] for line in lines if line.startswith("import ")],
        }
        if lines and declared:
            first, last, comment = declared.first_line, declared.last_line, declared.comment
        elif lines and node.kind == NodeKind.formal_model:
            rest = "\n".join(lines).partition("/-!")[2]
            first, last, comment = 1, len(lines), rest.partition("-/")[0].strip()
        else:
            return found
        return found | {
            "lean_source": "\n".join(lines[first - 1 : last]).rstrip(),
            "lean_source_line_start": first,
            "lean_source_line_end": last,
            "lean_docstring": comment or intent,
        }

    def _connections(self, node: SpecNode, artifacts: LeanArtifacts, source: dict[str, Any]) -> dict[str, Any]:
        """Return what the code of an artifact uses, what uses it, and the words it quotes."""
        data, declared = artifacts.data, artifacts.declared.get(node.id)

        def described(names: Iterable[str]) -> list[dict[str, Any]]:
            return [
                {
                    "name": name,
                    "kind": data.declarations[name].kind,
                    "location": _place(data.declarations[name]),
                    "artifacts": artifacts.by_name.get(name, []),
                }
                for name in sorted(names)
            ]

        found: dict[str, Any] = {
            "name": declared.name if declared else "",
            "problem": data.problem,
            "uses": described(declared.uses) if declared else [],
            "used_by": described(data.used_by.get(declared.name, ())) if declared else [],
            "declares": [],
            "quotations": [],
            "notes": find_notes(source["lean_source"]),
            "advice": LeanAdvice(artifacts, self.repo.list_edges()).about(node.id),
        }
        first, last = source["lean_source_line_start"], source["lean_source_line_end"]
        path = declared.path if declared else node.payload.get("path")
        if first:
            found["quotations"] = [
                {"spec_id": q.spec_id, "requirement": q.requirement, "words": q.words, "line": q.line}
                for q in self.lean.quotations()
                if q.path == path and first <= q.line <= last
            ]
        if node.kind == NodeKind.formal_model:
            found["declares"] = described(name for name, d in data.declarations.items() if d.path == path)
        return found

    def get_formal_artifact(self, artifact_id: str) -> dict[str, Any] | None:
        """Describe one Lean model or theorem with its code and its connections."""
        node = self.specs.get_node(artifact_id)
        if node is None or node.kind not in FORMAL_KINDS:
            return None
        detail = self.specs.get_node_detail(artifact_id)
        assert detail is not None
        artifacts = self._artifacts(self.lean.lean.current())
        report = self.graph.compute_grounding_report()["nodes"]
        nodes = {n.id: n for n in self.specs.list_nodes()}
        counts: dict[str, int] = {}
        for binding in self.repo.list_bindings():
            if binding.status == BindingStatus.resolved:
                counts[binding.spec_id] = counts.get(binding.spec_id, 0) + 1

        def described(ids: Iterable[str]) -> list[dict[str, Any]]:
            return [
                {
                    "id": key,
                    "title": nodes[key].title,
                    "kind": nodes[key].kind.value,
                    "role": report.get(key, {}).get("role", "ungrounded"),
                }
                for key in ids
                if key in nodes
            ]

        links = self.graph.formal_links()
        formalizes = [
            e["target"] for e in detail["outgoing_edges"] if e["type"] == EdgeType.formalizes.value
        ]
        source = self._source(node, artifacts.declared.get(node.id))
        return detail | source | {
            "toolchain": self.repo.read_lean_toolchain(),
            "lean_configured": self.repo.has_lakefile(),
            "formalizes": formalizes,
            "formalizes_details": [
                item
                | {
                    "binding_count": counts.get(item["id"], 0),
                    "nearest_code_leaves": report.get(item["id"], {}).get("nearest_code_leaves", []),
                }
                for item in described(formalizes)
            ],
            "depends_on": described(sorted(links.get(artifact_id, ()))),
            "used_by": described(sorted(key for key, used in links.items() if artifact_id in used)),
            "conformance_tests": self._conformance_tests(artifact_id, formalizes, nodes),
            "grounding": report.get(artifact_id, {}),
            "lean": self._connections(node, artifacts, source),
        }

    # --- Impact ---

    def impact(self, entity_id: str, *, depth: int = 3) -> dict[str, Any]:
        """Return what a change reaches, starting from a node or from the name of a Lean declaration."""
        artifacts = self._artifacts(self.lean.lean.current())
        data = artifacts.data
        named = [] if self.repo.get_node(entity_id) else data.find(entity_id)
        if len(named) != 1:
            result = self.graph.impact_analysis(entity_id, depth=depth)
            reached = {entity_id, *result["direct"], *result["transitive"]}
            names = {d.name for key, d in artifacts.declared.items() if key in reached}
            return result | {"lean_declarations": sorted(names)}
        root = named[0].name
        resting = {name for name in data.declarations if root in data.meaning(name)}
        proofs = {name for name in data.declarations if root in data.reaches([name])}
        theorems = sorted(key for key, d in artifacts.declared.items() if d.name in proofs | {root})
        return {
            "root": root,
            "location": _place(named[0]),
            "direct": sorted(data.used_by.get(root, ())),
            "changes_meaning_of": sorted(resting),
            "only_in_the_proof_of": sorted(proofs - resting),
            "artifacts": theorems,
            "specs": sorted(
                {
                    e.target
                    for e in self.repo.list_edges()
                    if e.type == EdgeType.formalizes and e.source in theorems
                }
            ),
            "problem": data.problem,
        }

    def _conformance_tests(
        self, artifact_id: str, formalizes_ids: list[str], all_nodes: dict[str, SpecNode]
    ) -> list[dict[str, str]]:
        target_set = {artifact_id, *formalizes_ids}
        seen_tests: set[str] = set()
        conformance_tests: list[dict[str, str]] = []
        for edge in self.specs.list_edges():
            if (
                edge.type == EdgeType.verifies
                and edge.target in target_set
                and edge.source in all_nodes
                and all_nodes[edge.source].kind == NodeKind.test
                and edge.source not in seen_tests
            ):
                seen_tests.add(edge.source)
                conformance_tests.append(
                    {
                        "id": edge.source,
                        "title": all_nodes[edge.source].title,
                        "path": str(all_nodes[edge.source].payload.get("path", "")),
                    }
                )

        return conformance_tests
