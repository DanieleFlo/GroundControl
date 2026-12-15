"""Read-only views of Lean artifacts, source excerpts and graph relationships."""

import re
from typing import Any

from groundcontrol.ir.models import BindingStatus, EdgeType, NodeKind, SpecNode
from groundcontrol.services.graph import GraphService
from groundcontrol.services.specifications import SpecificationService
from groundcontrol.storage.repository import SpecRepository


class FormalArtifactService:
    """Assemble Lean explorer data for both adapters."""

    def __init__(self, repo: SpecRepository, specs: SpecificationService, graph: GraphService):
        self.repo = repo
        self.specs = specs
        self.graph = graph

    def list_formal_artifacts(self, *, kind: str | None = None) -> dict[str, Any]:
        """List all registered Lean 4 formal models and theorems with linked specifications."""
        edges = self.specs.list_edges()
        policies = self.graph.effective_policies()
        items: list[dict[str, Any]] = []
        for node in self.specs.list_nodes():
            if node.kind not in (NodeKind.formal_model, NodeKind.theorem):
                continue
            if kind and node.kind.value != kind:
                continue
            pol = policies[node.id]
            linked_specs = [
                e.target for e in edges if e.source == node.id and e.type == EdgeType.formalizes
            ]
            items.append(
                {
                    "id": node.id,
                    "kind": node.kind.value,
                    "title": node.title,
                    "scope": node.scope,
                    "revision": node.revision,
                    "effective_policy": pol.effective.value,
                    "path": node.payload.get("path", ""),
                    "module": node.payload.get("module", ""),
                    "formalizes": linked_specs,
                }
            )
        return {
            "lean_configured": self.repo.has_lakefile(),
            "toolchain": self.repo.read_lean_toolchain(),
            "count": len(items),
            "items": items,
        }

    def _extract_lean_source(self, node: SpecNode) -> dict[str, Any]:
        """Extract formatted live Lean 4 source code, docstrings, line numbers, and imports."""
        rel_path = str(node.payload.get("path", "")).strip()
        fallback = str(node.payload.get("statement", "")).strip()
        target = self.repo.resolve_project_path(rel_path) if rel_path else None
        if target is None or not target.is_file():
            return {
                "lean_source": fallback,
                "lean_source_line_start": None,
                "lean_source_line_end": None,
                "lean_docstring": str(node.payload.get("intent", "")).strip(),
                "lean_imports": [],
            }

        raw_text = target.read_text(encoding="utf-8")
        lines = raw_text.splitlines()
        lean_imports = [
            ln.strip()[len("import ") :].strip() for ln in lines if ln.strip().startswith("import ")
        ]

        # Extract module docstring `/-! ... -/`
        mod_doc_match = re.search(r"/-!(.*?)-/", raw_text, re.DOTALL)
        mod_doc = mod_doc_match.group(1).strip() if mod_doc_match else ""

        if node.kind == NodeKind.formal_model:
            return {
                "lean_source": raw_text.rstrip(),
                "lean_source_line_start": 1,
                "lean_source_line_end": len(lines),
                "lean_docstring": mod_doc or str(node.payload.get("intent", "")).strip(),
                "lean_imports": lean_imports,
            }

        fq_thm = str(node.payload.get("lean_theorem", "")).strip()
        short_name = fq_thm.rsplit(".", 1)[-1] if fq_thm else ""
        if not short_name:
            m = re.search(r"\btheorem\s+([A-Za-z0-9_']+)", fallback)
            short_name = m.group(1) if m else ""

        thm_idx: int | None = None
        if short_name:
            pat = re.compile(rf"^\s*theorem\s+{re.escape(short_name)}\b")
            for idx, ln in enumerate(lines):
                if pat.match(ln):
                    thm_idx = idx
                    break

        if thm_idx is None:
            return {
                "lean_source": fallback,
                "lean_source_line_start": None,
                "lean_source_line_end": None,
                "lean_docstring": str(node.payload.get("intent", "")).strip(),
                "lean_imports": lean_imports,
            }

        return self._theorem_excerpt(lines, thm_idx, lean_imports, node)

    @staticmethod
    def _theorem_excerpt(
        lines: list[str], thm_idx: int, lean_imports: list[str], node: SpecNode
    ) -> dict[str, Any]:
        # Walk upward to include immediately preceding `/-- ... -/` docstring
        start_idx = thm_idx
        doc_lines: list[str] = []
        if thm_idx > 0 and lines[thm_idx - 1].strip().endswith("-/"):
            cur = thm_idx - 1
            while cur >= 0:
                if lines[cur].lstrip().startswith("/--"):
                    start_idx = cur
                    doc_lines = lines[cur:thm_idx]
                    break
                cur -= 1

        # Walk downward until next top-level Lean declaration or section header
        top_decl = re.compile(
            r"^(?:(?:theorem|def|structure|inductive|private\s+theorem|end|namespace)\b|/-!|/--)"
        )
        end_idx = len(lines) - 1
        for idx in range(thm_idx + 1, len(lines)):
            if top_decl.match(lines[idx]):
                end_idx = idx - 1
                break
        while end_idx > thm_idx and not lines[end_idx].strip():
            end_idx -= 1

        doc_clean = ""
        if doc_lines:
            joined = "\n".join(doc_lines).strip()
            joined = re.sub(r"^/--\s*", "", joined)
            joined = re.sub(r"\s*-/$", "", joined)
            doc_clean = "\n".join(ln.strip() for ln in joined.splitlines()).strip()

        return {
            "lean_source": "\n".join(lines[start_idx : end_idx + 1]),
            "lean_source_line_start": start_idx + 1,
            "lean_source_line_end": end_idx + 1,
            "lean_docstring": doc_clean or str(node.payload.get("intent", "")).strip(),
            "lean_imports": lean_imports,
        }

    def get_formal_artifact(self, artifact_id: str) -> dict[str, Any] | None:
        """Inspect a single Lean 4 formal model or theorem artifact with live source & connections."""
        node = self.specs.get_node(artifact_id)
        if node is None or node.kind not in (NodeKind.formal_model, NodeKind.theorem):
            return None
        detail = self.specs.get_node_detail(artifact_id)
        assert detail is not None
        grounding_map = self.graph.compute_grounding_report()["nodes"]
        all_nodes = {n.id: n for n in self.specs.list_nodes()}
        bindings_by_spec: dict[str, int] = {}
        for b in self.repo.list_bindings():
            if b.status == BindingStatus.resolved:
                bindings_by_spec[b.spec_id] = bindings_by_spec.get(b.spec_id, 0) + 1

        formalizes_ids = [
            e["target"] for e in detail["outgoing_edges"] if e["type"] == EdgeType.formalizes.value
        ]
        depends_on = [
            {
                "id": e["target"],
                "title": all_nodes[e["target"]].title,
                "kind": all_nodes[e["target"]].kind.value,
                "role": grounding_map.get(e["target"], {}).get("role", "ungrounded"),
            }
            for e in detail["outgoing_edges"]
            if e["type"] == EdgeType.depends_on.value and e["target"] in all_nodes
        ]
        used_by = [
            {
                "id": e["source"],
                "title": all_nodes[e["source"]].title,
                "kind": all_nodes[e["source"]].kind.value,
                "role": grounding_map.get(e["source"], {}).get("role", "ungrounded"),
            }
            for e in detail["incoming_edges"]
            if e["type"] == EdgeType.depends_on.value and e["source"] in all_nodes
        ]
        formalizes_details = [
            {
                "id": sid,
                "title": all_nodes[sid].title if sid in all_nodes else sid,
                "kind": all_nodes[sid].kind.value if sid in all_nodes else "spec",
                "role": grounding_map.get(sid, {}).get("role", "ungrounded"),
                "binding_count": bindings_by_spec.get(sid, 0),
                "nearest_code_leaves": grounding_map.get(sid, {}).get("nearest_code_leaves", []),
            }
            for sid in formalizes_ids
        ]
        detail["toolchain"] = self.repo.read_lean_toolchain()
        detail["lean_configured"] = self.repo.has_lakefile()
        detail["formalizes"] = formalizes_ids
        detail["formalizes_details"] = formalizes_details
        detail["depends_on"] = depends_on
        detail["used_by"] = used_by
        detail["conformance_tests"] = self._conformance_tests(
            artifact_id, formalizes_ids, all_nodes
        )
        detail["grounding"] = grounding_map.get(artifact_id, {})
        detail.update(self._extract_lean_source(node))
        return detail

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
