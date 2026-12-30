"""Keeps the answers of an author about the neighbors of a specification (S075)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from groundcontrol.ir.models import (
    Diagnostic,
    HeldChange,
    NeighborAnswer,
    NeighborReview,
    NeighborVerdict,
    NodeStatus,
    SpecNode,
)
from groundcontrol.ir.spec_schema import SPEC_STRICT_KINDS
from groundcontrol.services.neighbors import Neighbors, NeighborService
from groundcontrol.storage.canonical import semantic_hash
from groundcontrol.storage.repository import SpecRepository

HARMLESS = (NeighborVerdict.distinct, NeighborVerdict.refines, NeighborVerdict.depends)
MISSING_REVIEW = "E507"
CONFLICT_CHANGE = "neighbor_conflict"  # Why a change that solves a conflict needs the user.


def text_hash(node: SpecNode) -> str:
    """Identify what a specification says, whatever its status and its policy."""
    return semantic_hash({"title": node.title, "payload": node.payload, "scope": node.scope})


def review_command(spec_id: str) -> str:
    return f"spec node review {spec_id} --answer '<ID>|<verdict>|<your own words>'"


class ReviewService:
    """Decides whether the text of a specification may become active."""

    def __init__(self, repo: SpecRepository, neighbors: NeighborService) -> None:
        self.repo = repo
        self.neighbors = neighbors

    @staticmethod
    def covers(node: SpecNode) -> bool:
        """Tell whether a node of this kind has neighbors. Projects, theorems and tests have none."""
        return node.kind in SPEC_STRICT_KINDS

    def compare(
        self, node: SpecNode, *, linked_ids: Iterable[str] = (), paths: Iterable[str] = ()
    ) -> Neighbors | None:
        """Find the neighbors of a text that would become active, if it needs a comparison."""
        if not self.covers(node) or node.status != NodeStatus.active:
            return None
        found = self.neighbors.find(self.neighbors.candidate(node, linked_ids=linked_ids, paths=paths))
        return found if found.reasons else None

    def advice(self, found: Neighbors) -> dict[str, Any]:
        """Return the neighbors to a project that does not ask for a review."""
        return {
            "code": "W508",
            "message": "These specifications are close to yours. Check that they do not disagree.",
            **self.neighbors.describe(found),
        }

    def hold(self, node: SpecNode, proposed: SpecNode, held: HeldChange) -> tuple[bool, list[dict[str, Any]]]:
        """Hold a new text that has neighbors. Return whether it waits, and the warnings to show."""
        if node.status == NodeStatus.active and text_hash(node) == text_hash(proposed):
            return False, []
        if self.is_current(self.repo.get_review(node.id), proposed):
            return False, []
        found = self.compare(proposed)
        if not self.repo.load_config().require_neighbor_review:
            return False, [self.advice(found)] if found else []
        if found is None:
            if self.covers(proposed) and proposed.status == NodeStatus.active:
                self.open(proposed, Neighbors({}))
            return False, []
        review = self.open(proposed, found, held=held)
        if self.is_settled(review):
            review.held = None
            self.repo.save_review(review)
            return False, []
        return True, [self.warning(review, found)]

    def receive(
        self, node: SpecNode, *, linked_ids: Iterable[str], paths: Iterable[str]
    ) -> list[dict[str, Any]]:
        """Compare a new specification of an agent, and make it a draft while it waits."""
        if node.provenance != "agent":
            return []  # The user approved it: the author reviews it before the next verified run.
        found = self.compare(node, linked_ids=linked_ids, paths=paths)
        if not self.repo.load_config().require_neighbor_review:
            return [self.advice(found)] if found else []
        if found is None:
            if self.covers(node) and node.status == NodeStatus.active:
                self.open(node, Neighbors({}))
            return []
        node.status = NodeStatus.draft
        return [self.warning(self.open(node, found, draft=True), found)]

    def refresh(self, spec_id: str) -> list[dict[str, Any]]:
        """Return the neighbors again after the author changed the text of a draft that waits."""
        review, node = self.repo.get_review(spec_id), self.repo.get_node(spec_id)
        if review is None or node is None or not review.draft or review.spec_hash == text_hash(node):
            return []
        found = self.neighbors.find(self.neighbors.candidate(node))
        return [self.warning(self.open(node, found, draft=True), found)]

    def describe(self, spec_id: str) -> dict[str, Any] | None:
        """Return the stored review of a specification, for its page and for `spec node show`."""
        review = self.repo.get_review(spec_id)
        return review.model_dump(mode="json") if review else None

    def conflict_over(self, spec_id: str) -> str | None:
        """Name the specification whose conflict the user wants to solve by changing this one."""
        return next((r.id for r in self.repo.list_reviews() if spec_id in r.changing_ids), None)

    def _texts(self) -> dict[str, str]:
        return {n.id: text_hash(n) for n in self.repo.list_nodes() if n.status == NodeStatus.active}

    def open(
        self,
        node: SpecNode,
        found: Neighbors,
        *,
        draft: bool = False,
        held: HeldChange | None = None,
    ) -> NeighborReview:
        """Record the neighbors that the author has to answer, and keep the answers that still hold."""
        texts, spec_hash = self._texts(), text_hash(node)
        earlier = self.repo.get_review(node.id)
        kept = {
            answer.neighbor_id: answer
            for answer in (earlier.answers if earlier and earlier.spec_hash == spec_hash else [])
            if texts.get(answer.neighbor_id) == answer.neighbor_hash and answer.verdict in HARMLESS
        }
        review = NeighborReview(
            id=node.id,
            spec_hash=spec_hash,
            draft=draft,
            held=held,
            answers=[
                kept.get(sid) or NeighborAnswer(neighbor_id=sid, neighbor_hash=texts[sid])
                for sid in found.reasons
            ],
        )
        self.repo.save_review(review)
        return review

    @staticmethod
    def is_settled(review: NeighborReview) -> bool:
        """Tell whether every neighbor has an answer that lets the text become active."""
        accepted = (*HARMLESS, NeighborVerdict.conflict) if review.conflict_accepted else HARMLESS
        return all(answer.verdict in accepted for answer in review.answers)

    def is_current(self, review: NeighborReview | None, node: SpecNode) -> bool:
        """Tell whether a settled review is about the present texts. Deleted neighbors no longer count."""
        if review is None or not self.is_settled(review) or review.spec_hash != text_hash(node):
            return False
        texts = self._texts()
        return all(texts.get(a.neighbor_id, a.neighbor_hash) == a.neighbor_hash for a in review.answers)

    def is_about(self, review: NeighborReview, node: SpecNode) -> bool:
        """Tell whether the neighbors were delivered with their present texts, for the present text."""
        texts = self._texts()
        return review.spec_hash == text_hash(node) and all(
            texts.get(a.neighbor_id) == a.neighbor_hash for a in review.answers
        )

    def answer(self, review: NeighborReview, given: Iterable[NeighborAnswer]) -> NeighborReview:
        """Store one answer for each open neighbor. All of them are needed, each with a note."""
        answers = {answer.neighbor_id: answer for answer in given}
        known = {answer.neighbor_id for answer in review.answers}
        if unknown := sorted(set(answers) - known):
            raise ValueError(f"{', '.join(unknown)} is not a neighbor of {review.id}.")
        if empty := sorted(sid for sid, answer in answers.items() if not answer.note.strip()):
            raise ValueError(f"Write a note in your own words for {', '.join(empty)}.")
        for answer in review.answers:
            if new := answers.get(answer.neighbor_id):
                answer.verdict, answer.note = new.verdict, new.note.strip()
        if missing := [answer.neighbor_id for answer in review.answers if answer.verdict is None]:
            raise ValueError(f"No answer about {', '.join(missing)}. Nothing was recorded.")
        self.repo.save_review(review)
        return review

    def warning(self, review: NeighborReview, found: Neighbors) -> dict[str, Any]:
        """Return the neighbors with their full text and what the author can do."""
        waiting = [answer.neighbor_id for answer in review.answers if answer.verdict is None]
        return {
            "code": "W507",
            "message": (
                f"{review.id} waits for your decision. Read each neighbor, look for the same subject with "
                "different behavior, then answer every one: distinct, refines, depends, duplicate or conflict. "
                "You can also change your text, or discard it and update an existing specification."
            ),
            "unanswered": waiting,
            "next_command": review_command(review.id),
            **self.neighbors.describe(found),
        }

    def diagnostics(self) -> list[Diagnostic]:
        """Report every specification that waits for a decision or has no current review (E507)."""
        if not self.repo.load_config().require_neighbor_review:
            return []
        verified = self.repo.load_lockfile().spec_hashes
        reviews = {review.id: review for review in self.repo.list_reviews()}
        found = []
        for node in self.repo.list_nodes():
            if node.kind not in SPEC_STRICT_KINDS:
                continue
            if problem := self._problem(node, reviews.get(node.id), verified.get(node.id)):
                found.append(
                    Diagnostic(
                        code=MISSING_REVIEW,
                        severity="error",
                        reason="NEIGHBOR_REVIEW_MISSING",
                        message=f"Specification {node.id} {problem}",
                        entity_refs=[node.id],
                        suggested_action=f"Run `spec node review {node.id}` to read its neighbors.",
                    )
                )
        return found

    def _problem(self, node: SpecNode, review: NeighborReview | None, verified: str | None) -> str:
        if review and review.is_waiting:
            open_ids = [a.neighbor_id for a in review.answers if a.verdict not in HARMLESS]
            by_whom = f"the user ({review.approval_id})" if review.approval_id else "its author"
            return f"waits for a decision of {by_whom} about {', '.join(open_ids) or 'its new text'}."
        if node.status != NodeStatus.active or text_hash(node) == verified or self.is_current(review, node):
            return ""
        if review is None:
            close = self.neighbors.find(self.neighbors.candidate(node), by_meaning=False).reasons
            return f"was never compared with its neighbors: {', '.join(close)}." if close else ""
        return "or one of its neighbors changed after the review."
