"""Standardized Spec-Driven Development (SDD) payload schemas: OpenSpec + EARS + RFC 2119 + DbC (`S027`)."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from groundcontrol.ir.models import NodeKind, NodeStatus

SPEC_SCHEMA_VERSION = "sdd-v1"

_RFC2119_RE = re.compile(
    r"\b(?:SHALL NOT|MUST NOT|SHOULD NOT|SHALL|MUST|SHOULD|MAY)\b"
)

SPEC_STRICT_KINDS: frozenset[NodeKind] = frozenset(
    {
        NodeKind.spec,
        NodeKind.contract,
        NodeKind.invariant,
        NodeKind.constraint,
        NodeKind.requirement,
    }
)


class EarsPattern(StrEnum):
    """Easy Approach to Requirements Syntax (EARS) clause pattern."""

    ubiquitous = "ubiquitous"
    event_driven = "event_driven"
    state_driven = "state_driven"
    optional = "optional"
    unwanted = "unwanted"


class SpecRequirement(BaseModel):
    """Single normative requirement using EARS phrasing and an RFC 2119 keyword."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    pattern: EarsPattern = EarsPattern.ubiquitous
    statement: str = Field(min_length=5)

    @field_validator("id")
    @classmethod
    def _clean_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Requirement id must not be empty.")
        return cleaned

    @field_validator("statement")
    @classmethod
    def _require_rfc2119(cls, value: str) -> str:
        cleaned = value.strip()
        if not _RFC2119_RE.search(cleaned):
            raise ValueError(
                "Requirement statement must contain an uppercase RFC 2119 keyword "
                "(SHALL, MUST, SHOULD, MAY, SHALL NOT, MUST NOT, or SHOULD NOT)."
            )
        return cleaned


