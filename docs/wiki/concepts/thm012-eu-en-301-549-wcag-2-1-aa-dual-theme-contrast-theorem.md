---
id: THM012
kind: theorem
category: concepts
scope: groundcontrol.formal.s012
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2c32f2508d12
---

# THM012 — EU EN 301 549 / WCAG 2.1 AA Dual-Theme Contrast Theorem

EU EN 301 549 / WCAG 2.1 AA Dual-Theme Contrast Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s012` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Frontend.wcag_aa_contrast_sound
- **Module:** GroundControl.Frontend
- **Path:** formal/GroundControl/Frontend.lean
- **Statement:** theorem wcag_aa_contrast_sound : passesEU -> lightMinRatio100 >= 450 /\ darkMinRatio100 >= 450 /\ large-text AA holds

## Outgoing Relations

- `depends_on` → [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (Proven inside GroundControl.Frontend)
- `formalizes` → [S012 — EU Accessibility Compliance (EN 301 549 / WCAG 2.1 AA) and Automated Contrast Auditing](../entities/s012-eu-accessibility-compliance-en-301-549-wcag-2-1-aa-and-automated.md) (Kernel-checked Lean 4 theorem formalizing S012)

## Backlinks (Referenced By)

- [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
