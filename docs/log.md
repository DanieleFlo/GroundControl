# GroundControl Wiki Log

> Append-only chronological audit trail (`## [YYYY-MM-DD] action | Title`).

## [2026-12-14] ingest | GroundControl Technical Specification
- Raw source: raw/2026-12-14-groundcontrol-technical-specification.md
- Summary page: wiki/summaries/2026-12-14-groundcontrol-technical-specification.md
- Linked specs: PRJ001, DOM001, DOM002, S002, S003, S004

## [2026-12-14] ingest | Frontend Specification
- Raw source: raw/2026-12-14-frontend-specification.md
- Summary page: wiki/summaries/2026-12-14-frontend-specification.md
- Linked specs: S005, S006, S007, S010

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 107a7f830d3d
- Overviews: 6, Entities: 14, Concepts: 2, Comparisons: 2
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint FOUND 1 ISSUE(S)
- Pages checked: 26, Broken links: 1, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 508393d7e6ff
- Overviews: 6, Entities: 14, Concepts: 2, Comparisons: 2
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 26, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 3a4200f69bcd
- Overviews: 6, Entities: 14, Concepts: 2, Comparisons: 2
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 26, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] lint | Wiki lint FOUND 24 ISSUE(S)
- Pages checked: 26, Broken links: 0, Stale: 24, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 8dd216eae5aa
- Overviews: 6, Entities: 14, Concepts: 2, Comparisons: 2
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 8dda0d9274db
- Overviews: 6, Entities: 14, Concepts: 2, Comparisons: 2
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 26, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot dccca6d4a573
- Overviews: 6, Entities: 19, Concepts: 2, Comparisons: 3
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 32, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot acc6fe0bd538
- Overviews: 6, Entities: 23, Concepts: 2, Comparisons: 3
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 36, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot dd3d01695349
- Overviews: 6, Entities: 23, Concepts: 2, Comparisons: 3
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 36, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot c6a591d255fd
- Overviews: 6, Entities: 23, Concepts: 2, Comparisons: 3
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 36, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 4dd830739df2
- Overviews: 6, Entities: 23, Concepts: 2, Comparisons: 3
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 36, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 702a962589a3
- Overviews: 6, Entities: 24, Concepts: 2, Comparisons: 3
- Summaries preserved: 2, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 37, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] suggest | [cli] Add inline --patch JSON option to spec node update
- Problem: Agents routinely attempt 'spec node update <ID> --patch {...}' and must fall back to creating temporary JSON files on disk, which adds friction on Windows PowerShell.
- Proposal: Support an inline '--patch <JSON>' option on 'spec node update' (and '--ops <JSON>' on 'spec apply') in addition to '--file' and stdin.
- Delivery: pending_approval (APR-001)

## [2026-12-14] suggest | [ui] Key dashboard asset cache by file mtime for live CSS/JS reload
- Problem: assets/loader.py uses unbounded @lru_cache, so editing CSS/JS/HTML assets requires restarting a running 'spec dashboard' server before changes appear in the browser.
- Proposal: Cache assets by (file_path, stat().st_mtime_ns) so browser refreshes immediately pick up updated stylesheets and scripts without restarting the server.
- Delivery: pending_approval (APR-002)

## [2026-12-14] suggest | [dx] Add bulk binding helper (spec coverage --suggest / spec bind --from-file)
- Problem: With required_coverage_paths enforcing 100% Spec-to-Code coverage, adding several public functions/classes requires repetitive one-by-one 'spec bind' invocations.
- Proposal: Add a '--suggest' flag to 'spec coverage' emitting ready-to-run 'spec bind' commands (and/or 'spec bind --module <path> --spec <ID>') to accelerate 100% coverage compliance.
- Delivery: pending_approval (APR-003)

## [2026-12-14] suggest | [cli] Expose canonical enum values in spec schema --kind enums
- Problem: Agents writing scripts or CLI calls had to probe enum definitions to discover valid values (e.g. EdgeType 'applies_to' vs 'relates_to', InstructionPriority 'suggestion' vs 'recommended').
- Proposal: Add 'spec schema --kind enums' returning all valid enum values for NodeKind, EdgeType, PolicyMode, InstructionPriority, and ApprovalCategory in one JSON call.
- Delivery: pending_approval (APR-004)

## [2026-12-14] suggest | [docs] Surface LLM Wiki staleness indicator in spec status and spec audit
- Problem: Modifying .spec/ nodes or workflows leaves docs/wiki/ snapshot metadata stale until an agent remembers to run 'spec wiki compile' manually.
- Proposal: Report a lightweight 'wiki_stale_pages' count in 'spec status' (and optionally support '--compile-wiki' on 'spec run') so agents never leave docs/wiki/ out of sync.
- Delivery: pending_approval (APR-005)