class SpecScenario(BaseModel):
    """Behavior-driven acceptance scenario in Given / When / Then format."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    given: str = Field(min_length=1)
    when: str = Field(min_length=1)
    then: str = Field(min_length=1)
    and_also: list[str] = Field(default_factory=list)

    @field_validator("name", "given", "when", "then")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Scenario clause must not be empty.")
        return cleaned


class SpecPayload(BaseModel):
    """Standard SDD v1 payload for `spec` and `requirement` nodes."""

    model_config = ConfigDict(extra="forbid")

    spec_schema: str = Field(default=SPEC_SCHEMA_VERSION)
    intent: str = Field(min_length=1)
    requirements: list[SpecRequirement] = Field(min_length=1)
    scenarios: list[SpecScenario] = Field(min_length=1)
    constraints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    notes: dict[str, Any] = Field(default_factory=dict)

    @field_validator("intent")
    @classmethod
    def _clean_intent(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Specification `intent` must not be empty.")
        return cleaned


class ContractPayload(SpecPayload):
    """Design-by-Contract SDD v1 payload for `contract` nodes."""

    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    preconditions: list[str] = Field(default_factory=list)
    postconditions: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class InvariantPayload(SpecPayload):
    """Domain invariant SDD v1 payload for `invariant` nodes."""

    property: str = Field(min_length=1)
    domain: str = ""

    @field_validator("property")
    @classmethod
    def _clean_property(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Invariant `property` must not be empty.")
        return cleaned


class ConstraintPayload(SpecPayload):
    """Architectural/policy constraint SDD v1 payload for `constraint` nodes."""

    rule: str = Field(min_length=1)
    rationale: str = ""

    @field_validator("rule")
    @classmethod
    def _clean_rule(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Constraint `rule` must not be empty.")
        return cleaned


class DecisionPayload(BaseModel):
    """Architecture Decision Record (ADR) payload for `decision` nodes."""

    model_config = ConfigDict(extra="forbid")

    spec_schema: str = Field(default=SPEC_SCHEMA_VERSION)
    intent: str = Field(min_length=1)
    context: str = Field(min_length=1)
    decision: str = Field(min_length=1)
    consequences: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)


_KIND_MODELS: dict[NodeKind, type[BaseModel]] = {
    NodeKind.spec: SpecPayload,
    NodeKind.requirement: SpecPayload,
    NodeKind.contract: ContractPayload,
    NodeKind.invariant: InvariantPayload,
    NodeKind.constraint: ConstraintPayload,
    NodeKind.decision: DecisionPayload,
}


def validate_node_payload(
    kind: NodeKind,
    payload: dict[str, Any],
    *,
    status: NodeStatus = NodeStatus.active,
) -> dict[str, Any]:
    """Validate and normalize a node payload against the SDD v1 schema (`E101 INVALID_SCHEMA`)."""
    if status == NodeStatus.draft:
        return dict(payload)
    model_cls = _KIND_MODELS.get(kind)
    if model_cls is None:
        return dict(payload)
    candidate = dict(payload)
    candidate.setdefault("spec_schema", SPEC_SCHEMA_VERSION)
    try:
        validated = model_cls.model_validate(candidate)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']) or 'payload'}: {err['msg']}"
            for err in exc.errors()
        )
        raise ValueError(
            f"E101 INVALID_SCHEMA for kind '{kind.value}': {details}. "
            f"Run `spec schema --kind {kind.value}` to inspect the required SDD v1 template."
        ) from exc
    return validated.model_dump(mode="json")


def audit_node_payload(kind: NodeKind, payload: dict[str, Any]) -> list[str]:
    """Return a list of SDD v1 schema violation messages for `kind` (empty list if compliant)."""
    model_cls = _KIND_MODELS.get(kind)
    if model_cls is None:
        return []
    candidate = dict(payload)
    candidate.setdefault("spec_schema", SPEC_SCHEMA_VERSION)
    try:
        model_cls.model_validate(candidate)
        return []
    except ValidationError as exc:
        return [
            f"{'.'.join(str(p) for p in err['loc']) or 'payload'}: {err['msg']}"
            for err in exc.errors()
        ]


def parse_cli_requirement(raw: str) -> dict[str, str]:
    """Parse `--req 'ID|pattern|statement'` (or `'ID|statement'`) into a SpecRequirement dict."""
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) == 2:
        return {"id": parts[0], "pattern": EarsPattern.ubiquitous.value, "statement": parts[1]}
    if len(parts) == 3:
        return {"id": parts[0], "pattern": parts[1], "statement": parts[2]}
    raise ValueError(
        f"Invalid --req '{raw}'. Expected 'REQ-01|pattern|statement' or 'REQ-01|statement'."
    )


def parse_cli_scenario(raw: str) -> dict[str, Any]:
    """Parse `--scenario 'Name|Given ...|When ...|Then ...[|And ...]'` into a SpecScenario dict."""
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) < 4:
        raise ValueError(
            f"Invalid --scenario '{raw}'. Expected 'Name|Given ...|When ...|Then ...'."
        )

    def _strip_prefix(text: str, prefix: str) -> str:
        return re.sub(rf"^{prefix}\s+", "", text, flags=re.IGNORECASE).strip()

    return {
        "name": parts[0],
        "given": _strip_prefix(parts[1], "given"),
        "when": _strip_prefix(parts[2], "when"),
        "then": _strip_prefix(parts[3], "then"),
        "and_also": [_strip_prefix(extra, "and") for extra in parts[4:] if extra],
    }


def _template_for_kind(kind: NodeKind) -> dict[str, Any]:
    base: dict[str, Any] = {
        "spec_schema": SPEC_SCHEMA_VERSION,
        "intent": "Concise 1-2 sentence statement of why and what this specification guarantees.",
        "requirements": [
            {
                "id": "REQ-01",
                "pattern": "event_driven",
                "statement": "When <trigger>, the <system> SHALL <observable response>.",
            }
        ],
        "scenarios": [
            {
                "name": "Primary happy path",
                "given": "<initial precondition or state>",
                "when": "<action or event>",
                "then": "<expected observable result>",
                "and_also": [],
            }
        ],
        "assumptions": ["<explicit domain assumption>"],
        "out_of_scope": ["<explicitly excluded concern>"],
    }
    if kind == NodeKind.contract:
        return {
            **base,
            "inputs": ["<input_name: type>"],
            "outputs": ["<output_name: type>"],
            "preconditions": ["<precondition>"],
            "postconditions": ["<postcondition>"],
            "errors": ["<ERROR_CODE: condition>"],
        }
    if kind == NodeKind.invariant:
        return {
            **base,
            "property": "<mathematical or domain property that MUST always hold>",
            "domain": "<module or domain scope>",
        }
    if kind == NodeKind.constraint:
        return {
            **base,
            "rule": "<mandatory architectural, security, or language constraint>",
            "rationale": "<why this constraint exists>",
        }
    if kind == NodeKind.decision:
        return {
            "spec_schema": SPEC_SCHEMA_VERSION,
            "intent": "Summary of the architectural decision.",
            "context": "Problem forces and constraints motivating this decision.",
            "decision": "Chosen design and concrete technical commitment.",
            "consequences": ["Positive and negative trade-offs."],
            "alternatives": ["Considered alternatives and why they were rejected."],
        }
    return base


def get_spec_schema_info(kind: NodeKind | None = None) -> dict[str, Any]:
    """Return authoritative SDD v1 JSON Schema, EARS/RFC 2119 rules, and copy-ready templates."""
    standards = {
        "spec_schema": SPEC_SCHEMA_VERSION,
        "standards": [
            "OpenSpec (Purpose + Requirements + Given/When/Then Scenarios)",
            "EARS (Easy Approach to Requirements Syntax: ubiquitous, event_driven, state_driven, optional, unwanted)",
            "RFC 2119 normative keywords (SHALL, MUST, SHOULD, MAY, SHALL NOT, MUST NOT)",
            "Design-by-Contract kind-typed clauses (inputs, outputs, preconditions, postconditions, errors, property, rule)",
        ],
        "ears_patterns": [p.value for p in EarsPattern],
        "cli_flags_example": (
            "spec node create --kind contract --title '...' --parent DOM001 "
            "--intent '...' "
            "--req 'REQ-01|event_driven|When ..., the system SHALL ...' "
            "--scenario 'Case|Given ...|When ...|Then ...'"
        ),
    }
    if kind is not None:
        model_cls = _KIND_MODELS.get(kind, SpecPayload)
        return {
            **standards,
            "kind": kind.value,
            "json_schema": model_cls.model_json_schema(),
            "template": _template_for_kind(kind),
        }
    return {
        **standards,
        "kinds": {
            k.value: {
                "json_schema": m.model_json_schema(),
                "template": _template_for_kind(k),
            }
            for k, m in _KIND_MODELS.items()
        },
    }
