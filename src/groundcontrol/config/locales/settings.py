"""Settings pages, and the project settings on them in the words the user reads (S072).

`formal/GroundControl/Settings.lean` holds the same pages; `tests/test_settings.py` compares them.
"""

from __future__ import annotations

from enum import StrEnum
from typing import NamedTuple

from groundcontrol.config.project.defaults import APPROVAL_GATED, APPROVAL_NOT_GATED
from groundcontrol.config.project.embedding import GEMINI_PROVIDER, LOCAL_PROVIDER


class SettingKind(StrEnum):
    """How a project setting is shown and entered."""

    fixed = "fixed"
    switch = "switch"
    text = "text"
    command = "command"
    number = "number"
    policy = "policy"
    folder = "folder"  # One that GroundControl owns, inside the project.
    place = "place"  # Any existing folder of the project, or the project itself.
    places = "places"
    extensions = "extensions"


class ProjectSetting(NamedTuple):
    """One row of a project page."""

    key: str  # Path in .spec/config.json.
    name: str
    effect: str
    kind: SettingKind = SettingKind.fixed
    words: tuple[str, str] = ("On", "Off")
    stored: tuple[object, object] = (True, False)  # What a switch stores for each word.
    weaker: str = ""  # What is lost with a weaker value. Such a change needs a confirmation.
    note: str = ""  # Shown while the user edits the value.
    unit: str = ""
    optional: bool = False
    link: tuple[str, str] | None = None  # The page that owns the setting, as (title, route).


class SettingsSection(NamedTuple):
    title: str
    rows: tuple[ProjectSetting, ...]
    related: tuple[tuple[str, str, str, str], ...] = ()  # Name, effect, title and route of other pages.


class SettingsPage(NamedTuple):
    """One page of the settings menu."""

    key: str
    title: str
    route: str
    icon: str
    lead: str
    preferences: tuple[str, ...] = ()
    sections: tuple[SettingsSection, ...] = ()

    @property
    def settings(self) -> tuple[str, ...]:
        """Every preference or key of the configuration that this page shows."""
        rows = (row.key.split(".")[0] for section in self.sections for row in section.rows)
        return self.preferences or tuple(dict.fromkeys(rows))


SETTINGS_ROOT = "/settings"
_REQUIRED = ("Required", "Not required")
_INDEX_AGAIN = "The index is built again automatically, or on Unified Search with Google Gemini."
_NOT_MOVED = "Files that already exist are not moved."

APPROVAL_CATEGORIES = {
    "spec_modification": (
        "Changes to protected specifications",
        "Agents will change protected specifications without asking you.",
    ),
    "formal_modification": (
        "Changes to protected Lean artifacts",
        "Agents will change protected Lean artifacts without asking you.",
    ),
    "process_modification": (
        "Changes to rules, exclusions and processes",
        "Agents will change rules, exclusions and processes without asking you.",
    ),
    "workflow_human_gate": (
        "Steps of a workflow reserved to you",
        "Workflow steps reserved to you will pass without you.",
    ),
    "high_impact_action": (
        "High-impact actions",
        "Agents will take high-impact actions without asking you.",
    ),
    "agent_decision_request": (
        "Decisions an agent asks you to take",
        "Agents will decide on their own instead of asking you.",
    ),
}
APPROVAL_WORDS = ("Needs your approval", "Allowed without asking")
POLICY_WORDS = {  # From the weakest to the strictest.
    "mutable": "Can be changed freely",
    "approval_required": "Needs your approval",
    "immutable": "Cannot be changed",
}