## [2026-12-14] compile | Compiled LLM Wiki for snapshot e57c668f7988
- Overviews: 6, Entities: 25, Concepts: 2, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 39, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] ingest | Implementation Tasks
- Raw source: raw/2026-12-14-implementation-tasks.md
- Summary page: wiki/summaries/2026-12-14-implementation-tasks.md
- Linked specs: PRJ001, S007

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 9406c2f4157c
- Overviews: 7, Entities: 25, Concepts: 2, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (6509 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 40, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] lint | Wiki lint FOUND 37 ISSUE(S)
- Pages checked: 40, Broken links: 0, Stale: 37, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 57912f12e8a7
- Overviews: 7, Entities: 25, Concepts: 2, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (6509 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 40, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 01f98f5e9863
- Overviews: 7, Entities: 25, Concepts: 2, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (6509 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 40, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot c8523669e6fa
- Overviews: 7, Entities: 25, Concepts: 3, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (6904 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 41, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 77e2876436e8
- Overviews: 7, Entities: 25, Concepts: 3, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (6904 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 41, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 3240e1a98a7a
- Overviews: 7, Entities: 25, Concepts: 3, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (6904 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 41, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot efb503a8eb17
- Overviews: 7, Entities: 34, Concepts: 26, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (6904 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 73, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 3202ffa04175
- Overviews: 7, Entities: 34, Concepts: 26, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (6904 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 73, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 3202ffa04175
- Overviews: 7, Entities: 34, Concepts: 26, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (6904 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 73, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 73, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] suggest | [cli] Disambiguate workflow task ID prefix (TSK-) from test node ID prefix (T)
- Problem: Starting the very first workflow task (`spec workflow start`) crashed `SearchIndex.rebuild()` with `UNIQUE constraint failed: entities.id` because both `NodeKind.test` and `TaskRecord` generate `T001`.
- Proposal: Keep composite `(entity_type, id)` primary key in `SearchIndex` AND consider migrating new workflow task IDs to `TSK-001` so humans and agents never confuse test node `T001` with task `T001` in logs or UI.
- Delivery: pending_approval (APR-013)

## [2026-12-14] suggest | [workflow] Add spec workflow tasks subcommand to list active and historical tasks
- Problem: While working intensively through T001 and T002, spec workflow list only returns workflow definitions and there is no dedicated spec workflow tasks command to list active/completed/blocked tasks with their current stages.
- Proposal: Add spec workflow tasks [--state active|blocked_on_approval|completed|cancelled] to cli/commands/workflow.py returning compact task summaries.
- Delivery: pending_approval (APR-014)

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 8e9f2afbf8c1
- Overviews: 7, Entities: 36, Concepts: 28, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (7672 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 77, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot 0269d8954ab4
- Overviews: 7, Entities: 36, Concepts: 28, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (7672 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 77, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot c48c8fb7c074
- Overviews: 7, Entities: 36, Concepts: 28, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (7672 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 77, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-14] compile | Compiled LLM Wiki for snapshot c48c8fb7c074
- Overviews: 7, Entities: 36, Concepts: 28, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (7672 bytes)

## [2026-12-14] lint | Wiki lint PASSED
- Pages checked: 77, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot c46dae07dcb5
- Overviews: 7, Entities: 37, Concepts: 29, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (7672 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 79, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot dca1f1ef4fad
- Overviews: 7, Entities: 37, Concepts: 29, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (7672 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 79, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot 549882b182f6
- Overviews: 7, Entities: 38, Concepts: 30, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (7672 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 81, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] suggest | [dx] Add --lean-theorem to spec formal create and add spec bindings remove
- Problem: During TSK-006, spec formal create did not accept --lean-theorem (causing newly created protected theorem nodes to miss lean_theorem and require a follow-up HITL approval), and spec bindings had no remove subcommand to clean up candidate bindings created during spec_compile_red.
- Proposal: Add --lean-theorem to spec formal create (auto-validating the theorem exists in the target .lean file) and add spec bindings remove <BINDING_ID> respecting governance policy.
- Delivery: pending_approval (APR-017)

## [2026-12-15] compile | Compiled LLM Wiki for snapshot 1c95cda47f8b
- Overviews: 7, Entities: 39, Concepts: 31, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11144 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 83, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot aa4d5ef1f110
- Overviews: 7, Entities: 40, Concepts: 32, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11144 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 85, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot 66a2cc23d0f0
- Overviews: 7, Entities: 40, Concepts: 32, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11144 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 85, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot a617dca37a71
- Overviews: 7, Entities: 40, Concepts: 32, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11144 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 85, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] suggest | [testing] Require evidence for conformance results
- Problem: Compiler._check_conformance returns aggregate test status when a differential node exists, even if its tests were skipped.
- Proposal: Match active test paths to executed pytest cases and report missing or skipped evidence separately. Add a regression with a skipped T001 and a passing unrelated test.
- Delivery: pending_approval (APR-019)

## [2026-12-15] suggest | [testing] Track verification inputs separately from the semantic snapshot
- Problem: Editing tests/test_lean_conformance.py alone leaves the snapshot used by is_verified unchanged.
- Proposal: Record a verification digest covering test sources, runner configuration and dependency locks. Mark verification stale when it changes while preserving the semantic snapshot.
- Delivery: pending_approval (APR-020)

## [2026-12-15] compile | Compiled LLM Wiki for snapshot 5203864ccb18
- Overviews: 7, Entities: 42, Concepts: 36, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11144 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 91, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] suggest | [workflow] Capture requirement changes after the specification stage
- Problem: Returning from verification to implementation allowed a new route-specific loading requirement to enter code before the affected SDD specification was updated.
- Proposal: Support a requirement-change checkpoint from implementation and verification. Record the new requirement, linked spec revision, acceptance scenario and test before resuming implementation. Keep editorial fixes separate and preserve approval gates.
- Delivery: pending_approval (APR-021)

## [2026-12-15] compile | Compiled LLM Wiki for snapshot a0b9d3675f37
- Overviews: 7, Entities: 43, Concepts: 36, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11144 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 92, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot afc6b1748156
- Overviews: 7, Entities: 43, Concepts: 36, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11144 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 92, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] suggest | [ui] Keep dashboard connections responsive during slow overview reads
- Problem: On this repository overview takes several seconds. Adding two seconds to each status call during a read-only browser check triggered the reconnect banner. The normal route loaded successfully.
- Proposal: Batch graph policy resolution and reuse per-request status and coverage. Move slow read-only work off the NiceGUI event loop, and verify delayed routes with a real browser heartbeat test.
- Delivery: pending_approval (APR-022)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 92, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot 643674fa67b5
- Overviews: 7, Entities: 45, Concepts: 37, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11144 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 95, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 95, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 95, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] suggest | [workflow] Separate proposed tasks from active work
- Problem: Tasks created for discussion appear as active in the dashboard and bootstrap even when implementation has not started. The three deferred proposals TSK-014 through TSK-016 illustrate the ambiguity.
- Proposal: Add a proposed state and explicit activation in CLI and dashboard. Show proposals separately from active work, allow deferral of untouched tasks with history preserved and keep existing approval gates on activation.
- Delivery: pending_approval (APR-023)

## [2026-12-15] compile | Compiled LLM Wiki for snapshot c19df4808ed8
- Overviews: 7, Entities: 46, Concepts: 38, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11144 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 97, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] suggest | [dx] Make static inspection resilient to Windows file contention
- Problem: After R040, spec inspect failed in os.replace on B018.json with WinError 5, then passed on retry. Inspection rewrites binding files even on a verified snapshot.
- Proposal: Avoid unchanged binding writes in inspect and retry transient sharing errors with a bounded delay. Add a Windows regression test and preserve permanent permission errors.
- Delivery: pending_approval (APR-024)

## [2026-12-15] compile | Compiled LLM Wiki for snapshot a0318c2a8064
- Overviews: 7, Entities: 46, Concepts: 38, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11033 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 97, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 97, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] suggest | [dx] Make snapshot verification portable across Git line endings
- Problem: The identical dev tree produces a0318c2a8064 locally and 968e2b6b45ac in git archive due to CRLF conversion. This flags 94 stale wiki pages.
- Proposal: Normalize line endings for bound text and Lean files when hashing and add cross-platform snapshot regression tests.
- Delivery: pending_approval (APR-026)

## [2026-12-15] suggest | [dx] Detect lost requirements during specification migrations
- Problem: S007 revision 6 required readable Title (ID) labels. The SDD migration to revision 7 lost this constraint. The small graph test missed the ID-only branch above 16 nodes.
- Proposal: For schema migrations show removed clauses alongside their destination requirement IDs. Require an explicit rationale for unmatched clauses and flag missing boundary tests in review.
- Delivery: pending_approval (APR-027)

## [2026-12-15] compile | Compiled LLM Wiki for snapshot 1686da486e45
- Overviews: 7, Entities: 49, Concepts: 41, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11033 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 103, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 103, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] suggest | [dx] Exercise real graph canvas dimensions in browser tests
- Problem: Existing tests verify named nodes but miss clipped content when the graph canvas stays 505px wide on a 430px viewport.
- Proposal: Add a resize assertion for the canvas and test navigable path persistence over multiple edges.
- Delivery: pending_approval (APR-028)

## [2026-12-15] lint | Wiki lint FOUND 22 ISSUE(S)
- Pages checked: 104, Broken links: 2, Stale: 19, Unindexed: 1, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot 566e81967a73
- Overviews: 7, Entities: 50, Concepts: 42, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11033 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 105, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] suggest | [dx] Keep the last complete wiki when page generation is interrupted
- Problem: Wiki compilation stopped on a Windows write error for THM020 during TSK-027, leaving a partially refreshed wiki until a successful retry.
- Proposal: Stage generated pages before publishing, report the failed page clearly and preserve previously valid documents on write failures.
- Delivery: pending_approval (APR-029)

## [2026-12-15] compile | Compiled LLM Wiki for snapshot 3e0f08e79c1a
- Overviews: 7, Entities: 51, Concepts: 43, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11033 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 107, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot 3e0f08e79c1a
- Overviews: 7, Entities: 51, Concepts: 43, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11033 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 107, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-15] compile | Compiled LLM Wiki for snapshot 2c32f2508d12
- Overviews: 7, Entities: 54, Concepts: 46, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11033 bytes)

## [2026-12-15] lint | Wiki lint PASSED
- Pages checked: 113, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-16] lint | Wiki lint PASSED
- Pages checked: 113, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-16] compile | Compiled LLM Wiki for snapshot afe769bc666e
- Overviews: 7, Entities: 55, Concepts: 47, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-16] lint | Wiki lint PASSED
- Pages checked: 115, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-16] compile | Compiled LLM Wiki for snapshot afe769bc666e
- Overviews: 7, Entities: 55, Concepts: 47, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-16] lint | Wiki lint PASSED
- Pages checked: 115, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-16] suggest | [dx] Show a focused Todo summary for annotated images
- Problem: TD-0001 expands thousands of pen coordinates and edit events in todo show, obscuring the ordered captions.
- Proposal: Add a compact flag that preserves media paths, captions and pins while omitting stroke samples and event history.
- Delivery: pending_approval (APR-033)

