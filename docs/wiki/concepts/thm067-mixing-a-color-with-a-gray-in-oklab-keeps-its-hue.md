---
id: THM067
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 16c4736785b7
---

# THM067 — Mixing a color with a gray in OKLab keeps its hue

Mixing a color with a gray in OKLab keeps its hue

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Frontend.oklab_tint_preserves_hue
- **Module:** GroundControl.Frontend
- **Path:** formal/GroundControl/Frontend.lean
- **Statement:** Proves a weighted OKLab mix of a color and a gray is parallel to the color in the hue plane and never points in the opposite direction.

## Outgoing Relations

- `formalizes` → [S058 — Mix soft color tokens in a hue-safe color space](../entities/s058-mix-soft-color-tokens-in-a-hue-safe-color-space.md)

## Backlinks (Referenced By)

- [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
