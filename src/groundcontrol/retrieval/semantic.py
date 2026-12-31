"""Semantic RAG indexing and hybrid search, with local or Google Gemini embeddings (S009)."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from array import array
from collections.abc import Iterator, Sequence
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

from groundcontrol.config.project import embedding as defaults
from groundcontrol.ir.models import EmbeddingConfig, utc_now
from groundcontrol.retrieval.local.provider import LocalEmbeddingProvider
from groundcontrol.retrieval.provider import (
    EmbeddingProvider,
    EmbeddingTask,
    cosine_similarities,
    l2_normalize,
)
from groundcontrol.retrieval.text_vectors import IN_BACKGROUND, TextVectors
from groundcontrol.storage.repository import SpecRepository


def chunk_text(text: str, *, chunk_size: int = 1200, overlap: int = 200) -> list[str]:
    """Split long documentation text into overlapping paragraph-aware chunks."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    length = len(cleaned)
    step_back = min(overlap, max(0, chunk_size // 3))

    while start < length:
        end = min(length, start + chunk_size)
        if end < length:
            # Prefer breaking on paragraph or newline boundary
            para_break = cleaned.rfind("\n\n", start + chunk_size // 2, end)
            line_break = cleaned.rfind("\n", start + chunk_size // 2, end)
            if para_break != -1:
                end = para_break
            elif line_break != -1:
                end = line_break
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= length:
            break
        start = max(end - step_back, start + 1)
    return chunks


_INDEX_BATCH = 64
_EMPTY_INDEX = "Vector index is empty. Run `spec index rebuild --semantic` first."


class GoogleEmbeddingProvider(EmbeddingProvider):
    """Embedding backend using the unified `google-genai` SDK and Gemini Embedding 2."""

    def __init__(self, config: EmbeddingConfig) -> None:
        self.config = config
        self._client: Any = None

    @property
    def model_name(self) -> str:
        return self.config.model

    @property
    def dimensions(self) -> int:
        return self.config.output_dimensionality

    def _api_key(self) -> str | None:
        return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

    def is_available(self) -> tuple[bool, str]:
        if not self.config.enabled:
            return False, "Semantic embeddings are disabled in `.spec/config.json`."
        try:
            import google.genai  # noqa: F401
        except ImportError:
            return (
                False,
                "Optional dependency `google-genai` is not installed (install `groundcontrol[rag]`).",
            )
        if not self._api_key():
            return False, "Set `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) to enable Google Gemini Embedding 2."
        return True, "Ready"

    def _get_client(self) -> Any:
        if self._client is None:
            from google import genai

            api_key = self._api_key()
            self._client = genai.Client(api_key=api_key) if api_key else genai.Client()
        return self._client

    def embed_texts(
        self, texts: Sequence[str], task: EmbeddingTask = EmbeddingTask.document
    ) -> list[list[float]]:
        """Embed a batch of texts using `client.models.embed_content` with MRL dimensionality."""
        if not texts:
            return []
        from google.genai import types

        client = self._get_client()
        vectors: list[list[float]] = []
        batch_size = 32
        cfg = types.EmbedContentConfig(output_dimensionality=self.config.output_dimensionality)

        for idx in range(0, len(texts), batch_size):
            batch = list(texts[idx : idx + batch_size])
            response = client.models.embed_content(
                model=self.config.model,
                contents=batch,
                config=cfg,
            )
            for emb in response.embeddings:
                vectors.append(l2_normalize(emb.values))
        return vectors


class VectorStore:
    """Derived local SQLite vector store (`.spec/cache/vectors.db`) using packed float32 blobs."""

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
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS vector_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    entity_id TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    policy TEXT NOT NULL,
                    title TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    model TEXT NOT NULL,
                    dimensions INTEGER NOT NULL,
                    vector_blob BLOB NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS indexed_state (state TEXT NOT NULL);
                """
            )

    @staticmethod
    def _pack(vector: Sequence[float]) -> bytes:
        return array("f", vector).tobytes()

    def indexed_state(self) -> str:
        """Return the state of the sources that the vectors describe."""
        with self._session() as conn:
            row = conn.execute("SELECT state FROM indexed_state").fetchone()
        return row["state"] if row else ""

    def mark_indexed(self, state: str) -> None:
        with self._session() as conn:
            conn.execute("DELETE FROM indexed_state")
            conn.execute("INSERT INTO indexed_state VALUES (?)", (state,))

    def existing_hashes(self, *, model: str, dimensions: int) -> dict[str, str]:
        with self._session() as conn:
            rows = conn.execute(
                "SELECT chunk_id, content_hash FROM vector_chunks WHERE model = ? AND dimensions = ?",
                (model, dimensions),
            ).fetchall()
        return {row["chunk_id"]: row["content_hash"] for row in rows}

    def upsert_chunks(self, records: Sequence[dict[str, Any]]) -> None:
        if not records:
            return
        with self._session() as conn:
            conn.executemany(
                """
                INSERT INTO vector_chunks (
                    chunk_id, entity_id, entity_type, kind, scope, policy, title,
                    source_path, content, content_hash, model, dimensions, vector_blob, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(chunk_id) DO UPDATE SET
                    entity_id=excluded.entity_id,
                    entity_type=excluded.entity_type,
                    kind=excluded.kind,
                    scope=excluded.scope,
                    policy=excluded.policy,
                    title=excluded.title,
                    source_path=excluded.source_path,
                    content=excluded.content,
                    content_hash=excluded.content_hash,
                    model=excluded.model,
                    dimensions=excluded.dimensions,
                    vector_blob=excluded.vector_blob,
                    updated_at=excluded.updated_at
                """,
                [
                    (
                        r["chunk_id"],
                        r["entity_id"],
                        r["entity_type"],
                        r["kind"],
                        r["scope"],
                        r["policy"],
                        r["title"],
                        r["source_path"],
                        r["content"],
                        r["content_hash"],
                        r["model"],
                        r["dimensions"],
                        self._pack(r["vector"]),
                        utc_now(),
                    )
                    for r in records
                ],
            )

    def update_details(self, records: Sequence[dict[str, Any]]) -> None:
        """Store what filters and lists use of the texts that did not change. Their vectors stay."""
        with self._session() as conn:
            conn.executemany(
                "UPDATE vector_chunks SET kind = :kind, scope = :scope, policy = :policy, title = :title "
                "WHERE chunk_id = :chunk_id AND (kind, scope, policy, title) <> (:kind, :scope, :policy, :title)",
                records,
            )

    def prune_missing(self, valid_chunk_ids: set[str]) -> int:
        with self._session() as conn:
            rows = conn.execute("SELECT chunk_id FROM vector_chunks").fetchall()
            stale = [r["chunk_id"] for r in rows if r["chunk_id"] not in valid_chunk_ids]
            if stale:
                conn.executemany("DELETE FROM vector_chunks WHERE chunk_id = ?", [(c,) for c in stale])
        return len(stale)

    def query(
        self,
        query_vector: Sequence[float],
        *,
        model: str,
        dimensions: int,
        kind: str | None = None,
        scope: str | None = None,
        policy: str | None = None,
        entity_type: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM vector_chunks WHERE model = ? AND dimensions = ?"
        params: list[Any] = [model, dimensions]
        if kind:
            sql += " AND kind = ?"
            params.append(kind)
        if scope:
            sql += " AND LOWER(scope) LIKE LOWER(?)"
            params.append(f"%{scope}%")
        if policy:
            sql += " AND policy = ?"
            params.append(policy)
        if entity_type:
            sql += " AND entity_type = ?"
            params.append(entity_type)

        with self._session() as conn:
            rows = conn.execute(sql, params).fetchall()
        found = cosine_similarities(query_vector, [row["vector_blob"] for row in rows])
        scored = [(round(score, 4), row) for score, row in zip(found, rows, strict=True)]
        scored.sort(key=lambda item: item[0], reverse=True)
        best: dict[str, tuple[float, sqlite3.Row]] = {}
        for score, row in scored:
            best.setdefault(row["entity_id"], (score, row))  # A long text counts once, with its best part.
        return [
            {
                "id": row["entity_id"],
                "chunk_id": row["chunk_id"],
                "entity_type": row["entity_type"],
                "kind": row["kind"],
                "scope": row["scope"],
                "policy": row["policy"],
                "status": "active",
                "title": row["title"],
                "source_path": row["source_path"],
                "snippet": row["content"][:320],
                "match_engine": f"semantic:{model}",
                "score": score,
            }
            for score, row in list(best.values())[:limit]
        ]

    def stats(self) -> dict[str, Any]:
        with self._session() as conn:
            total = conn.execute("SELECT COUNT(*) AS c FROM vector_chunks").fetchone()["c"]
            models = conn.execute(
                "SELECT model, dimensions, COUNT(*) AS count FROM vector_chunks GROUP BY model, dimensions"
            ).fetchall()
        return {
            "total_chunks": int(total),
            "indexes": [dict(r) for r in models],
        }


class RAGService:
    """Coordinates incremental embedding of documents and hybrid RRF search."""

    def __init__(
        self,
        repo: SpecRepository,
        provider: EmbeddingProvider | None = None,
        *,
        wait_for_model: bool = True,
    ) -> None:
        self.repo = repo
        self._wait_for_model = wait_for_model
        self._provider = provider
        self._store: VectorStore | None = None

    @property
    def store(self) -> VectorStore:
        if self._store is None:
            self._store = VectorStore(self.repo.vector_db_path())
        return self._store

    @property
    def provider(self) -> EmbeddingProvider:
        if self._provider is None:
            cfg = self.repo.load_config().embedding
            if cfg.provider == defaults.GEMINI_PROVIDER:
                self._provider = GoogleEmbeddingProvider(cfg)
            else:
                self._provider = LocalEmbeddingProvider(cfg, wait=self._wait_for_model)
        return self._provider

    @property
    def model_name(self) -> str:
        return self.provider.model_name

    def text_vectors(self, path: Path, *, alike: bool = False) -> TextVectors:
        """Return the vectors of a list of texts that has its own file."""
        return TextVectors(path, self.provider, self.repo.project_root, alike=alike)

    def start(self) -> None:
        """Prepare the search by meaning in the background, unless everything is up to date."""
        if self.provider.is_available()[0] and self._source_state() == self.store.indexed_state():
            return
        self.provider.start(self.repo.project_root)

    def _source_state(self) -> str:
        """Identify the indexed texts and the way they are embedded."""
        cfg = self.repo.load_config().embedding
        return f"{cfg.model_dump_json()}:{self.repo.search_sources_state()}"

    def status(self) -> dict[str, Any]:
        cfg = self.repo.load_config().embedding
        avail, reason = self.provider.is_available()
        stats = (
            self.store.stats()
            if self.repo.has_vector_index()
            else {"total_chunks": 0, "indexes": []}
        )
        return {
            "provider": cfg.provider,
            "private": self.provider.private,
            "model": self.provider.model_name,
            "dimensions": self.provider.dimensions,
            "enabled": cfg.enabled,
            "available": avail,
            "availability_reason": reason,
            "indexed_chunks": stats["total_chunks"],
            "indexes": stats["indexes"],
        }

    def collect_documents(self) -> list[dict[str, Any]]:
        """Collect all indexable IR records and repository Markdown documentation chunks."""
        cfg = self.repo.load_config().embedding
        docs: list[dict[str, Any]] = []

        for node in self.repo.list_nodes():
            body = f"{node.id} ({node.kind.value}): {node.title}\nScope: {node.scope}\n{json.dumps(node.payload, ensure_ascii=False)}"
            for idx, piece in enumerate(
                chunk_text(body, chunk_size=cfg.chunk_size, overlap=cfg.chunk_overlap)
            ):
                docs.append(
                    {
                        "chunk_id": f"node:{node.id}:{idx}",
                        "entity_id": node.id,
                        "entity_type": "node",
                        "kind": node.kind.value,
                        "scope": node.scope,
                        "policy": node.policy.mode.value,
                        "title": node.title,
                        "source_path": f".spec/nodes/{node.id}.json",
                        "content": piece,
                    }
                )

        for inst in self.repo.list_instructions():
            body = f"Instruction {inst.id} [{inst.category}/{inst.priority.value}]: {inst.instruction}\nReason: {inst.reason}"
            docs.append(
                {
                    "chunk_id": f"instruction:{inst.id}:0",
                    "entity_id": inst.id,
                    "entity_type": "instruction",
                    "kind": inst.category,
                    "scope": json.dumps(inst.scope, ensure_ascii=False),
                    "policy": inst.policy.value,
                    "title": inst.instruction[:120],
                    "source_path": f".spec/instructions/{inst.id}.json",
                    "content": body,
                }
            )

        for wf in self.repo.list_workflows():
            stage_lines = [
                f"{sid}: {stg.title} - {'; '.join(stg.instructions)}"
                for sid, stg in wf.stages.items()
            ]
            body = f"Workflow {wf.id} ({wf.title}): {wf.description}\n" + "\n".join(stage_lines)
            docs.append(
                {
                    "chunk_id": f"workflow:{wf.id}:0",
                    "entity_id": wf.id,
                    "entity_type": "workflow",
                    "kind": "workflow",
                    "scope": wf.id,
                    "policy": wf.policy.value,
                    "title": wf.title or wf.id,
                    "source_path": f".spec/workflows/{wf.id}.json",
                    "content": body,
                }
            )

        # Index repository Markdown documentation (docs/**/*.md, README.md, root *.md)
        if cfg.index_markdown_docs:
            for resolved in self.repo.list_markdown_docs():
                rel = self.repo.relative_posix(resolved)
                raw_text = resolved.read_text(encoding="utf-8", errors="replace")
                title = rel
                for line in raw_text.splitlines():
                    if line.startswith("# "):
                        title = line[2:].strip()
                        break
                for idx, piece in enumerate(
                    chunk_text(raw_text, chunk_size=cfg.chunk_size, overlap=cfg.chunk_overlap)
                ):
                    docs.append(
                        {
                            "chunk_id": f"doc:{rel}:{idx}",
                            "entity_id": f"DOC:{rel}#chunk-{idx}",
                            "entity_type": "document",
                            "kind": "documentation",
                            "scope": rel,
                            "policy": "mutable",
                            "title": f"{title} (chunk {idx + 1})",
                            "source_path": rel,
                            "content": piece,
                        }
                    )

        for d in docs:
            d["content_hash"] = hashlib.sha256(d["content"].encode("utf-8")).hexdigest()
        return docs

    def rebuild_index(self, *, force: bool = False, only_few: bool = False) -> dict[str, Any]:
        """Embed the changed texts. With `only_few`, leave a long update to the background."""
        model = self.provider.model_name
        dims = self.provider.dimensions
        avail, reason = self.provider.is_available()
        if not avail:
            return self._not_indexed(reason)

        state = self._source_state()
        docs = self.collect_documents()
        existing = {} if force else self.store.existing_hashes(model=model, dimensions=dims)

        to_embed = [d for d in docs if existing.get(d["chunk_id"]) != d["content_hash"]]
        skipped = len(docs) - len(to_embed)
        limit = self.provider.inline_limit
        if only_few and limit is not None and len(to_embed) > limit:
            self.provider.start(self.repo.project_root)
            return self._not_indexed(IN_BACKGROUND)

        # Each batch is stored at once, so that an interrupted index continues from there.
        for first in range(0, len(to_embed), _INDEX_BATCH):
            batch = to_embed[first : first + _INDEX_BATCH]
            vectors = self.provider.embed_texts([d["content"] for d in batch])
            self.store.upsert_chunks(
                [d | {"model": model, "dimensions": dims, "vector": vec} for d, vec in zip(batch, vectors, strict=True)]
            )

        self.store.update_details(docs)
        pruned = self.store.prune_missing({d["chunk_id"] for d in docs})
        self.store.mark_indexed(state)
        return {
            "ok": True,
            "indexed": len(to_embed),
            "skipped_unchanged": skipped,
            "pruned": pruned,
            "total_chunks": len(docs),
            "model": model,
            "dimensions": dims,
        }

    def semantic_search(
        self,
        query: str,
        *,
        kind: str | None = None,
        scope: str | None = None,
        policy: str | None = None,
        entity_type: str | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        filters = {"kind": kind, "scope": scope, "policy": policy, "entity_type": entity_type}
        avail, reason = self.provider.is_available()
        if not avail:
            return self._semantic_result([], reason)
        try:
            delay = self._catch_up()
            if self.store.stats()["total_chunks"] == 0:
                return self._semantic_result([], delay or _EMPTY_INDEX)
            wanted = self.provider.embed_texts([query], EmbeddingTask.query)[0]
        except ValueError as exc:  # The local model says why it cannot answer.
            return self._semantic_result([], str(exc))
        except Exception as exc:  # Each provider has its own errors, and BM25 still works.
            return self._semantic_result([], f"Search by meaning failed: {exc}")
        hits = self.store.query(
            wanted, model=self.provider.model_name, dimensions=self.provider.dimensions, limit=limit, **filters
        )
        return self._semantic_result(hits, delay, used=True)

    def _catch_up(self) -> str | None:
        """Update the vectors that a private provider may compute unasked, or say why it is late."""
        if not self.provider.private or self._source_state() == self.store.indexed_state():
            return None
        return self.rebuild_index(only_few=True).get("reason")

    def _semantic_result(
        self, items: list[dict[str, Any]], reason: str | None, *, used: bool = False
    ) -> dict[str, Any]:
        return {
            "semantic_used": used,
            "fallback_reason": reason,
            "model": self.provider.model_name,
            "dimensions": self.provider.dimensions,
            "items": items,
        }

    def _not_indexed(self, reason: str) -> dict[str, Any]:
        return {
            "ok": False,
            "indexed": 0,
            "skipped_unchanged": 0,
            "pruned": 0,
            "model": self.provider.model_name,
            "dimensions": self.provider.dimensions,
            "reason": reason,
        }

    def hybrid_search(
        self,
        query: str,
        *,
        lexical_results: list[dict[str, Any]],
        kind: str | None = None,
        scope: str | None = None,
        policy: str | None = None,
        entity_type: str | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Fuse deterministic exact/FTS5 results with semantic hits via RRF."""
        sem = self.semantic_search(
            query,
            kind=kind,
            scope=scope,
            policy=policy,
            entity_type=entity_type,
            limit=limit,
        )
        if not sem["semantic_used"]:
            return {
                "mode": "hybrid_fallback_lexical",
                "semantic_used": False,
                "fallback_reason": sem["fallback_reason"],
                "model": sem["model"],
                "items": lexical_results[:limit],
            }

        k_rrf = 60.0
        fused: dict[str, dict[str, Any]] = {}

        for rank, item in enumerate(lexical_results, start=1):
            key = item["id"]
            entry = dict(item)
            entry["rrf_score"] = 1.0 / (k_rrf + rank)
            entry["sources"] = [item.get("match_engine", "fts5")]
            fused[key] = entry

        for rank, item in enumerate(sem["items"], start=1):
            key = item["id"]
            score_add = 1.0 / (k_rrf + rank)
            if key in fused:
                fused[key]["rrf_score"] += score_add
                fused[key]["sources"].append(item["match_engine"])
                fused[key]["match_engine"] = "hybrid"
                if item.get("snippet") and not fused[key].get("snippet"):
                    fused[key]["snippet"] = item["snippet"]
            else:
                entry = dict(item)
                entry["rrf_score"] = score_add
                entry["sources"] = [item["match_engine"]]
                fused[key] = entry

        ranked = sorted(fused.values(), key=lambda x: x["rrf_score"], reverse=True)
        for item in ranked:
            item["score"] = round(float(item.pop("rrf_score")), 5)
        return {
            "mode": "hybrid",
            "semantic_used": True,
            "fallback_reason": sem["fallback_reason"],
            "model": sem["model"],
            "items": ranked[:limit],
        }
