<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="src/groundcontrol/dashboard/assets/img/logo-dark.png">
    <img src="src/groundcontrol/dashboard/assets/img/logo.png" alt="GroundControl logo" width="160" height="160">
  </picture>
</p>

# GroundControl

**Machine-first governance, specification grounding, Lean 4 formalization, and LLM Wiki infrastructure for high-level agentic software development.**

---

## Why the Name

During a spaceflight, *ground control* is the team that stays on Earth. It cannot see the spacecraft directly, so it relies on the data the spacecraft sends back to understand what is happening far away, and to step in when something needs a decision.

This repository has the same purpose. AI agents do their work somewhere out of sight, and we see less and less of what they actually do. We do not need to follow every step, but we do need to understand, at least at a high level, what is going on.

**We need our own ground control.**

---

## Why GroundControl Exists

When building software in a **fully agentic workflow**, several failure modes show up quickly—especially as a project grows:

- **Lost constraints across sessions:** Restrictions, architectural rules, preferences, and guidance given to an AI agent in one chat are easily forgotten in future chats.
- **Context overload on large codebases:** As code and prose documentation grow, agents struggle to navigate walls of text and start missing critical details.
- **Silent drift and unreviewed autonomy:** Agents sometimes take design paths you explicitly ruled out in previous sessions—or make major autonomous changes without you noticing until much later.

**GroundControl** is designed to mitigate these problems by turning project knowledge into **structured, code-grounded, verifiable artifacts** that both agents and humans share:

1. **Specifications Anchored to Code (Trunk → Branch → Leaf, with as many levels as needed):**
   - High-level architectural rules, decisions, and invariants do not need a forced 1-to-1 link to a single function, but every active specification must connect transitively down to leaf specifications bound to real code via static bindings. Values, configuration sections and web assets can be bound too, because they also change what the software does.
   - While code bindings cannot provide absolute mathematical certainty over every runtime behavior, they make specifications continuously checkable—so drift, missing bindings, or unimplemented approved specs immediately surface in coverage and audits.
2. **Human-in-the-Loop (HITL) Approval Gates:**
   - Protected specifications (`approval_required` / `immutable`), workflow gates, and agent-submitted improvement proposals cannot be silently bypassed. They trigger notifications in the local dashboard with comparative **Before/After diffs** so you stay in control of architectural direction.
3. **Lean 4 Formalization for High-Level Logic:**
   - Modern LLMs are deeply trained on formal reasoning and theorem proving—it would be a waste not to take advantage of that strength.
   - With a dual **Lean 4** formalization tree alongside the specification tree, agents can model and prove core high-level invariants and state machines to catch subtle logical flaws that humans might not think of, while keeping *model proofs* and *Python code conformance* explicitly separated.
4. **Structured LLM Wiki & Persistent Agent Memory:**
   - Inspired by Andrej Karpathy's three-layer LLM Wiki pattern (`docs/raw/`, `docs/wiki/`, `docs/index.md`, `docs/log.md`) combined with hybrid search (SQLite FTS5 + optional embeddings, computed on your computer or by Google Gemini) and deterministic `AGENTS.md` generation, agents query compact, structured knowledge instead of wading through unstructured prose.

> **A candid note:** This repository is not perfect, and it was built entirely through automated agentic programming—**using GroundControl itself to build and govern itself** along the way. It is an active experiment in making agentic software engineering safer, clearer, and more predictable, and the hope is that it works well for you too.

---

## Core Capabilities

- **Machine-First JSON CLI (`spec`):** Compact JSON output on `stdout`, zero interactive prompts, single-call `spec bootstrap`, `--fields` projection, inline `--patch`/`--payload`/`--ops`, `--dry-run`, `spec schema --kind enums|commands`, `spec tree`, `spec coverage --suggest`, `spec inspect`, and `spec run`.
- **Trunk-Branch-Leaf Grounding:** Tracks three separate coverage dimensions:
  - **Code → Spec:** Public Python symbols bound via static AST inspection (`E501`) and, if you turn on `require_behavior_coverage`, values and configuration too.
  - **Spec → Code Grounding:** Every active specification reaches code-bound leaf specs (`E502`).
  - **Lean 4 → Spec Dual Tree:** Every active formal model/theorem either formalizes a grounded spec or is used by a grounded Lean artifact (`E503`).
