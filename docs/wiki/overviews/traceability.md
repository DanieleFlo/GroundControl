---
id: overview:traceability
category: overviews
summary: End-to-end links from specifications to code bindings and formal artifacts.
---

[Back to Wiki Index](../../index.md)

# GroundControl — Traceability Report

> Generated deterministically from GroundControl IR


**Chapters**

- L32-38 ~91 tok Decision
- L40-47 ~89 tok Domain
- L49-64 ~254 tok Formal Model
- L66-70 ~31 tok Project
- L72-76 ~41 tok Constraint
- L78-96 ~3790 tok Contract
- L98-103 ~117 tok Invariant
- L105-133 ~2694 tok Spec: S006 to S043
- L135-163 ~2249 tok Spec: S044 to S069
- L165-171 ~621 tok Spec: S070 to S072
- L173-177 ~39 tok Test
- L179-207 ~635 tok Theorem: THM001 to THM025
- L209-237 ~642 tok Theorem: THM026 to THM051
- L239-267 ~680 tok Theorem: THM052 to THM076
- L269-290 ~422 tok Theorem: THM077 to THM094

## Decision

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `DEC001` Canonical JSON Storage with Rebuildable SQLite FTS5 Index | `approval_required` | - | - |
| `DEC002` No Automatic Python-to-Lean Transpiler | `approval_required` | - | - |
| `DEC003` Dedicated Frontend Asset Separation and Layered Accessibility Overrides | `mutable` | - | - |

## Domain

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `DOM001` Core Knowledge & Verification Engine | `approval_required` | - | - |
| `DOM002` Governance & Human-in-the-Loop Approvals | `approval_required` | - | - |
| `DOM003` Frontend Dashboard (NiceGUI) | `mutable` | - | - |
| `DOM004` CLI & Agent Protocol | `mutable` | - | - |

## Formal Model

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `FM001` GroundControl.Core Foundational Formal Model | `approval_required` | - | - |
| `FM002` GroundControl.Graph Formal Model | `approval_required` | - | - |
| `FM003` GroundControl.Verification Formal Model | `approval_required` | - | - |
| `FM004` GroundControl.Storage Formal Model | `approval_required` | - | - |
| `FM005` GroundControl.RetrievalWiki Formal Model | `approval_required` | - | - |
| `FM006` GroundControl.Governance Formal Model | `approval_required` | - | - |
| `FM007` GroundControl.Frontend Formal Model | `approval_required` | - | - |
| `FM008` GroundControl.Cli Formal Model | `approval_required` | - | - |
| `FM009` GroundControl.Flows Formal Model | `approval_required` | - | - |
| `FM010` GroundControl.Audits Formal Model | `approval_required` | - | - |
| `FM011` GroundControl.Uniformity Formal Model | `approval_required` | - | - |
| `FM012` GroundControl.Settings Formal Model | `mutable` | - | - |

## Project

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `PRJ001` GroundControl | `mutable` | - | - |

## Constraint

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `S001` Strict English-Only Repository Language | `approval_required` | - | THM001 |

