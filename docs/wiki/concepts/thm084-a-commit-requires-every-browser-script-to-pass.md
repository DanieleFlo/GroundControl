---
id: THM084
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM084 — A commit requires every browser script to pass

A commit requires every browser script to pass

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Governance.commit_requires_every_browser_script
- **Module:** GroundControl.Governance
- **Path:** formal/GroundControl/Governance.lean
- **Statement:** A commit is ready if and only if pytest and every browser script pass; one failing script blocks it.

## Outgoing Relations

- `formalizes` → [S062 — Browser regression script for explorers fails on the committed version](../entities/s062-browser-regression-script-for-explorers-fails-on-the-committed-v.md)
- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md)

## Backlinks (Referenced By)

- [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
