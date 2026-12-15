---
id: THM034
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3e0f08e79c1a
---

# THM034 — Requirement checkpoints preserve existing workflow gates

Requirement checkpoints preserve existing workflow gates

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Governance.requirement_checkpoint_preserves_gate
- **Module:** GroundControl.Governance
- **Path:** formal/GroundControl/Governance.lean
- **Statement:** Resumption requires recorded change evidence and the existing gate

## Outgoing Relations

- `formalizes` → [S034 — Capture requirement changes after the specification stage](../entities/s034-capture-requirement-changes-after-the-specification-stage.md)
- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md)

## Backlinks (Referenced By)

- [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
