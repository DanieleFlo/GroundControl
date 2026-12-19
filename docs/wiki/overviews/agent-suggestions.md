---
id: overview:agent-suggestions
category: overviews
snapshot: 5e1269e7b7be
summary: Firsthand AI-agent friction notes and improvement proposals.
---

[Back to Wiki Index](../../index.md)

# GroundControl — Agent Suggestions Report

> Generated deterministically from GroundControl IR | Snapshot: `5e1269e7b7be`


Firsthand AI-agent DX friction notes and improvement proposals compiled from `.spec/`.

## Actionable Proposals in `/approvals` (27)

### APR-042 — [Suggestion/dx] Avoid drawer JavaScript timeout during rapid route navigation (`approved`)

- **Observed Friction:** The live explorer browser suite passed all scenarios, but NiceGUI occasionally logged a one-second drawer state JavaScript timeout while navigating between routes.
- **Proposal:** Reproduce with rapid desktop/mobile route changes and coordinate drawer initialization or cancellation with the connected-client lifecycle, keeping the accessible mobile menu behavior.
- **Resolution:** `approved` (implement) — No note

### APR-041 — [Suggestion/dx] Keep approved but unimplemented suggestions out of active grounding gates (`rejected`)

- **Observed Friction:** Approving APR-034 through APR-039 created S045-S050 as active specifications before implementation. This causes E502 and blocks unrelated verified tasks such as TSK-039 even when all candidate code bindings resolve.
- **Proposal:** Publish approved unimplemented suggestions as draft or proposed work with traceable workflow tasks, and promote the specifications to active when their code and formal grounding are ready. Keep active specifications subject to the existing full grounding gate.
- **Resolution:** `rejected` (-) — Rejected by user.

### APR-039 — [Suggestion/dx] Make CLI JSON reliably UTF-8 on Windows (`approved`)

- **Observed Friction:** On Windows, redirected spec wiki read S007 and S021 failed with UnicodeEncodeError in cli/output.py because cp1252 cannot encode arrows. Todo evidence also displayed corrupt accented characters.
- **Proposal:** Configure a UTF-8 JSON output boundary, preserve valid non-ASCII text in redirected output, and test Windows non-UTF-8 console or pipe encodings. Document a local virtual-environment invocation and encoding workaround for startup.
- **Resolution:** `approved` (implement) — No note

### APR-038 — [Suggestion/dx] Make transient wiki compilation failures easier to diagnose (`approved`)

- **Observed Friction:** An initial wiki compile failed with 115 stale pages after a specification edit. Repeating the same command succeeded without changes.
- **Proposal:** Keep a concise failure record with the snapshot, failed phase and cause so a successful retry does not obscure intermittent failures.
- **Resolution:** `approved` (implement) — No note

### APR-037 — [Suggestion/dx] Support red-phase checks for frontend-only edits (`approved`)

- **Observed Friction:** The static checker binds Python symbols but cannot detect missing browser gestures implemented entirely in JavaScript and CSS.
- **Proposal:** Let feature tasks record a failing browser scenario as compile-red evidence for frontend-only changes.
- **Resolution:** `approved` (implement) — No note

### APR-036 — [Suggestion/dx] Use named fields for shared dashboard navigation (`approved`)

- **Observed Friction:** Adding the responsive drawer to the navigation tuple broke the error renderer which unpacked three positions.
- **Proposal:** Use a named shell structure for both successful and failed route loads, covered by the existing failure-path tests.
- **Resolution:** `approved` (implement) — No note

### APR-035 — [Suggestion/dx] Keep mobile content accessible when opening the dashboard (`approved`)

- **Observed Friction:** At 390px a reload opens the global navigation drawer on top of Todo controls, preventing direct editing.
- **Proposal:** Start the drawer collapsed on narrow screens with a labeled menu toggle. Exercise fresh loads in browser tests.
- **Resolution:** `approved` (implement) — No note

### APR-034 — [Suggestion/dx] Document a Windows fallback for verification without uv cache writes (`approved`)

- **Observed Friction:** uv run --no-sync failed on the sandbox interpreter cache with Access denied despite a working project virtual environment.
- **Proposal:** Document running the project .venv executables directly or setting a writable UV_CACHE_DIR in the verification skill.
- **Resolution:** `approved` (implement) — No note

### APR-033 — [Suggestion/dx] Show a focused Todo summary for annotated images (`rejected`)

- **Observed Friction:** TD-0001 expands thousands of pen coordinates and edit events in todo show, obscuring the ordered captions.
- **Proposal:** Add a compact flag that preserves media paths, captions and pins while omitting stroke samples and event history.
- **Resolution:** `rejected` (-) — Rejected by user.

### APR-029 — [Suggestion/dx] Keep the last complete wiki when page generation is interrupted (`approved`)

- **Observed Friction:** Wiki compilation stopped on a Windows write error for THM020 during TSK-027, leaving a partially refreshed wiki until a successful retry.
- **Proposal:** Stage generated pages before publishing, report the failed page clearly and preserve previously valid documents on write failures.
- **Resolution:** `approved` (implement) — No note

### APR-028 — [Suggestion/dx] Exercise real graph canvas dimensions in browser tests (`approved`)

- **Observed Friction:** Existing tests verify named nodes but miss clipped content when the graph canvas stays 505px wide on a 430px viewport.
- **Proposal:** Add a resize assertion for the canvas and test navigable path persistence over multiple edges.
- **Resolution:** `approved` (implement) — No note

### APR-027 — [Suggestion/dx] Detect lost requirements during specification migrations (`approved`)

- **Observed Friction:** S007 revision 6 required readable Title (ID) labels. The SDD migration to revision 7 lost this constraint. The small graph test missed the ID-only branch above 16 nodes.
- **Proposal:** For schema migrations show removed clauses alongside their destination requirement IDs. Require an explicit rationale for unmatched clauses and flag missing boundary tests in review.
- **Resolution:** `approved` (implement) — No note

### APR-026 — [Suggestion/dx] Make snapshot verification portable across Git line endings (`approved`)

- **Observed Friction:** The identical dev tree produces a0318c2a8064 locally and 968e2b6b45ac in git archive due to CRLF conversion. This flags 94 stale wiki pages.
- **Proposal:** Normalize line endings for bound text and Lean files when hashing and add cross-platform snapshot regression tests.
- **Resolution:** `approved` (implement) — No note

### APR-024 — [Suggestion/dx] Make static inspection resilient to Windows file contention (`approved`)

- **Observed Friction:** After R040, spec inspect failed in os.replace on B018.json with WinError 5, then passed on retry. Inspection rewrites binding files even on a verified snapshot.
- **Proposal:** Avoid unchanged binding writes in inspect and retry transient sharing errors with a bounded delay. Add a Windows regression test and preserve permanent permission errors.
- **Resolution:** `approved` (implement) — No note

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

