---
id: guide:what-goes-into-main
category: guides
---

# What goes into main

Which parts of this repository are published on main and which stay on dev.

**Chapters**

- L19-27 ~137 tok Who each branch is for — main serves other projects, dev develops GroundControl
- L29-49 ~388 tok What goes into main and what stays on dev — Classification of every component
- L51-60 ~176 tok Files with a different version on main — README and pyproject, commands, licenses
- L62-70 ~202 tok The wheel on main — Version, build and size
- L72-81 ~142 tok Why main gets a commit and not a merge — What a normal merge does to both branches
- L83-89 ~98 tok Keep this guide current — When to update it and who checks

## Who each branch is for

> main serves other projects, dev develops GroundControl

`main` is for people who install GroundControl to manage their own repository. `dev` is where GroundControl manages itself. Both have the same `src/groundcontrol/`.

The package is enough for a new user: `spec init` creates the configuration, the portable workflows, the bundled skills, a base wiki and `AGENTS.md` in their project. A copy of ours in `main` would only show them the history of another project.

Daniele confirmed the classification on 2026-12-30.

## What goes into main and what stays on dev

> Classification of every component

Everything that is not in the column for `main` stays on `dev`.

| Component | Goes into `main` | Stays on `dev` |
|---|---|---|
| Code | `src/groundcontrol/`, identical to `dev` | |
| Skills | `src/groundcontrol/services/templates/skills/` | `.agents/skills/`, with the repository-only `groundcontrol-dashboard-ui` |
| Agent Workflows | those in `default_workflows()` | `.spec/workflows/`, with the repository-only `release_to_main` |
| Wiki | the code that builds it, `docs/usage.md` | `.spec/wiki/`, `docs/raw/`, `docs/wiki/`, `docs/index/`, `docs/index.md`, `docs/log.md` |
| Project Flows | the feature | `.spec/flows/` |
| Lean | the feature | `formal/` |
| Specifications, edges, code bindings, instructions | the features | `.spec/nodes/`, `.spec/edges/`, `.spec/bindings/`, `.spec/instructions/`, `.spec/config.json`, `.spec/spec.lock` |
| Todos, approvals, runs, audits, activity | the features | local records, ignored by Git on every branch |
| Wheel | `dist/`, only the file of the current version, built from the content of `main` | nothing: `.gitignore` excludes `dist/` |
| Tests | | `tests/`, because many read our `.spec/` and `formal/` |
| Root files | `.gitignore`, `README.md`, `pyproject.toml`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `CREDITS.md`, `CITATION.cff` | `AGENTS.md`, `uv.lock`, `spec-engine-specifica-tecnica.md` |

Something useful to every project belongs in the package, so that `spec init` installs it. Do not copy it to `main` by hand.

## Files with a different version on main

> README and pyproject, commands, licenses

- `README.md`: `main` explains how to install and use the package, `dev` how to develop it. Start from the version already on `main` and update what changed.
- `pyproject.toml`: take the `dev` version without `[dependency-groups]`, `[tool.pytest.ini_options]`, `[tool.ruff]` and `[tool.ruff.lint]`.

Before a release, run every command of the `main` README and of `docs/usage.md` in a new project. Until 2026-12-30 both described `spec workflow start`, which no longer existed.

When a bundled library changes, update its version and license in `THIRD_PARTY_NOTICES.md` and in the `license` field of `pyproject.toml`.

## The wheel on main

> Version, build and size

Many users download only the wheel and install it in their repository, so it must contain everything: code, dashboard files, bundled skills and the licenses.

- Raise the version for each release. `pip` may keep the installed copy when the number is the same. A test checks that `pyproject.toml`, `__init__.py`, `CITATION.cff` and `docs/usage.md` agree; the README of `main` needs the same links.
- Build it from the assembled tree with `uv build --wheel`, delete the old wheel and add the new one with `git add -f`. Two builds of the same files give the same checksum.
- Each wheel adds about 1 MB to the history of `main`. If that becomes a problem, attach the wheel to a GitHub Release instead: it needs a tag and either an automation or an upload by hand.

## Why main gets a commit and not a merge

> What a normal merge does to both branches

A release commit contains only the files in the table and has the previous `main` as its only parent. Its message names the `dev` commit.

- `git merge dev` on `main` brings in every self-hosted file. In a trial on 2026-12-30 it also gave 12 conflicts.
- If `main` recorded `dev` as a parent, merging `main` back would delete our files from `dev`: 1540 files became 80 in the trial.

For the same reason, never merge `main` into `dev`. Apply a fix made on `main` to `dev` by hand.

## Keep this guide current

> When to update it and who checks

Update the table in the same change that adds, moves or removes a component or a file at the root of the repository or of `docs/`. When the place of something is doubtful, ask the user.

The first stage of the `release_to_main` workflow compares the table with the files on `dev` and stops for an entry that nobody has classified.
