"""Generalized Human-in-the-Loop (HITL) Approval & Notification Service."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from groundcontrol.config.project.defaults import APPROVAL_GATED
from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalDiffEntry,
    ApprovalImpact,
    ApprovalRequest,
    ApprovalResolution,
    ApprovalSource,
    ApprovalStatus,
    ApprovalTrigger,
    NotificationEvent,
)
from groundcontrol.services.activity import applying
from groundcontrol.storage.repository import SpecRepository

OperationHandler = Callable[[ApprovalRequest, str | None, str], dict[str, Any]]
RevisionResolver = Callable[[str], int | None]
ApprovalListener = Callable[[ApprovalRequest], None]

DISMISS = "dismiss"
CONFLICT = "spec.conflict"
# The earlier request and the Todo that new requests refer to, per thread and task.
_LINKS: ContextVar[tuple[str | None, str | None]] = ContextVar("approval_links", default=(None, None))


class ApprovalError(RuntimeError):
    """Raised when an approval operation cannot proceed."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ApprovalService:
    """Manages pending proposals, notifications, staleness checks, and delegated execution."""

    def __init__(self, repo: SpecRepository) -> None:
        self.repo = repo
        self._executors: dict[str, OperationHandler] = {}
        self._rejection_handlers: dict[str, Callable[[ApprovalRequest, str, str], None]] = {}
        self._revision_resolvers: list[RevisionResolver] = []
        self._approved_listeners: list[ApprovalListener] = []

    def register_executor(self, operation: str, handler: OperationHandler) -> None:
        """Register the owning domain service callback for an approved operation."""
        self._executors[operation] = handler

    def register_rejection_handler(
        self, operation: str, handler: Callable[[ApprovalRequest, str, str], None]
    ) -> None:
        """Register a callback invoked when an approval for `operation` is rejected or needs changes."""
        self._rejection_handlers[operation] = handler

    def register_revision_resolver(self, resolver: RevisionResolver) -> None:
        """Register a revision lookup callback used by anti-stale freshness checks."""
        self._revision_resolvers.append(resolver)

    def register_approved_listener(self, listener: ApprovalListener) -> None:
        """Register a callback invoked after a pending approval is approved and persisted."""
        self._approved_listeners.append(listener)

    def is_gated(self, category: ApprovalCategory) -> bool:
        cfg = self.repo.load_config()
        return cfg.approval_modes.get(category.value, APPROVAL_GATED) == APPROVAL_GATED

    # --- Notifications ---

    def emit_notification(
        self,
        *,
        kind: str,
        severity: str,
        title: str,
        message: str = "",
        approval_id: str | None = None,
        entity_id: str | None = None,
        run_id: str | None = None,
    ) -> NotificationEvent:
        with self.repo.exclusive():
            notif = NotificationEvent(
                id=self.repo.next_notification_id(),
                kind=kind,
                severity=severity,
                title=title,
                message=message,
                approval_id=approval_id,
                entity_id=entity_id,
                run_id=run_id,
            )
            self.repo.save_notification(notif)
        return notif

    def list_notifications(self, *, unread_only: bool = False) -> list[NotificationEvent]:
        items = self.repo.list_notifications()
        return [n for n in items if not n.read] if unread_only else items

    def mark_notification_read(self, notification_id: str) -> NotificationEvent | None:
        notif = self.repo.get_notification(notification_id)
        if notif is None:
            return None
        notif.read = True
        self.repo.save_notification(notif)
        return notif

    def mark_all_notifications_read(self) -> int:
        count = 0
        for notif in self.repo.list_notifications():
            if not notif.read:
                notif.read = True
                self.repo.save_notification(notif)
                count += 1
        return count

    def mark_entity_notifications_read(self, kind: str, entity_id: str) -> None:
        """Clear the unread alerts of one kind about an entity that no longer needs attention."""
        for notif in self.repo.list_notifications():
            if not notif.read and notif.kind == kind and notif.entity_id == entity_id:
                notif.read = True
                self.repo.save_notification(notif)

    def _mark_request_notifications_read(self, approval_id: str) -> None:
        """Automatically clear unread `approval_requested` alerts once the request is resolved."""
        for notif in self.repo.list_notifications():
            if not notif.read and notif.kind == "approval_requested" and notif.approval_id == approval_id:
                notif.read = True
                self.repo.save_notification(notif)

    # --- Approval Lifecycle ---

    @contextmanager
    def linked(self, *, revises: str | None = None, todo_id: str | None = None) -> Iterator[None]:
        """Refer every request created inside this block to the one it revises and the Todo it serves."""
        if revises and self.repo.get_approval(revises) is None:
            raise ApprovalError("NOT_FOUND", f"Approval request '{revises}' not found.")
        token = _LINKS.set((revises or None, todo_id or None))
        try:
            yield
        finally:
            _LINKS.reset(token)

    def _require_shared_target(self, revises: str, targets: list[str]) -> None:
        earlier = self.repo.get_approval(revises)
        if earlier is None or not set(earlier.action.target_ids) & set(targets):
            raise ApprovalError(
                "VALIDATION_ERROR", f"Approval '{revises}' has no target in common with this proposal."
            )

    def create_request(
        self,
        *,
        category: ApprovalCategory,
        title: str,
        rationale: str,
        action: ApprovalAction,
        diff: ApprovalDiff,
        impact: ApprovalImpact | None = None,
        source: ApprovalSource | None = None,
        trigger: ApprovalTrigger | None = None,
    ) -> ApprovalRequest:
        revises, todo_id = _LINKS.get()
        source = source or ApprovalSource()
        source.todo_id = source.todo_id or todo_id
        with self.repo.exclusive():
            if revises:
                self._require_shared_target(revises, action.target_ids)
            req = ApprovalRequest(
                id=self.repo.next_approval_id(),
                category=category,
                status=ApprovalStatus.pending,
                title=title,
                rationale=rationale,
                action=action,
                diff=diff,
                impact=impact or ApprovalImpact(),
                revises=revises,
                source=source,
                trigger=trigger or ApprovalTrigger(),
            )
            self.repo.save_approval(req)
        self.emit_notification(
            kind="approval_requested",
            severity="action_required",
            title=f"Approval required: {req.title}",
            message=rationale or f"Request {req.id} ({req.category.value}) is awaiting review.",
            approval_id=req.id,
            entity_id=action.target_ids[0] if action.target_ids else None,
        )
        return req

    def submit_suggestion(
        self,
        *,
        title: str,
        problem: str,
        proposal: str,
        category: str = "dx",
        entity_id: str | None = None,
        task_id: str | None = None,
        request_approval: bool = False,
    ) -> dict[str, Any]:
        """Emit an agent DX/improvement suggestion to the frontend notification center (and optionally approval queue)."""
        tagged_title = f"[Suggestion/{category}] {title}"
        if request_approval:
            req = self.create_request(
                category=ApprovalCategory.agent_decision_request,
                title=tagged_title,
                rationale=f"Problem:\n{problem}\n\nProposal:\n{proposal}",
                action=ApprovalAction(
                    operation="agent.decision",
                    target_ids=[entity_id] if entity_id else [],
                    payload={
                        "category": category,
                        "problem": problem,
                        "proposal": proposal,
                        "default_option": "implement",
                    },
                ),
                diff=ApprovalDiff(
                    format="structured_fields",
                    entries=[
                        ApprovalDiffEntry(
                            entity_id=entity_id or "REPO",
                            entity_kind="improvement",
                            entity_title=title,
                            before={"current_friction": problem},
                            after={"proposed_improvement": proposal},
                        )
                    ],
                    options=[
                        {
                            "id": "implement",
                            "label": "Approve implementation",
                            "description": "Proceed with implementing this improvement.",
                        },
                        {
                            "id": "backlog",
                            "label": "Defer to backlog",
                            "description": "Keep recorded for a future iteration.",
                        },
                        {
                            "id": "dismiss",
                            "label": "Dismiss",
                            "description": "Do not pursue this change.",
                        },
                    ],
                ),
                source=ApprovalSource(actor="agent", task_id=task_id, command="suggest"),
                trigger=ApprovalTrigger(
                    policy="advisory",
                    policy_source=f"agent_suggestion:{category}",
                    reason="Agent-submitted improvement proposal",
                ),
            )
            return {
                "status": "pending_approval",
                "approval_id": req.id,
                "category": category,
                "title": tagged_title,
            }

        notif = self.emit_notification(
            kind="agent_suggestion",
            severity="info",
            title=tagged_title,
            message=f"Problem: {problem} | Proposal: {proposal}",
            entity_id=entity_id,
        )
        return {
            "status": "notified",
            "notification_id": notif.id,
            "category": category,
            "title": tagged_title,
        }

    def list_requests(
        self,
        *,
        status: ApprovalStatus | None = None,
        category: ApprovalCategory | None = None,
        task_id: str | None = None,
        entity_id: str | None = None,
    ) -> list[ApprovalRequest]:
        result: list[ApprovalRequest] = []
        for req in self.repo.list_approvals():
            if status and req.status != status:
                continue
            if category and req.category != category:
                continue
            if task_id and req.source.task_id != task_id:
                continue
            if entity_id and entity_id not in req.action.target_ids:
                continue
            result.append(req)
        return result

    def get_request(self, approval_id: str) -> ApprovalRequest | None:
        return self.repo.get_approval(approval_id)

    def pending_count(self) -> int:
        return sum(1 for r in self.repo.list_approvals() if r.status == ApprovalStatus.pending)

    def _current_revision(self, target_id: str) -> int | None:
        for resolver in self._revision_resolvers:
            rev = resolver(target_id)
            if rev is not None:
                return rev
        return None

    def check_freshness(self, approval_id: str, *, record: bool = True) -> dict[str, Any]:
        """Verify all expected revisions against current entity revisions via registered resolvers.

        A pending request with a conflict is marked stale, unless `record` is false.
        """
        req = self.repo.get_approval(approval_id)
        if req is None:
            return {"fresh": False, "conflicts": [f"Approval {approval_id} not found."]}

        conflicts: list[str] = []
        for target_id, expected_rev in req.action.expected_revisions.items():
            current = self._current_revision(target_id)
            if current is None:
                conflicts.append(f"Target {target_id} no longer exists.")
            elif current != expected_rev:
                conflicts.append(
                    f"Entity {target_id}: expected revision {expected_rev}, current is {current}."
                )

        fresh = len(conflicts) == 0
        if record and not fresh and req.status == ApprovalStatus.pending:
            req.status = ApprovalStatus.stale
            self.repo.save_approval(req)
            self._mark_request_notifications_read(req.id)
        return {"fresh": fresh, "conflicts": conflicts, "status": req.status.value}

    def _require_pending(self, approval_id: str, action_verb: str) -> ApprovalRequest:
        req = self.repo.get_approval(approval_id)
        if req is None:
            raise ApprovalError("NOT_FOUND", f"Approval request '{approval_id}' not found.")
        if req.status != ApprovalStatus.pending:
            raise ApprovalError(
                "INVALID_STATE",
                f"Approval '{approval_id}' is '{req.status.value}', cannot {action_verb}.",
            )
        return req

    def approve(
        self,
        approval_id: str,
        *,
        note: str = "",
        selected_option: str | None = None,
        selected_ids: Iterable[str] = (),
        decided_by: str = "user",
    ) -> ApprovalRequest:
        """Approve a pending request, verify freshness, and delegate execution to its owner.

        Dismissing a suggestion is a refusal: it is recorded as rejected and applies nothing (S022).
        """
        with self.repo.exclusive():
            req = self._require_pending(approval_id, "approve")
            offered = {str(option.get("id")): option for option in req.diff.options}
            if selected_option is not None and selected_option not in offered:
                names = ", ".join(sorted(offered)) or "none"
                raise ApprovalError(
                    "VALIDATION_ERROR", f"{approval_id} does not offer '{selected_option}'. Options: {names}."
                )
            chosen = offered.get(selected_option or "", {})
            selected = self._checked_choice(req, chosen, note, selected_ids)
            if chosen.get("refuses"):
                return self.reject(approval_id, reason=note, decided_by=decided_by, selected_option=selected_option)
            if req.action.operation == "agent.decision" and selected_option == DISMISS:
                return self._decline(
                    approval_id,
                    ApprovalStatus.rejected,
                    note or "Dismissed.",
                    decided_by=decided_by,
                    selected_option=DISMISS,
                )
            freshness = self.check_freshness(approval_id)
            if not freshness["fresh"]:
                raise ApprovalError(
                    "REVISION_CONFLICT",
                    "Proposal is stale: " + "; ".join(freshness["conflicts"]),
                )

            req.resolution = ApprovalResolution(
                decision=ApprovalStatus.approved,
                decided_by=decided_by,
                note=note,
                selected_option=selected_option,
                selected_ids=selected,
            )
            with applying(req.id):
                req.resolution.execution_result = self._dispatch(req, selected_option=selected_option, note=note)
            req.status = ApprovalStatus.approved
            self.repo.save_approval(req)
        self._mark_request_notifications_read(req.id)
        self.emit_notification(
            kind="approval_resolved",
            severity="info",
            title=f"Approved: {req.title}",
            message=note or f"Request {req.id} has been approved and applied.",
            approval_id=req.id,
            entity_id=req.action.target_ids[0] if req.action.target_ids else None,
        )
        for listener in self._approved_listeners:
            listener(req)
        return req

    def reject(
        self,
        approval_id: str,
        *,
        reason: str,
        decided_by: str = "user",
        selected_option: str | None = None,
    ) -> ApprovalRequest:
        """Refuse a pending request. The agent reads the reason, so it is mandatory."""
        return self._decline(
            approval_id,
            ApprovalStatus.rejected,
            self._require_text(reason, "a reason"),
            decided_by=decided_by,
            selected_option=selected_option,
        )

    def _checked_choice(
        self, req: ApprovalRequest, chosen: dict[str, Any], note: str, selected_ids: Iterable[str]
    ) -> list[str]:
        """Check what a choice asks for: a text, or some of the items that it offers."""
        if req.action.operation == CONFLICT and not chosen:
            names = ", ".join(str(option["id"]) for option in req.diff.options)
            raise ApprovalError("VALIDATION_ERROR", f"Choose one decision for this conflict: {names}.")
        selected = list(dict.fromkeys(selected_ids))
        choices = chosen.get("choices") or []
        if unknown := [item for item in selected if item not in choices]:
            raise ApprovalError("VALIDATION_ERROR", f"This decision does not offer {', '.join(unknown)}.")
        if choices and not selected:
            raise ApprovalError(
                "VALIDATION_ERROR", f"Select at least one specification to change: {', '.join(choices)}."
            )
        if chosen.get("needs_text"):
            self._require_text(note, "what must change")
        return selected

    def request_changes(
        self,
        approval_id: str,
        *,
        feedback: str,
        decided_by: str = "user",
    ) -> ApprovalRequest:
        """Return a pending request to the agent with what to change."""
        request = self.repo.get_approval(approval_id)
        if request is not None and request.action.operation == CONFLICT:
            raise ApprovalError(
                "VALIDATION_ERROR", "A conflict has three decisions. Reject the new text and write the reason."
            )
        text = self._require_text(feedback, "what to change")
        return self._decline(approval_id, ApprovalStatus.changes_requested, text, decided_by=decided_by)

    @staticmethod
    def _require_text(text: str, what: str) -> str:
        if not text.strip():
            raise ApprovalError("VALIDATION_ERROR", f"Write {what}: the agent reads this text.")
        return text.strip()

    def _decline(
        self,
        approval_id: str,
        decision: ApprovalStatus,
        note: str,
        *,
        decided_by: str,
        selected_option: str | None = None,
    ) -> ApprovalRequest:
        """Record a decision that applies nothing and wakes no approval listener."""
        rejected = decision == ApprovalStatus.rejected
        with self.repo.exclusive():
            req = self._require_pending(approval_id, "reject" if rejected else "request changes")
            req.status = decision
            req.resolution = ApprovalResolution(
                decision=decision, decided_by=decided_by, note=note, selected_option=selected_option
            )
            self.repo.save_approval(req)
        self._mark_request_notifications_read(req.id)
        handler = self._rejection_handlers.get(req.action.operation)
        if handler is not None:
            handler(req, decision.value, note)
        self.emit_notification(
            kind="approval_resolved",
            severity="warning" if rejected else "info",
            title=f"{'Rejected' if rejected else 'Changes requested'}: {req.title}",
            message=note,
            approval_id=req.id,
            entity_id=req.action.target_ids[0] if req.action.target_ids else None,
        )
        return req

    def wait_for_resolution(
        self,
        approval_id: str,
        *,
        timeout_seconds: float = 300.0,
        poll_interval: float = 0.5,
    ) -> ApprovalRequest:
        """Block until the approval leaves `pending` or timeout expires."""
        deadline = time.monotonic() + timeout_seconds
        while True:
            req = self.repo.get_approval(approval_id)
            if req is None:
                raise ApprovalError("NOT_FOUND", f"Approval request '{approval_id}' not found.")
            if req.status != ApprovalStatus.pending or time.monotonic() >= deadline:
                return req
            time.sleep(poll_interval)

    def _dispatch(
        self,
        req: ApprovalRequest,
        *,
        selected_option: str | None,
        note: str,
    ) -> dict[str, Any]:
        handler = self._executors.get(req.action.operation)
        if handler is not None:
            try:
                return handler(req, selected_option, note)
            except KeyError as exc:
                raise ApprovalError("NOT_FOUND", str(exc)) from exc
            except ValueError as exc:
                raise ApprovalError("INVALID_STATE", f"The change cannot be applied: {exc}") from exc
        return {"operation": req.action.operation, "applied": True, "payload": req.action.payload}
