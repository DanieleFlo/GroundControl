"""Lean code connected to specifications and to other Lean code (S077), and proofs that never pass (S068)."""

from __future__ import annotations

import dataclasses
import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.models import EdgeType, NodeKind
from groundcontrol.services import lean_project
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.lean_advice import LeanAdvice, equal_declarations
from groundcontrol.services.lean_artifacts import LeanArtifacts
from groundcontrol.services.lean_checks import requirement_text
from groundcontrol.services.lean_declarations import Declaration, LeanData, from_text
from groundcontrol.services.lean_neighbors import words_of_names
from groundcontrol.services.lean_project import LeanError
from groundcontrol.services.lean_source import find_notes, find_quotations, is_quoted
from groundcontrol.services.neighbors import Candidate

CART = """import Lean

namespace Shop

/-- A cart, with the prices of its items. -/
structure Cart where
  prices : List Nat

/-- What a cart costs. -/
def total (cart : Cart) : Nat :=
  cart.prices.sum

/-- [S001 REQ-01] «the total SHALL never be negative»

Reading adopted: a total is a natural number.

Not modelled: currencies. -/
theorem total_nonneg (cart : Cart) : 0 ≤ total cart :=
  Nat.zero_le _

end Shop
"""
LIMIT = """import Shop.Cart
namespace Shop.Limit
open Shop

def allowed (cart : Cart) : Bool :=
  decide (total cart ≤ 100)

theorem empty_allowed : allowed ⟨[]⟩ = true := rfl

end Shop.Limit
"""
STATEMENT = "WHEN prices are added, the total SHALL never be negative."


def constant(name: str, module: str, kind: str, lines, types=(), values=(), axioms=(), value="v", **more) -> dict:
    return {
        "id": name, "name": name, "module": module, "kind": kind, "lines": lines, "type_uses": list(types),
        "value_uses": list(values), "type_hash": f"type {name}", "value_hash": value, "axioms": list(axioms),
    } | more


def compiled(**changes) -> dict:
    """What the Lean script prints for the two files of the shop."""
    constants = [
        constant("Shop.Cart", "Shop.Cart", "structure", [5, 7], values=["Shop.Cart.mk"]),
        constant("Shop.Cart.mk", "Shop.Cart", "constructor", None, types=["Shop.Cart"]),
        constant("Shop.Cart.prices", "Shop.Cart", "definition", [7, 7], types=["Shop.Cart"]),
        constant("Shop.total", "Shop.Cart", "definition", [9, 11], ["Shop.Cart"], ["Shop.Cart.prices"]),
        constant("Shop.total_nonneg", "Shop.Cart", "theorem", [13, 19], ["Shop.total", "Shop.Cart"]),
        constant("Shop.Limit.allowed", "Shop.Limit", "definition", [5, 6], ["Shop.Cart"], ["Shop.total"]),
        constant("Shop.Limit.allowed.match_1", "Shop.Limit", "definition", None, ["Shop.Cart"]),
        constant("Shop.Limit.empty_allowed", "Shop.Limit", "theorem", [8, 8], ["Shop.Limit.allowed"]),
        constant("stray", "Shop.Limit", "definition", None),
    ]
    for item in constants:
        item.update(changes.get(item["name"].rsplit(".", 1)[-1], {}))
    return {"modules": {"Shop.Cart": [], "Shop.Limit": ["Shop.Cart"]}, "constants": constants, "axioms": []}


class FakeLake:
    """Answers `lake build` and the reader without Lean."""

    def __init__(self) -> None:
        self.answer: str | None = None
        self.read = compiled()
        self.outside: set[str] = set()
        self.calls: list[list[str]] = []

    def __call__(self, command, *, cwd, timeout):
        self.calls.append(command[1:])
        if command[1] == "env":
            return subprocess.CompletedProcess(command, 0, self.answer or json.dumps(self.read), "")
        for target in command[2:]:
            if target[1:] in self.outside:
                return subprocess.CompletedProcess(command, 1, "", f"error: unknown module prefix '{target[1:]}'")
        return subprocess.CompletedProcess(command, 0, "", "")


