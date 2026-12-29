---
id: THM073
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM073 — Node updates reject unknown keys and skip empty changes

Node updates reject unknown keys and skip empty changes

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Cli.node_update_checks_keys_and_changes
- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean
- **Statement:** A patch with an unknown key fails and keeps the revision; an accepted patch adds a revision exactly when it changes the node.

## Outgoing Relations

- `formalizes` → [S060 — Reject unknown top-level keys in spec node update patches](../entities/s060-reject-unknown-top-level-keys-in-spec-node-update-patches.md)
- `depends_on` → [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md)

## Backlinks (Referenced By)

- [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
