"""Typed Pydantic v2 IR models for Project Flows (S054)."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from groundcontrol.ir.models import utc_now


class FlowNodeKind(StrEnum):
    """Supported base-level logical diagram shapes (ISO 5807 / UML Activity hybrid)."""

    start = "start"
    process = "process"
    decision = "decision"
    store = "store"
    io = "io"
    end = "end"


class FlowEdgeKind(StrEnum):
    """Supported directed flow connector semantics."""

    flow = "flow"
    data = "data"
    error = "error"
    async_msg = "async"


class FlowDiffStatus(StrEnum):
    """Git-style diff classification for sync drift and version comparison."""

    unchanged = "unchanged"
    added = "added"
    modified = "modified"
    removed = "removed"


class FlowPresence(StrEnum):
    """Side of a version comparison on which a flow element exists."""

    before = "before"
    now = "now"
    both = "both"


class FlowSyncStatus(StrEnum):
    """Aggregate sync health of a node, cluster, or flow."""

    in_sync = "in_sync"
    out_of_sync = "out_of_sync"


class FlowNode(BaseModel):
    """Atomic logical node authored at base level by an agent or human."""

    id: str
    label: str
    kind: FlowNodeKind = FlowNodeKind.process
    description: str = ""
    spec_ids: list[str] = Field(default_factory=list)
    symbol_refs: list[str] = Field(default_factory=list)


class FlowEdge(BaseModel):
    """Directed relationship connecting two base-level flow nodes."""

    id: str
    source: str
    target: str
    kind: FlowEdgeKind = FlowEdgeKind.flow
    label: str = ""


class FlowSpecFingerprint(BaseModel):
    """Immutable baseline signature of a single specification captured at sync time."""

    spec_id: str
    revision: int = 1
    content_hash: str = ""
    status: str = "active"
    edge_hash: str = ""
    bindings_hash: str = ""


class FlowSyncBaseline(BaseModel):
    """Snapshot of all referenced specs and tracked scope descendants at sync time."""

    snapshot: str = ""
    tracked_roots: list[str] = Field(default_factory=list)
    tracked_scopes: list[str] = Field(default_factory=list)
    spec_fingerprints: dict[str, FlowSpecFingerprint] = Field(default_factory=dict)
    known_scope_spec_ids: list[str] = Field(default_factory=list)


class FlowVersion(BaseModel):
    """Immutable version entry created when a Project Flow is authored or re-synced."""

    version: int
    created_at: str = Field(default_factory=utc_now)
    actor: str = "agent"
    summary: str = ""
    nodes: list[FlowNode] = Field(default_factory=list)
    edges: list[FlowEdge] = Field(default_factory=list)
    tracked_roots: list[str] = Field(default_factory=list)
    baseline: FlowSyncBaseline = Field(default_factory=FlowSyncBaseline)


class ProjectFlowRecord(BaseModel):
    """Canonical Project Flow record stored under `.spec/flows/FLW-####.json`."""

    id: str
    schema_version: int = 1
    title: str
    description: str = ""
    revision: int = 1
    current_version: int = 1
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)
    versions: list[FlowVersion] = Field(default_factory=list)


def get_flow_schema_info() -> dict[str, Any]:
    """Return machine-readable JSON schema information for Project Flow inputs (`spec schema --kind flow`)."""
    return {
        "schema_version": 1,
        "kind": "flow",
        "node_kinds": [k.value for k in FlowNodeKind],
        "edge_kinds": [k.value for k in FlowEdgeKind],
        "diff_statuses": [s.value for s in FlowDiffStatus],
        "sync_statuses": [s.value for s in FlowSyncStatus],
        "example": {
            "title": "Unified Verification Pipeline",
            "description": "End-to-end execution of spec run.",
            "tracked_roots": ["DOM001"],
            "nodes": [
                {
                    "id": "n_start",
                    "label": "Invoke spec run",
                    "kind": "start",
                    "description": "CLI or service triggers verification.",
                    "spec_ids": ["S002"],
                    "symbol_refs": [],
                }
            ],
            "edges": [
                {
                    "id": "e1",
                    "source": "n_start",
                    "target": "n_end",
                    "kind": "flow",
                    "label": "verify",
                }
            ],
        },
        "json_schema": ProjectFlowRecord.model_json_schema(),
    }
