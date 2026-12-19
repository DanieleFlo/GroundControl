"""English viewing preference labels and their supported choices."""

LANGUAGE = "English"
DIFF_MODES = {"side_by_side": "Side by side", "unified": "Unified", "raw": "Raw JSON"}
SEARCH_MODES = {
    "hybrid": "Hybrid (FTS5 + Gemini Embedding 2)",
    "semantic": "Semantic RAG (Gemini Embedding 2)",
    "lexical": "Lexical (Exact + FTS5)",
}
GRAPH_LAYOUTS = {"force": "Force Network", "tree": "Group by role"}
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
