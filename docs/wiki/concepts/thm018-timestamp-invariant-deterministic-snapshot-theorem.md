---
id: THM018
kind: theorem
category: concepts
scope: groundcontrol.formal.s018
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 5e1269e7b7be
---

# THM018 — Timestamp-Invariant Deterministic Snapshot Theorem

Timestamp-Invariant Deterministic Snapshot Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s018` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Storage.snapshot_ignores_transient_timestamps
- **Module:** GroundControl.Storage
- **Path:** formal/GroundControl/Storage.lean
- **Statement:** theorem snapshot_ignores_transient_timestamps : canonicalPayload invariant under createdAt/updatedAt changes

## Outgoing Relations

- `depends_on` → [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (Proven inside GroundControl.Storage)
- `formalizes` → [S018 — Repository Persistence, Deterministic Snapshots, and SQLite FTS5 Search Index](../entities/s018-repository-persistence-deterministic-snapshots-and-sqlite-fts5-s.md) (Kernel-checked Lean 4 theorem formalizing S018)

## Backlinks (Referenced By)

- [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
