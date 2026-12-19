---
id: THM008
kind: theorem
category: concepts
scope: groundcontrol.formal.s008
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 5e1269e7b7be
---

# THM008 — Machine-First CLI Envelope & Exit Code Soundness Theorem

Machine-First CLI Envelope & Exit Code Soundness Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s008` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Cli.cli_envelope_well_formed
- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean
- **Statement:** theorem cli_envelope_well_formed : schemaVersion = 1 /\ (exitCode = 0 <-> ok = true)

## Outgoing Relations

- `depends_on` → [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (Proven inside GroundControl.Cli)
- `formalizes` → [S008 — Machine-First Typer CLI](../entities/s008-machine-first-typer-cli.md) (Kernel-checked Lean 4 theorem formalizing S008)

## Backlinks (Referenced By)

- [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