## Contract

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `S002` Unified Verification Pipeline Always Runs Application Tests | `approval_required` | `groundcontrol.services.compiler.SpecCompiler.run` (resolved), `groundcontrol.dashboard.pages.verification.register_verification_pages` (resolved), `groundcontrol.services.compiler.SpecCompiler` (resolved) | THM002, T001, THM063 |
| `S004` Static Python AST Binding and Safe Source Preview | `approval_required` | `groundcontrol.services.binding.BindingService.resolve_binding` (resolved), `groundcontrol.dashboard.pages.bindings.register_bindings_pages` (resolved), `groundcontrol.services.binding.sha256_text` (resolved), `groundcontrol.services.binding.ast_fingerprint` (resolved), `groundcontrol.services.binding.signature_fingerprint` (resolved), `groundcontrol.services.binding.BindingService` (resolved) | THM004 |
| `S005` Frontend Notification and Before/After Diff Approval Gate | `approval_required` | `groundcontrol.services.approvals.ApprovalService.approve` (resolved), `groundcontrol.dashboard.pages.approvals.register_approvals_pages` (resolved), `groundcontrol.services.approvals.ApprovalError` (resolved), `groundcontrol.services.approvals.ApprovalService` (resolved), `groundcontrol.services.approval_review.ChangeKind` (resolved), `groundcontrol.services.approval_review.ReviewItem` (resolved), `groundcontrol.services.approval_review.ReviewEntry` (resolved), `groundcontrol.services.approval_review.ApprovalReview` (resolved), `groundcontrol.services.approval_review.is_obligation_field` (resolved), `groundcontrol.services.approval_review.field_title` (resolved), `groundcontrol.services.approval_review.summarize` (resolved), `groundcontrol.services.approval_review.review_entry` (resolved), `groundcontrol.services.approval_review.text_parts` (resolved), `groundcontrol.services.approval_review.stale_reasons` (resolved), `groundcontrol.services.approval_review.revision_prompt` (resolved), `groundcontrol.services.approval_review.revision_changes` (resolved), `groundcontrol.services.approval_review.review_request` (resolved), `groundcontrol.dashboard.components.approval_changes.render_text` (resolved), `groundcontrol.dashboard.components.approval_changes.render_entry` (resolved), `groundcontrol.dashboard.components.approval_changes.closed_section` (resolved), `groundcontrol.dashboard.components.approval_changes.render_changes` (resolved), `groundcontrol.dashboard.components.approval_detail.status_words` (resolved), `groundcontrol.dashboard.components.approval_detail.DetailActions` (resolved), `groundcontrol.dashboard.components.approval_detail.render_approval_detail` (resolved), `render_item` (resolved) | THM005, T001, THM064, THM092 |
| `S008` Machine-First Typer CLI | `mutable` | `groundcontrol.cli.commands.specs.node_update` (resolved), `groundcontrol.cli.app.cli` (resolved), `groundcontrol.cli.app.version` (resolved), `groundcontrol.cli.app.init` (resolved), `groundcontrol.cli.app.guide` (resolved), `groundcontrol.cli.app.status` (resolved), `groundcontrol.cli.app.overview` (resolved), `groundcontrol.cli.app.schema` (resolved), `groundcontrol.cli.app.get_entity` (resolved), `groundcontrol.cli.app.query` (resolved), `groundcontrol.cli.app.doctor` (resolved), `groundcontrol.cli.app.diff` (resolved), `groundcontrol.cli.app.audit` (resolved), `groundcontrol.cli.app.apply_batch_cmd` (resolved), `groundcontrol.cli.app.search` (resolved), `groundcontrol.cli.app.impact` (resolved), `groundcontrol.cli.app.context` (resolved), `groundcontrol.cli.app.bind` (resolved), `groundcontrol.cli.app.run` (resolved), `groundcontrol.cli.app.render` (resolved), `groundcontrol.cli.app.dashboard` (resolved), `groundcontrol.cli.app.main` (resolved), `groundcontrol.cli.commands.specs.node_create` (resolved), `groundcontrol.cli.commands.specs.node_delete` (resolved), `groundcontrol.cli.commands.specs.edge_add` (resolved), `groundcontrol.cli.commands.specs.edge_remove` (resolved), `groundcontrol.cli.commands.specs.edge_list` (resolved), `groundcontrol.cli.commands.specs.bindings_list` (resolved), `groundcontrol.cli.output.make_envelope` (resolved), `groundcontrol.cli.output.emit_json` (resolved), `groundcontrol.cli.runtime.CliRuntime` (resolved), `groundcontrol.cli.runtime.get_runtime` (resolved), `groundcontrol.cli.runtime.emit_ok` (resolved), `groundcontrol.cli.runtime.fail_command` (resolved), `groundcontrol.cli.runtime.read_json_input` (resolved), `groundcontrol.cli.app.bootstrap` (resolved), `groundcontrol.storage.activity.ActivityStore` (resolved), `groundcontrol.services.activity.ActivityService` (resolved), `groundcontrol.cli.runtime.read_text_input` (resolved) | THM008 |
| `S009` Documentation RAG and Hybrid Search via Google Gemini Embedding 2 | `approval_required` | `groundcontrol.retrieval.semantic.RAGService.hybrid_search` (resolved), `groundcontrol.dashboard.pages.search.register_search_page` (resolved), `groundcontrol.retrieval.semantic.EmbeddingProvider` (resolved), `groundcontrol.retrieval.semantic.l2_normalize` (resolved), `groundcontrol.retrieval.semantic.cosine_similarity` (resolved), `groundcontrol.retrieval.semantic.chunk_text` (resolved), `groundcontrol.retrieval.semantic.GoogleEmbeddingProvider` (resolved), `groundcontrol.retrieval.semantic.VectorStore` (resolved), `groundcontrol.retrieval.semantic.RAGService` (resolved) | THM009 |
| `S011` Karpathy LLM Wiki Hierarchical Documentation Architecture | `approval_required` | `groundcontrol.services.wiki.WikiService.compile_wiki` (resolved), `groundcontrol.cli.commands.wiki.wiki_compile` (resolved), `groundcontrol.cli.commands.wiki.wiki_ingest` (resolved), `groundcontrol.cli.commands.wiki.wiki_query` (resolved), `groundcontrol.cli.commands.wiki.wiki_lint` (resolved), `groundcontrol.cli.commands.wiki.wiki_index` (resolved), `groundcontrol.cli.commands.wiki.wiki_log` (resolved), `groundcontrol.dashboard.pages.docs.register_docs_page` (resolved), `groundcontrol.services.wiki.WikiService` (resolved), `groundcontrol.services.wiki.WikiService.compile_agents_md` (resolved), `groundcontrol.services.engine.GroundControlEngine.generate_docs` (resolved), `groundcontrol.cli.commands.wiki.wiki_read` (resolved), `groundcontrol.services.wiki_pages.NodePageRenderer` (resolved), `groundcontrol.services.wiki_layout.WikiLayout` (resolved), `groundcontrol.services.wiki_sections.Section` (resolved), `groundcontrol.services.wiki_sections.estimate_tokens` (resolved), `groundcontrol.services.wiki_sections.slugify` (resolved), `groundcontrol.services.wiki_sections.chapter_slug` (resolved), `groundcontrol.services.wiki_sections.shorten` (resolved), `groundcontrol.services.wiki_sections.shift_headings` (resolved), `groundcontrol.services.wiki_sections.scan_sections` (resolved), `groundcontrol.services.wiki_sections.chapters` (resolved), `groundcontrol.services.wiki_sections.introduction` (resolved), `groundcontrol.services.wiki_sections.add_chapter_list` (resolved), `groundcontrol.services.wiki_sections.own_chapter_list` (resolved), `groundcontrol.services.wiki_sections.listed_range` (resolved), `groundcontrol.services.wiki_chapters.ChapterService` (resolved), `groundcontrol.services.wiki_chapters.outdated_chapters` (resolved), `groundcontrol.services.wiki_index.page_summary` (resolved), `groundcontrol.services.wiki_index.IndexedPage` (resolved), `groundcontrol.services.wiki_index.WikiIndex` (resolved), `groundcontrol.services.wiki_reading.read_level` (resolved), `groundcontrol.services.wiki_reading.read_chapter` (resolved), `groundcontrol.services.wiki_reading.read_lines` (resolved), `groundcontrol.services.wiki_query.WikiQueryService` (resolved), `groundcontrol.services.wiki_pages.render_guide` (resolved), `groundcontrol.cli.commands.wiki.wiki_write` (resolved), `groundcontrol.cli.commands.wiki.wiki_move` (resolved), `groundcontrol.cli.commands.wiki.wiki_remove` (resolved), `groundcontrol.ir.wiki.Chapter` (resolved), `groundcontrol.ir.wiki.Guide` (resolved) | THM011, THM090 |
| `S012` EU Accessibility Compliance (EN 301 549 / WCAG 2.1 AA) and Automated Contrast Auditing | `approval_required` | `groundcontrol.dashboard.accessibility.audit_dashboard_contrast` (resolved), `groundcontrol.dashboard.accessibility.RGBA` (resolved), `groundcontrol.dashboard.accessibility.ContrastCheck` (resolved), `groundcontrol.dashboard.accessibility.oklch_to_rgba` (resolved), `groundcontrol.dashboard.accessibility.rgba_to_oklab` (resolved), `groundcontrol.dashboard.accessibility.oklab_to_rgba` (resolved), `groundcontrol.dashboard.accessibility.composite_over` (resolved), `groundcontrol.dashboard.accessibility.relative_luminance` (resolved), `groundcontrol.dashboard.accessibility.contrast_ratio` (resolved), `groundcontrol.dashboard.accessibility.parse_css_color` (resolved), `groundcontrol.dashboard.accessibility.parse_css_theme_tokens` (resolved), `groundcontrol.dashboard.accessibility.audit_dashboard_source_classes` (resolved), `src/groundcontrol/dashboard/assets/css/base.css` (resolved), `src/groundcontrol/dashboard/assets/css/components.css` (resolved), `src/groundcontrol/dashboard/assets/css/layout.css` (resolved), `src/groundcontrol/dashboard/assets/css/tokens.css` (resolved) | THM012, T001 |
| `S013` Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates | `approval_required` | `groundcontrol.services.workflows.WorkflowService.transition` (resolved), `groundcontrol.cli.commands.workflow.instructions_list` (resolved), `groundcontrol.cli.commands.workflow.instructions_create` (resolved), `groundcontrol.cli.commands.workflow.instructions_query` (resolved), `groundcontrol.cli.commands.workflow.workflow_list` (resolved), `groundcontrol.dashboard.pages.workflows.register_workflows_pages` (resolved), `groundcontrol.services.workflows.default_workflows` (resolved), `groundcontrol.services.workflows.WorkflowService` (resolved), `groundcontrol.cli.commands.workflow.workflow_show` (resolved) | THM013, T001 |
| `S014` Lean 4 Formalization Alignment and Separate Guarantee Matrix | `approval_required` | `groundcontrol.services.compiler.SpecCompiler._check_lean` (resolved), `groundcontrol.dashboard.pages.lean.register_lean_pages` (resolved) | THM014, T001 |
| `S020` Coverage Reporting, Fast Static Inspection, and Lean Formal Artifact CLI | `mutable` | `groundcontrol.cli.app.coverage` (resolved), `groundcontrol.cli.app.inspect` (resolved), `groundcontrol.cli.commands.approvals.approvals_request_changes` (resolved), `groundcontrol.cli.commands.specs.bindings_get` (resolved), `groundcontrol.cli.commands.specs.formal_list` (resolved), `groundcontrol.cli.commands.specs.formal_get` (resolved), `groundcontrol.cli.commands.workflow.instructions_update` (resolved), `groundcontrol.cli.app.tree` (resolved), `groundcontrol.cli.commands.specs.formal_create` (resolved), `groundcontrol.services.complexity.measure_files` (resolved) | THM020, THM032 |
| `S021` Persistent Frontend User Preferences Across Sessions | `approval_required` | `groundcontrol.ir.models.UiPreferences` (resolved), `groundcontrol.services.engine.GroundControlEngine.update_ui_preferences` (resolved) | THM021, T001 |
| `S022` Agent Friction Notes and Frontend Improvement Notifications | `approval_required` | `groundcontrol.cli.app.suggest` (resolved), `groundcontrol.services.approvals.ApprovalService.submit_suggestion` (resolved) | THM022 |
| `S027` Standardized SDD Specification Schema & CLI Enforcement | `approval_required` | `groundcontrol.ir.spec_schema.EarsPattern` (resolved), `groundcontrol.ir.spec_schema.SpecRequirement` (resolved), `groundcontrol.ir.spec_schema.SpecScenario` (resolved), `groundcontrol.ir.spec_schema.SpecPayload` (resolved), `groundcontrol.ir.spec_schema.ContractPayload` (resolved), `groundcontrol.ir.spec_schema.InvariantPayload` (resolved), `groundcontrol.ir.spec_schema.ConstraintPayload` (resolved), `groundcontrol.ir.spec_schema.DecisionPayload` (resolved), `groundcontrol.ir.spec_schema.validate_node_payload` (resolved), `groundcontrol.ir.spec_schema.audit_node_payload` (resolved), `groundcontrol.ir.spec_schema.parse_cli_requirement` (resolved), `groundcontrol.ir.spec_schema.parse_cli_scenario` (resolved), `groundcontrol.ir.spec_schema.get_spec_schema_info` (resolved) | THM027, T001 |
| `S028` Single-Command Non-Destructive Project Init, Bundled Agent Skills, and AGENTS.md Skill Discovery | `mutable` | `groundcontrol.cli.commands.skills.skills_list` (resolved), `groundcontrol.cli.commands.skills.skills_sync` (resolved), `groundcontrol.services.skills.SkillTarget` (resolved), `groundcontrol.services.skills.ConflictMode` (resolved), `groundcontrol.services.skills.make_conflict_warning` (resolved), `groundcontrol.services.skills.parse_skill_frontmatter` (resolved), `groundcontrol.services.skills.SkillService` (resolved), `groundcontrol.services.skills.split_skill` (resolved), `groundcontrol.services.project_init.ProjectInitializer` (resolved) | THM028 |
| `S054` Project Flows: Multi-Scale Diagrams, Live Sync Drift, Versioning, and HITL Governance | `mutable` | `groundcontrol.cli.commands.flow.flow_list` (resolved), `groundcontrol.cli.commands.flow.flow_show` (resolved), `groundcontrol.cli.commands.flow.flow_create` (resolved), `groundcontrol.cli.commands.flow.flow_sync` (resolved), `groundcontrol.cli.commands.flow.flow_propose` (resolved), `groundcontrol.cli.commands.flow.flow_delete` (resolved), `groundcontrol.cli.commands.flow.flow_benchmark` (resolved), `groundcontrol.dashboard.pages.flows.register_flows_pages` (resolved), `groundcontrol.dashboard.pages.overview_flows.render_flows_overview` (resolved), `groundcontrol.ir.flows.FlowNodeKind` (resolved), `groundcontrol.ir.flows.FlowEdgeKind` (resolved), `groundcontrol.ir.flows.FlowDiffStatus` (resolved), `groundcontrol.ir.flows.FlowSyncStatus` (resolved), `groundcontrol.ir.flows.FlowNode` (resolved), `groundcontrol.ir.flows.FlowEdge` (resolved), `groundcontrol.ir.flows.FlowSpecFingerprint` (resolved), `groundcontrol.ir.flows.FlowSyncBaseline` (resolved), `groundcontrol.ir.flows.FlowVersion` (resolved), `groundcontrol.ir.flows.ProjectFlowRecord` (resolved), `groundcontrol.ir.flows.get_flow_schema_info` (resolved), `groundcontrol.services.flow_clustering.ClusteringWeights` (resolved), `groundcontrol.services.flow_clustering.build_affinity_graph` (resolved), `groundcontrol.services.flow_clustering.leiden_cpm_partition` (resolved), `groundcontrol.services.flow_clustering.build_cluster_hierarchy` (resolved), `groundcontrol.services.flow_clustering.compute_clustering_metrics` (resolved), `groundcontrol.services.flow_clustering.benchmark_weight_profiles` (resolved), `groundcontrol.services.flow_clustering.render_flow_preview_svg` (resolved), `groundcontrol.services.flows.ProjectFlowService` (resolved), `src/groundcontrol/dashboard/assets/css/flows.css` (resolved), `src/groundcontrol/dashboard/assets/js/flows.js` (resolved), `groundcontrol.services.flow_comparison.build_flow_comparison` (resolved), `groundcontrol.services.flow_clustering.estimate_node_size` (resolved), `groundcontrol.ir.flows.FlowPresence` (resolved) | THM059, THM060, THM061, THM062, THM065, THM066, THM070 |

