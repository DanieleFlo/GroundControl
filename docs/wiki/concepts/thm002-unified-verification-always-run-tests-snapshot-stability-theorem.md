---
id: THM002
kind: theorem
category: concepts
scope: groundcontrol.formal.s002
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 16c4736785b7
---

# THM002 — Unified Verification Always-Run Tests & Snapshot Stability Theorem

Unified Verification Always-Run Tests & Snapshot Stability Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s002` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Verification.verified_run_requires_passing_tests
- **Module:** GroundControl.Verification
- **Path:** formal/GroundControl/Verification.lean
- **Statement:** theorem verified_run_requires_passing_tests (r : VerificationRun) (hok : r.overallOk = true) : r.applicationTests = .passed /\ r.snapshotBefore = r.snapshotAfter /\ (r.requireLean = true -> lean checks passed)

## Outgoing Relations

- `depends_on` → [FM003 — GroundControl.Verification Formal Model](../entities/fm003-groundcontrol-verification-formal-model.md) (Proven inside GroundControl.Verification)
- `formalizes` → [S002 — Unified Verification Pipeline Always Runs Application Tests](../entities/s002-unified-verification-pipeline-always-runs-application-tests.md) (Kernel-checked Lean 4 theorem formalizing S002)

## Backlinks (Referenced By)

- [FM003 — GroundControl.Verification Formal Model](../entities/fm003-groundcontrol-verification-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