@pytest.fixture
def lake(monkeypatch) -> FakeLake:
    fake = FakeLake()
    monkeypatch.setattr(lean_project.shutil, "which", lambda _: "lake")
    monkeypatch.setattr(lean_project, "run_captured", fake)
    return fake


@pytest.fixture
def shop(tmp_path: Path) -> GroundControlEngine:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Shop", write_docs=False, write_skills=False)
    config = engine.get_config()
    config.testing.command = []
    engine.repo.save_config(config)
    folder = tmp_path / "formal" / "Shop"
    folder.mkdir(parents=True)
    (folder.parent / "lakefile.toml").write_text('name = "shop"\n[[lean_lib]]\nname = "Shop"\n', encoding="utf-8")
    (folder.parent / "Shop.lean").write_text("import Shop.Cart\nimport Shop.Limit\n", encoding="utf-8")
    (folder / "Cart.lean").write_text(CART.replace("import Lean\n", "import Init\n"), encoding="utf-8")
    (folder / "Limit.lean").write_text(LIMIT, encoding="utf-8")
    for key, title, statement in (
        ("S001", "Total of a cart", STATEMENT),
        ("S002", "Limit of a cart", "A cart above 100 MUST be refused."),
        ("S003", "Newsletter", "The system SHALL send one letter a month."),
    ):
        requirement = {"id": "REQ-01", "pattern": "ubiquitous", "statement": statement}
        engine.create_node(
            node_id=key, kind=NodeKind.spec, title=title, payload={"intent": title, "requirements": [requirement]}
        )
    engine.add_edge(source="S001", target="S002", edge_type=EdgeType.parent_of)
    for key, title in (("FM001", "Shop.Cart"), ("FM002", "Shop.Limit")):
        engine.create_node(
            node_id=key, kind=NodeKind.formal_model, title=title,
            payload={"module": title, "path": f"formal/{title.replace('.', '/')}.lean"},
        )
    for key, name, spec in (("THM001", "Shop.total_nonneg", "S001"), ("THM002", "Shop.Limit.empty_allowed", "S002")):
        engine.create_node(node_id=key, kind=NodeKind.theorem, title=name, payload={"lean_theorem": name})
        engine.add_edge(source=key, target=spec, edge_type=EdgeType.formalizes)
    return engine


def cli(engine: GroundControlEngine, *args: str) -> tuple[int, dict]:
    result = CliRunner().invoke(app, ["-p", str(engine.project_root), *args])
    return result.exit_code, json.loads(result.stdout)["data"]


def codes(problems) -> list[str]:
    return sorted(problem.code for problem in problems)


def lean(engine, *, verified: bool = False):
    """Return what the kernel check reports, after a verified run when asked."""
    if verified:
        lock = engine.repo.load_lockfile()
        lock.lean_hashes = engine.lean.fingerprints()
        lock.lean_toolchain = engine.lean_project.current().toolchain
        engine.repo.save_lockfile(lock)
    return engine.lean.verify(engine.get_config())


# --- Declarations ---


def test_declarations_carry_their_text_and_what_they_use(shop, lake) -> None:
    data = shop.lean_project.read()
    total = data.declarations["Shop.total"]
    assert (total.kind, total.module, total.path, total.line) == ("definition", "Shop.Cart", "formal/Shop/Cart.lean", 10)
    assert total.statement == "def total (cart : Cart) : Nat :=\n  cart.prices.sum"
    assert total.comment == "What a cart costs."
    assert total.uses == ("Shop.Cart",)  # Its field belongs to the structure.
    theorem = data.declarations["Shop.total_nonneg"]
    assert theorem.statement == "theorem total_nonneg (cart : Cart) : 0 ≤ total cart"
    assert set(data.declarations) == {
        "Shop.Cart", "Shop.total", "Shop.total_nonneg", "Shop.Limit.allowed", "Shop.Limit.empty_allowed"
    }
    assert data.used_by["Shop.total"] == ("Shop.Limit.allowed", "Shop.total_nonneg")
    assert data.reaches(["Shop.Limit.empty_allowed"]) == {"Shop.Limit.allowed", "Shop.total", "Shop.Cart"}
    assert data.imported("Shop.Limit") == {"Shop.Cart"}
    assert [d.name for d in data.find("empty_allowed", "Shop.Limit")] == ["Shop.Limit.empty_allowed"]


