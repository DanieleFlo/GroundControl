---
id: overview:agent-suggestions
category: overviews
summary: Firsthand AI-agent friction notes and improvement proposals.
---

[Back to Wiki Index](../../index.md)

# GroundControl — Agent Suggestions Report

> Generated deterministically from GroundControl IR


Firsthand AI-agent DX friction notes and improvement proposals compiled from `.spec/`.

**Chapters**

- L61-65 ~130 tok APR-116 — [Suggestion/dx] Feature workflow tells agents to run a removed command (`approved`) — Observed Friction: BROWSER_RED_INSTRUCTION in src/groundcontrol/services/workflows.py…
- L67-71 ~124 tok APR-113 — [Suggestion/dx] Distinguish complexity and traceability diagnostics (`approved`) — Observed Friction: While mapping spec run in FLW-0001, I found that…
- L73-77 ~139 tok APR-102 — [Suggestion/testing] Report custom Lean axioms and ignore sorry in comments (`approved`) — Observed Friction: S014 lists E303 (custom axiom violation), but no code emits it: a file…
- L79-83 ~144 tok APR-101 — [Suggestion/workflow] Gate the removal of a parent_of edge below a protected specification (`approved`) — Observed Friction: spec edge remove deletes any edge without approval. Removing the…
- L85-89 ~151 tok APR-099 — [Suggestion/dx] Create nothing when spec formal create fails on a link (`approved`) — Observed Friction: spec formal create with --parent FM011 failed with "Source node…
- L91-95 ~169 tok APR-095 — [Suggestion/dx] Browser regression script for explorers fails on the committed version (`approved`) — Observed Friction: tests/live_explorers.py fails 3 of 4 checks on commit 9857952, before…
- L97-101 ~139 tok APR-093 — [Suggestion/dx] Reject unknown top-level keys in spec node update patches (`approved`) — Observed Friction: spec node update S044 --file patch.json with requirements at the top…
- L103-107 ~140 tok APR-088 — [Suggestion/dx] Mix soft color tokens in a hue-safe color space (`approved`) — Observed Friction: In the Light theme the derived soft tokens use color-mix(in oklch)…
- L109-113 ~122 tok APR-087 — [Suggestion/dx] Return exit code 3 from spec node update when approval is pending (`approved`) — Observed Friction: spec node update S054 queued APR-083 with status pending_approval but…
- L115-119 ~101 tok APR-082 — [Suggestion/cli] Return exit code 4 from failed spec run (`approved`) — Observed Friction: S008 REQ-02 and the CLI contract require exit code 4 for verification…
- L121-125 ~144 tok APR-081 — [Suggestion/cli] Route console scripts through main() so S055 takes effect (`approved`) — Observed Friction: pyproject.toml maps the spec and groundcontrol console scripts to…
- L127-131 ~148 tok APR-079 — [Suggestion/dx] Disable Click windows_expand_args in spec CLI entrypoint (`approved`) — Observed Friction: On Windows, Click defaults to windows_expand_args=True so 'spec ignore…
- L133-137 ~184 tok APR-072 — [Suggestion/dx] Fix empty approval diff when using spec node update --replace-payload (`approved`) — Observed Friction: When running spec node update S021 --file patch_S021.json…
- L139-143 ~136 tok APR-042 — [Suggestion/dx] Avoid drawer JavaScript timeout during rapid route navigation (`approved`) — Observed Friction: The live explorer browser suite passed all scenarios, but NiceGUI…
- L145-149 ~172 tok APR-041 — [Suggestion/dx] Keep approved but unimplemented suggestions out of active grounding gates (`rejected`) — Observed Friction: Approving APR-034 through APR-039 created S045-S050 as active…
- L151-155 ~150 tok APR-039 — [Suggestion/dx] Make CLI JSON reliably UTF-8 on Windows (`approved`) — Observed Friction: On Windows, redirected spec wiki read S007 and S021 failed with…
- L157-161 ~115 tok APR-038 — [Suggestion/dx] Make transient wiki compilation failures easier to diagnose (`approved`) — Observed Friction: An initial wiki compile failed with 115 stale pages after a…
- L163-167 ~103 tok APR-037 — [Suggestion/dx] Support red-phase checks for frontend-only edits (`approved`) — Observed Friction: The static checker binds Python symbols but cannot detect missing…
- L169-173 ~102 tok APR-036 — [Suggestion/dx] Use named fields for shared dashboard navigation (`approved`) — Observed Friction: Adding the responsive drawer to the navigation tuple broke the error…
- L175-179 ~102 tok APR-035 — [Suggestion/dx] Keep mobile content accessible when opening the dashboard (`approved`) — Observed Friction: At 390px a reload opens the global navigation drawer on top of Todo…
- L181-185 ~111 tok APR-034 — [Suggestion/dx] Document a Windows fallback for verification without uv cache writes (`approved`) — Observed Friction: uv run --no-sync failed on the sandbox interpreter cache with Access…
- L187-191 ~101 tok APR-033 — [Suggestion/dx] Show a focused Todo summary for annotated images (`rejected`) — Observed Friction: TD-0001 expands thousands of pen coordinates and edit events in todo…
- L193-197 ~117 tok APR-029 — [Suggestion/dx] Keep the last complete wiki when page generation is interrupted (`approved`) — Observed Friction: Wiki compilation stopped on a Windows write error for THM020 during…
- L199-203 ~101 tok APR-028 — [Suggestion/dx] Exercise real graph canvas dimensions in browser tests (`approved`) — Observed Friction: Existing tests verify named nodes but miss clipped content when the…
- L205-209 ~136 tok APR-027 — [Suggestion/dx] Detect lost requirements during specification migrations (`approved`) — Observed Friction: S007 revision 6 required readable Title (ID) labels. The SDD migration…
- L211-215 ~113 tok APR-026 — [Suggestion/dx] Make snapshot verification portable across Git line endings (`approved`) — Observed Friction: The identical dev tree produces a0318c2a8064 locally and 968e2b6b45ac…
- L217-221 ~131 tok APR-024 — [Suggestion/dx] Make static inspection resilient to Windows file contention (`approved`) — Observed Friction: After R040, spec inspect failed in os.replace on B018.json with…
- L223-227 ~149 tok APR-023 — [Suggestion/workflow] Separate proposed tasks from active work (`approved`) — Observed Friction: Tasks created for discussion appear as active in the dashboard and…
- L229-233 ~145 tok APR-022 — [Suggestion/ui] Keep dashboard connections responsive during slow overview reads (`approved`) — Observed Friction: On this repository overview takes several seconds. Adding two seconds…
- L235-239 ~151 tok APR-021 — [Suggestion/workflow] Capture requirement changes after the specification stage (`approved`) — Observed Friction: Returning from verification to implementation allowed a new…
- L241-245 ~118 tok APR-020 — [Suggestion/testing] Track verification inputs separately from the semantic snapshot (`approved`) — Observed Friction: Editing tests/test_lean_conformance.py alone leaves the snapshot used…
- L247-251 ~117 tok APR-019 — [Suggestion/testing] Require evidence for conformance results (`approved`) — Observed Friction: Compiler._check_conformance returns aggregate test status when a…
- L253-257 ~165 tok APR-017 — [Suggestion/dx] Add --lean-theorem to spec formal create and add spec bindings remove (`approved`) — Observed Friction: During TSK-006, spec formal create did not accept --lean-theorem…
- L259-263 ~144 tok APR-014 — [Suggestion/workflow] Add spec workflow tasks subcommand to list active and historical tasks (`approved`) — Observed Friction: While working intensively through T001 and T002, spec workflow list…
- L265-269 ~154 tok APR-013 — [Suggestion/cli] Disambiguate workflow task ID prefix (TSK-) from test node ID prefix (T) (`approved`) — Observed Friction: Starting the very first workflow task (spec workflow start) crashed…
- L271-275 ~127 tok APR-005 — [Suggestion/docs] Surface LLM Wiki staleness indicator in spec status and spec audit (`approved`) — Observed Friction: Modifying .spec/ nodes or workflows leaves docs/wiki/ snapshot…
- L277-281 ~135 tok APR-004 — [Suggestion/cli] Expose canonical enum values in spec schema --kind enums (`approved`) — Observed Friction: Agents writing scripts or CLI calls had to probe enum definitions to…
- L283-287 ~136 tok APR-003 — [Suggestion/dx] Add bulk binding helper (spec coverage --suggest / spec bind --from-file) (`approved`) — Observed Friction: With required_coverage_paths enforcing 100% Spec-to-Code coverage…
- L289-293 ~129 tok APR-002 — [Suggestion/ui] Key dashboard asset cache by file mtime for live CSS/JS reload (`approved`) — Observed Friction: assets/loader.py uses unbounded @lru_cache, so editing CSS/JS/HTML…
- L295-299 ~122 tok APR-001 — [Suggestion/cli] Add inline --patch JSON option to spec node update (`approved`) — Observed Friction: Agents routinely attempt 'spec node update <ID> --patch {...}' and…

