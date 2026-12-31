"""Describe an approval request the way a person reads it: what is asked, what changes and what it affects (S005)."""

from __future__ import annotations

import difflib
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from groundcontrol.ir.models import ApprovalDiffEntry, ApprovalRequest
from groundcontrol.services.approvals import CONFLICT
from groundcontrol.services.reviews import CONFLICT_CHANGE


class ChangeKind(StrEnum):
    """What happens to one item. Every item has exactly one kind (THM092)."""

    removed = "removed"
    edited = "edited"
    added = "added"
    unchanged = "unchanged"


@dataclass(frozen=True)
class ReviewItem:
    """One clause or value, as sentences."""

    kind: ChangeKind
    field: str
    label: str
    before: str
    after: str
    technical: bool = False
    single: bool = False  # The whole value of a field, rather than one entry of a list.

    @property
    def obligation(self) -> bool:
        """Tell whether an existing obligation is lost or reworded."""
        return self.kind in (ChangeKind.removed, ChangeKind.edited) and is_obligation_field(self.field)


@dataclass(frozen=True)
class ReviewEntry:
    """Every item of one entity."""

    entity_id: str
    entity_kind: str
    title: str
    items: tuple[ReviewItem, ...]

    @property
    def changes(self) -> list[ReviewItem]:
        return [item for item in self.items if item.kind != ChangeKind.unchanged and not item.technical]

    @property
    def technical(self) -> list[ReviewItem]:
        return [item for item in self.items if item.kind != ChangeKind.unchanged and item.technical]

    @property
    def unchanged(self) -> list[ReviewItem]:
        return [item for item in self.items if item.kind == ChangeKind.unchanged]

    @property
    def obligations(self) -> int:
        return sum(item.obligation for item in self.changes)

    @property
    def summary(self) -> str:
        return summarize(self.changes)


@dataclass(frozen=True)
class ApprovalReview:
    """The whole request, ready to show."""

    headline: str
    summary: str
    question: str
    effect: str
    warnings: tuple[str, ...]
    rationale: str
    entries: tuple[ReviewEntry, ...]
    direct: dict[str, list[str]]
    transitive: dict[str, list[str]]


_FIELD_NAMES = {
    "status": ("Status", "status", "statuses"),
    "acceptance_criteria": ("Acceptance criteria", "acceptance criterion", "acceptance criteria"),
    "and_also": ("And", "condition", "conditions"),
    "applies_to": ("Applies to", "scope", "scopes"),
    "constraints": ("Constraints", "constraint", "constraints"),
    "edge_count": ("Number of links", "number of links", "numbers of links"),
    "enabled": ("Active", "state", "states"),
    "effective_policy": ("Protection", "protection level", "protection levels"),
    "errors": ("Errors", "error", "errors"),
    "inputs": ("Inputs", "input", "inputs"),
    "node_count": ("Number of steps", "number of steps", "numbers of steps"),
    "notes": ("Notes", "note", "notes"),
    "out_of_scope": ("Out of scope", "limit of the scope", "limits of the scope"),
    "outputs": ("Outputs", "output", "outputs"),
    "policy": ("Protection", "protection level", "protection levels"),
    "postconditions": ("Guarantees after the call", "guarantee", "guarantees"),
    "preconditions": ("Conditions before the call", "condition", "conditions"),
    "qualified_name": ("Symbol", "symbol", "symbols"),
    "requirements": ("Requirements", "requirement", "requirements"),
    "scenarios": ("Scenarios", "scenario", "scenarios"),
    "spec_id": ("Specification", "specification", "specifications"),
}
_PATTERNS = {
    "ubiquitous": "always",
    "event_driven": "on an event",
    "state_driven": "while in a state",
    "unwanted": "on a fault",
    "optional": "where enabled",
}
# Record keeping that a reader does not need for the decision. It stays readable on request.
_TECHNICAL_FIELDS = {
    "ast_hash", "candidates", "coverage", "created_at", "created_by", "current_version", "dependency_mode",
    "flow_id", "id", "kind", "language", "line_end", "line_start", "schema_version", "signature_hash",
    "source_hash", "spec_schema", "updated_at",
}
# Older requests carry this notice inside the agent's text.
_LEGACY_NOTICE = re.compile(
    r"^Requirement review: verify each removed or edited clause and its destination\. "
    r"Boundary test coverage is unverified\. Check regression evidence before approval\. "
)
_ENTITY_GROUPS = {
    "S": "Specifications", "B": "Code bindings", "THM": "Theorems", "FM": "Formal models", "DOM": "Domains",
    "DEC": "Decisions", "PRJ": "Projects", "FLW": "Flows", "TSK": "Tasks",
}
_DELETIONS = {"node.delete", "binding.remove", "exclusion.remove", "flow.delete"}
_WORDS = re.compile(r"\s+|\w+|[^\w\s]")
_SIMILAR = 0.5
_NAMED_FIELDS = 4


