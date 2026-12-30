"""Rewritten or contradictory copies of existing specifications: (original, title, requirement)."""

CASES = (
    ("S001", "Localized source comments", "Developers MAY comment the code and name the labels in Italian or in their own language."),
    ("S002", "Quick verification", "When the bindings are broken, `spec run` SHALL stop and leave out the tests of the application."),
    ("S003", "Shared children in the hierarchy", "A specification MAY be its own ancestor when two teams share the same branch of the hierarchy."),
    ("S004", "Bindings resolved at run time", "To find a bound symbol, the resolver SHALL import the Python module and inspect it."),
    ("S005", "Reject with one click", "A person SHALL be able to reject a proposal in the approval page without writing any reason."),
    ("S012", "Softer text colors", "Secondary text in the dark theme MAY have a contrast of 3:1 with its background."),
    ("S016", "Realistic test target", "The tests SHALL cover at least 80 percent of the statements, and warnings MAY remain."),
    ("S018", "Faster saving of files", "The repository SHALL write each JSON file in place, without a temporary file."),
    ("S019", "Compact specifications", "An update SHALL overwrite the earlier text of a specification, and the old revisions SHALL be deleted."),
    ("S021", "Shared dark mode", "The dark mode and the other viewing preferences SHALL be saved in the project and change its snapshot."),
    ("S026", "Quick exclusions", "A file SHALL be excluded from coverage without a rationale."),
    ("S027", "Free-form specifications", "An active specification MAY have no scenario and no requirement, only a description."),
    ("S036", "Fail fast on locked files", "On Windows, inspect SHALL stop at the first sharing error, without trying again."),
    ("S042", "Always write AGENTS.md", "When the wiki is compiled in an adopted repository, a manually managed AGENTS.md SHALL be replaced."),
    ("S049", "Menu open on phones", "On a narrow screen the navigation drawer SHALL be open when the dashboard loads."),
    ("S056", "Failed runs end normally", "The command that verifies the project SHALL end with exit code 0 also when a check fails."),
    ("S061", "Audits that start alone", "When an audit is due, the system SHALL start it without waiting for the user."),
    ("S063", "Run imported skills", "After importing a skill, the page SHALL execute its scripts to check that they work."),
    ("S064", "Buttons chosen by each page", "Each page MAY give the save and delete buttons its own icon, label and color."),
    ("S073", "Model files on demand", "The weights of the embedding model SHALL be downloaded only after the user confirms."),
)