def test_the_text_alone_gives_the_same_places() -> None:
    text = from_text({"Cart.lean": ("Shop.Cart", CART), "Limit.lean": ("Shop.Limit", LIMIT)})
    assert {name: (d.kind, d.line) for name, d in text.items()} == {
        "Shop.Cart": ("structure", 6), "Shop.total": ("definition", 10), "Shop.total_nonneg": ("theorem", 18),
        "Shop.Limit.allowed": ("definition", 5), "Shop.Limit.empty_allowed": ("theorem", 8),
    }
    open_statement = from_text({"A.lean": ("A", "section\nlemma x (n : Nat) : n = n\nend\ntheorem y : True\n  | z => z")})
    assert [d.statement for d in open_statement.values()] == ["lemma x (n : Nat) : n = n", "theorem y : True"]


def test_a_reading_is_kept_until_a_file_changes(shop, lake) -> None:
    first = shop.lean_project.current()
    assert not first.compiled and "spec formal list" in first.problem
    shop.lean_project.read()
    asked = len(lake.calls)
    assert shop.lean_project.read().compiled and len(lake.calls) == asked
    again = GroundControlEngine(shop.project_root)
    assert again.lean_project.current() == shop.lean_project.current()
    again.lean_project.compile()
    assert lake.calls[-1][0] == "build"  # Built again, but not read again.
    (shop.project_root / "formal/Shop/Limit.lean").write_text(LIMIT + "\n-- more\n", encoding="utf-8")
    assert not again.lean_project.current().compiled
    again.lean_project._store.write_text("broken", encoding="utf-8")
    assert not again.lean_project.current().compiled


def test_a_project_that_lake_cannot_read_falls_back_to_the_text(shop, lake, monkeypatch) -> None:
    lake.answer = "not json"
    with pytest.raises(LeanError, match="could not be read: not json"):
        shop.lean_project.compile()
    data = shop.lean_project.read()
    assert "could not be read" in data.problem and "Shop.total" in data.declarations
    listed = shop.list_formal_artifacts()
    assert listed["problem"] == data.problem and listed["count"] == 4
    monkeypatch.setattr(lean_project.shutil, "which", lambda _: None)
    assert "not found in PATH" in shop.lean_project.read().problem


def test_nothing_starts_without_a_lean_project(tmp_path, lake) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Plain", write_docs=False, write_skills=False)
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="Alone")
    assert engine.lean_project.read() == LeanData()
    assert engine.build_context(spec_id="S001")["lean_code"] == []
    assert engine.find_lean_neighbors("S001")["declarations"] == []
    assert engine.lean.links() == {} and engine.lean.fingerprints() == {}
    assert lake.calls == []


# --- What blocks ---


def test_a_clean_project_passes_and_inspect_remembers_it(shop, lake) -> None:
    assert shop.compiler.inspect()["checks"]["lean_kernel"] == "not_checked"
    states, problems = lean(shop)
    assert [state.value for state in states] == ["passed"] * 3 and problems == []
    assert shop.compiler.inspect()["checks"]["lean_kernel"] == "passed"


@pytest.mark.parametrize(
    ("axiom", "code", "text"), [("sorryAx", "E302", "incomplete proof"), ("cheat", "E303", "rests on the axiom 'cheat'")]
)
def test_the_kernel_reports_what_a_proof_rests_on(shop, lake, axiom, code, text) -> None:
    lake.read = compiled(total_nonneg={"axioms": [axiom]}) | {"axioms": [axiom, "hidden"]}
    _, problems = lean(shop)
    assert codes(problems) == sorted([code, "E303"])
    assert any(text in p.message and "line 18" in p.message for p in problems)
    assert any("A library used by the project rests on the axiom 'hidden'" in p.message for p in problems)


def test_the_same_problem_is_reported_once(shop, lake) -> None:
    path = shop.project_root / "formal/Shop/Limit.lean"
    path.write_text(LIMIT.replace(":= rfl", ":= by admit"), encoding="utf-8")
    lake.read = compiled(empty_allowed={"axioms": ["sorryAx"]})
    _, problems = lean(shop)
    assert codes(problems) == ["E302"]


