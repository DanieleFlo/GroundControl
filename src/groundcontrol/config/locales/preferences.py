"""English viewing preference labels and their supported choices."""

LANGUAGE = "English"
DIFF_MODES = {"side_by_side": "Side by side", "unified": "Unified", "raw": "Raw JSON"}
SEARCH_MODES = {
    "hybrid": "Hybrid (FTS5 + Gemini Embedding 2)",
    "semantic": "Semantic RAG (Gemini Embedding 2)",
    "lexical": "Lexical (Exact + FTS5)",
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
TODO_AGENT_PROMPTS: dict[str, tuple[str, str]] = {
    "todo_prompt_create": (
        "Create plan prompt",
        "Copied when the Todo has no published plan yet.",
    ),
    "todo_prompt_modify": (
        "Modify plan prompt",
        "Copied when Human Notes were edited after publication (ends with ':' for inline instructions).",
    ),
    "todo_prompt_implement": (
        "Implement plan prompt",
        "Copied when a plan is ready and Human Notes are unchanged since publication.",
    ),
}
TODO_PROMPT_PLACEHOLDERS_HINT = "Supported placeholders: {id} (Todo ID) and {title} (Todo title)."
FLOW_AGENT_PROMPTS: dict[str, tuple[str, str]] = {
    "flow_prompt_sync": (
        "Sync flow prompt",
        "Copied when requesting an agent to synchronize an existing Project Flow with current specs and code.",
    ),
    "flow_prompt_create": (
        "Create flow prompt",
        "Template for requesting an agent to author a new Project Flow.",
    ),
    "flow_prompt_modify": (
        "Modify flow prompt",
        "Copied when requesting inline modifications to an existing Project Flow.",
    ),
}
FLOW_PROMPT_PLACEHOLDERS_HINT = "Supported placeholders: {id} (Flow ID) and {title} (Flow title)."
