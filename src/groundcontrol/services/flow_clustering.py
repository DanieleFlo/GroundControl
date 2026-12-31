"""Deterministic hierarchy-guided Leiden clustering, multi-level aggregate tree, and SVG previews.

Literature foundations (avoiding ad-hoc reinvention):
- Elmqvist & Fekete (2010), "Hierarchical Aggregation for Information Visualization:
  Overview, Techniques, and Design Guidelines", IEEE TVCG.
  Establishes the aggregate-tree model, visual entity budgets, and coupled zooming/drilling.
- Traag, Waltman & van Eck (2019), "From Louvain to Leiden: guaranteeing well-connected
  communities", Scientific Reports 9, 5233.
  Constant Potts Model (CPM) local moving + refinement guaranteeing connected communities.
- Tzerpos & Holt (2000), "ACDC: An Algorithm for Comprehension-Driven Clustering", WCRE.
  Demonstrates that incorporating prior hierarchy stabilizes software clusters and improves comprehension.
- Mancoridis et al. (1999), "Bunch: A Clustering Tool for the Recovery and Maintenance of
  Software System Structures", ICSM.
  Defines Modularization Quality (MQ) balancing cohesion against inter-cluster coupling.
- Sugiyama, Tagawa & Toda (1981) and Schulze, Spönemann & von Hanxleden (2014),
  "Drawing Layered Graphs with Port Constraints", JVLC 25(2) (ELK Layered).
- Misue, Eades, Lai & Sugiyama (1995), "Layout Adjustment and the Mental Map", JVLC 6(2).
  Motivates strict determinism so clusters do not jump unpredictably across zoom or sync updates.
"""

from __future__ import annotations

import math
from collections import Counter, deque
from dataclasses import dataclass
from html import escape  # `xml.sax.saxutils` would load the web client at every command.
from typing import Any

from groundcontrol.ir.flows import FlowDiffStatus, FlowEdge, FlowNode, FlowPresence, FlowSyncStatus
from groundcontrol.ir.models import EdgeType, NodeKind, SpecEdge, SpecNode

_SEMANTIC_EDGE_TYPES: frozenset[EdgeType] = frozenset(
    {
        EdgeType.depends_on,
        EdgeType.refines,
        EdgeType.constrains,
        EdgeType.implements,
        EdgeType.verifies,
    }
)


@dataclass(frozen=True)
class ClusteringWeights:
    """Convex-style weighting across hierarchy, semantic spec edges, and flow topology."""

    hierarchy: float = 0.50
    spec_relations: float = 0.25
    flow_topology: float = 0.25


DEFAULT_WEIGHTS = ClusteringWeights(hierarchy=0.34, spec_relations=0.33, flow_topology=0.33)

BENCHMARK_PROFILES: dict[str, ClusteringWeights] = {
    "balanced": DEFAULT_WEIGHTS,
    "hierarchy_guided": ClusteringWeights(hierarchy=0.50, spec_relations=0.25, flow_topology=0.25),
    "pure_hierarchy": ClusteringWeights(hierarchy=1.00, spec_relations=0.00, flow_topology=0.00),
    "pure_flow": ClusteringWeights(hierarchy=0.00, spec_relations=0.00, flow_topology=1.00),
    "spec_centric": ClusteringWeights(hierarchy=0.40, spec_relations=0.45, flow_topology=0.15),
}


def _ancestor_chain(spec_id: str, parent_map: dict[str, str]) -> list[str]:
    """Return ordered `[spec_id, parent, grandparent, ...]` cycle-safely."""
    chain: list[str] = []
    seen: set[str] = set()
    current: str | None = spec_id
    while current is not None and current not in seen:
        chain.append(current)
        seen.add(current)
        current = parent_map.get(current)
    return chain


def _scope_similarity(scope_a: str, scope_b: str) -> float:
    """Normalized common prefix length between dotted specification scopes."""
    if not scope_a or not scope_b:
        return 0.0
    parts_a = scope_a.split(".")
    parts_b = scope_b.split(".")
    common = 0
    for pa, pb in zip(parts_a, parts_b, strict=False):
        if pa == pb:
            common += 1
        else:
            break
    denom = max(len(parts_a), len(parts_b))
    return common / denom if denom > 0 else 0.0


