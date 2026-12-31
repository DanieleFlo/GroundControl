"""Shared tables that keep dashboard actions (S064) and operation outcomes (S065) uniform.

`formal/GroundControl/Uniformity.lean` holds the same tables; `tests/test_uniformity.py` compares them.
"""

from __future__ import annotations

from enum import StrEnum
from typing import NamedTuple


class ActionRole(StrEnum):
    """Visual weight of an action. Each role has one style in `actions.css`."""

    primary = "primary"
    secondary = "secondary"
    quiet = "quiet"
    danger = "danger"


class ActionKind(StrEnum):
    """What a dashboard button does, whatever page shows it."""

    create = "create"
    save = "save"
    run = "run"
    approve = "approve"
    publish = "publish"
    search = "search"
    add = "add"
    edit = "edit"
    revise = "revise"
    upload = "upload"
    reset = "reset"
    toggle = "toggle"
    postpone = "postpone"
    check = "check"
    complete = "complete"
    view = "view"
    preview = "preview"
    download = "download"
    copy = "copy"
    retry = "retry"
    cancel = "cancel"
    previous = "previous"
    next = "next"
    expand = "expand"
    collapse = "collapse"
    pause = "pause"
    resume = "resume"
    delete = "delete"
    reject = "reject"
    withdraw = "withdraw"


class Action(NamedTuple):
    """Presentation and effect shared by every button of one kind."""

    role: ActionRole
    icon: str
    label: str
    changes_data: bool


ACTIONS: dict[ActionKind, Action] = {
    ActionKind.create: Action(ActionRole.primary, "add", "Create", True),
    ActionKind.save: Action(ActionRole.primary, "save", "Save", True),
    ActionKind.run: Action(ActionRole.primary, "play_arrow", "Run", True),
    ActionKind.approve: Action(ActionRole.primary, "check", "Approve", True),
    ActionKind.publish: Action(ActionRole.primary, "publish", "Publish", True),
    ActionKind.search: Action(ActionRole.primary, "search", "Search", False),
    # `add` puts a row or block into the open form; `create` makes a record of its own.
    ActionKind.add: Action(ActionRole.secondary, "playlist_add", "Add", True),
    ActionKind.edit: Action(ActionRole.secondary, "edit", "Edit", True),
    ActionKind.revise: Action(ActionRole.secondary, "edit_note", "Request changes", True),
    ActionKind.upload: Action(ActionRole.secondary, "upload_file", "Import", True),
    ActionKind.reset: Action(ActionRole.secondary, "restart_alt", "Reset", True),
    ActionKind.toggle: Action(ActionRole.secondary, "power_settings_new", "Enable or disable", True),
    ActionKind.postpone: Action(ActionRole.secondary, "schedule", "Postpone", True),
    ActionKind.check: Action(ActionRole.secondary, "health_and_safety", "Check", True),
    ActionKind.complete: Action(ActionRole.secondary, "done_all", "Mark completed", True),
    ActionKind.view: Action(ActionRole.secondary, "arrow_forward", "Open", False),
    ActionKind.preview: Action(ActionRole.secondary, "preview", "Preview", False),
    ActionKind.download: Action(ActionRole.secondary, "download", "Download", False),
    ActionKind.copy: Action(ActionRole.quiet, "content_copy", "Copy", False),
    ActionKind.retry: Action(ActionRole.quiet, "refresh", "Retry", False),
    ActionKind.cancel: Action(ActionRole.quiet, "close", "Cancel", False),
    ActionKind.previous: Action(ActionRole.quiet, "chevron_left", "Previous", False),
    ActionKind.next: Action(ActionRole.quiet, "chevron_right", "Next", False),
    ActionKind.expand: Action(ActionRole.quiet, "unfold_more", "Expand all", False),
    ActionKind.collapse: Action(ActionRole.quiet, "unfold_less", "Collapse all", False),
    ActionKind.pause: Action(ActionRole.quiet, "pause", "Pause", False),
    ActionKind.resume: Action(ActionRole.quiet, "play_circle", "Resume", False),
    ActionKind.delete: Action(ActionRole.danger, "delete_outline", "Delete", True),
    ActionKind.reject: Action(ActionRole.danger, "block", "Reject", True),
    ActionKind.withdraw: Action(ActionRole.danger, "unpublished", "Withdraw", True),
}


class Outcome(StrEnum):
    """Result of an operation, whichever adapter reports it."""

    success = "success"
    internal_error = "internal_error"
    validation_error = "validation_error"
    approval_pending = "approval_pending"
    verification_failed = "verification_failed"


EXIT_CODES: dict[Outcome, int] = {
    Outcome.success: 0,
    Outcome.internal_error: 1,
    Outcome.validation_error: 2,
    Outcome.approval_pending: 3,
    Outcome.verification_failed: 4,
}

NOTIFICATION_TYPES: dict[Outcome, str] = {
    Outcome.success: "positive",
    Outcome.internal_error: "negative",
    Outcome.validation_error: "negative",
    Outcome.approval_pending: "warning",
    Outcome.verification_failed: "negative",
}

# Every CLI error code has one outcome, and so one exit code, in all commands.
ERROR_OUTCOMES: dict[str, Outcome] = {
    "NOT_FOUND": Outcome.internal_error,
    "MISSING_OPTIONAL_DEPENDENCY": Outcome.internal_error,
    "WIKI_WRITE_FAILED": Outcome.internal_error,
    "NATIVE_BUILD_FAILED": Outcome.internal_error,
    "BATCH_ERROR": Outcome.validation_error,
    "BIND_ERROR": Outcome.validation_error,
    "IMMUTABLE_POLICY": Outcome.validation_error,
    "INGEST_ERROR": Outcome.validation_error,
    "INVALID_CONFLICT_MODE": Outcome.validation_error,
    "INVALID_EDGE": Outcome.validation_error,
    "INVALID_FLOW": Outcome.validation_error,
    "INVALID_SCHEMA": Outcome.validation_error,
    "INVALID_STATE": Outcome.validation_error,
    "REMINDER_ERROR": Outcome.validation_error,
    "REVISION_CONFLICT": Outcome.validation_error,
    "TODO_ERROR": Outcome.validation_error,
    "VALIDATION_ERROR": Outcome.validation_error,
}