def test_a_theorem_that_no_target_contains_fails(shop, lake) -> None:
    folder = shop.project_root / "formal"
    (folder / "Orphan.lean").write_text("theorem wrong : 1 = 2 := rfl\n", encoding="utf-8")
    (folder / "Tool.lean").write_text("def main : IO Unit := pure ()\n", encoding="utf-8")
    lake.outside = {"Orphan", "Tool"}
    states, problems = lean(shop)
    assert states[1] == "failed" and codes(problems) == ["E304"]
    assert problems[0].location == "formal/Orphan.lean"


def test_a_library_can_keep_its_files_in_a_folder(shop, lake) -> None:
    folder = shop.project_root / "formal" / "src"
    folder.mkdir()
    (folder / "Tax.lean").write_text("def tax := 1\n", encoding="utf-8")
    lake.outside = {"src.Tax"}
    assert shop.lean_project.build().modules["Tax"] == "src/Tax.lean"
    lake.outside = {"src.Tax", "Tax"}
    assert shop.lean_project.build().outside == ("src/Tax.lean",)


@pytest.mark.parametrize(
    ("payload", "text"),
    [
        ({}, "does not name its Lean theorem"),
        ({"statement": "theorem gone : True"}, "names the theorem 'gone', which the Lean files do not contain"),
        ({"lean_theorem": "same"}, "can be A.same or B.same"),
    ],
)
def test_an_artifact_must_name_one_theorem(shop, lake, payload, text) -> None:
    (shop.project_root / "formal/Two.lean").write_text(
        "theorem A.same : True := trivial\ntheorem B.same : True := trivial\n", encoding="utf-8"
    )
    lake.read["constants"] += [
        constant("A.same", "Two", "theorem", [1, 1]), constant("B.same", "Two", "theorem", [2, 2])
    ]
    shop.create_node(node_id="THM009", kind=NodeKind.theorem, title="Unclear", payload=payload)
    _, problems = lean(shop)
    assert codes(problems) == ["E304"] and text in problems[0].message and problems[0].entity_refs == ["THM009"]


# --- Quotations and changes ---


def test_quotations_and_notes_are_found_only_in_comments() -> None:
    text = 'def a := "[S001] «no»"\n/- [S002 R1] «one […] two», «three» -/\n-- [S003]: «four»\n'
    assert [(q.spec_id, q.requirement, q.words, q.line) for q in find_quotations("A.lean", text)] == [
        ("S002", "R1", "one […] two", 2), ("S002", "R1", "three", 2), ("S003", "", "four", 3)
    ]
    assert is_quoted("one [...] four  five", "one two three four\n five")
    assert not is_quoted("four […] one", "one two three four")
    assert find_notes("Reading adopted: a\n  b.\n\nother\n\nNot modelled: c.") == [
        {"kind": "Reading adopted", "text": "a b."}, {"kind": "Not modelled", "text": "c."}
    ]


def test_a_changed_requirement_is_reported_with_both_places(shop, lake) -> None:
    node = shop.get_node("S001")
    assert requirement_text(node, "REQ-01") == STATEMENT and STATEMENT in requirement_text(node, "")
    assert requirement_text(node, "REQ-99") is None
    changed = [{"id": "REQ-01", "pattern": "ubiquitous", "statement": "The total MAY be negative."}]
    node.payload["requirements"] = changed
    shop.repo.save_node(node)
    result = shop.compiler.inspect()
    [problem] = [d for d in result["diagnostics"] if d["code"] == "E305"]
    assert "S001 REQ-01, quoted in 'formal/Shop/Cart.lean', line 13" in problem["message"]
    shop.repo.delete_node("S001")
    assert "does not exist" in next(d for d in shop.lean.problems(shop.lean_project.current()) if d.code == "E305").message