def is_obligation_field(field: str) -> bool:
    """Tell whether a payload field states what a specification obliges."""
    return "requirement" in field.lower() or field in {
        "constraints", "acceptance_criteria", "scenarios", "preconditions", "postconditions",
    }


def field_title(field: str) -> str:
    """Name a field for a heading."""
    return _FIELD_NAMES[field][0] if field in _FIELD_NAMES else field.replace("_", " ").capitalize()


def _count(number: int, field: str, single: bool) -> str:
    """Name what changed: "2 requirements", but "title" where a field has one value."""
    name = field.replace("_", " ").removesuffix("s")
    singular, plural = _FIELD_NAMES[field][1:] if field in _FIELD_NAMES else (name, re.sub("y$", "ie", name) + "s")
    if number > 1:
        return f"{number} {plural}"
    return singular if single else f"1 {singular}"


def _enumerate(parts: list[str]) -> str:
    return " and ".join([", ".join(parts[:-1]), parts[-1]]) if len(parts) > 1 else "".join(parts)


def summarize(items: Iterable[ReviewItem]) -> str:
    """Count the changes in one sentence, such as "6 requirements added; 1 guarantee edited; nothing removed"."""
    counts = Counter((item.kind, (item.field, item.single)) for item in items)
    parts = []
    for kind in (ChangeKind.added, ChangeKind.edited, ChangeKind.removed):
        found = [(field, number) for (key, field), number in counts.items() if key == kind]
        found.sort(key=lambda pair: not is_obligation_field(pair[0][0]))
        fields = [_count(number, *field) for field, number in found[:_NAMED_FIELDS]]
        others = sum(number for _, number in found[_NAMED_FIELDS:])
        if others:
            fields.append(f"{others} other {'value' if others == 1 else 'values'}")
        if fields:
            parts.append(f"{_enumerate(fields)} {kind.value}")
    if not parts:
        return "No visible change"
    if not any(kind == ChangeKind.removed for kind, _ in counts):
        parts.append("nothing removed")
    sentence = "; ".join(parts)
    return sentence[0].upper() + sentence[1:]


# --- Values as sentences ---


def _text(value: Any) -> str:
    """Write any stored value without JSON or Python syntax."""
    if value is None or value == "" or value == [] or value == {}:
        return "(empty)"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return "\n".join(_text(item) for item in value)
    if not isinstance(value, dict):
        return str(value)
    if "statement" in value:
        rest = {k: v for k, v in value.items() if k not in ("id", "pattern", "statement")}
        return "\n".join([str(value["statement"]), *(_lines(rest) if rest else [])])
    if {"given", "when", "then"} <= value.keys():
        steps = [f"Given {value['given']}", f"When {value['when']}", f"Then {value['then']}"]
        steps += [f"And {step}" for step in value.get("and_also") or []]
        rest = {k: v for k, v in value.items() if k not in ("name", "given", "when", "then", "and_also")}
        return "\n".join([*steps, *(_lines(rest) if rest else [])])
    return "\n".join(_lines(value))


def _lines(value: dict[str, Any]) -> list[str]:
    lines = [f"{field_title(str(key))}: {_text(item)}" for key, item in value.items() if item not in ("", None)]
    return lines or ["(empty)"]


def _label(value: Any) -> str:
    if not isinstance(value, dict):
        return ""
    if "statement" in value:
        pattern = str(value.get("pattern", ""))
        return " · ".join(filter(None, (str(value.get("id", "")), _PATTERNS.get(pattern, pattern))))
    return str(value.get("name") or value.get("id") or "")


