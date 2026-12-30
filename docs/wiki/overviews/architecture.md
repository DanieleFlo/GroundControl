---
id: overview:architecture
category: overviews
summary: Domains, modules, components, and architectural decisions.
---

[Back to Wiki Index](../../index.md)

# GroundControl — Architecture Report

> Generated deterministically from GroundControl IR


**Chapters**

- L19-39 ~248 tok Components & Decisions — Use canonical Git-friendly JSON files in .spec/ as the single source of truth with a…
- L41-666 ~7201 tok Graph

## Components & Decisions

### DEC001 (decision): Canonical JSON Storage with Rebuildable SQLite FTS5 Index

Use canonical Git-friendly JSON files in .spec/ as the single source of truth with a rebuildable SQLite FTS5 derived index.

### DEC002 (decision): No Automatic Python-to-Lean Transpiler

Co-design concrete Lean 4 formal models alongside specifications without attempting automatic Python-to-Lean transpilation.

### DEC003 (decision): Dedicated Frontend Asset Separation and Layered Accessibility Overrides

Keep CSS, JS, and HTML templates in dedicated asset files and apply the accessibility overrides in the CSS cascade layer `overrides`.

### DOM001 (domain): Core Knowledge & Verification Engine
### DOM002 (domain): Governance & Human-in-the-Loop Approvals
### DOM003 (domain): Frontend Dashboard (NiceGUI)
### DOM004 (domain): CLI & Agent Protocol
### PRJ001 (project): GroundControl

Persistent machine-first knowledge, verification, workflow, and HITL approval infrastructure.

## Graph

