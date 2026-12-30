# Comparisons & Decisions

[Back to Wiki Index](../index.md)

- [DEC001 — Canonical JSON Storage with Rebuildable SQLite FTS5 Index](../wiki/comparisons/dec001-canonical-json-storage-with-rebuildable-sqlite-fts5-index.md) ~504 tok — Use canonical Git-friendly JSON files in .spec/ as the single source of truth with a rebuildable SQLite FTS5 derived index.
  - L22-25 ~50 tok Consequences — Every IR change produces clean, reviewable Git diffs and deterministic snapshot hashes.
  - L27-30 ~35 tok Alternatives — Store authoritative specifications directly inside SQLite
- [DEC002 — No Automatic Python-to-Lean Transpiler](../wiki/comparisons/dec002-no-automatic-python-to-lean-transpiler.md) ~434 tok — Co-design concrete Lean 4 formal models alongside specifications without attempting automatic Python-to-Lean transpilation.
  - L22-25 ~51 tok Consequences — Lean 4 proves abstract domain invariants cleanly and reproducibly via lake build.
  - L27-30 ~26 tok Alternatives — Build an automatic Python AST to Lean 4 transpiler
- [DEC003 — Dedicated Frontend Asset Separation and Layered Accessibility Overrides](../wiki/comparisons/dec003-dedicated-frontend-asset-separation-and-layered-accessibility-ov.md) ~508 tok — Keep CSS, JS, and HTML templates in dedicated asset files and apply the accessibility overrides in the CSS cascade layer `overrides`.
  - L22-25 ~54 tok Consequences — Assets are loaded cleanly via assets/loader.py with mtime-aware caching.
  - L27-30 ~37 tok Alternatives — Keep CSS/HTML inline inside NiceGUI Python page modules
