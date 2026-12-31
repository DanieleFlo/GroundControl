"""Unified UI-agnostic facade coordinating all GroundControl domain services."""

from __future__ import annotations

import importlib.util
import shutil
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from groundcontrol.config.activity import EventType
from groundcontrol.config.ui.preferences import PROMPT_DEFAULTS, TASK_BATCH_SIZE
from groundcontrol.ir.audits import AuditReminder
from groundcontrol.ir.flows import FlowEdge, FlowNode, ProjectFlowRecord, get_flow_schema_info
from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalDiffEntry,
    ApprovalRequest,
    ApprovalSource,
    ApprovalStatus,
    ApprovalTrigger,
    BindingRecord,
    BindingStatus,
    CheckStatus,
    EdgeType,
    ExclusionKind,
    ExclusionRule,
    ExclusionScope,
    InstructionPriority,
    InstructionRecord,
    Lockfile,
    NodeKind,
    NodeStatus,
    PolicyConfig,
    PolicyMode,
    ProjectConfig,
    RunRecord,
    SpecEdge,
    SpecNode,
    TaskRecord,
    UiPreferences,
    WorkflowDefinition,
)
from groundcontrol.ir.spec_schema import (
    SPEC_SCHEMA_VERSION,
    SPEC_STRICT_KINDS,
    audit_node_payload,
    get_spec_schema_info,
)
from groundcontrol.ir.todos import TodoPlan, TodoRecord
from groundcontrol.retrieval.semantic import EmbeddingProvider, RAGService
from groundcontrol.services.activity import ActivityService
from groundcontrol.services.activity_events import DESCRIBED
from groundcontrol.services.approvals import CONFLICT, ApprovalService
from groundcontrol.services.audits import AuditReminderService
from groundcontrol.services.behavior import BehaviorService
from groundcontrol.services.binding import BindingService
from groundcontrol.services.compiler import SpecCompiler
from groundcontrol.services.complexity import complexity_report, set_complexity_limit
from groundcontrol.services.descent import SpecDescent
from groundcontrol.services.exclusions import ExclusionService, parse_inline_directives
from groundcontrol.services.flows import ProjectFlowService
from groundcontrol.services.formal_artifacts import FormalArtifactService
from groundcontrol.services.graph import GraphService
from groundcontrol.services.instructions import InstructionService
from groundcontrol.services.lean_checks import LeanVerifier
from groundcontrol.services.lean_neighbors import LeanNeighborService
from groundcontrol.services.lean_project import LeanProject
from groundcontrol.services.neighbors import Candidate, NeighborService
from groundcontrol.services.preferences import prompt_problem
from groundcontrol.services.project_init import ProjectInitializer
from groundcontrol.services.project_settings import (
    SettingChange,
    change_project_settings,
    parse_setting,
    with_related_changes,
)
from groundcontrol.services.renderer import RenderingService
from groundcontrol.services.review_decisions import ReviewDecisionService
from groundcontrol.services.reviews import ReviewService
from groundcontrol.services.skill_library import SkillLibraryService
from groundcontrol.services.skills import (
    ConflictMode,
    SkillService,
    SkillTarget,
)
from groundcontrol.services.specifications import SpecificationService
from groundcontrol.services.todo_export import TodoExportService
from groundcontrol.services.todos import TodoService
from groundcontrol.services.wiki import WikiService
from groundcontrol.services.wiki_chapters import ChapterService
from groundcontrol.services.wiki_query import WikiQueryService
from groundcontrol.services.workflows import WorkflowService
from groundcontrol.storage.repository import SpecRepository


