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

## Core Capabilities

- **Machine-First JSON CLI (`spec`):** Compact JSON output on `stdout`, zero interactive prompts, single-call `spec bootstrap`, `--fields` projection, inline `--patch`/`--payload`/`--ops`, `--dry-run`, `spec schema --kind enums|commands`, `spec tree`, `spec coverage --suggest`, `spec inspect`, and `spec run`.
- **Trunk-Branch-Leaf Grounding:** Tracks three separate coverage dimensions:
  - **Code → Spec:** Public Python symbols bound via static AST inspection (`E501`).
  - **Spec → Code Grounding:** Every active specification reaches code-bound leaf specs (`E502`).
  - **Lean 4 → Spec Dual Tree:** Every active formal model/theorem either formalizes a grounded spec or is used by a grounded Lean artifact (`E503`).
- **Unified Verification Pipeline (`spec run`):** Executes application tests alongside IR structure checks, AST binding resolution, and—when configured—Lean 4 `lake build` + `sorry` scan and differential Python ↔ Lean conformance checks before sealing `.spec/spec.lock`.
- **Optional Local NiceGUI Dashboard (`spec dashboard`):** 12 supervision pages (Overview, Approvals & Notifications, Specifications, Knowledge Graph with Force/Hierarchical Tree layouts & Node Knowledge Inspector, Lean & Formal, Code Bindings, Workflows & Tasks, Instructions & Governance, Exclusions & Ignores, Verification & Runs, Unified Search, Docs & Reports), EN 301 549 / WCAG 2.1 AA contrast in Light and Dark themes, and persistent user preferences.
- **Stateful Best-Practice Workflows:** Built-in `feature`, `bugfix`, `commit_and_push`, `refactor`, `hotfix`, `release`, and `security_audit` workflows with non-bypassable verified and human approval gates.

---

## Install into a Python Project