_GENERAL = (
    SettingsSection(
        "Project",
        (
            ProjectSetting(
                "project_name", "Name", "Shown in the header and in the generated documents.", SettingKind.text
            ),
            ProjectSetting(
                "description", "Description", "Opens the generated documents.", SettingKind.text, optional=True
            ),
        ),
    ),
    SettingsSection(
        "Folders and files",
        (
            ProjectSetting(
                "docs_dir", "Documentation folder", "The wiki and the reports are written here.",
                SettingKind.folder, note=_NOT_MOVED,
            ),
            ProjectSetting(
                "formal_dir", "Formal folder", "The Lean project is here.", SettingKind.folder, note=_NOT_MOVED
            ),
            ProjectSetting(
                "manage_agents_md", "AGENTS.md", "Generated again together with the wiki.",
                SettingKind.switch, ("Updated automatically", "Left as it is"),
            ),
            ProjectSetting("schema_version", "Format version", "Set by GroundControl. It cannot be changed."),
        ),
    ),
)
_VERIFICATION = (
    SettingsSection(
        "Checks that can make spec run fail",
        (
            ProjectSetting(
                "require_lean", "Lean proofs", "spec run fails if the Lean project is missing or does not build.",
                SettingKind.switch, _REQUIRED,
                weaker="spec run will no longer fail when the Lean project or Lean itself is missing.",
            ),
            ProjectSetting(
                "require_sdd_schema", "Specification format", "Every specification must follow the SDD v1 format.",
                SettingKind.switch, _REQUIRED, weaker="spec run will accept specifications in any format.",
            ),
            ProjectSetting(
                "require_todo_traceability", "Todo for every change", "Every change must belong to an open Todo.",
                SettingKind.switch, _REQUIRED, weaker="Agents will be able to change code without an open Todo.",
            ),
            ProjectSetting(
                "require_neighbor_review", "Comparison with close specifications",
                "A new or changed specification becomes active only after its author has compared it with the "
                "close ones.",
                SettingKind.switch, _REQUIRED,
                weaker="Agents will be able to add a specification that contradicts an existing one unnoticed.",
            ),
            ProjectSetting(
                "complexity_limit", "Complexity limit", "spec run fails while a file is above it.",
                link=("Code Complexity", "/complexity"),
            ),
        ),
    ),
    SettingsSection(
        "Application tests",
        (
            ProjectSetting(
                "testing.command", "Test command", "Always part of spec run.", SettingKind.command,
                note="spec run will use only this command to test the project.",
            ),
            ProjectSetting(
                "testing.cwd", "Test folder", "The command runs here.", SettingKind.place,
                note="Enter . for the project folder.",
            ),
            ProjectSetting(
                "testing.runner", "Test tool", "With pytest, spec run also reads the result of each test.",
                SettingKind.text, note="Only pytest gives the results that prove conformance with Lean.",
            ),
            ProjectSetting(
                "testing.timeout_seconds", "Time limit", "Tests that take longer count as failed.",
                SettingKind.number, unit="seconds",
            ),
            ProjectSetting(
                "testing.require_nonempty_suite", "At least one test",
                "spec run fails when the test command runs no test.",
                SettingKind.switch, _REQUIRED, weaker="spec run will pass even when no test exists.",
            ),
        ),
    ),
    SettingsSection(
        "Coverage",
        (
            ProjectSetting(
                "required_coverage_paths", "Folders", "Code here must be linked to a specification.",
                SettingKind.places, weaker="Code in a removed folder can stay without a specification.",
                note="Separate folders with a comma.",
            ),
            ProjectSetting(
                "required_coverage_extensions", "File types", "Other files are not measured.",
                SettingKind.extensions, weaker="Files of a removed type can stay without a specification.",
                note="Separate types with a comma.",
            ),
            ProjectSetting(
                "require_behavior_coverage", "Everything that changes behavior",
                "Values, settings files and templates also need a specification, and unknown files an answer.",
                SettingKind.switch, _REQUIRED,
                weaker="A changed limit or setting can stay without a specification and go unnoticed.",
            ),
        ),
    ),
)
_GOVERNANCE = (
    SettingsSection(
        "Specifications",
        (
            ProjectSetting(
                "default_policy", "Without a rule of their own",
                "Applies to specifications that inherit their policy.", SettingKind.policy,
                weaker="Specifications without a rule of their own will be easier for agents to change.",
            ),
        ),
    ),
    SettingsSection(
        "Actions that wait for your decision",
        tuple(
            ProjectSetting(
                f"approval_modes.{category}", name, "", SettingKind.switch, APPROVAL_WORDS,
                (APPROVAL_GATED, APPROVAL_NOT_GATED), weaker,
            )
            for category, (name, weaker) in APPROVAL_CATEGORIES.items()
        ),
    ),
    SettingsSection(
        "Related pages",
        (
            ProjectSetting(
                "exclusions", "Exclusions", "Files left out of coverage or search.",
                link=("Exclusions & Ignores", "/exclusions"),
            ),
        ),
        (("Rules for agents", "Instructions and protected specifications.",
          "Instructions & Governance", "/instructions"),),
    ),
)
_SEMANTIC = (
    SettingsSection(
        "Model",
        (
            ProjectSetting(
                "embedding.enabled", "Semantic search", "When it is off, search uses words only.", SettingKind.switch
            ),
            ProjectSetting(
                "embedding.provider", "Where texts are read",
                "On this computer nothing is sent outside. Google Gemini receives your texts and needs a key.",
                SettingKind.switch, ("This computer", "Google Gemini"), (LOCAL_PROVIDER, GEMINI_PROVIDER),
            ),
            ProjectSetting(
                "embedding.model", "Model", "Turns each text into numbers that can be compared.",
                SettingKind.text, note=_INDEX_AGAIN,
            ),
            ProjectSetting(
                "embedding.output_dimensionality", "Vector size", "More numbers are more precise and use more space.",
                SettingKind.number, note=_INDEX_AGAIN,
            ),
        ),
    ),
    SettingsSection(
        "What is indexed",
        (
            ProjectSetting(
                "embedding.index_markdown_docs", "Markdown documents", "Besides specifications and Todos.",
                SettingKind.switch, ("Included", "Left out"),
            ),
            ProjectSetting(
                "embedding.chunk_size", "Size of each part", "Long texts are indexed in parts.",
                SettingKind.number, note=_INDEX_AGAIN, unit="characters",
            ),
            ProjectSetting(
                "embedding.chunk_overlap", "Shared text", "What each part has in common with the next.",
                SettingKind.number, note=_INDEX_AGAIN, unit="characters",
            ),
        ),
    ),
)

