---
id: THM054
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3db7ac0ccd86
---

# THM054 — Semantic workflow tones distinguish every task state

Semantic workflow tones distinguish every task state

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Frontend.workflow_tone_distinguishes_states
- **Module:** GroundControl.Frontend
- **Path:** formal/GroundControl/Frontend.lean
- **Statement:** Two workflow states have equal semantic presentation tones exactly when they are the same state.

## Outgoing Relations

- `formalizes` → [S051 — Consistent frontend interactions and visual semantics](../entities/s051-consistent-frontend-interactions-and-visual-semantics.md)
- `depends_on` → [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md)

## Backlinks (Referenced By)

- [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
