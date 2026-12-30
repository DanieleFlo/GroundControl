"""Before/now comparison graph for two versions of a Project Flow (S054, THM065)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from typing import Any

from groundcontrol.ir.flows import FlowDiffStatus, FlowEdge, FlowNode, FlowPresence, FlowVersion
from groundcontrol.ir.models import SpecEdge, SpecNode
from groundcontrol.services.flow_clustering import build_cluster_hierarchy, estimate_node_size

_UNCHANGED = FlowDiffStatus.unchanged.value
_ADDED = FlowDiffStatus.added.value
_MODIFIED = FlowDiffStatus.modified.value
_REMOVED = FlowDiffStatus.removed.value
_PRESENCE_BY_STATUS = {_ADDED: FlowPresence.now.value, _REMOVED: FlowPresence.before.value}
_PAIR_PADDING = 12
_PAIR_TAG_GAP = 34

type _Fields = dict[str, str]
type _Side[T] = dict[str, T]


def _node_fields(node: FlowNode) -> _Fields:
    return {
        "Label": node.label,
        "Shape": node.kind.value,
        "Description": node.description,
        "Specifications": ", ".join(sorted(node.spec_ids)),
        "Code symbols": ", ".join(sorted(node.symbol_refs)),
    }


def _edge_fields(edge: FlowEdge, nodes: _Side[FlowNode]) -> _Fields:
    return {
        "Route": f"{nodes[edge.source].label} → {nodes[edge.target].label}",
        "Label": edge.label,
        "Type": edge.kind.value,
    }


def _edge_key(edge: FlowEdge) -> tuple[str, ...]:
    return edge.source, edge.target, edge.kind.value, edge.label


def _classify[T](before: _Side[T], now: _Side[T], key: Callable[[T], object]) -> dict[str, str]:
    """Classify every element ID, listing current elements first and removed ones last."""
    statuses: dict[str, str] = {}
    for item_id in [*now, *(item for item in before if item not in now)]:
        if item_id not in before:
            statuses[item_id] = _ADDED
        elif item_id not in now:
            statuses[item_id] = _REMOVED
        else:
            changed = key(before[item_id]) != key(now[item_id])
            statuses[item_id] = _MODIFIED if changed else _UNCHANGED
    return statuses


def _spec_chips(node: FlowNode, other: FlowNode | None, only_here: str) -> list[dict[str, str]]:
    """Mark the specifications that `node` links and `other` does not."""
    shared = set(other.spec_ids) if other else set()
    return [
        {"id": sid, "diff_status": _UNCHANGED if sid in shared else only_here} for sid in node.spec_ids
    ]


def _side_box(node: FlowNode, chips: list[dict[str, str]]) -> dict[str, Any]:
    width, height = estimate_node_size(
        node.label, kind=node.kind.value, spec_count=len(chips), show_specs=True
    )
    return {
        "label": node.label,
        "kind": node.kind.value,
        "description": node.description,
        "specs": chips,
        "width": width,
        "height": height,
    }


def _attach_pair(entry: dict[str, Any], before: FlowNode, now: FlowNode) -> None:
    """Expand a changed node so that both versions fit in the same place."""
    boxes = {
        "before_box": _side_box(before, _spec_chips(before, now, _REMOVED)),
        "now_box": _side_box(now, _spec_chips(now, before, _ADDED)),
    }
    width = max(box["width"] for box in boxes.values())
    for box in boxes.values():
        box["width"] = width
    heights = sum(box["height"] for box in boxes.values())
    entry.update(
        boxes,
        width=width + 2 * _PAIR_PADDING,
        height=heights + _PAIR_TAG_GAP + 2 * _PAIR_PADDING,
    )


def _merge_edges(
    before: _Side[FlowEdge], now: _Side[FlowEdge], statuses: dict[str, str]
) -> tuple[list[FlowEdge], dict[str, str], dict[str, str]]:
    """Keep one entry per side for changed edges, so that a previous route stays visible."""
    merged: list[FlowEdge] = []
    presence: dict[str, str] = {}
    diffs: dict[str, str] = {}
    for edge_id, status in statuses.items():
        if status == _MODIFIED:
            sides = [(FlowPresence.before.value, before), (FlowPresence.now.value, now)]
        else:
            sides = [
                (
                    _PRESENCE_BY_STATUS.get(status, FlowPresence.both.value),
                    before if status == _REMOVED else now,
                )
            ]
        for side, source in sides:
            key = f"{side}:{edge_id}"
            merged.append(source[edge_id].model_copy(update={"id": key}))
            presence[key] = side
            diffs[key] = status
    return merged, presence, diffs


def _annotate_level(
    level: dict[str, Any],
    before: _Side[FlowNode],
    now: _Side[FlowNode],
    statuses: dict[str, str],
) -> None:
    """Add presence, change counts and paired boxes to one zoom level."""
    for entry in level["nodes"]:
        if entry["is_cluster"]:
            counts = Counter(statuses[member] for member in entry["member_ids"])
            entry["diff_counts"] = {status: counts[status] for status in (_ADDED, _MODIFIED, _REMOVED)}
            sides = {_PRESENCE_BY_STATUS.get(statuses[m], FlowPresence.both.value) for m in entry["member_ids"]}
            entry["presence"] = sides.pop() if len(sides) == 1 else FlowPresence.both.value
            for child in entry["children"]:
                child["presence"] = _PRESENCE_BY_STATUS.get(child["diff_status"], FlowPresence.both.value)
            continue
        status = entry["diff_status"]
        entry["presence"] = _PRESENCE_BY_STATUS.get(status, FlowPresence.both.value)
        if status == _MODIFIED and level["show_specs"]:
            _attach_pair(entry, before[entry["id"]], now[entry["id"]])


def _change(
    kind: str,
    item_id: str,
    status: str,
    sides: tuple[_Fields, _Fields],
    node_ids: list[str],
) -> dict[str, Any]:
    old, new = sides
    title_field = "Label" if kind == "node" else "Route"
    return {
        "kind": kind,
        "id": item_id,
        "status": status,
        "title": (new or old)[title_field],
        "node_ids": node_ids,
        "fields": [
            {"name": name, "before": old.get(name, ""), "now": new.get(name, "")}
            for name in (new or old)
            if old.get(name, "") != new.get(name, "")
        ],
    }


def _list_changes(
    nodes: tuple[_Side[FlowNode], _Side[FlowNode]],
    edges: tuple[_Side[FlowEdge], _Side[FlowEdge]],
    node_diffs: dict[str, str],
    edge_diffs: dict[str, str],
) -> list[dict[str, Any]]:
    """Describe every change with its complete before and now content."""
    changes: list[dict[str, Any]] = []
    for node_id, status in node_diffs.items():
        if status != _UNCHANGED:
            old, new = (_node_fields(side[node_id]) if node_id in side else {} for side in nodes)
            changes.append(_change("node", node_id, status, (old, new), [node_id]))
    for edge_id, status in edge_diffs.items():
        if status != _UNCHANGED:
            present = [(e[edge_id], n) for e, n in zip(edges, nodes, strict=True) if edge_id in e]
            old, new = (
                _edge_fields(e[edge_id], n) if edge_id in e else {} for e, n in zip(edges, nodes, strict=True)
            )
            touched = dict.fromkeys(end for edge, _ in present for end in (edge.source, edge.target))
            changes.append(_change("edge", edge_id, status, (old, new), list(touched)))
    return changes


def _summarize(node_diffs: dict[str, str], edge_diffs: dict[str, str]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for prefix, diffs in (("nodes", node_diffs), ("edges", edge_diffs)):
        counts = Counter(diffs.values())
        summary |= {f"{prefix}_{status}": counts[status] for status in (_ADDED, _MODIFIED, _REMOVED)}
    summary["has_structural_changes"] = any(summary.values())
    return summary


def build_flow_comparison(
    first: FlowVersion,
    second: FlowVersion,
    spec_nodes: dict[str, SpecNode],
    spec_edges: list[SpecEdge],
) -> dict[str, Any]:
    """Merge two versions, in either order, into one graph that shows before and now."""
    if first.version == second.version:
        raise ValueError(f"Version v{first.version} cannot be compared with itself.")
    earlier, later = sorted((first, second), key=lambda item: item.version)
    before, now = ({node.id: node for node in ver.nodes} for ver in (earlier, later))
    old_edges, new_edges = ({edge.id: edge for edge in ver.edges} for ver in (earlier, later))
    node_diffs = _classify(before, now, _node_fields)
    edge_diffs = _classify(old_edges, new_edges, _edge_key)
    merged_nodes = {**before, **now}
    merged_edges, edge_presence, merged_edge_diffs = _merge_edges(old_edges, new_edges, edge_diffs)
    specs_view = {
        node_id: _spec_chips(node, before.get(node_id), _ADDED)
        if node_id in now
        else _spec_chips(node, None, _REMOVED)
        for node_id, node in merged_nodes.items()
    }
    hierarchy = build_cluster_hierarchy(
        list(merged_nodes.values()),
        merged_edges,
        spec_nodes,
        spec_edges,
        node_diffs=node_diffs,
        edge_diffs=merged_edge_diffs,
        edge_presence=edge_presence,
        node_specs_view=specs_view,
    )
    for level in hierarchy["levels"]:
        _annotate_level(level, before, now, node_diffs)
    return {
        "before_version": earlier.version,
        "now_version": later.version,
        "summary": _summarize(node_diffs, edge_diffs),
        "node_diffs": node_diffs,
        "edge_diffs": edge_diffs,
        "changes": _list_changes((before, now), (old_edges, new_edges), node_diffs, edge_diffs),
        "hierarchy": hierarchy,
    }