def test_only_a_change_of_meaning_is_reported(shop, lake) -> None:
    shop.lean_project.read()
    assert lean(shop, verified=True)[1] == []
    changed = shop.project_root / "formal/Shop/Cart.lean"
    changed.write_text(changed.read_text(encoding="utf-8") + "-- touched\n", encoding="utf-8")
    lake.read = compiled(total_nonneg={"value_hash": "another proof"})
    assert lean(shop)[1] == []
    changed.write_text(changed.read_text(encoding="utf-8") + "-- again\n", encoding="utf-8")
    lake.read = compiled(total={"value_hash": "another total"})
    _, [problem] = lean(shop)
    assert (problem.code, problem.entity_refs) == ("W301", ["THM001", "THM002", "S001", "S002"])
    assert "'Shop.total' changed" in problem.message and "about S001, S002" in problem.message
    changed.write_text(changed.read_text(encoding="utf-8") + "-- and again\n", encoding="utf-8")
    lake.read = compiled(empty_allowed={"type_hash": "another statement"})
    assert codes(lean(shop)[1]) == ["W301", "W303"]  # The new statement quotes no requirement.
    lock = shop.repo.load_lockfile()
    lock.lean_toolchain = "another version"
    shop.repo.save_lockfile(lock)
    assert lean(shop)[1] == []


def test_a_verified_run_records_what_each_theorem_says(shop, lake) -> None:
    config = shop.get_config()
    config.testing.command = ["python", "-c", "print('1 passed')"]
    config.testing.runner = "custom"
    shop.repo.save_config(config)
    run = shop.compiler.run()
    assert run.checks["lean_build"] == "passed"
    if run.lock_updated:
        assert set(shop.repo.load_lockfile().lean_hashes) == set(shop.lean_project.current().declarations)


# --- Links ---


def test_links_come_from_the_code(shop, lake) -> None:
    shop.add_edge(source="THM001", target="FM002", edge_type=EdgeType.depends_on)
    shop.add_edge(source="THM002", target="FM001", edge_type=EdgeType.depends_on)
    shop.create_node(node_id="FM003", kind=NodeKind.formal_model, title="Unread", payload={"module": "Gone"})
    shop.add_edge(source="FM003", target="FM001", edge_type=EdgeType.depends_on)
    assert shop.graph.formal_links()["THM001"] == {"FM002"}  # Lean has not been read yet.
    _, [problem] = lean(shop)
    assert problem.code == "W302" and "THM001 is recorded as using FM002" in problem.message
    links = shop.graph.formal_links()
    assert links == {"THM001": {"FM001"}, "THM002": {"FM002"}, "FM001": set(), "FM002": {"FM001"}, "FM003": {"FM001"}}
    report = shop.graph.compute_grounding_report()["nodes"]
    assert report["FM001"]["used_by"] == ["FM002", "FM003", "THM001"]


def test_artifacts_show_their_code(shop, lake) -> None:
    listed = shop.list_formal_artifacts(kind="theorem")
    assert [(item["id"], item["declaration"]) for item in listed["items"]] == [
        ("THM001", "Shop.total_nonneg"), ("THM002", "Shop.Limit.empty_allowed")
    ]
    assert {item["name"] for item in listed["without_artifact"]} == {"Shop.Cart", "Shop.total", "Shop.Limit.allowed"}
    detail = shop.get_formal_artifact("THM001")
    code = detail["lean"]
    assert [used["name"] for used in code["uses"]] == ["Shop.Cart", "Shop.total"] and code["used_by"] == []
    assert code["quotations"] == [
        {"spec_id": "S001", "requirement": "REQ-01", "words": "the total SHALL never be negative", "line": 13}
    ]
    assert [note["kind"] for note in code["notes"]] == ["Reading adopted", "Not modelled"]
    assert detail["depends_on"][0]["id"] == "FM001"
    model = shop.get_formal_artifact("FM001")
    assert [d["name"] for d in model["lean"]["declares"]] == ["Shop.Cart", "Shop.total", "Shop.total_nonneg"]
    assert model["lean_imports"] == ["Init"]


def test_impact_separates_the_meaning_from_the_proof(shop, lake) -> None:
    lake.read = compiled(empty_allowed={"value_uses": ["Shop.total_nonneg"]})
    shop.lean_project.read()
    _, found = cli(shop, "impact", "Shop.total")
    assert found["changes_meaning_of"] == ["Shop.Limit.allowed", "Shop.Limit.empty_allowed", "Shop.total_nonneg"]
    assert (found["artifacts"], found["specs"]) == (["THM001", "THM002"], ["S001", "S002"])
    assert cli(shop, "impact", "total_nonneg")[1]["only_in_the_proof_of"] == ["Shop.Limit.empty_allowed"]
    assert "Shop.total_nonneg" in cli(shop, "impact", "S001")[1]["lean_declarations"]