## Actionable Proposals in `/approvals` (40)

### APR-116 — [Suggestion/dx] Feature workflow tells agents to run a removed command (`approved`)

- **Observed Friction:** BROWSER_RED_INSTRUCTION in src/groundcontrol/services/workflows.py, installed by spec init in every project, asks for 'spec workflow next --browser-red-evidence', but the spec workflow group only has list and show.
- **Proposal:** Describe how to record browser red evidence in the Todo plan, and update the stored feature workflow and its test.
- **Resolution:** `approved` (implement) — No note

### APR-113 — [Suggestion/dx] Distinguish complexity and traceability diagnostics (`approved`)

- **Observed Friction:** While mapping spec run in FLW-0001, I found that FILE_COMPLEXITY_EXCEEDED and UNTRACKED_CODE_OR_SPEC_CHANGE both emit E504. The code alone cannot identify the failing check.
- **Proposal:** Keep E504 for Todo traceability, assign file complexity a distinct unused diagnostic code, and verify both cases with a regression test.
- **Resolution:** `approved` (implement) — No note

### APR-102 — [Suggestion/testing] Report custom Lean axioms and ignore sorry in comments (`approved`)

- **Observed Friction:** S014 lists E303 (custom axiom violation), but no code emits it: a file with 'axiom cheat : False' passes axiom_policy. The word sorry inside a Lean comment is reported as an incomplete proof (both reproduced in audit AUD-0001).
- **Proposal:** Define which axioms are allowed, emit E303 for any other axiom declaration in formal files, and skip comments when searching for sorry.
- **Resolution:** `approved` (implement) — No note

