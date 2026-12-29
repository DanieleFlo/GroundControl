---
id: THM027
kind: theorem
category: concepts
scope: groundcontrol.formal.storage
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM027 — Standardized SDD Specification Schema Soundness Theorem

Proves that active specifications pass SDD schema validation iff intent, normative EARS/RFC 2119 requirements, complete Given/When/Then scenarios, and kind-specific fields are valid, while drafts may remain incomplete.

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.storage` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Storage.spec_schema_enforces_sdd_structure
- **Module:** GroundControl.Storage
- **Path:** formal/GroundControl/Storage.lean
- **Statement:** theorem spec_schema_enforces_sdd_structure (c : SpecSchemaCheck) : (c.isDraft = true -> c.passes = true) /\ (c.isDraft = false -> (c.passes = true <-> ...))

## Outgoing Relations

- `depends_on` → [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (Defined in GroundControl.Storage)
- `formalizes` → [S027 — Standardized SDD Specification Schema & CLI Enforcement](../entities/s027-standardized-sdd-specification-schema-cli-enforcement.md) (Kernel-checked Lean 4 theorem formalizing S027)
- `formalizes` → [S053 — Fix empty approval diff when using spec node update --replace-payload](../entities/s053-fix-empty-approval-diff-when-using-spec-node-update-replace-payl.md) (SDD-v1 schema soundness covers --replace-payload raw payload wrapping in spec node update)

## Backlinks (Referenced By)

- [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