# --- Neighbors and advice ---


def test_neighbors_of_a_linked_specification_come_with_reasons(shop, lake) -> None:
    code, found = cli(shop, "formal", "neighbors", "S002")
    assert code == 0 and found["about_this"] == ["Shop.Limit.empty_allowed"] and not found["semantic_used"]
    total = next(d for d in found["declarations"] if d["name"] == "Shop.total")
    assert (total["import"], total["location"], total["used_by"]) == ("Shop.Cart", "formal/Shop/Cart.lean:10", 2)
    assert "used by Shop.total_nonneg" in total["why"]
    limited = cli(shop, "formal", "neighbors", "S002", "--limit", "1")[1]
    assert len(limited["declarations"]) == 1 and limited["left_out"] >= 1


def test_neighbors_of_a_theorem_and_of_an_unsaved_specification(shop, lake, tmp_path) -> None:
    names = {d["name"] for d in shop.find_lean_neighbors("THM001")["declarations"]}
    assert "Shop.total" in names and "Shop.total_nonneg" not in names
    shop.create_node(node_id="THM003", kind=NodeKind.theorem, title="total of a cart")
    assert shop.find_lean_neighbors("THM003")["declarations"]
    file = tmp_path / "new.json"
    file.write_text(json.dumps({"title": "Total of a cart", "payload": {"intent": "cart"}}), encoding="utf-8")
    assert cli(shop, "formal", "neighbors", "--file", str(file))[1]["declarations"]
    assert cli(shop, "formal", "neighbors")[0] == 2
    assert cli(shop, "formal", "neighbors", "NOPE")[0] == 2


def test_meaning_joins_only_when_every_vector_is_ready(shop, lake, monkeypatch) -> None:
    class Vectors:
        late, updated = "", []

        def rank(self, query, texts, *, limit):
            if self.late is None:
                raise ValueError("no model")
            return [at for at, text in enumerate(texts) if "costs" in text], self.late

        def update(self, texts):
            self.updated.append(len(texts))

    vectors = Vectors()
    monkeypatch.setattr(shop.lean_neighbors, "_vectors", lambda: vectors)
    found = shop.lean_neighbors.find(Candidate("zzz", {}))
    assert found.by_meaning and found.reasons["Shop.total"] == ["similar meaning"]
    vectors.late = "later"
    assert shop.lean_neighbors.find(Candidate("cart", {})).fallback_reason == "later"
    vectors.late = None
    assert shop.lean_neighbors.find(Candidate("cart", {})).fallback_reason == "no model"
    shop.lean_neighbors.update_vectors()
    assert vectors.updated == [5]


def test_context_gives_the_lean_code_that_fits(shop, lake) -> None:
    shop.lean_project.read()
    everything = shop.build_context(spec_id="S002", max_tokens=50_000)["lean_code"]
    assert "Shop.total" in [d["name"] for d in everything]
    room = len(str(everything[0])) + 10
    assert shop.lean_neighbors.for_context(["S002", "GONE"], room=room) == everything[:1]


def test_creation_accepts_only_the_full_name_and_returns_advice(shop, lake) -> None:
    code, refused = cli(shop, "formal", "create", "--title", "T", "--lean-theorem", "total_nonneg", "--formalizes", "S003")
    assert code == 2 and "Write the full name: Shop.total_nonneg." in refused["message"]
    code, refused = cli(shop, "formal", "create", "--title", "T", "--lean-theorem", "nope", "--formalizes", "S003")
    assert code == 2 and "not found in 'the Lean files'." in refused["message"]
    code, made = cli(
        shop, "formal", "create", "--title", "T", "--lean-theorem", "Shop.total_nonneg", "--formalizes", "S003",
    )
    payload = made["node"]["payload"]
    assert (payload["path"], payload["module"]) == ("formal/Shop/Cart.lean", "Shop.Cart")
    assert made["advice"] == []  # Nothing close to this specification has Lean code.
    assert made["lean_code"]["declarations"]


