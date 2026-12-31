"""Complete unit tests covering every branch of Google Gemini Embedding 2 RAG retrieval."""

from __future__ import annotations

import builtins
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest

from groundcontrol.ir.models import EmbeddingConfig, NodeKind
from groundcontrol.retrieval.provider import cosine_similarity
from groundcontrol.retrieval.semantic import (
    EmbeddingProvider,
    GoogleEmbeddingProvider,
    RAGService,
    VectorStore,
    chunk_text,
    l2_normalize,
)
from groundcontrol.services.engine import GroundControlEngine


def test_vector_math_and_chunking_edge_cases() -> None:
    assert l2_normalize([0.0, 0.0]) == [0.0, 0.0]
    assert cosine_similarity([], []) == 0.0
    assert cosine_similarity([1.0], [1.0, 2.0]) == 0.0
    assert cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0

    assert chunk_text("   ") == []
    assert chunk_text("short text", chunk_size=100) == ["short text"]
    # Single newline break (no double newline)
    lines = "\n".join(f"line_{i:02d}_" + ("x" * 20) for i in range(10))
    chunks_nl = chunk_text(lines, chunk_size=120, overlap=20)
    assert len(chunks_nl) >= 2
    # Continuous string with no newlines at all
    chunks_raw = chunk_text("a" * 250, chunk_size=100, overlap=10)
    assert len(chunks_raw) >= 3


def test_google_embedding_provider_availability_and_embed(monkeypatch: pytest.MonkeyPatch) -> None:
    # Disabled config
    disabled = GoogleEmbeddingProvider(EmbeddingConfig(enabled=False))
    ok, msg = disabled.is_available()
    assert ok is False and "disabled" in msg.lower()

    # Missing google.genai import (also clear cached module entries during test)
    import sys

    real_import = builtins.__import__
    saved_modules = {k: v for k, v in sys.modules.items() if k == "google" or k.startswith("google.")}
    for k in list(saved_modules):
        sys.modules.pop(k, None)

    def fake_import(name, *args, **kwargs):
        if name == "google.genai" or name.startswith("google.genai"):
            raise ImportError("no google-genai")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    missing_sdk = GoogleEmbeddingProvider(EmbeddingConfig())
    ok, msg = missing_sdk.is_available()
    assert ok is False and "google-genai" in msg
    monkeypatch.setattr(builtins, "__import__", real_import)
    sys.modules.update(saved_modules)

    # Available with GEMINI_API_KEY and mocked genai.Client
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    prov = GoogleEmbeddingProvider(EmbeddingConfig(output_dimensionality=4))
    ok, msg = prov.is_available()
    assert ok is True and msg == "Ready"
    assert prov.embed_texts([]) == []

    class FakeModels:
        def embed_content(self, *, model, contents, config):
            return SimpleNamespace(
                embeddings=[SimpleNamespace(values=[3.0, 4.0, 0.0, 0.0]) for _ in contents]
            )

    class FakeClient:
        def __init__(self, api_key=None):
            self.api_key = api_key
            self.models = FakeModels()

    import google.genai as genai_mod

    monkeypatch.setattr(genai_mod, "Client", FakeClient)
    vecs = prov.embed_texts(["hello", "world"])
    assert len(vecs) == 2
    assert pytest.approx(vecs[0][0], rel=1e-5) == 0.6


def test_vector_store_filters_and_rag_branches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    store = VectorStore(tmp_path / "vectors.db")
    store.upsert_chunks([])  # no-op branch
    store.upsert_chunks(
        [
            {
                "chunk_id": "c1",
                "entity_id": "S001",
                "entity_type": "node",
                "kind": "contract",
                "scope": "wallet",
                "policy": "approval_required",
                "title": "Wallet Contract",
                "source_path": ".spec/nodes/S001.json",
                "content": "Transfer funds",
                "content_hash": "h1",
                "model": "gemini-embedding-2-preview",
                "dimensions": 2,
                "vector": [1.0, 0.0],
            },
            {
                "chunk_id": "c2",
                "entity_id": "S002",
                "entity_type": "document",
                "kind": "documentation",
                "scope": "docs/a.md",
                "policy": "mutable",
                "title": "Doc",
                "source_path": "docs/a.md",
                "content": "Guide",
                "content_hash": "h2",
                "model": "gemini-embedding-2-preview",
                "dimensions": 2,
                "vector": [0.0, 1.0],
            },
        ]
    )
    hits = store.query(
        [1.0, 0.0],
        model="gemini-embedding-2-preview",
        dimensions=2,
        kind="contract",
        scope="wallet",
        policy="approval_required",
        entity_type="node",
    )
    assert len(hits) == 1 and hits[0]["id"] == "S001"
    assert store.prune_missing({"c1"}) == 1

    # RAGService unavailable rebuild & empty vector search
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="EmptyRAG")
    assert eng.rag.rebuild_index()["ok"] is False

    class EmptyFakeProvider(EmbeddingProvider):
        model_name = "gemini-embedding-2-preview"
        dimensions = 2

        def is_available(self) -> tuple[bool, str]:
            return True, "Ready"

        def embed_texts(self, texts: Sequence[str], task=None) -> list[list[float]]:
            return [[1.0, 0.0] for _ in texts]

    rag = RAGService(eng.repo, provider=EmptyFakeProvider())
    empty_sem = rag.semantic_search("anything")
    assert empty_sem["semantic_used"] is False and "empty" in empty_sem["fallback_reason"].lower()

    # Populate instructions, docs without `# ` heading, and fuse overlapping hybrid hits without snippet
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Alpha")
    eng.create_instruction(instruction="Keep clean code")
    (tmp_path / "notes.md").write_text("Plain markdown without h1 heading\n", encoding="utf-8")
    res = rag.rebuild_index()
    assert res["ok"] is True
    hyb = rag.hybrid_search(
        "Alpha",
        lexical_results=[{"id": "S001", "match_engine": "fts5", "title": "Alpha", "snippet": ""}],
    )
    assert hyb["semantic_used"] is True
    assert any(i["id"] == "S001" and i["match_engine"] == "hybrid" and i["snippet"] for i in hyb["items"])