def _hierarchy_pair_score(
    specs_a: list[str],
    specs_b: list[str],
    parent_map: dict[str, str],
    spec_nodes: dict[str, SpecNode],
) -> float:
    """Maximum normalized LCA depth or scope similarity between two nodes' spec sets."""
    if not specs_a or not specs_b:
        return 0.0
    best = 0.0
    for sa in specs_a:
        chain_a = _ancestor_chain(sa, parent_map)
        pos_a = {sid: idx for idx, sid in enumerate(chain_a)}
        node_a = spec_nodes.get(sa)
        for sb in specs_b:
            if sa == sb:
                return 1.0
            chain_b = _ancestor_chain(sb, parent_map)
            shared_depth = 0.0
            for idx_b, sid in enumerate(chain_b):
                if sid in pos_a:
                    dist = pos_a[sid] + idx_b
                    # Depth bonus favors close siblings (dist=2) over distant root sharing
                    shared_depth = 1.0 / (1.0 + 0.5 * dist)
                    break
            node_b = spec_nodes.get(sb)
            scope_sim = _scope_similarity(
                node_a.scope if node_a else "",
                node_b.scope if node_b else "",
            )
            best = max(best, shared_depth, scope_sim * 0.85)
    return min(1.0, best)


def build_affinity_graph(
    nodes: list[FlowNode],
    edges: list[FlowEdge],
    spec_nodes: dict[str, SpecNode],
    spec_edges: list[SpecEdge],
    weights: ClusteringWeights = DEFAULT_WEIGHTS,
) -> tuple[dict[str, dict[str, float]], dict[str, set[str]]]:
    """Build deterministic undirected weighted affinity matrix and flow adjacency sets."""
    node_ids = sorted(n.id for n in nodes)
    node_map = {n.id: n for n in nodes}
    affinity: dict[str, dict[str, float]] = {nid: {} for nid in node_ids}
    flow_adj: dict[str, set[str]] = {nid: set() for nid in node_ids}

    parent_map: dict[str, str] = {}
    spec_rel_adj: dict[str, set[str]] = {}
    for se in spec_edges:
        if se.type == EdgeType.parent_of:
            parent_map[se.target] = se.source
        elif se.type in _SEMANTIC_EDGE_TYPES:
            spec_rel_adj.setdefault(se.source, set()).add(se.target)
            spec_rel_adj.setdefault(se.target, set()).add(se.source)

    for edge in edges:
        if edge.source in flow_adj and edge.target in flow_adj and edge.source != edge.target:
            flow_adj[edge.source].add(edge.target)
            flow_adj[edge.target].add(edge.source)

    for i, u in enumerate(node_ids):
        specs_u = node_map[u].spec_ids
        spec_set_u = set(specs_u)
        for v in node_ids[i + 1 :]:
            specs_v = node_map[v].spec_ids
            spec_set_v = set(specs_v)
            h_score = _hierarchy_pair_score(specs_u, specs_v, parent_map, spec_nodes)

            # Semantic spec edge affinity
            rel_hits = 0
            for su in specs_u:
                rel_hits += len(spec_rel_adj.get(su, set()) & spec_set_v)
            s_score = min(1.0, rel_hits / max(1, min(len(spec_set_u), len(spec_set_v)))) if (
                spec_set_u and spec_set_v
            ) else 0.0

            f_score = 1.0 if v in flow_adj[u] else 0.0

            w = (
                weights.hierarchy * h_score
                + weights.spec_relations * s_score
                + weights.flow_topology * f_score
            )
            if w > 0.0:
                affinity[u][v] = round(w, 6)
                affinity[v][u] = round(w, 6)

    return affinity, flow_adj


def _connected_components(
    members: list[str],
    affinity: dict[str, dict[str, float]],
    flow_adj: dict[str, set[str]],
) -> list[list[str]]:
    """Split a candidate community into internally connected components (Leiden refinement)."""
    member_set = set(members)
    visited: set[str] = set()
    components: list[list[str]] = []
    for start in sorted(members):
        if start in visited:
            continue
        comp: list[str] = []
        queue: deque[str] = deque([start])
        visited.add(start)
        while queue:
            curr = queue.popleft()
            comp.append(curr)
            neighbors = set(affinity.get(curr, {}).keys()) | flow_adj.get(curr, set())
            for nxt in sorted(neighbors):
                if nxt in member_set and nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)
        components.append(sorted(comp))
    components.sort(key=lambda c: c[0])
    return components