### APR-101 — [Suggestion/workflow] Gate the removal of a parent_of edge below a protected specification (`approved`)

- **Observed Friction:** spec edge remove deletes any edge without approval. Removing the parent_of edge from an immutable parent changes the child's effective policy from immutable to mutable, so the approval gate can be bypassed (reproduced in audit AUD-0001).
- **Proposal:** Queue an approval when removing an edge would relax the effective policy of its target, and apply the removal only after approval.
- **Resolution:** `approved` (implement) — No note

### APR-099 — [Suggestion/dx] Create nothing when spec formal create fails on a link (`approved`)

- **Observed Friction:** spec formal create with --parent FM011 failed with "Source node 'FM011' not found", but it had already saved the theorem node without its links. Running it again then fails with "already exists", and the links must be added one by one with spec edge add.
- **Proposal:** Check the parent, --formalizes and --depends-on targets before saving, so that a failed command leaves no node, as spec node create --dry-run already previews.
- **Resolution:** `approved` (implement) — No note

### APR-095 — [Suggestion/dx] Browser regression script for explorers fails on the committed version (`approved`)

- **Observed Friction:** tests/live_explorers.py fails 3 of 4 checks on commit 9857952, before TD-0013: fresh_mobile_navigation finds two 'Todos' texts, consistent_previews expects 8 preview links and finds 9, continuous_task_history expects workflow tasks in the Overview feed, which now lists Todos. pytest does not run this script, so nobody is told.
- **Proposal:** Update the three checks to the current Overview, and mention all live_*.py scripts in the commit_and_push workflow so that drift is noticed.
- **Resolution:** `approved` (implement) — No note

