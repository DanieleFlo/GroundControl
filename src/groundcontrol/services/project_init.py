"""Non-destructive bootstrap of a GroundControl project: configuration, workflows, skills, docs and AGENTS.md."""

from __future__ import annotations

import re
from typing import Any

from groundcontrol.ir.models import PolicyMode, ProjectConfig, TestingConfig
from groundcontrol.services.renderer import RenderingService
from groundcontrol.services.skills import (
    ConflictMode,
    SkillService,
    SkillTarget,
    make_conflict_warning,
)
from groundcontrol.services.wiki import WikiService
from groundcontrol.services.workflows import WorkflowService, default_workflows
from groundcontrol.storage.repository import SpecRepository

_AGENTS_BLOCK_START = "<!-- groundcontrol:start -->"
_AGENTS_BLOCK_END = "<!-- groundcontrol:end -->"


def _merge_agents_md_append(existing: str, generated: str) -> str:
    """Append GroundControl protocol to an existing AGENTS.md without losing user content."""
    block = f"{_AGENTS_BLOCK_START}\n{generated.strip()}\n{_AGENTS_BLOCK_END}\n"
    if _AGENTS_BLOCK_START in existing and _AGENTS_BLOCK_END in existing:
        pattern = re.compile(
            rf"{re.escape(_AGENTS_BLOCK_START)}.*?{re.escape(_AGENTS_BLOCK_END)}\n?",
            re.DOTALL,
        )
        return pattern.sub(block, existing, count=1)
    prefix = existing.rstrip()
    return f"{prefix}\n\n---\n\n{block}"


def _command(action: str, command: str, description: str) -> dict[str, str]:
    return {"action": action, "command": command, "description": description}


def _config_warning() -> dict[str, Any]:
    return make_conflict_warning(
        path=".spec/config.json",
        category="config",
        message="Configuration file '.spec/config.json' already exists and was not overwritten.",
        suggested_commands=[
            _command(
                "replace",
                "groundcontrol init --config-mode replace",
                "Overwrite '.spec/config.json' with the newly supplied init options.",
            ),
            _command(
                "skip",
                "groundcontrol init --config-mode skip",
                "Keep the existing '.spec/config.json' without emitting a warning.",
            ),
        ],
    )


def _docs_warning(rel: str) -> dict[str, Any]:
    return make_conflict_warning(
        path=rel,
        category="wiki",
        message=f"Documentation file '{rel}' already exists and was not overwritten.",
        suggested_commands=[
            _command(
                "replace",
                "groundcontrol init --docs-mode replace",
                f"Overwrite existing base documentation files such as '{rel}'.",
            ),
            _command(
                "compile",
                "spec wiki compile",
                "Recompile the LLM Wiki and index deterministically from `.spec/` IR.",
            ),
        ],
    )


def _agents_md_warning() -> dict[str, Any]:
    return make_conflict_warning(
        path="AGENTS.md",
        category="agents_md",
        message="File 'AGENTS.md' already exists and was not overwritten.",
        suggested_commands=[
            _command(
                "append",
                "groundcontrol init --agents-mode append",
                "Append the GroundControl protocol and skill index to your "
                "existing AGENTS.md while preserving all current instructions.",
            ),
            _command(
                "replace",
                "groundcontrol init --agents-mode replace",
                "Replace AGENTS.md with the GroundControl-generated protocol.",
            ),
            _command(
                "compile",
                "spec wiki compile",
                "Deterministically regenerate docs/ and AGENTS.md from `.spec/` IR.",
            ),
        ],
    )