## [2026-12-16] compile | Compiled LLM Wiki for snapshot b0aaeef22f8e
- Overviews: 7, Entities: 55, Concepts: 48, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-16] lint | Wiki lint PASSED
- Pages checked: 116, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-16] suggest | [dx] Document a Windows fallback for verification without uv cache writes
- Problem: uv run --no-sync failed on the sandbox interpreter cache with Access denied despite a working project virtual environment.
- Proposal: Document running the project .venv executables directly or setting a writable UV_CACHE_DIR in the verification skill.
- Delivery: pending_approval (APR-034)

## [2026-12-16] lint | Wiki lint PASSED
- Pages checked: 116, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] suggest | [dx] Keep mobile content accessible when opening the dashboard
- Problem: At 390px a reload opens the global navigation drawer on top of Todo controls, preventing direct editing.
- Proposal: Start the drawer collapsed on narrow screens with a labeled menu toggle. Exercise fresh loads in browser tests.
- Delivery: pending_approval (APR-035)

## [2026-12-17] compile | Compiled LLM Wiki for snapshot 1785dc989bfe
- Overviews: 7, Entities: 55, Concepts: 49, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 117, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] suggest | [dx] Use named fields for shared dashboard navigation
- Problem: Adding the responsive drawer to the navigation tuple broke the error renderer which unpacked three positions.
- Proposal: Use a named shell structure for both successful and failed route loads, covered by the existing failure-path tests.
- Delivery: pending_approval (APR-036)

