"""Specification node & edge service: CRUD, patch preview/apply, batch apply, and cleanup."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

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
    HeldChange,
    NodeHistoryEntry,
    NodeKind,
    NodeStatus,
    PolicyConfig,
    PolicyMode,
    SpecEdge,
    SpecNode,
    utc_now,
)
from groundcontrol.ir.spec_schema import (
    SPEC_SCHEMA_VERSION,
    SPEC_STRICT_KINDS,
    validate_node_payload,
)
from groundcontrol.services.approvals import ApprovalService
from groundcontrol.services.binding import BindingService
from groundcontrol.services.graph import POLICY_RANK, GraphService
from groundcontrol.services.reviews import CONFLICT_CHANGE, ReviewService, text_hash
from groundcontrol.storage.repository import SpecRepository

_KIND_PREFIXES: dict[NodeKind, str] = {
    NodeKind.project: "PRJ",
    NodeKind.domain: "DOM",
    NodeKind.module: "MOD",
    NodeKind.component: "CMP",
    NodeKind.decision: "DEC",
    NodeKind.formal_model: "FM",
    NodeKind.theorem: "THM",
    NodeKind.test: "TST",
}
_PATCH_KEYS = ("title", "status", "scope", "policy", "payload", "replace_payload")


def _solves(disputed_by: str) -> str:
    return f"You asked for this change to solve the conflict with {disputed_by}"


def _checked_patch(patch: dict[str, Any]) -> dict[str, Any]:
    """Copy a node patch, rejecting keys that would otherwise be ignored."""
    if not isinstance(patch, dict):
        raise ValueError("INVALID_SCHEMA: A node patch must be a JSON object.")
    for key, expected in (("title", str), ("scope", str), ("payload", dict)):
        if key in patch and not isinstance(patch[key], expected):
            name = "a string" if expected is str else "a JSON object"
            raise ValueError(f"INVALID_SCHEMA: Patch key '{key}' must be {name}.")
    unknown = sorted(set(patch) - set(_PATCH_KEYS))
    if unknown:
        raise ValueError(
            f"INVALID_SCHEMA: Unknown patch keys: {', '.join(unknown)}. "
            f"Accepted keys: {', '.join(_PATCH_KEYS)}. Put specification fields under 'payload'."
        )
    return dict(patch)


def _as_requirement(proposal: str) -> str:
    """Keep a proposal that has an RFC 2119 keyword, or else turn it into a SHALL statement."""
    if re.search(r"\b(SHALL NOT|MUST NOT|SHALL|MUST|SHOULD NOT|SHOULD|MAY)\b", proposal):
        return proposal
    clause = proposal[0].lower() + proposal[1:] if len(proposal) > 1 else proposal
    return f"The system SHALL {clause}."


class SpecificationService:
    """Owns specification node and edge lifecycle, semantic hashing, and approval gating."""

    def __init__(
        self,
        repo: SpecRepository,
        graph: GraphService,
        bindings: BindingService,
        approvals: ApprovalService,
        reviews: ReviewService,
    ) -> None:
        self.repo = repo
        self.graph = graph
        self.bindings = bindings
        self.approvals = approvals
        self.reviews = reviews

    @staticmethod
    def node_semantic_hash(node: SpecNode) -> str:
        """Compute deterministic semantic hash of a specification node."""
        return text_hash(node)

    @staticmethod
    def snapshot_node_fields(node: SpecNode) -> dict[str, Any]:
        """Extract comparable fields of a SpecNode for Before/After diffs."""
        return {
            "title": node.title,
            "status": node.status.value,
            "scope": node.scope,
            "policy": node.policy.model_dump(mode="json"),
            "payload": node.payload,
        }

    @classmethod
    def preview_node_patch(
        cls, node: SpecNode, patch: dict[str, Any]
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Return (before, after) dictionaries for a node update patch without mutating node."""
        before = cls.snapshot_node_fields(node)
        replace_payload = bool(patch.get("replace_payload", False))
        new_payload = (
            dict(patch["payload"])
            if replace_payload and isinstance(patch.get("payload"), dict)
            else (
                {**node.payload, **patch["payload"]}
                if isinstance(patch.get("payload"), dict)
                else node.payload
            )
        )
        after = {
            "title": patch.get("title", node.title),
            "status": patch.get("status", node.status.value),
            "scope": patch.get("scope", node.scope),
            "policy": (
                PolicyConfig.model_validate(patch["policy"]).model_dump(mode="json")
                if "policy" in patch
                else node.policy.model_dump(mode="json")
            ),
            "payload": new_payload,
        }
        return before, after

    @staticmethod
    def _review_requirements(node: SpecNode, after: dict[str, Any]) -> bool:
        """Expose lost or edited obligations, including legacy lists such as grounding_ux_requirements."""
        if node.kind not in SPEC_STRICT_KINDS or node.status != NodeStatus.active:
            return False
        payload = after["payload"]
        destinations = [r for r in (payload.get("requirements") or []) if isinstance(r, dict)]
        changes = []
        for field, clauses in node.payload.items():
            if not ("requirement" in field.lower() or field in {
                "constraints", "acceptance_criteria", "scenarios", "preconditions", "postconditions"
            }):
                continue
            remaining = payload.get(field)
            for index, clause in enumerate(clauses if isinstance(clauses, list) else [clauses]):
                if clause in (remaining if isinstance(remaining, list) else [remaining]):
                    continue
                old_id = clause.get("id") if isinstance(clause, dict) else None
                text = clause.get("statement") if isinstance(clause, dict) else clause
                matches = [r.get("id") for r in destinations if
                           (old_id and old_id == r.get("id")) or (text and text == r.get("statement"))]
                changes.append({"source": f"{field}[{index}]", "clause": clause,
                                "destination_ids": matches})
        if changes:
            after["requirement_review"] = changes
        return bool(changes)

    @staticmethod
    def _review_reason(rationale: str) -> str:
        """Require the agent's own words. The page adds the warning about lost obligations itself (S005)."""
        if not rationale.strip():
            raise ValueError("Provide a rationale for removed or changed requirements. "
                             "Use --dry-run to review the affected clauses.")
        return rationale.strip()

    @staticmethod
    def apply_patch_in_memory(
        node: SpecNode,
        patch: dict[str, Any],
        *,
        approval_id: str | None = None,
        note: str = "",
    ) -> SpecNode:
        """Apply a structured patch to a SpecNode and record prior state in `history`."""
        node.history.append(
            NodeHistoryEntry(
                revision=node.revision,
                title=node.title,
                status=node.status,
                policy=node.policy.model_copy(deep=True),
                payload=dict(node.payload),
                approval_id=approval_id,
                note=note,
            )
        )
        if "title" in patch:
            node.title = str(patch["title"])
        if "status" in patch:
            node.status = NodeStatus(patch["status"])
        if "scope" in patch:
            node.scope = str(patch["scope"])
        if "policy" in patch:
            node.policy = PolicyConfig.model_validate(patch["policy"])
        if "payload" in patch and isinstance(patch["payload"], dict):
            if patch.get("replace_payload"):
                node.payload = dict(patch["payload"])
            else:
                node.payload = {**node.payload, **patch["payload"]}
        node.revision += 1
        node.updated_at = utc_now()
        return node

    def list_nodes(self) -> list[SpecNode]:
        return self.repo.list_nodes()

    def get_node(self, node_id: str) -> SpecNode | None:
        return self.repo.get_node(node_id)

    def list_edges(self) -> list[SpecEdge]:
        return self.repo.list_edges()

    def create_node(
        self,
        *,
        kind: NodeKind,
        title: str,
        node_id: str | None = None,
        scope: str = "",
        status: NodeStatus = NodeStatus.active,
        payload: dict[str, Any] | None = None,
        policy: PolicyConfig | None = None,
        parent_id: str | None = None,
        provenance: str = "agent",
        strict_schema: bool = False,
        linked_ids: Iterable[str] = (),
        paths: Iterable[str] = (),
    ) -> dict[str, Any]:
        """Create a node. Nothing is saved if its parent or one of `linked_ids` does not exist (S066).

        With neighbors it is saved as a draft that waits for its review (S075). `paths` are the files
        that the caller is going to bind.
        """
        with self.repo.exclusive():
            nid = node_id or self.repo.next_node_id(_KIND_PREFIXES.get(kind, "S"))
            if self.repo.get_node(nid) is not None:
                raise ValueError(f"Node '{nid}' already exists.")
            targets = [parent_id] if parent_id else []
            targets += [linked_id for linked_id in linked_ids if linked_id != nid]
            for linked_id in targets:
                if self.repo.get_node(linked_id) is None:
                    raise ValueError(f"Node '{linked_id}' not found. Nothing was created.")
            raw_payload = dict(payload or {})
            if (
                strict_schema or raw_payload.get("spec_schema") == SPEC_SCHEMA_VERSION
            ) and kind in SPEC_STRICT_KINDS:
                raw_payload = validate_node_payload(kind, raw_payload, status=status)
            node = SpecNode(
                id=nid,
                kind=kind,
                title=title,
                scope=scope,
                status=status,
                payload=raw_payload,
                policy=policy or PolicyConfig(),
                provenance=provenance,
            )
            warnings = self.reviews.receive(node, linked_ids=targets, paths=paths)
            self.repo.save_node(node)
            created_edge = None
            if parent_id:
                created_edge = self.add_edge(source=parent_id, target=node.id, edge_type=EdgeType.parent_of)
        self.repo.rebuild_index()
        return {
            "node": node.model_dump(mode="json"),
            "effective_policy": self.graph.resolve_effective_policy(node.id).model_dump(mode="json"),
            "parent_edge": created_edge,
            "warnings": warnings,
        }

    def get_node_detail(self, node_id: str) -> dict[str, Any] | None:
        with self.repo.one_reading():
            return self._node_detail(node_id)

    def _node_detail(self, node_id: str) -> dict[str, Any] | None:
        node = self.repo.get_node(node_id)
        if node is None:
            return None
        edges = self.repo.list_edges()
        bindings = [b for b in self.bindings.list_bindings() if b.spec_id == node_id]
        pending_approvals = [
            a.model_dump(mode="json")
            for a in self.approvals.list_requests(entity_id=node_id)
            if a.status.value == "pending"
        ]
        return {
            "node": node.model_dump(mode="json"),
            "effective_policy": self.graph.resolve_effective_policy(node_id).model_dump(mode="json"),
            "ancestors": self.graph.ancestors(node_id),
            "children": self.graph.children_of(node_id),
            "outgoing_edges": [e.model_dump(mode="json") for e in edges if e.source == node_id],
            "incoming_edges": [e.model_dump(mode="json") for e in edges if e.target == node_id],
            "bindings": [b.model_dump(mode="json") for b in bindings],
            "pending_approvals": pending_approvals,
            "neighbor_review": self.reviews.describe(node_id),
        }

    def update_node(
        self,
        node_id: str,
        patch: dict[str, Any],
        *,
        expected_revision: int | None = None,
        rationale: str = "",
        task_id: str | None = None,
        dry_run: bool = False,
        bypass_approval: bool = False,
        strict_schema: bool = False,
    ) -> dict[str, Any]:
        node = self.repo.get_node(node_id)
        if node is None:
            raise ValueError(f"Node '{node_id}' not found.")
        if expected_revision is not None and node.revision != expected_revision:
            raise ValueError(
                f"Revision conflict on {node_id}: expected {expected_revision}, current is {node.revision}."
            )

        patch = _checked_patch(patch)
        next_status = NodeStatus(patch["status"]) if "status" in patch else node.status
        if isinstance(patch.get("payload"), dict) and node.kind in SPEC_STRICT_KINDS:
            merged_payload = (
                dict(patch["payload"])
                if patch.get("replace_payload")
                else {**node.payload, **patch["payload"]}
            )
            if (
                strict_schema
                or merged_payload.get("spec_schema") == SPEC_SCHEMA_VERSION
                or node.payload.get("spec_schema") == SPEC_SCHEMA_VERSION
            ):
                normalized = validate_node_payload(node.kind, merged_payload, status=next_status)
                patch["payload"] = normalized
                patch["replace_payload"] = True

        effective_before = self.graph.resolve_effective_policy(node_id)
        new_declared = (
            PolicyConfig.model_validate(patch["policy"]).mode
            if "policy" in patch
            else node.policy.mode
        )
        policy_relaxed = (
            "policy" in patch
            and new_declared != PolicyMode.inherit
            and self.graph.is_policy_relaxed(effective_before.effective, new_declared)
        )
        impact_raw = self.graph.impact_analysis(node_id)
        before, after = self.preview_node_patch(node, patch)
        review = self._review_requirements(node, after)
        diff = ApprovalDiff(
            format="structured_fields",
            entries=[
                ApprovalDiffEntry(
                    entity_id=node.id,
                    entity_kind=node.kind.value,
                    entity_title=node.title,
                    before=before,
                    after=after,
                )
            ],
        )

        changed = before != after
        requires_approval = changed and (
            effective_before.effective in (PolicyMode.approval_required, PolicyMode.immutable)
            or policy_relaxed
        )
        category = (
            ApprovalCategory.formal_modification
            if node.kind in (NodeKind.formal_model, NodeKind.theorem)
            else ApprovalCategory.spec_modification
        )

        if dry_run:
            return {
                "dry_run": True,
                "id": node_id,
                "revision": node.revision,
                "requires_approval": review or (requires_approval and self.approvals.is_gated(category)),
                "effective_policy": effective_before.model_dump(mode="json"),
                "policy_relaxed": policy_relaxed,
                "diff": diff.model_dump(mode="json"),
                "impact": impact_raw,
            }

        if not changed:
            return {"status": "unchanged", "id": node.id, "revision": node.revision, "warnings": []}

        if review:
            rationale = self._review_reason(rationale)
        waits, close = self.reviews.hold(
            node,
            self.apply_patch_in_memory(node.model_copy(deep=True), patch),
            HeldChange(patch=patch, expected_revision=node.revision, rationale=rationale, task_id=task_id),
        )
        if waits:
            return {"status": "review_required", "id": node.id, "revision": node.revision, "warnings": close}
        disputed_by = self.reviews.conflict_over(node.id)
        if (
            review
            or disputed_by
            or (requires_approval and not bypass_approval and self.approvals.is_gated(category))
        ):
            req = self.approvals.create_request(
                category=category,
                title=("Review requirement changes: " if review else "Update ") + f"{node.kind.value} {node.id}: {node.title}",
                rationale=rationale or f"Agent proposed updating protected {node.kind.value} {node.id}.",
                action=ApprovalAction(
                    operation="node.update",
                    target_ids=[node.id],
                    expected_revisions={node.id: node.revision},
                    payload=patch,
                ),
                diff=diff,
                impact=ApprovalImpact(
                    direct=impact_raw["direct"],
                    transitive=impact_raw["transitive"],
                    protected=impact_raw["protected"],
                    invalidated_evidence=impact_raw["invalidated_evidence"],
                    policy_relaxed=policy_relaxed,
                ),
                source=ApprovalSource(actor="agent", task_id=task_id, command="node.update"),
                trigger=ApprovalTrigger(
                    policy=(
                        CONFLICT_CHANGE
                        if disputed_by
                        else "requirement_review" if review else effective_before.effective.value
                    ),
                    policy_source=disputed_by or effective_before.source,
                    reason=(
                        _solves(disputed_by)
                        if disputed_by
                        else "Requirement changes" if review else effective_before.reason
                    ),
                ),
            )
            return {
                "status": "pending_approval",
                "approval_id": req.id,
                "id": node.id,
                "revision": node.revision,
                "effective_policy": effective_before.model_dump(mode="json"),
                "diff": diff.model_dump(mode="json"),
                "message": (
                    f"Modification to {node.id} queued for frontend approval ({req.id})."
                ),
            }

        res = self.execute_node_update(node.id, patch, note=rationale)
        warnings = [*close, *self.reviews.refresh(node_id)]
        if requires_approval:
            warnings.append(
                {
                    "code": "W601",
                    "entity": node.id,
                    "effective_policy": effective_before.effective.value,
                    "source": effective_before.source,
                }
            )
        if policy_relaxed:
            warnings.append({"code": "W603", "entity": node.id, "reason": "GOVERNANCE_POLICY_RELAXED"})
        return {
            "status": "applied",
            "id": res["id"],
            "revision": res["revision"],
            "warnings": warnings,
            "invalidated": impact_raw["invalidated_evidence"],
        }

    def execute_node_update(
        self,
        node_id: str,
        patch: dict[str, Any],
        *,
        approval_id: str | None = None,
        note: str = "",
    ) -> dict[str, Any]:
        """Apply a node update directly (invoked directly or by ApprovalService on consent)."""
        node = self.repo.get_node(node_id)
        if node is None:
            raise KeyError(f"Node '{node_id}' not found.")
        updated = self.apply_patch_in_memory(node, patch, approval_id=approval_id, note=note)
        self.repo.save_node(updated)
        self.repo.rebuild_index()
        return {"operation": "node.update", "id": updated.id, "revision": updated.revision}

    def delete_node(
        self,
        node_id: str,
        *,
        rationale: str = "",
        task_id: str | None = None,
        bypass_approval: bool = False,
    ) -> dict[str, Any]:
        node = self.repo.get_node(node_id)
        if node is None:
            raise ValueError(f"Node '{node_id}' not found.")
        effective = self.graph.resolve_effective_policy(node_id)
        impact_raw = self.graph.impact_analysis(node_id)
        has_dependents = bool(impact_raw["direct"])
        needs_gate = (
            effective.effective in (PolicyMode.approval_required, PolicyMode.immutable)
            or has_dependents
        ) and not self._is_own_draft(node)
        category = (
            ApprovalCategory.spec_modification
            if effective.effective in (PolicyMode.approval_required, PolicyMode.immutable)
            else ApprovalCategory.high_impact_action
        )
        if needs_gate and not bypass_approval and self.approvals.is_gated(category):
            req = self.approvals.create_request(
                category=category,
                title=f"Delete {node.kind.value} {node.id}: {node.title}",
                rationale=rationale or f"Agent requested deletion of {node.id}.",
                action=ApprovalAction(
                    operation="node.delete",
                    target_ids=[node.id],
                    expected_revisions={node.id: node.revision},
                    payload={},
                ),
                diff=ApprovalDiff(
                    format="structured_fields",
                    entries=[
                        ApprovalDiffEntry(
                            entity_id=node.id,
                            entity_kind=node.kind.value,
                            entity_title=node.title,
                            before=self.snapshot_node_fields(node),
                            after={"deleted": True},
                        )
                    ],
                ),
                impact=ApprovalImpact(
                    direct=impact_raw["direct"],
                    transitive=impact_raw["transitive"],
                    protected=impact_raw["protected"],
                    invalidated_evidence=impact_raw["invalidated_evidence"],
                ),
                source=ApprovalSource(actor="agent", task_id=task_id, command="node.delete"),
                trigger=ApprovalTrigger(
                    policy=effective.effective.value,
                    policy_source=effective.source,
                    reason="Protected node or node with dependents",
                ),
            )
            return {"status": "pending_approval", "approval_id": req.id, "id": node.id}

        result = self.execute_node_delete(node_id)
        return {"status": "deleted", **result}

    def _is_own_draft(self, node: SpecNode) -> bool:
        """Tell whether an agent created the node after the last verified run and nothing relies on it (S074)."""
        verified = max((run.timestamp for run in self.repo.list_runs() if run.ok), default=None)
        protects_others = node.policy.mode in (PolicyMode.approval_required, PolicyMode.immutable) or any(
            edge.source == node.id and edge.type == EdgeType.parent_of for edge in self.repo.list_edges()
        )
        return (
            verified is not None
            and node.created_at > verified
            and node.provenance == "agent"
            and not protects_others
        )

    def execute_node_delete(self, node_id: str) -> dict[str, Any]:
        """Delete a node together with its incident edges and attached code bindings."""
        removed_edges = []
        for edge in self.repo.list_edges():
            if edge.source == node_id or edge.target == node_id:
                self.repo.delete_edge(edge.id)
                removed_edges.append(edge.id)
        removed_bindings = self.bindings.delete_for_spec(node_id)
        deleted = self.repo.delete_node(node_id)
        self.repo.delete_review(node_id)
        self.repo.rebuild_index()
        return {
            "operation": "node.delete",
            "id": node_id,
            "deleted": deleted,
            "removed_edges": removed_edges,
            "removed_bindings": removed_bindings,
        }

    def apply_batch(
        self,
        operations: list[dict[str, Any]],
        *,
        rationale: str = "",
        task_id: str | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Apply a batch of node updates atomically, gating if any target is protected."""
        if not operations:
            raise ValueError("Batch operations list cannot be empty.")

        entries: list[ApprovalDiffEntry] = []
        expected_revs: dict[str, int] = {}
        protected_targets: list[str] = []
        policy_relaxed = False
        target_ids: list[str] = []
        staged: dict[str, SpecNode] = {}

        for op in operations:
            if not isinstance(op, dict):
                raise ValueError("Each batch operation must be a JSON object.")
            op_type = op.get("op")
            if op_type != "node.update":
                raise ValueError(f"Unsupported batch op '{op_type}'. Supported: node.update")
            nid = str(op.get("id", ""))
            patch = _checked_patch(op.get("patch", {}))
            # A later operation on the same node builds on the earlier ones.
            node = staged.get(nid) or self.repo.get_node(nid)
            if node is None:
                raise ValueError(f"Node '{nid}' not found.")
            revision = expected_revs.setdefault(nid, node.revision)
            if "expected_revision" in op and revision != int(op["expected_revision"]):
                raise ValueError(
                    f"Revision conflict on {nid}: expected {op['expected_revision']}, current is {revision}."
                )
            next_status = NodeStatus(patch["status"]) if "status" in patch else node.status
            if isinstance(patch.get("payload"), dict) and (
                node.kind in SPEC_STRICT_KINDS or node.kind == NodeKind.decision
            ):
                merged_payload = (
                    dict(patch["payload"])
                    if patch.get("replace_payload")
                    else {**node.payload, **patch["payload"]}
                )
                if (
                    merged_payload.get("spec_schema") == SPEC_SCHEMA_VERSION
                    or node.payload.get("spec_schema") == SPEC_SCHEMA_VERSION
                ):
                    patch["payload"] = validate_node_payload(
                        node.kind, merged_payload, status=next_status
                    )
                    patch["replace_payload"] = True
                    op["patch"] = patch
            target_ids.append(nid)
            before, after = self.preview_node_patch(node, patch)
            self._review_requirements(node, after)
            entries.append(
                ApprovalDiffEntry(
                    entity_id=node.id,
                    entity_kind=node.kind.value,
                    entity_title=node.title,
                    before=before,
                    after=after,
                )
            )
            eff = self.graph.resolve_effective_policy(nid)
            if eff.effective in (PolicyMode.approval_required, PolicyMode.immutable):
                protected_targets.append(nid)
            if "policy" in patch:
                new_pol = PolicyConfig.model_validate(patch["policy"]).mode
                if new_pol != PolicyMode.inherit and self.graph.is_policy_relaxed(
                    eff.effective, new_pol
                ):
                    policy_relaxed = True
            staged[nid] = self.apply_patch_in_memory(node.model_copy(deep=True), patch)

        diff = ApprovalDiff(format="structured_fields", entries=entries)
        review = any("requirement_review" in entry.after for entry in entries)
        disputed_by = next(filter(None, map(self.reviews.conflict_over, target_ids)), None)
        needs_approval = review or bool(disputed_by) or (
            (bool(protected_targets) or policy_relaxed)
            and self.approvals.is_gated(ApprovalCategory.spec_modification)
        )
        if dry_run:
            return {
                "dry_run": True,
                "operations": len(operations),
                "requires_approval": needs_approval,
                "protected_targets": protected_targets,
                "policy_relaxed": policy_relaxed,
                "diff": diff.model_dump(mode="json"),
            }

        if review:
            rationale = self._review_reason(rationale)
        waiting = self._hold_batch(staged, rationale)
        if waiting:
            return {"status": "review_required", "target_ids": target_ids, "warnings": waiting}
        if needs_approval:
            req = self.approvals.create_request(
                category=ApprovalCategory.spec_modification,
                title=f"Batch update ({len(operations)} specs): {', '.join(target_ids[:3])}",
                rationale=rationale
                or f"Atomic batch update touching protected specs: {', '.join(protected_targets)}.",
                action=ApprovalAction(
                    operation="batch.apply",
                    target_ids=target_ids,
                    expected_revisions=expected_revs,
                    payload={"operations": operations},
                ),
                diff=diff,
                impact=ApprovalImpact(
                    direct=target_ids,
                    protected=protected_targets,
                    policy_relaxed=policy_relaxed,
                ),
                source=ApprovalSource(actor="agent", task_id=task_id, command="apply"),
                trigger=ApprovalTrigger(
                    policy=CONFLICT_CHANGE if disputed_by else "approval_required",
                    policy_source=disputed_by
                    or ("requirement_review" if review else (protected_targets or ["policy_relaxation"])[0]),
                    reason=(
                        _solves(disputed_by)
                        if disputed_by
                        else "Requirement changes" if review else "Atomic batch contains protected specifications"
                    ),
                ),
            )
            return {
                "status": "pending_approval",
                "approval_id": req.id,
                "target_ids": target_ids,
            }

        res = self.execute_batch_apply(operations, note=rationale)
        warnings = [warning for nid in staged for warning in self.reviews.refresh(nid)]
        return {"status": "applied", "results": res["results"], "warnings": warnings}

    def _hold_batch(self, staged: dict[str, SpecNode], rationale: str) -> list[dict[str, Any]]:
        """Hold every new text of a batch that has unanswered neighbors, so that nothing is applied."""
        warnings: list[dict[str, Any]] = []
        for nid, proposed in staged.items():
            node = self.repo.get_node(nid)
            patch = {**self.snapshot_node_fields(proposed), "replace_payload": True}
            held = HeldChange(
                patch=patch, expected_revision=node.revision, rationale=rationale, batch=True
            )
            waits, close = self.reviews.hold(node, proposed, held)
            warnings += close if waits else []
        return warnings

    def execute_batch_apply(
        self,
        operations: list[dict[str, Any]],
        *,
        approval_id: str | None = None,
        note: str = "",
    ) -> dict[str, Any]:
        results = []
        staged: dict[str, SpecNode] = {}
        for item in operations:
            nid = str(item["id"])
            node = staged.get(nid) or self.repo.get_node(nid)
            if node is None:
                raise KeyError(f"Node '{nid}' not found during batch apply.")
            updated = self.apply_patch_in_memory(
                node, dict(item.get("patch", {})), approval_id=approval_id, note=note
            )
            staged[nid] = updated
            results.append({"id": updated.id, "revision": updated.revision})
        for updated in staged.values():
            self.repo.save_node(updated)
        self.repo.rebuild_index()
        return {"operation": "batch.apply", "results": results}

    def execute_agent_decision(
        self,
        req: ApprovalRequest,
        selected_option: str | None,
        note: str,
    ) -> dict[str, Any]:
        """Handle approved agent_decision_request: materialize an ungrounded active spec on 'implement' (S022/S023)."""
        choice = selected_option or str(req.action.payload.get("default_option") or "implement")
        spec_id = self._create_proposed_spec(req) if choice == "implement" else None
        return {
            "operation": "agent.decision",
            "selected_option": choice,
            "note": note,
            "created_spec_id": spec_id,
            "grounding": self.graph.node_grounding(spec_id) if spec_id else None,
        }

    def _create_proposed_spec(self, req: ApprovalRequest) -> str:
        """Create an active specification from an approved proposal and return its ID."""
        proposal_data = req.action.payload
        title = req.title.split("] ", 1)[-1].strip() or req.title
        category = str(proposal_data.get("category") or "dx")
        proposal = str(proposal_data.get("proposal") or title).strip()
        problem = str(proposal_data.get("problem") or "").strip()
        payload = validate_node_payload(
            NodeKind.spec,
            {
                "spec_schema": SPEC_SCHEMA_VERSION,
                "intent": proposal,
                "requirements": [
                    {
                        "id": "R01",
                        "pattern": "ubiquitous",
                        "statement": _as_requirement(proposal),
                    }
                ],
                "scenarios": [
                    {
                        "name": f"Approved proposal: {title}",
                        "given": problem
                        or f"a repository governed by GroundControl requiring '{title}'",
                        "when": f"the behavior described by '{title}' is executed",
                        "then": proposal,
                        "and_also": [],
                    }
                ],
                "notes": {
                    "category": category,
                    "problem": problem,
                    "source_approval": req.id,
                },
            },
            status=NodeStatus.active,
        )
        created = self.create_node(
            kind=NodeKind.spec,
            title=title,
            scope=f"groundcontrol.{category}",
            status=NodeStatus.active,
            policy=PolicyConfig(mode=PolicyMode.mutable),
            parent_id=self._proposal_parent(req.action.target_ids),
            payload=payload,
            provenance=f"approval:{req.id}",
        )
        return created["node"]["id"]

    def _proposal_parent(self, target_ids: list[str]) -> str | None:
        """Choose the first existing target, or else the first domain or project."""
        targets = (tid for tid in target_ids if self.get_node(tid) is not None)
        roots = (n.id for n in self.list_nodes() if n.kind in (NodeKind.domain, NodeKind.project))
        return next(targets, None) or next(roots, None)

    def add_edge(
        self,
        *,
        source: str,
        target: str,
        edge_type: EdgeType,
        reason: str = "",
        origin: str = "declared",
    ) -> dict[str, Any]:
        if self.repo.get_node(source) is None:
            raise ValueError(f"Source node '{source}' not found.")
        if self.repo.get_node(target) is None:
            raise ValueError(f"Target node '{target}' not found.")
        if edge_type == EdgeType.parent_of:
            err = self.graph.validate_hierarchy_edge(source, target)
            if err:
                raise ValueError(err)

        with self.repo.exclusive():
            for existing in self.repo.list_edges():
                if existing.source == source and existing.target == target and existing.type == edge_type:
                    return existing.model_dump(mode="json")

            edge = SpecEdge(
                id=self.repo.next_edge_id(),
                source=source,
                target=target,
                type=edge_type,
                reason=reason,
                origin=origin,
            )
            self.repo.save_edge(edge)
        return edge.model_dump(mode="json")

    def remove_edge(
        self, edge_id: str, *, rationale: str = "", task_id: str | None = None
    ) -> dict[str, Any]:
        """Remove an edge, or queue an approval if that would relax any effective policy (S069)."""
        edge = self.repo.get_edge(edge_id)
        if edge is None:
            raise KeyError(f"Edge '{edge_id}' not found.")
        before = self.graph.effective_policies()
        after = self.graph.effective_policies(without_edge=edge_id)
        relaxed = [
            key
            for key, policy in before.items()
            if self.graph.is_policy_relaxed(policy.effective, after[key].effective)
        ]
        category = ApprovalCategory.spec_modification
        if not relaxed or not self.approvals.is_gated(category):
            return self.execute_edge_remove(edge_id)

        nodes = {key: self.get_node(key) for key in relaxed}
        strictest = max((before[key] for key in relaxed), key=lambda p: POLICY_RANK[p.effective])
        req = self.approvals.create_request(
            category=category,
            title=f"Remove edge {edge.id}: {edge.source} {edge.type.value} {edge.target}",
            rationale=rationale or f"Agent requested removal of edge {edge.id}, which relaxes protection.",
            action=ApprovalAction(
                operation="edge.remove",
                target_ids=relaxed,
                expected_revisions={key: node.revision for key, node in nodes.items()},
                payload={"edge_id": edge.id},
            ),
            diff=ApprovalDiff(
                format="structured_fields",
                entries=[
                    ApprovalDiffEntry(
                        entity_id=key,
                        entity_kind=node.kind.value,
                        entity_title=node.title,
                        before={"effective_policy": before[key].effective.value},
                        after={"effective_policy": after[key].effective.value},
                    )
                    for key, node in nodes.items()
                ],
            ),
            source=ApprovalSource(actor="agent", task_id=task_id, command="edge.remove"),
            trigger=ApprovalTrigger(
                policy=strictest.effective.value,
                policy_source=strictest.source,
                reason="Removing the edge relaxes an effective policy",
            ),
        )
        return {"status": "pending_approval", "approval_id": req.id, "id": edge.id, "relaxed": relaxed}

    def execute_edge_remove(self, edge_id: str) -> dict[str, Any]:
        """Delete an edge directly (called at once or by ApprovalService on consent)."""
        if not self.repo.delete_edge(edge_id):
            raise KeyError(f"Edge '{edge_id}' not found.")
        return {"status": "deleted", "operation": "edge.remove", "id": edge_id, "deleted": True}
