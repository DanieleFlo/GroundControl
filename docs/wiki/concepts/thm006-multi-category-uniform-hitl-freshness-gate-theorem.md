---
id: THM006
kind: theorem
category: concepts
scope: groundcontrol.formal.s006
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2c32f2508d12
---

# THM006 — Multi-Category Uniform HITL Freshness Gate Theorem

Multi-Category Uniform HITL Freshness Gate Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s006` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Governance.all_hitl_categories_share_freshness_gate
- **Module:** GroundControl.Governance
- **Path:** formal/GroundControl/Governance.lean
- **Statement:** theorem all_hitl_categories_share_freshness_gate : executeApproval cat status expRev curRev = .executed <-> status = .pending /\ expRev = curRev

## Outgoing Relations

- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (Proven inside GroundControl.Governance)
- `formalizes` → [S006 — Generalized Multi-Category Human-in-the-Loop Approvals](../entities/s006-generalized-multi-category-human-in-the-loop-approvals.md) (Kernel-checked Lean 4 theorem formalizing S006)

## Backlinks (Referenced By)

- [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