def declared(name: str, statement: str, uses=(), kind="theorem", fingerprint="f") -> Declaration:
    return Declaration(name, kind, "M", "M.lean", 1, 1, 1, statement, "", tuple(uses), (), fingerprint)


def test_advice_names_equal_and_unshared_code_until_a_reason_is_recorded(shop, lake) -> None:
    shop.lean_project.read()
    items = [
        declared("Shop.total", "def total : Nat := 1", kind="definition"),
        declared("Shop.sum", "def sum  : Nat := 1", kind="definition"),
        declared("Shop.total_nonneg", "theorem total_nonneg : 0 ≤ total", ["Shop.total"]),
        declared("Shop.Limit.empty_allowed", "theorem empty_allowed : True", []),
    ]
    data = LeanData({d.name: d for d in items})
    assert equal_declarations(data) == {"Shop.total": ["Shop.sum"], "Shop.sum": ["Shop.total"]}

    def advice() -> LeanAdvice:
        return LeanAdvice(LeanArtifacts(shop.list_nodes(), data), shop.list_edges())

    assert "'Shop.total' says the same as 'Shop.sum'" in advice().about("THM001")[0]
    assert "which use Shop.total" in advice().about("THM002")[0]
    assert advice().about("FM001") == []
    assert [p.code for p in advice().problems({})] == ["W304", "W304"]
    assert advice().problems({d.name: "f" for d in items}) == []
    items[0] = dataclasses.replace(items[0], comment="Kept separate: a total can change alone.")
    items[3] = dataclasses.replace(items[3], comment="Kept separate: two subjects.")
    data = LeanData({d.name: d for d in items})
    assert advice().about("THM001") == advice().about("THM002") == []


def test_words_of_names() -> None:
    assert words_of_names("resolvePolicy_of HTMLPage2") == "resolve Policy of HTML Page 2"


def test_the_walk_agrees_with_the_model() -> None:
    """THM112: a declaration is reported exactly when it changed or reaches something that changed."""
    random.seed(77)
    for _ in range(60):
        names = [f"d{at}" for at in range(8)]
        uses = {name: tuple(random.sample(names, random.randint(0, 3))) for name in names}
        data = LeanData({n: Declaration(n, "definition", "M", "M", 1, 1, 1, means=uses[n]) for n in names})
        reach = {a: {b for b in names if b in uses[a]} for a in names}
        for middle in names:
            for start in names:
                if middle in reach[start]:
                    reach[start] |= reach[middle]
        for name in names:
            assert {name} | data.meaning(name) == {name} | reach[name]


# --- The real Lean ---


@pytest.mark.skipif(shutil.which("lake") is None, reason="Lean is not installed")
def test_the_whole_path_with_lean(shop) -> None:
    folder = shop.project_root / "formal"
    toolchain = Path(__file__).parents[1] / "formal/lean-toolchain"
    shutil.copy(toolchain, folder / "lean-toolchain")
    states, problems = lean(shop)
    assert [state.value for state in states] == ["passed"] * 3, problems
    data = shop.lean_project.current()
    assert set(data.declarations) == set(compiled_names()) and data.compiled
    assert data.used_by["Shop.total"] == ("Shop.Limit.allowed", "Shop.total_nonneg")
    assert lean(shop, verified=True)[1] == []
    cart = folder / "Shop/Cart.lean"
    cart.write_text(cart.read_text(encoding="utf-8").replace("cart.prices.sum", "cart.prices.sum + 0"), encoding="utf-8")
    (folder / "Shop/Orphan.lean").write_text("theorem fast : 2 + 2 = 4 := by native_decide\n", encoding="utf-8")
    (folder / "Loose.lean").write_text("theorem loose : 1 = 2 := by decide\n", encoding="utf-8")
    _, problems = lean(shop)
    assert codes(problems) == ["E303", "E304", "W301"]
    assert next(p for p in problems if p.code == "W301").entity_refs == ["THM001", "THM002", "S001", "S002"]
    (folder / "Shop/Orphan.lean").write_text("theorem wrong : 1 = 2 := by decide\n", encoding="utf-8")
    assert codes(lean(shop)[1]) == ["E301"]


def compiled_names() -> list[str]:
    return [d for d in from_text({"a": ("Shop.Cart", CART), "b": ("Shop.Limit", LIMIT)})]
