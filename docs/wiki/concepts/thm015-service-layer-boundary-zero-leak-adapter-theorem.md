---
id: THM015
kind: theorem
category: concepts
scope: groundcontrol.formal.s015
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 5e1269e7b7be
---

# THM015 — Service Layer Boundary & Zero-Leak Adapter Theorem

Service Layer Boundary & Zero-Leak Adapter Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s015` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Storage.adapters_mutate_only_via_service_layer
- **Module:** GroundControl.Storage
- **Path:** formal/GroundControl/Storage.lean
- **Statement:** theorem adapters_mutate_only_via_service_layer : CLI and Dashboard adapters never call repository directly

## Outgoing Relations

- `depends_on` → [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (Proven inside GroundControl.Storage)
- `formalizes` → [S015 — Service Layer Architecture, Encapsulation, and Zero-Leak Boundaries](../entities/s015-service-layer-architecture-encapsulation-and-zero-leak-boundarie.md) (Kernel-checked Lean 4 theorem formalizing S015)

## Backlinks (Referenced By)

- [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
