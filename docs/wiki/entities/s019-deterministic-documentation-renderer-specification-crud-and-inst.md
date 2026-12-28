---
id: S019
kind: spec
category: entities
scope: groundcontrol.services
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3db7ac0ccd86
---

# S019 — Deterministic Documentation Renderer, Specification CRUD, and Instruction Engine

Provide specification CRUD with immutable revision history, queryable persistent agent instructions, and deterministic Markdown/HTML/Mermaid/DOT report rendering.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.services` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Provide specification CRUD with immutable revision history, queryable persistent agent instructions, and deterministic Markdown/HTML/Mermaid/DOT report rendering.


## Requirements

### Requirement: REQ-01 (`event_driven`)

When a specification update is applied, `SpecificationService` SHALL increment `revision` by 1 and append the prior snapshot to immutable `history`.

### Requirement: REQ-02 (`ubiquitous`)

`InstructionService` SHALL support filtering active instructions by language, workflow stage, and category.

### Requirement: REQ-03 (`ubiquitous`)

`RenderingService` MUST render deterministic Markdown, safe HTML, Mermaid, and Graphviz DOT views purely from authoritative IR state.

## Scenarios

#### Scenario: Monotonic revision history on consecutive updates
- **GIVEN** Mutable specification S010 is at revision 1 with 0 history entries
- **WHEN** Two sequential updates are applied to S010
- **THEN** S010 reaches revision 3 with 2 archived history snapshots

## Assumptions

- HTML exports escape all untrusted strings.

## Out Of Scope

- WYSIWYG rich-text PDF layout generation.

## Code Bindings

- `B106` → `groundcontrol.dashboard.pages.instructions.register_instructions_page` in `src/groundcontrol/dashboard/pages/instructions.py` (`resolved`)
- `B171` → `groundcontrol.services.instructions.InstructionService` in `src/groundcontrol/services/instructions.py` (`resolved`)
- `B172` → `groundcontrol.services.renderer.RenderingService` in `src/groundcontrol/services/renderer.py` (`resolved`)
- `B173` → `groundcontrol.services.specifications.SpecificationService` in `src/groundcontrol/services/specifications.py` (`resolved`)
- `B348` → `src/groundcontrol/services/templates/report.html` in `src/groundcontrol/services/templates/report.html` (`resolved`)

## Outgoing Relations

- `depends_on` → [S017 — Canonical Intermediate Representation (IR) Models and Deterministic Serialization](../entities/s017-canonical-intermediate-representation-ir-models-and-deterministi.md) (Services operate on canonical Pydantic IR models)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM019 — Monotonic Revision History & Deterministic Rendering Theorem](../concepts/thm019-monotonic-revision-history-deterministic-rendering-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
