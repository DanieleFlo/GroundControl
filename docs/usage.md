# GroundControl

GroundControl links project requirements to Python symbols, tests and optional Lean 4 proofs.
Use the `spec` CLI to track changes and verify a project. The optional dashboard lets
reviewers inspect the graph, read specifications and resolve approval requests.

## Install into a Python project

GroundControl requires Python 3.12 or later. The easiest way is the wheel, a single file with the whole package. You do not need Git or a copy of this repository. From the target project's activated virtual environment, run:

```bash
python -m pip install "groundcontrol[ui] @ https://github.com/DanieleFlo/GroundControl/raw/main/dist/groundcontrol-0.3.2-py3-none-any.whl"
spec version
```

You can also download [`groundcontrol-0.3.2-py3-none-any.whl`](https://github.com/DanieleFlo/GroundControl/raw/main/dist/groundcontrol-0.3.2-py3-none-any.whl) and install it from the folder where you saved it:

```bash
python -m pip install "./groundcontrol-0.3.2-py3-none-any.whl[ui]"
```

- Omit `[ui]` for the CLI only.
- Use `[local]` to search by meaning on your own computer. The dashboard or `spec bootstrap` downloads [EmbeddingGemma 2](https://huggingface.co/google/embeddinggemma-2) (about 1.5 GB) in the background the first time. Until then, search uses words only. The model runs in C, without PyTorch, and [needs no compiler on most computers](#local-model-and-c-code). After the download it works offline, and no text leaves your computer. To avoid the download, turn off Semantic search in Settings.
- Use `[rag]` to search by meaning through Google Gemini instead: choose it in Settings, under Semantic search (requires `GEMINI_API_KEY`; keep credentials outside version control).
- Use `[all]` to install the dashboard and both providers.
- `pip` downloads the dependencies, so the installation needs an internet connection.
- `dist/` on `main` has only the latest version, and its file name changes with each release. For a reproducible installation, replace `main` in the address with a reviewed commit SHA.

To install from the source code instead, with Git:

```bash
python -m pip install "groundcontrol[ui] @ git+https://github.com/DanieleFlo/GroundControl.git@main"
```

### Local model and C code

The local model and some repeated reads run in a small C library. The package contains it, already compiled, for Windows and Linux on Intel and AMD processors (Linux with glibc 2.34 or later, such as Ubuntu 22.04 and Debian 12). `spec native status` says if a library is in use.

On other computers GroundControl compiles it the first time it prepares the local model, and again after an update. `spec native build` does the same at once, also where you prefer your own copy to the one in the package. Restart the dashboard afterwards. The compiler must already be on your computer, because GroundControl does not install one:

| System | Compiler |
|---|---|
| macOS | The developer tools: `xcode-select --install` |
| Linux | `clang` or `gcc`, with the C library headers |
| Windows | The one that comes with [Lean](https://lean-lang.org/install/) is enough, or `clang` |

Without a library and a compiler, or with `GROUNDCONTROL_NATIVE=0`, searches use words only and say why. Everything else works the same way in Python.

The model chooses the device by itself:

| Device | Used for | Tested |
|---|---|---|
| Processor with AVX2 and FMA | Searches and short texts, and everything when there is no graphics card | Windows and Linux |
| ARM processor with 64 bits | The same | Not yet: the code only compiles |
| NVIDIA or AMD card, with OpenCL | Many or long texts. Its normal driver is enough | NVIDIA on Windows. AMD not yet |
| Mac with Metal | Many or long texts | Not yet |

If a graphics card fails, the processor does the work.

## Initialize the target repository

Run these commands at the root of the project you want to manage.

```bash
spec init --name Shop
spec bootstrap
spec dashboard
```

On Windows, if `spec` is not on PATH and the project has a virtual environment,
use `.\.venv\Scripts\spec.exe bootstrap`. CLI JSON is encoded as UTF-8. For
legacy shell and Python consumers, set `$env:PYTHONIOENCODING = 'utf-8'` and
`[Console]::OutputEncoding = [System.Text.Encoding]::UTF8` before reading the output.

The dashboard runs locally. Use a second terminal for CLI commands.
Initialization creates project configuration and workflows in `.spec/`, a wiki in
`docs/`, reusable skills in `.agents/skills/` and an agent guide in `AGENTS.md`.
Review conflict warnings before replacing existing instructions. Run
`spec init --help` for alternative locations and conflict handling.

Check `.spec/config.json` before verification. Set `required_coverage_paths`
to the project's source roots and `testing.command` to its test command as
an array of arguments. Install the project's test dependencies in the same
environment. For example, a project using the default pytest runner needs
pytest and a nonempty test suite. Enable `require_lean` for a configured Lean
project with Lake available on PATH.

## Track a change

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

For example, adapt the following contract and binding to a real function in
your project. Choose an unused ID and check the suggested symbol names.

```bash
spec node create --id S001 --kind spec --title "Submit orders" --intent "Record accepted orders." --req "R01|event_driven|WHEN a valid order is submitted, the system SHALL return an order ID." --scenario "Accepted order|a valid order|the order is submitted|an ID is returned"
spec coverage --suggest
spec bind S001 --path src/shop/orders.py --symbol shop.orders.submit_order
spec tree
spec audit
```

The CLI emits structured JSON. Exit code 3 indicates a pending human decision.
Review the diff under **Approvals** in the dashboard and wait for the decision
before continuing the protected operation.

## Verify and document

```bash
spec inspect
spec run
spec wiki compile
spec wiki lint
spec wiki query "submit orders"
spec wiki read "wiki/entities/s001-orders.md#requirements"
spec wiki write working-here "Run the tests" --file text.md
```

`spec inspect` provides fast diagnostics. `spec run` executes application tests,
checks bindings and evaluates applicable proof and conformance requirements.
Resolve uncovered symbols (E501), ungrounded specifications (E502) and
ungrounded formal artifacts (E503) using the reported IDs. Keep source material
in `docs/raw/` and regenerate derived pages after changing the specifications.

A query returns at most five chapters with their lines, size and gist, so you open
only the one you need. `spec wiki write` adds a chapter to a guide: you give the page
name, the title and the text, and GroundControl composes the page, its line ranges,
the indexes and the log.

Commit the project definitions, bindings and workflows with the code they describe.
Keep credentials, caches and local operational records out of published artifacts.

## Reviewing requirement changes

Preview a migration with `spec node update S001 --file patch.json --dry-run`.
Review the original clauses in `diff.entries[].after.requirement_review`.
Matches use requirement IDs or exact statement text. A shared ID can hide a
change in meaning. Compare both versions and identify tests for the affected
boundaries before deciding. Missing matches deserve particular attention.

Changing or removing an active requirement, scenario or constraint through
an update or a batch requires a rationale and a human decision, even on a
mutable specification. Check the JSON status for `pending_approval` before
assuming that any changes have been applied.

## Live Activity

The **Live Activity** box of the Overview, beside **Project Flows**, lists what happens in the project while it happens, newest first: what agents and you do with `spec` commands or in the dashboard, and local Git operations.

The menu at its top has one checkbox for each type of event, and **All types** checks or unchecks all of them:

| Types | What they show |
|---|---|
| Changed directly, Changed after approval | Specifications changed without a request (yellow), or after an approval (green, with a link to the request) |
| Link | Links to code and between specifications |
| Approval requested, Approved, Not approved | Requests, and what was decided |
| Check passed, Check failed | Each `spec run` |
| Todo | Changes to Todos and their plans |
| Documentation | Wiki and generated files |
| Project | Settings, flows, audit reminders and skills |
| Command | Commands that changed nothing |
| Read | Commands that only read, such as `spec context` |
| Git | Commits, merges, pulls, pushes and branch changes |

- Equal events in a row share one line with a count. Scroll down for older events.
- While you read older events, or after **Pause**, new ones wait behind a button and the list does not move.
- A command that takes more than a second appears as **Running**. If its process is stopped, it becomes **Interrupted** after about half a minute.

The arrow at the top right of the box, or **Activity Log** in the menu, opens the same list on a page of its own. The box and the page share one choice of types. It is saved at once on this computer and is still there the next time you start the dashboard. You also find it under **Settings → Default views**.

The last 5000 events of the last 30 days are kept in the local, ignored `.spec/activity/` directory. An event holds IDs, titles, the command and its first argument, which for a search is the text that you searched. It never holds file contents, Todo notes or the author of a commit. Git events are read from Git's own local logs and are not copied.

## From a flow to the code

In **Project Flows**, select a specification in a diagram to see what is directly below it: its parts, the specifications that refine it, and its linked code. Each choice opens one more column, down to the source lines, while the diagram and the earlier steps stay visible. The path above the columns goes back to any step. With the keyboard, use the arrows and Enter to go down, and Escape to go back one step or to close the panel. On a narrow screen you see one step at a time.

If the project changes meanwhile, the opened path stays as far as it still exists.

## Skills

Open **Skills** at `/skills` to see the agent skills of the project. Each one is a folder with a `SKILL.md` in `.agents/skills/` or `.claude/skills/`; Claude Code reads the second one. The page shows whether a skill is custom, bundled with GroundControl, or bundled and modified, and names what makes a skill invalid. The list stays beside the selected skill; on a narrow screen you see one at a time.

- **Create** a skill from a name (lowercase letters, digits and hyphens), a description and Markdown instructions.
- **Import** a `SKILL.md`, or a `.zip` with one skill at its root or in one top folder, of at most 10 MB and 200 files. You see its content before you confirm. Nothing is executed, but agents follow imported instructions, so import only from sources you trust.
- **Edit** the `SKILL.md`. If the skill changed on disk after you opened it, nothing is saved.
- **Delete** the whole folder of one copy. The dashboard cannot undo this.
- **Install** or **restore** bundled skills. `spec skills sync --force` replaces a modified bundled skill, unless you remove its `managed-by` line.

When `AGENTS.md` lists other skills than the installed ones, the page links to **Docs & Reports**, where you regenerate it. Skills reached through a link are read-only here.

## Audit reminders

Open **Audit Reminders** at `/audits` to be reminded of recurring checks, such as a bug hunt or a security review. A reminder has a title, a prompt for the agent, at least one Agent Workflow, and a limit in days, in change points, or both. It becomes due when the first limit is reached, and sends one notification. It never starts an audit.

Change points are counted when `spec run` passes, by comparing the project with the previous passing run. Each changed source file is worth 1 plus its complexity score divided by the complexity limit (1 for files without a score, such as JS and CSS). Each affected specification adds 1, or 2 when it is protected. Tests, documentation and excluded files are not counted. The page of a reminder lists the changes counted since its last reset.

Select **Copy audit prompt** and paste the sentence into your agent to start the audit. You can also copy only the ID, postpone the reminder, or reset its timer. The agent has the same actions:

```bash
spec reminder create --title "Bug hunt" --prompt "Look for bugs in recent changes." --workflow bugfix --every-days 30 --every-points 60
spec reminder list --due
spec reminder show AUD-0001
spec reminder postpone AUD-0001 --if-revision 1 --days 7
spec reminder reset AUD-0001 --if-revision 2 --note "No findings"
```

Reset after the last `spec run` of the audit, otherwise its fixes are counted as new changes. Reminders and the change ledger live in the local, ignored `.spec/audits/` directory.

## Settings

Open **Settings** in the dashboard. The left menu then shows only the settings pages. **Back to dashboard** returns to the page you came from, and the number next to it opens the pending approvals.

- **Personal** settings are saved on this computer and never change the project:
  - **Appearance**: light or dark theme.
  - **Default views**: how Approvals, Unified Search and Docs & Reports open.
  - **Agent prompts**: the texts of the copy buttons. **What you copy** shows the result. Save, cancel or reset each prompt alone.
- **Project** settings are stored in `.spec/config.json` and shared through Git. A change makes a new `spec run` necessary:
  - **General**: name, description and folders.
  - **Verification & coverage**: tests, required checks and covered code.
  - **Governance**: what agents may change alone.
  - **Semantic search**: whether search by meaning is available, its model and what is indexed.

To change a project setting, use its switch, or the pencil at the end of its row. Enter saves and Escape cancels. A choice that makes a check or an approval rule weaker asks for a confirmation first. **Undo changes** restores the values from before you opened the page. With `spec dashboard --read-only`, project settings can only be read.

## Multimedia Todos

Open **Todos** at `/todos` in the local dashboard. Create a title, then add notes, paste an image or drop multiple files. Use the drag handle or arrow buttons to reorder blocks. Uploads are limited to 256 MiB per media file. Browser playback depends on the codec. The editor saves changes after a short pause. Check the saved indicator before closing the page.

Use **Open page** to navigate to a running frontend. Return to the Todo, select **Share tab**, choose that frontend in the browser picker and use **Capture frame**. By default the original is attached immediately. **Save image** stores the marked rendition and editable shapes. For private material, enable **Redact before uploading** before capturing. In that mode only the final flattened image is uploaded. Cancel discards the private frame. Stop sharing when finished. Localhost or a secure browser context is required for sharing. Pasting and importing work without screen sharing.

To launch a trusted local server from **Open page**, the dashboard operator can define `GROUNDCONTROL_PREVIEWS` as a JSON object in the environment before starting the dashboard. For example, with a static demo in a project subdirectory named `demo`, use the following PowerShell commands.

```powershell
$env:GROUNDCONTROL_PREVIEWS='{"Demo":{"cwd":"demo","argv":["python","-m","http.server","8310","--bind","127.0.0.1"],"url":"http://127.0.0.1:8310/"}}'
spec dashboard
```

Only configure trusted project directories and programs. Use a foreground server, a loopback HTTP URL with an explicit port and no secrets in arguments. Start reuses a listening port. Stop targets only a process the dashboard started. Keep the dashboard on loopback.

### From notes to completed work

```bash
spec todo create --title "Mobile save button"
spec todo list --state new
spec todo show TD-0001
spec schema --kind todo-plan
spec todo plan publish TD-0001 --file plan.json --if-revision 1 --dry-run
spec todo plan publish TD-0001 --file plan.json --if-revision 1
spec todo plan show TD-0001
spec todo search "keyboard" --state planned --mode hybrid
spec todo complete TD-0001 --if-revision 2
spec todo reopen TD-0001 --if-revision 3
spec todo export --dry-run
spec todo export
```

Use the actual ID and most recent revision from the CLI. A conflict requires rereading and merging local changes. Use `spec todo plan save` for a partial draft. Publishing requires a problem, an outcome and at least one task with a workflow, acceptance criteria and verification checks. [Track a change](#track-a-change) shows a complete plan.

Use **Cite in plan** or include an optional `evidence` array with objects containing a managed `path`, optional `caption`, `step`, `pin` and `seconds`. `spec todo attach TD-0001 --file photo.png --if-revision 1` copies a media file and returns its relative path. `spec todo edit` accepts a JSON object containing a title, the full ordered blocks array or both. Preserve block IDs. `spec todo plan withdraw` archives the publication and returns a planned item to new. Link work with repeatable `--task` and `--spec` flags at completion or via `spec todo link` and `spec todo unlink`. Links never advance task gates.

`spec todo export`, or **Generate TODO.md** on `/docs`, writes `TODO.md` in the project root: open Todos with their tasks as checkboxes, then new and completed Todos by title. Notes, media and evidence are left out. The file changes only when you ask for it, so run the command again after an update. A `TODO.md` that you wrote yourself is never replaced unless you confirm it on the page or pass `--force`. Git does not ignore the file by itself: add `/TODO.md` to `.gitignore` if the titles of your Todos are private.

Records and media live in the local, ignored `.spec/todos/` directory. Back up the entire directory while idle. No Todo content is included in the compiled wiki or verification snapshot. Search uses SQLite FTS5 and the local model, so Todo text stays on your computer. With Google Gemini, Todo text and queries are sent only if you set `GROUNDCONTROL_TODO_EMBEDDINGS=1` in the calling environment. No binary media is embedded. Without an available provider, or without that variable for Gemini, the result reports lexical fallback. Use the Todos scope of Unified Search or repeat `--state` on the CLI to narrow retrieval.