```mermaid
flowchart TD
    DEC001["DEC001: Canonical JSON Storage with Rebuildable SQLite FTS5 Index"]
    DEC002["DEC002: No Automatic Python-to-Lean Transpiler"]
    DEC003["DEC003: Dedicated Frontend Asset Separation and Layered Accessibility Overrides"]
    DOM001["DOM001: Core Knowledge & Verification Engine"]
    DOM002["DOM002: Governance & Human-in-the-Loop Approvals"]
    DOM003["DOM003: Frontend Dashboard (NiceGUI)"]
    DOM004["DOM004: CLI & Agent Protocol"]
    FM001["FM001: GroundControl.Core Foundational Formal Model"]
    FM002["FM002: GroundControl.Graph Formal Model"]
    FM003["FM003: GroundControl.Verification Formal Model"]
    FM004["FM004: GroundControl.Storage Formal Model"]
    FM005["FM005: GroundControl.RetrievalWiki Formal Model"]
    FM006["FM006: GroundControl.Governance Formal Model"]
    FM007["FM007: GroundControl.Frontend Formal Model"]
    FM008["FM008: GroundControl.Cli Formal Model"]
    FM009["FM009: GroundControl.Flows Formal Model"]
    FM010["FM010: GroundControl.Audits Formal Model"]
    FM011["FM011: GroundControl.Uniformity Formal Model"]
    FM012["FM012: GroundControl.Settings Formal Model"]
    PRJ001["PRJ001: GroundControl"]
    S001["S001: Strict English-Only Repository Language"]
    S002["S002: Unified Verification Pipeline Always Runs Application Tests"]
    S003["S003: Acyclic Specification Hierarchy and Conservative Policy Inheritance"]
    S004["S004: Static Python AST Binding and Safe Source Preview"]
    S005["S005: Frontend Notification and Before/After Diff Approval Gate"]
    S006["S006: Generalized Multi-Category Human-in-the-Loop Approvals"]
    S007["S007: Optional NiceGUI Frontend Dashboard"]
    S008["S008: Machine-First Typer CLI"]
    S009["S009: Documentation RAG and Hybrid Search via Google Gemini Embedding 2"]
    S010["S010: Modern Baseline CSS Design System for Frontend"]
    S011["S011: Karpathy LLM Wiki Hierarchical Documentation Architecture"]
    S012["S012: EU Accessibility Compliance (EN 301 549 / WCAG 2.1 AA) and Automated Contrast Auditing"]
    S013["S013: Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates"]
    S014["S014: Lean 4 Formalization Alignment and Separate Guarantee Matrix"]
    S015["S015: Service Layer Architecture, Encapsulation, and Zero-Leak Boundaries"]
    S016["S016: End-to-End Verification, 100% Coverage, and Clean Resource Hygiene"]
    S017["S017: Canonical Intermediate Representation (IR) Models and Deterministic Serialization"]
    S018["S018: Repository Persistence, Deterministic Snapshots, and SQLite FTS5 Search Index"]
    S019["S019: Deterministic Documentation Renderer, Specification CRUD, and Instruction Engine"]
    S020["S020: Coverage Reporting, Fast Static Inspection, and Lean Formal Artifact CLI"]
    S021["S021: Persistent Frontend User Preferences Across Sessions"]
    S022["S022: Agent Friction Notes and Frontend Improvement Notifications"]
    S023["S023: Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts"]
    S024["S024: Disambiguate workflow task ID prefix (TSK-) from test node ID prefix (T)"]
    S025["S025: Add spec workflow tasks subcommand to list active and historical tasks"]
    S026["S026: File, Symbol, and Inline Code Exclusion Rules & Dedicated Management Page"]
    S027["S027: Standardized SDD Specification Schema & CLI Enforcement"]
    S028["S028: Single-Command Non-Destructive Project Init, Bundled Agent Skills, and AGENTS.md Skill Discovery"]
    S029["S029: Add --lean-theorem to spec formal create and add spec bindings remove"]
    S030["S030: Track verification inputs separately from the semantic snapshot"]
    S031["S031: Require evidence for conformance results"]
    S032["S032: Route-specific dashboard loading skeletons"]
    S033["S033: Keep dashboard connections responsive during slow overview reads"]
    S034["S034: Capture requirement changes after the specification stage"]
    S035["S035: Separate proposed tasks from active work"]
    S036["S036: Make static inspection resilient to Windows file contention"]
    S037["S037: Make snapshot verification portable across Git line endings"]
    S038["S038: Detect lost requirements during specification migrations"]
    S040["S040: Keep the last complete wiki when page generation is interrupted"]
    S041["S041: Robust pytest command detection for JUnit conformance evidence"]
    S042["S042: Safe existing-repository adoption with configurable docs_dir, formal_dir, and AGENTS.md protection"]
    S043["S043: Multi-language symbol binding registry supporting C, C++, CUDA, and Metal sources"]
    S044["S044: Multimedia Todos, plan publication and agent retrieval"]
    S045["S045: Make CLI JSON reliably UTF-8 on Windows"]
    S046["S046: Make transient wiki compilation failures easier to diagnose"]
    S047["S047: Support red-phase checks for frontend-only edits"]
    S048["S048: Use named fields for shared dashboard navigation"]
    S049["S049: Keep mobile content accessible when opening the dashboard"]
    S050["S050: Document a Windows fallback for verification without uv cache writes"]
    S051["S051: Consistent frontend interactions and visual semantics"]
    S052["S052: Avoid drawer JavaScript timeout during rapid route navigation"]
    S053["S053: Fix empty approval diff when using spec node update --replace-payload"]
    S054["S054: Project Flows: Multi-Scale Diagrams, Live Sync Drift, Versioning, and HITL Governance"]
    S055["S055: Disable Click windows_expand_args in spec CLI entrypoint"]
    S056["S056: Return exit code 4 from failed spec run"]
    S057["S057: Route console scripts through main() so S055 takes effect"]
    S058["S058: Mix soft color tokens in a hue-safe color space"]
    S059["S059: Return exit code 3 from spec node update when approval is pending"]
    S060["S060: Reject unknown top-level keys in spec node update patches"]
    S061["S061: Audit reminders by time and weighted changes"]
    S062["S062: Browser regression script for explorers fails on the committed version"]
    S063["S063: Skill library management from the dashboard"]
    S064["S064: One catalog, style and behavior for dashboard actions"]
    S065["S065: One outcome table for the CLI and the dashboard"]
    S066["S066: Create nothing when spec formal create fails on a link"]
    S067["S067: Complexity explorer with folder statistics and an editable limit"]
    S068["S068: Report custom Lean axioms and ignore sorry in comments"]
    S069["S069: Gate the removal of a parent_of edge below a protected specification"]
    S070["S070: Distinguish complexity and traceability diagnostics"]
    S071["S071: Feature workflow tells agents to run a removed command"]
    S072["S072: Settings area with its own menu and one page per area"]
    T001["T001: Python-to-Lean 4 Differential Conformance Test Suite"]
    THM001["THM001: English-Only All-Surfaces Theorem"]
    THM002["THM002: Unified Verification Always-Run Tests & Snapshot Stability Theorem"]
    THM003["THM003: Conservative Policy Inheritance & Acyclic Hierarchy Theorem"]
    THM004["THM004: Static AST Binding Unique Symbol & Root Containment Theorem"]
    THM005["THM005: Protected Specification HITL Gate & Revision Conflict Theorem"]
    THM006["THM006: Multi-Category Uniform HITL Freshness Gate Theorem"]
    THM007["THM007: Read-Only Dashboard Mutation Guard Theorem"]
    THM008["THM008: Machine-First CLI Envelope & Exit Code Soundness Theorem"]
    THM009["THM009: Hybrid RRF Monotonicity & Lexical Fallback Theorem"]
    THM010["THM010: Baseline CSS Cascade Layers & Dark Token Redeclaration Theorem"]
    THM011["THM011: Three-Layer LLM Wiki Immutability & Lint Soundness Theorem"]
    THM012["THM012: EU EN 301 549 / WCAG 2.1 AA Dual-Theme Contrast Theorem"]
    THM013["THM013: Non-Bypassable Workflow State Machine Gates Theorem"]
    THM014["THM014: Separate Model Proof vs Code Conformance Guarantee Matrix Theorem"]
    THM015["THM015: Service Layer Boundary & Zero-Leak Adapter Theorem"]
    THM016["THM016: 100% Coverage & Zero-Warning Quality Gate Theorem"]
    THM017["THM017: Canonical IR Deterministic Serialization Theorem"]
    THM018["THM018: Timestamp-Invariant Deterministic Snapshot Theorem"]
    THM019["THM019: Monotonic Revision History & Deterministic Rendering Theorem"]
    THM020["THM020: Static Inspect Lock Preservation & Separate Coverage Dimensions Theorem"]
    THM021["THM021: Persistent UI Preferences Snapshot Invariance Theorem"]
    THM022["THM022: Agent Suggestion Guaranteed Frontend Delivery Theorem"]
    THM023["THM023: Trunk-Branch-Leaf Dual Specification & Lean Grounding Theorem"]
    THM024["THM024: Task Prefix Disjoint From Test Prefix Theorem"]
    THM025["THM025: Workflow Tasks Listing Read-Only Theorem"]
    THM026["THM026: Transparent Code Exclusions & Protected .spec/ Boundary Theorem"]
    THM027["THM027: Standardized SDD Specification Schema Soundness Theorem"]
    THM028["THM028: Non-Destructive Single-Command Init and Agent Skill Conflict Safety Theorem"]
    THM029["THM029: Lean Theorem Validation and Governed Binding Removal Soundness Theorem"]
    THM030["THM030: Changed verification inputs invalidate a stable snapshot"]
    THM031["THM031: Missing, skipped or failed evidence prevents conformance"]
    THM032["THM032: Increasing file metrics preserves a refactoring requirement"]
    THM033["THM033: Only pending loads past the delay show a skeleton"]
    THM034["THM034: Requirement checkpoints preserve existing workflow gates"]
    THM035["THM035: Proposals require activation and ordinary gates"]
    THM036["THM036: Unchanged binding evidence requires no write"]
    THM037["THM037: CRLF and LF produce identical normalized input at each line break"]
    THM038["THM038: Changed requirements require a rationale and human approval"]
    THM040["THM040: Failed publication retains the previous wiki"]
    THM041["THM041: Pytest command detection and non-duplicating JUnit attachment soundness"]
    THM042["THM042: Protected AGENTS.md preservation under manage_agents_md"]
    THM043["THM043: Multi-language binding lock invalidation and opt-in coverage soundness"]
    THM044["THM044: Only planned, failed, and completed Todos have a published plan"]
    THM045["THM045: Deletion preserves stale and completed Todos"]
    THM046["THM046: Agent evidence is independent of stroke samples"]
    THM047["THM047: Marquee selection is independent of drag direction"]
    THM048["THM048: UTF-8 JSON wire round trip"]
    THM049["THM049: Successful wiki retry preserves failure evidence"]
    THM050["THM050: Browser red evidence requires a failed frontend scenario"]
    THM051["THM051: Named route shell survives both load outcomes"]
    THM052["THM052: Narrow viewport initially exposes an accessible menu"]
    THM053["THM053: Verification fallback avoids an unwritable cache"]
    THM054["THM054: Semantic workflow tones distinguish every task state"]
    THM055["THM055: Responsive drawer avoids asynchronous initial state request"]
    THM056["THM056: Continuous workflow history retains the loaded prefix"]
    THM057["THM057: Overview Todo feed grouping, Show New filter, and 45-item prefix retention"]
    THM058["THM058: Todo completion requires verified spec run, excludes cancelled tasks, and tracks failure"]
    THM059["THM059: Cluster tree extraction is deterministic and preserves well-formedness"]
    THM060["THM060: Out-of-sync state holds iff a descendant carries drift"]
    THM061["THM061: Agent flow delete and propose require HITL approval while human delete executes directly"]
    THM062["THM062: Project Flows, favorites, and flow prompts leave computeSnapshot invariant"]
    THM063["THM063: Backward-chaining traceability gate soundness (E504)"]
    THM064["THM064: Auto-unblock Todo plan tasks on HITL approval"]
    THM065["THM065: Before and Now views recover exactly the two compared flow versions"]
    THM066["THM066: Every flow is listed in exactly one of the favorites strip and the flow table"]
    THM067["THM067: Mixing a color with a gray in OKLab keeps its hue"]
    THM068["THM068: Node update exits with code 3 exactly while its approval is pending"]
    THM069["THM069: Blocked tasks resume whatever the order of block and approval"]
    THM070["THM070: Growing the flow table keeps order and loaded flows without duplicates"]
    THM071["THM071: Todo priority is absent from the agent view"]
    THM072["THM072: Todo page order and priority filter"]
    THM073["THM073: Node updates reject unknown keys and skip empty changes"]
    THM074["THM074: An audit reminder is due exactly when a limit is reached and it is not postponed"]
    THM075["THM075: More time or changes never make a due audit reminder not due"]
    THM076["THM076: Resetting an audit reminder restarts only that reminder"]
    THM077["THM077: Audit reminders leave the semantic snapshot unchanged"]
    THM078["THM078: Rejected skill writes change nothing"]
    THM079["THM079: A skill write leaves all other skills unchanged"]
    THM080["THM080: Buttons with the same function look and behave the same"]
    THM081["THM081: An icon identifies one action"]
    THM082["THM082: Legacy buttons never increase"]
    THM083["THM083: The CLI and the dashboard report the same outcome"]
    THM084["THM084: A commit requires every browser script to pass"]
    THM085["THM085: Create commands check their links first"]
    THM086["THM086: A folder adds up the files above the limit of its parts, and a higher limit never adds one"]
    THM087["THM087: The mean of a folder lies between its minimum and maximum"]
    THM088["THM088: Removing an edge keeps protection unless it is approved"]
    THM089["THM089: The Lean scan ignores comments and reports the same word in code"]
    THM090["THM090: Chapter ranges are valid, ordered and move together"]
    THM091["THM091: Complexity and traceability failures have independent diagnostic codes"]
    THM092["THM092: The review of a change shows every entry exactly once"]
    THM093["THM093: Every setting is on exactly one page"]
    THM094["THM094: Setting changes respect the project"]
    PRJ001 -->|"parent_of"| DOM001
    PRJ001 -->|"parent_of"| DOM002
    PRJ001 -->|"parent_of"| DOM003
    PRJ001 -->|"parent_of"| DOM004
    DOM001 -->|"parent_of"| S001
    DOM001 -->|"parent_of"| S002
    DOM001 -->|"parent_of"| S003
    DOM001 -->|"parent_of"| S004
    DOM002 -->|"parent_of"| S005
    DOM002 -->|"parent_of"| S006
    DOM003 -->|"parent_of"| S007
    DOM004 -->|"parent_of"| S008
    DOM001 -->|"parent_of"| DEC001
    DOM001 -->|"parent_of"| DEC002
    S001 -->|"constrains"| DOM003
    S001 -->|"constrains"| DOM004
    S005 -->|"depends_on"| S007
    S006 -->|"refines"| S005
    S002 -->|"depends_on"| S003
    S002 -->|"depends_on"| S004
    S008 -->|"depends_on"| S005
    DOM001 -->|"parent_of"| S009
    S009 -->|"depends_on"| S007
    DOM003 -->|"parent_of"| S010
    S010 -->|"refines"| S007
    DOM001 -->|"parent_of"| S011
    S011 -->|"depends_on"| S007
    S011 -->|"depends_on"| S009
    DOM003 -->|"parent_of"| S012
    DOM002 -->|"parent_of"| S013
    DOM001 -->|"parent_of"| S014
    DOM001 -->|"parent_of"| S015
    DOM004 -->|"parent_of"| S016
    DOM003 -->|"parent_of"| DEC003
    S012 -->|"depends_on"| S010
    S012 -->|"constrains"| S007
    DEC003 -->|"applies_to"| S012
    S013 -->|"depends_on"| S005
    S013 -->|"refines"| S006
    S013 -->|"depends_on"| S002
    DEC002 -->|"applies_to"| S014
    S014 -->|"depends_on"| S002
    S015 -->|"constrains"| S007
    S015 -->|"constrains"| S008
    S016 -->|"depends_on"| S002
    DOM001 -->|"parent_of"| S017
    DOM001 -->|"parent_of"| S018
    DOM001 -->|"parent_of"| S019
    DOM004 -->|"parent_of"| S020
    DEC001 -->|"applies_to"| S017
    DEC001 -->|"applies_to"| S018
    S019 -->|"depends_on"| S017
    S020 -->|"depends_on"| S004
    S020 -->|"depends_on"| S014
    DOM003 -->|"parent_of"| S021
    S021 -->|"constrains"| S007
    S021 -->|"depends_on"| S012
    DOM002 -->|"parent_of"| S022
    S022 -->|"depends_on"| S005
    S022 -->|"refines"| S006
    S022 -->|"depends_on"| S011
    DOM001 -->|"parent_of"| S023
    S023 -->|"constrains"| S003
    S023 -->|"constrains"| S004
    S023 -->|"constrains"| S007
    S023 -->|"constrains"| S008
    S023 -->|"constrains"| S014
    S023 -->|"constrains"| S020
    DOM001 -->|"parent_of"| FM001
    DOM001 -->|"parent_of"| FM002
    FM002 -->|"depends_on"| FM001
    DOM001 -->|"parent_of"| FM003
    FM003 -->|"depends_on"| FM001
    DOM001 -->|"parent_of"| FM004
    FM004 -->|"depends_on"| FM001
    DOM001 -->|"parent_of"| FM005
    FM005 -->|"depends_on"| FM001
    DOM001 -->|"parent_of"| FM006
    FM006 -->|"depends_on"| FM001
    DOM001 -->|"parent_of"| FM007
    FM007 -->|"depends_on"| FM001
    DOM001 -->|"parent_of"| FM008
    FM008 -->|"depends_on"| FM001
    FM004 -->|"parent_of"| THM001
    THM001 -->|"depends_on"| FM004
    THM001 -->|"formalizes"| S001
    FM003 -->|"parent_of"| THM002
    THM002 -->|"depends_on"| FM003
    THM002 -->|"formalizes"| S002
    FM002 -->|"parent_of"| THM003
    THM003 -->|"depends_on"| FM002
    THM003 -->|"formalizes"| S003
    FM002 -->|"parent_of"| THM004
    THM004 -->|"depends_on"| FM002
    THM004 -->|"formalizes"| S004
    FM006 -->|"parent_of"| THM005
    THM005 -->|"depends_on"| FM006
    THM005 -->|"formalizes"| S005
    FM006 -->|"parent_of"| THM006
    THM006 -->|"depends_on"| FM006
    THM006 -->|"formalizes"| S006
    FM007 -->|"parent_of"| THM007
    THM007 -->|"depends_on"| FM007
    THM007 -->|"formalizes"| S007
    FM008 -->|"parent_of"| THM008
    THM008 -->|"depends_on"| FM008
    THM008 -->|"formalizes"| S008
    FM005 -->|"parent_of"| THM009
    THM009 -->|"depends_on"| FM005
    THM009 -->|"formalizes"| S009
    FM007 -->|"parent_of"| THM010
    THM010 -->|"depends_on"| FM007
    THM010 -->|"formalizes"| S010
    FM005 -->|"parent_of"| THM011
    THM011 -->|"depends_on"| FM005
    THM011 -->|"formalizes"| S011
    FM007 -->|"parent_of"| THM012
    THM012 -->|"depends_on"| FM007
    THM012 -->|"formalizes"| S012
    FM006 -->|"parent_of"| THM013
    THM013 -->|"depends_on"| FM006
    THM013 -->|"formalizes"| S013
    FM002 -->|"parent_of"| THM014
    THM014 -->|"depends_on"| FM002
    THM014 -->|"formalizes"| S014
    FM004 -->|"parent_of"| THM015
    THM015 -->|"depends_on"| FM004
    THM015 -->|"formalizes"| S015
    FM003 -->|"parent_of"| THM016
    THM016 -->|"depends_on"| FM003
    THM016 -->|"formalizes"| S016
    FM004 -->|"parent_of"| THM017
    THM017 -->|"depends_on"| FM004
    THM017 -->|"formalizes"| S017
    FM004 -->|"parent_of"| THM018
    THM018 -->|"depends_on"| FM004
    THM018 -->|"formalizes"| S018
    FM004 -->|"parent_of"| THM019
    THM019 -->|"depends_on"| FM004
    THM019 -->|"formalizes"| S019
    FM008 -->|"parent_of"| THM020
    THM020 -->|"depends_on"| FM008
    THM020 -->|"formalizes"| S020
    FM007 -->|"parent_of"| THM021
    THM021 -->|"depends_on"| FM007
    THM021 -->|"formalizes"| S021
    FM006 -->|"parent_of"| THM022
    THM022 -->|"depends_on"| FM006
    THM022 -->|"formalizes"| S022
    FM002 -->|"parent_of"| THM023
    THM023 -->|"depends_on"| FM002
    THM023 -->|"formalizes"| S023
    DOM004 -->|"parent_of"| T001
    T001 -->|"verifies"| S002
    T001 -->|"verifies"| S003
    T001 -->|"verifies"| S005
    T001 -->|"verifies"| S006
    T001 -->|"verifies"| S012
    T001 -->|"verifies"| S013
    T001 -->|"verifies"| S014
    T001 -->|"verifies"| S021
    T001 -->|"verifies"| S023
    S018 -->|"parent_of"| S024
    S013 -->|"parent_of"| S025
    FM004 -->|"parent_of"| THM024
    THM024 -->|"formalizes"| S024
    THM024 -->|"depends_on"| FM004
    FM008 -->|"parent_of"| THM025
    THM025 -->|"formalizes"| S025
    THM025 -->|"depends_on"| FM008
    DOM001 -->|"parent_of"| S026
    S026 -->|"depends_on"| S004
    S026 -->|"depends_on"| S007
    FM002 -->|"parent_of"| THM026
    THM026 -->|"depends_on"| FM002
    THM026 -->|"formalizes"| S026
    T001 -->|"verifies"| S026
    DOM001 -->|"parent_of"| S027
    S027 -->|"depends_on"| S008
    S027 -->|"depends_on"| S017
    FM004 -->|"parent_of"| THM027
    THM027 -->|"depends_on"| FM004
    THM027 -->|"formalizes"| S027
    T001 -->|"verifies"| S027
    DOM004 -->|"parent_of"| S028
    FM008 -->|"parent_of"| THM028
    THM028 -->|"formalizes"| S028
    THM028 -->|"depends_on"| FM008
    DOM001 -->|"parent_of"| S029
    FM008 -->|"parent_of"| THM029
    THM029 -->|"formalizes"| S029
    THM029 -->|"depends_on"| FM008
    DOM001 -->|"parent_of"| S030
    DOM001 -->|"parent_of"| S031
    FM003 -->|"parent_of"| THM030
    THM030 -->|"formalizes"| S030
    THM030 -->|"depends_on"| FM003
    FM003 -->|"parent_of"| THM031
    THM031 -->|"formalizes"| S031
    THM031 -->|"depends_on"| FM003
    FM003 -->|"parent_of"| THM032
    THM032 -->|"formalizes"| S020
    THM032 -->|"depends_on"| FM003
    FM007 -->|"parent_of"| THM033
    THM033 -->|"formalizes"| S007
    THM033 -->|"depends_on"| FM007
    S007 -->|"parent_of"| S032
    THM033 -->|"formalizes"| S032
    DOM001 -->|"parent_of"| S033
    THM003 -->|"formalizes"| S033
    DOM001 -->|"parent_of"| S034
    FM006 -->|"parent_of"| THM034
    THM034 -->|"formalizes"| S034
    THM034 -->|"depends_on"| FM006
    DOM001 -->|"parent_of"| S035
    FM006 -->|"parent_of"| THM035
    THM035 -->|"formalizes"| S035
    DOM001 -->|"parent_of"| S036
    DOM001 -->|"parent_of"| S037
    DOM001 -->|"parent_of"| S038
    FM004 -->|"parent_of"| THM036
    THM036 -->|"formalizes"| S036
    FM004 -->|"parent_of"| THM037
    THM037 -->|"formalizes"| S037
    FM004 -->|"parent_of"| THM038
    THM038 -->|"formalizes"| S038
    DOM001 -->|"parent_of"| S040
    FM005 -->|"parent_of"| THM040
    THM040 -->|"formalizes"| S040
    DOM001 -->|"parent_of"| S041
    DOM004 -->|"parent_of"| S042
    DOM001 -->|"parent_of"| S043
    FM003 -->|"parent_of"| THM041
    THM041 -->|"formalizes"| S041
    FM005 -->|"parent_of"| THM042
    THM042 -->|"formalizes"| S042
    FM002 -->|"parent_of"| THM043
    THM043 -->|"formalizes"| S043
    FM006 -->|"parent_of"| THM044
    THM044 -->|"formalizes"| S044
    THM044 -->|"depends_on"| FM006
    DOM003 -->|"parent_of"| S044
    FM007 -->|"parent_of"| THM045
    THM045 -->|"formalizes"| S044
    THM045 -->|"depends_on"| FM007
    FM007 -->|"parent_of"| THM046
    THM046 -->|"formalizes"| S044
    THM046 -->|"depends_on"| FM007
    FM007 -->|"parent_of"| THM047
    THM047 -->|"formalizes"| S044
    THM047 -->|"depends_on"| FM007
    DOM001 -->|"parent_of"| S045
    DOM001 -->|"parent_of"| S046
    DOM001 -->|"parent_of"| S047
    DOM001 -->|"parent_of"| S048
    DOM001 -->|"parent_of"| S049
    DOM001 -->|"parent_of"| S050
    FM008 -->|"parent_of"| THM048
    THM048 -->|"formalizes"| S045
    THM048 -->|"depends_on"| FM008
    FM005 -->|"parent_of"| THM049
    THM049 -->|"formalizes"| S046
    THM049 -->|"depends_on"| FM005
    FM006 -->|"parent_of"| THM050
    THM050 -->|"formalizes"| S047
    THM050 -->|"depends_on"| FM006
    FM007 -->|"parent_of"| THM051
    THM051 -->|"formalizes"| S048
    THM051 -->|"depends_on"| FM007
    FM007 -->|"parent_of"| THM052
    THM052 -->|"formalizes"| S049
    THM052 -->|"depends_on"| FM007
    FM008 -->|"parent_of"| THM053
    THM053 -->|"formalizes"| S050
    THM053 -->|"depends_on"| FM008
    S007 -->|"parent_of"| S051
    S051 -->|"refines"| S010
    FM007 -->|"parent_of"| THM054
    THM054 -->|"formalizes"| S051
    THM054 -->|"depends_on"| FM007
    DOM001 -->|"parent_of"| S052
    FM007 -->|"parent_of"| THM055
    THM055 -->|"formalizes"| S052
    THM055 -->|"depends_on"| FM007
    FM007 -->|"parent_of"| THM056
    THM056 -->|"formalizes"| S007
    THM056 -->|"depends_on"| FM007
    FM007 -->|"parent_of"| THM057
    THM057 -->|"formalizes"| S044
    THM057 -->|"depends_on"| FM007
    THM057 -->|"formalizes"| S007
    FM006 -->|"parent_of"| THM058
    THM058 -->|"formalizes"| S044
    THM058 -->|"depends_on"| FM006
    DOM001 -->|"parent_of"| S053
    THM027 -->|"formalizes"| S053
    DOM003 -->|"parent_of"| S054
    DOM001 -->|"parent_of"| FM009
    FM009 -->|"parent_of"| THM059
    FM009 -->|"parent_of"| THM060
    FM009 -->|"parent_of"| THM061
    FM009 -->|"parent_of"| THM062
    FM009 -->|"depends_on"| FM001
    THM059 -->|"formalizes"| S054
    THM060 -->|"formalizes"| S054
    THM061 -->|"formalizes"| S054
    THM062 -->|"formalizes"| S054
    DOM001 -->|"parent_of"| S055
    FM003 -->|"parent_of"| THM063
    THM063 -->|"formalizes"| S002
    THM063 -->|"depends_on"| FM003
    THM063 -->|"formalizes"| S043
    THM063 -->|"formalizes"| S044
    THM008 -->|"formalizes"| S055
    FM006 -->|"parent_of"| THM064
    THM064 -->|"formalizes"| S044
    THM064 -->|"depends_on"| FM006
    THM064 -->|"formalizes"| S005
    S008 -->|"parent_of"| S056
    S055 -->|"parent_of"| S057
    THM008 -->|"formalizes"| S056
    THM008 -->|"formalizes"| S057
    FM009 -->|"parent_of"| THM065
    THM065 -->|"formalizes"| S054
    FM009 -->|"parent_of"| THM066
    THM066 -->|"formalizes"| S054
    DOM001 -->|"parent_of"| S058
    DOM001 -->|"parent_of"| S059
    FM007 -->|"parent_of"| THM067
    THM067 -->|"formalizes"| S058
    FM008 -->|"parent_of"| THM068
    THM068 -->|"formalizes"| S059
    S010 -->|"parent_of"| S058
    S008 -->|"parent_of"| S059
    FM006 -->|"parent_of"| THM069
    THM069 -->|"formalizes"| S044
    THM069 -->|"depends_on"| FM006
    FM009 -->|"parent_of"| THM070
    THM070 -->|"formalizes"| S054
    THM070 -->|"depends_on"| FM009
    FM006 -->|"parent_of"| THM071
    THM071 -->|"formalizes"| S044
    THM071 -->|"depends_on"| FM006
    FM006 -->|"parent_of"| THM072
    THM072 -->|"formalizes"| S044
    THM072 -->|"depends_on"| FM006
    DOM001 -->|"parent_of"| S060
    FM008 -->|"parent_of"| THM073
    THM073 -->|"formalizes"| S060
    THM073 -->|"depends_on"| FM008
    DOM003 -->|"parent_of"| S061
    DOM001 -->|"parent_of"| FM010
    FM010 -->|"depends_on"| FM001
    FM010 -->|"parent_of"| THM074
    THM074 -->|"formalizes"| S061
    THM074 -->|"depends_on"| FM010
    FM010 -->|"parent_of"| THM075
    THM075 -->|"formalizes"| S061
    THM075 -->|"depends_on"| FM010
    FM010 -->|"parent_of"| THM076
    THM076 -->|"formalizes"| S061
    THM076 -->|"depends_on"| FM010
    FM010 -->|"parent_of"| THM077
    THM077 -->|"formalizes"| S061
    THM077 -->|"depends_on"| FM010
    DOM001 -->|"parent_of"| S062
    S062 -->|"constrains"| S013
    DOM003 -->|"parent_of"| S063
    FM008 -->|"parent_of"| THM078
    THM078 -->|"formalizes"| S063
    THM078 -->|"depends_on"| FM008
    FM008 -->|"parent_of"| THM079
    THM079 -->|"formalizes"| S063
    THM079 -->|"depends_on"| FM008
    S051 -->|"parent_of"| S064
    S064 -->|"refines"| S051
    S015 -->|"parent_of"| S065
    S065 -->|"refines"| S008
    DOM001 -->|"parent_of"| FM011
    FM011 -->|"formalizes"| S064
    FM011 -->|"formalizes"| S065
    FM011 -->|"depends_on"| FM007
    FM011 -->|"depends_on"| FM008
    FM011 -->|"parent_of"| THM080
    THM080 -->|"formalizes"| S064
    THM080 -->|"depends_on"| FM011
    FM011 -->|"parent_of"| THM081
    THM081 -->|"formalizes"| S064
    THM081 -->|"depends_on"| FM011
    FM011 -->|"parent_of"| THM082
    THM082 -->|"formalizes"| S064
    THM082 -->|"depends_on"| FM011
    FM011 -->|"parent_of"| THM083
    THM083 -->|"formalizes"| S065
    THM083 -->|"depends_on"| FM011
    FM006 -->|"parent_of"| THM084
    THM084 -->|"formalizes"| S062
    THM084 -->|"depends_on"| FM006
    DOM001 -->|"parent_of"| S066
    FM008 -->|"parent_of"| THM085
    THM085 -->|"formalizes"| S066
    THM085 -->|"depends_on"| FM008
    DOM003 -->|"parent_of"| S067
    S067 -->|"refines"| S007
    THM086 -->|"formalizes"| S067
    THM086 -->|"depends_on"| FM003
    THM087 -->|"formalizes"| S067
    THM087 -->|"depends_on"| FM003
    S014 -->|"parent_of"| S068
    S003 -->|"parent_of"| S069
    THM088 -->|"formalizes"| S069
    THM088 -->|"depends_on"| FM002
    THM089 -->|"formalizes"| S068
    THM089 -->|"depends_on"| FM003
    THM090 -->|"formalizes"| S011
    THM090 -->|"depends_on"| FM005
    DOM001 -->|"parent_of"| S070
    THM091 -->|"formalizes"| S070
    THM091 -->|"depends_on"| FM003
    THM092 -->|"formalizes"| S005
    THM092 -->|"depends_on"| FM006
    DOM001 -->|"parent_of"| S071
    S071 -->|"constrains"| S047
    THM050 -->|"formalizes"| S071
    DOM003 -->|"parent_of"| S072
    S072 -->|"refines"| S007
    S021 -->|"constrains"| S072
    DOM003 -->|"parent_of"| FM012
    FM012 -->|"formalizes"| S072
    FM012 -->|"depends_on"| FM007
    FM012 -->|"parent_of"| THM093
    THM093 -->|"formalizes"| S072
    THM093 -->|"depends_on"| FM012
    FM012 -->|"parent_of"| THM094
    THM094 -->|"formalizes"| S072
    THM094 -->|"depends_on"| FM012
```
