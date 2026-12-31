"""Carries out what the author and the user decide about close specifications (S075, S078, S005)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from groundcontrol.config.locales.conflicts import CONFLICT_OPTIONS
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
    NeighborAnswer,
    NeighborReview,
    NeighborVerdict,
    NodeStatus,
    SpecNode,
)
from groundcontrol.services.approvals import CONFLICT, ApprovalService
from groundcontrol.services.neighbors import specification_text
from groundcontrol.services.reviews import ReviewService, review_command, text_hash
from groundcontrol.services.specifications import SpecificationService
from groundcontrol.storage.repository import SpecRepository

_LINKS = {NeighborVerdict.refines: EdgeType.refines, NeighborVerdict.depends: EdgeType.depends_on}


class ReviewDecisionService:
    """Turns the verdicts of a review into an active, discarded or disputed specification."""

    def __init__(
        self,
        repo: SpecRepository,
        reviews: ReviewService,
        specs: SpecificationService,
        approvals: ApprovalService,
    ) -> None:
        self.repo = repo
        self.reviews = reviews
        self.specs = specs
        self.approvals = approvals

    # --- The author ---

    def _node(self, spec_id: str) -> SpecNode:
        node = self.repo.get_node(spec_id)
        if node is None:
            raise ValueError(f"Specification '{spec_id}' not found.")
        return node

    def _reviewed_text(self, review: NeighborReview | None, node: SpecNode) -> SpecNode:
        """Return the specification with its held text, which is the one to compare."""
        if review is None or review.held is None:
            return node
        return self.specs.apply_patch_in_memory(node.model_copy(deep=True), review.held.patch)

    def _refuse_while_the_user_decides(self, review: NeighborReview | None) -> None:
        request = self.repo.get_approval(review.approval_id) if review and review.approval_id else None
        if request and request.status == "pending" and self.approvals.check_freshness(request.id)["fresh"]:
            raise ValueError(f"The user decides about this conflict in {request.id}.")

    def start(self, spec_id: str) -> dict[str, Any]:
        """Return the neighbors to answer, again if a text has changed since they were delivered."""
        node, review = self._node(spec_id), self.repo.get_review(spec_id)
        self._refuse_while_the_user_decides(review)
        waiting = review is not None and review.is_waiting
        if not waiting and (node.status != NodeStatus.active or not self.reviews.covers(node)):
            raise ValueError(f"{spec_id} is not an active specification and waits for no review.")
        if not waiting and self.reviews.is_current(review, node):
            return {"status": "reviewed", "id": spec_id}
        text = self._reviewed_text(review, node)
        found = self.reviews.neighbors.find(self.reviews.neighbors.candidate(text))
        review, warning = self.reviews.ask(
            text,
            found,
            draft=waiting and review.draft,
            held=review.held if waiting else None,
            in_full=True,
        )
        return self._go_on(review, node, warning)

    def _go_on(self, review: NeighborReview, node: SpecNode, warning: dict[str, Any]) -> dict[str, Any]:
        """Ask for the verdicts that are missing, or do what they say when there are all."""
        if not review.is_answered:
            return {"status": "review_required", "id": review.id, "warnings": [warning]}
        return self._act_on(review, node)

    def answer(self, spec_id: str, answers: Iterable[NeighborAnswer]) -> dict[str, Any]:
        """Record the verdicts and do what they ask for."""
        node, review = self._node(spec_id), self.repo.get_review(spec_id)
        self._refuse_while_the_user_decides(review)
        text = self._reviewed_text(review, node)
        if review is None or review.spec_hash != text_hash(text):
            problem = "were never delivered" if review is None else "were delivered for an earlier text"
            raise ValueError(f"The neighbors of {spec_id} {problem}. Run `spec node review {spec_id}` first.")
        if self.reviews.changed_neighbors(review):
            return self._keep_the_valid_answers(review, node, text, list(answers))
        return self._act_on(self.reviews.answer(review, answers), node)

    def _keep_the_valid_answers(
        self, review: NeighborReview, node: SpecNode, text: SpecNode, answers: list[NeighborAnswer]
    ) -> dict[str, Any]:
        """Record what was said about unchanged texts, and ask only about the others (S078)."""
        self.reviews.record(review, answers)
        self.repo.save_review(review)
        found = self.reviews.neighbors.find(self.reviews.neighbors.candidate(text))
        fresh = {answer.neighbor_id for answer in answers}
        review, warning = self.reviews.ask(text, found, draft=review.draft, held=review.held, fresh=fresh)
        return self._go_on(review, node, warning)

    def _act_on(self, review: NeighborReview, node: SpecNode) -> dict[str, Any]:
        """Do what a complete set of verdicts asks for."""
        if disputed := [a for a in review.answers if a.verdict == NeighborVerdict.conflict]:
            return self._ask_the_user(review, node, disputed)
        if copies := [a.neighbor_id for a in review.answers if a.verdict == NeighborVerdict.duplicate]:
            return {**self._drop(review), "update_instead": copies}
        return self._finish(review)

    def discard(self, spec_id: str) -> dict[str, Any]:
        """Give up a new specification or a new text that waits for its review."""
        review = self.repo.get_review(spec_id)
        if review is None or not review.is_waiting:
            raise ValueError(f"{spec_id} has nothing that waits for a review.")
        self._refuse_while_the_user_decides(review)
        return self._drop(review)

    def _drop(self, review: NeighborReview) -> dict[str, Any]:
        if review.draft:
            # A draft that the user approved, or that others rely on, is not the author's to delete (S074).
            result = self.specs.delete_node(review.id, rationale="Discarded after comparing it with its neighbors.")
            if result["status"] == "pending_approval":
                return result
            return {"status": "discarded", "id": review.id, "deleted": True}
        if review.held is None:
            return {
                "status": "duplicate",
                "id": review.id,
                "deleted": False,
                "next_command": f"spec node delete {review.id}",
            }
        self.repo.delete_review(review.id)
        return {"status": "discarded", "id": review.id, "deleted": False}

    def _finish(self, review: NeighborReview) -> dict[str, Any]:
        """Make the reviewed text the active one, through its approval if it needs one."""
        held, draft = review.held, review.draft
        if held is not None and not held.batch and self._node(review.id).revision != held.expected_revision:
            # Nothing is stored yet, so the text that the author wrote stays available.
            raise ValueError(
                f"Revision conflict on {review.id}: it changed after this text was proposed. Copy what you need, "
                f"run `{review_command(review.id)} --discard` and propose it again."
            )
        self._link(review)
        review.held, review.draft, review.changing_ids, review.approval_id = None, False, [], None
        review.earlier_text = None
        if held is None:
            review.text = None  # It is the saved text now.
        self.repo.save_review(review)
        if draft:
            node = self._node(review.id)
            node.status = NodeStatus.active
            self.repo.save_node(node)
            self.repo.rebuild_index()
            return {"status": "active", "id": node.id, "revision": node.revision}
        if held is None:
            return {"status": "reviewed", "id": review.id}
        if held.batch:
            return {"status": "reviewed", "id": review.id, "next": "Run the same `spec apply` again."}
        result = self.specs.update_node(
            review.id,
            held.patch,
            expected_revision=held.expected_revision,
            rationale=held.rationale,
            task_id=held.task_id,
        )
        if result["status"] == "applied":
            review.text = None
            self.repo.save_review(review)
        return result

    def _link(self, review: NeighborReview) -> None:
        """Add the relations that the verdicts name, unless the two are already linked that way."""
        present = {(edge.source, edge.target, edge.type) for edge in self.repo.list_edges()}
        for answer in review.answers:
            kind = _LINKS.get(answer.verdict)
            if review.conflict_accepted and answer.verdict == NeighborVerdict.conflict:
                kind = EdgeType.supersedes  # The user decided: an open contradiction would fail the wiki lint.
            if kind and (review.id, answer.neighbor_id, kind) not in present:
                self.specs.add_edge(
                    source=review.id, target=answer.neighbor_id, edge_type=kind, reason=answer.note
                )

    # --- The user ---

    def _ask_the_user(
        self, review: NeighborReview, node: SpecNode, disputed: list[NeighborAnswer]
    ) -> dict[str, Any]:
        text = self._reviewed_text(review, node)
        existing = [self._node(answer.neighbor_id) for answer in disputed]
        ids = [other.id for other in existing]
        request = self.approvals.create_request(
            category=ApprovalCategory.spec_modification,
            title=f"Conflict between {node.id} and {', '.join(ids)}: {text.title}",
            rationale="\n".join(f"{answer.neighbor_id}: {answer.note}" for answer in disputed),
            action=ApprovalAction(
                operation=CONFLICT,
                target_ids=[node.id, *ids],
                expected_revisions={other.id: other.revision for other in (node, *existing)},
                payload={"spec_id": node.id, "existing_ids": ids},
            ),
            diff=ApprovalDiff(
                format="structured_fields",
                entries=[
                    ApprovalDiffEntry(
                        entity_id=other.id,
                        entity_kind=other.kind.value,
                        entity_title=other.title,
                        before=specification_text(other),
                        after=specification_text(text),
                    )
                    for other in existing
                ],
                options=[
                    {**option, "choices": ids} if option.get("choices") else dict(option)
                    for option in CONFLICT_OPTIONS
                ],
            ),
            impact=ApprovalImpact(direct=[node.id, *ids]),
            source=ApprovalSource(actor="agent", command="node.review"),
            trigger=ApprovalTrigger(
                policy="neighbor_review", policy_source=node.id, reason="Two specifications disagree"
            ),
        )
        review.approval_id = request.id
        self.repo.save_review(review)
        return {
            "status": "pending_approval",
            "approval_id": request.id,
            "id": node.id,
            "message": f"{node.id} stays as it is until the user decides about {request.id}.",
        }

    def decide_conflict(self, request: ApprovalRequest, option: str | None, note: str) -> dict[str, Any]:
        """Apply the decision of the user: accept the new text, or have existing ones changed first."""
        review = self.repo.get_review(str(request.action.payload["spec_id"]))
        if review is None or review.approval_id != request.id:
            raise ValueError("the review of this conflict was replaced or discarded")
        if option == "approve_new":
            review.conflict_accepted = True
            held = review.held
            review.held = None
            result = self._finish(review)
            if held is not None:  # The user has just read this text, so no second approval is needed.
                result = self.specs.execute_node_update(
                    review.id, held.patch, approval_id=request.id, note=note
                )
            return {**result, "decision": option}
        review.approval_id = None
        review.changing_ids = list(request.resolution.selected_ids) if request.resolution else []
        review.instruction = note
        self.repo.save_review(review)
        return {
            "decision": option,
            "id": review.id,
            "change": review.changing_ids,
            "instruction": note,
            "next_command": f"spec node update {review.changing_ids[0]} --file <patch.json>",
            "then": review_command(review.id),
        }

    def reject_conflict(self, request: ApprovalRequest) -> None:
        """Leave everything as it was: a new specification stays an ordinary draft."""
        review = self.repo.get_review(str(request.action.payload["spec_id"]))
        if review is not None and review.approval_id == request.id:
            self.repo.delete_review(review.id)
