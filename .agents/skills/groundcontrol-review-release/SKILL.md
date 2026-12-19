---
name: groundcontrol-review-release
description: Executing the mandatory `I013` Clean Code & Law of Demeter review pass, full verification gate (`pytest` at 100% coverage with `-W error::ResourceWarning`, `ruff check .`, `spec run`, `spec wiki compile`, `spec wiki lint`), and `commit_and_push` (`I014`). Activate before completing any workflow task or committing/pushing changes.
managed-by: groundcontrol
---

# Code Review (`I013`), Full Verification & Safe Commit/Push (`I014`)

Never finish a task on `spec inspect` alone (`S020`). Every non-trivial task MUST pass full verification and an explicit code review audit before completion.

## 1. Full Verification Gate

Run the complete local verification suite:

```bash
# 1. Lint & formatting cleanliness (zero warnings/errors)
uv run --no-sync ruff check .

# 2. Full pytest suite with 100.00% statement coverage and strict ResourceWarning check
uv run --no-sync pytest --cov=src/groundcontrol --cov-report=term-missing -W error::ResourceWarning

# 3. Regenerate docs + AGENTS.md and lint wiki
uv run --no-sync spec wiki compile
uv run --no-sync spec wiki lint

# 4. Full GroundControl verification pipeline (structure, bindings, Lean 4, conformance, app tests, lockfile)
uv run --no-sync spec run
```

**Windows / PowerShell notes:**
- Prepend `$env:PATH = "$env:USERPROFILE\.elan\bin;$env:PATH";` so `lake` is found during `spec run`.
- Use `uv run --no-sync` (not bare `uv run`) if the dashboard server may be running, and use `;` instead of `&&` in PowerShell 5.1.
- If uv cache writes fail on Windows, set `UV_CACHE_DIR` to a writable directory or use the existing virtual environment directly. Prepend `$PWD\.venv\Scripts` to PATH for subprocesses, then run `.\.venv\Scripts\ruff.exe check .`, `.\.venv\Scripts\pytest.exe --cov=src/groundcontrol --cov-fail-under=100 -W error::ResourceWarning`, and `.\.venv\Scripts\spec.exe` for every required specification and wiki command.

## 2. Mandatory `I013` Code Review Checklist

Before advancing from `code_review` to `completed`, re-read all modified files and audit:
1. **Clean Code & Uniformity:** Single responsibility, concise focused functions, expressive English-only names (`I001`), zero dead code, consistent error handling and JSON envelopes.
2. **SRP & Law of Demeter (`I011`):** Every method lives on the class that owns its responsibility. Neither `cli/` nor `dashboard/` accesses `engine.repo.*`. SQLite connections close via `contextlib.closing`.
3. **Asset Separation & Hygiene:** CSS, JS, and HTML stay in dedicated asset/template files—never large inline blobs in Python.
4. **Quality Gates:** 100.00% pytest statement coverage, 100% Code/Spec/Lean coverage, `spec audit` 0 issues, `spec wiki lint` 0 issues, `spec run` all checks `passed`.
5. If you refactor anything during review, return to `implementation`, re-run all tests + `spec run`, and confirm the final `spec run` passes on the exact current snapshot.

## 3. Atomic Commits & Push Protocol (`I014`)

Follow the `commit_and_push` workflow before any `git commit` or `git push`:
- Inspect `git status` and `git diff` to ensure zero secrets, temporary scratch files, or untracked artifacts are staged.
- Use atomic Conventional Commits (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`).
- **Always obtain explicit human approval before running `git push` to a remote.**
