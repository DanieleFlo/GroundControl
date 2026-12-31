"""Knowledge Graph traversal, hierarchy validation, governance resolution, and impact analysis."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from typing import Any

from groundcontrol.ir.models import (
    BindingStatus,
    EdgeType,
    EffectivePolicy,
    NodeKind,
    NodeStatus,
    PolicyMode,
    SpecEdge,
    SpecNode,
)
from groundcontrol.services.levels import below, code_names, levels
from groundcontrol.storage.repository import SpecRepository

POLICY_RANK: dict[PolicyMode, int] = {
    PolicyMode.mutable: 0,
    PolicyMode.inherit: 0,
    PolicyMode.approval_required: 1,
    PolicyMode.immutable: 2,
}


class GraphService:
    """Graph queries, hierarchy checks, effective policy resolution, and impact analysis."""

    def __init__(
        self, repo: SpecRepository, *, lean_links: Callable[[], dict[str, set[str]]] = dict
    ) -> None:
        """`lean_links` returns the links that Lean finds between formal nodes, where it has read them."""
        self.repo = repo
        self.lean_links = lean_links

    def formal_links(self) -> dict[str, set[str]]:
        """Return what each formal node uses: from its proofs, or as recorded where Lean was not read."""
        links = dict(self.lean_links())
        read = set(links)
        for edge in self.repo.list_edges():
            if edge.type == EdgeType.depends_on and edge.source not in read:
                links.setdefault(edge.source, set()).add(edge.target)
        return links

    def _index_graph(
        self,
    ) -> tuple[dict[str, SpecNode], list[SpecEdge], dict[str, list[SpecEdge]], dict[str, list[SpecEdge]]]:
        nodes = {n.id: n for n in self.repo.list_nodes()}
        edges = self.repo.list_edges()
        outgoing: dict[str, list[SpecEdge]] = {}
        incoming: dict[str, list[SpecEdge]] = {}
        for edge in edges:
            outgoing.setdefault(edge.source, []).append(edge)
            incoming.setdefault(edge.target, []).append(edge)
        return nodes, edges, outgoing, incoming

    def parent_of(self, node_id: str) -> str | None:
        """Return the hierarchical parent ID (if any) via `parent_of` edge (parent -> child)."""
        for edge in self.repo.list_edges():
            if edge.type == EdgeType.parent_of and edge.target == node_id:
                return edge.source
        return None

    def children_of(self, node_id: str) -> list[str]:
        return [
            edge.target
            for edge in self.repo.list_edges()
            if edge.type == EdgeType.parent_of and edge.source == node_id
        ]

    def ancestors(self, node_id: str) -> list[str]:
        """Return the ancestor IDs through every parent, nearest first (cycle-safe)."""
        _, _, _, incoming = self._index_graph()
        return self._ancestor_ids(node_id, incoming)

    @staticmethod
    def _ancestor_ids(node_id: str, incoming: dict[str, list[SpecEdge]]) -> list[str]:
        seen: set[str] = {node_id}
        result: list[str] = []
        queue: deque[str] = deque([node_id])
        while queue:
            for edge in incoming.get(queue.popleft(), []):
                if edge.type == EdgeType.parent_of and edge.source not in seen:
                    seen.add(edge.source)
                    result.append(edge.source)
                    queue.append(edge.source)
        return result

    def descendants(self, node_id: str) -> list[str]:
        _, _, outgoing, _ = self._index_graph()
        seen: set[str] = {node_id}
        result: list[str] = []
        queue: deque[str] = deque([node_id])
        while queue:
            curr = queue.popleft()
            for edge in outgoing.get(curr, []):
                if edge.type == EdgeType.parent_of and edge.target not in seen:
                    seen.add(edge.target)
                    result.append(edge.target)
                    queue.append(edge.target)
        return result

    def validate_hierarchy_edge(self, source: str, target: str) -> str | None:
        """Return an error message if adding `parent_of` (source -> target) creates a cycle."""
        if source == target:
            return f"Self-cycle detected: {source} cannot be parent of itself."
        if source in self.descendants(target):
            return f"Hierarchy cycle detected: {source} is already a descendant of {target}."
        return None

    def detect_hierarchy_cycles(self) -> list[list[str]]:
        """Detect any cycles in `parent_of` edges."""
        nodes, edges, _, _ = self._index_graph()
        adj: dict[str, list[str]] = {nid: [] for nid in nodes}
        for edge in edges:
            if edge.type == EdgeType.parent_of:
                adj.setdefault(edge.source, []).append(edge.target)

        color: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done
        cycles: list[list[str]] = []
        stack: list[str] = []

        def dfs(u: str) -> None:
            color[u] = 1
            stack.append(u)
            for v in adj.get(u, []):
                state = color.get(v, 0)
                if state == 1:
                    idx = stack.index(v)
                    cycles.append(stack[idx:] + [v])
                elif state == 0:
                    dfs(v)
            stack.pop()
            color[u] = 2

        for nid in sorted(adj):
            if color.get(nid, 0) == 0:
                dfs(nid)
        return cycles

    def resolve_effective_policy(self, node_id: str) -> EffectivePolicy:
        """Resolve effective policy along the hierarchy using conservative precedence.

        The most restrictive policy among the node and its ancestors wins
        (`immutable` > `approval_required` > `mutable`).
        """
        nodes, _, _, incoming = self._index_graph()
        return self._policy(node_id, nodes, incoming, self.repo.load_config().default_policy)

    def effective_policies(self, *, without_edge: str | None = None) -> dict[str, EffectivePolicy]:
        """Resolve the whole graph from a single read, optionally as if one edge were removed."""
        nodes, edges, _, incoming = self._index_graph()
        for edge in edges:
            if edge.id == without_edge:
                incoming[edge.target].remove(edge)
        default = self.repo.load_config().default_policy
        return {key: self._policy(key, nodes, incoming, default) for key in nodes}

    def _policy(self, node_id: str, nodes: dict[str, SpecNode],
                incoming: dict[str, list[SpecEdge]], default: PolicyMode) -> EffectivePolicy:
        node = nodes.get(node_id)
        if node is None:
            return EffectivePolicy(
                declared=default,
                effective=default,
                source="project.default",
                reason="Default project policy",
            )

        chain = [node_id, *self._ancestor_ids(node_id, incoming)]
        best_mode = default
        best_source = "project.default"
        best_reason = "Project default policy"
        has_explicit = False

        # Walk from root to leaf so nearest or most restrictive explicit rule is clear
        for cid in reversed(chain):
            curr = nodes.get(cid)
            if curr is None:
                continue
            declared = curr.policy.mode
            if declared == PolicyMode.inherit:
                continue
            if not has_explicit or POLICY_RANK[declared] >= POLICY_RANK[best_mode]:
                best_mode = declared
                best_source = curr.id
                best_reason = curr.policy.reason or f"Declared on {curr.id}"
                has_explicit = True

        return EffectivePolicy(
            declared=node.policy.mode,
            effective=best_mode,
            source=best_source,
            reason=best_reason,
        )

    def is_policy_relaxed(self, old_mode: PolicyMode, new_mode: PolicyMode) -> bool:
        return POLICY_RANK[new_mode] < POLICY_RANK[old_mode]

    def impact_analysis(self, root_id: str, *, depth: int = 3) -> dict[str, Any]:
        """Compute direct and transitive impacted entities, protected specs, and bindings."""
        nodes, edges, outgoing, incoming = self._index_graph()
        bindings = self.repo.list_bindings()

        direct: set[str] = set()
        transitive: set[str] = set()
        visited: set[str] = {root_id}
        truncated = False

        # Include bindings attached to root
        for b in bindings:
            if b.spec_id == root_id:
                direct.add(b.id)

        queue: deque[tuple[str, int]] = deque([(root_id, 0)])
        while queue:
            curr, dist = queue.popleft()
            if dist >= depth:
                # Check if more unvisited neighbors exist
                neighbors = self._related_neighbors(curr, outgoing, incoming)
                if any(n not in visited for n in neighbors):
                    truncated = True
                continue

            for neighbor in self._related_neighbors(curr, outgoing, incoming):
                if neighbor in visited:
                    continue
                visited.add(neighbor)
                if dist == 0:
                    direct.add(neighbor)
                else:
                    transitive.add(neighbor)
                queue.append((neighbor, dist + 1))

        # Bindings on impacted specs
        impacted_specs = {root_id, *direct, *transitive}
        for b in bindings:
            if b.spec_id in impacted_specs and b.id not in direct:
                transitive.add(b.id)

        protected: list[str] = []
        default = self.repo.load_config().default_policy
        for nid in sorted(impacted_specs):
            if nid in nodes:
                pol = self._policy(nid, nodes, incoming, default)
                if pol.effective in (PolicyMode.approval_required, PolicyMode.immutable):
                    protected.append(nid)

        lock = self.repo.load_lockfile()
        invalidated_evidence = [
            bid for bid, entry in lock.entries.items() if entry.spec_id in impacted_specs
        ]

        return {
            "root": root_id,
            "direct": sorted(direct),
            "transitive": sorted(transitive),
            "protected": protected,
            "invalidated_evidence": sorted(invalidated_evidence),
            "unknown_dependencies": [],
            "truncated": truncated,
        }

    def _related_neighbors(
        self,
        node_id: str,
        outgoing: dict[str, list[SpecEdge]],
        incoming: dict[str, list[SpecEdge]],
    ) -> list[str]:
        neighbors: list[str] = []
        for e in outgoing.get(node_id, []):
            neighbors.append(e.target)
        for e in incoming.get(node_id, []):
            neighbors.append(e.source)
        return neighbors

    def compute_grounding_report(self) -> dict[str, Any]:
        """Compute role, level and grounding of active specs and of dual Lean 4 artifacts (S023)."""
        nodes, edges, outgoing, incoming = self._index_graph()
        bindings = self.repo.list_bindings()

        binding_counts: dict[str, int] = {}
        for b in bindings:
            if b.status == BindingStatus.resolved:
                binding_counts[b.spec_id] = binding_counts.get(b.spec_id, 0) + 1

        formal_kinds = {NodeKind.formal_model, NodeKind.theorem}
        non_spec_kinds = formal_kinds | {NodeKind.test}
        active_specs = {
            nid: n
            for nid, n in nodes.items()
            if n.status == NodeStatus.active and n.kind not in non_spec_kinds
        }
        active_formal = {
            nid: n
            for nid, n in nodes.items()
            if n.status == NodeStatus.active and n.kind in formal_kinds
        }

        # 1. Specification tree backward BFS from code-bound leaves along downward grounding relations
        # Downward edge (high -> low): parent_of, constrains, applies_to, affects;
        # reverse downward edge (low --refines/implements--> high) means high grounds down via low.
        upward_adj: dict[str, set[str]] = {nid: set() for nid in active_specs}
        for edge in edges:
            if edge.source in active_specs and edge.target in active_specs:
                if edge.type in (
                    EdgeType.parent_of,
                    EdgeType.constrains,
                    EdgeType.applies_to,
                    EdgeType.affects,
                ):
                    upward_adj[edge.target].add(edge.source)
                elif edge.type in (EdgeType.refines, EdgeType.implements):
                    upward_adj[edge.source].add(edge.target)

        spec_depth: dict[str, int] = {}
        spec_leaves: dict[str, set[str]] = {}
        queue: deque[str] = deque()
        for nid in sorted(active_specs):
            if binding_counts.get(nid, 0) > 0:
                spec_depth[nid] = 0
                spec_leaves[nid] = {nid}
                queue.append(nid)

        while queue:
            curr = queue.popleft()
            curr_depth = spec_depth[curr]
            curr_leaves = spec_leaves[curr]
            for parent_like in sorted(upward_adj.get(curr, set())):
                if parent_like not in spec_depth:
                    spec_depth[parent_like] = curr_depth + 1
                    spec_leaves[parent_like] = set(curr_leaves)
                    queue.append(parent_like)
                else:
                    spec_leaves[parent_like].update(curr_leaves)

        grounded_spec_ids = set(spec_depth.keys())

        # 2. Dual Lean 4 formalization backward BFS from formal artifacts that formalize/verify grounded specs
        formal_upward: dict[str, set[str]] = {fid: set() for fid in active_formal}
        formal_used_by: dict[str, list[str]] = {fid: [] for fid in active_formal}
        formal_targets: dict[str, list[str]] = {fid: [] for fid in active_formal}

        real_links = self.lean_links()
        for source, targets in real_links.items():
            for target in sorted(targets & active_formal.keys()) if source in active_formal else ():
                formal_upward[source].add(target)
                formal_used_by[target].append(source)

        for edge in edges:
            if edge.type == EdgeType.depends_on and edge.source in real_links:
                continue  # The proofs say what a formal node uses, not the links recorded by hand.
            if edge.source in active_formal and edge.type in (EdgeType.formalizes, EdgeType.verifies):
                if edge.target in nodes:
                    formal_targets[edge.source].append(edge.target)
            if edge.source in active_formal and edge.target in active_formal:
                if edge.type in (EdgeType.depends_on, EdgeType.refines):
                    # source uses/refines target => target is supported/grounded by source
                    formal_upward[edge.source].add(edge.target)
                    formal_used_by[edge.target].append(edge.source)
                elif edge.type == EdgeType.parent_of:
                    # source contains child target => source is grounded if target is grounded
                    formal_upward[edge.target].add(edge.source)
                    formal_used_by[edge.source].append(edge.target)

        formal_depth: dict[str, int] = {}
        fqueue: deque[str] = deque()
        for fid in sorted(active_formal):
            if any(tid in grounded_spec_ids for tid in formal_targets[fid]):
                formal_depth[fid] = 0
                fqueue.append(fid)

        while fqueue:
            curr = fqueue.popleft()
            curr_depth = formal_depth[curr]
            for foundational in sorted(formal_upward.get(curr, set())):
                if foundational not in formal_depth:
                    formal_depth[foundational] = curr_depth + 1
                    fqueue.append(foundational)

        # 3. Assemble per-node metadata and summary metrics
        children = below(active_specs, edges)
        spec_levels = levels(children)
        symbols = {b.qualified_name.rsplit(".", 1)[-1] for b in bindings}
        node_meta: dict[str, dict[str, Any]] = {}
        ungrounded_specs: list[str] = []
        leaf_count = 0
        trunk_branch_count = 0
        concrete_specs: dict[str, list[str]] = {}

        for nid, node in sorted(nodes.items()):
            b_cnt = binding_counts.get(nid, 0)
            if nid in active_specs:
                if b_cnt > 0 and not children[nid]:
                    role = "leaf"
                    leaf_count += 1
                elif nid in spec_depth:
                    role = "trunk" if node.kind in (NodeKind.project, NodeKind.domain) else "branch"
                    trunk_branch_count += 1
                else:
                    role = "ungrounded"
                    ungrounded_specs.append(nid)
                if children[nid] and (names := code_names(node, symbols)):
                    concrete_specs[nid] = names
                node_meta[nid] = {
                    "id": nid,
                    "role": role,
                    "level": spec_levels[nid],
                    "names_code": concrete_specs.get(nid, []),
                    "grounded": nid in spec_depth,
                    "depth_to_leaf": spec_depth.get(nid),
                    "nearest_code_leaves": sorted(spec_leaves.get(nid, set()))[:6],
                    "binding_count": b_cnt,
                    "formalizes_specs": [],
                    "used_by": [],
                }
            elif nid in active_formal:
                if formal_depth.get(nid) == 0:
                    frole = "spec_grounded"
                elif nid in formal_depth:
                    frole = "supporting"
                else:
                    frole = "ungrounded"
                node_meta[nid] = {
                    "id": nid,
                    "role": frole,
                    "grounded": nid in formal_depth,
                    "depth_to_leaf": formal_depth.get(nid),
                    "nearest_code_leaves": [],
                    "binding_count": b_cnt,
                    "formalizes_specs": sorted(set(formal_targets[nid])),
                    "used_by": sorted(set(formal_used_by[nid])),
                }
            else:
                node_meta[nid] = {
                    "id": nid,
                    "role": "test" if node.kind == NodeKind.test else node.status.value,
                    "grounded": True,
                    "depth_to_leaf": None,
                    "nearest_code_leaves": [],
                    "binding_count": b_cnt,
                    "formalizes_specs": [],
                    "used_by": [],
                }

        ungrounded_formal = sorted(fid for fid in active_formal if fid not in formal_depth)
        spec_grounded_formal = sum(1 for fid in active_formal if formal_depth.get(fid) == 0)
        supporting_formal = sum(1 for fid in active_formal if formal_depth.get(fid, 0) > 0)

        total_specs = len(active_specs)
        grounded_specs_count = leaf_count + trunk_branch_count
        spec_pct = round(100.0 * grounded_specs_count / total_specs, 2) if total_specs else 100.0

        total_formal = len(active_formal)
        grounded_formal_count = spec_grounded_formal + supporting_formal
        formal_pct = round(100.0 * grounded_formal_count / total_formal, 2) if total_formal else 100.0

        return {
            "nodes": node_meta,
            "spec_grounding": {
                "total_active_specs": total_specs,
                "leaf_specs": leaf_count,
                "trunk_and_branch_specs": trunk_branch_count,
                "grounded_specs": grounded_specs_count,
                "ungrounded_specs": ungrounded_specs,
                "highest_level": max(spec_levels.values(), default=0),
                "specs_naming_code": concrete_specs,
                "grounding_pct": spec_pct,
            },
            "formal_grounding": {
                "total_active_formal": total_formal,
                "spec_grounded_formal": spec_grounded_formal,
                "supporting_formal": supporting_formal,
                "grounded_formal": grounded_formal_count,
                "ungrounded_formal": ungrounded_formal,
                "grounding_pct": formal_pct,
            },
        }

    def node_grounding(self, node_id: str) -> dict[str, Any]:
        """Return grounding status and actionable next_actions for a single node."""
        report = self.compute_grounding_report()
        meta = report["nodes"].get(node_id)
        if meta is None:
            return {
                "id": node_id,
                "role": "unknown",
                "grounded": False,
                "depth_to_leaf": None,
                "nearest_code_leaves": [],
                "binding_count": 0,
                "next_actions": [],
            }
        next_actions: list[str] = []
        if not meta["grounded"]:
            node = self.repo.get_node(node_id)
            if node is not None and node.kind in (NodeKind.formal_model, NodeKind.theorem):
                next_actions = [
                    f"spec edge add --from {node_id} --to <SPEC_ID> --type formalizes",
                    f"spec edge add --from <THEOREM_ID> --to {node_id} --type depends_on",
                ]
            else:
                next_actions = [
                    f"spec bind {node_id} --path <FILE> --symbol <SYMBOL>",
                    f"spec edge add --from {node_id} --to <GROUNDED_SPEC_ID> --type constrains",
                ]
        return {**meta, "next_actions": next_actions}

    def build_hierarchy_tree(
        self,
        *,
        root_id: str | None = None,
        kind: str = "all",
        ungrounded_only: bool = False,
        policies: dict[str, EffectivePolicy] | None = None,
        grounding: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Build the nested tree, with any number of levels, for CLI and Dashboard."""
        nodes = {n.id: n for n in self.repo.list_nodes()}
        edges = self.repo.list_edges()
        if grounding is None:
            grounding = self.compute_grounding_report()["nodes"]
        if policies is None:
            policies = self.effective_policies()
        # A node may be created or deleted between the reads.
        nodes = {nid: node for nid, node in nodes.items() if nid in policies}
        formal_kinds = {NodeKind.formal_model, NodeKind.theorem}

        if kind == "formal":
            allowed_ids = {nid for nid, n in nodes.items() if n.kind in formal_kinds}
        elif kind == "spec":
            allowed_ids = {nid for nid, n in nodes.items() if n.kind not in formal_kinds}
        else:
            allowed_ids = set(nodes.keys())

        children_map: dict[str, list[str]] = {nid: [] for nid in allowed_ids}
        has_parent: set[str] = set()

        for edge in edges:
            if (
                edge.type == EdgeType.parent_of
                and edge.source in allowed_ids
                and edge.target in allowed_ids
            ):
                children_map[edge.source].append(edge.target)
                has_parent.add(edge.target)

        if root_id is not None:
            roots = [root_id] if root_id in allowed_ids else []
        else:
            roots = sorted(nid for nid in allowed_ids if nid not in has_parent)

        def build(nid: str, seen: set[str]) -> dict[str, Any] | None:
            node = nodes[nid]
            pol = policies[nid]
            gmeta = grounding.get(nid, {"role": "unknown", "grounded": False, "binding_count": 0})
            kids: list[dict[str, Any]] = []
            for cid in sorted(children_map.get(nid, [])):
                if cid not in seen:
                    child_tree = build(cid, seen | {cid})
                    if child_tree is not None:
                        kids.append(child_tree)
            if ungrounded_only and gmeta.get("grounded", True) and not kids:
                return None
            return {
                "id": node.id,
                "label": f"{node.title} ({node.id})",
                "title": node.title,
                "kind": node.kind.value,
                "status": node.status.value,
                "scope": node.scope,
                "revision": node.revision,
                "effective_policy": pol.effective.value,
                "grounding": gmeta,
                "children": kids,
            }

        result: list[dict[str, Any]] = []
        for rid in roots:
            tree = build(rid, {rid})
            if tree is not None:
                result.append(tree)
        return result
