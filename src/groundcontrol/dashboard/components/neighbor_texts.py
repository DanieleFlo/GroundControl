"""Shows what an author and the user read about close specifications (S005, S075, S078)."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from groundcontrol.dashboard.components.approval_changes import render_text
from groundcontrol.ir.models import ApprovalRequest
from groundcontrol.services.approval_review import conflict_fields

_VERDICTS = {
    "distinct": "Different subject",
    "refines": "This one refines it",
    "depends": "This one depends on it",
    "duplicate": "Same rule",
    "conflict": "They disagree",
    None: "No answer yet",
}


def render_conflict(req: ApprovalRequest) -> None:
    """Show where each existing specification and the new text differ, side by side."""
    new_id = str(req.action.payload["spec_id"])
    for entry in req.diff.entries:
        with ui.element("h3"):
            ui.link(f"{entry.entity_id}: {entry.entity_title}", f"/specs/{entry.entity_id}").classes("gc-link")
        fields = conflict_fields(entry)
        same = [title for title, existing, new in fields if existing == new]
        if same:
            ui.label(f"The same in both: {', '.join(same)}.").classes("text-sm gc-muted")
        for title, existing, new in fields:
            if existing == new:
                continue
            with ui.element("div").classes("gc-review-change"):
                with ui.element("h4").classes("gc-review-field"):
                    ui.label(title)
                with ui.element("div").classes("gc-diff-grid"):
                    for heading, text in ((f"Existing {entry.entity_id}", existing), (f"New {new_id}", new)):
                        with ui.element("div").classes("gc-review-side"):
                            ui.label(heading).classes("gc-muted text-xs")
                            render_text(text)


def render_neighbor_review(review: dict[str, Any]) -> None:
    """Show the neighbors of a specification with the verdict of its author."""
    waits = review["draft"] or review["held"]
    with ui.card().classes("gc-card p-4 w-full"):
        with ui.element("h2").classes("text-sm font-bold gc-heading"):
            ui.label("Close specifications")
        if review["changing_ids"]:
            ui.label(f"You asked to change {', '.join(review['changing_ids'])} first: {review['instruction']}").classes(
                "text-sm"
            )
        elif waits:
            subject = "This specification" if review["draft"] else "A new text of this specification"
            who = "you decide about a conflict" if review["approval_id"] else "its author answers every neighbor"
            ui.label(f"{subject} becomes active only after {who}.").classes("text-sm")
        if not review["answers"]:
            ui.label("No specification is close to this one.").classes("text-sm gc-muted")
        for answer in review["answers"]:
            with ui.element("div").classes("w-full py-1 gc-row-divider"):
                with ui.row().classes("items-center gap-2"):
                    neighbor = answer["neighbor_id"]
                    ui.link(neighbor, f"/specs/{neighbor}").classes("text-sm font-semibold gc-link")
                    ui.label(_VERDICTS[answer["verdict"]]).classes("text-sm")
                if answer["note"]:
                    render_text(answer["note"])
                if answer["earlier_verdict"] and not answer["verdict"]:
                    earlier = _VERDICTS[answer["earlier_verdict"]]
                    ui.label(f"Before the last change: {earlier}. {answer['earlier_note']}").classes(
                        "text-sm gc-muted"
                    )
