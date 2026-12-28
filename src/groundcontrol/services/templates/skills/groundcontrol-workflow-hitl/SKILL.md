---
name: groundcontrol-workflow-hitl
description: Agent Workflow blueprints (`spec workflow list|show`), stage discipline, HITL approval handling (exit code 3), and reporting agent DX friction via `spec suggest`. Activate before any non-trivial change or when encountering protected specs.
managed-by: groundcontrol
---

# Agent Workflows, HITL Approvals & Agent Suggestions

Agent Workflows are **reusable process blueprints and quality-gate guides** (`feature`, `bugfix`, `refactor`, `hotfix`, `release`, `security_audit`, `commit_and_push`) viewed in `/workflows` or via CLI. Legacy task-execution CLI subcommands (`start`, `current`, `next`, `tasks`, etc.) are retired: track execution inside **Todos** (`groundcontrol-todos`), choosing a `workflow_id` for every plan task at planning time.

## 1. Inspect Agent Workflow Blueprints

```bash
spec workflow list
spec workflow show feature
```

### Standard `feature` Stage Order

`guidance` -> `specification` -> `formalization` -> `spec_compile_red` -> `test_authoring` -> `test_run_red` -> `implementation` -> `verification` -> `code_review` -> `completed`

- Run `spec inspect` at `spec_compile_red` and confirm the expected missing-code failure.
- Always confirm new tests fail at `test_run_red` before implementing production logic.
- Always run a full review and `spec run` before completing a Todo plan.
- Historical `TSK-###` records remain readable on `/tasks/{task_id}` for backwards compatibility.

## 2. Human-in-the-Loop (HITL) Approval Gates

Specifications and configuration rules may carry `approval_required` or `immutable` effective policies (inherited conservatively down the hierarchy).

- **Never bypass approval gates.** Do not manually edit `.spec/nodes/*.json` or `.spec/approvals/*.json`.
- Submit proposals through the CLI (`spec node update ... --rationale "..."` or `spec ignore add ...`).
- When a command returns **exit code `3` (`approval_pending`)**, mark the affected Todo plan task `blocked` with `--approval APR-###`, inform the user of the approval ID, and direct them to review and approve/reject it in `/approvals` (`spec dashboard`).
- If multiple protected nodes need coordinated updates, submit a clean atomic batch or clearly documented proposals with full rationale and diff preview (`--dry-run` first when unsure).

## 3. Reporting Friction via `spec suggest`

Whenever you encounter CLI ergonomics issues, missing flags, confusing error messages, workflow bottlenecks, or dashboard UX gaps, immediately log an actionable suggestion:

```bash
spec suggest \
  --title "Short actionable title" \
  --problem "Exact friction encountered while executing a task" \
  --proposal "Concrete improvement proposal" \
  --request-approval
```

Suggestions appear in `/approvals` so the maintainer can prioritize and approve them.