## [2026-12-17] compile | Compiled LLM Wiki for snapshot ffbe35f28850
- Overviews: 7, Entities: 55, Concepts: 49, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 117, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 117, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] suggest | [dx] Support red-phase checks for frontend-only edits
- Problem: The static checker binds Python symbols but cannot detect missing browser gestures implemented entirely in JavaScript and CSS.
- Proposal: Let feature tasks record a failing browser scenario as compile-red evidence for frontend-only changes.
- Delivery: pending_approval (APR-037)

## [2026-12-17] compile | Compiled LLM Wiki for snapshot cac80190f419
- Overviews: 7, Entities: 55, Concepts: 50, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 118, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 118, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] compile | Compiled LLM Wiki for snapshot 1fd970442163
- Overviews: 7, Entities: 55, Concepts: 50, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 118, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 118, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] compile | Compiled LLM Wiki for snapshot 1fd970442163
- Overviews: 7, Entities: 55, Concepts: 50, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 118, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 118, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] lint | Wiki lint FOUND 115 ISSUE(S)
- Pages checked: 118, Broken links: 0, Stale: 115, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] lint | Wiki lint FOUND 115 ISSUE(S)
- Pages checked: 118, Broken links: 0, Stale: 115, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] compile | Compiled LLM Wiki for snapshot 830e6084a785
- Overviews: 7, Entities: 55, Concepts: 50, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 118, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] suggest | [dx] Make transient wiki compilation failures easier to diagnose
- Problem: An initial wiki compile failed with 115 stale pages after a specification edit. Repeating the same command succeeded without changes.
- Proposal: Keep a concise failure record with the snapshot, failed phase and cause so a successful retry does not obscure intermittent failures.
- Delivery: pending_approval (APR-038)

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 118, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] compile | Compiled LLM Wiki for snapshot ff3a22419cc3
- Overviews: 7, Entities: 55, Concepts: 50, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 118, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 118, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-17] suggest | [dx] Make CLI JSON reliably UTF-8 on Windows
- Problem: On Windows, redirected spec wiki read S007 and S021 failed with UnicodeEncodeError in cli/output.py because cp1252 cannot encode arrows. Todo evidence also displayed corrupt accented characters.
- Proposal: Configure a UTF-8 JSON output boundary, preserve valid non-ASCII text in redirected output, and test Windows non-UTF-8 console or pipe encodings. Document a local virtual-environment invocation and encoding workaround for startup.
- Delivery: pending_approval (APR-039)