## Invariant

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `S003` Acyclic Specification Hierarchy and Conservative Policy Inheritance | `approval_required` | `groundcontrol.services.graph.GraphService.resolve_effective_policy` (resolved), `groundcontrol.services.graph.GraphService` (resolved) | THM003, T001 |
| `S023` Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts | `approval_required` | - | THM023, T001 |

## Spec: S006 to S043

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `S006` Generalized Multi-Category Human-in-the-Loop Approvals | `approval_required` | `groundcontrol.cli.commands.approvals.approvals_list` (resolved), `groundcontrol.cli.commands.approvals.approvals_get` (resolved), `groundcontrol.cli.commands.approvals.approvals_approve` (resolved), `groundcontrol.cli.commands.approvals.approvals_reject` (resolved), `groundcontrol.cli.commands.approvals.approvals_wait` (resolved), `groundcontrol.cli.commands.approvals.runs_list` (resolved), `groundcontrol.cli.commands.approvals.runs_get` (resolved), `groundcontrol.cli.commands.approvals.index_status` (resolved), `groundcontrol.cli.commands.approvals.index_rebuild` (resolved), `groundcontrol.cli.runtime.approval_links` (resolved) | THM006, T001 |
| `S007` Optional NiceGUI Frontend Dashboard | `mutable` | `groundcontrol.dashboard.app.register_all_pages` (resolved), `groundcontrol.dashboard.app.run_dashboard` (resolved), `groundcontrol.dashboard.layout.status_badge` (resolved), `groundcontrol.dashboard.layout.app_shell` (resolved), `groundcontrol.dashboard.pages.overview.register_overview_page` (resolved), `groundcontrol.dashboard.pages.specifications.register_specifications_pages` (resolved), `groundcontrol.dashboard.state.DashboardContext` (resolved), `groundcontrol.dashboard.state.configure_context` (resolved), `groundcontrol.dashboard.state.get_context` (resolved), `groundcontrol.dashboard.layout.render_pagination_bar` (resolved), `groundcontrol.dashboard.layout.loading_page` (resolved), `groundcontrol.dashboard.pages.settings.register_settings_page` (resolved), `groundcontrol.dashboard.pages.complexity.register_complexity_page` (resolved), `groundcontrol.dashboard.pages.overview_history.render_verification_history` (resolved), `groundcontrol.services.complexity.complexity_report` (resolved), `groundcontrol.services.workflows.WorkflowService._retained_task_page` (resolved), `groundcontrol.dashboard.pages.overview_todos.render_todo_feed` (resolved), `src/groundcontrol/dashboard/assets/js/shortcuts.js` (resolved), `groundcontrol.dashboard.layout.ShownParts` (resolved), `groundcontrol.dashboard.layout.list_item` (resolved), `groundcontrol.dashboard.layout.local_time` (resolved), `src/groundcontrol/dashboard/assets/css/approvals.css` (resolved) | THM007, THM033, THM056, THM057 |
| `S010` Modern Baseline CSS Design System for Frontend | `mutable` | `groundcontrol.dashboard.styles.get_dashboard_css` (resolved), `groundcontrol.dashboard.assets.loader.load_stylesheet` (resolved), `groundcontrol.dashboard.assets.loader.load_dashboard_styles` (resolved), `groundcontrol.dashboard.assets.loader.load_script` (resolved), `groundcontrol.dashboard.assets.loader.load_dashboard_head_html` (resolved), `groundcontrol.dashboard.styles.get_dashboard_head` (resolved) | THM010 |
| `S015` Service Layer Architecture, Encapsulation, and Zero-Leak Boundaries | `approval_required` | `groundcontrol.services.engine.GroundControlEngine._wire_approval_handlers` (resolved), `groundcontrol.services.engine.GroundControlEngine` (resolved), `groundcontrol.services.formal_artifacts.FormalArtifactService` (resolved) | THM015 |
| `S016` End-to-End Verification, 100% Coverage, and Clean Resource Hygiene | `mutable` | `groundcontrol.storage.index.SearchIndex._session` (resolved) | THM016 |
| `S017` Canonical Intermediate Representation (IR) Models and Deterministic Serialization | `approval_required` | `groundcontrol.ir.models.utc_now` (resolved), `groundcontrol.ir.models.NodeKind` (resolved), `groundcontrol.ir.models.NodeStatus` (resolved), `groundcontrol.ir.models.PolicyMode` (resolved), `groundcontrol.ir.models.EdgeType` (resolved), `groundcontrol.ir.models.CheckStatus` (resolved), `groundcontrol.ir.models.BindingStatus` (resolved), `groundcontrol.ir.models.InstructionPriority` (resolved), `groundcontrol.ir.models.ApprovalCategory` (resolved), `groundcontrol.ir.models.ApprovalStatus` (resolved), `groundcontrol.ir.models.PolicyConfig` (resolved), `groundcontrol.ir.models.EffectivePolicy` (resolved), `groundcontrol.ir.models.NodeHistoryEntry` (resolved), `groundcontrol.ir.models.SpecNode` (resolved), `groundcontrol.ir.models.SpecEdge` (resolved), `groundcontrol.ir.models.BindingRecord` (resolved), `groundcontrol.ir.models.InstructionRecord` (resolved), `groundcontrol.ir.models.WorkflowTransition` (resolved), `groundcontrol.ir.models.WorkflowStage` (resolved), `groundcontrol.ir.models.WorkflowDefinition` (resolved), `groundcontrol.ir.models.TaskTransitionEvent` (resolved), `groundcontrol.ir.models.TaskRecord` (resolved), `groundcontrol.ir.models.ApprovalSource` (resolved), `groundcontrol.ir.models.ApprovalTrigger` (resolved), `groundcontrol.ir.models.ApprovalAction` (resolved), `groundcontrol.ir.models.ApprovalDiffEntry` (resolved), `groundcontrol.ir.models.ApprovalDiff` (resolved), `groundcontrol.ir.models.ApprovalImpact` (resolved), `groundcontrol.ir.models.ApprovalResolution` (resolved), `groundcontrol.ir.models.ApprovalRequest` (resolved), `groundcontrol.ir.models.NotificationEvent` (resolved), `groundcontrol.ir.models.Diagnostic` (resolved), `groundcontrol.ir.models.RunRecord` (resolved), `groundcontrol.ir.models.LockEntry` (resolved), `groundcontrol.ir.models.Lockfile` (resolved), `groundcontrol.ir.models.TestingConfig` (resolved), `groundcontrol.ir.models.EmbeddingConfig` (resolved), `groundcontrol.ir.models.ProjectConfig` (resolved), `groundcontrol.storage.canonical.canonical_dumps` (resolved), `groundcontrol.storage.canonical.semantic_hash` (resolved) | THM017 |
| `S018` Repository Persistence, Deterministic Snapshots, and SQLite FTS5 Search Index | `approval_required` | `groundcontrol.storage.index.SearchIndex` (resolved), `groundcontrol.storage.repository.SpecRepository` (resolved), `groundcontrol.storage.chapters.ChapterRow` (resolved), `groundcontrol.storage.chapters.ChapterSearchIndex` (resolved), `groundcontrol.storage.index.extract_query_terms` (resolved) | THM018 |
| `S019` Deterministic Documentation Renderer, Specification CRUD, and Instruction Engine | `approval_required` | `groundcontrol.dashboard.pages.instructions.register_instructions_page` (resolved), `groundcontrol.services.instructions.InstructionService` (resolved), `groundcontrol.services.renderer.RenderingService` (resolved), `groundcontrol.services.specifications.SpecificationService` (resolved), `src/groundcontrol/services/templates/report.html` (resolved) | THM019 |
| `S024` Disambiguate workflow task ID prefix (TSK-) from test node ID prefix (T) | `approval_required` | `groundcontrol.storage.repository.SpecRepository` (resolved) | THM024 |
| `S025` Add spec workflow tasks subcommand to list active and historical tasks | `approval_required` | `groundcontrol.services.workflows.WorkflowService.list_tasks` (resolved) | THM025 |
| `S026` File, Symbol, and Inline Code Exclusion Rules & Dedicated Management Page | `approval_required` | `groundcontrol.services.exclusions.parse_inline_directives` (resolved), `groundcontrol.cli.commands.exclusions.ignore_list` (resolved), `groundcontrol.cli.commands.exclusions.ignore_preview` (resolved), `groundcontrol.cli.commands.exclusions.ignore_add` (resolved), `groundcontrol.cli.commands.exclusions.ignore_toggle` (resolved), `groundcontrol.cli.commands.exclusions.ignore_remove` (resolved), `groundcontrol.ir.models.ExclusionKind` (resolved), `groundcontrol.ir.models.ExclusionScope` (resolved), `groundcontrol.ir.models.ExclusionRule` (resolved), `groundcontrol.services.exclusions.ExclusionService` (resolved), `groundcontrol.dashboard.pages.exclusions.register_exclusions_page` (resolved) | THM026, T001 |
| `S029` Add --lean-theorem to spec formal create and add spec bindings remove | `approval_required` | `groundcontrol.cli.commands.specs.bindings_remove` (resolved) | THM029 |
| `S030` Track verification inputs separately from the semantic snapshot | `approval_required` | `groundcontrol.storage.repository.SpecRepository.verification_digest` (resolved) | THM030 |
| `S031` Require evidence for conformance results | `approval_required` | `groundcontrol.services.evidence.conformance_evidence` (resolved) | THM031 |
| `S032` Route-specific dashboard loading skeletons | `mutable` | `groundcontrol.dashboard.skeleton.render_skeleton` (resolved), `groundcontrol.dashboard.layout._loading_navigation` (resolved) | THM033 |
| `S033` Keep dashboard connections responsive during slow overview reads | `approval_required` | `groundcontrol.services.graph.GraphService.effective_policies` (resolved), `groundcontrol.services.engine.GroundControlEngine.overview` (resolved) | THM003 |
| `S034` Capture requirement changes after the specification stage | `approval_required` | `groundcontrol.services.workflows.WorkflowService.requirement_change` (resolved) | THM034 |
| `S035` Separate proposed tasks from active work | `approval_required` | `groundcontrol.services.workflows.WorkflowService.set_proposed` (resolved) | THM035 |
| `S036` Make static inspection resilient to Windows file contention | `approval_required` | `groundcontrol.services.compiler.SpecCompiler._check_bindings_and_coverage` (resolved), `groundcontrol.storage.repository.SpecRepository._atomic_write_text` (resolved) | THM036 |
| `S037` Make snapshot verification portable across Git line endings | `approval_required` | `groundcontrol.storage.repository.SpecRepository._portable_text` (resolved) | THM037 |
| `S038` Detect lost requirements during specification migrations | `approval_required` | `groundcontrol.services.specifications.SpecificationService._review_requirements` (resolved) | THM038 |
| `S040` Keep the last complete wiki when page generation is interrupted | `approval_required` | `groundcontrol.services.wiki.WikiService._publish_pages` (resolved) | THM040 |
| `S041` Robust pytest command detection for JUnit conformance evidence | `approval_required` | `groundcontrol.services.compiler.is_pytest_command` (resolved) | THM041 |
| `S042` Safe existing-repository adoption with configurable docs_dir, formal_dir, and AGENTS.md protection | `mutable` | `groundcontrol.cli.app.init` (resolved), `groundcontrol.storage.repository.SpecRepository.list_markdown_docs` (resolved) | THM042 |
| `S043` Multi-language symbol binding registry supporting C, C++, CUDA, and Metal sources | `approval_required` | `groundcontrol.services.symbol_resolvers.SymbolResolver` (resolved), `groundcontrol.services.symbol_resolvers.CFamilySymbolResolver` (resolved), `groundcontrol.services.symbol_resolvers.build_symbol_resolver_registry` (resolved), `groundcontrol.services.symbol_resolvers.preview_language_for_path` (resolved), `groundcontrol.services.symbol_resolvers.WebAssetSymbolResolver` (resolved) | THM043, THM063 |

