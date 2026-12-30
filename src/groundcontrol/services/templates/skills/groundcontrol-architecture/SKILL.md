---
name: groundcontrol-architecture
description: Global mental model of GroundControl repositories — `.spec/` IR, project configuration, 3-dimension coverage, Lean 4 dual tree, LLM Wiki, and startup protocol. Activate at session start or whenever orienting in a GroundControl-managed repository.
managed-by: groundcontrol
---

# GroundControl Architecture & Session Orientation

Use this skill to orient yourself quickly and avoid architectural boundary violations in any GroundControl-managed repository.

## Core Mental Model

GroundControl is a **machine-first, specification-driven engineering infrastructure** that keeps four artifacts synchronized:

1. **Canonical IR (`.spec/`):** Source of truth for specifications, contracts, invariants, constraints, decisions, edges, code bindings, Lean 4 formal nodes, workflows, persistent instructions, approvals, runs, and `spec.lock`.
2. **Application Code (`src/`):** Bound statically via Python AST symbols (`spec bind`) and verified by application tests.
3. **Lean 4 Dual Tree (`formal/`):** Formal models (`FM*`) and sorry-free theorems (`THM*`) modeling high-level invariants and linked to specs via `formalizes` edges.
4. **Karpathy 3-Layer LLM Wiki (`docs/`):** Human- and agent-readable projection (`docs/raw/` immutable, `docs/wiki/` compiled, `docs/index.md` hub, `docs/log.md` audit trail) plus deterministic root `AGENTS.md`.

## Mandatory Session Startup Sequence

Always begin with a single bootstrap call before editing files:

```bash
spec bootstrap
```

On PowerShell, if `spec` is not on PATH and the local environment already exists,
run `.\.venv\Scripts\spec.exe bootstrap`. CLI JSON is UTF-8; set
`$env:PYTHONIOENCODING = 'utf-8'` and `[Console]::OutputEncoding = [System.Text.Encoding]::UTF8`
when a legacy Python process or PowerShell consumer needs explicit UTF-8.

This returns active rules, current snapshot hash, pending human approvals, active Todos (`active_todos`), legacy workflow tasks (`active_tasks`), 3-dimension coverage (`code_pct`, `spec_grounding_pct`, `formal_coverage_pct`), wiki staleness, installed skills, and `next_actions`.

Follow up as needed with:
- `spec coverage --suggest` — Inspect uncovered symbols and exact suggested `spec bind` commands.
- `spec tree --kind spec` / `spec tree --kind formal` — Inspect the hierarchy. `grounding.level` counts from 0 at the top; levels are as many as needed.
- `spec audit` — Detect broken edges, ungrounded specs (`E502`), ungrounded Lean nodes (`E503`), or stale approvals.
- `spec inspect` — Fast static check enforcing `E501` (including opted-in `.js`/`.css`/`.html` web assets, and with `require_behavior_coverage` also values, configuration and templates), `E510` for files without an answer, `E502`, `E503`, and `E504` (`require_todo_traceability` backward-chaining to active Todo `PlanTask.spec_ids`).

## Project boundaries

- Read the target project's configuration and instructions. Use the project's own source roots, test commands, architecture and release process.
- Manage specifications, bindings and approvals through the CLI or dashboard.
- The user creates, imports, edits and deletes agent skills on the dashboard page `/skills`. List them with `spec skills list`.
- **Machine-First CLI Envelope:** Both `spec` and `groundcontrol` invoke the same Typer app and return deterministic JSON envelopes (`schema_version: 1`, `ok`, `data`) with semantic exit codes:
  - `0` success, `1` internal error, `2` validation/schema error, `3` pending HITL approval, `4` verification failure.

## Specialized Skills to Load Next

- Starting/advancing tasks or hitting HITL gates -> `groundcontrol-workflow-hitl`
- Authoring/updating SDD v1 specifications -> `groundcontrol-sdd-specs`
- Writing Lean 4 models, theorems, or conformance tests -> `groundcontrol-lean4-formal`
- Fixing coverage gaps or adding exclusions (`spec ignore`) -> `groundcontrol-coverage-exclusions`
- Querying or compiling the LLM Wiki -> `groundcontrol-llm-wiki`
- Performing final code review, verification, or commits -> `groundcontrol-review-release`
