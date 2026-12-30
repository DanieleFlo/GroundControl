---
id: S027
kind: contract
category: entities
scope: groundcontrol.ir.spec_schema
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S027 — Standardized SDD Specification Schema & CLI Enforcement

Enforce a single machine-validated Spec-Driven Development (SDD) payload schema combining OpenSpec, EARS + RFC 2119 normative requirements, Given/When/Then scenarios, and kind-typed Design-by-Contract fields across the Service Layer, CLI, compiler, Wiki, and Dashboard.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.ir.spec_schema` | **Effective Policy:** `approval_required` (from `DOM001`)


**Chapters**

- L32-36 ~85 tok Inputs — kind: NodeKind (spec, contract, invariant, constraint, requirement, decision…
- L38-42 ~60 tok Outputs — Canonical normalized payload dict conforming to sdd-v1 Pydantic model
- L44-46 ~45 tok Preconditions — Active specification nodes authored via CLI MUST provide a non-empty intent, at least one…
- L48-51 ~81 tok Postconditions — Saved active specification nodes have strictly validated, typed payloads with zero ad-hoc…
- L53-55 ~50 tok Errors — E101 INVALID_SCHEMA: missing required SDD fields, non-normative requirement lacking RFC…
- L57-73 ~239 tok Requirements — Every active specification payload MUST declare spec_schema: 'sdd-v1', a non-empty…
- L75-85 ~220 tok Scenarios — GIVEN An initialized GroundControl workspace
- L87-90 ~61 tok Assumptions — All specification text adheres strictly to English-only policy (S001).
- L92-94 ~36 tok Out Of Scope — Natural-language semantic equivalence checking of EARS prose beyond deterministic…

## Inputs

- kind: NodeKind (spec, contract, invariant, constraint, requirement, decision, formal_model, theorem)
- payload: structured JSON object or typed CLI flags (--intent, --req, --scenario, --input, --output, --error, --property, --rule)
- status: NodeStatus (active requires strict schema compliance; draft allows incomplete drafts)

## Outputs

- Canonical normalized payload dict conforming to `sdd-v1` Pydantic model
- Machine-readable schema & templates via `spec schema [--kind <kind>]`
- Structured E101 INVALID_SCHEMA / W101 diagnostics on non-compliant specifications

## Preconditions

- Active specification nodes authored via CLI MUST provide a non-empty `intent`, at least one EARS/RFC 2119 requirement, and at least one Given/When/Then scenario.

## Postconditions

- Saved active specification nodes have strictly validated, typed payloads with zero ad-hoc unvalidated top-level keys.
- Dashboard `/specs` and compiled LLM Wiki pages render Purpose, Requirements (EARS), Scenarios (GIVEN/WHEN/THEN), Contract/Invariant clauses, Assumptions, and Out-of-Scope consistently.

## Errors

- E101 INVALID_SCHEMA: missing required SDD fields, non-normative requirement lacking RFC 2119 keyword (SHALL/MUST/SHOULD/MAY), incomplete Given/When/Then scenario, or unknown payload field

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Every active specification payload MUST declare `spec_schema: 'sdd-v1'`, a non-empty `intent`, at least one normative requirement containing an RFC 2119 keyword (SHALL, MUST, SHOULD, or MAY), and at least one Given/When/Then scenario.

### Requirement: REQ-02 (`event_driven`)

When an agent or user runs `spec node create` or `spec node update` for an active specification, the CLI SHALL validate the payload strictly and reject non-conforming input with exit code 2 and an `INVALID_SCHEMA` diagnostic.

### Requirement: REQ-03 (`event_driven`)

When an agent runs `spec schema [--kind <kind>]`, the CLI SHALL emit the authoritative JSON Schema, EARS/RFC 2119 rules, and a copy-ready template payload.

### Requirement: REQ-04 (`state_driven`)

While a specification node is in `draft` status, the system MAY persist an incomplete payload so iterative authoring remains possible prior to activation.

## Scenarios

#### Scenario: Reject active spec missing RFC 2119 requirements or scenarios via CLI
- **GIVEN** An initialized GroundControl workspace
- **WHEN** An agent invokes `spec node create --kind spec --title 'Bad Spec' --payload '{"intent":"incomplete"}'`
- **THEN** The CLI exits with code 2 and emits an `E101 INVALID_SCHEMA` error explaining the missing `requirements` and `scenarios` fields

#### Scenario: Accept valid SDD specification via typed CLI flags
- **GIVEN** An initialized GroundControl workspace
- **WHEN** An agent invokes `spec node create --kind contract --title 'Transfer' --intent '...' --req 'REQ-01|event_driven|When called, the system SHALL validate inputs.' --scenario 'Valid|Given balance 10|When transfer 5|Then balance is 5'`
- **THEN** The node is created with normalized `sdd-v1` payload and passes schema validation with zero E101 diagnostics

## Assumptions

- All specification text adheres strictly to English-only policy (`S001`).
- Existing Python unit tests using minimal in-memory fixtures may opt into non-strict mode unless `strict_schema=True` or `spec_schema='sdd-v1'` is passed.

## Out Of Scope

- Natural-language semantic equivalence checking of EARS prose beyond deterministic structural and RFC 2119 keyword validation.

## Code Bindings

- `B207` → `groundcontrol.ir.spec_schema.EarsPattern` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B208` → `groundcontrol.ir.spec_schema.SpecRequirement` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B209` → `groundcontrol.ir.spec_schema.SpecScenario` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B210` → `groundcontrol.ir.spec_schema.SpecPayload` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B211` → `groundcontrol.ir.spec_schema.ContractPayload` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B212` → `groundcontrol.ir.spec_schema.InvariantPayload` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B213` → `groundcontrol.ir.spec_schema.ConstraintPayload` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B214` → `groundcontrol.ir.spec_schema.DecisionPayload` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B215` → `groundcontrol.ir.spec_schema.validate_node_payload` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B216` → `groundcontrol.ir.spec_schema.audit_node_payload` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B217` → `groundcontrol.ir.spec_schema.parse_cli_requirement` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B218` → `groundcontrol.ir.spec_schema.parse_cli_scenario` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)
- `B219` → `groundcontrol.ir.spec_schema.get_spec_schema_info` in `src/groundcontrol/ir/spec_schema.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S008 — Machine-First Typer CLI](../entities/s008-machine-first-typer-cli.md) (Enforced on CLI node create/update and exposed via `spec schema`)
- `depends_on` → [S017 — Canonical Intermediate Representation (IR) Models and Deterministic Serialization](../entities/s017-canonical-intermediate-representation-ir-models-and-deterministi.md) (Extends canonical IR models with typed SDD payload validation)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM027 — Standardized SDD Specification Schema Soundness Theorem](../concepts/thm027-standardized-sdd-specification-schema-soundness-theorem.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
