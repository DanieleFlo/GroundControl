"""Persistent agent instruction service: CRUD, scoped querying, and approval gating."""

from __future__ import annotations

from typing import Any

from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalDiffEntry,
    ApprovalSource,
    ApprovalTrigger,
    InstructionPriority,
    InstructionRecord,
    NodeStatus,
    PolicyMode,
    utc_now,
)
from groundcontrol.services.approvals import ApprovalService
from groundcontrol.storage.repository import SpecRepository

_PRIORITY_ORDER: dict[InstructionPriority, int] = {
    InstructionPriority.required: 0,
    InstructionPriority.preference: 1,
    InstructionPriority.suggestion: 2,
}


class InstructionService:
    """Owns persistent repository instructions and contextual instruction queries."""

    def __init__(self, repo: SpecRepository, approvals: ApprovalService) -> None:
        self.repo = repo
        self.approvals = approvals

    def list_instructions(self) -> list[InstructionRecord]:
        return self.repo.list_instructions()

    def get_instruction(self, inst_id: str) -> InstructionRecord | None:
        return self.repo.get_instruction(inst_id)

    def create_instruction(
        self,
        *,
        instruction: str,
        category: str = "best_practice",
        scope: dict[str, Any] | None = None,
        stages: list[str] | None = None,
        priority: InstructionPriority = InstructionPriority.required,
        reason: str = "",
        policy: PolicyMode = PolicyMode.mutable,
        inst_id: str | None = None,
    ) -> InstructionRecord:
        with self.repo.exclusive():
            if inst_id and self.repo.get_instruction(inst_id) is not None:
                raise ValueError(f"Instruction '{inst_id}' already exists.")
            record = InstructionRecord(
                id=inst_id or self.repo.next_instruction_id(),
                category=category,
                scope=scope or {},
                stages=stages or [],
                priority=priority,
                instruction=instruction,
                reason=reason,
                policy=policy,
            )
            self.repo.save_instruction(record)
        self.repo.rebuild_index()
        return record

    def update_instruction(
        self,
        inst_id: str,
        patch: dict[str, Any],
        *,
        rationale: str = "",
        task_id: str | None = None,
    ) -> dict[str, Any]:
        """Update an instruction, gating via ApprovalService if protected."""
        inst = self.repo.get_instruction(inst_id)
        if inst is None:
            raise ValueError(f"Instruction '{inst_id}' not found.")

        needs_gate = inst.policy in (
            PolicyMode.approval_required,
            PolicyMode.immutable,
        ) and self.approvals.is_gated(ApprovalCategory.process_modification)
        if needs_gate:
            before = inst.model_dump(
                mode="json",
                include={"category", "scope", "stages", "priority", "instruction", "reason", "policy", "status"},
            )
            after = {**before, **patch}
            req = self.approvals.create_request(
                category=ApprovalCategory.process_modification,
                title=f"Update instruction {inst.id}",
                rationale=rationale or f"Agent proposed updating protected instruction {inst.id}.",
                action=ApprovalAction(
                    operation="instruction.update",
                    target_ids=[inst.id],
                    expected_revisions={inst.id: inst.revision},
                    payload=patch,
                ),
                diff=ApprovalDiff(
                    format="structured_fields",
                    entries=[
                        ApprovalDiffEntry(
                            entity_id=inst.id,
                            entity_kind="instruction",
                            entity_title=inst.instruction[:80],
                            before=before,
                            after=after,
                        )
                    ],
                ),
                source=ApprovalSource(actor="agent", task_id=task_id, command="instructions.update"),
                trigger=ApprovalTrigger(
                    policy=inst.policy.value,
                    policy_source=inst.id,
                    reason="Protected repository instruction",
                ),
            )
            return {"status": "pending_approval", "approval_id": req.id, "id": inst.id}

        res = self.execute_instruction_update(inst.id, patch)
        return {"status": "applied", **res}

    def execute_instruction_update(self, inst_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        inst = self.repo.get_instruction(inst_id)
        if inst is None:
            raise KeyError(f"Instruction '{inst_id}' not found.")
        for key in ("instruction", "reason", "category", "scope", "stages"):
            if key in patch:
                setattr(inst, key, patch[key])
        if "policy" in patch:
            inst.policy = PolicyMode(patch["policy"])
        if "status" in patch:
            inst.status = NodeStatus(patch["status"])
        if "priority" in patch:
            inst.priority = InstructionPriority(patch["priority"])
        inst.revision += 1
        inst.updated_at = utc_now()
        self.repo.save_instruction(inst)
        self.repo.rebuild_index()
        return {"operation": "instruction.update", "id": inst.id, "revision": inst.revision}

    def query_instructions(
        self,
        *,
        language: str | None = None,
        stage: str | None = None,
        component: str | None = None,
        category: str | None = None,
    ) -> list[InstructionRecord]:
        items = [i for i in self.repo.list_instructions() if i.status == NodeStatus.active]
        matched: list[InstructionRecord] = []
        for inst in items:
            if category and inst.category != category:
                continue
            inst_lang = inst.scope.get("language")
            if language and inst_lang and inst_lang.lower() != language.lower():
                continue
            inst_comp = inst.scope.get("component")
            if component and inst_comp and component.lower() not in str(inst_comp).lower():
                continue
            if stage and inst.stages and stage not in inst.stages:
                continue
            matched.append(inst)
        return sorted(matched, key=lambda i: (_PRIORITY_ORDER[i.priority], i.id))

    def required_guide_rules(self) -> list[str]:
        return [
            i.instruction
            for i in self.repo.list_instructions()
            if i.status == NodeStatus.active and i.priority == InstructionPriority.required
        ]
