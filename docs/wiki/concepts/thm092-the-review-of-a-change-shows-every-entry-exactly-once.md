---
id: THM092
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: mutable
policy_source: project.default
---

# THM092 — The review of a change shows every entry exactly once

The review of a change shows every entry exactly once

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `mutable` (from `project.default`)

## Details

- **Lean Theorem:** GroundControl.Governance.review_shows_every_entry_once
- **Module:** GroundControl.Governance
- **Path:** formal/GroundControl/Governance.lean
- **Statement:** For any pairing rule, the review of a list shows every old entry once and in order, and every new entry once, so no difference is lost or invented.

## Outgoing Relations

- `formalizes` → [S005 — Frontend Notification and Before/After Diff Approval Gate](../entities/s005-frontend-notification-and-before-after-diff-approval-gate.md)
- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
