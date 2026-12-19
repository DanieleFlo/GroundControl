---
id: THM029
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 5e1269e7b7be
---

# THM029 — Lean Theorem Validation and Governed Binding Removal Soundness Theorem

Lean Theorem Validation and Governed Binding Removal Soundness Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Cli.formal_create_and_binding_remove_policy_soundness
- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean
- **Statement:** theorem formal_create_and_binding_remove_policy_soundness: --lean-theorem validates real Lean declaration presence and spec bindings remove strictly enforces mutable/approval_required/immutable policies.

## Outgoing Relations

- `formalizes` → [S029 — Add --lean-theorem to spec formal create and add spec bindings remove](../entities/s029-add-lean-theorem-to-spec-formal-create-and-add-spec-bindings-rem.md)
- `depends_on` → [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md)

## Backlinks (Referenced By)

- [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
