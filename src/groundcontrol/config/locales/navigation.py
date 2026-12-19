"""English dashboard navigation labels and destinations."""

NAV_GROUPS: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "Supervision",
        [
            ("Overview", "/", "dashboard"),
            ("Approvals & Notifications", "/approvals", "fact_check"),
        ],
    ),
    (
        "Knowledge",
        [
            ("Specifications", "/specs", "description"),
            ("Knowledge Graph", "/graph", "hub"),
            ("Lean & Formal", "/lean", "functions"),
            ("Code Bindings", "/bindings", "code"),
            ("Code Complexity", "/complexity", "assessment"),
        ],
    ),
    (
        "Process",
        [
            ("Workflows & Tasks", "/workflows", "account_tree"),
            ("Todos", "/todos", "checklist"),
            ("Instructions & Governance", "/instructions", "gavel"),
            ("Exclusions & Ignores", "/exclusions", "visibility_off"),
        ],
    ),
    (
        "Verification & Output",
        [
            ("Verification & Runs", "/verification", "verified"),
            ("Unified Search", "/search", "search"),
            ("Docs & Reports", "/docs", "article"),
            ("Settings", "/settings", "settings"),
        ],
    ),
]
