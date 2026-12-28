---
id: THM068
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3db7ac0ccd86
---

# THM068 — Node update exits with code 3 exactly while its approval is pending

Node update exits with code 3 exactly while its approval is pending

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Cli.node_update_exit_code_reports_pending
- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean
- **Statement:** Proves spec node update exits with code 3 iff the change is pending approval and with code 0 iff it is applied.

## Outgoing Relations

- `formalizes` → [S059 — Return exit code 3 from spec node update when approval is pending](../entities/s059-return-exit-code-3-from-spec-node-update-when-approval-is-pendin.md)

## Backlinks (Referenced By)

- [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
