# GroundControl — LLM Wiki Index

> Compiled from GroundControl IR | Snapshot: `ba79d7789ae8`
> `L16-28 ~128 tok` gives the lines and size of a chapter. Read only those lines of the file, or run `spec wiki read <page>#<chapter>`. History is in [log.md](log.md).

## Guides

- [How the wiki works](wiki/guides/how-the-wiki-works.md) ~707 tok — Where the parts of the wiki are and why they are built this way.
  - L10-24 ~215 tok What agents write and what the system writes — Texts come from agents, everything else is derived
  - L26-34 ~183 tok How line ranges stay correct — Computed from the final file and checked by lint
  - L36-42 ~107 tok Why pages do not show the snapshot — Small diffs and pages that are stale only when their text is
  - L44-52 ~163 tok How search chooses chapters — Ranking, limits and measured results
- [Working in this repository](wiki/guides/working-in-this-repository.md) ~722 tok — Practices that hold only in this repository and that the code does not state.
  - L10-18 ~188 tok Run the checks on Windows — CLI path, encoding and the four parallel test groups
  - L20-28 ~145 tok Look at every page before calling it done — Live browser checks for dashboard work
  - L30-38 ~164 tok Store local records — One pattern for data that stays out of Git
  - L40-47 ~179 tok Add a public symbol, command or error code — What the checks expect besides the code

## Project Documents

- [GroundControl](usage.md) ~3022 tok — GroundControl links project requirements to Python symbols, tests and optional Lean 4 proofs.
  - L7-19 ~129 tok Install into a Python project — Use Python 3.12 or later and Git access to this repository. From the target
  - L21-47 ~318 tok Initialize the target repository — Run these commands at the root of the project you want to manage.
  - L49-74 ~290 tok Track a change — Use the ID returned by the first command. Follow the stage instructions and use
  - L76-100 ~269 tok Verify and document — spec inspect provides fast diagnostics. spec run executes application tests,
  - L102-113 ~170 tok Reviewing requirement changes — Preview a migration with spec node update S001 --file patch.json --dry-run.
  - L115-125 ~320 tok Skills — Open Skills at /skills to see the agent skills of the project. Each one is a folder with…
  - L127-143 ~376 tok Audit reminders — Open Audit Reminders at /audits to be reminded of recurring checks, such as a bug hunt or…
  - L145-191 ~1075 tok Multimedia Todos — Open Todos at /todos in the local dashboard. Create a title, then add notes, paste an…

## Specifications and Reports

- [Overviews](index/overviews.md) ~3004 tok — chapters of 7 page(s)
- [Entities (Domains, Specs, Contracts, Models)](index/entities.md) ~19037 tok — chapters of 83 page(s)
- [Concepts (Invariants, Constraints, Theorems)](index/concepts.md) ~4442 tok — chapters of 94 page(s)
- [Comparisons & Decisions](index/comparisons.md) ~388 tok — chapters of 3 page(s)

## Raw Source Summaries

- [Summary — Frontend Specification](wiki/summaries/2026-12-14-frontend-specification.md) ~406 tok — NiceGUI 11-page dashboard specification and generalized HITL approval notification workflow.
  - L14-19 ~135 tok Related Wiki Pages — S005 — Frontend Notification and Before/After Diff Approval Gate
  - L21-36 ~157 tok Source Excerpt
- [Summary — GroundControl Technical Specification](wiki/summaries/2026-12-14-groundcontrol-technical-specification.md) ~475 tok — Original consolidated technical and functional blueprint of GroundControl.
  - L14-21 ~189 tok Related Wiki Pages — PRJ001 — GroundControl
  - L23-40 ~157 tok Source Excerpt
- [Summary — Implementation Tasks](wiki/summaries/2026-12-14-implementation-tasks.md) ~314 tok — Historical implementation task checklist for GroundControl core and NiceGUI frontend.
  - L14-17 ~47 tok Related Wiki Pages — PRJ001 — GroundControl
  - L19-30 ~157 tok Source Excerpt
- [Project Flows: Literature Survey & Clustering Benchmark Summary](wiki/summaries/project-flows-clustering-research.md) ~314 tok — Summarizes the research foundations and empirical benchmarks behind GroundControl Project Flows (`S054`…

## Raw Sources — Immutable

- [2026-12-14-frontend-specification.md](raw/2026-12-14-frontend-specification.md) _(immutable raw source)_
- [2026-12-14-groundcontrol-technical-specification.md](raw/2026-12-14-groundcontrol-technical-specification.md) _(immutable raw source)_
- [2026-12-14-implementation-tasks.md](raw/2026-12-14-implementation-tasks.md) _(immutable raw source)_
- [project-flows-clustering-research.md](raw/project-flows-clustering-research.md) _(immutable raw source)_
