---
id: guide:working-in-this-repository
category: guides
---

# Working in this repository

Practices that hold only in this repository and that the code does not state.

## Run the checks on Windows

> CLI path, encoding and the four parallel test groups

The `spec` command is not on PATH in tool shells. Run `.venv/Scripts/spec.exe` from the repository root and set `PYTHONIOENCODING=utf-8` in Git Bash.

The whole test suite takes several minutes in one process and about one minute in four. Split the files of `tests/` in four groups and start one `pytest` for each, with its own `--basetemp` and with `-p no:cacheprovider --no-cov -W error::ResourceWarning`. Measure the 100% coverage separately: parallel processes would overwrite the same coverage file.

`spec run` checks the whole working tree. When another task is changing the same tree, agree on the order first, because its unfinished work fails your run too.

## Look at every page before calling it done

> Live browser checks for dashboard work

A change under `src/groundcontrol/dashboard/` is finished only after somebody has looked at the live page and used its controls: light and dark theme, phone width, main actions. Automated tests passed on a page whose design was not good enough.

The scripts `tests/live_*.py` open the installed Chrome. Start one with `uv run --no-sync --with playwright==1.63.0 python tests/live_skills.py <screenshot-folder>`.

New buttons use the shared catalog in `src/groundcontrol/config/conventions.py`.

## Store local records

> One pattern for data that stays out of Git

Records of use, such as Todos, audit reminders and activity, are not specifications: they stay outside Git and outside the snapshot.

1. Create the store in `src/groundcontrol/storage/` as a subclass of `LocalDatabase`. It creates the folder under `.spec/` with its own `.gitignore`, closes the connection and starts write transactions immediately.
2. Put the logic in a service. The CLI and the dashboard call the service and never the store.
3. Use SQLite even for a simple list of events. In a test with 8 processes a JSON Lines file kept 2,126 of 2,400 events, SQLite kept all of them.

## Add a public symbol, command or error code

> What the checks expect besides the code

- Every public class and function under `src/groundcontrol/` needs a binding: `spec bind S011 --module src/groundcontrol/services/wiki_index.py` binds all the new ones of a file.
- Moving a bound symbol leaves the old binding behind and `E205` stops the verification. Remove it with `spec bindings remove`; for a protected specification this waits for the user.
- An error code used by a command belongs in `ERROR_OUTCOMES` in `src/groundcontrol/config/conventions.py`, which gives each outcome one exit code.
- A file may not go over the complexity limit shown in `/complexity`. Split it by responsibility before it gets there.