## [2026-12-17] suggest | [dx] Keep approved but unimplemented suggestions out of active grounding gates
- Problem: Approving APR-034 through APR-039 created S045-S050 as active specifications before implementation. This causes E502 and blocks unrelated verified tasks such as TSK-039 even when all candidate code bindings resolve.
- Proposal: Publish approved unimplemented suggestions as draft or proposed work with traceable workflow tasks, and promote the specifications to active when their code and formal grounding are ready. Keep active specifications subject to the existing full grounding gate.
- Delivery: pending_approval (APR-041)

## [2026-12-17] compile | Compiled LLM Wiki for snapshot 14f98187ef32
- Overviews: 7, Entities: 61, Concepts: 50, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-17] lint | Wiki lint PASSED
- Pages checked: 124, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] compile | Compiled LLM Wiki for snapshot fb19f5cba1d5
- Overviews: 7, Entities: 61, Concepts: 56, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 130, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] compile | Compiled LLM Wiki for snapshot fb19f5cba1d5
- Overviews: 7, Entities: 61, Concepts: 56, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 130, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] compile | Compiled LLM Wiki for snapshot 2a5a0504705e
- Overviews: 7, Entities: 61, Concepts: 56, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 130, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] compile | Compiled LLM Wiki for snapshot 2a5a0504705e
- Overviews: 7, Entities: 61, Concepts: 56, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 130, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] compile | Compiled LLM Wiki for snapshot c914e33768b2
- Overviews: 7, Entities: 62, Concepts: 57, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 132, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] suggest | [dx] Avoid drawer JavaScript timeout during rapid route navigation
- Problem: The live explorer browser suite passed all scenarios, but NiceGUI occasionally logged a one-second drawer state JavaScript timeout while navigating between routes.
- Proposal: Reproduce with rapid desktop/mobile route changes and coordinate drawer initialization or cancellation with the connected-client lifecycle, keeping the accessible mobile menu behavior.
- Delivery: pending_approval (APR-042)

## [2026-12-19] compile | Compiled LLM Wiki for snapshot 5e1269e7b7be
- Overviews: 7, Entities: 63, Concepts: 58, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 134, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] compile | Compiled LLM Wiki for snapshot 5e1269e7b7be
- Overviews: 7, Entities: 63, Concepts: 58, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 134, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] compile | Compiled LLM Wiki for snapshot 5e1269e7b7be
- Overviews: 7, Entities: 63, Concepts: 58, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 134, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] compile | Compiled LLM Wiki for snapshot 5e1269e7b7be
- Overviews: 7, Entities: 63, Concepts: 58, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 134, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] compile | Compiled LLM Wiki for snapshot 2ced834c1458
- Overviews: 7, Entities: 63, Concepts: 59, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 135, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-19] compile | Compiled LLM Wiki for snapshot 2ced834c1458
- Overviews: 7, Entities: 63, Concepts: 59, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11309 bytes)

## [2026-12-19] lint | Wiki lint PASSED
- Pages checked: 135, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-27] compile | Compiled LLM Wiki for snapshot 977be98ca0c8
- Overviews: 7, Entities: 62, Concepts: 58, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 2
- Generated AGENTS.md (11309 bytes)

## [2026-12-27] lint | Wiki lint PASSED
- Pages checked: 133, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-27] compile | Compiled LLM Wiki for snapshot 04fd7057f42d
- Overviews: 7, Entities: 62, Concepts: 58, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11034 bytes)