## Spec: S044 to S069

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `S044` Multimedia Todos, plan publication and agent retrieval | `mutable` | `groundcontrol.cli.commands.todo.create` (resolved), `groundcontrol.cli.commands.todo.list_todos` (resolved), `groundcontrol.cli.commands.todo.search` (resolved), `groundcontrol.cli.commands.todo.show` (resolved), `groundcontrol.cli.commands.todo.write` (resolved), `groundcontrol.cli.commands.todo.attach` (resolved), `groundcontrol.cli.commands.todo.transition` (resolved), `groundcontrol.dashboard.pages.todos.register_todo_pages` (resolved), `groundcontrol.ir.todos.Evidence` (resolved), `groundcontrol.ir.todos.TodoPlan` (resolved), `groundcontrol.ir.todos.TodoBlock` (resolved), `groundcontrol.ir.todos.TodoRecord` (resolved), `groundcontrol.retrieval.todos.find_todos` (resolved), `groundcontrol.services.todo_media.resolve_asset` (resolved), `groundcontrol.services.todo_media.store_upload` (resolved), `groundcontrol.services.todo_preview.previews` (resolved), `groundcontrol.services.todos.TodoService` (resolved), `groundcontrol.storage.todos.TodoStore` (resolved), `TodoService.link_options` (resolved), `TodoService.agent_view` (resolved), `groundcontrol.cli.commands.todo.plan_tasks` (resolved), `groundcontrol.cli.commands.todo.set_task_status` (resolved), `groundcontrol.cli.commands.todo.set_subtask_done` (resolved), `groundcontrol.ir.todos.PlanSubtask` (resolved), `groundcontrol.ir.todos.PlanTask` (resolved), `groundcontrol.ir.todos.migrate_legacy_plan` (resolved), `groundcontrol.services.todos.task_progress` (resolved), `groundcontrol.services.todos.plan_progress` (resolved), `groundcontrol.cli.commands.todo.plan_next` (resolved), `groundcontrol.services.todos.derive_todo_state` (resolved), `groundcontrol.services.todos.TodoService.overview_feed` (resolved), `groundcontrol.services.engine.GroundControlEngine.todo_feed` (resolved), `groundcontrol.dashboard.components.progress_ring.render_progress_ring` (resolved), `src/groundcontrol/dashboard/assets/css/todos.css` (resolved), `src/groundcontrol/dashboard/assets/js/todos.js` (resolved), `src/groundcontrol/dashboard/assets/js/todo_canvas.js` (resolved), `src/groundcontrol/dashboard/assets/js/todo_editor.js` (resolved), `src/groundcontrol/dashboard/assets/js/todo_markdown.js` (resolved), `src/groundcontrol/dashboard/assets/js/icon_button.js` (resolved), `TodoService.inbox` (resolved), `TodoService.set_priority` (resolved) | THM044, THM045, THM046, THM047, THM057, THM058, THM063, THM064, THM069, THM071, THM072 |
| `S045` Make CLI JSON reliably UTF-8 on Windows | `approval_required` | `groundcontrol.cli.output.emit_json` (resolved) | THM048 |
| `S046` Make transient wiki compilation failures easier to diagnose | `approval_required` | `groundcontrol.services.wiki.WikiService.record_compile_failure` (resolved), `groundcontrol.services.wiki.WikiService.compile_wiki` (resolved) | THM049 |
| `S047` Support red-phase checks for frontend-only edits | `approval_required` | `groundcontrol.ir.models.BrowserRedEvidence` (resolved), `groundcontrol.services.workflows.WorkflowService.transition` (resolved) | THM050 |
| `S048` Use named fields for shared dashboard navigation | `approval_required` | `groundcontrol.dashboard.layout.loading_page` (resolved), `groundcontrol.dashboard.layout.app_shell` (resolved) | THM051 |
| `S049` Keep mobile content accessible when opening the dashboard | `approval_required` | `groundcontrol.dashboard.layout.app_shell` (resolved), `groundcontrol.dashboard.layout._loading_navigation` (resolved) | THM052 |
| `S050` Document a Windows fallback for verification without uv cache writes | `approval_required` | `groundcontrol.services.skills.SkillService.list_bundled_skills` (resolved) | THM053 |
| `S051` Consistent frontend interactions and visual semantics | `mutable` | `groundcontrol.dashboard.layout.preview_heading` (resolved), `groundcontrol.dashboard.layout.workflow_state_badge` (resolved) | THM054 |
| `S052` Avoid drawer JavaScript timeout during rapid route navigation | `approval_required` | `groundcontrol.dashboard.layout._responsive_drawer` (resolved) | THM055 |
| `S053` Fix empty approval diff when using spec node update --replace-payload | `approval_required` | `node_update` (resolved) | THM027 |
| `S055` Disable Click windows_expand_args in spec CLI entrypoint | `approval_required` | `groundcontrol.cli.app.main` (resolved) | THM008 |
| `S056` Return exit code 4 from failed spec run | `mutable` | `groundcontrol.cli.app.run` (resolved) | THM008 |
| `S057` Route console scripts through main() so S055 takes effect | `approval_required` | `groundcontrol.cli.app.main` (resolved) | THM008 |
| `S058` Mix soft color tokens in a hue-safe color space | `approval_required` | `groundcontrol.dashboard.accessibility.parse_css_color` (resolved) | THM067 |
| `S059` Return exit code 3 from spec node update when approval is pending | `approval_required` | `groundcontrol.cli.commands.specs.node_update` (resolved) | THM068 |
| `S060` Reject unknown top-level keys in spec node update patches | `approval_required` | `SpecificationService.update_node` (resolved) | THM073 |
| `S061` Audit reminders by time and weighted changes | `mutable` | `groundcontrol.cli.commands.reminder.list_reminders` (resolved), `groundcontrol.cli.commands.reminder.show` (resolved), `groundcontrol.cli.commands.reminder.create` (resolved), `groundcontrol.cli.commands.reminder.edit` (resolved), `groundcontrol.cli.commands.reminder.postpone` (resolved), `groundcontrol.cli.commands.reminder.reset` (resolved), `groundcontrol.cli.commands.reminder.delete` (resolved), `groundcontrol.dashboard.pages.audits.register_audits_pages` (resolved), `groundcontrol.ir.audits.AuditSettings` (resolved), `groundcontrol.ir.audits.AuditActivity` (resolved), `groundcontrol.ir.audits.AuditReminder` (resolved), `groundcontrol.ir.audits.ChangeItem` (resolved), `groundcontrol.ir.audits.ChangeEntry` (resolved), `groundcontrol.ir.audits.ChangeBaseline` (resolved), `groundcontrol.services.audits.parse_moment` (resolved), `groundcontrol.services.audits.AuditReminderService` (resolved), `groundcontrol.services.change_points.file_points` (resolved), `groundcontrol.services.change_points.spec_points` (resolved), `groundcontrol.services.change_points.score_changes` (resolved), `groundcontrol.services.change_points.fingerprint_sources` (resolved), `groundcontrol.storage.audits.AuditStore` (resolved), `groundcontrol.storage.local.LocalDatabase` (resolved), `src/groundcontrol/dashboard/assets/css/audits.css` (resolved) | THM074, THM075, THM076, THM077 |
| `S062` Browser regression script for explorers fails on the committed version | `approval_required` | - | THM084 |
| `S063` Skill library management from the dashboard | `mutable` | `groundcontrol.services.skill_library.is_windows_device` (resolved), `groundcontrol.services.skill_library.name_problem` (resolved), `groundcontrol.services.skill_library.description_problem` (resolved), `groundcontrol.services.skill_library.instructions_problem` (resolved), `groundcontrol.services.skill_library.skill_problems` (resolved), `groundcontrol.services.skill_library.compose_skill` (resolved), `groundcontrol.services.skill_library.SkillLibraryService` (resolved), `groundcontrol.services.skill_import.SkillPackage` (resolved), `groundcontrol.services.skill_import.read_skill_upload` (resolved), `groundcontrol.dashboard.pages.skills.register_skills_pages` (resolved), `src/groundcontrol/dashboard/assets/css/skills.css` (resolved) | THM078, THM079 |
| `S064` One catalog, style and behavior for dashboard actions | `mutable` | `ActionRole` (resolved), `ActionKind` (resolved), `Action` (resolved), `action_button` (resolved), `src/groundcontrol/dashboard/assets/css/actions.css` (resolved), `src/groundcontrol/dashboard/assets/js/action_button.js` (resolved) | FM011, THM080, THM081, THM082 |
| `S065` One outcome table for the CLI and the dashboard | `approval_required` | `Outcome` (resolved) | FM011, THM083 |
| `S066` Create nothing when spec formal create fails on a link | `approval_required` | `SpecificationService.create_node` (resolved) | THM085 |
| `S067` Complexity explorer with folder statistics and an editable limit | `mutable` | `groundcontrol.services.complexity.complexity_report` (resolved), `groundcontrol.services.complexity.files_above` (resolved), `groundcontrol.services.complexity.limit_problem` (resolved), `groundcontrol.services.complexity.set_complexity_limit` (resolved), `groundcontrol.dashboard.pages.complexity.register_complexity_page` (resolved), `src/groundcontrol/dashboard/assets/css/complexity.css` (resolved) | THM086, THM087 |
| `S068` Report custom Lean axioms and ignore sorry in comments | `approval_required` | `lean_code` (resolved), `scan_lean_files` (resolved) | THM089 |
| `S069` Gate the removal of a parent_of edge below a protected specification | `approval_required` | `SpecificationService.remove_edge` (resolved) | THM088 |

