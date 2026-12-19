---
id: THM025
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2ced834c1458
---

# THM025 — Workflow Tasks Listing Read-Only Theorem

Workflow Tasks Listing Read-Only Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean
- **Statement:** theorem workflow_tasks_listing_read_only (lockSnap : String) : lockSnapshotAfter = lockSnap

## Outgoing Relations

- `formalizes` → [S025 — Add spec workflow tasks subcommand to list active and historical tasks](../entities/s025-add-spec-workflow-tasks-subcommand-to-list-active-and-historical.md)
- `depends_on` → [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md)

## Backlinks (Referenced By)

- [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
