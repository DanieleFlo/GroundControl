---
id: FM009
kind: formal_model
category: entities
scope: groundcontrol.flows
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 9e45998136c5
---

# FM009 — GroundControl.Flows Formal Model

Formalizes S054 Project Flow cluster tree determinism, bottom-up sync drift propagation, asymmetric human/agent delete and proposal governance, and snapshot invariance.

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.flows` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Module:** GroundControl.Flows
- **Path:** formal/GroundControl/Flows.lean

## Outgoing Relations

- `parent_of` → [THM059 — Cluster tree extraction is deterministic and preserves well-formedness](../concepts/thm059-cluster-tree-extraction-is-deterministic-and-preserves-well-form.md)
- `parent_of` → [THM060 — Out-of-sync state holds iff a descendant carries drift](../concepts/thm060-out-of-sync-state-holds-iff-a-descendant-carries-drift.md)
- `parent_of` → [THM061 — Agent flow delete and propose require HITL approval while human delete executes directly](../concepts/thm061-agent-flow-delete-and-propose-require-hitl-approval-while-human-.md)
- `parent_of` → [THM062 — Project Flows, favorites, and flow prompts leave computeSnapshot invariant](../concepts/thm062-project-flows-favorites-and-flow-prompts-leave-computesnapshot-i.md)
- `depends_on` → [FM001 — GroundControl.Core Foundational Formal Model](../entities/fm001-groundcontrol-core-foundational-formal-model.md)
- `parent_of` → [THM065 — Before and Now views recover exactly the two compared flow versions](../concepts/thm065-before-and-now-views-recover-exactly-the-two-compared-flow-versi.md)
- `parent_of` → [THM066 — Every flow is listed in exactly one of the favorites strip and the flow table](../concepts/thm066-every-flow-is-listed-in-exactly-one-of-the-favorites-strip-and-t.md)
- `parent_of` → [THM070 — Growing the flow table keeps order and loaded flows without duplicates](../concepts/thm070-growing-the-flow-table-keeps-order-and-loaded-flows-without-dupl.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM070 — Growing the flow table keeps order and loaded flows without duplicates](../concepts/thm070-growing-the-flow-table-keeps-order-and-loaded-flows-without-dupl.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
