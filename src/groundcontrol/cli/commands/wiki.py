"""CLI subcommands for Karpathy LLM Wiki operations (`compile`, `ingest`, `query`, `lint`, `index`, `log`)."""

from __future__ import annotations

from pathlib import Path

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command, get_runtime

wiki_app = typer.Typer(
    help="Compile, ingest, query, and lint the hierarchical LLM Wiki documentation (`docs/`)."
)


@wiki_app.command("compile")
def wiki_compile(
    ctx: typer.Context,
    no_agents_md: bool = typer.Option(
        False, "--no-agents-md", help="Skip regenerating root `AGENTS.md`."
    ),
) -> None:
    """Compile IR knowledge into `docs/wiki/`, rebuild `docs/index.md`, generate `AGENTS.md`, and refresh search index."""
    try:
        data = get_runtime(ctx).engine().generate_docs(
            include_agents_md=False if no_agents_md else None
        )
    except OSError as exc:
        fail_command(ctx, "wiki.compile", str(exc), code=1, error_code="WIKI_WRITE_FAILED")
    emit_ok(ctx, "wiki.compile", data)


@wiki_app.command("ingest")
def wiki_ingest(
    ctx: typer.Context,
    source: Path = typer.Argument(..., help="Path to raw document to ingest immutably into `docs/raw/`."),
    title: str = typer.Option("", "--title", help="Human-readable title for the ingested source."),
    summary: str = typer.Option("", "--summary", help="Concise summary for `docs/wiki/summaries/`."),
    related: list[str] = typer.Option([], "--related", help="Related specification IDs to cross-link."),
) -> None:
    """Ingest a raw document into immutable `docs/raw/`, create its summary, and update index & log."""
    try:
        data = get_runtime(ctx).engine().wiki.ingest_raw(
            source, title=title, summary=summary, related_ids=related
        )
    except ValueError as exc:
        fail_command(ctx, "wiki.ingest", str(exc), code=1, error_code="INGEST_ERROR")
    emit_ok(ctx, "wiki.ingest", data)


@wiki_app.command("query")
def wiki_query(
    ctx: typer.Context,
    question: str = typer.Argument(..., help="Question or topic to query against index and wiki."),
    mode: str = typer.Option("hybrid", "--mode", help="Search mode: hybrid|semantic|lexical."),
    log_query: bool = typer.Option(False, "--log", help="Append this query to `docs/log.md`."),
    limit: int = typer.Option(10, "--limit", "-k", help="Maximum results."),
    hops: int = typer.Option(0, "--hops", help="Optional Knowledge Graph expansion hops (0-2)."),
) -> None:
    """Query the LLM Wiki starting from `docs/index.md` combined with hybrid search and optional graph hops."""
    data = get_runtime(ctx).engine().query_wiki(
        question, mode=mode, log_query=log_query, limit=limit, hops=max(0, min(2, hops))
    )
    emit_ok(ctx, "wiki.query", data)


@wiki_app.command("read")
def wiki_read(
    ctx: typer.Context,
    target: str = typer.Argument(..., help="Wiki relative path (e.g. `index.md`) or IR node ID (e.g. `S001`)."),
    level: str = typer.Option("full", "--level", help="Progressive disclosure level: summary|outline|full."),
    max_tokens: int = typer.Option(2000, "--max-tokens", help="Estimated token budget cap."),
) -> None:
    """Read a wiki page with progressive disclosure (`summary`, `outline`, or `full`) within a token budget."""
    try:
        res = get_runtime(ctx).engine().wiki.read_page_progressive(
            target, level=level, max_tokens=max_tokens
        )
    except ValueError as exc:
        fail_command(ctx, "wiki.read", str(exc))
    if not res.get("ok"):
        fail_command(ctx, "wiki.read", str(res.get("error", "Page not found.")), code=1, error_code="NOT_FOUND")
    emit_ok(ctx, "wiki.read", res)


@wiki_app.command("lint")
def wiki_lint(ctx: typer.Context) -> None:
    """Health-check the LLM Wiki for broken links, unindexed pages, missing summaries, staleness, and contradictions."""
    report = get_runtime(ctx).engine().wiki.lint_wiki()
    emit_ok(ctx, "wiki.lint", report, ok=report["ok"])
    if not report["ok"]:
        raise typer.Exit(code=1)


@wiki_app.command("index")
def wiki_index(ctx: typer.Context) -> None:
    """Return all LLM Wiki pages grouped by Karpathy layer/category."""
    emit_ok(ctx, "wiki.index", get_runtime(ctx).engine().wiki.list_pages())


@wiki_app.command("log")
def wiki_log(
    ctx: typer.Context,
    limit: int = typer.Option(30, "--limit", help="Maximum chronological entries to return."),
) -> None:
    """Return parsed chronological entries from `docs/log.md`."""
    entries = get_runtime(ctx).engine().wiki.read_log(limit=limit)
    emit_ok(ctx, "wiki.log", {"count": len(entries), "items": entries})
