"""Project Flow Service: versioning, live sync drift detection, diffs, proposals, and delete governance."""

from __future__ import annotations

import hashlib
from typing import Any

from groundcontrol.ir.flows import (
    FlowDiffStatus,
    FlowEdge,
    FlowNode,
    FlowSpecFingerprint,
    FlowSyncBaseline,
    FlowSyncStatus,
    FlowVersion,
    ProjectFlowRecord,
)
from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalDiffEntry,
    ApprovalImpact,
    ApprovalRequest,
    ApprovalSource,
    ApprovalTrigger,
    EdgeType,
    NodeStatus,
    SpecNode,
    utc_now,
)
from groundcontrol.services.approvals import ApprovalService
from groundcontrol.services.binding import BindingService
from groundcontrol.services.flow_clustering import (
    BENCHMARK_PROFILES,
    benchmark_weight_profiles,
    build_cluster_hierarchy,
    render_flow_preview_svg,
)
from groundcontrol.services.flow_comparison import build_flow_comparison
from groundcontrol.services.graph import GraphService
from groundcontrol.storage.canonical import canonical_dumps
from groundcontrol.storage.repository import SpecRepository

_REMOVED_STATUSES = frozenset({NodeStatus.archived, NodeStatus.deprecated, NodeStatus.superseded})

# Specifications by ID, links, bindings by specification, and the parent of each specification.
_GraphState = tuple[dict[str, SpecNode], list[Any], dict[str, list[Any]], dict[str, str]]


