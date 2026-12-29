---
id: THM085
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM085 — Create commands check their links first

Create commands check their links first

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Cli.create_checks_links_first
- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean
- **Statement:** A missing link target leaves the nodes and edges unchanged, and no create command produces an edge to a missing node.

## Outgoing Relations

- `formalizes` → [S066 — Create nothing when spec formal create fails on a link](../entities/s066-create-nothing-when-spec-formal-create-fails-on-a-link.md)
- `depends_on` → [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md)

## Backlinks (Referenced By)

- [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
