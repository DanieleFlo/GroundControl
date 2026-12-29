---
id: THM086
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: mutable
policy_source: project.default
snapshot: 462c410ed49d
---

# THM086 — A folder adds up the files above the limit of its parts, and a higher limit never adds one

A folder adds up the files above the limit of its parts, and a higher limit never adds one

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `mutable` (from `project.default`)

## Details

- **Lean Theorem:** GroundControl.Verification.files_above_additive_antitone
- **Module:** GroundControl.Verification
- **Path:** formal/GroundControl/Verification.lean
- **Statement:** The count of files above the limit is additive over folder parts and never grows when the limit is raised

## Outgoing Relations

- `formalizes` → [S067 — Complexity explorer with folder statistics and an editable limit](../entities/s067-complexity-explorer-with-folder-statistics-and-an-editable-limit.md)
- `depends_on` → [FM003 — GroundControl.Verification Formal Model](../entities/fm003-groundcontrol-verification-formal-model.md)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
