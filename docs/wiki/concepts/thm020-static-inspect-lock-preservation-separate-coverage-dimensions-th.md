---
id: THM020
kind: theorem
category: concepts
scope: groundcontrol.formal.s020
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 9e45998136c5
---

# THM020 — Static Inspect Lock Preservation & Separate Coverage Dimensions Theorem

Static Inspect Lock Preservation & Separate Coverage Dimensions Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s020` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Cli.inspect_preserves_lock_and_separates_coverage
- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean
- **Statement:** theorem inspect_preserves_lock_and_separates_coverage : spec inspect never mutates spec.lock and separates code vs formal coverage

## Outgoing Relations

- `depends_on` → [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (Proven inside GroundControl.Cli)
- `formalizes` → [S020 — Coverage Reporting, Fast Static Inspection, and Lean Formal Artifact CLI](../entities/s020-coverage-reporting-fast-static-inspection-and-lean-formal-artifa.md) (Kernel-checked Lean 4 theorem formalizing S020)

## Backlinks (Referenced By)

- [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