### APR-093 — [Suggestion/dx] Reject unknown top-level keys in spec node update patches (`approved`)

- **Observed Friction:** spec node update S044 --file patch.json with requirements at the top level instead of under payload returned ok, status applied and a new revision, with no warnings, but changed nothing. TD-0032 was closed with R29 missing from S044 as a result.
- **Proposal:** Fail with a clear error when a patch has unknown top-level keys, and do not create a revision when the diff is empty.
- **Resolution:** `approved` (implement) — No note

### APR-088 — [Suggestion/dx] Mix soft color tokens in a hue-safe color space (`approved`)

- **Observed Friction:** In the Light theme the derived soft tokens use color-mix(in oklch) with a white surface of hue 0, so browsers shift the hue: --gc-success-soft renders pink, as in the IN SYNC badge. The contrast audit does not notice because it interpolates in OKLab.
- **Proposal:** Use color-mix(in oklab) or (in srgb) for the soft and border tokens, and make the audit interpolate in the declared color space.
- **Resolution:** `approved` (implement) — No note

### APR-087 — [Suggestion/dx] Return exit code 3 from spec node update when approval is pending (`approved`)

- **Observed Friction:** spec node update S054 queued APR-083 with status pending_approval but exited 0, while the groundcontrol-workflow-hitl skill tells agents to detect gated changes through exit code 3.
- **Proposal:** Exit with code 3 from node update whenever the change is queued for approval, and cover it with a CLI test.
- **Resolution:** `approved` (implement) — No note

### APR-082 — [Suggestion/cli] Return exit code 4 from failed spec run (`approved`)

- **Observed Friction:** S008 REQ-02 and the CLI contract require exit code 4 for verification failure, but the run command in src/groundcontrol/cli/app.py raises typer.Exit(code=1).
- **Proposal:** The spec run command SHALL exit with code 4 when RunRecord.ok is false.
- **Resolution:** `approved` (implement) — No note

### APR-081 — [Suggestion/cli] Route console scripts through main() so S055 takes effect (`approved`)

- **Observed Friction:** pyproject.toml maps the spec and groundcontrol console scripts to groundcontrol.cli.app:app, which bypasses main() and its windows_expand_args=False. On Windows, spec wiki query "pyproj*" still receives pyproject.toml instead of the literal pattern.
- **Proposal:** The spec and groundcontrol console scripts SHALL target groundcontrol.cli.app:main so literal glob patterns reach commands unchanged.
- **Resolution:** `approved` (implement) — No note

### APR-079 — [Suggestion/dx] Disable Click windows_expand_args in spec CLI entrypoint (`approved`)

- **Observed Friction:** On Windows, Click defaults to windows_expand_args=True so 'spec ignore add --pattern src/.../**' expands the glob into matching file paths before Typer parses options, failing with 'Got unexpected extra argument(s)'.
- **Proposal:** Invoke Typer/Click with windows_expand_args=False in groundcontrol.cli.app.main() so literal glob patterns pass through unchanged to spec ignore add and other pattern-taking commands.
- **Resolution:** `approved` (implement) — No note

### APR-072 — [Suggestion/dx] Fix empty approval diff when using spec node update --replace-payload (`approved`)

- **Observed Friction:** When running spec node update S021 --file patch_S021.json --replace-payload, APR-071 stored the new REQ-04 and scenario in action.payload, but diff.entries[0].after was identical to before, hiding the change from the reviewer in /approvals. Also spec node update exited with code 0 instead of documented exit code 3 on pending_approval.
- **Proposal:** Ensure node.update diff generation reads the replacement payload without wrapping replace_payload inside payload, and return exit code 3 when status is pending_approval as documented in CLI specs.
- **Resolution:** `approved` (implement) — No note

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