## Spec: S070 to S072

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `S070` Distinguish complexity and traceability diagnostics | `approval_required` | `groundcontrol.services.complexity.measure_files` (resolved), `groundcontrol.services.compiler.SpecCompiler._check_todo_traceability` (resolved) | THM091 |
| `S071` Feature workflow tells agents to run a removed command | `approval_required` | - | THM050 |
| `S072` Settings area with its own menu and one page per area | `mutable` | `register_settings_page` (resolved), `groundcontrol.config.locales.settings.SettingKind` (resolved), `groundcontrol.config.locales.settings.ProjectSetting` (resolved), `groundcontrol.config.locales.settings.SettingsSection` (resolved), `groundcontrol.config.locales.settings.SettingsPage` (resolved), `groundcontrol.dashboard.components.setting_rows.page_heading` (resolved), `groundcontrol.dashboard.components.setting_rows.settings_card` (resolved), `groundcontrol.dashboard.components.setting_rows.setting_text` (resolved), `groundcontrol.dashboard.components.setting_rows.link_icon` (resolved), `groundcontrol.dashboard.components.setting_rows.store_preference` (resolved), `groundcontrol.dashboard.components.setting_rows.follow_preferences` (resolved), `groundcontrol.dashboard.pages.settings_personal.render_appearance` (resolved), `groundcontrol.dashboard.pages.settings_personal.render_views` (resolved), `groundcontrol.dashboard.pages.settings_project.ProjectSettings` (resolved), `groundcontrol.dashboard.pages.settings_prompts.render_prompts` (resolved), `groundcontrol.services.preferences.prompt_problem` (resolved), `groundcontrol.services.preferences.prompt_warnings` (resolved), `groundcontrol.services.preferences.fill_prompt` (resolved), `groundcontrol.services.project_settings.SettingError` (resolved), `groundcontrol.services.project_settings.StaleSettingError` (resolved), `groundcontrol.services.project_settings.WeakerSettingError` (resolved), `groundcontrol.services.project_settings.SettingChange` (resolved), `groundcontrol.services.project_settings.setting_value` (resolved), `groundcontrol.services.project_settings.setting_words` (resolved), `groundcontrol.services.project_settings.setting_entry` (resolved), `groundcontrol.services.project_settings.parse_setting` (resolved), `groundcontrol.services.project_settings.change_project_settings` (resolved), `src/groundcontrol/dashboard/assets/css/settings.css` (resolved) | FM012, THM093, THM094 |

