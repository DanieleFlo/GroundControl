"""Authoritative project, governance, and verification defaults."""

COMPLEXITY_LIMIT = 85
PROJECT_NAME = "groundcontrol-project"
DOCS_DIR = "docs"
FORMAL_DIR = "formal"
COVERAGE_EXTENSION = ".py"
APPROVAL_GATED = "approval_gated"
APPROVAL_NOT_GATED = "automatic"
APPROVAL_MODES = {
    "spec_modification": APPROVAL_GATED,
    "formal_modification": APPROVAL_GATED,
    "process_modification": APPROVAL_GATED,
    "workflow_human_gate": APPROVAL_GATED,
    "high_impact_action": APPROVAL_GATED,
    "agent_decision_request": APPROVAL_GATED,
}
TEST_COMMAND = ("pytest",)
TEST_TIMEOUT = 300
TEST_RUNNER = "pytest"