def leiden_cpm_partition(
    node_ids: list[str],
    affinity: dict[str, dict[str, float]],
    flow_adj: dict[str, set[str]],
    resolution: float = 0.35,
    max_iters: int = 20,
) -> list[list[str]]:
    """Deterministic Leiden-inspired CPM community detection with connectivity guarantee."""
    ordered = sorted(node_ids)
    if len(ordered) <= 1:
        return [ordered] if ordered else []

    # Start with singleton communities identified by their minimum member ID
    comm_of: dict[str, str] = {nid: nid for nid in ordered}
    members_of: dict[str, set[str]] = {nid: {nid} for nid in ordered}

    for _ in range(max_iters):
        moved = False
        for u in ordered:
            cur_c = comm_of[u]
            candidate_comms = sorted(
                {comm_of[v] for v in affinity.get(u, {}) if v != u} | {cur_c}
            )
            cur_size_without = len(members_of[cur_c]) - 1
            cur_weight = sum(
                w for v, w in affinity.get(u, {}).items() if v in members_of[cur_c] and v != u
            )
            cur_gain = cur_weight - resolution * cur_size_without

            best_c = cur_c
            best_gain = cur_gain
            for cand in candidate_comms:
                if cand == cur_c:
                    continue
                cand_members = members_of[cand]
                cand_weight = sum(w for v, w in affinity.get(u, {}).items() if v in cand_members)
                cand_gain = cand_weight - resolution * len(cand_members)
                if cand_gain > best_gain + 1e-9 or (
                    abs(cand_gain - best_gain) <= 1e-9 and cand < best_c
                ):
                    best_c = cand
                    best_gain = cand_gain

            if best_c != cur_c:
                members_of[cur_c].remove(u)
                if not members_of[cur_c]:
                    del members_of[cur_c]
                members_of[best_c].add(u)
                comm_of[u] = best_c
                moved = True
        if not moved:
            break

    # Leiden refinement phase: guarantee every community is internally connected
    refined: list[list[str]] = []
    for members in members_of.values():
        refined.extend(_connected_components(sorted(members), affinity, flow_adj))
    refined.sort(key=lambda c: c[0])
    return refined


def _unique_cluster_labels(
    member_groups: list[list[FlowNode]],
    spec_nodes: dict[str, SpecNode],
    parent_map: dict[str, str],
) -> list[str]:
    """Generate distinct, concise labels avoiding generic project roots."""
    raw = [_cluster_label(group, spec_nodes, parent_map) for group in member_groups]
    counts = Counter(raw)
    result: list[str] = []
    used: set[str] = set()
    for idx, label in enumerate(raw):
        if counts[label] == 1 and label not in used:
            result.append(label)
            used.add(label)
            continue
        group = member_groups[idx]
        first = group[0].label
        last = group[-1].label
        if len(group) == 1:
            candidate = first
        else:
            short_first = first.split()[0][:12]
            short_last = last.split()[-1][:12]
            candidate = f"{short_first} -> {short_last}" if short_first != short_last else first
        if candidate in used:
            candidate = f"{candidate} ({len(group)})"
        result.append(candidate if len(candidate) <= 30 else candidate[:27] + "...")
        used.add(result[-1])
    return result


def _cluster_label(
    member_nodes: list[FlowNode],
    spec_nodes: dict[str, SpecNode],
    parent_map: dict[str, str],
) -> str:
    """Derive a concise, deterministic human-readable label for a cluster."""
    if len(member_nodes) == 1:
        return member_nodes[0].label
    spec_ids = [sid for n in member_nodes for sid in n.spec_ids]
    if spec_ids:
        ancestor_counts: Counter[str] = Counter()
        for sid in spec_ids:
            for anc in _ancestor_chain(sid, parent_map):
                anc_node = spec_nodes.get(anc)
                if anc_node is not None and anc_node.kind == NodeKind.project:
                    continue
                ancestor_counts[anc] += 1
        # Prefer the deepest shared non-project ancestor with coverage >= 2 specs
        best_anc = None
        best_key = (-1, -1, "")
        for anc_id, count in ancestor_counts.items():
            if count < 2:
                continue
            node = spec_nodes.get(anc_id)
            title = node.title if node else anc_id
            depth = len(_ancestor_chain(anc_id, parent_map))
            key = (count, depth, title)
            if key > best_key:
                best_key = key
                best_anc = title
        if best_anc:
            return best_anc if len(best_anc) <= 32 else best_anc[:29] + "..."
    # Fallback: dominant scope tail or entry->exit summary
    scopes = [
        spec_nodes[sid].scope.split(".")[-1]
        for sid in spec_ids
        if sid in spec_nodes and spec_nodes[sid].scope and spec_nodes[sid].scope != "groundcontrol"
    ]
    if scopes:
        common_scope = sorted(Counter(scopes).items(), key=lambda item: (-item[1], item[0]))[0][0]
        return common_scope.replace("_", " ").title()
    return f"{member_nodes[0].label} (+{len(member_nodes) - 1})"


