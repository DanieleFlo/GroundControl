# GroundControl

GroundControl links project requirements to Python symbols, tests and optional Lean 4 proofs.
Use the `spec` CLI to track changes and verify a project. The optional dashboard lets
reviewers inspect the graph, read specifications and resolve approval requests.

## Install into a Python project

Use Python 3.12 or later and Git access to this repository. From the target
project's activated virtual environment, install the CLI and dashboard.

```bash
python -m pip install "groundcontrol[ui] @ git+https://github.com/DanieleFlo/GroundControl.git@main"
spec version
```

Omit `[ui]` for CLI only. Use `[all]` to include the optional Google embedding
provider. Keep its credentials outside version control. For reproducible deployments
replace `main` with a reviewed commit SHA.

## Initialize the target repository

Run these commands at the root of the project you want to manage.

```bash
spec init --name Shop
spec bootstrap
spec dashboard
```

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

```bash
spec workflow start feature --task "Record submitted orders"
spec workflow tasks --state active
spec workflow current --task TSK-001
```

Use the ID returned by the first command. Follow the stage instructions and use
`spec workflow next` to advance. To discuss an idea first, add `--proposed`
to the start command and use `spec workflow activate --task TSK-001` when ready.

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
spec wiki query "submit orders" --hops 1
spec wiki read S001 --level summary
```

`spec inspect` provides fast diagnostics. `spec run` executes application tests,
checks bindings and evaluates applicable proof and conformance requirements.
Resolve uncovered symbols (E501), ungrounded specifications (E502) and
ungrounded formal artifacts (E503) using the reported IDs. Keep source material
in `docs/raw/` and regenerate derived pages after changing the specifications.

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
