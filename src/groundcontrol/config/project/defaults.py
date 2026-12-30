"""Authoritative project, governance, and verification defaults."""

COMPLEXITY_LIMIT = 85
PROJECT_NAME = "groundcontrol-project"
DOCS_DIR = "docs"
FORMAL_DIR = "formal"
COVERAGE_EXTENSION = ".py"
APPROVAL_MODES = {
    "spec_modification": "approval_gated",
    "formal_modification": "approval_gated",
    "process_modification": "approval_gated",
    "workflow_human_gate": "approval_gated",
    "high_impact_action": "approval_gated",
    "agent_decision_request": "approval_gated",
}
TEST_COMMAND = ("pytest",)
TEST_TIMEOUT = 300
TEST_RUNNER = "pytest"
