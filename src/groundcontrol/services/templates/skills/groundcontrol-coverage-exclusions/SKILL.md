---
name: groundcontrol-coverage-exclusions
description: Maintaining 100% 3-dimension coverage (Code->Spec, Spec->Code Grounding, Dual Lean 4 Grounding), managing Python AST bindings (`spec bind`), and configuring transparent exclusions (`spec ignore` and inline directives). Activate when resolving `E205`, `E501`, `E502`, `E503` or excluding generated/non-domain files.
managed-by: groundcontrol
---

# Three-Dimension Coverage, Bindings & Transparent Exclusions

GroundControl tracks **three independent coverage dimensions**—100% in one never masks a gap in another:

1. **Code -> Spec (`E501`):** Every required public symbol (and file-level `.js`/`.css`/`.html` web asset when opted into `required_coverage_extensions`) under `required_coverage_paths` is bound to an active spec (or explicitly excluded).
2. **Spec -> Code Grounding (`E502`):** Every active specification is either a code-bound leaf or transitively connected to a code-bound leaf.
3. **Lean 4 Dual Grounding (`E503`):** Every active Lean 4 artifact either formalizes a grounded spec or is used by one.
4. **Backward-Chaining Todo Traceability (`E504`):** When `require_todo_traceability` is enabled and a verified `spec.lock` baseline exists, every code, web asset, or spec change must be declared in `spec_ids` of an `in_progress` or `done` PlanTask inside an open (`planned`/`failed`) Todo.

## 1. Diagnosing & Binding Code Symbols

```bash
spec coverage --suggest
spec bindings list
spec audit
```

Bind each new public class or function statically via Python AST, or bind first-party frontend assets (`.js`, `.css`, `.html`) at file level via `WebAssetSymbolResolver` (use `spec ignore` for third-party vendored bundles):

```bash
spec bind S001 --path src/shop/orders.py --symbol shop.orders.Order
spec bind S001 --path src/shop/orders.py --symbol shop.orders.submit_order
spec bind S007 --path src/shop/assets/app.js --symbol src/shop/assets/app.js --kind asset
```

If a symbol was renamed or moved, re-bind the updated qualified symbol via `spec bind <SPEC_ID> --path <FILE> --symbol <QUALIFIED_SYMBOL>` and remove stale candidate bindings via `spec bindings remove <BINDING_ID>` (respecting HITL governance on protected specs) so `missing_bindings` stays `0`.

## 2. Transparent Code & Documentation Exclusions

When files, globs, symbols, or line regions legitimately belong outside specification coverage or documentation indexing (e.g., generated code, vendored assets, scratch harnesses), use transparent exclusions instead of weakening coverage thresholds.

### CLI Rules (`.spec/config.json`)

```bash
spec ignore list
spec ignore preview
spec ignore add --kind path_glob --pattern "src/**/generated_*.py" --scope coverage --reason "Generated shim"
spec ignore toggle EXC-001 --disable
spec ignore remove EXC-001 --reason "Shim removed"
```

Supported kinds: `path_glob`, `symbol_pattern`, `code_region` (`path:start-end`).
Supported scopes: `coverage`, `search`, `all`.

### Inline Python Directives

Use exact comment directives (parsed via Python `tokenize`, so string literals are never falsely matched):
- `# groundcontrol: ignore` — Ignores the symbol/line directly on or immediately following the comment.
- `# groundcontrol: ignore-start` ... `# groundcontrol: ignore-end` — Ignores all symbols within the enclosed block.

### Non-Negotiable Boundary

- `.spec/` files can **never** be excluded (`E_PROTECTED_PATH`).
- Always verify conservation: `total_required_symbols + excluded_symbols_count == total_discovered_symbols`.
