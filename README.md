# GroundControl

**Machine-first governance, specification grounding, Lean 4 formalization, and LLM Wiki infrastructure for high-level agentic software development.**

---

## Why GroundControl Exists

When building software in a **fully agentic workflow**, several failure modes show up quickly—especially as a project grows:

- **Lost constraints across sessions:** Restrictions, architectural rules, preferences, and guidance given to an AI agent in one chat are easily forgotten in future chats.
- **Context overload on large codebases:** As code and prose documentation grow, agents struggle to navigate walls of text and start missing critical details.
- **Silent drift and unreviewed autonomy:** Agents sometimes take design paths you explicitly ruled out in previous sessions—or make major autonomous changes without you noticing until much later.

**GroundControl** is designed to mitigate these problems by turning project knowledge into **structured, code-grounded, verifiable artifacts** that both agents and humans share:

1. **Specifications Anchored to Code (Trunk → Branch → Leaf):**
   - High-level architectural rules, decisions, and invariants do not need a forced 1-to-1 link to a single function, but every active specification must connect transitively down to leaf specifications bound to real Python symbols via static AST bindings.
   - While code bindings cannot provide absolute mathematical certainty over every runtime behavior, they make specifications continuously checkable—so drift, missing bindings, or unimplemented approved specs immediately surface in coverage and audits.
2. **Human-in-the-Loop (HITL) Approval Gates:**
   - Protected specifications (`approval_required` / `immutable`), workflow gates, and agent-submitted improvement proposals cannot be silently bypassed. They trigger notifications in the local dashboard with comparative **Before/After diffs** so you stay in control of architectural direction.
3. **Lean 4 Formalization for High-Level Logic:**
   - Modern LLMs are deeply trained on formal reasoning and theorem proving—it would be a waste not to take advantage of that strength.
   - With a dual **Lean 4** formalization tree alongside the specification tree, agents can model and prove core high-level invariants and state machines to catch subtle logical flaws that humans might not think of, while keeping *model proofs* and *Python code conformance* explicitly separated.
4. **Structured LLM Wiki & Persistent Agent Memory:**
   - Inspired by Andrej Karpathy's three-layer LLM Wiki pattern (`docs/raw/`, `docs/wiki/`, `docs/index.md`, `docs/log.md`) combined with hybrid search (SQLite FTS5 + optional Google Gemini Embedding 2) and deterministic `AGENTS.md` generation, agents query compact, structured knowledge instead of wading through unstructured prose.

> **A candid note:** This repository is not perfect, and it was built entirely through automated agentic programming—**using GroundControl itself to build and govern itself** along the way. It is an active experiment in making agentic software engineering safer, clearer, and more predictable, and the hope is that it works well for you too.

---

## Task-First Agentic Workflow & Open Suggestions

To get the real value out of GroundControl (and to uncover its own limitations early), **every non-trivial change should go through a tracked workflow task**:

```bash
# 1. Inspect project state, coverage, and mandatory rules in one call
uv run spec bootstrap

# 2. Start a tracked workflow task (visible live in `/workflows` and `/tasks/<ID>`)
uv run spec workflow start feature --task "Describe the feature or fix" --spec S001

# 3. Follow stage instructions and advance checkpoint-by-checkpoint
uv run spec workflow current --task T001
uv run spec workflow next --task T001 --to specification
```

- **Why tasks matter:** Running real work through `spec workflow start/current/next` gives humans live visibility into the agent's current stage, checkpoints, and approval gates on `/workflows`, enforces Red-Green TDD + Lean 4 + Clean Code review discipline, and exposes real workflow/CLI bottlenecks immediately.
- **Suggestions are ALWAYS open (`spec suggest`):** Whenever an agent encounters friction, a bug, or a missing capability while using GroundControl, it is explicitly encouraged to submit an improvement proposal directly to the dashboard's `/approvals` queue:
  ```bash
  uv run spec suggest --title "..." --problem "..." --proposal "..." --request-approval
  ```
  Approving a suggestion with **`implement`** automatically materializes a new active specification (dropping Spec → Code Grounding below `100%` with `E502`) until the improvement is implemented and bound to code.

---

## Core Capabilities

- **Machine-First JSON CLI (`spec`):** Compact JSON output on `stdout`, zero interactive prompts, single-call `spec bootstrap`, `--fields` projection, inline `--patch`/`--payload`/`--ops`, `--dry-run`, `spec schema --kind enums|commands`, `spec tree`, `spec coverage --suggest`, `spec inspect`, and `spec run`.
- **Trunk-Branch-Leaf Grounding (`S023`):** Tracks three separate coverage dimensions:
  - **Code → Spec:** Public Python symbols bound via static AST inspection (`E501`).
  - **Spec → Code Grounding:** Every active specification reaches code-bound leaf specs (`E502`).
  - **Lean 4 → Spec Dual Tree:** Every active formal model/theorem either formalizes a grounded spec or is used by a grounded Lean artifact (`E503`).
