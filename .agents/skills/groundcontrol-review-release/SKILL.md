---
name: groundcontrol-review-release
description: Verify a project with GroundControl before closing tasks, committing or publishing.
managed-by: groundcontrol
---

# Review and publication

Read the active task, applicable project instructions and repository contribution guide.
Review changed code, tests, bindings and documentation against the affected specifications.
Use the project's configured test, coverage, lint and build commands.
Check formal proofs and implementation conformance separately when applicable.

~~~bash
spec coverage
spec audit
spec wiki compile
spec wiki lint
spec run
~~~

## Windows verification fallback

If `uv run --no-sync` cannot write its interpreter cache but the project virtual
environment is already installed, invoke its executables directly from the project root.
Add the virtual environment and Lean toolchain to PATH so subprocesses use the same tools.
Use the project-specific test command and coverage flags in place of the pytest example.

~~~powershell
$env:PATH = "$PWD\.venv\Scripts;$env:USERPROFILE\.elan\bin;$env:PATH"
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\pytest.exe
.\.venv\Scripts\spec.exe coverage
.\.venv\Scripts\spec.exe audit
.\.venv\Scripts\spec.exe wiki compile
.\.venv\Scripts\spec.exe wiki lint
.\.venv\Scripts\spec.exe run
~~~

Alternatively, set `UV_CACHE_DIR` to a writable directory and keep using the
project's `uv run --no-sync` commands. Set `PYTHONIOENCODING=utf-8` for legacy
Python text consumers and configure PowerShell to decode UTF-8 CLI JSON.

Resolve failures and verify the current snapshot again after changes.
For Git publication, use the commit_and_push workflow. Inspect the staged diff for secrets,
local configuration and generated artifacts. Confirm the destination, obtain human approval
through the workflow gate and verify remote references after pushing.
