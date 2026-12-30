"""English viewing preference labels and their supported choices."""

LANGUAGE = "English"
DIFF_MODES = {"unified": "In the text", "side_by_side": "Before and after"}
SEARCH_MODES = {
    "hybrid": "Words and meaning",
    "semantic": "Meaning only",
    "lexical": "Words only",
}
REPORT_FORMATS = {
    "markdown": "Markdown",
    "html": "Safe HTML",
    "mermaid": "Mermaid Graph",
    "dot": "Graphviz DOT",
}
REPORT_VIEWS: dict[str, str] = {
    "overview": "Project Overview",
    "specifications": "Specifications Hierarchy",
    "architecture": "Architecture & Decisions",
    "traceability": "Traceability Matrix",
    "governance": "Governance & Approvals",
    "verification": "Verification Report",
    "workflows": "Workflow Documentation",
    "formal": "Formal Lean Report",
    "agent_suggestions": "Agent DX Notes & Suggestions",
    "agents": "Agent Protocol (AGENTS.md)",
}
AGENT_PROMPTS: dict[str, dict[str, tuple[str, str]]] = {
    "Todos": {
        "todo_prompt_create": ("Create plan", "Copied when the Todo has no published plan."),
        "todo_prompt_modify": (
            "Modify plan",
            "Copied when the notes changed after the plan was published, or the Todo is completed. "
            "You type the changes after it.",
        ),
        "todo_prompt_implement": ("Implement plan", "Copied when the plan is ready."),
    },
    "Project Flows": {
        "flow_prompt_sync": ("Synchronize flow", "Copied when a flow no longer matches its specifications."),
        "flow_prompt_create": ("Create flow", "Copied on Project Flows while the project has no flow."),
        "flow_prompt_modify": ("Modify flow", "Copied from the open flow. You type the changes after it."),
    },
}
