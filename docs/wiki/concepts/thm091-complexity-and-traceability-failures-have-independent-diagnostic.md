---
id: THM091
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: mutable
policy_source: project.default
---

# THM091 — Complexity and traceability failures have independent diagnostic codes

Complexity and traceability failures have independent diagnostic codes

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `mutable` (from `project.default`)

## Details

- **Lean Theorem:** GroundControl.Verification.independent_verification_diagnostics
- **Module:** GroundControl.Verification
- **Path:** formal/GroundControl/Verification.lean
- **Statement:** E506 occurs exactly when at least one file exceeds the limit, and E504 occurs exactly when at least one specification lacks Todo coverage. Both can occur together.

## Outgoing Relations

- `formalizes` → [S070 — Distinguish complexity and traceability diagnostics](../entities/s070-distinguish-complexity-and-traceability-diagnostics.md)
- `depends_on` → [FM003 — GroundControl.Verification Formal Model](../entities/fm003-groundcontrol-verification-formal-model.md)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
