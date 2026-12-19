---
id: DEC001
kind: decision
category: comparisons
scope: groundcontrol.storage
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2ced834c1458
---

# DEC001 — Canonical JSON Storage with Rebuildable SQLite FTS5 Index

Use canonical Git-friendly JSON files in .spec/ as the single source of truth with a rebuildable SQLite FTS5 derived index.

- **Kind:** `decision` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.storage` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Use canonical Git-friendly JSON files in .spec/ as the single source of truth with a rebuildable SQLite FTS5 derived index.

- **Context:** Binary databases break Git diffs, code review, and merge conflict resolution, while raw JSON scans alone are slow for structured and full-text agent queries.
- **Decision:** Persist all authoritative IR entities as sorted, canonical JSON files in .spec/ and materialize a disposable, deterministically rebuildable SQLite FTS5 index in .spec/cache/index.db.

## Consequences

- Every IR change produces clean, reviewable Git diffs and deterministic snapshot hashes.
- Deleting .spec/cache/index.db never loses data and is fully recovered by spec index rebuild.

## Alternatives

- Store authoritative specifications directly inside SQLite
- Use unindexed YAML/Markdown files without an FTS5 search index
## Outgoing Relations

- `applies_to` → [S017 — Canonical Intermediate Representation (IR) Models and Deterministic Serialization](../entities/s017-canonical-intermediate-representation-ir-models-and-deterministi.md) (Canonical JSON models underpin Git-friendly storage)
- `applies_to` → [S018 — Repository Persistence, Deterministic Snapshots, and SQLite FTS5 Search Index](../entities/s018-repository-persistence-deterministic-snapshots-and-sqlite-fts5-s.md) (Granular JSON files + rebuildable SQLite FTS5 index)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
