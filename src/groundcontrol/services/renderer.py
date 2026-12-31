"""Deterministic human-readable documentation and diagram rendering from the IR."""

from __future__ import annotations

import html
from pathlib import Path
from string import Template

from groundcontrol.ir.models import ApprovalCategory, EdgeType, InstructionPriority, NodeKind
from groundcontrol.services.graph import GraphService
from groundcontrol.services.skills import SkillService, SkillTarget
from groundcontrol.services.workflows import WorkflowService
from groundcontrol.storage.repository import SpecRepository

_REPORT_TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "report.html"


_ROWS_PER_SECTION = 25


def _table_sections(title: str, columns: tuple[str, ...], rows: list[tuple[str, str]]) -> list[str]:
    """Split a long table into sections named after their first and last ID, so readers can open one."""
    lines: list[str] = []
    for first in range(0, len(rows) or 1, _ROWS_PER_SECTION):
        part = rows[first : first + _ROWS_PER_SECTION]
        name = f"{title}: {part[0][0]} to {part[-1][0]}" if len(rows) > _ROWS_PER_SECTION else title
        lines += [f"## {name}", "", f"| {' | '.join(columns)} |", "|" + "---|" * len(columns)]
        lines += [*(row for _, row in part), ""]
    return lines


class RenderingService:
    """Compiles Markdown, sanitized HTML, Mermaid, and Graphviz DOT projections."""

    def __init__(
        self,
        repo: SpecRepository,
        graph: GraphService,
        workflows: WorkflowService,
        skills: SkillService | None = None,
    ) -> None:
        self.repo = repo
        self.graph = graph
        self.workflows = workflows
        self.skills = skills or SkillService(repo.project_root)

    def render(
        self,
        *,
        view: str = "overview",
        fmt: str = "markdown",
        scope: str | None = None,
        run_id: str | None = None,
        stamp: bool = True,
    ) -> str:
        """Render a view. Without `stamp` the text leaves out the snapshot, so it changes only with its content."""
        if fmt == "mermaid":
            return self.render_graph_mermaid(scope=scope)
        if fmt == "dot":
            return self.render_graph_dot(scope=scope)

        md = self._render_markdown_view(view=view, scope=scope, run_id=run_id, stamp=stamp)
        if fmt == "html":
            return self._markdown_to_safe_html(md)
        return md

    def _filtered_nodes(self, scope: str | None = None):
        nodes = self.repo.list_nodes()
        if not scope:
            return nodes
        s_low = scope.lower()
        return [
            n
            for n in nodes
            if s_low in n.scope.lower() or s_low in n.title.lower() or n.id.lower() == s_low
        ]

    def _render_markdown_view(
        self, *, view: str, scope: str | None = None, run_id: str | None = None, stamp: bool = True
    ) -> str:
        cfg = self.repo.load_config()
        runs = self.repo.list_runs()
        lock = self.repo.load_lockfile()
        header = (
            f"# {cfg.project_name} — {view.replace('_', ' ').title()} Report\n\n"
            "> Generated deterministically from GroundControl IR"
            + (f" | Snapshot: `{self.repo.compute_snapshot()}`" if stamp else "")
            + (f" | Scope filter: `{scope}`" if scope else "")
            + "\n\n"
        )

        if view == "overview":
            nodes = self._filtered_nodes(scope)
            bindings = self.repo.list_bindings()
            instructions = self.repo.list_instructions()
            approvals = self.repo.list_approvals()
            last_run = runs[0] if runs else None
            lines = [
                header,
                cfg.description or "No project description configured.",
                "",
                "## Summary Metrics",
                "",
                "| Dimension | Value |",
                "|---|---|",
                f"| Specifications / Nodes | {len(nodes)} |",
                f"| Code Bindings | {len(bindings)} |",
                f"| Instructions | {len(instructions)} |",
                f"| Pending Approvals | {sum(1 for a in approvals if a.status.value == 'pending')} |",
                f"| Last Run | {last_run.id + (' (PASSED)' if last_run.ok else ' (FAILED)') if last_run else 'None'} |",
                f"| Last Verified Run | {lock.verified_run or 'None'} |",
            ]
            return "\n".join(lines) + "\n"

        if view == "specifications":
            nodes = self._filtered_nodes(scope)
            lines = [header]
            if not nodes:
                lines.append("_No specifications match the selected scope._\n")
                return "\n".join(lines)
            policies = self.graph.effective_policies()
            for node in nodes:
                pol = policies[node.id]
                lines.append(f"## {node.id} — {node.title}")
                lines.append("")
                lines.append(
                    f"- **Kind:** `{node.kind.value}` | **Status:** `{node.status.value}` | "
                    f"**Revision:** `{node.revision}` | **Scope:** `{node.scope or '-'}`"
                )
                lines.append(
                    f"- **Effective Policy:** `{pol.effective.value}` (declared: `{pol.declared.value}`, source: `{pol.source}`)"
                )
                if node.payload:
                    lines.append("")
                    for k, v in node.payload.items():
                        if isinstance(v, list):
                            lines.append(f"**{k.replace('_', ' ').title()}:**")
                            for item in v:
                                lines.append(f"- {item}")
                        else:
                            lines.append(f"**{k.replace('_', ' ').title()}:** {v}")
                lines.append("")
            return "\n".join(lines)

        if view == "architecture":
            arch_kinds = {
                NodeKind.project,
                NodeKind.domain,
                NodeKind.module,
                NodeKind.component,
                NodeKind.decision,
            }
            nodes = [n for n in self._filtered_nodes(scope) if n.kind in arch_kinds]
            lines = [header, "## Components & Decisions", ""]
            for n in nodes:
                lines.append(f"### {n.id} ({n.kind.value}): {n.title}")
                if n.payload.get("intent"):
                    lines.append(f"\n{n.payload['intent']}\n")
                if n.payload.get("rationale"):
                    lines.append(f"\n**Rationale:** {n.payload['rationale']}\n")
            lines.extend(["## Graph", "", "```mermaid", self.render_graph_mermaid(scope=scope), "```", ""])
            return "\n".join(lines)

        if view == "traceability":
            nodes = self._filtered_nodes(scope)
            bindings = self.repo.list_bindings()
            edges = self.repo.list_edges()
            rows: dict[str, list[tuple[str, str]]] = {}
            policies = self.graph.effective_policies()
            for n in nodes:
                pol = policies[n.id]
                b_refs = [f"`{b.qualified_name}` ({b.status.value})" for b in bindings if b.spec_id == n.id]
                f_refs = [
                    e.source
                    for e in edges
                    if e.target == n.id and e.type in (EdgeType.formalizes, EdgeType.verifies)
                ]
                row = (
                    f"| `{n.id}` {n.title} | `{pol.effective.value}` | "
                    f"{', '.join(b_refs) or '-'} | {', '.join(f_refs) or '-'} |"
                )
                rows.setdefault(n.kind.value.replace("_", " ").title(), []).append((n.id, row))
            columns = ("Spec", "Policy", "Code Bindings", "Formal Refs")
            tables = [line for kind, items in rows.items() for line in _table_sections(kind, columns, items)]
            return "\n".join([header, *tables])

        if view == "governance":
            nodes = self._filtered_nodes(scope)
            approvals = self.repo.list_approvals()
            policies = self.graph.effective_policies()
            protected = [
                (
                    n.id,
                    f"| `{n.id}` | {n.title} | `{pol.declared.value}` | `{pol.effective.value}` | `{pol.source}` |",
                )
                for n in nodes
                if (pol := policies[n.id]).effective.value in ("approval_required", "immutable")
            ]
            requests = [
                (a.id, f"| `{a.id}` | `{a.category.value}` | `{a.status.value}` | {a.title} |") for a in approvals
            ]
            return "\n".join(
                [
                    header,
                    *_table_sections(
                        "Protected Entities", ("ID", "Title", "Declared", "Effective", "Source"), protected
                    ),
                    *_table_sections("Approval Requests", ("ID", "Category", "Status", "Title"), requests),
                ]
            )

        if view == "verification":
            run = self.repo.get_run(run_id) if run_id else (runs[0] if runs else None)
            if run is None:
                return header + "_No verification runs recorded yet._\n"
            lines = [
                header,
                f"- **Run ID:** `{run.id}`",
                f"- **Result:** `{'PASSED' if run.ok else 'FAILED'}`",
                f"- **Snapshot:** `{run.snapshot}`",
                f"- **Duration:** `{run.duration_seconds}s`",
                f"- **Lock Updated:** `{run.lock_updated}`",
                "",
                "## Checks",
                "",
                "| Check | Status |",
                "|---|---|",
            ]
            for k, v in run.checks.items():
                lines.append(f"| `{k}` | `{v.value}` |")
            if run.diagnostics:
                lines.extend(["", "## Diagnostics", ""])
                for d in run.diagnostics:
                    lines.append(f"- **[{d.code}] ({d.severity})** {d.reason}: {d.message}")
            return "\n".join(lines) + "\n"

        if view == "workflows":
            wfs = self.repo.list_workflows()
            lines = [header]
            for wf in wfs:
                lines.append(f"## Workflow: {wf.title or wf.id} (`{wf.id}`, rev {wf.revision})")
                lines.append("")
                if wf.description:
                    lines.append(wf.description)
                    lines.append("")
                lines.extend(["```mermaid", self.workflows.render_mermaid(wf), "```", ""])
            return "\n".join(lines)

        if view == "formal":
            nodes = [
                n
                for n in self._filtered_nodes(scope)
                if n.kind in (NodeKind.formal_model, NodeKind.theorem)
            ]
            lines = [header]
            if not nodes:
                lines.append("_No formal models or theorems registered yet._\n")
            for n in nodes:
                lines.append(f"## {n.id} — {n.title} (`{n.kind.value}`)")
                for k, v in n.payload.items():
                    lines.append(f"- **{k}:** {v}")
                lines.append("")
            return "\n".join(lines)

        if view == "agent_suggestions":
            approvals = [
                a
                for a in self.repo.list_approvals()
                if a.category == ApprovalCategory.agent_decision_request
                and a.source.command == "suggest"
            ]
            notifs = [
                n for n in self.repo.list_notifications() if n.kind == "agent_suggestion"
            ]
            lines = [
                header,
                "Firsthand AI-agent DX friction notes and improvement proposals compiled from `.spec/`.",
                "",
                f"## Actionable Proposals in `/approvals` ({len(approvals)})",
                "",
            ]
            if not approvals:
                lines.append("_No actionable improvement proposals recorded yet._")
            for req in approvals:
                lines.append(f"### {req.id} — {req.title} (`{req.status.value}`)")
                lines.append("")
                problem = str(req.action.payload.get("problem", "")).strip()
                proposal = str(req.action.payload.get("proposal", "")).strip()
                if problem:
                    lines.append(f"- **Observed Friction:** {problem}")
                if proposal:
                    lines.append(f"- **Proposal:** {proposal}")
                if req.resolution is not None:
                    lines.append(
                        f"- **Resolution:** `{req.resolution.decision.value}` "
                        f"({req.resolution.selected_option or '-'}) — {req.resolution.note or 'No note'}"
                    )
                lines.append("")
            if notifs:
                lines.extend(["", f"## Advisory Notifications ({len(notifs)})", ""])
                for n in notifs:
                    lines.append(f"- **{n.title}** — {n.message}")
                lines.append("")
            return "\n".join(lines) + "\n"

        if view == "agents":
            wfs = self.repo.list_workflows()
            req_insts = [
                i
                for i in self.repo.list_instructions()
                if i.status == "active" and i.priority == InstructionPriority.required
            ]
            wf_names = ", ".join(f"`{w.id}`" for w in wfs) or "`feature`, `bugfix`"
            lines = [
                f"# {cfg.project_name} — Repository Agent Protocol",
                "",
                "> Generated deterministically from GroundControl IR. "
                "Regenerate via the Frontend (`Docs & Reports -> Generate Docs & AGENTS.md`) or `spec wiki compile`.",
                "",
                cfg.description
                or f"{cfg.project_name} manages specifications, code bindings, Lean 4 formalization, persistent instructions, workflows, LLM Wiki, and verification.",
                "",
                "## Mandatory CLI Startup Sequence",
                "",
                "Before editing code or specifications, run the CLI to load protocol rules, check all coverage dimensions (Code, Spec Grounding, Lean 4), and track work in a Todo Macro-Task:",
                "",
                "1. `spec bootstrap` — Single-call startup brief: rules, snapshot, active Todos, pending approvals, 3-dimension coverage, wiki staleness, and `next_actions`.",
                "2. `spec todo list --state new --state planned` / `spec todo create --title \"<goal>\"` — **REQUIRED before non-trivial edits.** Publish a v2 plan (`spec todo plan publish`) and update progress live (`spec todo plan next`, `spec todo plan task-status`, `spec todo plan subtask`) while following the applicable Agent Workflow blueprint in `/workflows`.",
                "3. `spec coverage --suggest`, `spec tree`, & `spec audit` — Verify 100% Code->Spec coverage (`E501`, including opted-in `.js`/`.css`/`.html` web assets), 100% Spec->Code Grounding (`E502`), 100% Dual Lean 4 Grounding (`E503`), and active Todo traceability (`E504`). With `require_behavior_coverage`, everything that can change what the software does needs a link too: module values, `pyproject.toml` sections, templates and locks (`E501`), and every unknown file needs an answer (`E510`).",
                "4. `spec formal list` & `spec status` — Check Lean 4 formalization alignment and separate proof vs. conformance dimensions. Before writing Lean code, `spec formal neighbors <ID>` returns the code to reuse.",
                "5. `spec wiki query \"<question>\"` returns chapters with their lines, size and gist; `spec wiki read <page>#<chapter>` opens only the one you need. Record knowledge that is missing with `spec wiki write <page> \"<title>\"`: files, line ranges, indexes and log are updated for you.",
                "",
                "## Mandatory Todo-First Execution, Agent Workflows & Open Suggestions",
                "",
                f"- **Always track work in Todos (Macro-Task -> Plan Tasks -> Subtasks):** Do NOT create legacy `TSK-###` workflow tasks for new requests. Declare a valid `workflow_id` ({wf_names}) and impacted `spec_ids` on every plan task at planning time, mark active tasks `in_progress` to satisfy `E504 UNTRACKED_CODE_OR_SPEC_CHANGE` when `require_todo_traceability` is enabled, use `blocked` (`--approval APR-###`) when waiting on HITL approval and `cancelled` for superseded tasks, and ensure `spec run` passes on the current snapshot before completing a Todo plan.",
                "- **Suggestions are ALWAYS open (`spec suggest`):** Whenever you hit ANY friction, bug, missing flag, awkward UX, or workflow limitation while using this repository, immediately log it via `spec suggest --title \"...\" --problem \"...\" --proposal \"...\" --request-approval` so the user receives an actionable proposal in `/approvals`.",
                "- **Audit reminders only suggest (`spec reminder`):** When `spec bootstrap` lists `due_audits`, tell the user and wait for their request. Given an `AUD-####` ID, read it with `spec reminder show`, track the audit in a Todo with its workflows, finish with a passing `spec run`, then restart the timer with `spec reminder reset`.",
                "- **Compare specifications before you write (`spec node neighbors`, `spec node review`):** Read the full text of the close ones. The same subject with different behavior is a conflict for the user, and a near copy is an update of the existing specification.",
                "- **Respect HITL approval gates:** Never bypass approval gates on protected (`approval_required` / `immutable`) specifications; submit structured proposals (`spec node update`) with clear rationale and await user decision in `/approvals` (`spec dashboard`).",
                "- **Verification & Docs:** Use `spec inspect` for fast static diagnostics during development, ALWAYS finish with `spec run` (application tests + bindings + Lean 4 + conformance), and regenerate docs & this file via `spec wiki compile` followed by `spec wiki lint`. With several Todos open, run these full checks once for all the ready ones: one passing `spec run` completes every Todo whose tasks are done (`groundcontrol-todos` skill).",
                "",
            ]
            lines.extend(self.skills_section())
            if req_insts:
                lines.extend(["## Mandatory Repository Instructions", ""])
                for inst in req_insts:
                    lines.append(f"- **`{inst.id}` ({inst.category}):** {inst.instruction}")
                lines.append("")
            return "\n".join(lines)

        return header + f"_Unknown report view `{view}`._\n"

    def skills_section(self) -> list[str]:
        """List the installed skills as they appear in AGENTS.md."""
        lines = [
            "## Agent Skills",
            "",
            "Specialized GroundControl skills live under `.agents/skills/` (and optionally `.claude/skills/`). "
            "Load only the skill relevant to your current phase via progressive disclosure, or run `spec skills list` / `spec skills sync`:",
            "",
        ]
        installed_skills = self.skills.discover_installed_skills(target=SkillTarget.all)
        if installed_skills:
            lines.extend(["| Skill | Location | When to Use |", "|---|---|---|"])
            for sk in installed_skills:
                desc = str(sk["description"] or "Workspace agent skill").replace("|", "\\|")
                lines.append(f"| `{sk['name']}` | `{sk['path']}` | {desc} |")
        else:
            lines.append(
                "_No workspace skills installed yet. Run `groundcontrol init` or `spec skills sync` to materialize the bundled GroundControl core skills into `.agents/skills/`._"
            )
        return [*lines, ""]

    def render_graph_mermaid(self, *, scope: str | None = None) -> str:
        nodes = self._filtered_nodes(scope)
        node_ids = {n.id for n in nodes}
        edges = [
            e
            for e in self.repo.list_edges()
            if e.source in node_ids and e.target in node_ids
        ]
        lines = ["flowchart TD"]
        for n in nodes:
            safe_title = f"{n.id}: {n.title}".replace('"', "'")
            lines.append(f'    {n.id}["{safe_title}"]')
        for e in edges:
            lines.append(f'    {e.source} -->|"{e.type.value}"| {e.target}')
        return "\n".join(lines)

    def render_graph_dot(self, *, scope: str | None = None) -> str:
        nodes = self._filtered_nodes(scope)
        node_ids = {n.id for n in nodes}
        edges = [
            e
            for e in self.repo.list_edges()
            if e.source in node_ids and e.target in node_ids
        ]
        lines = ["digraph GroundControl {"]
        for n in nodes:
            safe = f"{n.id}\\n{n.title}".replace('"', '\\"')
            lines.append(f'  "{n.id}" [label="{safe}"];')
        for e in edges:
            lines.append(f'  "{e.source}" -> "{e.target}" [label="{e.type.value}"];')
        lines.append("}")
        return "\n".join(lines)

    def _markdown_to_safe_html(self, md: str) -> str:
        """Render escaped, script-safe standalone HTML from the dedicated template file."""
        template = Template(_REPORT_TEMPLATE_PATH.read_text(encoding="utf-8"))
        return template.substitute(title="GroundControl Report", body=html.escape(md))
