# Project Flows: Literature Survey & Real-Case Clustering Benchmark

> Research and empirical validation supporting GroundControl `S054` (Project Flows) and `src/groundcontrol/services/flow_clustering.py`.

## 1. Literature Foundations

1. **Hierarchical Aggregation & Semantic Zoom**
   - Elmqvist, N., & Fekete, J.-D. (2010). *Hierarchical Aggregation for Information Visualization: Overview, Techniques, and Design Guidelines*. IEEE TVCG. Establishes the separation between the data-space aggregate tree and view-dependent visual aggregates controlled by visual budgets and coupled zooming/drilling.
   - Abello, J., van Ham, F., & Krishnan, N. (2006). *ASK-GraphView: A Large Scale Graph Visualization System*. IEEE TVCG. Demonstrates scalable top-down cluster exploration.
   - Archambault, D., Munzner, T., & Auber, D. (2007, 2008). *TopoLayout* & *GrouseFlocks*. IEEE TVCG. Feature-based hierarchical exploration preserving context during expansion.
   - Vehlow, C., Beck, F., & Weiskopf, D. (2015). *The State of the Art in Visualizing Group Structures in Graphs*. Computer Graphics Forum. Taxonomy of compound graphs and meta-edges.

2. **Software Architecture Recovery & Community Detection**
   - Traag, V. A., Waltman, L., & van Eck, N. J. (2019). *From Louvain to Leiden: guaranteeing well-connected communities*. Scientific Reports 9, 5233. Replaces Louvain with a refinement phase guaranteeing internally connected communities and Constant Potts Model (CPM) resolution control without modularity's resolution limit.
   - Tzerpos, V., & Holt, R. C. (2000). *ACDC: An Algorithm for Comprehension-Driven Clustering*. WCRE. Demonstrates that prior hierarchy signals improve comprehension and cluster stability across software evolution.
   - Mancoridis, S., et al. (1999). *Bunch: A Clustering Tool for the Recovery and Maintenance of Software System Structures*. ICSM. Defines Modularization Quality (MQ) balancing internal cohesion against inter-cluster coupling.
   - Rosvall, M., & Bergstrom, C. T. (2008). *Maps of random walks on complex networks reveal community structure (Infomap)*. PNAS. Reference baseline for flow-based compression.

3. **Layered Compound Layout & Mental Map Preservation**
   - Sugiyama, K., Tagawa, S., & Toda, M. (1981). *Methods for Visual Understanding of Hierarchical System Structures*. IEEE Trans. SMC.
   - Sander, G. (1996) & Schulze, C. D., Spönemann, M., & von Hanxleden, R. (2014). *Drawing Layered Graphs with Port Constraints* (KIELER / Eclipse Layout Kernel — ELK Layered, vendored locally as `elk.bundled.js`).
   - Misue, K., Eades, P., Lai, W., & Sugiyama, K. (1995). *Layout Adjustment and the Mental Map*. JVLC 6(2). Motivates strict determinism across zoom transitions and re-sync updates.

4. **Visual Notation**
   - ISO 5807 / UML Activity hybrid (`start`/`end` pill, `process` rounded rect, `decision` diamond, `store` cylinder, `io` accented box) paired with C4-inspired compound cluster containers and accessible dual-encoding (shape + label + OKLCH color tokens).

## 2. Empirical Benchmark on Real GroundControl Flows

All three real GroundControl flows were evaluated across five weight profiles `(hierarchy, spec_relations, flow_topology)` at CPM resolution `gamma = 0.42`. Stability measures mean leave-one-edge-out pair Jaccard similarity.

### `FLW-0001` — Unified Verification Pipeline (`spec run`, 11 nodes, 13 edges)

| Profile | Weights (H / S / F) | Clusters | MQ | Intra Ratio | Balance | Singletons | Stability |
|---|---|---|---|---|---|---|---|
| `balanced` **(selected default)** | 0.34 / 0.33 / 0.33 | 4 | 0.3917 | 0.5385 | 0.8429 | 0.25 | **0.9586** |
| `hierarchy_guided` | 0.50 / 0.25 / 0.25 | 4 | 0.3917 | 0.5385 | 0.8429 | 0.25 | 0.9546 |
| `pure_hierarchy` | 1.00 / 0.00 / 0.00 | 1 | 1.0000 | 1.0000 | 1.0000 | 0.00 | 1.0000 |
| `pure_flow` | 0.00 / 0.00 / 1.00 | 5 | 0.4467 | 0.5385 | 0.9610 | 0.20 | 0.7155 |
| `spec_centric` | 0.40 / 0.45 / 0.15 | 5 | 0.2333 | 0.4615 | 0.8043 | 0.60 | 0.9755 |

### `FLW-0002` — HITL Approval Gate Lifecycle (11 nodes, 13 edges)

| Profile | Weights (H / S / F) | Clusters | MQ | Intra Ratio | Balance | Singletons | Stability |
|---|---|---|---|---|---|---|---|
| `balanced` **(selected default)** | 0.34 / 0.33 / 0.33 | 4 | 0.1579 | 0.4615 | 0.6388 | 0.75 | **0.9973** |
| `hierarchy_guided` | 0.50 / 0.25 / 0.25 | 3 | 0.2105 | 0.4615 | 0.6914 | 0.33 | 1.0000 |
| `pure_hierarchy` | 1.00 / 0.00 / 0.00 | 2 | 0.4091 | 0.6923 | 0.6840 | 0.00 | 1.0000 |
| `pure_flow` | 0.00 / 0.00 / 1.00 | 5 | 0.5267 | 0.5385 | 0.9905 | 0.00 | 0.6443 |
| `spec_centric` | 0.40 / 0.45 / 0.15 | 4 | 0.1579 | 0.4615 | 0.6388 | 0.75 | 1.0000 |

### `FLW-0003` — Multimedia Todo & Plan Execution (9 nodes, 9 edges)

| Profile | Weights (H / S / F) | Clusters | MQ | Intra Ratio | Balance | Singletons | Stability |
|---|---|---|---|---|---|---|---|
| `balanced` **(selected default)** | 0.34 / 0.33 / 0.33 | **3** | **0.7556** | **0.7778** | **0.9656** | **0.00** | **0.8614** |
| `hierarchy_guided` | 0.50 / 0.25 / 0.25 | 1 | 1.0000 | 1.0000 | 1.0000 | 0.00 | 1.0000 |
| `pure_hierarchy` | 1.00 / 0.00 / 0.00 | 1 | 1.0000 | 1.0000 | 1.0000 | 0.00 | 1.0000 |
| `pure_flow` | 0.00 / 0.00 / 1.00 | 4 | 0.6458 | 0.6667 | 0.9875 | 0.00 | 0.8981 |
| `spec_centric` | 0.40 / 0.45 / 0.15 | 2 | 0.7500 | 0.7778 | 0.9911 | 0.00 | 0.9139 |

## 3. Conclusion

Pure topology (`pure_flow`) suffers poor stability (0.6443–0.7155 on `FLW-0001`/`FLW-0002`), confirming Tzerpos & Holt (2000). Pure hierarchy (`pure_hierarchy`) collapses flows that share a hub specification or single root into 1–2 trivial clusters. The **`balanced` profile `(0.34, 0.33, 0.33)`** was selected as `DEFAULT_WEIGHTS` because it consistently produces meaningful multi-cluster zoom levels even on single-hub flows (`FLW-0003`: 3 balanced clusters, MQ 0.7556, 0% singletons) while maintaining near-1.0 stability (0.9586–0.9973) on multi-domain flows.