def _shared_run(active_todos: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Name the Todos that one `spec run` can complete, and the work that could still join it (S044)."""
    ready = [todo["id"] for todo in active_todos if todo["waits_for_run"]]
    if not ready:
        return None
    in_progress = [todo["id"] for todo in active_todos if todo["in_progress_tasks"]]
    return {
        "ready": ready,
        "in_progress": in_progress,
        "advice": (
            "Finish the work in progress first if it is almost done, then run `spec run` once for all."
            if in_progress
            else "Run `spec run` once: it completes all of them."
        ),
    }


_SEARCH_MODES = ("hybrid", "semantic", "lexical")
_TREE_KINDS = ("all", "spec", "formal")


class GroundControlEngine:
    """Single public entry point shared by the CLI and NiceGUI dashboard."""

    def __init__(
        self,
        project_root: Path | str | None = None,
        *,
        embedding_provider: EmbeddingProvider | None = None,
        wait_for_model: bool = True,
    ) -> None:
        self.project_root = Path(project_root or Path.cwd()).resolve()
        self.repo = SpecRepository(self.project_root)
        self.activity = ActivityService(self.project_root)
        self.repo.listen(DESCRIBED, self.activity.saved)
        self.lean_project = LeanProject(self.repo)
        self.lean = LeanVerifier(self.repo, self.lean_project)
        self.graph = GraphService(self.repo, lean_links=self.lean.links)
        self.bindings = BindingService(self.repo)
        self.approvals = ApprovalService(self.repo)
        self.exclusions = ExclusionService(self.repo, self.approvals)
        self.behavior = BehaviorService(self.repo, self.bindings, self.exclusions)
        self.rag = RAGService(self.repo, provider=embedding_provider, wait_for_model=wait_for_model)
        self.neighbors = NeighborService(self.repo, self.rag)
        self.lean_neighbors = LeanNeighborService(self.repo, self.lean_project, self.neighbors, self.rag)
        self.reviews = ReviewService(self.repo, self.neighbors)
        self.specs = SpecificationService(
            self.repo, self.graph, self.bindings, self.approvals, self.reviews
        )
        self.review_decisions = ReviewDecisionService(self.repo, self.reviews, self.specs, self.approvals)
        self.formal_artifacts = FormalArtifactService(
            self.repo, self.specs, self.graph, self.lean, self.lean_neighbors
        )
        self.instructions = InstructionService(self.repo, self.approvals)
        self.workflows = WorkflowService(self.repo, self.approvals)
        self.skills = SkillService(self.project_root)
        self.skill_library = SkillLibraryService(self.skills, self.activity.listener(EventType.project))
        self.renderer = RenderingService(self.repo, self.graph, self.workflows, skills=self.skills)
        self.todo_file = TodoExportService(self.repo, self.activity)
        self.wiki = WikiService(self.repo, self.graph, self.renderer, self.activity, self.todo_file)
        self.chapters = ChapterService(self.repo, self.wiki.publish_guides)
        self.wiki_queries = WikiQueryService(self.repo, self.wiki, self.search_advanced, self.rag)
        self.initializer = ProjectInitializer(
            self.repo, self.skills, self.workflows, self.wiki, self.renderer
        )
        self.todos = TodoService(self.repo, self.rag)
        self.todos.store.on_change = self.activity.listener(EventType.todo)
        self.audits = AuditReminderService(self.repo, self.graph, self.approvals)
        self.audits.store.on_change = self.activity.listener(EventType.project)
        self.compiler = SpecCompiler(
            self.repo,
            self.graph,
            self.bindings,
            self.approvals,
            lean=self.lean,
            tracked_specs_provider=self.todos.tracked_spec_ids,
            run_listener=self.audits.after_run,
            complete_todos=self.todos.complete_after_run,
            review_diagnostics=self.reviews.diagnostics,
            behavior_diagnostics=self.behavior.diagnostics,
        )
        self.descent = SpecDescent(self.repo, self.bindings)
        self.flows = ProjectFlowService(self.repo, self.graph, self.bindings, self.approvals)
        self._wire_approval_handlers()

    def _after_rejected_conflict(self, request: ApprovalRequest, _decision: str, _reason: str) -> None:
        """Release the review and the blocked tasks: the agent can go on with the decision (S005)."""
        self.review_decisions.reject_conflict(request)
        self.todos.unblock_for_approval(request.id)

    def _wire_approval_handlers(self) -> None:
        """Bind each approval operation and revision lookup to its owning domain service."""
        self.approvals.register_revision_resolver(
            lambda tid: node.revision if (node := self.specs.get_node(tid)) is not None else None
        )
        self.approvals.register_revision_resolver(
            lambda tid: inst.revision
            if (inst := self.instructions.get_instruction(tid)) is not None
            else None
        )
        self.approvals.register_revision_resolver(
            lambda tid: task.checkpoint
            if (task := self.workflows.get_task(tid)) is not None
            else None
        )
        self.approvals.register_revision_resolver(
            lambda tid: flow.revision if (flow := self.flows.get_flow(tid)) is not None else None
        )

        self.approvals.register_executor(
            "node.update",
            lambda req, _opt, note: self.specs.execute_node_update(
                req.action.target_ids[0],
                req.action.payload,
                approval_id=req.id,
                note=note,
            ),
        )
        self.approvals.register_executor(
            "node.delete",
            lambda req, _opt, _note: self.specs.execute_node_delete(req.action.target_ids[0]),
        )
        self.approvals.register_executor(
            "edge.remove",
            lambda req, _opt, _note: self.specs.execute_edge_remove(
                str(req.action.payload["edge_id"])
            ),
        )
        self.approvals.register_executor(
            "batch.apply",
            lambda req, _opt, note: self.specs.execute_batch_apply(
                list(req.action.payload.get("operations", [])),
                approval_id=req.id,
                note=note,
            ),
        )
        self.approvals.register_executor(
            "instruction.update",
            lambda req, _opt, _note: self.instructions.execute_instruction_update(
                req.action.target_ids[0], req.action.payload
            ),
        )
        self.approvals.register_executor(
            "workflow.transition",
            lambda req, _opt, note: self.workflows.execute_approved_transition(
                req.action.target_ids[0],
                to_stage=str(req.action.payload["to_stage"]),
                approval_id=req.id,
                reason=note or str(req.action.payload.get("reason", "")),
            ),
        )
        self.approvals.register_rejection_handler(
            "workflow.transition",
            lambda req, decision, reason: self.workflows.handle_rejected_transition(
                req.action.target_ids[0],
                approval_id=req.id,
                decision=decision,
                reason=reason,
            ),
        )
        self.approvals.register_executor("agent.decision", self.specs.execute_agent_decision)
        self.approvals.register_executor(CONFLICT, self.review_decisions.decide_conflict)
        self.approvals.register_rejection_handler(CONFLICT, self._after_rejected_conflict)
        self.approvals.register_executor(
            "exclusion.add",
            lambda req, _opt, _note: self.exclusions.execute_add_rule(req.action.payload),
        )
        self.approvals.register_executor(
            "exclusion.toggle",
            lambda req, _opt, _note: self.exclusions.execute_toggle_rule(
                str(req.action.payload["rule_id"]),
                enabled=bool(req.action.payload["enabled"]),
            ),
        )
        self.approvals.register_executor(
            "exclusion.remove",
            lambda req, _opt, _note: self.exclusions.execute_remove_rule(
                str(req.action.payload["rule_id"])
            ),
        )
        self.approvals.register_executor(
            "binding.remove",
            lambda req, _opt, _note: self.execute_binding_remove(
                str(req.action.payload["binding_id"])
            ),
        )
        self.approvals.register_executor(
            "flow.propose",
            lambda req, _opt, _note: self.flows.execute_flow_propose(req.action.payload),
        )
        self.approvals.register_executor(
            "flow.delete",
            lambda req, _opt, _note: self.flows.execute_flow_delete(
                str(req.action.payload["flow_id"])
            ),
        )
        self.approvals.register_approved_listener(
            lambda req: self.todos.unblock_for_approval(req.id)
        )

    # --- Public Read Facade (keeps CLI and Dashboard decoupled from storage internals) ---

    def get_config(self) -> ProjectConfig:
        return self.repo.load_config()

    def get_lockfile(self) -> Lockfile:
        return self.repo.load_lockfile()

    def get_ui_preferences(self) -> UiPreferences:
        return self.repo.load_ui_preferences()

    def update_ui_preferences(self, **changes: Any) -> UiPreferences:
        """Merge and persist local dashboard user preferences without mutating repository snapshots."""
        for name in PROMPT_DEFAULTS.keys() & changes.keys():
            if changes[name] is not None and (problem := prompt_problem(changes[name])):
                raise ValueError(problem)
        current = self.repo.load_ui_preferences().model_dump(mode="json")
        current.update({k: v for k, v in changes.items() if v is not None})
        if "favorite_flow_ids" in current:
            current["favorite_flow_ids"] = list(dict.fromkeys(current["favorite_flow_ids"]))
        updated = UiPreferences.model_validate(current)
        self.repo.save_ui_preferences(updated)
        return updated

    def toggle_favorite_flow(self, flow_id: str) -> list[str]:
        """Toggle a Project Flow ID in local snapshot-invariant favorite preferences."""
        prefs = self.repo.load_ui_preferences()
        favorites = list(prefs.favorite_flow_ids)
        if flow_id in favorites:
            favorites.remove(flow_id)
        else:
            favorites.append(flow_id)
        return self.update_ui_preferences(favorite_flow_ids=favorites).favorite_flow_ids

    # --- Project Flows Facade (S054) ---

    def list_flows(self, *, sort_mode: str = "overview") -> list[dict[str, Any]]:
        """List Project Flow summaries sorted for Overview or horizontal preview strip."""
        prefs = self.repo.load_ui_preferences()
        return self.flows.list_flow_summaries(prefs.favorite_flow_ids, sort_mode=sort_mode)

    def flow_feed(
        self,
        *,
        sort_mode: str = "overview",
        loaded_ids: list[str] | tuple[str, ...] = (),
        append: bool = False,
    ) -> dict[str, Any]:
        """Return the batch-loaded Project Flows table and, in strip mode, all favorites."""
        prefs = self.repo.load_ui_preferences()
        return self.flows.flow_feed(
            prefs.favorite_flow_ids,
            sort_mode=sort_mode,
            loaded_ids=loaded_ids,
            append=append,
            limit=TASK_BATCH_SIZE,
        )

    def get_flow(
        self,
        flow_id: str,
        *,
        version: int | None = None,
        compare_to: int | None = None,
    ) -> dict[str, Any]:
        """Return full Project Flow detail view including hierarchy, sync report, and optional comparison."""
        prefs = self.repo.load_ui_preferences()
        return self.flows.get_flow_detail(
            flow_id,
            version=version,
            compare_to=compare_to,
            favorite_ids=prefs.favorite_flow_ids,
        )

    def create_flow(
        self,
        title: str,
        nodes: list[FlowNode | dict[str, Any]],
        edges: list[FlowEdge | dict[str, Any]],
        *,
        description: str = "",
        tracked_roots: list[str] | None = None,
        flow_id: str | None = None,
        actor: str = "agent",
        summary: str = "Initial version",
    ) -> ProjectFlowRecord:
        return self.flows.create_flow(
            title,
            nodes,
            edges,
            description=description,
            tracked_roots=tracked_roots,
            flow_id=flow_id,
            actor=actor,
            summary=summary,
        )

    def sync_flow(
        self,
        flow_id: str,
        nodes: list[FlowNode | dict[str, Any]],
        edges: list[FlowEdge | dict[str, Any]],
        *,
        title: str | None = None,
        description: str | None = None,
        tracked_roots: list[str] | None = None,
        actor: str = "agent",
        summary: str = "Synchronized with specifications",
    ) -> ProjectFlowRecord:
        return self.flows.sync_flow(
            flow_id,
            nodes,
            edges,
            title=title,
            description=description,
            tracked_roots=tracked_roots,
            actor=actor,
            summary=summary,
        )

    def propose_flow(
        self,
        title: str,
        nodes: list[FlowNode | dict[str, Any]],
        edges: list[FlowEdge | dict[str, Any]],
        *,
        flow_id: str | None = None,
        description: str = "",
        tracked_roots: list[str] | None = None,
        rationale: str = "",
        actor: str = "agent",
    ) -> ApprovalRequest:
        return self.flows.propose_flow(
            title,
            nodes,
            edges,
            flow_id=flow_id,
            description=description,
            tracked_roots=tracked_roots,
            rationale=rationale,
            actor=actor,
        )

    def delete_flow(
        self,
        flow_id: str,
        *,
        actor: str = "agent",
        rationale: str = "",
    ) -> dict[str, Any]:
        return self.flows.delete_flow(flow_id, actor=actor, rationale=rationale)

    def benchmark_flow(self, flow_id: str) -> dict[str, Any]:
        return self.flows.benchmark_flow(flow_id)

    def state_token(self) -> str:
        return self.repo.compute_state_token()

    def reports_state(self) -> str:
        return self.repo.compute_reports_state()

    def lean_toolchain(self) -> str:
        return self.repo.read_lean_toolchain()

    def list_nodes(self) -> list[SpecNode]:
        return self.specs.list_nodes()

    def get_node(self, node_id: str) -> SpecNode | None:
        return self.specs.get_node(node_id)

    def list_edges(self) -> list[SpecEdge]:
        return self.specs.list_edges()

    def list_bindings(self) -> list[BindingRecord]:
        return self.bindings.list_bindings()

    def get_binding(self, binding_id: str) -> BindingRecord | None:
        return self.bindings.get_binding(binding_id)

    def list_instructions(self) -> list[InstructionRecord]:
        return self.instructions.list_instructions()

    def list_workflows(self) -> list[WorkflowDefinition]:
        return self.workflows.list_workflows()

    def get_workflow(self, workflow_id: str) -> WorkflowDefinition | None:
        return self.workflows.get_workflow(workflow_id)

    def list_tasks(self) -> list[TaskRecord]:
        return self.workflows.list_tasks()

    def todo_feed(
        self,
        *,
        offset: int = 0,
        limit: int = 45,
        loaded_ids: list[str] | None = None,
        include_new: bool = False,
    ) -> dict[str, Any]:
        return self.todos.overview_feed(
            offset=offset, limit=limit, loaded_ids=loaded_ids, include_new=include_new
        )

    def task_feed(
        self, *, offset: int = 0, limit: int = 15, anchor: str | None = None,
        loaded_ids: list[str] | None = None,
    ) -> dict:
        return self.workflows.task_feed(offset=offset, limit=limit, anchor=anchor, loaded_ids=loaded_ids)

    def complexity_report(self) -> dict:
        return complexity_report(self.repo)

    def set_complexity_limit(self, value: float | None) -> int:
        return set_complexity_limit(self.repo, value)

    def parse_setting(self, key: str, entered: Any) -> Any:
        return parse_setting(self.repo, key, entered)

    def with_related_changes(self, change: SettingChange) -> list[SettingChange]:
        return with_related_changes(self.repo, change)

    def change_project_settings(self, changes: Iterable[SettingChange], *, confirmed: bool = False) -> None:
        change_project_settings(self.repo, changes, confirmed=confirmed)

    def get_task(self, task_id: str) -> TaskRecord | None:
        return self.workflows.get_task(task_id)

    def list_runs(self) -> list[RunRecord]:
        return self.repo.list_runs()

    def get_run(self, run_id: str) -> RunRecord | None:
        return self.repo.get_run(run_id)

    def list_exclusions(self) -> list[ExclusionRule]:
        return self.exclusions.list_rules()

    def preview_exclusions(
        self,
        *,
        kind: ExclusionKind | None = None,
        pattern: str | None = None,
        applies_to: ExclusionScope = ExclusionScope.coverage,
    ) -> dict[str, Any]:
        """Preview active exclusion impact or evaluate a single unsaved candidate rule (S026)."""
        candidate: ExclusionRule | None = None
        if kind is not None and pattern is not None:
            clean_pat, _ = self.exclusions.validate_rule_inputs(kind, pattern, "preview")
            candidate = ExclusionRule(
                id="PREVIEW",
                kind=kind,
                pattern=clean_pat,
                applies_to=applies_to,
                reason="Live preview",
                enabled=True,
                created_by="human",
            )
        return self.exclusions.preview(candidate_rule=candidate)

    def add_exclusion(
        self,
        *,
        kind: ExclusionKind,
        pattern: str,
        reason: str,
        applies_to: ExclusionScope = ExclusionScope.coverage,
        created_by: str = "agent",
        bypass_approval: bool = False,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        return self.exclusions.add_rule(
            kind=kind,
            pattern=pattern,
            reason=reason,
            applies_to=applies_to,
            created_by=created_by,
            bypass_approval=bypass_approval,
            task_id=task_id,
        )

    def toggle_exclusion(
        self,
        rule_id: str,
        *,
        enabled: bool,
        reason: str = "",
        actor: str = "agent",
        bypass_approval: bool = False,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        return self.exclusions.toggle_rule(
            rule_id,
            enabled=enabled,
            reason=reason,
            actor=actor,
            bypass_approval=bypass_approval,
            task_id=task_id,
        )

    def remove_exclusion(
        self,
        rule_id: str,
        *,
        reason: str = "",
        actor: str = "agent",
        bypass_approval: bool = False,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        return self.exclusions.remove_rule(
            rule_id,
            reason=reason,
            actor=actor,
            bypass_approval=bypass_approval,
            task_id=task_id,
        )

    def rebuild_indexes(self, *, semantic: bool = False, force: bool = False) -> dict[str, Any]:
        """Rebuild FTS5 lexical index and optionally the vector index."""
        fts_count = self.repo.rebuild_index()
        result: dict[str, Any] = {"fts5_indexed": fts_count}
        if semantic:
            result["semantic"] = self.rag.rebuild_index(force=force)
        return result

    def update_vectors(self) -> None:
        """Embed every text that changed: specifications, documents, Todos and wiki chapters."""
        self.rag.rebuild_index()
        self.todos.update_vectors()
        self.wiki_queries.update_vectors()
        self.neighbors.update_vectors()
        self.lean_neighbors.update_vectors()

    def index_status(self) -> dict[str, Any]:
        return {
            "fts5_present": self.repo.has_fts_index(),
            "rag": self.rag.status(),
        }

    # --- Project Initialization & Bootstrap ---

    def list_skills(self, *, target: SkillTarget | str = SkillTarget.agents) -> dict[str, Any]:
        """List bundled core skills and workspace-installed skills."""
        resolved_target = self.skills.coerce_target(target)
        return {
            "target": resolved_target.value,
            "bundled": [
                {
                    "name": item["name"],
                    "description": item["description"],
                    "managed": item["managed"],
                }
                for item in self.skills.list_bundled_skills()
            ],
            "installed": self.skills.discover_installed_skills(target=resolved_target),
        }

    def sync_skills(
        self,
        *,
        target: SkillTarget | str = SkillTarget.agents,
        conflict_mode: ConflictMode | str = ConflictMode.warn,
    ) -> dict[str, Any]:
        """Synchronize bundled core GroundControl skills into the workspace."""
        return self.skills.sync_skills(target=target, conflict_mode=conflict_mode)

    def init_project(
        self,
        *,
        project_name: str | None = None,
        description: str = "",
        default_policy: PolicyMode = PolicyMode.mutable,
        docs_dir: str = "docs",
        formal_dir: str = "formal",
        test_command: list[str] | None = None,
        write_agents_md: bool = True,
        agents_mode: ConflictMode | str = ConflictMode.warn,
        write_docs: bool = True,
        docs_mode: ConflictMode | str = ConflictMode.warn,
        write_skills: bool = True,
        skills_target: SkillTarget | str = SkillTarget.agents,
        skills_mode: ConflictMode | str = ConflictMode.warn,
        config_mode: ConflictMode | str = ConflictMode.warn,
    ) -> dict[str, Any]:
        """Single-command non-destructive bootstrap for `.spec/`, base docs, core skills, and AGENTS.md."""
        return self.initializer.initialize(
            project_name=project_name,
            description=description,
            default_policy=default_policy,
            docs_dir=docs_dir,
            formal_dir=formal_dir,
            test_command=test_command,
            write_agents_md=write_agents_md,
            agents_mode=agents_mode,
            write_docs=write_docs,
            docs_mode=docs_mode,
            write_skills=write_skills,
            skills_target=skills_target,
            skills_mode=skills_mode,
            config_mode=config_mode,
        )

    def guide(self) -> dict[str, Any]:
        cfg = self.get_config()
        required_insts = self.instructions.required_guide_rules()
        default_rules = [
            "Query applicable specifications before editing code",
            "Submit proposals for protected (`approval_required`) specifications and await frontend approval",
            "Follow the active workflow stage and record checkpoints",
            "Always run `spec run` for verification (application tests are always included)",
        ]
        active_tasks = [
            {
                "id": t.id,
                "goal": t.goal,
                "workflow": t.workflow_id,
                "stage": t.stage,
                "state": t.state,
            }
            for t in self.list_tasks()
            if t.state in ("active", "blocked_on_approval")
        ]
        active_todos = [
            {
                "id": item["id"],
                "title": item["title"],
                "state": item["state"],
                "progress_pct": item["progress_pct"],
                "done_tasks": item["done_tasks"],
                "total_tasks": item["total_tasks"],
                "in_progress_tasks": item["in_progress_tasks"],
                "waits_for_run": item["completion_blocked"] is not None,
            }
            for item in self.todos.overview_feed(include_new=False, limit=100)["items"]
            if item["section"] == "in_progress"
        ]
        return {
            "project": cfg.project_name,
            "description": cfg.description,
            "protocol_version": 1,
            "instructions": required_insts or default_rules,
            "active_todos": active_todos,
            "active_tasks": active_tasks,
            "pending_approvals": self.approvals.pending_count(),
            "available_workflows": [w.id for w in self.list_workflows()],
            "task_workflow_policy": (
                "Track non-trivial work in a Todo (`spec todo create`, `spec todo plan publish`, "
                "`spec todo plan task-status`, `spec todo plan subtask`) following the applicable "
                "Agent Workflow blueprint rather than creating legacy `TSK-###` workflow tasks."
            ),
            "suggestions_channel": (
                "Suggestions are ALWAYS open: whenever you encounter CLI, workflow, wiki, verification, "
                "or UI friction, run `spec suggest --title '...' --problem '...' --proposal '...' --request-approval`."
            ),
            "commands": {
                "status": "spec status",
                "overview": "spec overview",
                "coverage": "spec coverage",
                "bindings_coverage": "spec bindings list",
                "audit": "spec audit",
                "inspect": "spec inspect",
                "formal_list": "spec formal list",
                "formal_get": "spec formal get",
                "formal_neighbors": "spec formal neighbors <ID>",
                "context": "spec context",
                "query": "spec query",
                "search": "spec search",
                "instructions": "spec instructions query",
                "todo_list": "spec todo list --state new --state planned",
                "todo_create": "spec todo create --title '<goal>'",
                "todo_show": "spec todo show <TD-ID>",
                "todo_plan_publish": "spec todo plan publish <TD-ID> --file plan.json --if-revision <N>",
                "todo_plan_next": "spec todo plan next <TD-ID>",
                "todo_plan_task_status": "spec todo plan task-status <TD-ID> <TASK_IDS...> --status <status> --if-revision <N>",
                "todo_plan_subtask": "spec todo plan subtask <TD-ID> <SUBTASK_IDS...> --done --if-revision <N>",
                "workflow_list": "spec workflow list",
                "workflow_show": "spec workflow show <workflow_id>",
                "approvals": "spec approvals list",
                "suggest": "spec suggest",
                "reminder_list": "spec reminder list --due",
                "reminder_show": "spec reminder show <AUD-ID>",
                "verify": "spec run",
                "wiki_compile": "spec wiki compile",
                "wiki_query": "spec wiki query",
                "wiki_read": "spec wiki read <page>#<chapter>",
                "wiki_write": "spec wiki write <page> '<title>' --file chapter.md",
                "wiki_lint": "spec wiki lint",
                "skills_list": "spec skills list",
                "skills_sync": "spec skills sync",
                "dashboard": "spec dashboard",
            },
        }

    def status(self) -> dict[str, Any]:
        cfg = self.get_config()
        current_snapshot = self.repo.compute_snapshot()
        runs = self.list_runs()
        last_run = runs[0] if runs else None
        lock = self.get_lockfile()
        is_current_verified = bool(
            lock.verified_run and lock.verified_snapshot == current_snapshot
            and lock.verification_digest == self.repo.verification_digest()
        )
        return {
            "project": cfg.project_name,
            "initialized": self.repo.is_initialized,
            "current_snapshot": current_snapshot,
            "is_verified": is_current_verified,
            "last_run": (
                {
                    "id": last_run.id,
                    "ok": last_run.ok,
                    "snapshot": last_run.snapshot,
                    "timestamp": last_run.timestamp,
                    "checks": {k: v.value for k, v in last_run.checks.items()},
                }
                if last_run
                else None
            ),
            "last_verified": (
                {
                    "run_id": lock.verified_run,
                    "snapshot": lock.verified_snapshot,
                    "updated_at": lock.updated_at,
                }
                if lock.verified_run
                else None
            ),
            "pending_approvals": self.approvals.pending_count(),
            "wiki_stale_pages": self.wiki.stale_pages_count(current_snapshot),
        }

    def overview(self, *, include_grounding: bool = False) -> dict[str, Any]:
        with self.repo.one_reading():
            return self._overview(include_grounding)

    def _overview(self, include_grounding: bool) -> dict[str, Any]:
        policies = self.graph.effective_policies()
        status = self.status()
        coverage = self._coverage_report(status) if include_grounding else None
        protected_count = sum(
            1
            for policy in policies.values()
            if policy.effective
            in (PolicyMode.approval_required, PolicyMode.immutable)
        )
        return {
            "status": status,
            **({"report": coverage} if coverage else {}),
            "counts": {
                "nodes": len(policies),
                "protected_nodes": protected_count,
                "edges": len(self.list_edges()),
                "bindings": len(self.list_bindings()),
                "instructions": len(self.list_instructions()),
                "workflows": len(self.list_workflows()),
                "active_tasks": sum(
                    1 for t in self.list_tasks() if t.state in ("active", "blocked_on_approval")
                ),
                "pending_approvals": self.approvals.pending_count(),
                "runs": len(self.list_runs()),
            },
            "coverage": coverage["code"] if coverage else self.bindings.coverage_summary(),
        }

    # --- Delegated Specification & Instruction Operations ---

    def get_spec_schema(self, kind: NodeKind | None = None) -> dict[str, Any]:
        """Return authoritative SDD v1 specification schema, rules, and templates (S027)."""
        return get_spec_schema_info(kind)

    def create_node(
        self,
        *,
        kind: NodeKind,
        title: str,
        node_id: str | None = None,
        scope: str = "",
        status: NodeStatus = NodeStatus.active,
        payload: dict[str, Any] | None = None,
        policy: PolicyConfig | None = None,
        parent_id: str | None = None,
        provenance: str = "agent",
        strict_schema: bool = False,
        linked_ids: Iterable[str] = (),
        paths: Iterable[str] = (),
    ) -> dict[str, Any]:
        return self.specs.create_node(
            kind=kind,
            title=title,
            node_id=node_id,
            scope=scope,
            status=status,
            payload=payload,
            policy=policy,
            parent_id=parent_id,
            provenance=provenance,
            strict_schema=strict_schema,
            linked_ids=linked_ids,
            paths=paths,
        )

    def get_node_detail(self, node_id: str) -> dict[str, Any] | None:
        return self.specs.get_node_detail(node_id)

    def _node(self, node_id: str) -> SpecNode:
        node = self.specs.get_node(node_id)
        if node is None:
            raise ValueError(f"Specification '{node_id}' not found.")
        return node

    def find_neighbors(self, target: str | Candidate, *, limit: int | None = None) -> dict[str, Any]:
        """Return the full text of the specifications close to a saved or a proposed one (S075)."""
        if isinstance(target, str):
            target = self.neighbors.candidate(self._node(target))
        return self.neighbors.describe(self.neighbors.find(target, limit=limit))

    def update_node(
        self,
        node_id: str,
        patch: dict[str, Any],
        *,
        expected_revision: int | None = None,
        rationale: str = "",
        task_id: str | None = None,
        dry_run: bool = False,
        bypass_approval: bool = False,
        strict_schema: bool = False,
    ) -> dict[str, Any]:
        return self.specs.update_node(
            node_id,
            patch,
            expected_revision=expected_revision,
            rationale=rationale,
            task_id=task_id,
            dry_run=dry_run,
            bypass_approval=bypass_approval,
            strict_schema=strict_schema,
        )

    def delete_node(
        self,
        node_id: str,
        *,
        rationale: str = "",
        task_id: str | None = None,
        bypass_approval: bool = False,
    ) -> dict[str, Any]:
        return self.specs.delete_node(
            node_id, rationale=rationale, task_id=task_id, bypass_approval=bypass_approval
        )

    def apply_batch(
        self,
        operations: list[dict[str, Any]],
        *,
        rationale: str = "",
        task_id: str | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        return self.specs.apply_batch(
            operations, rationale=rationale, task_id=task_id, dry_run=dry_run
        )

    def add_edge(
        self,
        *,
        source: str,
        target: str,
        edge_type: EdgeType,
        reason: str = "",
        origin: str = "declared",
    ) -> dict[str, Any]:
        return self.specs.add_edge(
            source=source, target=target, edge_type=edge_type, reason=reason, origin=origin
        )

    def remove_edge(
        self, edge_id: str, *, rationale: str = "", task_id: str | None = None
    ) -> dict[str, Any]:
        return self.specs.remove_edge(edge_id, rationale=rationale, task_id=task_id)

    def create_instruction(
        self,
        *,
        instruction: str,
        category: str = "best_practice",
        scope: dict[str, Any] | None = None,
        stages: list[str] | None = None,
        priority: InstructionPriority = InstructionPriority.required,
        reason: str = "",
        policy: PolicyMode = PolicyMode.mutable,
        inst_id: str | None = None,
    ) -> InstructionRecord:
        return self.instructions.create_instruction(
            instruction=instruction,
            category=category,
            scope=scope,
            stages=stages,
            priority=priority,
            reason=reason,
            policy=policy,
            inst_id=inst_id,
        )

    def query_instructions(
        self,
        *,
        language: str | None = None,
        stage: str | None = None,
        component: str | None = None,
        category: str | None = None,
    ) -> list[InstructionRecord]:
        return self.instructions.query_instructions(
            language=language, stage=stage, component=component, category=category
        )

    # --- Search, Context, Diagnostics & Audits ---

    def search(
        self,
        query: str = "",
        *,
        kind: str | None = None,
        scope: str | None = None,
        status: str | None = None,
        policy: str | None = None,
        entity_type: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        if not self.repo.has_fts_index():
            self.repo.rebuild_index()
        return self.repo.index.search(
            query,
            kind=kind,
            scope=scope,
            status=status,
            policy=policy,
            entity_type=entity_type,
            limit=limit,
        )

    def search_advanced(
        self,
        query: str = "",
        *,
        mode: str = "hybrid",
        kind: str | None = None,
        scope: str | None = None,
        status: str | None = None,
        policy: str | None = None,
        entity_type: str | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Run lexical, semantic (by meaning), or hybrid RRF search."""
        if mode not in _SEARCH_MODES:
            raise ValueError(f"Unknown search mode '{mode}'. Use {', '.join(_SEARCH_MODES)}.")
        cleaned = query.strip()
        if not cleaned or mode == "lexical":
            items = self.search(
                cleaned,
                kind=kind,
                scope=scope,
                status=status,
                policy=policy,
                entity_type=entity_type,
                limit=limit,
            )
            return {
                "query": cleaned,
                "mode": "lexical",
                "semantic_used": False,
                "fallback_reason": None,
                "model": self.rag.model_name,
                "count": len(items),
                "items": items,
            }

        if mode == "semantic":
            sem = self.rag.semantic_search(
                cleaned,
                kind=kind,
                scope=scope,
                policy=policy,
                entity_type=entity_type,
                limit=limit,
            )
            return {
                "query": cleaned,
                "mode": "semantic",
                "semantic_used": sem["semantic_used"],
                "fallback_reason": sem["fallback_reason"],
                "model": sem["model"],
                "count": len(sem["items"]),
                "items": sem["items"],
            }

        lexical = self.search(
            cleaned,
            kind=kind,
            scope=scope,
            status=status,
            policy=policy,
            entity_type=entity_type,
            limit=limit,
        )
        hybrid = self.rag.hybrid_search(
            cleaned,
            lexical_results=lexical,
            kind=kind,
            scope=scope,
            policy=policy,
            entity_type=entity_type,
            limit=limit,
        )
        return {
            "query": cleaned,
            "mode": hybrid["mode"],
            "semantic_used": hybrid["semantic_used"],
            "fallback_reason": hybrid["fallback_reason"],
            "model": hybrid["model"],
            "count": len(hybrid["items"]),
            "items": hybrid["items"],
        }

    def build_context(
        self,
        *,
        spec_id: str | None = None,
        symbol: str | None = None,
        stage: str | None = None,
        max_tokens: int = 4000,
    ) -> dict[str, Any]:
        target_ids: list[str] = [spec_id] if spec_id else []
        if symbol:
            for b in self.list_bindings():
                if symbol in b.qualified_name and b.spec_id not in target_ids:
                    target_ids.append(b.spec_id)

        required: list[dict[str, Any]] = []
        for tid in target_ids:
            node = self.get_node(tid)
            if node:
                pol = self.graph.resolve_effective_policy(tid)
                ginfo = self.graph.node_grounding(tid)
                required.append(
                    {
                        "id": node.id,
                        "kind": node.kind.value,
                        "title": node.title,
                        "effective_policy": pol.effective.value,
                        "grounding": ginfo,
                        "payload": node.payload,
                    }
                )
        for inst in self.query_instructions(stage=stage):
            if inst.priority == InstructionPriority.required:
                required.append(
                    {
                        "id": inst.id,
                        "kind": "instruction",
                        "priority": inst.priority.value,
                        "instruction": inst.instruction,
                    }
                )

        estimated = max(1, len(str(required)) // 4)
        lean_code = self.lean_neighbors.for_context(target_ids, room=(max_tokens - estimated) * 4)
        estimated += len(str(lean_code)) // 4
        runs = self.list_runs()
        latest_diags = (
            [d.model_dump(mode="json") for d in runs[0].diagnostics[:5]] if runs else []
        )
        return {
            "stage": stage,
            "snapshot": self.repo.compute_snapshot(),
            "required": required,
            "lean_code": lean_code,
            "latest_diagnostics": latest_diags,
            "budget": {"limit": max_tokens, "estimated_tokens": estimated},
            "truncated": estimated > max_tokens,
        }

    def doctor(self) -> dict[str, Any]:
        """Inspect local prerequisites, storage health, NiceGUI, Lean, and search by meaning."""
        nicegui_ok = importlib.util.find_spec("nicegui") is not None
        pytest_ok = importlib.util.find_spec("pytest") is not None or shutil.which("pytest") is not None
        return {
            "python": sys.version.split()[0],
            "project_root": str(self.project_root),
            "initialized": self.repo.is_initialized,
            "fts5_index_present": self.repo.has_fts_index(),
            "nicegui_installed": nicegui_ok,
            "pytest_available": pytest_ok,
            "lean_lake_installed": shutil.which("lake") is not None,
            "formal_project_present": self.repo.has_lakefile(),
            "rag": self.rag.status(),
        }

    def diff_against_verified(self) -> dict[str, Any]:
        """Compare current bindings and specifications against `.spec/spec.lock`."""
        lock = self.get_lockfile()
        current_snap = self.repo.compute_snapshot()
        nodes = {n.id: n for n in self.list_nodes()}
        bindings = {b.id: b for b in self.list_bindings()}

        changed_specs: list[dict[str, Any]] = []
        changed_bindings: list[dict[str, Any]] = []
        new_bindings: list[str] = []
        removed_bindings: list[str] = []

        # Bindings of the same file follow each other, so that each file is parsed once.
        for bid, b in sorted(bindings.items(), key=lambda item: item[1].path):
            prev = lock.entries.get(bid)
            if prev is None:
                new_bindings.append(bid)
                continue
            resolved = self.bindings.resolve_binding(b)
            body_changed = prev.ast_hash and prev.ast_hash != resolved.ast_hash
            if body_changed or (prev.signature_hash and prev.signature_hash != resolved.signature_hash):
                changed_bindings.append(
                    {
                        "binding_id": bid,
                        "spec_id": b.spec_id,
                        "qualified_name": b.qualified_name,
                        "reason": "ast_changed" if body_changed else "signature_changed",
                    }
                )
        verified = {entry.spec_id: entry.spec_hash for entry in lock.entries.values()} | lock.spec_hashes
        for spec_id, spec_hash in sorted(verified.items()):
            node = nodes.get(spec_id)
            if node is not None and spec_hash != self.specs.node_semantic_hash(node):
                changed_specs.append({"spec_id": node.id, "title": node.title})

        for bid in lock.entries:
            if bid not in bindings:
                removed_bindings.append(bid)

        return {
            "baseline_run": lock.verified_run,
            "baseline_snapshot": lock.verified_snapshot or None,
            "current_snapshot": current_snap,
            "in_sync": bool(lock.verified_run and lock.verified_snapshot == current_snap
                            and lock.verification_digest == self.repo.verification_digest()),
            "changed_specs": changed_specs,
            "changed_bindings": sorted(changed_bindings, key=lambda change: change["binding_id"]),
            "new_bindings": sorted(new_bindings),
            "removed_bindings": sorted(removed_bindings),
        }

    def sdd_schema_report(self) -> dict[str, Any]:
        """Audit all active specification and decision nodes against the SDD v1 schema (S027)."""
        cfg = self.get_config()
        by_id: dict[str, dict[str, Any]] = {}
        non_compliant: list[dict[str, Any]] = []
        total = 0
        compliant = 0
        for node in sorted(self.list_nodes(), key=lambda n: n.id):
            if (
                node.kind not in SPEC_STRICT_KINDS and node.kind != NodeKind.decision
            ) or node.status != NodeStatus.active:
                continue
            total += 1
            issues = audit_node_payload(node.kind, node.payload)
            has_marker = node.payload.get("spec_schema") == SPEC_SCHEMA_VERSION
            is_ok = len(issues) == 0
            if is_ok:
                compliant += 1
            else:
                non_compliant.append(
                    {
                        "id": node.id,
                        "kind": node.kind.value,
                        "has_sdd_marker": has_marker,
                        "blocking": bool(has_marker or cfg.require_sdd_schema),
                        "issues": issues,
                    }
                )
            by_id[node.id] = {
                "compliant": is_ok,
                "has_sdd_marker": has_marker,
                "issues": issues,
            }
        pct = round(100.0 * compliant / total, 2) if total else 100.0
        return {
            "require_sdd_schema": cfg.require_sdd_schema,
            "total_specs": total,
            "compliant_specs": compliant,
            "compliance_pct": pct,
            "non_compliant": non_compliant,
            "by_id": by_id,
        }

    def audit(self) -> dict[str, Any]:
        """Audit repository for orphans, broken edges, missing bindings, SDD schema issues, and stale approvals."""
        nodes = {n.id: n for n in self.list_nodes()}
        edges = self.list_edges()
        bindings = self.list_bindings()

        has_parent = {e.target for e in edges if e.type == EdgeType.parent_of}
        orphans = [
            n.id
            for n in nodes.values()
            if n.kind != NodeKind.project and n.id not in has_parent
        ]
        broken_edges = [e.id for e in edges if e.source not in nodes or e.target not in nodes]
        cycles = self.graph.detect_hierarchy_cycles()
        # Bindings of the same file follow each other, so that each file is parsed once.
        missing_bindings = [
            b.id
            for b in sorted(bindings, key=lambda b: b.path)
            if self.bindings.resolve_binding(b).status != BindingStatus.resolved
        ]
        stale_approvals = [
            req.id
            for req in self.approvals.list_requests(status=ApprovalStatus.pending)
            if not self.approvals.check_freshness(req.id)["fresh"]
        ]
        cov = self.bindings.coverage_summary()
        grounding = self.graph.compute_grounding_report()
        ungrounded_specs = grounding["spec_grounding"]["ungrounded_specs"]
        ungrounded_formal = grounding["formal_grounding"]["ungrounded_formal"]
        enforce_grounding = bool(self.get_config().required_coverage_paths)
        schema_report = self.sdd_schema_report()
        blocking_schema = [item for item in schema_report["non_compliant"] if item["blocking"]]
        issues_count = (
            len(broken_edges)
            + len(cycles)
            + len(missing_bindings)
            + len(cov["uncovered_symbols"])
            + len(blocking_schema)
            + (len(ungrounded_specs) + len(ungrounded_formal) if enforce_grounding else 0)
        )
        return {
            "ok": issues_count == 0,
            "issues_count": issues_count,
            "orphan_nodes": sorted(orphans),
            "broken_edges": sorted(broken_edges),
            "hierarchy_cycles": cycles,
            "missing_or_ambiguous_bindings": sorted(missing_bindings),
            "uncovered_required_symbols": cov["uncovered_symbols"],
            "ungrounded_specifications": ungrounded_specs,
            "ungrounded_formal_artifacts": ungrounded_formal,
            "schema_violations": schema_report["non_compliant"],
            "stale_approvals": sorted(stale_approvals),
        }

    def inspect(self) -> dict[str, Any]:
        """Run fast static diagnostics without executing tests or updating spec.lock."""
        return self.compiler.inspect()

    def coverage_report(self) -> dict[str, Any]:
        """Return separate Spec-to-Code coverage, Spec-to-Formal Lean coverage, and lock sync."""
        with self.repo.one_reading():
            return self._coverage_report(self.status())

    def _coverage_report(self, st: dict[str, Any]) -> dict[str, Any]:
        cfg = self.get_config()
        code_cov = self.bindings.coverage_summary()
        behavior = self.behavior.summary()
        nodes = self.list_nodes()
        edges = self.list_edges()

        formal_models = [n for n in nodes if n.kind == NodeKind.formal_model]
        theorems = [n for n in nodes if n.kind == NodeKind.theorem]
        spec_kinds = {
            NodeKind.spec,
            NodeKind.contract,
            NodeKind.invariant,
            NodeKind.constraint,
            NodeKind.requirement,
        }
        leaf_specs = [n for n in nodes if n.kind in spec_kinds]
        formal_links = [
            {"edge_id": e.id, "formal_id": e.source, "spec_id": e.target, "reason": e.reason}
            for e in edges
            if e.type == EdgeType.formalizes
        ]
        formalized_spec_ids = sorted({lk["spec_id"] for lk in formal_links})
        formal_pct = (
            round(100.0 * len(formalized_spec_ids) / len(leaf_specs), 2) if leaf_specs else 0.0
        )
        grounding = self.graph.compute_grounding_report()
        spec_g = grounding["spec_grounding"]
        formal_g = grounding["formal_grounding"]
        overall_ok = (
            code_cov["coverage_pct"] == 100.0
            and code_cov["missing_bindings"] == 0
            and not spec_g["ungrounded_specs"]
            and not formal_g["ungrounded_formal"]
            and not (behavior["required"] and (behavior["missing"] or behavior["undecided"]))
        )
        return {
            "snapshot": st["current_snapshot"],
            "is_verified": st["is_verified"],
            "overall_ok": overall_ok,
            "code": code_cov,
            "behavior": behavior,
            "spec_grounding": spec_g,
            "formal": {
                "lean_configured": self.repo.has_lakefile(),
                "require_lean": cfg.require_lean,
                "toolchain": self.lean_toolchain(),
                "formal_models": len(formal_models),
                "theorems": len(theorems),
                "leaf_specs": len(leaf_specs),
                "formalized_spec_ids": formalized_spec_ids,
                "formal_coverage_pct": formal_pct,
                "formalizes_links": formal_links,
                **formal_g,
            },
        }

    def suggest_bindings(self) -> list[dict[str, str]]:
        """Generate ready-to-run `spec bind` command suggestions for uncovered required symbols (APR-003)."""
        cov = self.bindings.coverage_summary()
        return [
            {
                "path": sym["path"],
                "qualified_name": sym["qualified_name"],
                "kind": sym["kind"],
                "command": (
                    f"spec bind <SPEC_ID> --path {sym['path']} "
                    f"--symbol {sym['qualified_name']} --kind {sym['kind']}"
                ),
            }
            for sym in cov["uncovered_symbols"]
        ] + self.behavior.summary()["missing_links"]

    def bind_module(self, spec_id: str, rel_path: str) -> list[BindingRecord]:
        """Bulk-bind the uncovered public Python symbols and the values in `rel_path` to `spec_id` (APR-003)."""
        if self.get_node(spec_id) is None:
            raise ValueError(f"Specification '{spec_id}' not found.")
        target = self.repo.resolve_project_path(rel_path)
        if target is None or not target.is_file():
            raise ValueError(f"Python source file '{rel_path}' not found inside project root.")
        norm_rel = self.repo.relative_posix(target)
        existing = {
            (b.path, b.qualified_name)
            for b in self.list_bindings()
            if b.status == BindingStatus.resolved
        }
        created: list[BindingRecord] = []
        inline_info = parse_inline_directives(norm_rel, self.repo.lenient_text(norm_rel))
        rules = self.exclusions.list_rules()
        for sym in self.bindings.discover_file_symbols(norm_rel):
            if sym["name"].startswith("_") or sym["kind"] not in ("function", "class", "values"):
                continue
            if (
                self.exclusions.match_symbol_exclusion(
                    norm_rel,
                    sym["qualified_name"],
                    sym["local_name"],
                    sym["lineno"],
                    sym["end_lineno"],
                    inline_info=inline_info,
                    scope=ExclusionScope.coverage,
                    rules=rules,
                )
                is not None
            ):
                continue
            if (norm_rel, sym["qualified_name"]) not in existing:
                created.append(
                    self.bindings.register_binding(
                        spec_id, norm_rel, sym["qualified_name"], kind=sym["kind"]
                    )
                )
        return created

    def execute_binding_remove(self, binding_id: str) -> dict[str, Any]:
        """Remove a code binding directly after policy/approval checks have succeeded (S029)."""
        binding = self.repo.get_binding(binding_id)
        if binding is None:
            raise KeyError(f"Binding '{binding_id}' not found.")
        self.repo.delete_binding(binding_id)
        self.repo.rebuild_index()
        return {
            "status": "removed",
            "binding_id": binding.id,
            "spec_id": binding.spec_id,
            "path": binding.path,
            "qualified_name": binding.qualified_name,
        }

    def remove_binding(
        self,
        binding_id: str,
        *,
        reason: str = "",
        task_id: str | None = None,
        bypass_approval: bool = False,
    ) -> dict[str, Any]:
        """Remove a code binding while enforcing the bound specification's effective policy (S029)."""
        binding = self.repo.get_binding(binding_id)
        if binding is None:
            raise KeyError(f"Binding '{binding_id}' not found.")

        spec_node = self.specs.get_node(binding.spec_id)
        eff_policy = (
            self.graph.resolve_effective_policy(binding.spec_id)
            if spec_node is not None
            else None
        )
        if eff_policy is not None and not bypass_approval:
            if eff_policy.effective == PolicyMode.immutable:
                raise PermissionError(
                    f"Binding '{binding_id}' belongs to immutable specification '{binding.spec_id}' "
                    f"(from {eff_policy.source}) and cannot be removed."
                )
            if eff_policy.effective == PolicyMode.approval_required:
                req = self.approvals.create_request(
                    category=ApprovalCategory.spec_modification,
                    title=f"Remove binding {binding.id} ({binding.qualified_name}) from {binding.spec_id}",
                    rationale=reason
                    or f"Remove code binding {binding.id} from protected specification {binding.spec_id}.",
                    action=ApprovalAction(
                        operation="binding.remove",
                        target_ids=[binding.spec_id],
                        expected_revisions={binding.spec_id: spec_node.revision}
                        if spec_node is not None
                        else {},
                        payload={"binding_id": binding.id},
                    ),
                    diff=ApprovalDiff(
                        entries=[
                            ApprovalDiffEntry(
                                entity_id=binding.id,
                                entity_kind="binding",
                                entity_title=f"{binding.spec_id} -> {binding.qualified_name}",
                                before=binding.model_dump(mode="json"),
                                after={"status": "removed"},
                            )
                        ]
                    ),
                    source=ApprovalSource(
                        actor="agent", command="bindings.remove", task_id=task_id
                    ),
                    trigger=ApprovalTrigger(
                        policy=eff_policy.effective.value,
                        policy_source=eff_policy.source,
                        reason=eff_policy.reason,
                    ),
                )
                return {
                    "status": "pending_approval",
                    "approval_id": req.id,
                    "binding_id": binding.id,
                    "spec_id": binding.spec_id,
                    "effective_policy": eff_policy.model_dump(mode="json"),
                    "message": (
                        f"Removal of binding '{binding.id}' on protected spec '{binding.spec_id}' "
                        f"queued for frontend approval ({req.id})."
                    ),
                }

        return self.execute_binding_remove(binding_id)

    def create_formal_artifact(self, **fields: Any) -> dict[str, Any]:
        """Create a Lean model or theorem (S029). See `FormalArtifactService.create` for the fields."""
        return self.formal_artifacts.create(**fields)

    def find_lean_neighbors(self, target: str | Candidate, *, limit: int | None = None) -> dict[str, Any]:
        """Return the Lean code to read before writing some about a specification or a theorem (S077)."""
        found = self._node(target) if isinstance(target, str) else target
        return self.lean_neighbors.describe(self.lean_neighbors.find(found, limit=limit))

    def impact(self, entity_id: str, *, depth: int = 3) -> dict[str, Any]:
        return self.formal_artifacts.impact(entity_id, depth=depth)

    def tree(
        self,
        *,
        root_id: str | None = None,
        kind: str = "all",
        ungrounded_only: bool = False,
    ) -> dict[str, Any]:
        """Return the specification tree with roles, levels and grounding summaries (S020/S023)."""
        if kind not in _TREE_KINDS:
            raise ValueError(f"Unknown tree kind '{kind}'. Use {', '.join(_TREE_KINDS)}.")
        if root_id is not None and self.get_node(root_id) is None:
            raise ValueError(f"Specification '{root_id}' not found.")
        grounding = self.graph.compute_grounding_report()
        return {
            "kind": kind,
            "root_id": root_id,
            "ungrounded_only": ungrounded_only,
            "spec_grounding": grounding["spec_grounding"],
            "formal_grounding": grounding["formal_grounding"],
            "roots": self.graph.build_hierarchy_tree(
                root_id=root_id, kind=kind, ungrounded_only=ungrounded_only
            ),
        }

    def bootstrap(self) -> dict[str, Any]:
        """Single-call agent startup brief combining guide, status, coverage, and actionable next steps (S008)."""
        with self.repo.one_reading():
            return self._bootstrap()

    def _bootstrap(self) -> dict[str, Any]:
        g = self.guide()
        st = self.status()
        cov = self._coverage_report(st)
        next_actions: list[str] = []
        if not g["active_todos"]:
            next_actions.append("spec todo list --state new --state planned")
        if st["pending_approvals"] > 0:
            next_actions.append("spec approvals list --status pending")
        if cov["code"]["uncovered_symbols"]:
            next_actions.append("spec coverage --suggest")
        if cov["spec_grounding"]["ungrounded_specs"]:
            next_actions.append("spec tree --ungrounded-only")
        if cov["formal"]["ungrounded_formal"]:
            next_actions.append("spec tree --kind formal --ungrounded-only")
        if st["wiki_stale_pages"] > 0:
            next_actions.append("spec wiki compile")
        if not st["is_verified"]:
            next_actions.append("spec run")
        due_audits = self.audits.due_summary()
        if due_audits:
            next_actions.append("spec reminder list --due")
        shared_run = _shared_run(g["active_todos"])
        return {
            "project": g["project"],
            "snapshot": st["current_snapshot"],
            "is_verified": st["is_verified"],
            "pending_approvals": st["pending_approvals"],
            "wiki_stale_pages": st["wiki_stale_pages"],
            "wiki_unanswered_questions": self.activity.unanswered_questions(),
            "search_by_meaning": self.rag.provider.is_available()[1],
            "active_todos": g["active_todos"],
            **({"shared_run": shared_run} if shared_run else {}),
            "active_tasks": g["active_tasks"],
            "due_audits": due_audits,
            "mandatory_instructions": g["instructions"],
            "suggestions_channel": g["suggestions_channel"],
            "skills": self.skills.skills_summary(),
            "coverage": {
                "overall_ok": cov["overall_ok"],
                "code_pct": cov["code"]["coverage_pct"],
                "uncovered_symbols": len(cov["code"]["uncovered_symbols"]),
                "spec_grounding_pct": cov["spec_grounding"]["grounding_pct"],
                "ungrounded_specs": cov["spec_grounding"]["ungrounded_specs"],
                "formal_coverage_pct": cov["formal"]["formal_coverage_pct"],
                "formal_grounding_pct": cov["formal"]["grounding_pct"],
                "ungrounded_formal": cov["formal"]["ungrounded_formal"],
            },
            "next_actions": next_actions,
        }

    def list_formal_artifacts(self, *, kind: str | None = None) -> dict[str, Any]:
        return self.formal_artifacts.list_formal_artifacts(kind=kind)

    def get_formal_artifact(self, artifact_id: str) -> dict[str, Any] | None:
        return self.formal_artifacts.get_formal_artifact(artifact_id)

    def submit_suggestion(
        self,
        *,
        title: str,
        problem: str,
        proposal: str,
        category: str = "dx",
        entity_id: str | None = None,
        task_id: str | None = None,
        request_approval: bool = False,
    ) -> dict[str, Any]:
        """Submit an agent DX friction note / improvement proposal to the frontend. The next compile lists it."""
        return self.approvals.submit_suggestion(
            title=title,
            problem=problem,
            proposal=proposal,
            category=category,
            entity_id=entity_id,
            task_id=task_id,
            request_approval=request_approval,
        )

    def schema_for(self, kind: str) -> dict[str, Any]:
        """Return JSON schema, SDD v1 specification templates, or canonical enum catalog (APR-004/S027)."""
        if kind == "sdd":
            return get_spec_schema_info(None)
        if kind in ("spec", "contract", "invariant", "constraint", "requirement", "decision"):
            return get_spec_schema_info(NodeKind(kind))
        if kind == "enums":
            return {
                "kind": "enums",
                "enums": {
                    "NodeKind": [e.value for e in NodeKind],
                    "NodeStatus": [e.value for e in NodeStatus],
                    "PolicyMode": [e.value for e in PolicyMode],
                    "EdgeType": [e.value for e in EdgeType],
                    "CheckStatus": [e.value for e in CheckStatus],
                    "BindingStatus": [e.value for e in BindingStatus],
                    "InstructionPriority": [e.value for e in InstructionPriority],
                    "ApprovalCategory": [e.value for e in ApprovalCategory],
                    "ApprovalStatus": [e.value for e in ApprovalStatus],
                },
            }
        if kind == "flow":
            return get_flow_schema_info()
        models: dict[str, type[Any]] = {
            "todo": TodoRecord,
            "todo-plan": TodoPlan,
            "node": SpecNode,
            "approval": ApprovalRequest,
            "config": ProjectConfig,
            "audit-reminder": AuditReminder,
        }
        model_cls = models.get(kind)
        if model_cls is None:
            raise ValueError(
                f"Unknown schema kind '{kind}'. Expected one of {[*models, 'enums']}."
            )
        return {"kind": kind, "json_schema": model_cls.model_json_schema()}

    def generate_docs(self, *, include_agents_md: bool | None = None) -> dict[str, Any]:
        """Generate the entire LLM Wiki (`docs/`), optionally root `AGENTS.md`, and refresh FTS5 index."""
        should_write_agents = (
            self.get_config().manage_agents_md if include_agents_md is None else include_agents_md
        )
        result = self.wiki.compile_wiki(log_event=True, include_agents_md=should_write_agents)
        result["fts5_indexed"] = self.repo.rebuild_index()
        return result