## [2026-12-27] lint | Wiki lint PASSED
- Pages checked: 133, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 35588369b913
- Overviews: 7, Entities: 62, Concepts: 58, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11034 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 133, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 47fc5a49c908
- Overviews: 7, Entities: 62, Concepts: 58, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11034 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 133, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot f0ddb7c8e1b9
- Overviews: 7, Entities: 62, Concepts: 58, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 1
- Generated AGENTS.md (11034 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 133, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 790428fd3dc3
- Overviews: 7, Entities: 62, Concepts: 59, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11311 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 134, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 983942dc7f71
- Overviews: 7, Entities: 62, Concepts: 60, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11403 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 135, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot d3d9068192e0
- Overviews: 7, Entities: 62, Concepts: 60, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11403 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 135, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] suggest | [dx] Fix empty approval diff when using spec node update --replace-payload
- Problem: When running spec node update S021 --file patch_S021.json --replace-payload, APR-071 stored the new REQ-04 and scenario in action.payload, but diff.entries[0].after was identical to before, hiding the change from the reviewer in /approvals. Also spec node update exited with code 0 instead of documented exit code 3 on pending_approval.
- Proposal: Ensure node.update diff generation reads the replacement payload without wrapping replace_payload inside payload, and return exit code 3 when status is pending_approval as documented in CLI specs.
- Delivery: pending_approval (APR-072)

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 14d2c98f9fa5
- Overviews: 7, Entities: 63, Concepts: 60, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11403 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 136, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile_failed | Failed LLM Wiki compile for snapshot f760efc649fc
- Phase: publish
- Cause: OSError: Cannot publish wiki page s008-machine-first-typer-cli.md: [WinError 5] Accesso negato: 'C:\\Users\\danie\\Desktop\\GroundControl\\docs\\.wiki-v6qi9oej\\entities\\s008-machine-first-typer-cli.md' -> 'C:\\Users\\danie\\Desktop\\GroundControl\\docs\\wiki\\entities\\s008-machine-first-typer-cli.md'

## [2026-12-28] lint | Wiki lint FOUND 134 ISSUE(S)
- Pages checked: 136, Broken links: 0, Stale: 133, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 006c7922c8fb
- Overviews: 7, Entities: 65, Concepts: 64, Comparisons: 3
- Summaries preserved: 3, Pruned stale pages: 0
- Generated AGENTS.md (11403 bytes)

## [2026-12-28] lint | Wiki lint FOUND 1 ISSUE(S)
- Pages checked: 142, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 006c7922c8fb
- Overviews: 7, Entities: 65, Concepts: 64, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11403 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 143, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] suggest | [dx] Disable Click windows_expand_args in spec CLI entrypoint
- Problem: On Windows, Click defaults to windows_expand_args=True so 'spec ignore add --pattern src/.../**' expands the glob into matching file paths before Typer parses options, failing with 'Got unexpected extra argument(s)'.
- Proposal: Invoke Typer/Click with windows_expand_args=False in groundcontrol.cli.app.main() so literal glob patterns pass through unchanged to spec ignore add and other pattern-taking commands.
- Delivery: pending_approval (APR-079)

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 9f4c20e98243
- Overviews: 7, Entities: 66, Concepts: 65, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 145, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot e5fcc0443bb1
- Overviews: 7, Entities: 66, Concepts: 66, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 146, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] lint | Wiki lint FOUND 142 ISSUE(S)
- Pages checked: 146, Broken links: 0, Stale: 142, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot a8f9e8a169be
- Overviews: 7, Entities: 66, Concepts: 66, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 146, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 146, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 146, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] suggest | [cli] Route console scripts through main() so S055 takes effect
- Problem: pyproject.toml maps the spec and groundcontrol console scripts to groundcontrol.cli.app:app, which bypasses main() and its windows_expand_args=False. On Windows, spec wiki query "pyproj*" still receives pyproject.toml instead of the literal pattern.
- Proposal: The spec and groundcontrol console scripts SHALL target groundcontrol.cli.app:main so literal glob patterns reach commands unchanged.
- Delivery: pending_approval (APR-081)

## [2026-12-28] suggest | [cli] Return exit code 4 from failed spec run
- Problem: S008 REQ-02 and the CLI contract require exit code 4 for verification failure, but the run command in src/groundcontrol/cli/app.py raises typer.Exit(code=1).
- Proposal: The spec run command SHALL exit with code 4 when RunRecord.ok is false.
- Delivery: pending_approval (APR-082)

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 7a52b538aa75
- Overviews: 7, Entities: 68, Concepts: 66, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 148, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 148, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 148, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] suggest | [dx] Return exit code 3 from spec node update when approval is pending
- Problem: spec node update S054 queued APR-083 with status pending_approval but exited 0, while the groundcontrol-workflow-hitl skill tells agents to detect gated changes through exit code 3.
- Proposal: Exit with code 3 from node update whenever the change is queued for approval, and cover it with a CLI test.
- Delivery: pending_approval (APR-087)

