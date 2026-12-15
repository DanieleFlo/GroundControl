"""Rebuildable SQLite + FTS5 index derived from `.spec/` authoritative records and LLM Wiki summaries."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

from groundcontrol.ir.models import (
    InstructionRecord,
    SpecNode,
    TaskRecord,
    WorkflowDefinition,
)

_WORD_RE = re.compile(r"[a-zA-Z0-9_]+")
_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "could",
        "did", "do", "does", "for", "from", "had", "has", "have", "how", "if",
        "in", "into", "is", "it", "its", "may", "not", "of", "on", "or", "our",
        "should", "so", "such", "than", "that", "the", "their", "them", "then",
        "there", "these", "they", "this", "to", "was", "we", "were", "what",
        "when", "where", "which", "who", "why", "will", "with", "would",
    }
)


def _extract_query_terms(query: str) -> list[str]:
    """Tokenize a natural-language query into deduplicated content terms (stopword & punctuation safe)."""
    raw = [w.lower() for w in _WORD_RE.findall(query)]
    content = [w for w in raw if len(w) >= 2 and w not in _STOPWORDS]
    chosen = content if content else [w for w in raw if w]
    seen: set[str] = set()
    result: list[str] = []
    for term in chosen:
        if term not in seen:
            seen.add(term)
            result.append(term)
    return result


def _extract_payload_text(value: Any) -> str:
    """Flatten structured SpecNode payload values into clean prose without JSON key/brace noise."""
    if isinstance(value, dict):
        return " ".join(_extract_payload_text(v) for v in value.values() if v is not None)
    if isinstance(value, list):
        return " ".join(_extract_payload_text(v) for v in value if v is not None)
    return str(value)


class SearchIndex:
    """Local derived SQLite/FTS5 index with Porter stemming, weighted BM25, and compact agent snippets."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            with conn:
                yield conn

    def _init_schema(self) -> None:
        with self._session() as conn:
            pk_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(entities)").fetchall()
                if row["pk"] > 0
            }
            fts_row = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='entities_fts'"
            ).fetchone()
            fts_sql = str(fts_row["sql"]) if fts_row else ""
            if (pk_cols and pk_cols != {"entity_type", "id"}) or (
                fts_sql and "porter unicode61" not in fts_sql.lower()
            ):
                conn.executescript("DROP TABLE IF EXISTS entities; DROP TABLE IF EXISTS entities_fts;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS entities (
                    id TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    status TEXT NOT NULL,
                    policy TEXT NOT NULL,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    PRIMARY KEY (entity_type, id)
                );
                CREATE INDEX IF NOT EXISTS idx_entities_id_nocase
                    ON entities(id COLLATE NOCASE);
                CREATE VIRTUAL TABLE IF NOT EXISTS entities_fts USING fts5(
                    id UNINDEXED,
                    entity_type UNINDEXED,
                    kind,
                    scope,
                    title,
                    body,
                    tokenize='porter unicode61'
                );
                """
            )

    @staticmethod
    def _format_hit(
        row: sqlite3.Row,
        *,
        engine: str,
        score: float,
        fts_snippet: str | None = None,
    ) -> dict[str, Any]:
        item = dict(row)
        item.pop("rank", None)
        item.pop("fts_snippet", None)
        body = str(item.pop("body", ""))
        snippet = (fts_snippet or "").strip() or (body[:200].strip() if body else "")
        item["snippet"] = snippet[:220]
        item["match_engine"] = engine
        item["score"] = round(score, 4)
        return item

    @staticmethod
    def _matches_filters(
        item: dict[str, Any],
        *,
        kind: str | None,
        scope: str | None,
        status: str | None,
        policy: str | None,
        entity_type: str | None,
    ) -> bool:
        if kind and item["kind"] != kind:
            return False
        if scope and scope.lower() not in item["scope"].lower():
            return False
        if status and item["status"] != status:
            return False
        if policy and item["policy"] != policy:
            return False
        return not (entity_type and item["entity_type"] != entity_type)

    @staticmethod
    def _append_sql_filters(
        sql: str,
        params: list[Any],
        *,
        prefix: str = "",
        kind: str | None,
        scope: str | None,
        status: str | None,
        policy: str | None,
        entity_type: str | None,
    ) -> str:
        if kind:
            sql += f" AND {prefix}kind = ?"
            params.append(kind)
        if scope:
            sql += f" AND LOWER({prefix}scope) LIKE LOWER(?)"
            params.append(f"%{scope}%")
        if status:
            sql += f" AND {prefix}status = ?"
            params.append(status)
        if policy:
            sql += f" AND {prefix}policy = ?"
            params.append(policy)
        if entity_type:
            sql += f" AND {prefix}entity_type = ?"
            params.append(entity_type)
        return sql

    def rebuild(
        self,
        nodes: list[SpecNode],
        instructions: list[InstructionRecord],
        workflows: list[WorkflowDefinition],
        tasks: list[TaskRecord],
        documents: list[dict[str, str]] | None = None,
    ) -> int:
        """Rebuild the derived index completely from authoritative objects and wiki documents."""
        rows: list[tuple[str, str, str, str, str, str, str, str, int]] = []
        for node in nodes:
            body = _extract_payload_text(node.payload).strip()
            rows.append(
                (
                    node.id,
                    "node",
                    node.kind.value,
                    node.scope,
                    node.status.value,
                    node.policy.mode.value,
                    node.title,
                    body,
                    node.revision,
                )
            )
        for inst in instructions:
            scope_str = json.dumps(inst.scope, ensure_ascii=False)
            body = f"{inst.instruction} {inst.reason} {' '.join(inst.stages)}"
            rows.append(
                (
                    inst.id,
                    "instruction",
                    inst.category,
                    scope_str,
                    inst.status.value,
                    inst.policy.value,
                    inst.instruction[:120],
                    body,
                    inst.revision,
                )
            )
        for wf in workflows:
            body = f"{wf.description} {' '.join(wf.stages.keys())}"
            rows.append(
                (
                    wf.id,
                    "workflow",
                    "workflow",
                    wf.id,
                    "active",
                    wf.policy.value,
                    wf.title or wf.id,
                    body,
                    wf.revision,
                )
            )
        for task in tasks:
            body = f"{task.goal} {task.workflow_id} {task.stage} {' '.join(task.affected_specs)}"
            rows.append(
                (
                    task.id,
                    "task",
                    "task",
                    task.workflow_id,
                    task.state,
                    "mutable",
                    task.goal,
                    body,
                    task.checkpoint,
                )
            )
        for doc in documents or []:
            rows.append(
                (
                    doc["id"],
                    "document",
                    doc.get("kind", "wiki"),
                    doc.get("scope", "docs"),
                    "active",
                    "mutable",
                    doc.get("title", doc["id"]),
                    doc.get("body", ""),
                    1,
                )
            )

        self._init_schema()
        with self._session() as conn:
            conn.execute("DELETE FROM entities")
            conn.execute("DELETE FROM entities_fts")
            conn.executemany(
                """
                INSERT INTO entities
                (id, entity_type, kind, scope, status, policy, title, body, revision)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.executemany(
                """
                INSERT INTO entities_fts (id, entity_type, kind, scope, title, body)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [(r[0], r[1], r[2], r[3], r[6], r[7]) for r in rows],
            )
        return len(rows)

    def _run_fts_query(
        self,
        conn: sqlite3.Connection,
        fts_expr: str,
        *,
        kind: str | None,
        scope: str | None,
        status: str | None,
        policy: str | None,
        entity_type: str | None,
        limit: int,
    ) -> list[sqlite3.Row]:
        params: list[Any] = [fts_expr]
        sql = self._append_sql_filters(
            """
            SELECT e.*,
                   bm25(entities_fts, 0.0, 0.0, 1.0, 2.0, 3.0, 1.0) AS rank,
                   snippet(entities_fts, 5, '', '', '...', 22) AS fts_snippet
            FROM entities_fts
            JOIN entities e
              ON e.id = entities_fts.id AND e.entity_type = entities_fts.entity_type
            WHERE entities_fts MATCH ?
            """,
            params,
            prefix="e.",
            kind=kind,
            scope=scope,
            status=status,
            policy=policy,
            entity_type=entity_type,
        )
        sql += " ORDER BY rank LIMIT ?"
        params.append(limit)
        return conn.execute(sql, params).fetchall()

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
        """Execute exact, tiered Porter-BM25 FTS5, or structured filter query against the index."""
        cleaned = query.strip()
        with self._session() as conn:
            if not cleaned:
                params: list[Any] = []
                sql = self._append_sql_filters(
                    "SELECT * FROM entities WHERE 1=1",
                    params,
                    kind=kind,
                    scope=scope,
                    status=status,
                    policy=policy,
                    entity_type=entity_type,
                )
                sql += " ORDER BY id LIMIT ?"
                params.append(limit)
                return [
                    self._format_hit(row, engine="structured", score=1.0)
                    for row in conn.execute(sql, params).fetchall()
                ]

            exact_rows = conn.execute(
                "SELECT * FROM entities WHERE id = ? COLLATE NOCASE", (cleaned,)
            ).fetchall()
            seen_keys = {(row["entity_type"], row["id"]) for row in exact_rows}
            results = [
                self._format_hit(row, engine="exact", score=100.0) for row in exact_rows
            ]

            terms = _extract_query_terms(cleaned)
            if terms:
                fts_expr = (
                    f'"{terms[0]}"*'
                    if len(terms) == 1
                    else " OR ".join(f'"{t}"' for t in terms)
                )
                try:
                    for row in self._run_fts_query(
                        conn,
                        fts_expr,
                        kind=kind,
                        scope=scope,
                        status=status,
                        policy=policy,
                        entity_type=entity_type,
                        limit=limit,
                    ):
                        key = (row["entity_type"], row["id"])
                        if key not in seen_keys:
                            seen_keys.add(key)
                            results.append(
                                self._format_hit(
                                    row,
                                    engine="fts5",
                                    score=-float(row["rank"]),
                                    fts_snippet=row["fts_snippet"],
                                )
                            )
                except sqlite3.OperationalError:
                    like = f"%{cleaned}%"
                    for row in conn.execute(
                        """
                        SELECT * FROM entities
                        WHERE title LIKE ? OR body LIKE ? OR id LIKE ? OR scope LIKE ?
                        LIMIT ?
                        """,
                        (like, like, like, like, limit),
                    ).fetchall():
                        key = (row["entity_type"], row["id"])
                        if key not in seen_keys:
                            seen_keys.add(key)
                            results.append(
                                self._format_hit(row, engine="substring", score=1.0)
                            )

            return [
                item
                for item in results
                if self._matches_filters(
                    item,
                    kind=kind,
                    scope=scope,
                    status=status,
                    policy=policy,
                    entity_type=entity_type,
                )
            ][:limit]
