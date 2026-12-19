---
id: S043
kind: spec
category: entities
scope: groundcontrol.bindings
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2ced834c1458
---

# S043 — Multi-language symbol binding registry supporting C, C++, CUDA, and Metal sources

Resolve, fingerprint, preview, and ground leaf specifications against non-Python C/C++/CUDA/Metal symbols via an extensible per-extension binding resolver registry while keeping Code-to-Spec coverage opt-in for non-Python files.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.bindings` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Resolve, fingerprint, preview, and ground leaf specifications against non-Python C/C++/CUDA/Metal symbols via an extensible per-extension binding resolver registry while keeping Code-to-Spec coverage opt-in for non-Python files.


## Requirements

### Requirement: R01 (`event_driven`)

WHEN spec bind targets a C, C++, CUDA, or Metal source file (.c, .h, .cc, .cpp, .cxx, .hpp, .hh, .hxx, .cu, .cuh, .m, .mm), the system SHALL resolve functions, methods, structs, classes, and enums with line ranges, source_hash, normalized ast_hash, and signature_hash.

### Requirement: R02 (`ubiquitous`)

The system SHALL count resolved non-Python bindings as valid leaf spec groundings and invalidate spec.lock when the bound non-Python symbol changes.

### Requirement: R03 (`ubiquitous`)

The complexity analyzer SHALL ignore non-Python files and required_coverage_paths SHALL remain Python-only by default unless non-Python extensions are explicitly opted in.

## Scenarios

#### Scenario: C++ namespaced function binding
- **GIVEN** a hybrid repository contains a namespaced C++ function in a .h header
- **WHEN** spec bind attaches a leaf spec to the symbol and spec run executes
- **THEN** the binding resolves with line bounds and hashes, grounds the spec without E502 or E505, and invalidates spec.lock when the function body changes

## Code Bindings

- `B251` → `groundcontrol.services.symbol_resolvers.SymbolResolver` in `src/groundcontrol/services/symbol_resolvers.py` (`resolved`)
- `B252` → `groundcontrol.services.symbol_resolvers.CFamilySymbolResolver` in `src/groundcontrol/services/symbol_resolvers.py` (`resolved`)
- `B253` → `groundcontrol.services.symbol_resolvers.build_symbol_resolver_registry` in `src/groundcontrol/services/symbol_resolvers.py` (`resolved`)
- `B254` → `groundcontrol.services.symbol_resolvers.preview_language_for_path` in `src/groundcontrol/services/symbol_resolvers.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM043 — Multi-language binding lock invalidation and opt-in coverage soundness](../concepts/thm043-multi-language-binding-lock-invalidation-and-opt-in-coverage-sou.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