## [2026-12-28] suggest | [dx] Mix soft color tokens in a hue-safe color space
- Problem: In the Light theme the derived soft tokens use color-mix(in oklch) with a white surface of hue 0, so browsers shift the hue: --gc-success-soft renders pink, as in the IN SYNC badge. The contrast audit does not notice because it interpolates in OKLab.
- Proposal: Use color-mix(in oklab) or (in srgb) for the soft and border tokens, and make the audit interpolate in the declared color space.
- Delivery: pending_approval (APR-088)

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 0bf40edf8772
- Overviews: 7, Entities: 68, Concepts: 68, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 150, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 16c4736785b7
- Overviews: 7, Entities: 70, Concepts: 70, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 154, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 154, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] lint | Wiki lint FOUND 150 ISSUE(S)
- Pages checked: 154, Broken links: 0, Stale: 150, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 69942c189d42
- Overviews: 7, Entities: 70, Concepts: 72, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 156, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 69942c189d42
- Overviews: 7, Entities: 70, Concepts: 72, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 156, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 4b0a921d41e3
- Overviews: 7, Entities: 70, Concepts: 72, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 156, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 3db7ac0ccd86
- Overviews: 7, Entities: 70, Concepts: 72, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 156, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot c6ff583f01de
- Overviews: 7, Entities: 70, Concepts: 72, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 156, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 49c1c44f546d
- Overviews: 7, Entities: 70, Concepts: 74, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 158, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 158, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] suggest | [dx] Reject unknown top-level keys in spec node update patches
- Problem: spec node update S044 --file patch.json with requirements at the top level instead of under payload returned ok, status applied and a new revision, with no warnings, but changed nothing. TD-0032 was closed with R29 missing from S044 as a result.
- Proposal: Fail with a clear error when a patch has unknown top-level keys, and do not create a revision when the diff is empty.
- Delivery: pending_approval (APR-093)

## [2026-12-28] compile | Compiled LLM Wiki for snapshot b5c752494788
- Overviews: 7, Entities: 70, Concepts: 74, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 158, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot a4dbb5a33236
- Overviews: 7, Entities: 71, Concepts: 74, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 159, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] compile | Compiled LLM Wiki for snapshot 9e45998136c5
- Overviews: 7, Entities: 71, Concepts: 75, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11639 bytes)

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 160, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 160, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-28] lint | Wiki lint PASSED
- Pages checked: 160, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] compile | Compiled LLM Wiki for snapshot 16e8dd8d464f
- Overviews: 7, Entities: 73, Concepts: 79, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 166, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 166, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] suggest | [dx] Browser regression script for explorers fails on the committed version
- Problem: tests/live_explorers.py fails 3 of 4 checks on commit 9857952, before TD-0013: fresh_mobile_navigation finds two 'Todos' texts, consistent_previews expects 8 preview links and finds 9, continuous_task_history expects workflow tasks in the Overview feed, which now lists Todos. pytest does not run this script, so nobody is told.
- Proposal: Update the three checks to the current Overview, and mention all live_*.py scripts in the commit_and_push workflow so that drift is noticed.
- Delivery: pending_approval (APR-095)

## [2026-12-29] compile | Compiled LLM Wiki for snapshot 863a8f209e70
- Overviews: 7, Entities: 74, Concepts: 79, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 167, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] suggest | [dx] Create nothing when spec formal create fails on a link
- Problem: spec formal create with --parent FM011 failed with "Source node 'FM011' not found", but it had already saved the theorem node without its links. Running it again then fails with "already exists", and the links must be added one by one with spec edge add.
- Proposal: Check the parent, --formalizes and --depends-on targets before saving, so that a failed command leaves no node, as spec node create --dry-run already previews.
- Delivery: pending_approval (APR-099)

## [2026-12-29] compile | Compiled LLM Wiki for snapshot 4648c3c5766a
- Overviews: 7, Entities: 78, Concepts: 85, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 177, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] compile | Compiled LLM Wiki for snapshot cf7967b606a8
- Overviews: 7, Entities: 78, Concepts: 86, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 178, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 178, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 178, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] compile | Compiled LLM Wiki for snapshot 268212501f48
- Overviews: 7, Entities: 79, Concepts: 87, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 180, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] compile | Compiled LLM Wiki for snapshot 3260ee4163d4
- Overviews: 7, Entities: 79, Concepts: 87, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] compile | Compiled LLM Wiki for snapshot 3260ee4163d4
- Overviews: 7, Entities: 79, Concepts: 87, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 180, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] compile | Compiled LLM Wiki for snapshot 462c410ed49d
- Overviews: 7, Entities: 80, Concepts: 89, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 183, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] suggest | [workflow] Gate the removal of a parent_of edge below a protected specification
- Problem: spec edge remove deletes any edge without approval. Removing the parent_of edge from an immutable parent changes the child's effective policy from immutable to mutable, so the approval gate can be bypassed (reproduced in audit AUD-0001).
- Proposal: Queue an approval when removing an edge would relax the effective policy of its target, and apply the removal only after approval.
- Delivery: pending_approval (APR-101)

## [2026-12-29] suggest | [testing] Report custom Lean axioms and ignore sorry in comments
- Problem: S014 lists E303 (custom axiom violation), but no code emits it: a file with 'axiom cheat : False' passes axiom_policy. The word sorry inside a Lean comment is reported as an incomplete proof (both reproduced in audit AUD-0001).
- Proposal: Define which axioms are allowed, emit E303 for any other axiom declaration in formal files, and skip comments when searching for sorry.
- Delivery: pending_approval (APR-102)