class ProjectInitializer:
    """Creates the base files of a project and reports every existing file it leaves unchanged."""

    def __init__(
        self,
        repo: SpecRepository,
        skills: SkillService,
        workflows: WorkflowService,
        wiki: WikiService,
        renderer: RenderingService,
    ) -> None:
        self.repo = repo
        self.skills = skills
        self.workflows = workflows
        self.wiki = wiki
        self.renderer = renderer

    def initialize(
        self,
        *,
        project_name: str | None,
        description: str,
        default_policy: PolicyMode,
        docs_dir: str,
        formal_dir: str,
        test_command: list[str] | None,
        write_agents_md: bool,
        agents_mode: ConflictMode | str,
        write_docs: bool,
        docs_mode: ConflictMode | str,
        write_skills: bool,
        skills_target: SkillTarget | str,
        skills_mode: ConflictMode | str,
        config_mode: ConflictMode | str,
    ) -> dict[str, Any]:
        """Validate all options, then write each part of the project according to its conflict mode."""
        agents_mode = self.skills.coerce_conflict_mode(agents_mode, allow_append=True)
        docs_mode = self.skills.coerce_conflict_mode(docs_mode)
        skills_mode = self.skills.coerce_conflict_mode(skills_mode)
        config_mode = self.skills.coerce_conflict_mode(config_mode)
        skills_target = self.skills.coerce_target(skills_target)
        directories = self._project_directories(docs_dir, formal_dir)

        warnings: list[dict[str, Any]] = []
        self.repo.ensure_dirs()
        config_action = self._write_config(
            config_mode,
            warnings,
            project_name=project_name or self.repo.project_root.name,
            description=description,
            default_policy=default_policy,
            **directories,
            manage_agents_md=write_agents_md and agents_mode != ConflictMode.skip,
            test_command=test_command or ["pytest"],
        )
        cfg = self.repo.load_config()
        self._add_missing_workflows()
        # Skills come before AGENTS.md, which lists them.
        skills = self._write_skills(skills_target, skills_mode, warnings) if write_skills else {}
        docs = self._write_docs(docs_mode, cfg.project_name, warnings) if write_docs else {}
        agents_action = self._write_agents_md(agents_mode, warnings) if write_agents_md else "disabled"
        self.repo.rebuild_index()
        return {
            "project_root": str(self.repo.project_root),
            "spec_dir": str(self.repo.spec_dir),
            "project_name": cfg.project_name,
            "docs_dir": cfg.docs_dir,
            "formal_dir": cfg.formal_dir,
            "manage_agents_md": cfg.manage_agents_md,
            "config_action": config_action,
            "agents_md_created": agents_action == "created",
            "agents_md_action": agents_action,
            "docs_created": docs.get("created", []),
            "docs_replaced": docs.get("replaced", []),
            "docs_skipped": docs.get("skipped", []),
            "skills_target": skills_target.value,
            "skills_created": skills.get("created", []),
            "skills_replaced": skills.get("replaced", []),
            "skills_skipped": skills.get("skipped", []),
            "workflows": [w.id for w in self.workflows.list_workflows()],
            "warnings": warnings,
            "has_warnings": bool(warnings),
        }

    def _project_directories(self, docs_dir: str, formal_dir: str) -> dict[str, str]:
        """Normalize the documentation and Lean directories, which must stay inside the project."""
        docs = self.repo.resolve_project_path(docs_dir)
        formal = self.repo.resolve_project_path(formal_dir)
        if docs is None or formal is None:
            raise ValueError("`--docs-dir` and `--formal-dir` must stay within the project root.")
        return {
            "docs_dir": self.repo.relative_posix(docs),
            "formal_dir": self.repo.relative_posix(formal),
        }

    def _write_config(
        self,
        mode: ConflictMode,
        warnings: list[dict[str, Any]],
        *,
        test_command: list[str],
        **settings: Any,
    ) -> str:
        """Create or replace `.spec/config.json`, which the default mode never overwrites."""
        exists = self.repo.is_initialized
        if not exists or mode == ConflictMode.replace:
            self.repo.save_config(
                ProjectConfig(**settings, testing=TestingConfig(command=test_command))
            )
            return "replaced" if exists else "created"
        if mode == ConflictMode.warn:
            warnings.append(_config_warning())
            return "warned_existing"
        return "skipped"

    def _add_missing_workflows(self) -> None:
        for workflow in default_workflows():
            if self.workflows.get_workflow(workflow.id) is None:
                self.repo.save_workflow(workflow)

    def _write_skills(
        self, target: SkillTarget, mode: ConflictMode, warnings: list[dict[str, Any]]
    ) -> dict[str, Any]:
        result = self.skills.sync_skills(target=target, conflict_mode=mode)
        warnings.extend(result["warnings"])
        return result

    def _write_docs(
        self, mode: ConflictMode, project_name: str, warnings: list[dict[str, Any]]
    ) -> dict[str, list[str]]:
        """Create the wiki index and log, or compile the whole wiki when nothing would be lost."""
        result: dict[str, list[str]] = {"created": [], "replaced": [], "skipped": []}
        self.wiki.ensure_structure()
        index = self.wiki.index_path()
        existed = {path: path.exists() for path in (index, self.wiki.log_path())}
        if mode == ConflictMode.replace or not any(existed.values()):
            self.wiki.compile_wiki(log_event=True, include_agents_md=False)
            for path, present in existed.items():
                result["replaced" if present else "created"].append(self.repo.relative_posix(path))
            return result
        for path, present in existed.items():
            rel = self.repo.relative_posix(path)
            result["skipped" if present else "created"].append(rel)
            if present:
                if mode == ConflictMode.warn:
                    warnings.append(_docs_warning(rel))
            elif path == index:
                self.wiki.rebuild_index_md()
            else:
                self.wiki.append_log("init", f"Initialized base wiki log for {project_name}")
        return result

    def _write_agents_md(self, mode: ConflictMode, warnings: list[dict[str, Any]]) -> str:
        """Create, extend or replace the root `AGENTS.md` and return the action taken."""
        path = self.wiki.agents_md_path()
        content = self.renderer.render(view="agents", fmt="markdown")
        if not path.exists():
            action = "created"
        elif mode == ConflictMode.append:
            content = _merge_agents_md_append(path.read_text(encoding="utf-8"), content)
            action = "appended"
        elif mode == ConflictMode.replace:
            action = "replaced"
        elif mode == ConflictMode.skip:
            return "skipped"
        else:
            warnings.append(_agents_md_warning())
            return "warned_existing"
        path.write_text(content, encoding="utf-8", newline="\n")
        return action
