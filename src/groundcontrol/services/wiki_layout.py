"""Folders and files of the LLM Wiki."""

from __future__ import annotations

from pathlib import Path

from groundcontrol.storage.repository import SpecRepository

GENERATED_CATEGORIES = ("overviews", "entities", "concepts", "comparisons")
WIKI_CATEGORIES = ("guides", *GENERATED_CATEGORIES, "summaries")


class WikiLayout:
    """Knows where each part of the wiki is stored."""

    def __init__(self, repo: SpecRepository) -> None:
        self.repo = repo

    def docs_root(self) -> Path:
        cfg = self.repo.load_config()
        resolved = self.repo.resolve_project_path(cfg.docs_dir)
        return resolved if resolved is not None else (self.repo.project_root / "docs").resolve()

    def raw_dir(self) -> Path:
        return self.docs_root() / "raw"

    def wiki_dir(self) -> Path:
        return self.docs_root() / "wiki"

    def index_path(self) -> Path:
        return self.docs_root() / "index.md"

    def category_index_dir(self) -> Path:
        """Folder with one chapter index per category."""
        return self.docs_root() / "index"

    def index_files(self) -> list[Path]:
        """Return the main index, followed by the published category indexes."""
        main = self.index_path()
        return [*([main] if main.is_file() else []), *sorted(self.category_index_dir().glob("*.md"))]

    def log_path(self) -> Path:
        return self.docs_root() / "log.md"

    def agents_md_path(self) -> Path:
        return self.repo.project_root / "AGENTS.md"

    def raw_sources(self) -> list[Path]:
        folder = self.raw_dir()
        if not folder.is_dir():
            return []
        return sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith("."))

    def project_documents(self) -> list[Path]:
        """Return the documents that people keep next to the wiki, such as a usage guide."""
        navigation = {self.index_path(), self.log_path()}
        return sorted(path for path in self.docs_root().glob("*.md") if path not in navigation)

    def ensure_structure(self) -> None:
        """Create the canonical three-layer LLM Wiki directory layout."""
        (self.raw_dir() / "assets").mkdir(parents=True, exist_ok=True)
        for category in WIKI_CATEGORIES:
            (self.wiki_dir() / category).mkdir(parents=True, exist_ok=True)
        self.category_index_dir().mkdir(parents=True, exist_ok=True)
