"""S075 checks: the specifications that are close to a new or changed one."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.config.project import review as defaults
from groundcontrol.ir.models import EdgeType, NodeKind, NodeStatus
from groundcontrol.retrieval.provider import EmbeddingTask
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.neighbors import Candidate
from tests.neighbor_cases import CASES

ROOT = Path(__file__).resolve().parents[1]
MEANINGS = (("refund", "giveback"), ("password", "login"), ("invoice", "bill"))


class Meaning:
    """Stand in for the model: words with the same meaning give the same direction."""

    private = True
    model_name = "meaning"
    dimensions = 4

    def __init__(self, inline_limit=None):
        self.inline_limit = inline_limit
        self.tasks = set()

    def is_available(self):
        return True, "Ready"

    def embed_texts(self, texts, task=EmbeddingTask.document):
        self.tasks.add(task)
        words = [re.findall(r"\w+", text.lower()) for text in texts]
        return [[0.1, *(float(sum(w in group for w in ws)) for group in MEANINGS)] for ws in words]

    def start(self, project_root):
        """Nothing to prepare."""


def payload(statement, **more):
    return {
        "intent": statement,
        "requirements": [{"id": "R01", "pattern": "ubiquitous", "statement": statement}],
        "scenarios": [{"name": "Case", "given": "a user", "when": "it happens", "then": "it works", "and_also": []}],
        **more,
    }


def project(root, provider=None):
    engine = GroundControlEngine(root, embedding_provider=provider)
    engine.create_node(node_id="DOM001", kind=NodeKind.domain, title="Shop")
    return engine


def add(engine, sid, statement, **options):
    engine.create_node(node_id=sid, kind=NodeKind.spec, title=statement, payload=payload(statement), **options)


@pytest.mark.parametrize("original, title, statement", CASES, ids=[case[0] for case in CASES])
def test_a_contradictory_copy_finds_its_original_by_words_alone(original, title, statement):
    neighbors = GroundControlEngine(ROOT).neighbors
    candidate = Candidate(title, {"requirements": [{"id": "R01", "statement": statement}]})
    found = neighbors.find(candidate, by_meaning=False)
    assert original in found.reasons
    assert len(found.reasons) <= defaults.TEXT_MATCHES
    assert found == neighbors.find(candidate, by_meaning=False)


def test_every_neighbor_says_why_it_was_chosen(tmp_path):
    engine = project(tmp_path)
    (tmp_path / "shop.py").write_text("def pay():\n    pass\n\n\ndef refund():\n    pass\n", encoding="utf-8")
    add(engine, "S001", "Payments SHALL be recorded", parent_id="DOM001")
    add(engine, "S002", "Couriers SHALL deliver parcels")
    add(engine, "S003", "Refunds SHALL need a receipt")
    add(engine, "S004", "Payments SHALL be recorded twice")
    add(engine, "S005", "Payments SHALL be forgotten", status=NodeStatus.draft)
    engine.create_node(node_id="THM001", kind=NodeKind.theorem, title="Payments SHALL be recorded")
    engine.add_edge(source="S001", target="S002", edge_type=EdgeType.refines)
    engine.bindings.register_binding("S001", "shop.py", "pay")
    engine.bindings.register_binding("S003", "shop.py", "refund")
    result = engine.find_neighbors("S001", limit=1)
    assert {item["id"]: item["why"] for item in result["neighbors"]} == {
        "S002": ["linked by refines"],
        "S003": ["bound to the same file, shop.py"],
        "S004": ["similar text"],
    }
    assert result["text_matches_left_out"] == 2
    assert result["neighbors"][0]["requirements"][0]["statement"] == "Couriers SHALL deliver parcels"
    assert not result["semantic_used"] and result["fallback_reason"]


def test_meaning_finds_other_words_and_waits_for_complete_vectors(tmp_path):
    provider = Meaning()
    engine = project(tmp_path, provider)
    add(engine, "S001", "Giveback SHALL need evidence")
    add(engine, "S002", "Login MUST expire")
    refund = Candidate("Refund", {"out_of_scope": ["Exchanges"]})
    assert list(engine.neighbors.find(refund, by_meaning=False).reasons) == []
    found = engine.neighbors.find(refund)
    assert found.by_meaning and list(found.reasons)[0] == "S001"
    assert provider.tasks == {EmbeddingTask.similarity}
    engine.neighbors.update_vectors()
    provider.inline_limit = 0
    add(engine, "S003", "Refund SHALL be free")
    late = engine.neighbors.find(refund)
    assert not late.by_meaning and list(late.reasons) == ["S003"] and "background" in late.fallback_reason


def test_nothing_is_close_in_an_empty_project_or_to_an_empty_text(tmp_path):
    engine = project(tmp_path, Meaning())
    assert engine.neighbors.find(Candidate("Refund", {})).reasons == {}
    add(engine, "S001", "Refunds SHALL need a receipt")
    assert engine.neighbors.find(Candidate("", {}), by_meaning=False).reasons == {}
    legacy = Candidate("", {"requirements": ["Refunds need a receipt"]})  # Older specifications list plain texts.
    assert list(engine.neighbors.find(legacy, by_meaning=False).reasons) == ["S001"]


def test_equal_texts_come_in_the_order_of_their_ids(tmp_path):
    engine = project(tmp_path)
    for sid in ("S003", "S001", "S002"):
        add(engine, sid, "Refunds SHALL need a receipt")
    found = engine.neighbors.find(Candidate("Refunds", {}), limit=2)
    assert list(found.reasons) == ["S001", "S002"] and found.left_out == 1


def test_the_command_reads_saved_and_proposed_specifications(tmp_path):
    engine = project(tmp_path)
    add(engine, "S001", "Refunds SHALL need a receipt")
    add(engine, "S002", "Refunds SHALL be immediate")
    add(engine, "S003", "Couriers SHALL deliver parcels")

    def run(*arguments):
        result = CliRunner().invoke(app, ["--project", str(tmp_path), "node", "neighbors", *arguments])
        return result.exit_code, json.loads(result.output)["data"]

    code, data = run("S001")
    assert code == 0 and [item["id"] for item in data["neighbors"]][0] == "S002"
    file = tmp_path / "candidate.json"
    file.write_text(
        json.dumps({
            "title": "Refund", "payload": payload("Refund MAY be late"), "parent": "DOM001",
            "refines": ["S003"], "bind": ["shop.py:pay"],
        }),
        encoding="utf-8",
    )
    code, data = run("--file", str(file), "--limit", "2")
    assert code == 0 and {item["id"] for item in data["neighbors"]} == {"S001", "S002", "S003"}
    assert {"id": "S003", "why": ["linked"]}.items() <= next(
        item for item in data["neighbors"] if item["id"] == "S003"
    ).items()
    file.write_text("[]", encoding="utf-8")
    for arguments in ((), ("S001", "--file", str(file)), ("S099",), ("--file", str(file))):
        assert run(*arguments)[0] != 0
