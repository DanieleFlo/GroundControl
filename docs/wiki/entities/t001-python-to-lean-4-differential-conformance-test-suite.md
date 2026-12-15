---
id: T001
kind: test
category: entities
scope: groundcontrol.conformance
revision: 2
status: active
effective_policy: mutable
policy_source: T001
snapshot: 3e0f08e79c1a
---

# T001 — Python-to-Lean 4 Differential Conformance Test Suite

Verify Python Service Layer behavior conforms to all kernel-checked Lean 4 models across policy inheritance, HITL gates, workflow transitions, snapshot determinism, WCAG contrast, and UI preference isolation.

- **Kind:** `test` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.conformance` | **Effective Policy:** `mutable` (from `T001`)

## Details

- **Method:** differential
- **Oracle:** Run GroundControl.Graph.resolveEffectivePolicy on all 64 three-level policy combinations and compare protection ranks with Python. Missing or divergent results fail.
- **Path:** tests/test_lean_conformance.py

## Outgoing Relations

- `verifies` → [S002 — Unified Verification Pipeline Always Runs Application Tests](../entities/s002-unified-verification-pipeline-always-runs-application-tests.md) (Differential conformance test for S002)
- `verifies` → [S003 — Acyclic Specification Hierarchy and Conservative Policy Inheritance](../concepts/s003-acyclic-specification-hierarchy-and-conservative-policy-inherita.md) (Differential conformance test for S003)
- `verifies` → [S005 — Frontend Notification and Before/After Diff Approval Gate](../entities/s005-frontend-notification-and-before-after-diff-approval-gate.md) (Differential conformance test for S005)
- `verifies` → [S006 — Generalized Multi-Category Human-in-the-Loop Approvals](../entities/s006-generalized-multi-category-human-in-the-loop-approvals.md) (Differential conformance test for S006)
- `verifies` → [S012 — EU Accessibility Compliance (EN 301 549 / WCAG 2.1 AA) and Automated Contrast Auditing](../entities/s012-eu-accessibility-compliance-en-301-549-wcag-2-1-aa-and-automated.md) (Differential conformance test for S012)
- `verifies` → [S013 — Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates](../entities/s013-configurable-workflow-state-machine-with-non-bypassable-human-an.md) (Differential conformance test for S013)
- `verifies` → [S014 — Lean 4 Formalization Alignment and Separate Guarantee Matrix](../entities/s014-lean-4-formalization-alignment-and-separate-guarantee-matrix.md) (Differential conformance test for S014)
- `verifies` → [S021 — Persistent Frontend User Preferences Across Sessions](../entities/s021-persistent-frontend-user-preferences-across-sessions.md) (Differential conformance test for S021)
- `verifies` → [S023 — Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts](../concepts/s023-hierarchical-trunk-branch-leaf-grounding-for-specifications-and-.md) (Differential conformance test for S023)
- `verifies` → [S026 — File, Symbol, and Inline Code Exclusion Rules & Dedicated Management Page](../entities/s026-file-symbol-and-inline-code-exclusion-rules-dedicated-management.md) (Differential conformance checks for S026)
- `verifies` → [S027 — Standardized SDD Specification Schema & CLI Enforcement](../entities/s027-standardized-sdd-specification-schema-cli-enforcement.md) (Differential conformance checks for S027)

## Backlinks (Referenced By)

- [DOM004 — CLI & Agent Protocol](../entities/dom004-cli-agent-protocol.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
