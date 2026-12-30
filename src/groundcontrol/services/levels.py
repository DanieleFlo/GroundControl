"""Says how deep a specification is, and whether it speaks about code instead of behavior (S023)."""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterable, Mapping

from groundcontrol.ir.models import EdgeType, SpecEdge, SpecNode

_FILES = re.compile(r"[\w./-]+\.(?:py|js|ts|css|html|lean)\b")
_NORMATIVE_FIELDS = ("intent", "property", "rule", "preconditions", "postconditions", "constraints")


def below(ids: Iterable[str], edges: Iterable[SpecEdge]) -> dict[str, set[str]]:
    """Return the specifications directly below each one: its children and what refines it."""
    found: dict[str, set[str]] = {sid: set() for sid in ids}
    for edge in edges:
        if edge.source not in found or edge.target not in found:
            continue
        if edge.type == EdgeType.parent_of:
            found[edge.source].add(edge.target)
        elif edge.type in (EdgeType.refines, EdgeType.implements):
            found[edge.target].add(edge.source)
    return found


def levels(children: Mapping[str, set[str]]) -> dict[str, int]:
    """Number the levels from the top, without a limit. A specification is below all of those above it."""
    above = dict.fromkeys(children, 0)
    for kids in children.values():
        for kid in kids:
            above[kid] += 1
    found = dict.fromkeys(children, 0)
    ready = deque(sid for sid, count in above.items() if count == 0)
    while ready:  # What a cycle encloses is never ready, and keeps the level reached so far.
        current = ready.popleft()
        for kid in children[current]:
            found[kid] = max(found[kid], found[current] + 1)
            above[kid] -= 1
            if above[kid] == 0:
                ready.append(kid)
    return found


def code_names(node: SpecNode, symbols: Iterable[str]) -> list[str]:
    """List the files, classes and functions that the normative text of a specification names."""
    payload = node.payload
    parts = [payload.get(field) for field in _NORMATIVE_FIELDS]
    parts += [item.get("statement") for item in payload.get("requirements") or [] if isinstance(item, dict)]
    text = "\n".join(str(part) for part in parts if part)
    # A plain word, such as "status", is also the name of a function: only compound names are certain.
    compound = {name for name in symbols if "_" in name.strip("_") or re.search(r"[a-z][A-Z]", name)}
    return sorted({*_FILES.findall(text), *compound.intersection(re.findall(r"\w+", text))})
