---
id: overview:agent-suggestions
category: overviews
snapshot: a0318c2a8064
summary: Firsthand AI-agent friction notes and improvement proposals.
---

[Back to Wiki Index](../../index.md)

# GroundControl — Agent Suggestions Report

> Generated deterministically from GroundControl IR | Snapshot: `a0318c2a8064`


Firsthand AI-agent DX friction notes and improvement proposals compiled from `.spec/`.

## Actionable Proposals in `/approvals` (14)

### APR-024 — [Suggestion/dx] Make static inspection resilient to Windows file contention (`pending`)

- **Observed Friction:** After R040, spec inspect failed in os.replace on B018.json with WinError 5, then passed on retry. Inspection rewrites binding files even on a verified snapshot.
- **Proposal:** Avoid unchanged binding writes in inspect and retry transient sharing errors with a bounded delay. Add a Windows regression test and preserve permanent permission errors.

### APR-023 — [Suggestion/workflow] Separate proposed tasks from active work (`approved`)

- **Observed Friction:** Tasks created for discussion appear as active in the dashboard and bootstrap even when implementation has not started. The three deferred proposals TSK-014 through TSK-016 illustrate the ambiguity.
- **Proposal:** Add a proposed state and explicit activation in CLI and dashboard. Show proposals separately from active work, allow deferral of untouched tasks with history preserved and keep existing approval gates on activation.
- **Resolution:** `approved` (implement) — No note

### APR-022 — [Suggestion/ui] Keep dashboard connections responsive during slow overview reads (`approved`)

- **Observed Friction:** On this repository overview takes several seconds. Adding two seconds to each status call during a read-only browser check triggered the reconnect banner. The normal route loaded successfully.
- **Proposal:** Batch graph policy resolution and reuse per-request status and coverage. Move slow read-only work off the NiceGUI event loop, and verify delayed routes with a real browser heartbeat test.
- **Resolution:** `approved` (implement) — No note

### APR-021 — [Suggestion/workflow] Capture requirement changes after the specification stage (`approved`)

- **Observed Friction:** Returning from verification to implementation allowed a new route-specific loading requirement to enter code before the affected SDD specification was updated.
- **Proposal:** Support a requirement-change checkpoint from implementation and verification. Record the new requirement, linked spec revision, acceptance scenario and test before resuming implementation. Keep editorial fixes separate and preserve approval gates.
- **Resolution:** `approved` (implement) — No note

### APR-020 — [Suggestion/testing] Track verification inputs separately from the semantic snapshot (`approved`)

- **Observed Friction:** Editing tests/test_lean_conformance.py alone leaves the snapshot used by is_verified unchanged.
- **Proposal:** Record a verification digest covering test sources, runner configuration and dependency locks. Mark verification stale when it changes while preserving the semantic snapshot.
- **Resolution:** `approved` (implement) — No note

### APR-019 — [Suggestion/testing] Require evidence for conformance results (`approved`)

- **Observed Friction:** Compiler._check_conformance returns aggregate test status when a differential node exists, even if its tests were skipped.
- **Proposal:** Match active test paths to executed pytest cases and report missing or skipped evidence separately. Add a regression with a skipped T001 and a passing unrelated test.
- **Resolution:** `approved` (implement) — No note

### APR-017 — [Suggestion/dx] Add --lean-theorem to spec formal create and add spec bindings remove (`approved`)

- **Observed Friction:** During TSK-006, spec formal create did not accept --lean-theorem (causing newly created protected theorem nodes to miss lean_theorem and require a follow-up HITL approval), and spec bindings had no remove subcommand to clean up candidate bindings created during spec_compile_red.
- **Proposal:** Add --lean-theorem to spec formal create (auto-validating the theorem exists in the target .lean file) and add spec bindings remove <BINDING_ID> respecting governance policy.
- **Resolution:** `approved` (implement) — No note

### APR-014 — [Suggestion/workflow] Add spec workflow tasks subcommand to list active and historical tasks (`approved`)

- **Observed Friction:** While working intensively through T001 and T002, spec workflow list only returns workflow definitions and there is no dedicated spec workflow tasks command to list active/completed/blocked tasks with their current stages.
- **Proposal:** Add spec workflow tasks [--state active|blocked_on_approval|completed|cancelled] to cli/commands/workflow.py returning compact task summaries.
- **Resolution:** `approved` (implement) — No note

### APR-013 — [Suggestion/cli] Disambiguate workflow task ID prefix (TSK-) from test node ID prefix (T) (`approved`)

- **Observed Friction:** Starting the very first workflow task (`spec workflow start`) crashed `SearchIndex.rebuild()` with `UNIQUE constraint failed: entities.id` because both `NodeKind.test` and `TaskRecord` generate `T001`.
- **Proposal:** Keep composite `(entity_type, id)` primary key in `SearchIndex` AND consider migrating new workflow task IDs to `TSK-001` so humans and agents never confuse test node `T001` with task `T001` in logs or UI.
- **Resolution:** `approved` (implement) — No note

### APR-005 — [Suggestion/docs] Surface LLM Wiki staleness indicator in spec status and spec audit (`approved`)

- **Observed Friction:** Modifying .spec/ nodes or workflows leaves docs/wiki/ snapshot metadata stale until an agent remembers to run 'spec wiki compile' manually.
- **Proposal:** Report a lightweight 'wiki_stale_pages' count in 'spec status' (and optionally support '--compile-wiki' on 'spec run') so agents never leave docs/wiki/ out of sync.
- **Resolution:** `approved` (implement) — No note

### APR-004 — [Suggestion/cli] Expose canonical enum values in spec schema --kind enums (`approved`)

- **Observed Friction:** Agents writing scripts or CLI calls had to probe enum definitions to discover valid values (e.g. EdgeType 'applies_to' vs 'relates_to', InstructionPriority 'suggestion' vs 'recommended').
- **Proposal:** Add 'spec schema --kind enums' returning all valid enum values for NodeKind, EdgeType, PolicyMode, InstructionPriority, and ApprovalCategory in one JSON call.
- **Resolution:** `approved` (implement) — No note

### APR-003 — [Suggestion/dx] Add bulk binding helper (spec coverage --suggest / spec bind --from-file) (`approved`)

- **Observed Friction:** With required_coverage_paths enforcing 100% Spec-to-Code coverage, adding several public functions/classes requires repetitive one-by-one 'spec bind' invocations.
- **Proposal:** Add a '--suggest' flag to 'spec coverage' emitting ready-to-run 'spec bind' commands (and/or 'spec bind --module <path> --spec <ID>') to accelerate 100% coverage compliance.
- **Resolution:** `approved` (implement) — No note

### APR-002 — [Suggestion/ui] Key dashboard asset cache by file mtime for live CSS/JS reload (`approved`)

- **Observed Friction:** assets/loader.py uses unbounded @lru_cache, so editing CSS/JS/HTML assets requires restarting a running 'spec dashboard' server before changes appear in the browser.
- **Proposal:** Cache assets by (file_path, stat().st_mtime_ns) so browser refreshes immediately pick up updated stylesheets and scripts without restarting the server.
- **Resolution:** `approved` (implement) — No note

### APR-001 — [Suggestion/cli] Add inline --patch JSON option to spec node update (`approved`)

- **Observed Friction:** Agents routinely attempt 'spec node update <ID> --patch {...}' and must fall back to creating temporary JSON files on disk, which adds friction on Windows PowerShell.
- **Proposal:** Support an inline '--patch <JSON>' option on 'spec node update' (and '--ops <JSON>' on 'spec apply') in addition to '--file' and stdin.
- **Resolution:** `approved` (implement) — No note

