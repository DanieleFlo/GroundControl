---
id: THM016
kind: theorem
category: concepts
scope: groundcontrol.formal.s016
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 9e45998136c5
---

# THM016 — 100% Coverage & Zero-Warning Quality Gate Theorem

100% Coverage & Zero-Warning Quality Gate Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s016` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Verification.full_coverage_iff_zero_uncovered
- **Module:** GroundControl.Verification
- **Path:** formal/GroundControl/Verification.lean
- **Statement:** theorem full_coverage_iff_zero_uncovered : passes -> zero uncovered symbols /\ 100.00% statements /\ 0 ResourceWarnings /\ 0 ruff errors

## Outgoing Relations

- `depends_on` → [FM003 — GroundControl.Verification Formal Model](../entities/fm003-groundcontrol-verification-formal-model.md) (Proven inside GroundControl.Verification)
- `formalizes` → [S016 — End-to-End Verification, 100% Coverage, and Clean Resource Hygiene](../entities/s016-end-to-end-verification-100-coverage-and-clean-resource-hygiene.md) (Kernel-checked Lean 4 theorem formalizing S016)

## Backlinks (Referenced By)

- [FM003 — GroundControl.Verification Formal Model](../entities/fm003-groundcontrol-verification-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