## [2026-12-29] compile | Compiled LLM Wiki for snapshot 7d300d417b52
- Overviews: 7, Entities: 80, Concepts: 89, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 183, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] compile | Compiled LLM Wiki for snapshot b1920be94510
- Overviews: 7, Entities: 82, Concepts: 91, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 187, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] compile | Compiled LLM Wiki for snapshot 9f63cb49dfe7
- Overviews: 7, Entities: 82, Concepts: 91, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 1
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 187, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] compile | Compiled LLM Wiki for snapshot 9f63cb49dfe7
- Overviews: 7, Entities: 82, Concepts: 91, Comparisons: 3
- Summaries preserved: 4, Pruned stale pages: 0
- Generated AGENTS.md (11967 bytes)

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 187, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 187, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] lint | Wiki lint PASSED
- Pages checked: 187, Broken links: 0, Stale: 0, Unindexed: 0, Orphans (advisory): 0, Contradictions: 0

## [2026-12-29] write | Added chapter: Working in this repository — Run the checks on Windows

## [2026-12-29] write | Added chapter: Working in this repository — Look at every page before calling it done

## [2026-12-29] write | Added chapter: Working in this repository — Store local records

## [2026-12-29] write | Added chapter: Working in this repository — Add a public symbol, command or error code

## [2026-12-29] write | Added chapter: How the wiki works — What agents write and what the system writes

## [2026-12-29] write | Added chapter: How the wiki works — How line ranges stay correct

## [2026-12-29] write | Added chapter: How the wiki works — Why pages do not show the snapshot

## [2026-12-29] write | Added chapter: How the wiki works — How search chooses chapters

## [2026-12-29] compile | Compiled LLM Wiki for snapshot f503367d08a2
- Pages changed: 184, Removed: 0

## [2026-12-30] compile | Compiled LLM Wiki for snapshot 99934aaa653a
- Pages changed: 8, Removed: 0

## [2026-12-30] compile | Compiled LLM Wiki for snapshot e8d0244abd8d
- Pages changed: 10, Removed: 0
- Reads: 1, most read: S054 (1)
- Queries: 1, without results: 0

## [2026-12-30] compile | Compiled LLM Wiki for snapshot e8d0244abd8d
- Pages changed: 2, Removed: 0

## [2026-12-30] compile | Compiled LLM Wiki for snapshot e8d0244abd8d
- Pages changed: 2, Removed: 0

## [2026-12-30] compile | Compiled LLM Wiki for snapshot ba79d7789ae8
- Pages changed: 10, Removed: 0

## [2026-12-30] compile | Compiled LLM Wiki for snapshot ba79d7789ae8
- Pages changed: 2, Removed: 0

## [2026-12-30] write | Added chapter: What goes into main — Who each branch is for

## [2026-12-30] write | Added chapter: What goes into main — What goes into main and what stays on dev

## [2026-12-30] write | Added chapter: What goes into main — Files with a different version on main

## [2026-12-30] write | Added chapter: What goes into main — Why main gets a commit and not a merge

## [2026-12-30] write | Added chapter: What goes into main — Keep this guide current

## [2026-12-30] compile | Compiled LLM Wiki for snapshot 7954e9dbe850
- Pages changed: 1, Removed: 0

## [2026-12-30] compile | Compiled LLM Wiki for snapshot 7954e9dbe850
- Pages changed: 2, Removed: 0
- Queries: 1, without results: 0

## [2026-12-30] write | Updated chapter: What goes into main — Who each branch is for

## [2026-12-30] write | Updated chapter: What goes into main — What goes into main and what stays on dev

## [2026-12-30] write | Updated chapter: What goes into main — Files with a different version on main

## [2026-12-30] compile | Compiled LLM Wiki for snapshot bd098633fe90
- Pages changed: 3, Removed: 0

## [2026-12-30] compile | Compiled LLM Wiki for snapshot c2db852f7a39
- Pages changed: 9, Removed: 0

## [2026-12-30] compile | Compiled LLM Wiki for snapshot c2db852f7a39
- Pages changed: 2, Removed: 0

## [2026-12-30] compile | Compiled LLM Wiki for snapshot 31084ad4b208
- Pages changed: 195, Removed: 0
- Queries: 2, without results: 0

## [2026-12-30] write | Updated chapter: What goes into main — What goes into main and what stays on dev

## [2026-12-30] write | Updated chapter: What goes into main — Files with a different version on main

## [2026-12-30] write | Added chapter: What goes into main — The wheel on main

## [2026-12-30] compile | Compiled LLM Wiki for snapshot 14ec70fb3322
- Pages changed: 3, Removed: 0
- Reads: 1, most read: wiki/guides/what-goes-into-main.md (1)

## [2026-12-30] compile | Compiled LLM Wiki for snapshot 14ec70fb3322
- Pages changed: 2, Removed: 0

