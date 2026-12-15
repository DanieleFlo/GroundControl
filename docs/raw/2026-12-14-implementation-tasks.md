# GroundControl — Implementation Plan and Tasks

> Operational backlog prioritizing base specifications (IR, storage, governance/approvals, service layer, CLI) and the full NiceGUI frontend, culminating in dogfooding GroundControl on this repository.

## Task List

### T1 — Base Specifications: IR, Canonical Storage, and FTS5 Index
- [x] Typed Pydantic v2 models for nodes (`SpecNode`), edges (`SpecEdge`), policies (`PolicyConfig`/`EffectivePolicy`), bindings (`BindingRecord`), instructions (`InstructionRecord`), workflows/tasks, approvals (`ApprovalRequest`), notifications (`NotificationEvent`), runs (`RunRecord`), and lockfile.
- [x] Canonical JSON serialization and deterministic SHA-256 hashing.
- [x] File-backed authoritative storage under `.spec/` with atomic writes and workspace snapshot computation.
- [x] Rebuildable SQLite + FTS5 index (`.spec/cache/index.db`) for structured and full-text search.

### T2 — Knowledge Graph, Governance, Python Bindings, and HITL Approvals
- [x] Acyclic `parent_of` hierarchy validation, traversals, and conservative effective policy inheritance (`approval_required` / `mutable` / `inherit` / `immutable`).
- [x] Direct and transitive impact analysis with protected entity and policy relaxation detection.
- [x] Static Python AST adapter resolving `function`, `method`, and `class` symbols, computing `source_hash`, `ast_hash`, `signature_hash`, safe read-only source preview, and coverage.
- [x] Generalized `ApprovalService` and `NotificationService`: pending proposals with deterministic Before/After diff, anti-stale `expected_revisions` check, atomic execution on approval, rejection, and change requests with structured feedback.

### T3 — Spec Compiler (`spec run`), Workflows, Instructions, and Renderer
- [x] `SpecCompiler` that always runs the configured application test suite, validates IR/graph/bindings/Lean, aggregates typed diagnostics (`E*`/`W*`), checks snapshot stability, and updates `.spec/spec.lock` only on verified runs.
- [x] `WorkflowService` with configurable state machines, cycles, verified and `human_approval` gates, persistent task checkpoints, and Mermaid diagrams.
- [x] `RenderingService` generating deterministic Markdown, escaped HTML, Mermaid, and DOT views.

### T4 — Machine-First Typer CLI
- [x] Commands: `version`, `init`, `guide`, `status`, `overview`, `schema`, `node`, `edge`, `get`, `query`, `search`, `impact`, `context`, `bind`, `bindings`, `instructions`, `workflow`, `approvals`, `run`, `runs`, `render`, `dashboard`.
- [x] Integrated HITL approval flow (`pending_approval` + `approval_id` + `--wait`).

### T5 — NiceGUI Frontend (Priority)
- [x] Global App Shell: Header (project, snapshot/verified pill, last run pill, quick search, live notification bell with pending badge, `READ-ONLY` badge), grouped Sidebar, Notification Drawer, and real-time Toast polling.
- [x] Comparative `DiffViewer` component (Side-by-Side Before/After, Unified, Raw JSON, policy relaxation and stale conflict alerts, visual separation between agent rationale and deterministic diff).
- [x] All 11 pages from [frontend-specifica.md](frontend-specifica.md):
  - Overview (`/`)
  - Approvals & Notifications (`/approvals`, `/approvals/{id}`)
  - Specifications Explorer (`/specs`, `/specs/{id}`)
  - Knowledge Graph Explorer (`/graph`)
  - Lean & Formal Explorer (`/lean`, `/lean/{id}`)
  - Code Bindings & Coverage (`/bindings`, `/bindings/{id}`)
  - Workflows & Tasks (`/workflows`, `/tasks/{id}`)
  - Instructions & Governance (`/instructions`)
  - Verification & Runs (`/verification`, `/runs/{id}`)
  - Unified Search (`/search`)
  - Documentation & Reports (`/docs`)

### T6 — Automated Verification
- [x] Unit and integration tests for IR, storage/FTS5, graph/governance, AST bindings, HITL approvals (including anti-stale conflict and workflow human gate), `spec run` (verifying tests run even when IR fails), CLI, and live HTTP rendering of all NiceGUI dashboard routes.

### T7 — Dogfooding on GroundControl Repository
- [x] Initialize `.spec/` and `AGENTS.md` on `GroundControl`.
- [x] Populate authoritative domains, protected specifications, constraints (including English-only language rule), decisions, instructions, workflows, and real Python code bindings.
- [x] Run `spec run` on `GroundControl`, verify `.spec/spec.lock`, and render generated documentation into `docs/generated/`.
