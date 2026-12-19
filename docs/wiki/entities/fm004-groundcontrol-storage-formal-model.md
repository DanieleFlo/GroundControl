---
id: FM004
kind: formal_model
category: entities
scope: groundcontrol.storage
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 5e1269e7b7be
---

# FM004 — GroundControl.Storage Formal Model

Formalizes English-only repository compliance, Service Layer encapsulation boundaries, canonical IR serialization, timestamp-invariant snapshots, and deterministic rendering.

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.storage` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Module:** GroundControl.Storage
- **Path:** formal/GroundControl/Storage.lean

## Outgoing Relations

- `depends_on` → [FM001 — GroundControl.Core Foundational Formal Model](../entities/fm001-groundcontrol-core-foundational-formal-model.md) (GroundControl.Storage imports FM001)
- `parent_of` → [THM001 — English-Only All-Surfaces Theorem](../concepts/thm001-english-only-all-surfaces-theorem.md)
- `parent_of` → [THM015 — Service Layer Boundary & Zero-Leak Adapter Theorem](../concepts/thm015-service-layer-boundary-zero-leak-adapter-theorem.md)
- `parent_of` → [THM017 — Canonical IR Deterministic Serialization Theorem](../concepts/thm017-canonical-ir-deterministic-serialization-theorem.md)
- `parent_of` → [THM018 — Timestamp-Invariant Deterministic Snapshot Theorem](../concepts/thm018-timestamp-invariant-deterministic-snapshot-theorem.md)
- `parent_of` → [THM019 — Monotonic Revision History & Deterministic Rendering Theorem](../concepts/thm019-monotonic-revision-history-deterministic-rendering-theorem.md)
- `parent_of` → [THM024 — Task Prefix Disjoint From Test Prefix Theorem](../concepts/thm024-task-prefix-disjoint-from-test-prefix-theorem.md)
- `parent_of` → [THM027 — Standardized SDD Specification Schema Soundness Theorem](../concepts/thm027-standardized-sdd-specification-schema-soundness-theorem.md)
- `parent_of` → [THM036 — Unchanged binding evidence requires no write](../concepts/thm036-unchanged-binding-evidence-requires-no-write.md)
- `parent_of` → [THM037 — CRLF and LF produce identical normalized input at each line break](../concepts/thm037-crlf-and-lf-produce-identical-normalized-input-at-each-line-brea.md)
- `parent_of` → [THM038 — Changed requirements require a rationale and human approval](../concepts/thm038-changed-requirements-require-a-rationale-and-human-approval.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM001 — English-Only All-Surfaces Theorem](../concepts/thm001-english-only-all-surfaces-theorem.md) (`depends_on`)
- [THM015 — Service Layer Boundary & Zero-Leak Adapter Theorem](../concepts/thm015-service-layer-boundary-zero-leak-adapter-theorem.md) (`depends_on`)
- [THM017 — Canonical IR Deterministic Serialization Theorem](../concepts/thm017-canonical-ir-deterministic-serialization-theorem.md) (`depends_on`)
- [THM018 — Timestamp-Invariant Deterministic Snapshot Theorem](../concepts/thm018-timestamp-invariant-deterministic-snapshot-theorem.md) (`depends_on`)
- [THM019 — Monotonic Revision History & Deterministic Rendering Theorem](../concepts/thm019-monotonic-revision-history-deterministic-rendering-theorem.md) (`depends_on`)
- [THM024 — Task Prefix Disjoint From Test Prefix Theorem](../concepts/thm024-task-prefix-disjoint-from-test-prefix-theorem.md) (`depends_on`)
- [THM027 — Standardized SDD Specification Schema Soundness Theorem](../concepts/thm027-standardized-sdd-specification-schema-soundness-theorem.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
