---
id: FM008
kind: formal_model
category: entities
scope: groundcontrol.cli
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
---

# FM008 — GroundControl.Cli Formal Model

Formalizes machine-first JSON CLI envelope invariants, read-only static inspection, and separate Code/Formal coverage dimensions.

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.cli` | **Effective Policy:** `approval_required` (from `DOM001`)

**Chapters**

- L23-26 ~21 tok Details — Module: GroundControl.Cli

## Details

- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean

## Outgoing Relations

- `depends_on` → [FM001 — GroundControl.Core Foundational Formal Model](../entities/fm001-groundcontrol-core-foundational-formal-model.md) (GroundControl.Cli imports FM001)
- `parent_of` → [THM008 — Machine-First CLI Envelope & Exit Code Soundness Theorem](../concepts/thm008-machine-first-cli-envelope-exit-code-soundness-theorem.md)
- `parent_of` → [THM020 — Static Inspect Lock Preservation & Separate Coverage Dimensions Theorem](../concepts/thm020-static-inspect-lock-preservation-separate-coverage-dimensions-th.md)
- `parent_of` → [THM025 — Workflow Tasks Listing Read-Only Theorem](../concepts/thm025-workflow-tasks-listing-read-only-theorem.md)
- `parent_of` → [THM028 — Non-Destructive Single-Command Init and Agent Skill Conflict Safety Theorem](../concepts/thm028-non-destructive-single-command-init-and-agent-skill-conflict-saf.md)
- `parent_of` → [THM029 — Lean Theorem Validation and Governed Binding Removal Soundness Theorem](../concepts/thm029-lean-theorem-validation-and-governed-binding-removal-soundness-t.md)
- `parent_of` → [THM048 — UTF-8 JSON wire round trip](../concepts/thm048-utf-8-json-wire-round-trip.md)
- `parent_of` → [THM053 — Verification fallback avoids an unwritable cache](../concepts/thm053-verification-fallback-avoids-an-unwritable-cache.md)
- `parent_of` → [THM068 — Node update exits with code 3 exactly while its approval is pending](../concepts/thm068-node-update-exits-with-code-3-exactly-while-its-approval-is-pend.md)
- `parent_of` → [THM073 — Node updates reject unknown keys and skip empty changes](../concepts/thm073-node-updates-reject-unknown-keys-and-skip-empty-changes.md)
- `parent_of` → [THM078 — Rejected skill writes change nothing](../concepts/thm078-rejected-skill-writes-change-nothing.md)
- `parent_of` → [THM079 — A skill write leaves all other skills unchanged](../concepts/thm079-a-skill-write-leaves-all-other-skills-unchanged.md)
- `parent_of` → [THM085 — Create commands check their links first](../concepts/thm085-create-commands-check-their-links-first.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM008 — Machine-First CLI Envelope & Exit Code Soundness Theorem](../concepts/thm008-machine-first-cli-envelope-exit-code-soundness-theorem.md) (`depends_on`)
- [THM020 — Static Inspect Lock Preservation & Separate Coverage Dimensions Theorem](../concepts/thm020-static-inspect-lock-preservation-separate-coverage-dimensions-th.md) (`depends_on`)
- [THM025 — Workflow Tasks Listing Read-Only Theorem](../concepts/thm025-workflow-tasks-listing-read-only-theorem.md) (`depends_on`)
- [THM028 — Non-Destructive Single-Command Init and Agent Skill Conflict Safety Theorem](../concepts/thm028-non-destructive-single-command-init-and-agent-skill-conflict-saf.md) (`depends_on`)
- [THM029 — Lean Theorem Validation and Governed Binding Removal Soundness Theorem](../concepts/thm029-lean-theorem-validation-and-governed-binding-removal-soundness-t.md) (`depends_on`)
- [THM048 — UTF-8 JSON wire round trip](../concepts/thm048-utf-8-json-wire-round-trip.md) (`depends_on`)
- [THM053 — Verification fallback avoids an unwritable cache](../concepts/thm053-verification-fallback-avoids-an-unwritable-cache.md) (`depends_on`)
- [THM073 — Node updates reject unknown keys and skip empty changes](../concepts/thm073-node-updates-reject-unknown-keys-and-skip-empty-changes.md) (`depends_on`)
- [THM078 — Rejected skill writes change nothing](../concepts/thm078-rejected-skill-writes-change-nothing.md) (`depends_on`)
- [THM079 — A skill write leaves all other skills unchanged](../concepts/thm079-a-skill-write-leaves-all-other-skills-unchanged.md) (`depends_on`)
- [FM011 — GroundControl.Uniformity Formal Model](../entities/fm011-groundcontrol-uniformity-formal-model.md) (`depends_on`)
- [THM085 — Create commands check their links first](../concepts/thm085-create-commands-check-their-links-first.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