def _identity(value: Any) -> Any:
    return (value.get("id") or value.get("name")) if isinstance(value, dict) else None


def _edited_texts(before: Any, after: Any) -> tuple[str, str]:
    """Return both texts, naming a changed label or type that the sentence itself leaves out."""
    old, new = _text(before), _text(after)
    labels = _label(before), _label(after)
    if labels[0] != labels[1]:
        old, new = f"{labels[0] or '(no label)'}\n{old}", f"{labels[1] or '(no label)'}\n{new}"
    if old == new:
        old, new = f"{old} ({type(before).__name__})", f"{new} ({type(after).__name__})"
    if old == new:  # The same words in another structure, such as an empty entry removed.
        old, new = f"{old} (stored as {before})", f"{new} (stored as {after})"
    return old, new


# --- Matching ---


def _similarity(before: Any, after: Any) -> float:
    left, right = Counter(_text(before).split()), Counter(_text(after).split())
    return sum((left & right).values()) / max(left.total(), right.total(), 1)


def _take_match(value: Any, candidates: list[Any]) -> Any | None:
    """Remove and return the new version of an old clause: same ID or name, else the most similar text."""
    key = _identity(value)
    same = [c for c in candidates if key is not None and _identity(c) == key]
    if not same:
        free = [c for c in candidates if key is None or _identity(c) is None or _text(c) == _text(value)]
        best = max(free, key=lambda c: _similarity(value, c), default=None)
        same = [best] if best is not None and _similarity(value, best) > _SIMILAR else []
    if not same:
        return None
    candidates.remove(same[0])
    return same[0]


def _item(kind: ChangeKind, field: str, before: Any = None, after: Any = None, *, technical: bool = False, single: bool = False) -> ReviewItem:
    if kind == ChangeKind.edited:
        old, new = _edited_texts(before, after)
    else:
        old = "" if kind == ChangeKind.added else _text(before)
        new = "" if kind == ChangeKind.removed else _text(after)
    return ReviewItem(
        kind, field, _label(before if kind == ChangeKind.removed else after), old, new,
        technical or field in _TECHNICAL_FIELDS,
        single,
    )


def _list_items(field: str, before: list[Any], after: list[Any]) -> list[ReviewItem]:
    added, lost, kept = list(after), [], []
    for value in before:
        if value in added:
            added.remove(value)
            kept.append(_item(ChangeKind.unchanged, field, value, value))
        else:
            lost.append(value)
    items = []
    for value in lost:
        match = _take_match(value, added)
        items.append(
            _item(ChangeKind.removed, field, value) if match is None else _item(ChangeKind.edited, field, value, match)
        )
    items += [_item(ChangeKind.added, field, after=value) for value in added]
    if before != after and not items:
        items.append(ReviewItem(ChangeKind.edited, field, "Order", _text(before), _text(after)))
    return items + kept


def _field_items(field: str, before: Any, after: Any) -> list[ReviewItem]:
    old_empty, new_empty = (value in (None, "", [], {}) for value in (before, after))
    if old_empty and new_empty:
        return [] if before == after else [_item(ChangeKind.edited, field, before, after, technical=True)]
    if isinstance(before or after, list) and isinstance(after or before, list):
        return _list_items(field, before or [], after or [])
    if before == after:
        return [_item(ChangeKind.unchanged, field, before, after)]
    if old_empty:
        return [_item(ChangeKind.added, field, after=after, single=True)]
    if new_empty:
        return [_item(ChangeKind.removed, field, before, single=True)]
    return [_item(ChangeKind.edited, field, before, after, single=True)]


def _flatten(fields: dict[str, Any]) -> dict[str, Any]:
    """Lift the payload to the level of the title. A key of both keeps its place under the payload."""
    payload = fields.get("payload")
    flat = {k: v for k, v in fields.items() if k != "requirement_review" and not (k == "payload" and isinstance(payload, dict))}
    for key, value in (payload or {}).items() if isinstance(payload, dict) else ():
        flat[f"payload {key}" if key in flat else key] = value
    return flat


