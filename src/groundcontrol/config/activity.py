"""Types of the events that Live Activity shows, and the type of every CLI command (S084)."""

from __future__ import annotations

from enum import StrEnum
from typing import NamedTuple


class EventGroup(StrEnum):
    """Filter of the Live Activity box."""

    specifications = "Specifications"
    approvals = "Approvals"
    checks = "Checks"
    todos = "Todos"
    docs = "Docs"
    project = "Project"
    reads = "Reads"
    git = "Git"


class EventType(StrEnum):
    spec_direct = "spec_direct"
    spec_approved = "spec_approved"
    link = "link"
    approval_requested = "approval_requested"
    approval_given = "approval_given"
    approval_refused = "approval_refused"
    check_passed = "check_passed"
    check_failed = "check_failed"
    todo = "todo"
    docs = "docs"
    project = "project"
    command = "command"
    read = "read"
    git = "git"


class EventLook(NamedTuple):
    """How a type is shown. `tone` names a color in `activity.css`."""

    label: str
    icon: str
    tone: str
    group: EventGroup


EVENT_LOOKS: dict[EventType, EventLook] = {
    EventType.spec_direct: EventLook("Changed directly", "edit", "direct", EventGroup.specifications),
    EventType.spec_approved: EventLook(
        "Changed after approval", "verified_user", "approved", EventGroup.specifications
    ),
    EventType.link: EventLook("Link", "link", "plain", EventGroup.specifications),
    EventType.approval_requested: EventLook("Approval requested", "help", "asked", EventGroup.approvals),
    EventType.approval_given: EventLook("Approved", "how_to_reg", "good", EventGroup.approvals),
    EventType.approval_refused: EventLook("Not approved", "block", "bad", EventGroup.approvals),
    EventType.check_passed: EventLook("Check passed", "check_circle", "good", EventGroup.checks),
    EventType.check_failed: EventLook("Check failed", "cancel", "bad", EventGroup.checks),
    EventType.todo: EventLook("Todo", "checklist", "todo", EventGroup.todos),
    EventType.docs: EventLook("Documentation", "article", "docs", EventGroup.docs),
    EventType.project: EventLook("Project", "tune", "plain", EventGroup.project),
    EventType.command: EventLook("Command", "terminal", "plain", EventGroup.project),
    EventType.read: EventLook("Read", "search", "quiet", EventGroup.reads),
    EventType.git: EventLook("Git", "commit", "plain", EventGroup.git),
}

_COMMANDS: dict[EventType, str] = {
    EventType.read: (
        "version guide bootstrap tree status overview schema get query doctor diff audit search impact context "
        "coverage inspect render node.neighbors edge.list bindings.list bindings.get formal.list formal.get "
        "formal.neighbors instructions.list instructions.query workflow.list workflow.show approvals.list "
        "approvals.get approvals.wait runs.list runs.get index.status wiki.query wiki.read wiki.log wiki.lint "
        "ignore.list ignore.preview skills.list todo.list todo.search todo.show todo.plan.show todo.plan.tasks "
        "todo.plan.next flow.list flow.show flow.benchmark reminder.list reminder.show native.status"
    ),
    EventType.todo: (
        "todo.create todo.edit todo.attach todo.unlink todo.link todo.reopen todo.complete todo.plan.task-status "
        "todo.plan.subtask todo.plan.publish todo.plan.save todo.plan.withdraw"
    ),
    EventType.docs: "wiki.compile wiki.ingest wiki.write wiki.move wiki.remove wiki.index todo.export",
    # What these change has its own event, so the command is shown only when nothing changed.
    EventType.command: (
        "apply bind suggest run dashboard node.create node.review node.update node.delete edge.add edge.remove "
        "bindings.remove formal.create approvals.approve approvals.reject approvals.request-changes"
    ),
    EventType.project: (
        "init index.rebuild instructions.create instructions.update ignore.add ignore.toggle ignore.remove "
        "skills.sync flow.create flow.sync flow.propose flow.delete reminder.create reminder.edit "
        "reminder.postpone reminder.reset reminder.delete native.build"
    ),
}
COMMAND_TYPES: dict[str, EventType] = {
    command: kind for kind, commands in _COMMANDS.items() for command in commands.split()
}

# A server runs until the user stops it: showing it as a running command would say nothing.
SERVERS = frozenset({"dashboard"})

KEPT_EVENTS = 5000
KEPT_DAYS = 30