## Test

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `T001` Python-to-Lean 4 Differential Conformance Test Suite | `mutable` | - | - |

## Theorem: THM001 to THM025

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `THM001` English-Only All-Surfaces Theorem | `approval_required` | - | - |
| `THM002` Unified Verification Always-Run Tests & Snapshot Stability Theorem | `approval_required` | - | - |
| `THM003` Conservative Policy Inheritance & Acyclic Hierarchy Theorem | `approval_required` | - | - |
| `THM004` Static AST Binding Unique Symbol & Root Containment Theorem | `approval_required` | - | - |
| `THM005` Protected Specification HITL Gate & Revision Conflict Theorem | `approval_required` | - | - |
| `THM006` Multi-Category Uniform HITL Freshness Gate Theorem | `approval_required` | - | - |
| `THM007` Read-Only Dashboard Mutation Guard Theorem | `approval_required` | - | - |
| `THM008` Machine-First CLI Envelope & Exit Code Soundness Theorem | `approval_required` | - | - |
| `THM009` Hybrid RRF Monotonicity & Lexical Fallback Theorem | `approval_required` | - | - |
| `THM010` Baseline CSS Cascade Layers & Dark Token Redeclaration Theorem | `approval_required` | - | - |
| `THM011` Three-Layer LLM Wiki Immutability & Lint Soundness Theorem | `approval_required` | - | - |
| `THM012` EU EN 301 549 / WCAG 2.1 AA Dual-Theme Contrast Theorem | `approval_required` | - | - |
| `THM013` Non-Bypassable Workflow State Machine Gates Theorem | `approval_required` | - | - |
| `THM014` Separate Model Proof vs Code Conformance Guarantee Matrix Theorem | `approval_required` | - | - |
| `THM015` Service Layer Boundary & Zero-Leak Adapter Theorem | `approval_required` | - | - |
| `THM016` 100% Coverage & Zero-Warning Quality Gate Theorem | `approval_required` | - | - |
| `THM017` Canonical IR Deterministic Serialization Theorem | `approval_required` | - | - |
| `THM018` Timestamp-Invariant Deterministic Snapshot Theorem | `approval_required` | - | - |
| `THM019` Monotonic Revision History & Deterministic Rendering Theorem | `approval_required` | - | - |
| `THM020` Static Inspect Lock Preservation & Separate Coverage Dimensions Theorem | `approval_required` | - | - |
| `THM021` Persistent UI Preferences Snapshot Invariance Theorem | `approval_required` | - | - |
| `THM022` Agent Suggestion Guaranteed Frontend Delivery Theorem | `approval_required` | - | - |
| `THM023` Trunk-Branch-Leaf Dual Specification & Lean Grounding Theorem | `approval_required` | - | - |
| `THM024` Task Prefix Disjoint From Test Prefix Theorem | `approval_required` | - | - |
| `THM025` Workflow Tasks Listing Read-Only Theorem | `approval_required` | - | - |

