---
id: THM041
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM041 — Pytest command detection and non-duplicating JUnit attachment soundness

Pytest command detection and non-duplicating JUnit attachment soundness

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Verification.pytest_junit_attachment_sound
- **Module:** GroundControl.Verification
- **Path:** formal/GroundControl/Verification.lean
- **Statement:** Pytest commands attach JUnit XML evidence without duplicating existing --junitxml options and unrecognized runners fail closed

## Outgoing Relations

- `formalizes` → [S041 — Robust pytest command detection for JUnit conformance evidence](../entities/s041-robust-pytest-command-detection-for-junit-conformance-evidence.md)

## Backlinks (Referenced By)

- [FM003 — GroundControl.Verification Formal Model](../entities/fm003-groundcontrol-verification-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
