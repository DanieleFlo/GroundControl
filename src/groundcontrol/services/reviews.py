"""Keeps the answers of an author about the neighbors of a specification (S075, S078)."""

from __future__ import annotations

from collections.abc import Collection, Iterable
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


def _full_text(node: SpecNode) -> dict[str, Any]:
    """Return every field that `text_hash` covers."""
    return {"title": node.title, "scope": node.scope, **node.payload}


def _differences(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Return the fields that differ. Of two lists, only the items that the other one does not have."""
    found = {}
    for name in dict.fromkeys([*before, *after]):
        old, new = before.get(name), after.get(name)
        if old == new:
            continue
        if isinstance(old, list) and isinstance(new, list):
            old, new = [item for item in old if item not in new], [item for item in new if item not in old]
        found[name] = {"before": old, "after": new}
    return found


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
        review, warning = self.ask(proposed, found, held=held)
        if self.is_settled(review):
            review.held = None
            self.repo.save_review(review)
            return False, []
        return True, [warning]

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
        return [self.ask(node, found, draft=True)[1]]

    def refresh(self, spec_id: str) -> list[dict[str, Any]]:
        """Return the neighbors again after the author changed the text of a draft that waits."""
        review, node = self.repo.get_review(spec_id), self.repo.get_node(spec_id)
        if review is None or node is None or not review.draft or review.spec_hash == text_hash(node):
            return []
        found = self.neighbors.find(self.neighbors.candidate(node))
        return [self.ask(node, found, draft=True)[1]]

    def describe(self, spec_id: str) -> dict[str, Any] | None:
        """Return the stored review of a specification, for its page and for `spec get`."""
        review = self.repo.get_review(spec_id)
        return review.model_dump(mode="json", exclude={"text", "earlier_text"}) if review else None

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
        fresh: Collection[str] = (),
    ) -> NeighborReview:
        """Record the neighbors that the author has to answer, and keep the answers that still hold.

        `fresh` are the neighbors that the author has just answered.
        """
        texts, spec_hash = self._texts(), text_hash(node)
        earlier = self.repo.get_review(node.id)
        kept = self._still_valid(earlier, texts, fresh) if earlier and earlier.spec_hash == spec_hash else {}
        before = {answer.neighbor_id: answer for answer in earlier.answers} if earlier else {}
        review = NeighborReview(
            id=node.id,
            spec_hash=spec_hash,
            text=_full_text(node) if found.reasons else None,
            earlier_text=self._earlier_text(earlier, spec_hash) if earlier else None,
            draft=draft,
            held=held,
            answers=[
                kept.get(sid) or self._question(sid, texts[sid], before.get(sid)) for sid in found.reasons
            ],
        )
        self.repo.save_review(review)
        return review

    @staticmethod
    def _still_valid(
        earlier: NeighborReview, texts: dict[str, str], fresh: Collection[str]
    ) -> dict[str, NeighborAnswer]:
        """Return the answers about unchanged texts, without the disputes that were already acted on."""
        acted_on = earlier.is_answered
        return {
            answer.neighbor_id: answer
            for answer in earlier.answers
            if answer.verdict
            and texts.get(answer.neighbor_id) == answer.neighbor_hash
            and (answer.verdict in HARMLESS or answer.neighbor_id in fresh or not acted_on)
        }

    @staticmethod
    def _question(spec_id: str, present_hash: str, before: NeighborAnswer | None) -> NeighborAnswer:
        """Ask about a neighbor, and remember what the author said about it before."""
        question = NeighborAnswer(neighbor_id=spec_id, neighbor_hash=present_hash)
        if before and before.verdict:
            question.earlier_verdict, question.earlier_note = before.verdict, before.note
        elif before:
            question.earlier_verdict, question.earlier_note = before.earlier_verdict, before.earlier_note
        return question

    def _earlier_text(self, earlier: NeighborReview, spec_hash: str) -> dict[str, Any] | None:
        """Return the text that the earlier verdicts are about, if it is not the present one."""
        nobody_answered = not any(answer.verdict for answer in earlier.answers)
        if earlier.spec_hash == spec_hash or nobody_answered:
            return earlier.earlier_text
        if earlier.earlier_text and not earlier.is_answered:
            return earlier.earlier_text  # Some verdicts are still about that one.
        saved = self.repo.get_node(earlier.id)
        if earlier.text is None and saved and text_hash(saved) == earlier.spec_hash:
            return _full_text(saved)
        return earlier.text

    def ask(
        self,
        node: SpecNode,
        found: Neighbors,
        *,
        draft: bool = False,
        held: HeldChange | None = None,
        fresh: Collection[str] = (),
        in_full: bool = False,
    ) -> tuple[NeighborReview, dict[str, Any]]:
        """Open the review of a text, and return it with the warning that asks for what is missing.

        A text that this review has already delivered is not repeated, unless `in_full` asks for it.
        """
        earlier = self.repo.get_review(node.id)
        changed = self.changed_neighbors(earlier) if earlier else []
        delivered: set[str] = set()
        if earlier and not in_full and (earlier.is_waiting or not earlier.is_answered):
            delivered = {answer.neighbor_id for answer in earlier.answers}.difference(changed)
        review = self.open(node, found, draft=draft, held=held, fresh=fresh)
        return review, self.warning(review, found, delivered=delivered, changed=changed)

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

    def changed_neighbors(self, review: NeighborReview) -> list[str]:
        """Name the neighbors whose text is no longer the one that was delivered."""
        texts = self._texts()
        return [a.neighbor_id for a in review.answers if texts.get(a.neighbor_id) != a.neighbor_hash]

    def record(self, review: NeighborReview, given: Iterable[NeighborAnswer]) -> list[str]:
        """Store valid answers, each with a note, and return the neighbors that still have none."""
        answers = {answer.neighbor_id: answer for answer in given}
        known = {answer.neighbor_id for answer in review.answers}
        if unknown := sorted(set(answers) - known):
            raise ValueError(f"{', '.join(unknown)} is not a neighbor of {review.id}.")
        if empty := sorted(sid for sid, answer in answers.items() if not answer.note.strip()):
            raise ValueError(f"Write a note in your own words for {', '.join(empty)}.")
        for answer in review.answers:
            if new := answers.get(answer.neighbor_id):
                answer.verdict, answer.note = new.verdict, new.note.strip()
                answer.earlier_verdict, answer.earlier_note = None, ""
        return [answer.neighbor_id for answer in review.answers if answer.verdict is None]

    def answer(self, review: NeighborReview, given: Iterable[NeighborAnswer]) -> NeighborReview:
        """Store one answer for each open neighbor. All of them are needed."""
        if missing := self.record(review, given):
            raise ValueError(f"No answer about {', '.join(missing)}. Nothing was recorded.")
        self.repo.save_review(review)
        return review

    def warning(
        self,
        review: NeighborReview,
        found: Neighbors,
        *,
        delivered: Collection[str] = (),
        changed: Collection[str] = (),
    ) -> dict[str, Any]:
        """Return the neighbors and what the author can do.

        Those with an answer, or with a text that was already delivered, have only their title.
        """
        answers = {answer.neighbor_id: answer for answer in review.answers}
        answered = {sid for sid, answer in answers.items() if answer.verdict}
        texts = self.neighbors.describe(found, brief=answered.union(delivered))
        for neighbor in texts["neighbors"]:
            said = answers[neighbor["id"]]
            if said.verdict:
                neighbor["verdict"] = said.verdict.value
            elif said.earlier_verdict:
                neighbor["earlier_verdict"], neighbor["earlier_note"] = said.earlier_verdict.value, said.earlier_note
        warning = {
            "code": "W507",
            "message": (
                f"{review.id} waits for your decision. Read each neighbor in `unanswered`, look for the same "
                "subject with different behavior, then answer every one: distinct, refines, depends, duplicate "
                "or conflict. An earlier verdict is only a reminder: confirm it or change it. "
                "You can also change your text, or discard it and update an existing specification."
            ),
            "unanswered": [sid for sid in answers if sid not in answered],
            "next_command": review_command(review.id),
        }
        if again := [sid for sid in changed if sid in answers]:
            warning["changed_neighbors"] = again
        if review.earlier_text and review.text:
            warning["changes_since_earlier_verdicts"] = _differences(review.earlier_text, review.text)
        return {**warning, **texts}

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
        if review.spec_hash != text_hash(node):
            return "changed after the review."
        return f"has neighbors that changed after the review: {', '.join(self.changed_neighbors(review))}."
