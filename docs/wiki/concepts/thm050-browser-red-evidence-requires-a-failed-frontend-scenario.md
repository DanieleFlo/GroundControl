---
id: THM050
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
---

# THM050 — Browser red evidence requires a failed frontend scenario

Browser red evidence requires a failed frontend scenario

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Governance.browser_red_evidence_requires_failed_frontend_scenario
- **Module:** GroundControl.Governance
- **Path:** formal/GroundControl/Governance.lean
- **Statement:** Browser red evidence requires a failed frontend scenario

## Outgoing Relations

- `formalizes` → [S047 — Support red-phase checks for frontend-only edits](../entities/s047-support-red-phase-checks-for-frontend-only-edits.md)
- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md)
- `formalizes` → [S071 — Feature workflow tells agents to run a removed command](../entities/s071-feature-workflow-tells-agents-to-run-a-removed-command.md) (The recorded evidence is valid only with a frontend-only change, a nonempty scenario and failure, and a nonzero exit code, which are the fields that the instruction asks for.)

## Backlinks (Referenced By)

- [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
