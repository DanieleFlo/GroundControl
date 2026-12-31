"""Describes a saved record as an event of Live Activity, with IDs and titles only (S084)."""

from __future__ import annotations

from functools import singledispatch
from typing import NamedTuple

from pydantic import BaseModel

from groundcontrol.config.activity import EventType
from groundcontrol.ir.flows import ProjectFlowRecord
from groundcontrol.ir.models import (
    ApprovalRequest,
    ApprovalStatus,
    BindingRecord,
    CheckStatus,
    InstructionRecord,
    NodeStatus,
    ProjectConfig,
    RunRecord,
    SpecEdge,
    SpecNode,
    TaskRecord,
    WorkflowDefinition,
)

# Records without a title of their own.
_NAMES = {InstructionRecord: "Instruction", WorkflowDefinition: "Workflow", ProjectConfig: "Project settings"}


class Event(NamedTuple):
    type: EventType
    target: str
    title: str
    result: str = ""
    ok: bool = True


def describe_change(before: BaseModel | None, after: BaseModel | None) -> Event | None:
    """Return the event of a record that was created, changed or deleted, or None when nothing is worth telling."""
    return _describe(after or before, before, after)


def _what_happened(before: BaseModel | None, after: BaseModel | None) -> str:
    if after is None:
        return "deleted"
    return "created" if before is None else "changed"


@singledispatch
def _describe(record: BaseModel, before, after) -> Event | None:
    raise TypeError(f"No event describes {type(record).__name__}")


@_describe.register
def _node(record: SpecNode, before, after) -> Event | None:
    result = _what_happened(before, after)
    if before and after:
        if after.revision > before.revision:
            result = f"r{before.revision} to r{after.revision}"
        elif after.status != before.status:
            result = after.status.value
        else:
            return None
    elif after and after.status == NodeStatus.draft:
        result = "draft"
    return Event(EventType.spec_direct, record.id, record.title, result)


@_describe.register
def _edge(record: SpecEdge, before, after) -> Event | None:
    what = record.type.value.replace("_", " ")
    return Event(
        EventType.link, record.source, f"{record.source} {what} {record.target}", "removed" if after is None else "added"
    )


@_describe.register
def _binding(record: BindingRecord, before, after) -> Event | None:
    if before and after:
        return None  # Its fingerprints follow the code at every check.
    return Event(
        EventType.link, record.spec_id, record.qualified_name, "unlinked" if after is None else "linked"
    )


@_describe.register
def _approval(record: ApprovalRequest, before, after) -> Event | None:
    if before and before.status == record.status:
        return None
    kind = {
        ApprovalStatus.pending: EventType.approval_requested,
        ApprovalStatus.approved: EventType.approval_given,
    }.get(record.status, EventType.approval_refused)
    return Event(kind, record.id, record.title, record.status.value.replace("_", " "))


@_describe.register
def _run(record: RunRecord, before, after) -> Event | None:
    if record.ok:
        return Event(EventType.check_passed, record.id, "spec run", f"{record.test_summary.get('passed', 0)} tests passed")
    failed = [name.replace("_", " ") for name, status in record.checks.items() if status == CheckStatus.failed]
    return Event(EventType.check_failed, record.id, "spec run", ", ".join(failed), ok=False)


@_describe.register(ProjectFlowRecord)
@_describe.register(TaskRecord)
@_describe.register(InstructionRecord)
@_describe.register(WorkflowDefinition)
@_describe.register(ProjectConfig)
def _project(record, before, after) -> Event | None:
    name = getattr(record, "title", "") or getattr(record, "goal", "") or _NAMES[type(record)]
    return Event(EventType.project, getattr(record, "id", ""), name, _what_happened(before, after))


DESCRIBED = tuple(kind for kind in _describe.registry if kind is not object)
