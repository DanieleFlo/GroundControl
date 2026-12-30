---
id: FM005
kind: formal_model
category: entities
scope: groundcontrol.wiki
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
---

# FM005 — GroundControl.RetrievalWiki Formal Model

Formalizes Hybrid RRF search monotonicity/fallback and Three-Layer Karpathy LLM Wiki raw-layer immutability and lint soundness.

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.wiki` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Module:** GroundControl.RetrievalWiki
- **Path:** formal/GroundControl/RetrievalWiki.lean

## Outgoing Relations

- `depends_on` → [FM001 — GroundControl.Core Foundational Formal Model](../entities/fm001-groundcontrol-core-foundational-formal-model.md) (GroundControl.RetrievalWiki imports FM001)
- `parent_of` → [THM009 — Hybrid RRF Monotonicity & Lexical Fallback Theorem](../concepts/thm009-hybrid-rrf-monotonicity-lexical-fallback-theorem.md)
- `parent_of` → [THM011 — Three-Layer LLM Wiki Immutability & Lint Soundness Theorem](../concepts/thm011-three-layer-llm-wiki-immutability-lint-soundness-theorem.md)
- `parent_of` → [THM040 — Failed publication retains the previous wiki](../concepts/thm040-failed-publication-retains-the-previous-wiki.md)
- `parent_of` → [THM042 — Protected AGENTS.md preservation under manage_agents_md](../concepts/thm042-protected-agents-md-preservation-under-manage-agents-md.md)
- `parent_of` → [THM049 — Successful wiki retry preserves failure evidence](../concepts/thm049-successful-wiki-retry-preserves-failure-evidence.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM009 — Hybrid RRF Monotonicity & Lexical Fallback Theorem](../concepts/thm009-hybrid-rrf-monotonicity-lexical-fallback-theorem.md) (`depends_on`)
- [THM011 — Three-Layer LLM Wiki Immutability & Lint Soundness Theorem](../concepts/thm011-three-layer-llm-wiki-immutability-lint-soundness-theorem.md) (`depends_on`)
- [THM049 — Successful wiki retry preserves failure evidence](../concepts/thm049-successful-wiki-retry-preserves-failure-evidence.md) (`depends_on`)
- [THM090 — Chapter ranges are valid, ordered and move together](../concepts/thm090-chapter-ranges-are-valid-ordered-and-move-together.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