## Theorem: THM026 to THM051

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `THM026` Transparent Code Exclusions & Protected .spec/ Boundary Theorem | `approval_required` | - | - |
| `THM027` Standardized SDD Specification Schema Soundness Theorem | `approval_required` | - | - |
| `THM028` Non-Destructive Single-Command Init and Agent Skill Conflict Safety Theorem | `approval_required` | - | - |
| `THM029` Lean Theorem Validation and Governed Binding Removal Soundness Theorem | `approval_required` | - | - |
| `THM030` Changed verification inputs invalidate a stable snapshot | `approval_required` | - | - |
| `THM031` Missing, skipped or failed evidence prevents conformance | `approval_required` | - | - |
| `THM032` Increasing file metrics preserves a refactoring requirement | `approval_required` | - | - |
| `THM033` Only pending loads past the delay show a skeleton | `approval_required` | - | - |
| `THM034` Requirement checkpoints preserve existing workflow gates | `approval_required` | - | - |
| `THM035` Proposals require activation and ordinary gates | `approval_required` | - | - |
| `THM036` Unchanged binding evidence requires no write | `approval_required` | - | - |
| `THM037` CRLF and LF produce identical normalized input at each line break | `approval_required` | - | - |
| `THM038` Changed requirements require a rationale and human approval | `approval_required` | - | - |
| `THM040` Failed publication retains the previous wiki | `approval_required` | - | - |
| `THM041` Pytest command detection and non-duplicating JUnit attachment soundness | `approval_required` | - | - |
| `THM042` Protected AGENTS.md preservation under manage_agents_md | `approval_required` | - | - |
| `THM043` Multi-language binding lock invalidation and opt-in coverage soundness | `approval_required` | - | - |
| `THM044` Only planned, failed, and completed Todos have a published plan | `approval_required` | - | - |
| `THM045` Deletion preserves stale and completed Todos | `approval_required` | - | - |
| `THM046` Agent evidence is independent of stroke samples | `approval_required` | - | - |
| `THM047` Marquee selection is independent of drag direction | `approval_required` | - | - |
| `THM048` UTF-8 JSON wire round trip | `approval_required` | - | - |
| `THM049` Successful wiki retry preserves failure evidence | `approval_required` | - | - |
| `THM050` Browser red evidence requires a failed frontend scenario | `approval_required` | - | - |
| `THM051` Named route shell survives both load outcomes | `approval_required` | - | - |

