---
id: THM028
kind: theorem
category: concepts
scope: global
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2c32f2508d12
---

# THM028 — Non-Destructive Single-Command Init and Agent Skill Conflict Safety Theorem

Non-Destructive Single-Command Init and Agent Skill Conflict Safety Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `2`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Cli.init_non_destructive_conflict_safety
- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean
- **Statement:** theorem init_non_destructive_conflict_safety: default warn mode preserves all pre-existing files byte-for-byte with per-file remediation warnings, append mode preserves existing content verbatim as a prefix, missing files are created cleanly, and custom non-managed user skills are never overwritten under any mode.

## Outgoing Relations

- `formalizes` → [S028 — Single-Command Non-Destructive Project Init, Bundled Agent Skills, and AGENTS.md Skill Discovery](../entities/s028-single-command-non-destructive-project-init-bundled-agent-skills.md)
- `depends_on` → [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md)

## Backlinks (Referenced By)

- [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