Requires Python `>= 3.12` and Git access to this repository. Optional Lean 4 verification uses [`elan` / `lake`](https://lean-lang.org/).

From the target project's activated virtual environment, install the CLI and dashboard:

```bash
python -m pip install "groundcontrol[ui] @ git+https://github.com/DanieleFlo/GroundControl.git@main"
spec version
```

- Omit `[ui]` for the CLI only.
- Use `[rag]` to include the optional Google Gemini Embedding 2 provider (requires `GEMINI_API_KEY`; keep credentials outside version control).
- Use `[all]` to install both the dashboard and RAG extras.
- For reproducible deployments, replace `main` with a reviewed commit SHA.

---

## Initialize a Target Repository

Run these commands at the root of the Python project you want to manage:

```bash
spec init --name Shop
spec bootstrap
spec dashboard
```

The dashboard runs locally (`127.0.0.1`); use a second terminal for CLI commands.

Initialization creates project configuration and workflows in `.spec/`, a wiki in `docs/`, reusable agent skills in `.agents/skills/`, and a deterministically generated agent guide in `AGENTS.md`. Review conflict warnings before replacing existing instructions, and run `spec init --help` for alternative locations and conflict handling.

Before running verification, review `.spec/config.json`:

- Set `required_coverage_paths` to your project's source roots.
- Set `testing.command` to your test command as an array of arguments, and install the project's test dependencies in the same environment (for example, the default pytest runner requires `pytest` and a nonempty test suite).
- Enable `require_lean` if you have a configured Lean 4 project with `lake` available on `PATH`.

---

## Task-First Agentic Workflow & Open Suggestions

To get the real value out of GroundControl (and to uncover its own limitations early), **every non-trivial change should go through a tracked workflow task**:

```bash
# 1. Inspect project state, coverage, and mandatory rules in one call
spec bootstrap

# 2. Start a tracked workflow task (visible live in /workflows and /tasks/<ID>)
spec workflow start feature --task "Record submitted orders"
spec workflow tasks --state active

# 3. Follow stage instructions and advance checkpoint-by-checkpoint
spec workflow current --task TSK-001
spec workflow next --task TSK-001 --to specification
```

Use the task ID returned by `spec workflow start`. Adapt the contract and binding below to a real symbol in your project, choosing an unused ID and checking suggested symbol names:

```bash
spec node create --id S001 --kind spec --title "Submit orders" --intent "Record accepted orders." --req "R01|event_driven|WHEN a valid order is submitted, the system SHALL return an order ID." --scenario "Accepted order|a valid order|the order is submitted|an ID is returned"
spec coverage --suggest
spec bind S001 --path src/shop/orders.py --symbol shop.orders.submit_order
spec tree
spec audit
```

The CLI emits structured JSON. Exit code `3` indicates a pending human decision—review the comparative diff under **Approvals** in the dashboard and wait for the decision before continuing the protected operation.

- **Why tasks matter:** Running real work through `spec workflow start/current/next` gives humans live visibility into the agent's current stage, checkpoints, and approval gates on `/workflows`, enforces Red-Green TDD + Lean 4 + Clean Code review discipline, and exposes real workflow/CLI bottlenecks immediately.
- **Suggestions are ALWAYS open (`spec suggest`):** Whenever an agent encounters friction, a bug, or a missing capability while using GroundControl, it is explicitly encouraged to submit an improvement proposal directly to the dashboard's `/approvals` queue:
  ```bash
  spec suggest --title "..." --problem "..." --proposal "..." --request-approval
  ```
  Approving a suggestion with **`implement`** automatically materializes a new active specification (dropping Spec → Code Grounding below `100%` with `E502`) until the improvement is implemented and bound to code.

---

## Changing a Requirement During a Task

In implementation or verification, record the change before further work. Use the ordinary node approval process, then link the applied revision, scenario, and regression case. The command keeps the current stage and its normal gates. Editorial corrections do not need a requirement checkpoint.

```bash
spec workflow change --task TSK-001 --reason "Reject empty order payloads before assigning an ID"
spec workflow change --task TSK-001 --spec S001 --requirement R01 --scenario "Accepted order" --test tests/test_orders.py::test_submit_order_rejects_empty
```

Save an idea for discussion with `--proposed`. Use the returned task ID in place of `TSK-001`. Only untouched tasks can be deferred. Activation preserves the current stage and all approval gates.

```bash
spec workflow start feature --task "Explore a new report" --proposed
spec workflow tasks --state proposed
spec workflow activate --task TSK-001
spec workflow defer --task TSK-001
```

---

## Verify and Document

```bash
# Fast static diagnostics (structure, bindings, grounding, complexity, Lean sorry scan)
spec inspect

# Full verification pipeline (tests + bindings + applicable proof & conformance checks)
spec run

# Compile the three-layer LLM Wiki (`docs/`) and root `AGENTS.md`, then lint and query
spec wiki compile
spec wiki lint
spec wiki query "submit orders" --hops 1
spec wiki read S001 --level summary
```

Resolve uncovered symbols (`E501`), ungrounded specifications (`E502`), and ungrounded formal artifacts (`E503`) using the reported IDs. Keep source material in `docs/raw/` and regenerate derived pages after changing specifications.

Commit the project definitions, bindings, and workflows with the code they describe. Keep credentials, caches, and local operational records out of published artifacts.

---

## Interpreting Verification

`spec inspect` lists Python files by descending complexity. Both inspection and `spec run` block with `E504` when a score exceeds `complexity_limit` in `.spec/config.json` (default `85`). Equality passes. `E505` indicates unreadable or invalid source. The score is logical AST statements divided by 20, plus three points per distinct bound specification, plus one sixth of the file's branching complexity. The latter starts at one and counts conditionals, loops, exception handlers, comprehension generators, match cases, and additional boolean operands. This is a Python maintenance heuristic; Lean proves monotonicity of the gate, and Lean proof size is independent of Python control flow and contributes no points.

Verification also fingerprints test sources under `tests/` and `test/`, declared test files, root pytest inputs, and dependency locks. Changing those inputs invalidates verified workflow transitions until a successful run. Active differential and exhaustive test nodes must name a project-relative pytest file; GroundControl collects temporary JUnit evidence and rejects missing, skipped, or failed cases.

---

## Managed Project Layout & Branches

Initializing GroundControl in a repository creates the following structure:

```text
.spec/                  Canonical Git-friendly JSON IR (nodes, edges, bindings, instructions, workflows, approvals, spec.lock)
docs/                   Generated Karpathy-style LLM Wiki (`raw/`, `wiki/`, `index.md`, `log.md`)
.agents/skills/         Reusable agent skills bundled with GroundControl
AGENTS.md               Deterministically generated agent startup protocol
formal/                 (Optional) Lean 4 Lake project for formal models & kernel-checked theorems
```

**Branch layout of this repository:**

- `main` contains the clean, installable GroundControl package (`src/groundcontrol/`).
- `dev` contains GroundControl's own self-hosted specifications (`.spec/`), Lean 4 proofs (`formal/`), generated wiki (`docs/`), full test suite (`tests/`), and `uv` development setup.