def _aggregate_edges(
    edges: list[FlowEdge],
    membership: dict[str, str],
    edge_diffs: dict[str, str],
    edge_presence: dict[str, str],
) -> list[dict[str, Any]]:
    """Aggregate base flow edges into meta-edges, keeping the sides of a comparison apart."""
    grouped: dict[tuple[str, str, str], dict[str, Any]] = {}
    for edge in sorted(edges, key=lambda e: e.id):
        src = membership.get(edge.source)
        tgt = membership.get(edge.target)
        if not src or not tgt or src == tgt:
            continue
        presence = edge_presence.get(edge.id, FlowPresence.both.value)
        suffix = "" if presence == FlowPresence.both.value else f":{presence}"
        key = (src, tgt, presence)
        bucket = grouped.setdefault(
            key,
            {
                "id": f"me:{src}->{tgt}{suffix}",
                "source": src,
                "target": tgt,
                "count": 0,
                "kinds": set(),
                "edge_ids": [],
                "labels": [],
                "diff_status": FlowDiffStatus.unchanged.value,
                "presence": presence,
            },
        )
        bucket["count"] += 1
        bucket["kinds"].add(edge.kind.value)
        bucket["edge_ids"].append(edge.id)
        if edge.label:
            bucket["labels"].append(edge.label)
        d = edge_diffs.get(edge.id, FlowDiffStatus.unchanged.value)
        if d != FlowDiffStatus.unchanged.value and bucket["diff_status"] == FlowDiffStatus.unchanged.value:
            bucket["diff_status"] = d

    result: list[dict[str, Any]] = []
    for key in sorted(grouped):
        item = grouped[key]
        kinds = sorted(item["kinds"])
        label = item["labels"][0] if item["count"] == 1 and item["labels"] else (
            f"{item['count']} links" if item["count"] > 1 else ""
        )
        result.append(
            {
                "id": item["id"],
                "source": item["source"],
                "target": item["target"],
                "count": item["count"],
                "kind": kinds[0] if kinds else "flow",
                "kinds": kinds,
                "edge_ids": item["edge_ids"],
                "label": label,
                "diff_status": item["diff_status"],
                "presence": item["presence"],
            }
        )
    return result


def estimate_node_size(
    label: str,
    *,
    kind: str = "process",
    spec_count: int = 0,
    show_specs: bool = False,
) -> tuple[int, int]:
    """Compute generous deterministic bounding-box dimensions for ELK layout."""
    if kind == "decision":
        width = max(214, min(268, 96 + len(label) * 6))
        height = 128 if (show_specs and spec_count > 0) else 104
        return width, height
    width = max(216, min(268, 64 + len(label) * 6))
    height = 70
    if kind == "store":
        height += 14
    if show_specs:
        rows = math.ceil(spec_count / 3) if spec_count > 0 else 0
        height = max(height + 28, 76 + rows * 24 + (14 if kind == "store" else 0))
        width = max(width, 232)
    return width, height


