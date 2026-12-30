---
id: FM003
kind: formal_model
category: entities
scope: groundcontrol.compiler
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
---

# FM003 — GroundControl.Verification Formal Model

Formalizes unified verification pipeline guarantees, snapshot-stable lock updates, Lean gate enforcement, and 100% quality gates.

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.compiler` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Module:** GroundControl.Verification
- **Path:** formal/GroundControl/Verification.lean

## Outgoing Relations

- `depends_on` → [FM001 — GroundControl.Core Foundational Formal Model](../entities/fm001-groundcontrol-core-foundational-formal-model.md) (GroundControl.Verification imports FM001)
- `parent_of` → [THM002 — Unified Verification Always-Run Tests & Snapshot Stability Theorem](../concepts/thm002-unified-verification-always-run-tests-snapshot-stability-theorem.md)
- `parent_of` → [THM016 — 100% Coverage & Zero-Warning Quality Gate Theorem](../concepts/thm016-100-coverage-zero-warning-quality-gate-theorem.md)
- `parent_of` → [THM030 — Changed verification inputs invalidate a stable snapshot](../concepts/thm030-changed-verification-inputs-invalidate-a-stable-snapshot.md)
- `parent_of` → [THM031 — Missing, skipped or failed evidence prevents conformance](../concepts/thm031-missing-skipped-or-failed-evidence-prevents-conformance.md)
- `parent_of` → [THM032 — Increasing file metrics preserves a refactoring requirement](../concepts/thm032-increasing-file-metrics-preserves-a-refactoring-requirement.md)
- `parent_of` → [THM041 — Pytest command detection and non-duplicating JUnit attachment soundness](../concepts/thm041-pytest-command-detection-and-non-duplicating-junit-attachment-so.md)
- `parent_of` → [THM063 — Backward-chaining traceability gate soundness (E504)](../concepts/thm063-backward-chaining-traceability-gate-soundness-e504.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM002 — Unified Verification Always-Run Tests & Snapshot Stability Theorem](../concepts/thm002-unified-verification-always-run-tests-snapshot-stability-theorem.md) (`depends_on`)
- [THM016 — 100% Coverage & Zero-Warning Quality Gate Theorem](../concepts/thm016-100-coverage-zero-warning-quality-gate-theorem.md) (`depends_on`)
- [THM030 — Changed verification inputs invalidate a stable snapshot](../concepts/thm030-changed-verification-inputs-invalidate-a-stable-snapshot.md) (`depends_on`)
- [THM031 — Missing, skipped or failed evidence prevents conformance](../concepts/thm031-missing-skipped-or-failed-evidence-prevents-conformance.md) (`depends_on`)
- [THM032 — Increasing file metrics preserves a refactoring requirement](../concepts/thm032-increasing-file-metrics-preserves-a-refactoring-requirement.md) (`depends_on`)
- [THM063 — Backward-chaining traceability gate soundness (E504)](../concepts/thm063-backward-chaining-traceability-gate-soundness-e504.md) (`depends_on`)
- [THM086 — A folder adds up the files above the limit of its parts, and a higher limit never adds one](../concepts/thm086-a-folder-adds-up-the-files-above-the-limit-of-its-parts-and-a-hi.md) (`depends_on`)
- [THM087 — The mean of a folder lies between its minimum and maximum](../concepts/thm087-the-mean-of-a-folder-lies-between-its-minimum-and-maximum.md) (`depends_on`)
- [THM089 — The Lean scan ignores comments and reports the same word in code](../concepts/thm089-the-lean-scan-ignores-comments-and-reports-the-same-word-in-code.md) (`depends_on`)
- [THM091 — Complexity and traceability failures have independent diagnostic codes](../concepts/thm091-complexity-and-traceability-failures-have-independent-diagnostic.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
