---
id: FM010
kind: formal_model
category: entities
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# FM010 — GroundControl.Audits Formal Model

GroundControl.Audits Formal Model

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Module:** GroundControl.Audits
- **Path:** formal/GroundControl/Audits.lean
- **Statement:** Formalizes S061 audit reminder due rule, reset, postponement and snapshot invariance.

## Outgoing Relations

- `depends_on` → [FM001 — GroundControl.Core Foundational Formal Model](../entities/fm001-groundcontrol-core-foundational-formal-model.md)
- `parent_of` → [THM074 — An audit reminder is due exactly when a limit is reached and it is not postponed](../concepts/thm074-an-audit-reminder-is-due-exactly-when-a-limit-is-reached-and-it-.md)
- `parent_of` → [THM075 — More time or changes never make a due audit reminder not due](../concepts/thm075-more-time-or-changes-never-make-a-due-audit-reminder-not-due.md)
- `parent_of` → [THM076 — Resetting an audit reminder restarts only that reminder](../concepts/thm076-resetting-an-audit-reminder-restarts-only-that-reminder.md)
- `parent_of` → [THM077 — Audit reminders leave the semantic snapshot unchanged](../concepts/thm077-audit-reminders-leave-the-semantic-snapshot-unchanged.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM074 — An audit reminder is due exactly when a limit is reached and it is not postponed](../concepts/thm074-an-audit-reminder-is-due-exactly-when-a-limit-is-reached-and-it-.md) (`depends_on`)
- [THM075 — More time or changes never make a due audit reminder not due](../concepts/thm075-more-time-or-changes-never-make-a-due-audit-reminder-not-due.md) (`depends_on`)
- [THM076 — Resetting an audit reminder restarts only that reminder](../concepts/thm076-resetting-an-audit-reminder-restarts-only-that-reminder.md) (`depends_on`)
- [THM077 — Audit reminders leave the semantic snapshot unchanged](../concepts/thm077-audit-reminders-leave-the-semantic-snapshot-unchanged.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