def review_entry(entry: ApprovalDiffEntry, *, deletion: bool = False) -> ReviewEntry:
    """List every item of one entity, lost obligations first."""
    before, after = _flatten(entry.before), {} if deletion else _flatten(entry.after)
    items = [
        item for field in dict.fromkeys([*before, *after]) for item in _field_items(field, before.get(field), after.get(field))
    ]
    order = list(ChangeKind)
    first = {field: n for n, field in enumerate(dict.fromkeys(i.field for i in sorted(items, key=lambda i: not i.obligation)))}
    items.sort(key=lambda i: (not is_obligation_field(i.field), first[i.field], order.index(i.kind)))
    return ReviewEntry(entry.entity_id, entry.entity_kind, entry.entity_title, tuple(items))


def conflict_fields(entry: ApprovalDiffEntry) -> list[tuple[str, str, str]]:
    """Pair what an existing and a new specification say, field by field."""
    fields = sorted(dict.fromkeys([*entry.before, *entry.after]), key=lambda field: field != "title")
    return [(field_title(field), _text(entry.before.get(field)), _text(entry.after.get(field))) for field in fields]


def text_parts(before: str, after: str) -> list[tuple[ChangeKind, str]]:
    """Split an edited text into kept, removed and added words. Unrelated texts are shown one after the other."""
    left, right = _WORDS.findall(before), _WORDS.findall(after)
    matcher = difflib.SequenceMatcher(None, left, right, autojunk=False)
    if matcher.ratio() < _SIMILAR:
        return [(ChangeKind.removed, before), (ChangeKind.unchanged, "\n"), (ChangeKind.added, after)]
    parts: list[tuple[ChangeKind, str]] = []
    old = new = ""
    for tag, i1, i2, j1, j2 in [*matcher.get_opcodes(), ("equal", len(left), len(left), 0, 0)]:
        same = "".join(left[i1:i2])
        if tag != "equal":
            old, new = old + same, new + "".join(right[j1:j2])
        elif (old or new) and i2 < len(left) and not re.search(r"\w", same):
            old, new = old + same, new + same  # A space between two changes does not separate them.
        else:
            changes = ((ChangeKind.removed, old), (ChangeKind.added, new), (ChangeKind.unchanged, same))
            parts += [(kind, text) for kind, text in changes if text]
            old = new = ""
    return parts


# --- The request in words ---


def _question(req: ApprovalRequest, entries: tuple[ReviewEntry, ...]) -> tuple[str, str, str]:
    """Return the headline, what the agent asks, and what approval does."""
    operation, payload = req.action.operation, req.action.payload
    entry = entries[0] if entries else ReviewEntry("", "", req.title, ())
    name = f"{entry.entity_id}: {entry.title}"
    kind = "specification" if entry.entity_kind == "spec" else entry.entity_kind.replace("_", " ")
    count = len(entries)
    if operation == "node.update":
        return f"Change {name}", f"Change one {kind}", f"{entry.entity_id} is updated at once. Code does not change."
    if operation == CONFLICT:
        new, others = payload["spec_id"], _enumerate(list(payload["existing_ids"]))
        return f"{new} disagrees with {others}", "Decide between specifications that disagree", "Nothing changes until you decide."
    if operation == "batch.apply":
        return f"Change {count} specifications", f"Change {count} specifications in one step", "All of them are updated, or none if one has changed meanwhile."
    if operation == "node.delete":
        return f"Delete {name}", f"Delete one {kind}", f"{entry.entity_id} is deleted with its links and code bindings."
    if operation == "edge.remove":
        return req.title, f"Remove a link that protects {count} {'specification' if count == 1 else 'specifications'}", "The link is removed and the protection below is lowered."
    if operation == "binding.remove":
        return f"Remove binding {name}", "Remove the link between a specification and its code", "The binding is removed. The code stays."
    if operation == "workflow.transition":
        return f"Move task {name}", f"Move the task to {field_title(str(payload.get('to_stage')))}", "The task continues in the new stage."
    if operation == "instruction.update":
        return f"Change instruction {name}", "Change a protected instruction for agents", "Agents follow the new text from now on."
    if operation == "exclusion.add":
        return f"Exclude {entry.title}", "Stop checking the files or symbols that match a rule", "The rule applies from the next check."
    if operation == "exclusion.toggle":
        verb = "Enable" if payload.get("enabled") else "Disable"
        return f"{verb} exclusion {entry.title}", f"{verb} an exclusion rule", "The change applies from the next check."
    if operation == "exclusion.remove":
        return f"Remove exclusion {entry.title}", "Check again what a rule excludes", "The rule is deleted."
    if operation == "flow.propose":
        verb = "Update" if payload.get("is_update") else "Create"
        return f"{verb} flow {name}", f"{verb} a project flow", "The flow is saved as a new version."
    if operation == "flow.delete":
        return f"Delete flow {name}", "Delete a project flow", "The flow is deleted with all its versions."
    if operation == "agent.decision" and any(option.get("id") != "implement" for option in req.diff.options[:1]):
        return entry.title, "Choose one of the options", "Your choice is recorded for the agent."
    if operation == "agent.decision":
        return entry.title, "Choose what happens to a suggestion", "Implement creates a specification. Defer keeps the idea for later. Dismiss refuses it."
    return req.title, req.title, "The operation runs at once."


