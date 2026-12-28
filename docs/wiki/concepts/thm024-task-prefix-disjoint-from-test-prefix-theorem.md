---
id: THM024
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 16c4736785b7
---

# THM024 — Task Prefix Disjoint From Test Prefix Theorem

Task Prefix Disjoint From Test Prefix Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Module:** GroundControl.Storage
- **Path:** formal/GroundControl/Storage.lean
- **Statement:** theorem task_prefix_disjoint_from_test_prefix (num : Nat) : (TSK- ++ toString num) != (T ++ toString num)

## Outgoing Relations

- `formalizes` → [S024 — Disambiguate workflow task ID prefix (TSK-) from test node ID prefix (T)](../entities/s024-disambiguate-workflow-task-id-prefix-tsk-from-test-node-id-prefi.md)
- `depends_on` → [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md)

## Backlinks (Referenced By)

- [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