class ProjectFlowService:
    """Domain service managing versioned Project Flows, sync drift, diffs, and HITL governance."""

    def __init__(
        self,
        repo: SpecRepository,
        graph: GraphService,
        bindings: BindingService,
        approvals: ApprovalService,
    ) -> None:
        self.repo = repo
        self.graph = graph
        self.bindings = bindings
        self.approvals = approvals

    # --- Validation & Normalization ---

    @staticmethod
    def _parse_nodes_edges(
        nodes: list[FlowNode | dict[str, Any]],
        edges: list[FlowEdge | dict[str, Any]],
    ) -> tuple[list[FlowNode], list[FlowEdge]]:
        parsed_nodes = [
            n if isinstance(n, FlowNode) else FlowNode.model_validate(n) for n in nodes
        ]
        parsed_edges = [
            e if isinstance(e, FlowEdge) else FlowEdge.model_validate(e) for e in edges
        ]
        if not parsed_nodes:
            raise ValueError("Project Flow must contain at least one node.")
        seen_nodes: set[str] = set()
        for node in parsed_nodes:
            if not node.id.strip():
                raise ValueError("Flow node ID must be non-empty.")
            if node.id in seen_nodes:
                raise ValueError(f"Duplicate flow node ID: {node.id}")
            seen_nodes.add(node.id)
        seen_edges: set[str] = set()
        for edge in parsed_edges:
            if edge.id in seen_edges:
                raise ValueError(f"Duplicate flow edge ID: {edge.id}")
            seen_edges.add(edge.id)
            if edge.source not in seen_nodes or edge.target not in seen_nodes:
                raise ValueError(
                    f"Edge '{edge.id}' references unknown node(s): {edge.source} -> {edge.target}"
                )
        return parsed_nodes, parsed_edges

    # --- Baseline & Drift Detection ---

    def _compute_spec_fingerprint(
        self,
        spec_id: str,
        spec_map: dict[str, SpecNode],
        all_edges: list[Any],
        bindings_by_spec: dict[str, list[Any]],
    ) -> FlowSpecFingerprint | None:
        node = spec_map.get(spec_id)
        if node is None:
            return None
        content_hash = hashlib.sha256(
            canonical_dumps(
                {
                    "title": node.title,
                    "kind": node.kind.value,
                    "scope": node.scope,
                    "status": node.status.value,
                    "payload": node.payload,
                }
            ).encode()
        ).hexdigest()[:16]
        incident_edges = sorted(
            (e.source, e.target, e.type.value)
            for e in all_edges
            if e.source == spec_id or e.target == spec_id
        )
        edge_hash = hashlib.sha256(canonical_dumps(incident_edges).encode()).hexdigest()[:16]
        spec_bindings = sorted(
            (
                {
                    "path": b.path,
                    "symbol": b.qualified_name,
                    "status": b.status.value,
                    "source_hash": b.source_hash,
                    "ast_hash": b.ast_hash,
                    "signature_hash": b.signature_hash,
                }
                for b in bindings_by_spec.get(spec_id, [])
            ),
            key=lambda item: (item["path"], item["symbol"]),
        )
        bindings_hash = hashlib.sha256(canonical_dumps(spec_bindings).encode()).hexdigest()[:16]
        return FlowSpecFingerprint(
            spec_id=spec_id,
            revision=node.revision,
            content_hash=content_hash,
            status=node.status.value,
            edge_hash=edge_hash,
            bindings_hash=bindings_hash,
        )

    def _current_graph_state(self) -> _GraphState:
        nodes = {n.id: n for n in self.repo.list_nodes()}
        edges = self.repo.list_edges()
        bindings_by_spec: dict[str, list[Any]] = {}
        for binding in self.repo.list_bindings():
            bindings_by_spec.setdefault(binding.spec_id, []).append(binding)
        parent_map = {e.target: e.source for e in edges if e.type == EdgeType.parent_of}
        return nodes, edges, bindings_by_spec, parent_map

    def _tracked_scope_spec_ids(
        self,
        tracked_roots: list[str],
        tracked_scopes: list[str],
        spec_map: dict[str, SpecNode],
    ) -> list[str]:
        found: set[str] = set()
        for root_id in tracked_roots:
            if root_id in spec_map:
                for desc in self.graph.descendants(root_id):
                    desc_node = spec_map.get(desc)
                    if desc_node is not None and desc_node.status == NodeStatus.active:
                        found.add(desc)
        scope_set = set(tracked_scopes)
        if scope_set:
            for sid, node in spec_map.items():
                if node.status == NodeStatus.active and node.scope in scope_set:
                    found.add(sid)
        return sorted(found)

    def _infer_roots_and_scopes(
        self,
        nodes: list[FlowNode],
        explicit_roots: list[str] | None,
        spec_map: dict[str, SpecNode],
        parent_map: dict[str, str],
    ) -> tuple[list[str], list[str]]:
        roots = set(explicit_roots or [])
        scopes: set[str] = set()
        for node in nodes:
            for sid in node.spec_ids:
                spec = spec_map.get(sid)
                if spec is not None and spec.scope:
                    scopes.add(spec.scope)
                parent_id = parent_map.get(sid)
                if parent_id and explicit_roots is None:
                    roots.add(parent_id)
        return sorted(roots), sorted(scopes)

    def _capture_baseline(
        self,
        nodes: list[FlowNode],
        explicit_roots: list[str] | None,
    ) -> FlowSyncBaseline:
        spec_map, edges, bindings_by_spec, parent_map = self._current_graph_state()
        tracked_roots, tracked_scopes = self._infer_roots_and_scopes(
            nodes, explicit_roots, spec_map, parent_map
        )
        all_ref_specs = sorted({sid for n in nodes for sid in n.spec_ids})
        fps: dict[str, FlowSpecFingerprint] = {}
        for sid in all_ref_specs:
            fp = self._compute_spec_fingerprint(sid, spec_map, edges, bindings_by_spec)
            if fp is not None:
                fps[sid] = fp
        known_scope_specs = sorted(
            set(all_ref_specs) | set(self._tracked_scope_spec_ids(tracked_roots, tracked_scopes, spec_map))
        )
        return FlowSyncBaseline(
            snapshot=self.repo.compute_snapshot(),
            tracked_roots=tracked_roots,
            tracked_scopes=tracked_scopes,
            spec_fingerprints=fps,
            known_scope_spec_ids=known_scope_specs,
        )

    @staticmethod
    def _best_node_for_new_spec(
        new_spec_id: str,
        nodes: list[FlowNode],
        spec_map: dict[str, SpecNode],
        parent_map: dict[str, str],
    ) -> str:
        """Assign a newly added spec deterministically to the closest matching flow node."""
        new_node = spec_map.get(new_spec_id)
        new_scope = new_node.scope if new_node else ""
        new_parent = parent_map.get(new_spec_id, "")
        best_id = nodes[0].id
        best_score = -1
        for fnode in sorted(nodes, key=lambda item: item.id):
            score = 0
            for sid in fnode.spec_ids:
                if parent_map.get(sid, "") == new_parent and new_parent:
                    score = max(score, 3)
                sn = spec_map.get(sid)
                if sn and new_scope and sn.scope == new_scope:
                    score = max(score, 2)
                elif sn and new_scope and sn.scope.split(".")[0] == new_scope.split(".")[0]:
                    score = max(score, 1)
            if score > best_score:
                best_score = score
                best_id = fnode.id
        return best_id

    def compute_sync_report(
        self,
        flow: ProjectFlowRecord,
        version_obj: FlowVersion | None = None,
        graph_state: _GraphState | None = None,
    ) -> dict[str, Any]:
        """Compare a flow version's baseline against live `.spec/` state and bindings.

        `graph_state` avoids reading the same specifications again for each flow of a list.
        """
        ver = version_obj or self._get_version(flow, flow.current_version)
        spec_map, edges, bindings_by_spec, parent_map = graph_state or self._current_graph_state()
        baseline = ver.baseline

        spec_diffs: dict[str, str] = {}
        drift_reasons: dict[str, list[str]] = {}
        ref_specs = sorted({sid for n in ver.nodes for sid in n.spec_ids})

        for sid in ref_specs:
            base_fp = baseline.spec_fingerprints.get(sid)
            live_node = spec_map.get(sid)
            if live_node is None or live_node.status in _REMOVED_STATUSES:
                spec_diffs[sid] = FlowDiffStatus.removed.value
                drift_reasons[sid] = ["Specification removed or no longer active."]
                continue
            if base_fp is None:
                spec_diffs[sid] = FlowDiffStatus.added.value
                drift_reasons[sid] = ["Specification missing from baseline."]
                continue
            live_fp = self._compute_spec_fingerprint(sid, spec_map, edges, bindings_by_spec)
            reasons: list[str] = []
            if live_fp is not None:
                if live_fp.revision != base_fp.revision or live_fp.content_hash != base_fp.content_hash:
                    reasons.append(f"Spec content/revision changed (r{base_fp.revision} -> r{live_fp.revision}).")
                if live_fp.status != base_fp.status:
                    reasons.append(f"Spec status changed ({base_fp.status} -> {live_fp.status}).")
                if live_fp.edge_hash != base_fp.edge_hash:
                    reasons.append("Spec relationships changed.")
                if live_fp.bindings_hash != base_fp.bindings_hash:
                    reasons.append("Bound code symbols or AST hashes changed.")
            if reasons:
                spec_diffs[sid] = FlowDiffStatus.modified.value
                drift_reasons[sid] = reasons
            else:
                spec_diffs[sid] = FlowDiffStatus.unchanged.value

        # Newly added specs inside tracked roots/scopes
        known = set(baseline.known_scope_spec_ids) | set(ref_specs)
        live_scope_specs = self._tracked_scope_spec_ids(
            baseline.tracked_roots, baseline.tracked_scopes, spec_map
        )
        added_specs = sorted(set(live_scope_specs) - known)
        node_added_specs: dict[str, list[str]] = {n.id: [] for n in ver.nodes}
        for sid in added_specs:
            spec_diffs[sid] = FlowDiffStatus.added.value
            drift_reasons[sid] = ["New active specification added under tracked root/scope."]
            target_nid = self._best_node_for_new_spec(sid, ver.nodes, spec_map, parent_map)
            node_added_specs[target_nid].append(sid)

        node_sync: dict[str, str] = {}
        node_specs_view: dict[str, list[dict[str, Any]]] = {}
        for fnode in ver.nodes:
            entries: list[dict[str, Any]] = []
            has_drift = False
            for sid in fnode.spec_ids:
                ds = spec_diffs.get(sid, FlowDiffStatus.unchanged.value)
                if ds != FlowDiffStatus.unchanged.value:
                    has_drift = True
                entries.append(
                    {
                        "id": sid,
                        "diff_status": ds,
                        "reasons": drift_reasons.get(sid, []),
                    }
                )
            for sid in node_added_specs.get(fnode.id, []):
                has_drift = True
                entries.append(
                    {
                        "id": sid,
                        "diff_status": FlowDiffStatus.added.value,
                        "reasons": drift_reasons.get(sid, []),
                    }
                )
            node_specs_view[fnode.id] = entries
            node_sync[fnode.id] = (
                FlowSyncStatus.out_of_sync.value if has_drift else FlowSyncStatus.in_sync.value
            )

        # Includes specifications that a node referenced before they existed.
        added_specs = sorted(k for k, v in spec_diffs.items() if v == FlowDiffStatus.added.value)
        modified_ids = sorted(k for k, v in spec_diffs.items() if v == FlowDiffStatus.modified.value)
        removed_ids = sorted(k for k, v in spec_diffs.items() if v == FlowDiffStatus.removed.value)
        is_out = bool(modified_ids or removed_ids or added_specs)
        return {
            "status": FlowSyncStatus.out_of_sync.value if is_out else FlowSyncStatus.in_sync.value,
            "is_out_of_sync": is_out,
            "modified_specs": modified_ids,
            "removed_specs": removed_ids,
            "added_specs": added_specs,
            "drift_count": len(modified_ids) + len(removed_ids) + len(added_specs),
            "spec_diffs": spec_diffs,
            "drift_reasons": drift_reasons,
            "node_sync": node_sync,
            "node_specs_view": node_specs_view,
        }

    # --- Helpers ---

    @staticmethod
    def _get_version(flow: ProjectFlowRecord, version: int) -> FlowVersion:
        for item in flow.versions:
            if item.version == version:
                return item
        raise ValueError(f"Version v{version} not found for flow '{flow.id}'.")

    def get_flow(self, flow_id: str) -> ProjectFlowRecord | None:
        return self.repo.get_flow(flow_id)

    def _require_flow(self, flow_id: str) -> ProjectFlowRecord:
        flow = self.repo.get_flow(flow_id)
        if flow is None:
            raise ValueError(f"Project Flow '{flow_id}' not found.")
        return flow

    # --- Mutations ---

    def create_flow(
        self,
        title: str,
        nodes: list[FlowNode | dict[str, Any]],
        edges: list[FlowEdge | dict[str, Any]],
        *,
        description: str = "",
        tracked_roots: list[str] | None = None,
        flow_id: str | None = None,
        actor: str = "agent",
        summary: str = "Initial version",
    ) -> ProjectFlowRecord:
        """Create and persist a new Project Flow with version `v1` and live sync baseline."""
        if not title.strip():
            raise ValueError("Project Flow title must be non-empty.")
        parsed_nodes, parsed_edges = self._parse_nodes_edges(nodes, edges)
        with self.repo.exclusive():
            target_id = flow_id or self.repo.next_flow_id()
            if self.repo.get_flow(target_id) is not None:
                raise ValueError(f"Project Flow '{target_id}' already exists.")
            now = utc_now()
            baseline = self._capture_baseline(parsed_nodes, tracked_roots)
            v1 = FlowVersion(
                version=1,
                created_at=now,
                actor=actor,
                summary=summary,
                nodes=parsed_nodes,
                edges=parsed_edges,
                tracked_roots=baseline.tracked_roots,
                baseline=baseline,
            )
            record = ProjectFlowRecord(
                id=target_id,
                title=title.strip(),
                description=description.strip(),
                revision=1,
                current_version=1,
                created_at=now,
                updated_at=now,
                versions=[v1],
            )
            self.repo.save_flow(record)
        return record

    def sync_flow(
        self,
        flow_id: str,
        nodes: list[FlowNode | dict[str, Any]],
        edges: list[FlowEdge | dict[str, Any]],
        *,
        title: str | None = None,
        description: str | None = None,
        tracked_roots: list[str] | None = None,
        actor: str = "agent",
        summary: str = "Synchronized with specifications",
    ) -> ProjectFlowRecord:
        """Append a new immutable synced version (`v_{k+1}`) to an existing Project Flow."""
        parsed_nodes, parsed_edges = self._parse_nodes_edges(nodes, edges)
        with self.repo.exclusive():
            flow = self._require_flow(flow_id)
            roots_to_use = tracked_roots if tracked_roots is not None else self._get_version(
                flow, flow.current_version
            ).tracked_roots
            baseline = self._capture_baseline(parsed_nodes, roots_to_use)
            next_ver = flow.current_version + 1
            now = utc_now()
            flow.versions.append(
                FlowVersion(
                    version=next_ver,
                    created_at=now,
                    actor=actor,
                    summary=summary,
                    nodes=parsed_nodes,
                    edges=parsed_edges,
                    tracked_roots=baseline.tracked_roots,
                    baseline=baseline,
                )
            )
            if title is not None and title.strip():
                flow.title = title.strip()
            if description is not None:
                flow.description = description.strip()
            flow.current_version = next_ver
            flow.revision += 1
            flow.updated_at = now
            self.repo.save_flow(flow)
        return flow

    def propose_flow(
        self,
        title: str,
        nodes: list[FlowNode | dict[str, Any]],
        edges: list[FlowEdge | dict[str, Any]],
        *,
        flow_id: str | None = None,
        description: str = "",
        tracked_roots: list[str] | None = None,
        rationale: str = "",
        actor: str = "agent",
    ) -> ApprovalRequest:
        """Submit a HITL approval request proposing a new or updated Project Flow."""
        parsed_nodes, parsed_edges = self._parse_nodes_edges(nodes, edges)
        existing = self.repo.get_flow(flow_id) if flow_id else None
        target_id = existing.id if existing else (flow_id or self.repo.next_flow_id())
        before = (
            {
                "id": existing.id,
                "title": existing.title,
                "current_version": existing.current_version,
                "node_count": len(self._get_version(existing, existing.current_version).nodes),
            }
            if existing is not None
            else {}
        )
        after = {
            "id": target_id,
            "title": title.strip(),
            "node_count": len(parsed_nodes),
            "edge_count": len(parsed_edges),
            "tracked_roots": list(tracked_roots or []),
        }
        payload = {
            "flow_id": target_id,
            "is_update": existing is not None,
            "title": title.strip(),
            "description": description.strip(),
            "tracked_roots": tracked_roots,
            "nodes": [n.model_dump(mode="json") for n in parsed_nodes],
            "edges": [e.model_dump(mode="json") for e in parsed_edges],
            "actor": actor,
            "summary": rationale.strip() or "Approved flow proposal",
        }
        return self.approvals.create_request(
            category=ApprovalCategory.process_modification,
            title=f"Propose Project Flow: {title.strip()} ({target_id})",
            source=ApprovalSource(actor=actor, command="spec flow propose"),
            trigger=ApprovalTrigger(
                policy="approval_required",
                policy_source="S054",
                reason="Agent-proposed Project Flows require human review in /approvals.",
            ),
            rationale=rationale.strip() or f"Propose Project Flow '{title.strip()}'.",
            action=ApprovalAction(
                operation="flow.propose",
                target_ids=[target_id],
                expected_revisions={target_id: existing.revision} if existing is not None else {},
                payload=payload,
            ),
            diff=ApprovalDiff(
                entries=[
                    ApprovalDiffEntry(
                        entity_id=target_id,
                        entity_kind="flow",
                        entity_title=title.strip(),
                        before=before,
                        after=after,
                    )
                ]
            ),
            impact=ApprovalImpact(direct=[target_id]),
        )

    def execute_flow_propose(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Materialize an approved `flow.propose` approval payload."""
        target_id = str(payload["flow_id"])
        if self.repo.get_flow(target_id) is not None:
            record = self.sync_flow(
                target_id,
                payload["nodes"],
                payload["edges"],
                title=payload.get("title"),
                description=payload.get("description"),
                tracked_roots=payload.get("tracked_roots"),
                actor=str(payload.get("actor", "agent")),
                summary=str(payload.get("summary", "Approved proposal")),
            )
        else:
            record = self.create_flow(
                str(payload["title"]),
                payload["nodes"],
                payload["edges"],
                description=str(payload.get("description", "")),
                tracked_roots=payload.get("tracked_roots"),
                flow_id=target_id,
                actor=str(payload.get("actor", "agent")),
                summary=str(payload.get("summary", "Approved proposal")),
            )
        return {"flow_id": record.id, "version": record.current_version}

    def delete_flow(
        self,
        flow_id: str,
        *,
        actor: str = "agent",
        rationale: str = "",
    ) -> dict[str, Any]:
        """Delete a flow directly for human actors, or emit a HITL approval gate for agents."""
        flow = self._require_flow(flow_id)
        if actor in ("human", "dashboard"):
            self.repo.delete_flow(flow_id)
            return {"deleted": True, "approval_required": False, "flow_id": flow_id}
        req = self.approvals.create_request(
            category=ApprovalCategory.high_impact_action,
            title=f"Delete Project Flow: {flow.title} ({flow.id})",
            source=ApprovalSource(actor=actor, command="spec flow delete"),
            trigger=ApprovalTrigger(
                policy="approval_required",
                policy_source="S054",
                reason="Agent deletion of a Project Flow requires explicit human approval.",
            ),
            rationale=rationale.strip() or f"Delete Project Flow {flow.id}.",
            action=ApprovalAction(
                operation="flow.delete",
                target_ids=[flow.id],
                expected_revisions={flow.id: flow.revision},
                payload={"flow_id": flow.id},
            ),
            diff=ApprovalDiff(
                entries=[
                    ApprovalDiffEntry(
                        entity_id=flow.id,
                        entity_kind="flow",
                        entity_title=flow.title,
                        before={"id": flow.id, "title": flow.title, "versions": len(flow.versions)},
                        after={},
                    )
                ]
            ),
            impact=ApprovalImpact(direct=[flow.id]),
        )
        return {
            "deleted": False,
            "approval_required": True,
            "flow_id": flow.id,
            "approval": req.model_dump(mode="json"),
        }

    def execute_flow_delete(self, flow_id: str) -> dict[str, Any]:
        """Execute an approved `flow.delete` request."""
        deleted = self.repo.delete_flow(flow_id)
        return {"deleted": deleted, "flow_id": flow_id}

    # --- Read Views & Benchmarks ---

    def _build_spec_cards(
        self,
        spec_ids: set[str],
        sync_report: dict[str, Any],
        spec_map: dict[str, SpecNode],
        bindings_by_spec: dict[str, list[Any]],
    ) -> dict[str, dict[str, Any]]:
        cards: dict[str, dict[str, Any]] = {}
        for sid in sorted(spec_ids):
            node = spec_map.get(sid)
            diff_status = sync_report["spec_diffs"].get(sid, FlowDiffStatus.unchanged.value)
            reasons = sync_report["drift_reasons"].get(sid, [])
            if node is None:
                cards[sid] = {
                    "id": sid,
                    "title": "Removed / Missing Specification",
                    "kind": "spec",
                    "status": "missing",
                    "revision": 0,
                    "scope": "",
                    "intent": "This specification is no longer present in the repository.",
                    "binding_count": 0,
                    "diff_status": diff_status,
                    "reasons": reasons,
                    "url": f"/specs/{sid}",
                }
            else:
                intent = str(node.payload.get("intent", "")).strip() or node.title
                cards[sid] = {
                    "id": sid,
                    "title": node.title,
                    "kind": node.kind.value,
                    "status": node.status.value,
                    "revision": node.revision,
                    "scope": node.scope,
                    "intent": intent,
                    "binding_count": len(bindings_by_spec.get(sid, [])),
                    "diff_status": diff_status,
                    "reasons": reasons,
                    "url": f"/specs/{sid}",
                }
        return cards

    def list_flow_summaries(
        self,
        favorite_ids: list[str] | tuple[str, ...] = (),
        *,
        sort_mode: str = "overview",
        preview_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """List lightweight flow summaries sorted for Overview (`out_of_sync -> favorites -> others`) or strip (`favorites` left).

        `preview_ids` limits the costly preview rendering to those flows; None renders them all.
        """
        with self.repo.one_reading():
            return self._flow_summaries(set(favorite_ids), sort_mode, preview_ids)

    def _flow_summaries(
        self, fav_set: set[str], sort_mode: str, preview_ids: set[str] | None
    ) -> list[dict[str, Any]]:
        state = self._current_graph_state()
        spec_map, spec_edges, _, _ = state
        items: list[dict[str, Any]] = []
        for flow in self.repo.list_flows():
            ver = self._get_version(flow, flow.current_version)
            sync = self.compute_sync_report(flow, ver, state)
            preview = ""
            if preview_ids is None or flow.id in preview_ids:
                hierarchy = build_cluster_hierarchy(
                    ver.nodes,
                    ver.edges,
                    spec_map,
                    spec_edges,
                    node_sync=sync["node_sync"],
                    node_specs_view=sync["node_specs_view"],
                )
                macro = hierarchy["levels"][0] if hierarchy["levels"] else {"nodes": [], "edges": []}
                preview = render_flow_preview_svg(
                    flow.title, macro, is_out_of_sync=sync["is_out_of_sync"]
                )
            items.append(
                {
                    "id": flow.id,
                    "title": flow.title,
                    "description": flow.description,
                    "current_version": flow.current_version,
                    "version_count": len(flow.versions),
                    "created_at": flow.created_at,
                    "updated_at": flow.updated_at,
                    "node_count": len(ver.nodes),
                    "edge_count": len(ver.edges),
                    "is_favorite": flow.id in fav_set,
                    "is_out_of_sync": sync["is_out_of_sync"],
                    "sync_status": sync["status"],
                    "drift_count": sync["drift_count"],
                    "preview_svg": preview,
                }
            )

        if sort_mode == "strip":
            items.sort(key=lambda r: (not r["is_favorite"], not r["is_out_of_sync"], r["id"]))
        else:
            items.sort(key=lambda r: (not r["is_out_of_sync"], not r["is_favorite"], r["id"]))
        return items

    def flow_feed(
        self,
        favorite_ids: list[str] | tuple[str, ...] = (),
        *,
        sort_mode: str = "overview",
        loaded_ids: list[str] | tuple[str, ...] = (),
        append: bool = False,
        limit: int = 45,
    ) -> dict[str, Any]:
        """Return table rows in priority order for a batch-loaded table.

        Rows hold the first batch and every loaded flow, plus the next batch when `append` is set.
        The `strip` mode returns all favorites separately, the only entries with a preview.
        """
        split = sort_mode == "strip"
        flows = self.list_flow_summaries(
            favorite_ids, sort_mode=sort_mode, preview_ids=set(favorite_ids) if split else set()
        )
        favorites = [f for f in flows if f["is_favorite"]] if split else []
        table = [f for f in flows if not f["is_favorite"]] if split else flows
        shown = {f["id"] for f in table[:limit]} | set(loaded_ids)
        if append:
            unseen = [f["id"] for f in table if f["id"] not in shown]
            shown.update(unseen[:limit])
        return {
            "favorites": favorites,
            "rows": [f for f in table if f["id"] in shown],
            "total": len(table),
        }

    def get_flow_detail(
        self,
        flow_id: str,
        *,
        version: int | None = None,
        compare_to: int | None = None,
        favorite_ids: list[str] | tuple[str, ...] = (),
    ) -> dict[str, Any]:
        """Return full flow detail payload for CLI and `/flows/{id}` interactive rendering."""
        flow = self._require_flow(flow_id)
        target_version = version if version is not None else flow.current_version
        ver = self._get_version(flow, target_version)
        spec_map, spec_edges, bindings_by_spec, _ = self._current_graph_state()

        sync = self.compute_sync_report(flow, ver)
        hierarchy = build_cluster_hierarchy(
            ver.nodes,
            ver.edges,
            spec_map,
            spec_edges,
            node_sync=sync["node_sync"],
            node_specs_view=sync["node_specs_view"],
        )
        visible_spec_ids = set(sync["spec_diffs"])
        comparison = None
        if compare_to is not None:
            other = self._get_version(flow, compare_to)
            comparison = build_flow_comparison(ver, other, spec_map, spec_edges)
            visible_spec_ids |= {sid for node in other.nodes for sid in node.spec_ids}
        spec_cards = self._build_spec_cards(visible_spec_ids, sync, spec_map, bindings_by_spec)
        macro = hierarchy["levels"][0] if hierarchy["levels"] else {"nodes": [], "edges": []}

        return {
            "id": flow.id,
            "title": flow.title,
            "description": flow.description,
            "revision": flow.revision,
            "current_version": flow.current_version,
            "selected_version": target_version,
            "created_at": flow.created_at,
            "updated_at": flow.updated_at,
            "is_favorite": flow.id in set(favorite_ids),
            "versions": [
                {
                    "version": v.version,
                    "created_at": v.created_at,
                    "actor": v.actor,
                    "summary": v.summary,
                    "node_count": len(v.nodes),
                    "edge_count": len(v.edges),
                }
                for v in sorted(flow.versions, key=lambda item: item.version, reverse=True)
            ],
            "tracked_roots": ver.tracked_roots,
            "sync": sync,
            "comparison": comparison,
            "hierarchy": hierarchy,
            "spec_cards": spec_cards,
            "preview_svg": render_flow_preview_svg(
                flow.title, macro, is_out_of_sync=sync["is_out_of_sync"]
            ),
        }

    def benchmark_flow(self, flow_id: str) -> dict[str, Any]:
        """Run clustering weight-profile benchmark on a stored Project Flow."""
        flow = self._require_flow(flow_id)
        ver = self._get_version(flow, flow.current_version)
        spec_map, spec_edges, _, _ = self._current_graph_state()
        result = benchmark_weight_profiles(ver.nodes, ver.edges, spec_map, spec_edges)
        return {
            "flow_id": flow.id,
            "title": flow.title,
            "default_profile": next(iter(BENCHMARK_PROFILES)),
            **result,
        }
