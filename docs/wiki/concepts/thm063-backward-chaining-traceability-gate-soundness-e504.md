---
id: THM063
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM063 — Backward-chaining traceability gate soundness (E504)

Backward-chaining traceability gate soundness (E504)

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Verification.backward_chaining_traceability_sound
- **Module:** GroundControl.Verification
- **Path:** formal/GroundControl/Verification.lean
- **Statement:** When require_todo_traceability is enabled with a verified spec.lock baseline, E504 clears iff every impacted spec is declared in spec_ids of an in_progress or done PlanTask within an open (planned/failed) Todo.

## Outgoing Relations

- `formalizes` → [S002 — Unified Verification Pipeline Always Runs Application Tests](../entities/s002-unified-verification-pipeline-always-runs-application-tests.md)
- `depends_on` → [FM003 — GroundControl.Verification Formal Model](../entities/fm003-groundcontrol-verification-formal-model.md)
- `formalizes` → [S043 — Multi-language symbol binding registry supporting C, C++, CUDA, and Metal sources](../entities/s043-multi-language-symbol-binding-registry-supporting-c-c-cuda-and-m.md)
- `formalizes` → [S044 — Multimedia Todos, plan publication and agent retrieval](../entities/s044-multimedia-todos-plan-publication-and-agent-retrieval.md)

## Backlinks (Referenced By)

- [FM003 — GroundControl.Verification Formal Model](../entities/fm003-groundcontrol-verification-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
