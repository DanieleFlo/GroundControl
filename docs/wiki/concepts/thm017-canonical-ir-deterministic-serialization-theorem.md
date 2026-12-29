---
id: THM017
kind: theorem
category: concepts
scope: groundcontrol.formal.s017
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 462c410ed49d
---

# THM017 — Canonical IR Deterministic Serialization Theorem

Canonical IR Deterministic Serialization Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s017` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Storage.canonical_serialization_deterministic
- **Module:** GroundControl.Storage
- **Path:** formal/GroundControl/Storage.lean
- **Statement:** theorem canonical_serialization_deterministic : a = b -> canonicalPayload a = canonicalPayload b

## Outgoing Relations

- `depends_on` → [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (Proven inside GroundControl.Storage)
- `formalizes` → [S017 — Canonical Intermediate Representation (IR) Models and Deterministic Serialization](../entities/s017-canonical-intermediate-representation-ir-models-and-deterministi.md) (Kernel-checked Lean 4 theorem formalizing S017)

## Backlinks (Referenced By)

- [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