- **Unified Verification Pipeline (`spec run`):** Executes application tests alongside IR structure checks, AST binding resolution, and—when configured—Lean 4 `lake build` + `sorry` scan and differential Python ↔ Lean conformance checks before sealing `.spec/spec.lock`.
- **Specifications Compared Before They Are Written:** `spec node neighbors` finds the existing specifications close to a new or changed one, so that copies and contradictions surface early. A contradiction waits for your decision in Approvals.
- **Search by Meaning on Your Computer:** EmbeddingGemma 2 runs in a small C library, without PyTorch, and no text leaves your computer. Google Gemini is the alternative. Without either, search uses words. The [usage guide](docs/usage.md#local-model-and-c-code) lists the systems and graphics cards that were tested.
- **Optional Local NiceGUI Dashboard (`spec dashboard`):** pages for Approvals, Activity Log, Todos, Specifications, Project Flows, Lean, Code Bindings, Code Complexity, Agent Workflows, Skills, Audit Reminders, Instructions, Exclusions, Verification Runs, Search, Docs and [Settings](docs/usage.md#settings), with WCAG 2.1 AA contrast in Light and Dark themes. [Live Activity](docs/usage.md#live-activity) shows what happens while it happens, on the Overview and on the Activity Log page, and a flow leads [from a specification to its code](docs/usage.md#from-a-flow-to-the-code). The [usage guide](docs/usage.md) describes them.
- **Stateful Best-Practice Workflows:** Built-in `feature`, `bugfix`, `commit_and_push`, `refactor`, `hotfix`, `release`, and `security_audit` workflows with non-bypassable verified and human approval gates.

---

## Install into a Python Project

Requires Python `>= 3.12`. Optional Lean 4 verification uses [`elan` / `lake`](https://lean-lang.org/).

The easiest way is the wheel, a single file with the whole package. You do not need Git or a copy of this repository. From the target project's activated virtual environment, run:

```bash
python -m pip install "groundcontrol[ui] @ https://github.com/DanieleFlo/GroundControl/raw/main/dist/groundcontrol-0.3.2-py3-none-any.whl"
spec version
```

You can also download [`groundcontrol-0.3.2-py3-none-any.whl`](https://github.com/DanieleFlo/GroundControl/raw/main/dist/groundcontrol-0.3.2-py3-none-any.whl) and install it from the folder where you saved it:

```bash
python -m pip install "./groundcontrol-0.3.2-py3-none-any.whl[ui]"
```

- Omit `[ui]` for the CLI only.
- Use `[local]` to search by meaning on your own computer. The model (about 1.5 GB) is downloaded in the background the first time; until then, search uses words only. It needs no compiler on Windows and Linux with Intel or AMD processors: see [Local model and C code](docs/usage.md#local-model-and-c-code).
- Use `[rag]` to search by meaning through Google Gemini instead: choose it in Settings, under Semantic search (requires `GEMINI_API_KEY`; keep credentials outside version control).
- Use `[all]` to install the dashboard and both providers.
- `pip` downloads the dependencies, so the installation needs an internet connection.
- `dist/` on `main` has only the latest version, and its file name changes with each release. For a reproducible installation, replace `main` in the address with a reviewed commit SHA.

To install from the source code instead, with Git:

```bash
python -m pip install "groundcontrol[ui] @ git+https://github.com/DanieleFlo/GroundControl.git@main"
```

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

To get the real value out of GroundControl (and to uncover its own limitations early), **every non-trivial change should be tracked**.

Work is tracked in Todos. A Todo has a plan with tasks, and each task names the Agent Workflow to follow, such as `feature` or `bugfix`. Save this plan as `plan.json`:

```json
{
  "problem": "Submitted orders are not recorded.",
  "outcome": "Every accepted order gets an ID.",
  "tasks": [
    {
      "id": "TD-0001-T1",
      "title": "Record submitted orders",
      "workflow_id": "feature",
      "acceptance": ["A valid order returns an ID."],
      "verification": ["Run spec run."],
      "subtasks": [{ "id": "TD-0001-T1-S1", "title": "Write the failing test" }]
    }
  ]
}
```

Use the Todo ID and the revision that each command returns:

```bash
spec todo create --title "Record submitted orders"
spec workflow show feature
spec todo plan publish TD-0001 --file plan.json --if-revision 1
spec todo plan task-status TD-0001 TD-0001-T1 --status in_progress --if-revision 2
spec todo plan next TD-0001
```

Adapt the contract and binding below to a real symbol in your project, choosing an unused ID and checking suggested symbol names:

```bash
spec node create --id S001 --kind spec --title "Submit orders" --intent "Record accepted orders." --req "R01|event_driven|WHEN a valid order is submitted, the system SHALL return an order ID." --scenario "Accepted order|a valid order|the order is submitted|an ID is returned"
spec coverage --suggest
spec bind S001 --path src/shop/orders.py --symbol shop.orders.submit_order
spec tree
spec audit
```

The CLI emits structured JSON. Exit code `3` indicates a pending human decision—review the comparative diff under **Approvals** in the dashboard and wait for the decision before continuing the protected operation.

- **Why Todos matter:** people see on `/todos` what the agent is doing, what is blocked and what is waiting for approval.
- **Suggestions are always open:** an agent that meets a bug, friction or a missing feature in GroundControl sends a proposal to `/approvals`:
  ```bash
  spec suggest --title "..." --problem "..." --proposal "..." --request-approval
  ```
  Approving it with **`implement`** creates an active specification, which stays ungrounded (`E502`) until code implements it.

---

## Changing a Requirement During a Task

If a requirement changes while you work, update the specification before the code. Preview the change, then apply it with a reason:

```bash
spec node update S001 --file patch.json --dry-run
spec node update S001 --file patch.json --rationale "Reject empty orders before assigning an ID"
```

Changing or removing an active requirement waits for a human decision in **Approvals**. Add the specification to `spec_ids` of the task in the plan, and add a regression test for the new behavior.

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

`spec inspect` lists Python files by descending complexity. Both inspection and `spec run` block with `E506` when a score exceeds `complexity_limit` in `.spec/config.json` (default `85`). Equality passes. You can change the limit on `/complexity`. `E505` indicates unreadable or invalid source. `E504` identifies a change without a matching Todo task when `require_todo_traceability` is enabled. The score is logical AST statements divided by 20, plus three points per distinct bound specification, plus one sixth of the file's branching complexity. The latter starts at one and counts conditionals, loops, exception handlers, comprehension generators, match cases, and additional boolean operands. This is a Python maintenance heuristic; Lean proves monotonicity of the gate, and Lean proof size is independent of Python control flow and contributes no points.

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

- `main` contains the installable package (`src/groundcontrol/`), its wheel (`dist/`) and the documentation for its users.
- `dev` contains GroundControl's own self-hosted specifications (`.spec/`), Lean 4 proofs (`formal/`), full test suite (`tests/`), and `uv` development setup.

---

## Credits, Citation and License

GroundControl was built only through agentic programming with [Claude Code](https://claude.com/product/claude-code) (Anthropic), [Codex](https://openai.com/codex/) (OpenAI) and [Google Antigravity](https://antigravity.google/) (Google). It is an independent project that these companies do not sponsor or endorse.

- [CREDITS.md](CREDITS.md) lists the tools, ideas and papers behind the project.
- [CITATION.cff](CITATION.cff) has the details to cite GroundControl.
- The code is released under the [MIT License](LICENSE). The bundled elkjs library keeps the Eclipse Public License 2.0, and the code of the local model adapted from ds4 keeps its MIT License: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
