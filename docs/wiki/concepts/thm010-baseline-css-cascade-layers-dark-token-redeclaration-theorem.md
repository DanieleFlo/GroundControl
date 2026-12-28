---
id: THM010
kind: theorem
category: concepts
scope: groundcontrol.formal.s010
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 9e45998136c5
---

# THM010 — Baseline CSS Cascade Layers & Dark Token Redeclaration Theorem

Baseline CSS Cascade Layers & Dark Token Redeclaration Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s010` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Frontend.baseline_css_tokens_complete
- **Module:** GroundControl.Frontend
- **Path:** formal/GroundControl/Frontend.lean
- **Statement:** theorem baseline_css_tokens_complete : usesCascadeLayers /\ redeclaresDarkDerivedTokens /\ staticTailwindColorViolations = 0

## Outgoing Relations

- `depends_on` → [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (Proven inside GroundControl.Frontend)
- `formalizes` → [S010 — Modern Baseline CSS Design System for Frontend](../entities/s010-modern-baseline-css-design-system-for-frontend.md) (Kernel-checked Lean 4 theorem formalizing S010)

## Backlinks (Referenced By)

- [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
