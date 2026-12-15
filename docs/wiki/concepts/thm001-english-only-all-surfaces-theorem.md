---
id: THM001
kind: theorem
category: concepts
scope: groundcontrol.formal.s001
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: a0318c2a8064
---

# THM001 — English-Only All-Surfaces Theorem

English-Only All-Surfaces Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s001` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Storage.english_only_requires_all_surfaces
- **Module:** GroundControl.Storage
- **Path:** formal/GroundControl/Storage.lean
- **Statement:** theorem english_only_requires_all_surfaces (s : RepoSurfaces) : s.isEnglishOnly = true <-> all 5 surfaces = .english

## Outgoing Relations

- `depends_on` → [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (Proven inside GroundControl.Storage)
- `formalizes` → [S001 — Strict English-Only Repository Language](../concepts/s001-strict-english-only-repository-language.md) (Kernel-checked Lean 4 theorem formalizing S001)

## Backlinks (Referenced By)

- [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