def _fallback_balanced_halves(
    nodes: list[FlowNode],
    edges: list[FlowEdge],
) -> tuple[tuple[str, ...], ...]:
    """Deterministically split nodes into 2-3 topological phases when CPM yields a single cluster."""
    ordered_ids = [n.id for n in nodes]
    indeg: dict[str, int] = dict.fromkeys(ordered_ids, 0)
    out_adj: dict[str, list[str]] = {nid: [] for nid in ordered_ids}
    for e in sorted(edges, key=lambda item: item.id):
        if e.source in indeg and e.target in indeg and e.source != e.target:
            out_adj[e.source].append(e.target)
            indeg[e.target] += 1
    rank: dict[str, int] = {}
    queue: deque[str] = deque(sorted(nid for nid, d in indeg.items() if d == 0))
    while queue:
        u = queue.popleft()
        r = rank.get(u, 0)
        for v in sorted(out_adj.get(u, [])):
            rank[v] = max(rank.get(v, 0), r + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
    sorted_by_rank = sorted(ordered_ids, key=lambda nid: (rank.get(nid, 0), nid))
    if len(sorted_by_rank) >= 8:
        k = 3
    else:
        k = 2
    chunk = math.ceil(len(sorted_by_rank) / k)
    groups = [
        tuple(sorted(sorted_by_rank[i : i + chunk]))
        for i in range(0, len(sorted_by_rank), chunk)
    ]
    return tuple(g for g in groups if g)


def build_cluster_hierarchy(
    nodes: list[FlowNode],
    edges: list[FlowEdge],
    spec_nodes: dict[str, SpecNode],
    spec_edges: list[SpecEdge],
    *,
    weights: ClusteringWeights = DEFAULT_WEIGHTS,
    node_sync: dict[str, str] | None = None,
    node_diffs: dict[str, str] | None = None,
    edge_diffs: dict[str, str] | None = None,
    edge_presence: dict[str, str] | None = None,
    node_specs_view: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Build deterministic multi-level cluster tree and ELK-ready compound graphs."""
    n_sync = node_sync or {}
    n_diffs = node_diffs or {}
    e_diffs = edge_diffs or {}
    e_presence = edge_presence or {}
    n_specs = node_specs_view or {}
    node_map = {n.id: n for n in nodes}
    node_ids = sorted(node_map.keys())
    parent_map = {se.target: se.source for se in spec_edges if se.type == EdgeType.parent_of}

    affinity, flow_adj = build_affinity_graph(nodes, edges, spec_nodes, spec_edges, weights)

    # Multi-resolution CPM sweep (coarse -> fine), avoiding degenerate 1-box collapses
    resolutions = (0.32, 0.56, 0.80)
    raw_partitions: list[tuple[tuple[str, ...], ...]] = []
    seen_sigs: set[tuple[tuple[str, ...], ...]] = set()
    for gamma in resolutions:
        part = leiden_cpm_partition(node_ids, affinity, flow_adj, resolution=gamma)
        sig = tuple(tuple(sorted(c)) for c in part)
        if sig not in seen_sigs and 2 <= len(sig) < len(node_ids):
            seen_sigs.add(sig)
            raw_partitions.append(sig)

    # Guarantee at least one meaningful multi-cluster macro level for flows with >= 4 nodes
    if not raw_partitions and len(node_ids) >= 4:
        raw_partitions.append(_fallback_balanced_halves(nodes, edges))
    elif not raw_partitions and len(node_ids) > 1:
        raw_partitions.append((tuple(node_ids),))

    # Keep at most 2 aggregated levels + Full Detail (3 crisp semantic zoom levels max)
    raw_partitions = raw_partitions[:2]

    # Atomic leaf partition (always included as maximum zoom level)
    leaf_sig = tuple((nid,) for nid in node_ids)

    # Build levels ordered from macro (0) to full detail (L)
    levels: list[dict[str, Any]] = []
    all_sigs: list[tuple[str, tuple[tuple[str, ...], ...]]] = []
    for idx, sig in enumerate(raw_partitions):
        role = "Macro" if idx == 0 else "Subsystem"
        all_sigs.append((role, sig))
    all_sigs.append(("Full Detail", leaf_sig))

    for level_idx, (role, sig) in enumerate(all_sigs):
        is_leaf_level = level_idx == len(all_sigs) - 1
        membership: dict[str, str] = {}
        elk_children: list[dict[str, Any]] = []
        clusters_meta: list[dict[str, Any]] = []
        group_nodes_list = [[node_map[mid] for mid in member_ids] for member_ids in sig]
        group_labels = _unique_cluster_labels(group_nodes_list, spec_nodes, parent_map)

        for c_idx, member_ids in enumerate(sig):
            if is_leaf_level or len(member_ids) == 1:
                nid = member_ids[0]
                node = node_map[nid]
                membership[nid] = nid
                specs_for_node = n_specs.get(nid, [{"id": s, "diff_status": "unchanged"} for s in node.spec_ids])
                w, h = estimate_node_size(
                    node.label,
                    kind=node.kind.value,
                    spec_count=len(specs_for_node),
                    show_specs=is_leaf_level,
                )
                sync_state = n_sync.get(nid, FlowSyncStatus.in_sync.value)
                diff_state = n_diffs.get(nid, FlowDiffStatus.unchanged.value)
                elk_children.append(
                    {
                        "id": nid,
                        "label": node.label,
                        "kind": node.kind.value,
                        "description": node.description,
                        "is_cluster": False,
                        "member_ids": [nid],
                        "width": w,
                        "height": h,
                        "sync_status": sync_state,
                        "diff_status": diff_state,
                        "specs": specs_for_node,
                        "spec_count": len(specs_for_node),
                    }
                )
            else:
                cid = f"L{level_idx}_C{c_idx}_{member_ids[0]}"
                members = group_nodes_list[c_idx]
                for mid in member_ids:
                    membership[mid] = cid
                label = group_labels[c_idx]
                has_drift = any(
                    n_sync.get(mid, FlowSyncStatus.in_sync.value) == FlowSyncStatus.out_of_sync.value
                    for mid in member_ids
                )
                cluster_specs = sorted({s for m in members for s in m.spec_ids})
                inner_nodes = []
                for mid in member_ids:
                    mnode = node_map[mid]
                    mw, mh = estimate_node_size(mnode.label, kind=mnode.kind.value)
                    inner_nodes.append(
                        {
                            "id": mid,
                            "label": mnode.label,
                            "kind": mnode.kind.value,
                            "description": mnode.description,
                            "is_cluster": False,
                            "width": mw,
                            "height": mh,
                            "sync_status": n_sync.get(mid, FlowSyncStatus.in_sync.value),
                            "diff_status": n_diffs.get(mid, FlowDiffStatus.unchanged.value),
                            "specs": n_specs.get(mid, []),
                            "spec_count": len(n_specs.get(mid, [])),
                        }
                    )
                inner_membership = {mid: mid for mid in member_ids}
                inner_edges = _aggregate_edges(edges, inner_membership, e_diffs, e_presence)
                sync_state = (
                    FlowSyncStatus.out_of_sync.value if has_drift else FlowSyncStatus.in_sync.value
                )
                cluster_entry = {
                    "id": cid,
                    "label": label,
                    "kind": "cluster",
                    "description": f"{len(member_ids)} steps · {len(cluster_specs)} specs",
                    "is_cluster": True,
                    "member_ids": list(member_ids),
                    "node_count": len(member_ids),
                    "spec_count": len(cluster_specs),
                    "sync_status": sync_state,
                    "diff_status": FlowDiffStatus.modified.value if has_drift else FlowDiffStatus.unchanged.value,
                    "width": max(226, min(310, 72 + len(label) * 7)),
                    "height": 88,
                    "children": inner_nodes if level_idx >= 1 else [],
                    "edges": inner_edges if level_idx >= 1 else [],
                }
                elk_children.append(cluster_entry)
                clusters_meta.append(
                    {
                        "id": cid,
                        "label": label,
                        "member_ids": list(member_ids),
                        "sync_status": sync_state,
                        "spec_count": len(cluster_specs),
                    }
                )

        level_edges = _aggregate_edges(edges, membership, e_diffs, e_presence)
        levels.append(
            {
                "level": level_idx,
                "name": role,
                "show_specs": is_leaf_level,
                "nodes": elk_children,
                "edges": level_edges,
                "clusters": clusters_meta,
            }
        )

    return {
        "weights": {
            "hierarchy": weights.hierarchy,
            "spec_relations": weights.spec_relations,
            "flow_topology": weights.flow_topology,
        },
        "level_count": len(levels),
        "levels": levels,
        "macro_partition": [list(c) for c in all_sigs[0][1]],
    }


def compute_clustering_metrics(
    nodes: list[FlowNode],
    edges: list[FlowEdge],
    spec_nodes: dict[str, SpecNode],
    spec_edges: list[SpecEdge],
    partition: list[list[str]],
    *,
    weights: ClusteringWeights = DEFAULT_WEIGHTS,
) -> dict[str, Any]:
    """Compute Bunch Modularization Quality (MQ), intra-edge ratio, balance entropy, and stability."""
    node_ids = sorted(n.id for n in nodes)
    n_total = len(node_ids)
    k = len(partition)
    if n_total == 0 or k == 0:
        return {
            "clusters": 0,
            "mq": 0.0,
            "intra_edge_ratio": 0.0,
            "size_balance": 1.0,
            "singleton_ratio": 0.0,
            "stability": 1.0,
        }

    comm_of = {nid: idx for idx, members in enumerate(partition) for nid in members}
    undirected = [
        (e.source, e.target) for e in edges if e.source in comm_of and e.target in comm_of and e.source != e.target
    ]

    # Bunch Modularization Quality (Mancoridis et al. 1999): sum_i (2*mu_i / (2*mu_i + eps_i))
    mu: dict[int, int] = dict.fromkeys(range(k), 0)
    eps: dict[int, int] = dict.fromkeys(range(k), 0)
    intra = 0
    for u, v in undirected:
        cu, cv = comm_of[u], comm_of[v]
        if cu == cv:
            mu[cu] += 1
            intra += 1
        else:
            eps[cu] += 1
            eps[cv] += 1
    mq_sum = 0.0
    for i in range(k):
        denom = 2 * mu[i] + eps[i]
        if denom > 0:
            mq_sum += (2 * mu[i]) / denom
    mq = mq_sum / k
    intra_ratio = intra / len(undirected) if undirected else 1.0

    # Normalized Shannon entropy of cluster sizes
    if k <= 1:
        balance = 1.0
    else:
        ent = -sum((len(c) / n_total) * math.log(len(c) / n_total) for c in partition if c)
        balance = ent / math.log(k)

    singletons = sum(1 for c in partition if len(c) == 1) / k

    # Leave-one-edge-out stability via pair Jaccard similarity
    base_pairs = _same_cluster_pairs(partition)
    if not edges or not base_pairs:
        stability = 1.0
    else:
        sims: list[float] = []
        for idx in range(len(edges)):
            sub_edges = edges[:idx] + edges[idx + 1 :]
            aff, f_adj = build_affinity_graph(nodes, sub_edges, spec_nodes, spec_edges, weights)
            sub_part = leiden_cpm_partition(node_ids, aff, f_adj, resolution=0.42)
            sub_pairs = _same_cluster_pairs(sub_part)
            union = len(base_pairs | sub_pairs)
            sims.append(len(base_pairs & sub_pairs) / union if union else 1.0)
        stability = sum(sims) / len(sims)

    return {
        "clusters": k,
        "mq": round(mq, 4),
        "intra_edge_ratio": round(intra_ratio, 4),
        "size_balance": round(balance, 4),
        "singleton_ratio": round(singletons, 4),
        "stability": round(stability, 4),
    }


def _same_cluster_pairs(partition: list[list[str]]) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for members in partition:
        ordered = sorted(members)
        for i, u in enumerate(ordered):
            for v in ordered[i + 1 :]:
                pairs.add((u, v))
    return pairs


def benchmark_weight_profiles(
    nodes: list[FlowNode],
    edges: list[FlowEdge],
    spec_nodes: dict[str, SpecNode],
    spec_edges: list[SpecEdge],
) -> dict[str, Any]:
    """Compare literature-motivated clustering weight profiles on a real Project Flow."""
    node_ids = sorted(n.id for n in nodes)
    profiles: list[dict[str, Any]] = []
    for name, w in BENCHMARK_PROFILES.items():
        affinity, flow_adj = build_affinity_graph(nodes, edges, spec_nodes, spec_edges, w)
        part = leiden_cpm_partition(node_ids, affinity, flow_adj, resolution=0.42)
        metrics = compute_clustering_metrics(nodes, edges, spec_nodes, spec_edges, part, weights=w)
        profiles.append(
            {
                "profile": name,
                "weights": {
                    "hierarchy": w.hierarchy,
                    "spec_relations": w.spec_relations,
                    "flow_topology": w.flow_topology,
                },
                "metrics": metrics,
                "partition": part,
            }
        )
    return {"node_count": len(nodes), "edge_count": len(edges), "profiles": profiles}


def render_flow_preview_svg(
    flow_title: str,
    macro_level: dict[str, Any],
    *,
    is_out_of_sync: bool = False,
) -> str:
    """Render a crisp, layered, theme-adaptive SVG macro preview using CSS custom properties."""
    nodes = list(macro_level.get("nodes", []))[:8]
    edges = list(macro_level.get("edges", []))
    w, h = 220, 100
    accent = "var(--gc-danger)" if is_out_of_sync else "var(--gc-primary)"
    soft = "var(--gc-danger-soft)" if is_out_of_sync else "var(--gc-primary-soft)"
    node_ids = [n["id"] for n in nodes]
    id_set = set(node_ids)

    # Topological layering (left -> right) for clean directed previews
    indeg: dict[str, int] = dict.fromkeys(node_ids, 0)
    adj: dict[str, list[str]] = {nid: [] for nid in node_ids}
    for e in edges:
        s, t = e.get("source"), e.get("target")
        if s in id_set and t in id_set and s != t:
            adj[s].append(t)
            indeg[t] += 1
    layer_of: dict[str, int] = {}
    q: deque[str] = deque(nid for nid in node_ids if indeg[nid] == 0)
    while q:
        u = q.popleft()
        lu = layer_of.get(u, 0)
        for v in adj[u]:
            layer_of[v] = max(layer_of.get(v, 0), lu + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    buckets: dict[int, list[dict[str, Any]]] = {}
    for n in nodes:
        buckets.setdefault(layer_of.get(n["id"], 0), []).append(n)
    layer_keys = sorted(buckets.keys()) if buckets else [0]
    num_layers = max(1, len(layer_keys))

    positions: dict[str, tuple[float, float, float, float]] = {}
    pad_x, pad_y = 14.0, 12.0
    col_w = (w - 2 * pad_x) / num_layers
    for li, lk in enumerate(layer_keys):
        group = buckets[lk]
        row_h = (h - 2 * pad_y) / max(1, len(group))
        bw = max(28.0, min(68.0, col_w - 14.0))
        bh = max(18.0, min(28.0, row_h - 8.0))
        cx = pad_x + li * col_w + col_w / 2
        for ri, node in enumerate(group):
            cy = pad_y + ri * row_h + row_h / 2
            positions[node["id"]] = (cx, cy, bw, bh)

    svg_parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'role="img" aria-label="{escape(flow_title)} preview" '
        f'class="gc-flow-preview-svg">',
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="8" '
        f'fill="var(--gc-surface-subtle)" stroke="{accent}" stroke-width="1.2" stroke-opacity="0.35"/>',
    ]

    for edge in edges:
        p1 = positions.get(edge.get("source"))
        p2 = positions.get(edge.get("target"))
        if p1 and p2:
            x1, y1 = p1[0] + p1[2] / 2, p1[1]
            x2, y2 = p2[0] - p2[2] / 2, p2[1]
            mx = (x1 + x2) / 2
            svg_parts.append(
                f'<path d="M {x1:.1f} {y1:.1f} C {mx:.1f} {y1:.1f}, {mx:.1f} {y2:.1f}, {x2:.1f} {y2:.1f}" '
                f'fill="none" stroke="var(--gc-border-strong)" stroke-width="1.25" stroke-linecap="round"/>'
            )

    for node in nodes:
        cx, cy, bw, bh = positions[node["id"]]
        stale = node.get("sync_status") == FlowSyncStatus.out_of_sync.value
        fill = "var(--gc-danger-soft)" if stale else soft
        stroke = "var(--gc-danger)" if stale else accent
        kind = node.get("kind")
        if kind == "decision":
            pts = (
                f"{cx:.1f},{cy - bh / 2:.1f} {cx + bw / 2:.1f},{cy:.1f} "
                f"{cx:.1f},{cy + bh / 2:.1f} {cx - bw / 2:.1f},{cy:.1f}"
            )
            svg_parts.append(
                f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="1.35"/>'
            )
        else:
            rx = bh / 2 if kind in ("start", "end") else 5
            dash = ' stroke-dasharray="3 2"' if node.get("is_cluster") else ""
            svg_parts.append(
                f'<rect x="{cx - bw / 2:.1f}" y="{cy - bh / 2:.1f}" '
                f'width="{bw:.1f}" height="{bh:.1f}" rx="{rx:.1f}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="1.35"{dash}/>'
            )
        short = escape(str(node.get("label", ""))[:10])
        svg_parts.append(
            f'<text x="{cx:.1f}" y="{cy + 2.4:.1f}" text-anchor="middle" '
            f'font-size="6.2" font-weight="600" font-family="ui-sans-serif, system-ui, sans-serif" '
            f'fill="var(--gc-fg)">{short}</text>'
        )

    svg_parts.append("</svg>")
    return "".join(svg_parts)
