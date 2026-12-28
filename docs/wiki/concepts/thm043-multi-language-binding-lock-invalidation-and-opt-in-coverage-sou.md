---
id: THM043
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 16c4736785b7
---

# THM043 — Multi-language binding lock invalidation and opt-in coverage soundness

Multi-language binding lock invalidation and opt-in coverage soundness

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Graph.multilang_binding_grounding_and_optin_sound
- **Module:** GroundControl.Graph
- **Path:** formal/GroundControl/Graph.lean
- **Statement:** Non-Python symbol hash changes invalidate spec.lock while Code-to-Spec coverage remains opt-in for non-Python extensions

## Outgoing Relations

- `formalizes` → [S043 — Multi-language symbol binding registry supporting C, C++, CUDA, and Metal sources](../entities/s043-multi-language-symbol-binding-registry-supporting-c-c-cuda-and-m.md)

## Backlinks (Referenced By)

- [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
