"""English dashboard navigation labels and destinations."""

NAV_GROUPS: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "Supervision",
        [
            ("Overview", "/", "dashboard"),
            ("Approvals & Notifications", "/approvals", "fact_check"),
            ("Activity Log", "/activity", "history"),
        ],
    ),
    (
        "Knowledge",
        [
            ("Specifications", "/specs", "description"),
            ("Project Flows", "/flows", "schema"),
            ("Lean & Formal", "/lean", "functions"),
            ("Code Bindings", "/bindings", "code"),
            ("Code Complexity", "/complexity", "assessment"),
        ],
    ),
    (
        "Process",
        [
            ("Agent Workflows", "/workflows", "account_tree"),
            ("Todos", "/todos", "checklist"),
            ("Audit Reminders", "/audits", "notification_important"),
            ("Skills", "/skills", "school"),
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
