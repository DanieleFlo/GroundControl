---
id: S017
kind: spec
category: entities
scope: groundcontrol.ir
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S017 — Canonical Intermediate Representation (IR) Models and Deterministic Serialization

Define versioned Pydantic v2 data models and canonical deterministic JSON serialization for all GroundControl IR entities.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.ir` | **Effective Policy:** `approval_required` (from `DOM001`)


**Chapters**

- L27-35 ~127 tok Requirements — Every IR entity model (SpecNode, SpecEdge, BindingRecord, ApprovalRequest…
- L37-42 ~80 tok Scenarios — GIVEN Two dictionaries contain identical keys and values inserted in different orders
- L44-46 ~15 tok Assumptions — All IR records are UTF-8 JSON-serializable.
- L48-50 ~15 tok Out Of Scope — Binary Protobuf/FlatBuffers wire formats.

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Every IR entity model (`SpecNode`, `SpecEdge`, `BindingRecord`, `ApprovalRequest`, `WorkflowDefinition`, `TaskRecord`, `RunRecord`, `ProjectConfig`, `ExclusionRule`) SHALL declare `schema_version` and validate strictly via Pydantic v2.

### Requirement: REQ-02 (`ubiquitous`)

Canonical JSON serialization (`canonical_dumps`) MUST produce identical output for semantically equal payloads regardless of key insertion order or volatile audit timestamps.

## Scenarios

#### Scenario: Deterministic canonical hashing across key orderings
- **GIVEN** Two dictionaries contain identical keys and values inserted in different orders
- **WHEN** `canonical_dumps` and `semantic_hash` serialize both
- **THEN** Both produce byte-for-byte identical canonical JSON and SHA-256 digests

## Assumptions

- All IR records are UTF-8 JSON-serializable.

## Out Of Scope

- Binary Protobuf/FlatBuffers wire formats.

## Code Bindings

- `B117` → `groundcontrol.ir.models.utc_now` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B118` → `groundcontrol.ir.models.NodeKind` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B119` → `groundcontrol.ir.models.NodeStatus` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B120` → `groundcontrol.ir.models.PolicyMode` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B121` → `groundcontrol.ir.models.EdgeType` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B122` → `groundcontrol.ir.models.CheckStatus` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B123` → `groundcontrol.ir.models.BindingStatus` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B124` → `groundcontrol.ir.models.InstructionPriority` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B125` → `groundcontrol.ir.models.ApprovalCategory` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B126` → `groundcontrol.ir.models.ApprovalStatus` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B127` → `groundcontrol.ir.models.PolicyConfig` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B128` → `groundcontrol.ir.models.EffectivePolicy` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B129` → `groundcontrol.ir.models.NodeHistoryEntry` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B130` → `groundcontrol.ir.models.SpecNode` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B131` → `groundcontrol.ir.models.SpecEdge` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B132` → `groundcontrol.ir.models.BindingRecord` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B133` → `groundcontrol.ir.models.InstructionRecord` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B134` → `groundcontrol.ir.models.WorkflowTransition` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B135` → `groundcontrol.ir.models.WorkflowStage` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B136` → `groundcontrol.ir.models.WorkflowDefinition` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B137` → `groundcontrol.ir.models.TaskTransitionEvent` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B138` → `groundcontrol.ir.models.TaskRecord` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B139` → `groundcontrol.ir.models.ApprovalSource` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B140` → `groundcontrol.ir.models.ApprovalTrigger` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B141` → `groundcontrol.ir.models.ApprovalAction` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B142` → `groundcontrol.ir.models.ApprovalDiffEntry` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B143` → `groundcontrol.ir.models.ApprovalDiff` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B144` → `groundcontrol.ir.models.ApprovalImpact` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B145` → `groundcontrol.ir.models.ApprovalResolution` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B146` → `groundcontrol.ir.models.ApprovalRequest` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B147` → `groundcontrol.ir.models.NotificationEvent` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B148` → `groundcontrol.ir.models.Diagnostic` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B149` → `groundcontrol.ir.models.RunRecord` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B150` → `groundcontrol.ir.models.LockEntry` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B151` → `groundcontrol.ir.models.Lockfile` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B152` → `groundcontrol.ir.models.TestingConfig` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B153` → `groundcontrol.ir.models.EmbeddingConfig` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B154` → `groundcontrol.ir.models.ProjectConfig` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B178` → `groundcontrol.storage.canonical.canonical_dumps` in `src/groundcontrol/storage/canonical.py` (`resolved`)
- `B179` → `groundcontrol.storage.canonical.semantic_hash` in `src/groundcontrol/storage/canonical.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [DEC001 — Canonical JSON Storage with Rebuildable SQLite FTS5 Index](../comparisons/dec001-canonical-json-storage-with-rebuildable-sqlite-fts5-index.md) (`applies_to`)
- [S019 — Deterministic Documentation Renderer, Specification CRUD, and Instruction Engine](../entities/s019-deterministic-documentation-renderer-specification-crud-and-inst.md) (`depends_on`)
- [THM017 — Canonical IR Deterministic Serialization Theorem](../concepts/thm017-canonical-ir-deterministic-serialization-theorem.md) (`formalizes`)
- [S027 — Standardized SDD Specification Schema & CLI Enforcement](../entities/s027-standardized-sdd-specification-schema-cli-enforcement.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