SETTINGS_GROUPS: tuple[tuple[str, str, tuple[SettingsPage, ...]], ...] = (
    (
        "Personal",
        "Saved on this computer",
        (
            SettingsPage(
                "appearance", "Appearance", "/settings/appearance", "palette",
                "How the dashboard looks on this computer. Changes apply at once.", ("dark_mode",),
            ),
            SettingsPage(
                "views", "Default views", "/settings/views", "tune",
                "How other pages look when you open them. You can still change the view on each page; "
                "the last choice is kept here.",
                ("diff_mode", "diff_show_unchanged", "search_mode", "report_view", "report_format",
                 "activity_hidden_types"),
            ),
            SettingsPage(
                "prompts", "Agent prompts", "/settings/prompts", "smart_toy",
                "The texts that the copy buttons give you for your agent.",
                ("todo_prompt_create", "todo_prompt_modify", "todo_prompt_implement",
                 "flow_prompt_sync", "flow_prompt_create", "flow_prompt_modify"),
            ),
        ),
    ),
    (
        "Project",
        "Shared through Git",
        (
            SettingsPage(
                "general", "General", "/settings/general", "folder_open",
                "What the project is called and where its files are.", sections=_GENERAL,
            ),
            SettingsPage(
                "verification", "Verification & coverage", "/settings/verification", "verified",
                "What spec run checks, and what makes it fail.", sections=_VERIFICATION,
            ),
            SettingsPage(
                "governance", "Governance", "/settings/governance", "gavel",
                "What agents may change alone, and what needs you.", sections=_GOVERNANCE,
            ),
            SettingsPage(
                "semantic", "Semantic search", "/settings/search", "manage_search",
                "Search by meaning, next to the search by words.", sections=_SEMANTIC,
            ),
        ),
    ),
)
SETTINGS_PAGES = {page.key: page for _, _, pages in SETTINGS_GROUPS for page in pages}
PROJECT_SETTINGS = {
    row.key: row for page in SETTINGS_PAGES.values() for section in page.sections for row in section.rows
}
