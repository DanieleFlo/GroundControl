"""Defaults for local dashboard viewing preferences."""

DARK_MODE = False
DIFF_MODE = "unified"
DIFF_SHOW_UNCHANGED = False
SEARCH_MODE = "hybrid"
REPORT_VIEW = "overview"
REPORT_FORMAT = "markdown"
TASK_BATCH_SIZE = 45
TODO_PROMPT_CREATE = (
    "Create a detailed v2 GroundControl plan for {id} ({title}) based on its Human Notes and attached evidence."
)
TODO_PROMPT_MODIFY = (
    "Modify the existing GroundControl plan for {id} ({title}) with the following changes: "
)
TODO_PROMPT_IMPLEMENT = (
    "Proceed with implementing the published GroundControl plan for {id} ({title}), "
    "keeping task and subtask progress updated."
)
FAVORITE_FLOW_IDS: tuple[str, ...] = ()
FLOW_PROMPT_SYNC = (
    "Synchronize Project Flow {id} ({title}) with the current specifications and codebase, "
    "preserving its base-level logic accuracy and creating a new synced version."
)
FLOW_PROMPT_CREATE = (
    "Create a new GroundControl Project Flow for {title} covering its base-level logical steps "
    "and linked specifications."
)
FLOW_PROMPT_MODIFY = (
    "Modify Project Flow {id} ({title}) with the following changes: "
)
PROMPT_DEFAULTS = {
    "todo_prompt_create": TODO_PROMPT_CREATE,
    "todo_prompt_modify": TODO_PROMPT_MODIFY,
    "todo_prompt_implement": TODO_PROMPT_IMPLEMENT,
    "flow_prompt_sync": FLOW_PROMPT_SYNC,
    "flow_prompt_create": FLOW_PROMPT_CREATE,
    "flow_prompt_modify": FLOW_PROMPT_MODIFY,
}
