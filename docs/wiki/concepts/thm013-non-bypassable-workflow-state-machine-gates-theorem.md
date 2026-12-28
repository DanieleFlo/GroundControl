---
id: THM013
kind: theorem
category: concepts
scope: groundcontrol.formal.s013
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 9e45998136c5
---

# THM013 — Non-Bypassable Workflow State Machine Gates Theorem

Non-Bypassable Workflow State Machine Gates Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s013` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Governance.workflow_gates_non_bypassable
- **Module:** GroundControl.Governance
- **Path:** formal/GroundControl/Governance.lean
- **Statement:** theorem workflow_gates_non_bypassable : blocked_on_approval cannot advance, unverified fails verified gate, human_gate cannot advance directly

## Outgoing Relations

- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (Proven inside GroundControl.Governance)
- `formalizes` → [S013 — Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates](../entities/s013-configurable-workflow-state-machine-with-non-bypassable-human-an.md) (Kernel-checked Lean 4 theorem formalizing S013)

## Backlinks (Referenced By)

- [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
