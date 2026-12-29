---
id: THM009
kind: theorem
category: concepts
scope: groundcontrol.formal.s009
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 462c410ed49d
---

# THM009 — Hybrid RRF Monotonicity & Lexical Fallback Theorem

Hybrid RRF Monotonicity & Lexical Fallback Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s009` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.RetrievalWiki.hybrid_search_falls_back_cleanly
- **Module:** GroundControl.RetrievalWiki
- **Path:** formal/GroundControl/RetrievalWiki.lean
- **Statement:** theorem hybrid_search_falls_back_cleanly : rrfDenom strictly positive & monotonic /\ hybrid without embeddings -> lexicalFallback

## Outgoing Relations

- `depends_on` → [FM005 — GroundControl.RetrievalWiki Formal Model](../entities/fm005-groundcontrol-retrievalwiki-formal-model.md) (Proven inside GroundControl.RetrievalWiki)
- `formalizes` → [S009 — Documentation RAG and Hybrid Search via Google Gemini Embedding 2](../entities/s009-documentation-rag-and-hybrid-search-via-google-gemini-embedding-.md) (Kernel-checked Lean 4 theorem formalizing S009)

## Backlinks (Referenced By)

- [FM005 — GroundControl.RetrievalWiki Formal Model](../entities/fm005-groundcontrol-retrievalwiki-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