## Theorem: THM052 to THM076

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `THM052` Narrow viewport initially exposes an accessible menu | `approval_required` | - | - |
| `THM053` Verification fallback avoids an unwritable cache | `approval_required` | - | - |
| `THM054` Semantic workflow tones distinguish every task state | `approval_required` | - | - |
| `THM055` Responsive drawer avoids asynchronous initial state request | `approval_required` | - | - |
| `THM056` Continuous workflow history retains the loaded prefix | `approval_required` | - | - |
| `THM057` Overview Todo feed grouping, Show New filter, and 45-item prefix retention | `approval_required` | - | - |
| `THM058` Todo completion requires verified spec run, excludes cancelled tasks, and tracks failure | `approval_required` | - | - |
| `THM059` Cluster tree extraction is deterministic and preserves well-formedness | `approval_required` | - | - |
| `THM060` Out-of-sync state holds iff a descendant carries drift | `approval_required` | - | - |
| `THM061` Agent flow delete and propose require HITL approval while human delete executes directly | `approval_required` | - | - |
| `THM062` Project Flows, favorites, and flow prompts leave computeSnapshot invariant | `approval_required` | - | - |
| `THM063` Backward-chaining traceability gate soundness (E504) | `approval_required` | - | - |
| `THM064` Auto-unblock Todo plan tasks on HITL approval | `approval_required` | - | - |
| `THM065` Before and Now views recover exactly the two compared flow versions | `approval_required` | - | - |
| `THM066` Every flow is listed in exactly one of the favorites strip and the flow table | `approval_required` | - | - |
| `THM067` Mixing a color with a gray in OKLab keeps its hue | `approval_required` | - | - |
| `THM068` Node update exits with code 3 exactly while its approval is pending | `approval_required` | - | - |
| `THM069` Blocked tasks resume whatever the order of block and approval | `approval_required` | - | - |
| `THM070` Growing the flow table keeps order and loaded flows without duplicates | `approval_required` | - | - |
| `THM071` Todo priority is absent from the agent view | `approval_required` | - | - |
| `THM072` Todo page order and priority filter | `approval_required` | - | - |
| `THM073` Node updates reject unknown keys and skip empty changes | `approval_required` | - | - |
| `THM074` An audit reminder is due exactly when a limit is reached and it is not postponed | `approval_required` | - | - |
| `THM075` More time or changes never make a due audit reminder not due | `approval_required` | - | - |
| `THM076` Resetting an audit reminder restarts only that reminder | `approval_required` | - | - |

## Theorem: THM077 to THM094

| Spec | Policy | Code Bindings | Formal Refs |
|---|---|---|---|
| `THM077` Audit reminders leave the semantic snapshot unchanged | `approval_required` | - | - |
| `THM078` Rejected skill writes change nothing | `approval_required` | - | - |
| `THM079` A skill write leaves all other skills unchanged | `approval_required` | - | - |
| `THM080` Buttons with the same function look and behave the same | `approval_required` | - | - |
| `THM081` An icon identifies one action | `approval_required` | - | - |
| `THM082` Legacy buttons never increase | `approval_required` | - | - |
| `THM083` The CLI and the dashboard report the same outcome | `approval_required` | - | - |
| `THM084` A commit requires every browser script to pass | `approval_required` | - | - |
| `THM085` Create commands check their links first | `approval_required` | - | - |
| `THM086` A folder adds up the files above the limit of its parts, and a higher limit never adds one | `mutable` | - | - |
| `THM087` The mean of a folder lies between its minimum and maximum | `mutable` | - | - |
| `THM088` Removing an edge keeps protection unless it is approved | `mutable` | - | - |
| `THM089` The Lean scan ignores comments and reports the same word in code | `mutable` | - | - |
| `THM090` Chapter ranges are valid, ordered and move together | `mutable` | - | - |
| `THM091` Complexity and traceability failures have independent diagnostic codes | `mutable` | - | - |
| `THM092` The review of a change shows every entry exactly once | `mutable` | - | - |
| `THM093` Every setting is on exactly one page | `mutable` | - | - |
| `THM094` Setting changes respect the project | `mutable` | - | - |
