---
id: THM089
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: mutable
policy_source: project.default
---

# THM089 — The Lean scan ignores comments and reports the same word in code

The Lean scan ignores comments and reports the same word in code

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `mutable` (from `project.default`)

## Details

- **Lean Theorem:** GroundControl.Verification.lean_scan_ignores_only_comments
- **Module:** GroundControl.Verification
- **Path:** formal/GroundControl/Verification.lean
- **Statement:** A comment never changes what the scan reports, while the word in code is always reported

## Outgoing Relations

- `formalizes` → [S068 — Report custom Lean axioms and ignore sorry in comments](../entities/s068-report-custom-lean-axioms-and-ignore-sorry-in-comments.md)
- `depends_on` → [FM003 — GroundControl.Verification Formal Model](../entities/fm003-groundcontrol-verification-formal-model.md)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