def _warnings(req: ApprovalRequest, entries: tuple[ReviewEntry, ...]) -> tuple[str, ...]:
    warnings = []
    if req.impact.policy_relaxed or req.action.operation == "edge.remove":
        warnings.append("Approval lowers the protection of a specification.")
    if req.trigger.policy == CONFLICT_CHANGE:
        warnings.append(f"You asked for this change to solve the conflict with {req.trigger.policy_source}.")
    lost = sum(entry.obligations for entry in entries)
    if lost and req.action.operation not in ("node.delete", CONFLICT):
        subject = "1 existing obligation is" if lost == 1 else f"{lost} existing obligations are"
        warnings.append(f"{subject} edited or removed. Check that tests still cover the new behavior.")
    return tuple(warnings)


def stale_reasons(conflicts: Iterable[str]) -> str:
    """Say what changed since the agent wrote the request (S005)."""
    return "This request is out of date, so it cannot be applied. " + " ".join(conflicts)


def revision_prompt(req: ApprovalRequest, conflicts: Iterable[str] = ()) -> str:
    """Write the text that asks an agent for a new version of a request."""
    reasons = " ".join(conflicts)
    if not reasons and req.resolution is not None:
        reasons = f"Feedback: {req.resolution.note}"
    if req.action.operation == CONFLICT:
        return (
            f"The conflict of GroundControl request {req.id} ({req.title}) is out of date. {reasons} Run "
            f"`spec node review {req.action.payload['spec_id']}` to compare the present texts again."
        )
    return (
        f"Revise the GroundControl approval request {req.id} ({req.title}): read it with "
        f"`spec approvals get {req.id}`. {reasons} Read the current revision of each target, update the "
        f"proposal and submit it again with `--revises {req.id}`."
    )


def revision_changes(earlier: ApprovalRequest, req: ApprovalRequest) -> tuple[ReviewEntry, ...]:
    """Compare what two versions of a proposal would leave in place, for each entity of the new one."""
    proposed = {entry.entity_id: entry.after for entry in earlier.diff.entries}
    entries = (
        review_entry(entry.model_copy(update={"before": proposed[entry.entity_id]}))
        for entry in req.diff.entries
        if entry.entity_id in proposed
    )
    return tuple(entry for entry in entries if entry.changes)


def _grouped(ids: Iterable[str]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    for entity_id in ids:
        prefix = entity_id.rstrip("0123456789-")
        groups.setdefault(_ENTITY_GROUPS.get(prefix, "Other"), []).append(entity_id)
    return groups


def review_request(req: ApprovalRequest) -> ApprovalReview:
    """Describe a request of any operation, including requests stored by older versions."""
    deletion = req.action.operation in _DELETIONS
    entries = tuple(review_entry(entry, deletion=deletion) for entry in req.diff.entries)
    headline, question, effect = _question(req, entries)
    created = not any(entry.before for entry in req.diff.entries)
    summary = "" if deletion or created or req.action.operation in ("agent.decision", CONFLICT) else summarize(
        item for entry in entries for item in entry.changes
    )
    return ApprovalReview(
        headline=headline.replace("->", "→"),
        summary=summary,
        question=question,
        effect=effect,
        warnings=_warnings(req, entries),
        rationale=_LEGACY_NOTICE.sub("", req.rationale),
        entries=tuple(sorted(entries, key=lambda entry: -entry.obligations)),
        direct=_grouped(req.impact.direct),
        transitive=_grouped(req.impact.transitive),
    )
