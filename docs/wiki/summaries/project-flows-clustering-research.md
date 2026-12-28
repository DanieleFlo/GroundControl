---
source: docs/raw/project-flows-clustering-research.md
type: summary
---

# Project Flows: Literature Survey & Clustering Benchmark Summary

Summarizes the research foundations and empirical benchmarks behind GroundControl Project Flows (`S054`, `src/groundcontrol/services/flow_clustering.py`):

- **Literature foundations**: Elmqvist & Fekete (2010) hierarchical aggregation and semantic zoom; Traag, Waltman & van Eck (2019) Leiden/CPM community detection with guaranteed connectivity; Tzerpos & Holt (2000) ACDC hierarchy-guided software clustering stability; Mancoridis et al. (1999) Bunch Modularization Quality (MQ); Sugiyama et al. (1981) and Schulze et al. (2014) ELK Layered compound layout; Misue, Eades et al. (1995) mental map determinism.
- **Empirical benchmark (`FLW-0001`, `FLW-0002`, `FLW-0003`)**: Pure topology (`pure_flow`) suffers poor leave-one-edge-out stability (`0.6443`–`0.7155`). Pure hierarchy (`pure_hierarchy`) collapses hub-spec flows (`FLW-0003`) into a single cluster. The **`balanced` profile `(0.34, 0.33, 0.33)`** was selected as `DEFAULT_WEIGHTS`, yielding 3–4 crisp clusters across all three real flows (`FLW-0003`: MQ `0.7556`, balance `0.9656`, 0% singletons; `FLW-0001`/`FLW-0002`: stability `0.9586`–`0.9973`).
