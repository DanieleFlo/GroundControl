"""Which files can change what the software does (S076). Patterns match a file name in any letter case."""

from fnmatch import fnmatch
from functools import lru_cache

VALUES_UNIT = "values"

SECRET_NAMES = (
    ".env", ".env.*", "*.env", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_ed25519*", ".netrc", ".pgpass",
    "credentials.json", "secrets.json", "secrets.toml", "secrets.y*ml",
)
EXAMPLE_NAMES = ("*.example", "*.sample", "*.template", "*.dist", "example.env", "sample.env")

# Reasons to leave a file out, wherever it is.
NOT_BEHAVIOR_NAMES = {
    "License or credits": (
        "license*", "licence*", "*_license*", "copying*", "notice*", "*_notices*", "credits*", "authors*",
        "citation.cff",
    ),
    "Documentation": (
        "readme*", "changelog*", "contributing*", "security.md", "code_of_conduct*", "agents.md", "claude.md",
    ),
    "Image or font": (
        "*.png", "*.jpg", "*.jpeg", "*.gif", "*.svg", "*.ico", "*.webp", "*.woff", "*.woff2", "*.ttf", "*.otf",
    ),
    "Editor or Git settings": (
        ".gitignore", ".gitattributes", ".gitkeep", ".gitmodules", ".editorconfig", "codeowners", ".mailmap",
    ),
    "Type marker": ("py.typed",),
}
# Reasons that hold only outside the folders that must be covered: a package can ship a Markdown template.
NOT_BEHAVIOR_OUTSIDE = {
    "Documentation": ("*.md", "*.rst"),
    "Test": (
        "test_*.py", "*_test.py", "conftest.py", "pytest.ini", ".pytest.ini", "tox.ini",
    ),
}
TEST_FOLDERS = ("tests", "test")
SKILL_FOLDERS = (".agents/skills", ".claude/skills")

KNOWN_INPUTS = (
    "pyproject.toml", "setup.py", "setup.cfg", "requirements*.txt", "manifest.in", "package.json", "tsconfig*.json",
    "cargo.toml", "go.mod", "go.sum", "gemfile", "composer.json", "pom.xml", "build.gradle*", "cmakelists.txt",
    "makefile", "*.mk", "*.lock", "package-lock.json", "pnpm-lock.yaml", "dockerfile*", "*.dockerfile",
    "docker-compose*.y*ml", "compose*.y*ml", "procfile", "*.sql", ".python-version", ".nvmrc", ".tool-versions",
    ".env.example", ".env.sample", ".env.template",
)

# Sections that only describe a package: a change here alters no behavior.
DESCRIPTIVE_SECTIONS = {
    "pyproject.toml": frozenset(
        f"project.{key}"
        for key in ("description", "readme", "license", "license-files", "authors", "maintainers", "keywords",
                    "classifiers", "urls")
    ),
    "package.json": frozenset(
        ("description", "author", "contributors", "license", "keywords", "homepage", "repository", "bugs", "funding")
    ),
}

# Folders to skip when Git cannot list the files of the project.
SKIPPED_FOLDERS = frozenset(
    {"__pycache__", "node_modules", "venv", "env", "build", "dist", "target", "site-packages", "htmlcov"}
)


@lru_cache(maxsize=8192)
def matches(name: str, patterns: tuple[str, ...]) -> bool:
    """Compare a file name with patterns, whatever its letter case."""
    return any(fnmatch(name.lower(), pattern) for pattern in patterns)


def holds_secrets(path: str) -> bool:
    """Tell whether a file must never be read, from its name alone."""
    # Windows opens `.env.` and `.env ` as `.env`.
    name = path.replace("\\", "/").rsplit("/", 1)[-1].rstrip(". ")
    return matches(name, SECRET_NAMES) and not matches(name, EXAMPLE_NAMES)
