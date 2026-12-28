---
id: THM005
kind: theorem
category: concepts
scope: groundcontrol.formal.s005
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 16c4736785b7
---

# THM005 — Protected Specification HITL Gate & Revision Conflict Theorem

Protected Specification HITL Gate & Revision Conflict Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s005` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Governance.protected_spec_mutation_gated
- **Module:** GroundControl.Governance
- **Path:** formal/GroundControl/Governance.lean
- **Statement:** theorem protected_spec_mutation_gated : protected mutation without ticket -> pending_approval /\ revision drift -> rejected_revision_conflict

## Outgoing Relations

- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (Proven inside GroundControl.Governance)
- `formalizes` → [S005 — Frontend Notification and Before/After Diff Approval Gate](../entities/s005-frontend-notification-and-before-after-diff-approval-gate.md) (Kernel-checked Lean 4 theorem formalizing S005)

## Backlinks (Referenced By)

- [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
