---
id: S054
kind: contract
category: entities
scope: groundcontrol.flows
revision: 6
status: active
effective_policy: mutable
policy_source: DOM003
---

# S054 — Project Flows: Multi-Scale Diagrams, Live Sync Drift, Versioning, and HITL Governance

Provide versioned Project Flow diagrams stored canonically under .spec/flows/ with deterministic hierarchy-guided Leiden clustering, vendored elkjs compound layout and semantic zoom, zero-overhead live sync drift detection with git-style diffs, asymmetric human/agent deletion and proposal governance, dedicated /flows page, Overview priority table above Todos, and snapshot-invariant favorites and prompt preferences.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `6`
- **Scope:** `groundcontrol.flows` | **Effective Policy:** `mutable` (from `DOM003`)


**Chapters**

- L54-58 ~90 tok Inputs — Base-level flow graph definition (nodes with kind/label/description/spec_ids/symbol_refs…
- L60-65 ~116 tok Outputs — Canonical ProjectFlowRecord JSON persisted under .spec/flows/FLW-####.json with immutable…
- L67-70 ~49 tok Preconditions — A flow contains at least one base node with unique node IDs and valid edge endpoints.
- L72-75 ~65 tok Postconditions — Creating, syncing, deleting, favoriting, or editing flow prompt templates does NOT mutate…
- L77-82 ~112 tok Errors — Validation error (ValueError / exit code 2) for empty nodes, duplicate IDs, unknown edge…
- L86-88 ~80 tok Requirement: REQ-01 (`ubiquitous`) — Project Flows MUST be stored canonically under .spec/flows/FLW-####.json with immutable…
- L90-92 ~97 tok Requirement: REQ-02 (`ubiquitous`) — The clustering engine SHALL deterministically group base-level flow nodes using a…
- L94-96 ~97 tok Requirement: REQ-03 (`event_driven`) — WHEN a Project Flow is viewed, the system SHALL compare the baseline fingerprints of its…
- L98-100 ~151 tok Requirement: REQ-04 (`event_driven`) — WHEN a user compares two distinct versions of a Project Flow, the system SHALL order them…
- L102-104 ~88 tok Requirement: REQ-05 (`event_driven`) — WHEN an agent proposes a Project Flow (spec flow propose) or requests deletion (spec flow…
- L106-108 ~223 tok Requirement: REQ-06 (`ubiquitous`) — The /flows page SHALL render a vertically scrollable bounded table of non-favorite flows…
- L110-112 ~106 tok Requirement: REQ-07 (`ubiquitous`) — The Overview page (/) SHALL display a compact, bounded Project Flows table directly above…
- L114-116 ~76 tok Requirement: REQ-08 (`ubiquitous`) — Frontend preferences in .spec/cache/ui_preferences.json SHALL persist favorite_flow_ids…
- L118-120 ~59 tok Requirement: REQ-09 (`state_driven`) — WHILE a version comparison is active, the /flows page SHALL offer Before, Both, and Now…
- L122-124 ~76 tok Requirement: REQ-10 (`state_driven`) — WHILE the canvas camera is at the fit position, the Fit control SHALL be presented and…
- L126-128 ~62 tok Requirement: REQ-11 (`state_driven`) — WHILE a version comparison is active, the overlay SHALL offer a clear button that ends…
- L130-132 ~71 tok Requirement: REQ-12 (`state_driven`) — WHILE flows or a diagram are loading, the /flows page SHALL show a skeleton that matches…
- L134-136 ~125 tok Requirement: REQ-13 (`event_driven`) — WHEN the user zooms in with the wheel or the zoom buttons, the canvas SHALL move to a…
- L140-143 ~105 tok Scenario: Zero-overhead drift detection with git-style highlighting — GIVEN A Project Flow FLW-0001 is synced against active specs under DOM001
- L145-148 ~94 tok Scenario: Asymmetric human vs agent deletion governance — GIVEN An existing Project Flow FLW-0001
- L150-153 ~100 tok Scenario: Semantic zoom and deterministic hierarchy-guided clustering — GIVEN A base-level Project Flow linked to hierarchical specs
- L155-158 ~95 tok Scenario: Rerouted connection and removed node stay visible — GIVEN A Project Flow whose later version removes one node and changes the target of an…
- L160-163 ~75 tok Scenario: Compare with any version — GIVEN A Project Flow with four versions and version 4 selected
- L165-168 ~68 tok Scenario: Favorite a flow from the table — GIVEN A non-favorite Project Flow listed in the scrollable table
- L170-174 ~77 tok Scenario: Scroll through many flows — GIVEN A project with 120 non-favorite Project Flows
- L176-179 ~52 tok Scenario: Fit reflects the camera — GIVEN A diagram that has just been fitted
- L181-184 ~57 tok Scenario: Clear a comparison — GIVEN Version 4 compared with version 1
- L186-190 ~65 tok Scenario: Confirm deletion in context — GIVEN A selected Project Flow in a writable dashboard
- L192-196 ~89 tok Scenario: Zoom into a very wide diagram — GIVEN A diagram so wide that its titles are unreadable at the fit position
- L198-201 ~47 tok Assumptions — elkjs is vendored locally in dashboard assets with zero CDN dependency.
- L203-206 ~29 tok Out Of Scope — Emitting flow staleness warnings during spec run or spec audit.

## Inputs

- Base-level flow graph definition (nodes with kind/label/description/spec_ids/symbol_refs, directed edges with kind/label, optional tracked_roots)
- Current .spec/ specification graph, parent_of hierarchy, semantic edges, and resolved code bindings
- Local UiPreferences (favorite_flow_ids, flow_prompt_sync, flow_prompt_create, flow_prompt_modify)

## Outputs

- Canonical ProjectFlowRecord JSON persisted under .spec/flows/FLW-####.json with immutable version history
- Deterministic multi-level cluster_tree, ELK-ready compound graphs, clustering benchmark metrics, and theme-adaptive SVG preview thumbnails
- Live sync/drift report classifying specs as unchanged, modified, removed, or added with bottom-up propagation
- HITL ApprovalRequest entries (exit code 3) for agent-initiated flow proposals and deletions

## Preconditions

- A flow contains at least one base node with unique node IDs and valid edge endpoints.
- Protected operations from agent actors supply a rationale and emit HITL approval requests.

## Postconditions

- Creating, syncing, deleting, favoriting, or editing flow prompt templates does NOT mutate compute_snapshot() or invalidate spec.lock.
- Every cluster at every aggregation level is internally connected and deterministic for identical inputs.

## Errors

- Validation error (ValueError / exit code 2) for empty nodes, duplicate IDs, unknown edge endpoints, or missing flow ID.
- Permission error (HTTP 403) on mutating /gc-flow endpoints when dashboard runs in --read-only mode.
- HITL gate (exit code 3) when an agent invokes spec flow propose or spec flow delete.
- Validation error (ValueError / HTTP 422 / exit code 2) when the comparison version is unknown or equal to the selected version.

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Project Flows MUST be stored canonically under `.spec/flows/FLW-####.json` with immutable version history, SHALL be tracked by `compute_state_token()` for live UI refresh, and SHALL NOT alter `compute_snapshot()` or emit warnings during `spec run`, `spec audit`, or `spec bootstrap`.

### Requirement: REQ-02 (`ubiquitous`)

The clustering engine SHALL deterministically group base-level flow nodes using a weighted affinity combining specification `parent_of` hierarchy, semantic specification edges, and flow graph topology via Leiden-inspired CPM community detection with guaranteed internal connectivity, generating adaptive semantic zoom levels and aggregated meta-edges.

### Requirement: REQ-03 (`event_driven`)

WHEN a Project Flow is viewed, the system SHALL compare the baseline fingerprints of its current version against live specifications and resolved code bindings, marking modified or removed specs red, newly added specs under tracked roots or scopes green, and propagating out-of-sync state upward to containing nodes, clusters, and the flow border.

### Requirement: REQ-04 (`event_driven`)

WHEN a user compares two distinct versions of a Project Flow, the system SHALL order them chronologically (lower version is before, higher version is now) and render one comparison graph that shows before-only, now-only, and both sides of changed nodes and edges, with the before side in a dedicated color distinct from additions and current content, text tags on every change, and red reserved for sync drift; WHEN a user opens a historical version, the dashboard SHALL preselect the latest version for comparison and allow viewing the historical version alone.

### Requirement: REQ-05 (`event_driven`)

WHEN an agent proposes a Project Flow (`spec flow propose`) or requests deletion (`spec flow delete`), the system MUST create a HITL `ApprovalRequest` and exit with code 3 without mutating stored flows until approved; WHEN a human deletes a flow from the writable dashboard, the system SHALL delete it directly.

### Requirement: REQ-06 (`ubiquitous`)

The `/flows` page SHALL render a vertically scrollable bounded table of non-favorite flows (title, status, creation date, last modified date, and favorite toggle, without previews) loaded in batches while scrolling, above a horizontal preview card strip containing every favorite with clickable star toggles, both above a full-width vendored `elkjs` compound canvas featuring semantic zoom, a toolbar whose level and Fit controls combine an icon with a label, a color legend inside the canvas, a top-right overlay (version selector, selector of any other version to compare with, sync badge, dates, and, in the top-right corner of the overlay, icon-only Copy Modify Prompt and Delete actions with accessible names, plus Copy Sync Prompt only WHILE the shown flow is out of sync), and a bottom-right floating specification popover linking to `/specs/{id}`.

### Requirement: REQ-07 (`ubiquitous`)

The Overview page (`/`) SHALL display a compact, bounded Project Flows table directly above the Todos section, loaded in batches while scrolling and ordered by priority (Out of Sync first, then Favorites, then Others), showing title, sync status, creation date, and last modified date; flow table rows SHALL identify drift through the status badge and SHALL NOT use a danger background.

### Requirement: REQ-08 (`ubiquitous`)

Frontend preferences in `.spec/cache/ui_preferences.json` SHALL persist `favorite_flow_ids`, `flow_prompt_sync`, `flow_prompt_create`, and `flow_prompt_modify` with editable fields and reset-to-defaults support on `/settings`, without mutating `compute_snapshot()`.

### Requirement: REQ-09 (`state_driven`)

WHILE a version comparison is active, the `/flows` page SHALL offer Before, Both, and Now views that share one node layout, and SHALL list every change with its untruncated before and now content.

### Requirement: REQ-10 (`state_driven`)

WHILE the canvas camera is at the fit position, the Fit control SHALL be presented and exposed as disabled without losing keyboard focus, and WHEN the user zooms or pans away from it, the control SHALL become enabled with a transition that respects reduced motion.

### Requirement: REQ-11 (`state_driven`)

WHILE a version comparison is active, the overlay SHALL offer a clear button that ends the comparison and returns focus to the comparison selector, and the button SHALL be absent when no comparison is active.

### Requirement: REQ-12 (`state_driven`)

WHILE flows or a diagram are loading, the `/flows` page SHALL show a skeleton that matches the table, favorites strip, and canvas, SHALL show empty-state messages only after the list has loaded, and SHALL keep live refreshes free of skeletons.

### Requirement: REQ-13 (`event_driven`)

WHEN the user zooms in with the wheel or the zoom buttons, the canvas SHALL move to a more detailed level only after the box titles of the current level have reached a readable on-screen size of at least 12 px, whatever the fit zoom of the diagram, SHALL then show the whole new level at its fit position, and SHALL let zooming out reach every coarser level; diagrams whose titles are already readable at the fit position SHALL switch relative to the fit zoom.

## Scenarios

#### Scenario: Zero-overhead drift detection with git-style highlighting
- **GIVEN** A Project Flow FLW-0001 is synced against active specs under DOM001
- **WHEN** A linked spec is modified and a new spec is added under the tracked root
- **THEN** spec run remains green without flow warnings, while /flows marks FLW-0001 out of sync with a red border, highlights the modified spec in red, and shows the new spec in green

#### Scenario: Asymmetric human vs agent deletion governance
- **GIVEN** An existing Project Flow FLW-0001
- **WHEN** An agent invokes spec flow delete FLW-0001 --rationale cleanup
- **THEN** The CLI exits with code 3, creates a pending ApprovalRequest, and preserves FLW-0001 until human approval; a human clicking Delete in the writable /flows UI removes FLW-0001 immediately

#### Scenario: Semantic zoom and deterministic hierarchy-guided clustering
- **GIVEN** A base-level Project Flow linked to hierarchical specs
- **WHEN** The clustering service builds the aggregate tree twice on the same inputs
- **THEN** Both runs produce identical connected clusters, aggregated meta-edges, and multi-level ELK compound graphs where maximum zoom exposes clickable specification chips

#### Scenario: Rerouted connection and removed node stay visible
- **GIVEN** A Project Flow whose later version removes one node and changes the target of an existing edge
- **WHEN** The user compares the later version with the earlier one
- **THEN** The removed node and the previous edge route are shown in the before color next to the current route, and red is not used for them

#### Scenario: Compare with any version
- **GIVEN** A Project Flow with four versions and version 4 selected
- **WHEN** The user selects version 1 to compare with
- **THEN** Version 1 is presented as before and version 4 as now, and selecting version 1 compared with version 4 yields the same comparison

#### Scenario: Favorite a flow from the table
- **GIVEN** A non-favorite Project Flow listed in the scrollable table
- **WHEN** The user activates its star button
- **THEN** The flow leaves the table and appears in the favorites strip while the open diagram stays unchanged

#### Scenario: Scroll through many flows
- **GIVEN** A project with 120 non-favorite Project Flows
- **WHEN** The user scrolls the table to its end
- **THEN** Every flow appears exactly once in priority order while the table keeps its height
- **AND** A flow outside the first batch still opens from its own URL

#### Scenario: Fit reflects the camera
- **GIVEN** A diagram that has just been fitted
- **WHEN** The user zooms or pans
- **THEN** The disabled Fit control becomes enabled, and activating it disables it again

#### Scenario: Clear a comparison
- **GIVEN** Version 4 compared with version 1
- **WHEN** The user activates the clear button
- **THEN** Version 4 is shown alone, the button disappears, and the comparison selector receives focus

#### Scenario: Confirm deletion in context
- **GIVEN** A selected Project Flow in a writable dashboard
- **WHEN** The user activates Delete
- **THEN** A centered dialog asks for confirmation while the dimmed page stays visible
- **AND** Cancelling keeps the flow

#### Scenario: Zoom into a very wide diagram
- **GIVEN** A diagram so wide that its titles are unreadable at the fit position
- **WHEN** The user keeps zooming in on one box
- **THEN** The titles become readable before the level changes, and the whole more detailed level is then shown at its fit position
- **AND** Zooming out returns to the coarsest level

## Assumptions

- elkjs is vendored locally in dashboard assets with zero CDN dependency.
- Agents author only base-level nodes and edges; multi-scale grouping is computed algorithmically.

## Out Of Scope

- Emitting flow staleness warnings during spec run or spec audit.
- Freehand manual diagram editing.

## Code Bindings

- `B313` → `groundcontrol.cli.commands.flow.flow_list` in `src/groundcontrol/cli/commands/flow.py` (`resolved`)
- `B314` → `groundcontrol.cli.commands.flow.flow_show` in `src/groundcontrol/cli/commands/flow.py` (`resolved`)
- `B315` → `groundcontrol.cli.commands.flow.flow_create` in `src/groundcontrol/cli/commands/flow.py` (`resolved`)
- `B316` → `groundcontrol.cli.commands.flow.flow_sync` in `src/groundcontrol/cli/commands/flow.py` (`resolved`)
- `B317` → `groundcontrol.cli.commands.flow.flow_propose` in `src/groundcontrol/cli/commands/flow.py` (`resolved`)
- `B318` → `groundcontrol.cli.commands.flow.flow_delete` in `src/groundcontrol/cli/commands/flow.py` (`resolved`)
- `B319` → `groundcontrol.cli.commands.flow.flow_benchmark` in `src/groundcontrol/cli/commands/flow.py` (`resolved`)
- `B320` → `groundcontrol.dashboard.pages.flows.register_flows_pages` in `src/groundcontrol/dashboard/pages/flows.py` (`resolved`)
- `B321` → `groundcontrol.dashboard.pages.overview_flows.render_flows_overview` in `src/groundcontrol/dashboard/pages/overview_flows.py` (`resolved`)
- `B322` → `groundcontrol.ir.flows.FlowNodeKind` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B323` → `groundcontrol.ir.flows.FlowEdgeKind` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B324` → `groundcontrol.ir.flows.FlowDiffStatus` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B325` → `groundcontrol.ir.flows.FlowSyncStatus` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B326` → `groundcontrol.ir.flows.FlowNode` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B327` → `groundcontrol.ir.flows.FlowEdge` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B328` → `groundcontrol.ir.flows.FlowSpecFingerprint` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B329` → `groundcontrol.ir.flows.FlowSyncBaseline` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B330` → `groundcontrol.ir.flows.FlowVersion` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B331` → `groundcontrol.ir.flows.ProjectFlowRecord` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B332` → `groundcontrol.ir.flows.get_flow_schema_info` in `src/groundcontrol/ir/flows.py` (`resolved`)
- `B333` → `groundcontrol.services.flow_clustering.ClusteringWeights` in `src/groundcontrol/services/flow_clustering.py` (`resolved`)
- `B334` → `groundcontrol.services.flow_clustering.build_affinity_graph` in `src/groundcontrol/services/flow_clustering.py` (`resolved`)
- `B335` → `groundcontrol.services.flow_clustering.leiden_cpm_partition` in `src/groundcontrol/services/flow_clustering.py` (`resolved`)
- `B336` → `groundcontrol.services.flow_clustering.build_cluster_hierarchy` in `src/groundcontrol/services/flow_clustering.py` (`resolved`)
- `B337` → `groundcontrol.services.flow_clustering.compute_clustering_metrics` in `src/groundcontrol/services/flow_clustering.py` (`resolved`)
- `B338` → `groundcontrol.services.flow_clustering.benchmark_weight_profiles` in `src/groundcontrol/services/flow_clustering.py` (`resolved`)
- `B339` → `groundcontrol.services.flow_clustering.render_flow_preview_svg` in `src/groundcontrol/services/flow_clustering.py` (`resolved`)
- `B340` → `groundcontrol.services.flows.ProjectFlowService` in `src/groundcontrol/services/flows.py` (`resolved`)
- `B354` → `src/groundcontrol/dashboard/assets/css/flows.css` in `src/groundcontrol/dashboard/assets/css/flows.css` (`resolved`)
- `B355` → `src/groundcontrol/dashboard/assets/js/flows.js` in `src/groundcontrol/dashboard/assets/js/flows.js` (`resolved`)
- `B359` → `groundcontrol.services.flow_comparison.build_flow_comparison` in `src/groundcontrol/services/flow_comparison.py` (`resolved`)
- `B360` → `groundcontrol.services.flow_clustering.estimate_node_size` in `src/groundcontrol/services/flow_clustering.py` (`resolved`)
- `B361` → `groundcontrol.ir.flows.FlowPresence` in `src/groundcontrol/ir/flows.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [THM059 — Cluster tree extraction is deterministic and preserves well-formedness](../concepts/thm059-cluster-tree-extraction-is-deterministic-and-preserves-well-form.md) (`formalizes`)
- [THM060 — Out-of-sync state holds iff a descendant carries drift](../concepts/thm060-out-of-sync-state-holds-iff-a-descendant-carries-drift.md) (`formalizes`)
- [THM061 — Agent flow delete and propose require HITL approval while human delete executes directly](../concepts/thm061-agent-flow-delete-and-propose-require-hitl-approval-while-human-.md) (`formalizes`)
- [THM062 — Project Flows, favorites, and flow prompts leave computeSnapshot invariant](../concepts/thm062-project-flows-favorites-and-flow-prompts-leave-computesnapshot-i.md) (`formalizes`)
- [THM065 — Before and Now views recover exactly the two compared flow versions](../concepts/thm065-before-and-now-views-recover-exactly-the-two-compared-flow-versi.md) (`formalizes`)
- [THM066 — Every flow is listed in exactly one of the favorites strip and the flow table](../concepts/thm066-every-flow-is-listed-in-exactly-one-of-the-favorites-strip-and-t.md) (`formalizes`)
- [THM070 — Growing the flow table keeps order and loaded flows without duplicates](../concepts/thm070-growing-the-flow-table-keeps-order-and-loaded-flows-without-dupl.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
