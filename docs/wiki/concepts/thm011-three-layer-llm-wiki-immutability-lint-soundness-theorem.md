---
id: THM011
kind: theorem
category: concepts
scope: groundcontrol.formal.s011
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
---

# THM011 — Three-Layer LLM Wiki Immutability & Lint Soundness Theorem

Three-Layer LLM Wiki Immutability & Lint Soundness Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.formal.s011` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.RetrievalWiki.wiki_raw_immutable_and_lint_sound
- **Module:** GroundControl.RetrievalWiki
- **Path:** formal/GroundControl/RetrievalWiki.lean
- **Statement:** theorem wiki_raw_immutable_and_lint_sound : compileWiki preserves rawFiles & summaryFiles /\ isOk <-> zero issues across all 6 checks, wrong line ranges included

## Outgoing Relations

- `depends_on` → [FM005 — GroundControl.RetrievalWiki Formal Model](../entities/fm005-groundcontrol-retrievalwiki-formal-model.md) (Proven inside GroundControl.RetrievalWiki)
- `formalizes` → [S011 — Karpathy LLM Wiki Hierarchical Documentation Architecture](../entities/s011-karpathy-llm-wiki-hierarchical-documentation-architecture.md) (Kernel-checked Lean 4 theorem formalizing S011)

## Backlinks (Referenced By)

- [FM005 — GroundControl.RetrievalWiki Formal Model](../entities/fm005-groundcontrol-retrievalwiki-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
