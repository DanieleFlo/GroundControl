"""Decisions that the user can take about two specifications that disagree (S005)."""

# `refuses` records a rejection, `needs_text` makes the text mandatory, and `choices` asks to select
# at least one of the existing specifications of the conflict.
CONFLICT_OPTIONS = (
    {
        "id": "approve_new",
        "label": "Approve new",
        "description": "The new text becomes active. The existing specifications stay as they are.",
    },
    {
        "id": "reject_new",
        "label": "Reject new",
        "description": "Nothing changes. Write the reason: the agent reads it.",
        "refuses": True,
    },
    {
        "id": "change_existing",
        "label": "Change existing",
        "description": "Select what must change and write how. You approve the new text before it applies.",
        "needs_text": True,
        "choices": True,
    },
)
