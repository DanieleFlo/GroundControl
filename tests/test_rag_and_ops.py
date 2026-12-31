"""Tests for Google Gemini Embedding 2 RAG, doctor/diff/audit/apply commands, and Baseline CSS."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from pathlib import Path

from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.dashboard.styles import get_dashboard_css
from groundcontrol.ir.models import EmbeddingConfig, NodeKind, PolicyConfig, PolicyMode
from groundcontrol.retrieval.provider import cosine_similarity
from groundcontrol.retrieval.semantic import (
    EmbeddingProvider,
    GoogleEmbeddingProvider,
    chunk_text,
    l2_normalize,
)
from groundcontrol.services.engine import GroundControlEngine

runner = CliRunner()


class _FakeGeminiEmbeddingProvider(EmbeddingProvider):
    """Deterministic bag-of-keywords embedding double mimicking Gemini Embedding 2 MRL output."""

    VOCAB = ("approval", "frontend", "notification", "diff", "lean", "proof", "transfer", "balance")

    def __init__(self) -> None:
        self.calls = 0

    @property
    def model_name(self) -> str:
        return "gemini-embedding-2-preview"

    @property
    def dimensions(self) -> int:
        return len(self.VOCAB)

    def is_available(self) -> tuple[bool, str]:
        return True, "Ready (test double)"

    def embed_texts(self, texts: Sequence[str], task=None) -> list[list[float]]:
        self.calls += 1
        out: list[list[float]] = []
        for text in texts:
            low = text.lower()
            vec = [float(low.count(tok)) + (0.01 if tok[:4] in low else 0.0) for tok in self.VOCAB]
            if sum(vec) == 0.0:
                vec[0] = 0.001
            out.append(l2_normalize(vec))
        return out


def test_chunk_text_and_vector_math() -> None:
    long_text = "\n\n".join(f"Paragraph {i} " + ("word " * 40) for i in range(8))
    chunks = chunk_text(long_text, chunk_size=300, overlap=60)
    assert len(chunks) >= 3
    v = l2_normalize([3.0, 4.0])
    assert math.isclose(v[0], 0.6, rel_tol=1e-6)
    assert math.isclose(cosine_similarity(v, v), 1.0, rel_tol=1e-6)


def test_google_embedding_provider_defaults() -> None:
    provider = GoogleEmbeddingProvider(
        EmbeddingConfig(provider="google-genai", model="gemini-embedding-2-preview")
    )
    assert provider.model_name == "gemini-embedding-2-preview"
    assert provider.dimensions == 768


def test_rag_indexes_specs_and_markdown_docs_incrementally_with_hybrid_search(
    tmp_path: Path,
) -> None:
    fake = _FakeGeminiEmbeddingProvider()
    eng = GroundControlEngine(tmp_path, embedding_provider=fake)
    eng.init_project(project_name="RAGDemo")
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Frontend Approval Notification",
        payload={"intent": "Show comparative diff before applying protected edits"},
    )
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(exist_ok=True)
    (docs_dir / "guide.md").write_text(
        "# Lean Proof Guide\n\nVerify formal proof invariants and balance transfer models.\n",
        encoding="utf-8",
    )

    first = eng.rag.rebuild_index()
    assert first["ok"] is True
    assert first["indexed"] >= 2
    assert first["model"] == "gemini-embedding-2-preview"
    calls_after_first = fake.calls

    # Second rebuild with no changes must skip unchanged chunks without re-embedding
    second = eng.rag.rebuild_index()
    assert second["indexed"] == 0
    assert second["skipped_unchanged"] == first["total_chunks"]
    assert fake.calls == calls_after_first

    # Semantic search locates Markdown documentation chunk
    sem = eng.search_advanced("formal lean proof balance transfer", mode="semantic")
    assert sem["semantic_used"] is True
    assert any(item["entity_type"] == "document" for item in sem["items"])

    # Hybrid RRF combines lexical + semantic hits
    hyb = eng.search_advanced("approval notification diff", mode="hybrid")
    assert hyb["semantic_used"] is True
    assert hyb["mode"] == "hybrid"
    assert hyb["items"][0]["id"] == "S001"


def test_rag_graceful_fallback_without_api_key(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="NoKeyDemo")
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Fallback Search Target")

    resp = eng.search_advanced("Fallback", mode="hybrid")
    assert resp["semantic_used"] is False
    assert resp["mode"] == "hybrid_fallback_lexical"
    assert resp["fallback_reason"]
    assert resp["count"] == 1
    assert resp["items"][0]["id"] == "S001"


def test_doctor_diff_audit_batch_apply_and_workflow_rollback(tmp_path: Path) -> None:
    p = str(tmp_path)
    assert runner.invoke(app, ["-p", p, "init", "--name", "OpsDemo"]).exit_code == 0

    eng = GroundControlEngine(tmp_path)
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Protected A",
        policy=PolicyConfig(mode=PolicyMode.approval_required),
    )
    eng.create_node(
        node_id="S002",
        kind=NodeKind.spec,
        title="Mutable B",
        policy=PolicyConfig(mode=PolicyMode.mutable),
    )

    # Atomic batch touching a protected node -> queued into a single multi-entry ApprovalRequest
    batch_file = tmp_path / "batch.json"
    batch_file.write_text(
        json.dumps(
            {
                "operations": [
                    {"op": "node.update", "id": "S001", "patch": {"title": "Protected A v2"}},
                    {"op": "node.update", "id": "S002", "patch": {"title": "Mutable B v2"}},
                ]
            }
        ),
        encoding="utf-8",
    )
    res_apply = runner.invoke(
        app, ["-p", p, "apply", "--file", str(batch_file), "--rationale", "Coordinated update"]
    )
    assert res_apply.exit_code == 3
    apply_data = json.loads(res_apply.stdout)["data"]
    assert apply_data["status"] == "pending_approval"
    apr_id = apply_data["approval_id"]

    # Approve batch -> both nodes updated atomically
    eng.approvals.approve(apr_id, note="Approved batch")
    assert eng.repo.get_node("S001").title == "Protected A v2"  # type: ignore[union-attr]
    assert eng.repo.get_node("S002").title == "Mutable B v2"  # type: ignore[union-attr]

    # Doctor, diff, audit, index status
    assert json.loads(runner.invoke(app, ["-p", p, "doctor"]).stdout)["ok"] is True
    assert json.loads(runner.invoke(app, ["-p", p, "diff"]).stdout)["ok"] is True
    assert json.loads(runner.invoke(app, ["-p", p, "audit"]).stdout)["ok"] is True
    assert json.loads(runner.invoke(app, ["-p", p, "index", "status"]).stdout)["ok"] is True

    # Workflow back & cancel
    task = eng.workflows.start_task("feature", "Test rollback")
    eng.workflows.transition(task.id, to_stage="specification")
    rb = eng.workflows.go_back(task.id, to_stage="guidance", reason="Need more scope")
    assert rb["to_stage"] == "guidance"
    cn = eng.workflows.cancel_task(task.id, reason="No longer needed")
    assert cn["status"] == "cancelled"


def test_modern_baseline_css_features_present() -> None:
    css = get_dashboard_css()
    for feature in (
        "@layer",
        "color-scheme: light dark",
        "oklch(",
        "color-mix(",
        "@container",
        ":focus-visible",
        "prefers-reduced-motion",
        "tabular-nums",
    ):
        assert feature in css, f"Expected modern Baseline CSS feature '{feature}' in styles.py"