- **Unified Verification Pipeline (`spec run`):** Always executes application tests alongside IR structure checks, AST binding resolution, Lean 4 `lake build` + `sorry` scan, and differential Python ↔ Lean conformance checks before sealing `.spec/spec.lock`.
- **Optional Local NiceGUI Dashboard (`spec dashboard`):** 14 supervision pages (Overview, Approvals & Notifications, Specifications Tree, Lean & Formal Explorer, Code Bindings, Code Complexity, Workflows & Tasks, [Multimedia Todos](docs/usage.md#multimedia-todos), Instructions, Exclusions, Verification Runs, Unified Search, Docs & Reports, Settings), EN 301 549 / WCAG 2.1 AA contrast in Light and Dark themes, and persistent user preferences.
- **Stateful Best-Practice Workflows:** Built-in `feature`, `bugfix`, `commit_and_push`, `refactor`, `hotfix`, `release`, and `security_audit` workflows with non-bypassable verified and human approval gates.

---

## Installation

For installation in another project, see the [usage guide](docs/usage.md). The `main` branch contains the installable distribution. This `dev` branch also contains GroundControl's own specifications, proofs, development skills and tests.

Development requires Python `>= 3.12` and [`uv`](https://docs.astral.sh/uv/). Lean 4 verification uses [`elan` / `lake`](https://lean-lang.org/).

```bash
# Install core CLI and development tools
uv sync

# Install with the optional NiceGUI dashboard
uv sync --extra ui

# Install with Google Gemini Embedding 2 RAG support (requires GEMINI_API_KEY)
uv sync --extra rag

# Install all optional extras
uv sync --all-extras
```

---

## Quick Start

```bash
# Single-call agent startup brief (rules, snapshot, 3-dimension coverage, next actions)
uv run spec bootstrap

# Inspect the Trunk -> Branch -> Leaf specification & Lean 4 hierarchy
uv run spec tree

# Check Code->Spec, Spec->Code Grounding, and Lean 4 coverage (with bind suggestions)
uv run spec coverage --suggest

# Fast static checks (structure, bindings, grounding, Lean sorry scan)
uv run spec inspect

# Full verification pipeline (always runs pytest + bindings + Lean 4 + conformance)
uv run spec run

# Compile the three-layer LLM Wiki (`docs/`) and root `AGENTS.md`, then lint
uv run spec wiki compile
uv run spec wiki lint

# Launch the local human-in-the-loop NiceGUI dashboard (127.0.0.1)
uv run spec dashboard
```

---

## Changing a requirement during a task

In implementation or verification, record the change before further work.
Use the ordinary node approval process, then link the applied revision, scenario
and regression case. The command keeps the current stage and its normal gates.
Editorial corrections do not need a requirement checkpoint.

```bash
spec workflow change --task TSK-008 --reason "Match each route's loading layout"
spec workflow change --task TSK-008 --spec S032 --requirement REQ-02 --scenario Overview --test tests/test_dashboard.py::test_skeletons_match_route_before_handshake
```

Save an idea for discussion with `--proposed`. Use the returned task ID in place of TSK-001. Only untouched tasks can be deferred. Activation preserves the current stage and all approval gates.

```bash
spec workflow start feature --task "Explore a new report" --proposed
spec workflow tasks --state proposed
spec workflow activate --task TSK-001
spec workflow defer --task TSK-001
```

## Interpreting verification

`spec inspect` lists Python files by descending complexity. Both `spec inspect`
and `spec run` report E506 when a score exceeds `complexity_limit` in
`.spec/config.json` (default 85). You can change the limit on the Code Complexity
page. Equality passes. E505 indicates unreadable or invalid source. E504 identifies
a change that lacks a matching Todo task when traceability is enabled.

The score is logical AST statements divided by 20, plus three
points per distinct bound specification, plus one sixth of the file's branching
complexity. The latter starts at one and counts conditionals, loops, exception
handlers, comprehension generators, match cases and additional boolean operands.
This is a Python maintenance heuristic. Lean proves monotonicity of the gate.
Lean proof size is independent of Python control flow and contributes no points.

Verification also fingerprints test sources under `tests/` and `test/`, declared
test files, root pytest inputs and dependency locks. Changing those inputs
invalidates verified workflow transitions until a successful run. Active
differential and exhaustive test nodes must name a project-relative pytest file.
GroundControl collects temporary JUnit evidence and rejects missing, skipped or
failed cases. The policy test runs Lean directly for all 64 three-level policy
combinations and requires Lake on PATH.

## Repository Layout

```text
.spec/                  Canonical Git-friendly JSON IR (nodes, edges, bindings, instructions, workflows, approvals, spec.lock)
formal/                 Lean 4 Lake project (`GroundControl.Core` + domain models & kernel-checked theorems)
src/groundcontrol/
  ir/                   Versioned Pydantic v2 data models
  storage/              Canonical JSON repository & derived SQLite FTS5 index
  services/             Shared domain Service Layer (Engine, Graph, Binding, Compiler, Approvals, Workflows, Wiki, Renderer)
  retrieval/            Hybrid search & Google Gemini Embedding 2 vector store
  cli/                  Machine-first Typer CLI adapter (`spec`)
  dashboard/            Optional NiceGUI web dashboard & Baseline CSS/JS/HTML assets
docs/                   Generated Karpathy-style LLM Wiki (`raw/`, `wiki/`, `index.md`, `log.md`)
tests/                  Unit, CLI, E2E UI, EU accessibility, and Python-to-Lean conformance tests (100% coverage)
AGENTS.md               Deterministically generated agent startup protocol
```

---

## Development & Verification

```bash
# Linting
uv run ruff check .

# Live explorer regressions (Chrome, installed project in .venv, isolated local copy)
uv run --no-project --with playwright python tests/live_explorers.py

# Full test suite at 100% statement coverage with strict ResourceWarning checks
uv run pytest --cov=src/groundcontrol --cov-fail-under=100 -W error::ResourceWarning

# Full GroundControl verification
uv run spec run
```
