---
id: S004
kind: contract
category: entities
scope: groundcontrol.binding
revision: 5
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S004 — Static Python AST Binding and Safe Source Preview

Bind leaf specifications statically to Python symbols via AST parsing without importing project code, providing root-bounded source previews and leaf anchors for the specification tree.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `5`
- **Scope:** `groundcontrol.binding` | **Effective Policy:** `approval_required` (from `DOM001`)


**Chapters**

- L32-36 ~21 tok Inputs — rel_path: str (inside project root)
- L38-40 ~33 tok Outputs — BindingRecord with status (resolved|missing|ambiguous|error), source_hash, ast_hash…
- L42-44 ~18 tok Preconditions — Target file path stays strictly inside project_root.
- L46-49 ~47 tok Postconditions — Unique AST match produces resolved with deterministic hashes.
- L51-55 ~30 tok Errors — Path outside authorized project root
- L57-73 ~206 tok Requirements — Binding resolution SHALL parse Python files statically via ast.parse without executing or…
- L75-90 ~220 tok Scenarios — GIVEN File pkg.py inside project root defines a single unique_fn
- L92-94 ~19 tok Assumptions — Target Python files are UTF-8 encoded valid Python syntax.
- L96-98 ~16 tok Out Of Scope — Dynamic runtime monkey-patch symbol discovery.

## Inputs

- spec_id: str
- rel_path: str (inside project root)
- qualified_name: str

## Outputs

- BindingRecord with status (resolved|missing|ambiguous|error), source_hash, ast_hash, signature_hash, line_start, line_end

## Preconditions

- Target file path stays strictly inside `project_root`.

## Postconditions

- Unique AST match produces `resolved` with deterministic hashes.
- Zero or multiple matches produce explicit `missing` or `ambiguous` statuses without silent rebinding.

## Errors

- Path outside authorized project root
- SyntaxError during static AST parse
- E205 missing/ambiguous binding

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Binding resolution SHALL parse Python files statically via `ast.parse` without executing or importing target modules.

### Requirement: REQ-02 (`unwanted`)

If zero or multiple AST symbols match a binding, then `BindingService` SHALL report `missing` or `ambiguous` explicitly and MUST NOT silently rebind.

### Requirement: REQ-03 (`ubiquitous`)

Read-only source previews MUST reject any path resolving outside `project_root`.

### Requirement: REQ-04 (`ubiquitous`)

When binding resolution targets a registered non-Python file-level web asset (.js, .css, .html) under S043, BindingService SHALL delegate resolution and fingerprinting to WebAssetSymbolResolver without executing the asset while enforcing the same project_root path boundary and deterministic hashing.

## Scenarios

#### Scenario: Resolve unique Python symbol statically
- **GIVEN** File `pkg.py` inside project root defines a single `unique_fn`
- **WHEN** A binding is registered for `pkg.unique_fn`
- **THEN** Status is `resolved` with populated `source_hash`, `ast_hash`, and `signature_hash`

#### Scenario: Block path traversal in source preview
- **GIVEN** A caller requests a source preview for `../../etc/passwd`
- **WHEN** `read_source_preview` validates the path
- **THEN** The call returns `ok=False` without reading outside the project root

#### Scenario: Resolve file-level web asset inside project root
- **GIVEN** File src/groundcontrol/dashboard/assets/js/todos.js exists inside project root
- **WHEN** A binding is registered for the asset path
- **THEN** Status is resolved with deterministic source_hash, ast_hash, signature_hash, and line range spanning the file

## Assumptions

- Target Python files are UTF-8 encoded valid Python syntax.

## Out Of Scope

- Dynamic runtime monkey-patch symbol discovery.

## Code Bindings

- `B003` → `groundcontrol.services.binding.BindingService.resolve_binding` in `src/groundcontrol/services/binding.py` (`resolved`)
- `B103` → `groundcontrol.dashboard.pages.bindings.register_bindings_pages` in `src/groundcontrol/dashboard/pages/bindings.py` (`resolved`)
- `B164` → `groundcontrol.services.binding.sha256_text` in `src/groundcontrol/services/binding.py` (`resolved`)
- `B165` → `groundcontrol.services.binding.ast_fingerprint` in `src/groundcontrol/services/binding.py` (`resolved`)
- `B166` → `groundcontrol.services.binding.signature_fingerprint` in `src/groundcontrol/services/binding.py` (`resolved`)
- `B167` → `groundcontrol.services.binding.BindingService` in `src/groundcontrol/services/binding.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [S002 — Unified Verification Pipeline Always Runs Application Tests](../entities/s002-unified-verification-pipeline-always-runs-application-tests.md) (`depends_on`)
- [S020 — Coverage Reporting, Fast Static Inspection, and Lean Formal Artifact CLI](../entities/s020-coverage-reporting-fast-static-inspection-and-lean-formal-artifa.md) (`depends_on`)
- [S023 — Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts](../concepts/s023-hierarchical-trunk-branch-leaf-grounding-for-specifications-and-.md) (`constrains`)
- [THM004 — Static AST Binding Unique Symbol & Root Containment Theorem](../concepts/thm004-static-ast-binding-unique-symbol-root-containment-theorem.md) (`formalizes`)
- [S026 — File, Symbol, and Inline Code Exclusion Rules & Dedicated Management Page](../entities/s026-file-symbol-and-inline-code-exclusion-rules-dedicated-management.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
