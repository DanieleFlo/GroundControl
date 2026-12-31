"""CLI subcommands for Karpathy LLM Wiki operations (compile, ingest, chapters, query, read, lint, index and log)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command, get_runtime, read_text_input
from groundcontrol.services.wiki_chapters import ChapterService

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


@wiki_app.command("write")
def wiki_write(
    ctx: typer.Context,
    page: str = typer.Argument(..., help="Guide name. A new name creates the guide."),
    title: str = typer.Argument(..., help="Chapter title. An existing title replaces that chapter."),
    file: Path | None = typer.Option(None, "--file", help="Chapter text in Markdown (or stdin)."),
    subtitle: str = typer.Option("", "--subtitle", help="Optional line that explains the chapter in the index."),
    about: list[str] = typer.Option([], "--about", help="Specification the text depends on. Repeatable."),
    after: str | None = typer.Option(None, "--after", help="Chapter ID to place this one after ('' for first)."),
    page_summary: str | None = typer.Option(None, "--page-summary", help="One line about the whole guide."),
) -> None:
    """Write one chapter of a guide. Files, line ranges, indexes and log are updated for you."""
    _change_chapter(
        ctx,
        lambda chapters: chapters.write(
            page,
            title,
            read_text_input(file),
            subtitle=subtitle,
            about=about,
            after=after,
            page_summary=page_summary,
        ),
    )


@wiki_app.command("move")
def wiki_move(
    ctx: typer.Context,
    page: str = typer.Argument(..., help="Guide name."),
    chapter: str = typer.Argument(..., help="Chapter ID."),
    after: str = typer.Option(..., "--after", help="Chapter ID to place it after ('' for first)."),
) -> None:
    """Change the position of a chapter."""
    _change_chapter(ctx, lambda chapters: chapters.move(page, chapter, after=after))


@wiki_app.command("remove")
def wiki_remove(
    ctx: typer.Context,
    page: str = typer.Argument(..., help="Guide name."),
    chapter: str = typer.Argument(..., help="Chapter ID."),
) -> None:
    """Remove a chapter. The last one removes the guide."""
    _change_chapter(ctx, lambda chapters: chapters.remove(page, chapter))


def _change_chapter(ctx: typer.Context, change: Callable[[ChapterService], dict[str, Any]]) -> None:
    command = f"wiki.{ctx.info_name}"
    try:
        data = change(get_runtime(ctx).engine().chapters)
    except ValueError as exc:
        fail_command(ctx, command, str(exc), error_code="VALIDATION_ERROR")
    except OSError as exc:
        fail_command(ctx, command, str(exc), code=1, error_code="WIKI_WRITE_FAILED")
    emit_ok(ctx, command, data)


@wiki_app.command("query")
def wiki_query(
    ctx: typer.Context,
    question: str = typer.Argument(..., help="Question or topic to find in the wiki."),
    mode: str = typer.Option("hybrid", "--mode", help="Search mode: hybrid|semantic|lexical."),
    limit: int = typer.Option(5, "--limit", "-k", help="Maximum chapters (1-5)."),
    hops: int = typer.Option(0, "--hops", help="Optional Knowledge Graph expansion hops (0-2)."),
) -> None:
    """Find the chapters that answer a question, with their lines, size and gist."""
    try:
        data = get_runtime(ctx).engine().wiki_queries.query(
            question, mode=mode, limit=limit, hops=max(0, min(2, hops))
        )
    except ValueError as exc:
        fail_command(ctx, "wiki.query", str(exc))
    emit_ok(ctx, "wiki.query", data)


@wiki_app.command("read")
def wiki_read(
    ctx: typer.Context,
    target: str = typer.Argument(
        ..., help="Page path, IR node ID or guide name. Add `#<chapter>` to read one chapter."
    ),
    level: str = typer.Option("full", "--level", help="Progressive disclosure level: summary|outline|full."),
    max_tokens: int = typer.Option(
        2000, "--max-tokens", help="Token budget. A longer page returns its chapter list."
    ),
    lines: str | None = typer.Option(None, "--lines", help="Read only these lines, e.g. 16-28."),
) -> None:
    """Read a wiki page, one chapter or a line range."""
    try:
        res = get_runtime(ctx).engine().wiki.read_page_progressive(
            target, level=level, max_tokens=max_tokens, lines=lines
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
