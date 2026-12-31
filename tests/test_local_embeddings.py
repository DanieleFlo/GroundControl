"""S073 checks: the local model, its download, its process and the searches that use it."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.config.project import embedding as defaults
from groundcontrol.ir.models import EmbeddingConfig, NodeKind
from groundcontrol.native import library
from groundcontrol.retrieval.local import model, process, weights
from groundcontrol.retrieval.local.provider import LocalEmbeddingProvider
from groundcontrol.retrieval.provider import EmbeddingTask
from groundcontrol.retrieval.text_vectors import IN_BACKGROUND
from groundcontrol.services import embedding_server
from groundcontrol.services.embedding_server import EmbeddingServer
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.native_build import NativeBuildError
from tests.dashboard_tick import tick

MEANINGS = (("money", "payment", "transfer"), ("password", "login", "secret"), ("refund", "giveback"))
REAL_SPAWN, REAL_STATE, REAL_MODEL = process._spawn, process.state_folder, weights._model_folder


def encode(texts):
    """Stand in for the model: words with the same meaning give the same direction."""
    vectors = []
    for text in texts:
        words = re.findall(r"\w+", text.lower())
        vectors.append([0.1, *(float(sum(word in group for word in words)) for group in MEANINGS)])
    return vectors


def write_weights():
    folder = weights._model_folder() / "snapshots" / defaults.LOCAL_REVISION
    folder.mkdir(parents=True, exist_ok=True)
    for name in weights._FILES:
        (folder / name).write_bytes(b"12345")


@pytest.fixture
def installed(monkeypatch, tmp_path_factory):
    """The libraries are installed, the C library is built, and the weights are five bytes long."""
    built = tmp_path_factory.mktemp("native") / "library"
    built.touch()
    monkeypatch.setattr(library, "library_file", lambda: built)
    monkeypatch.delenv(library.SWITCH, raising=False)
    monkeypatch.setattr(weights, "missing_libraries", list)
    monkeypatch.setattr(defaults, "LOCAL_WEIGHTS_BYTES", 5)
    monkeypatch.setattr(embedding_server, "load_encoder", lambda folder: encode)


@pytest.fixture
def ready(installed):
    write_weights()


def wait_for(condition):
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.01)


@pytest.fixture
def serving(installed, tmp_path_factory):
    """Run servers in this process, and end them after the test."""
    running = []

    def serve(projects=(), **options):
        server = EmbeddingServer(**options)
        thread = threading.Thread(target=server.run, args=(projects,))
        thread.start()
        running.append((server, thread))
        return server, thread

    yield serve
    for server, thread in running:
        server.idle_seconds = 0
        # Wake it with an empty folder: a relative path would mean this repository and its real vectors.
        server.add_project(str(tmp_path_factory.mktemp("empty")))
        thread.join(10)
        assert not thread.is_alive()


def project(root, provider=None):
    engine = GroundControlEngine(root, embedding_provider=provider)
    engine.init_project(project_name="Shop")
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="Payment rules")
    engine.create_node(node_id="S002", kind=NodeKind.spec, title="Login rules")
    return engine


def write_page(root, title):
    page = root / "docs" / "wiki" / "guides" / "shop.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(f"# Shop\n\n## {title}\n\nHow it works.\n\n## Login\n\nHow it opens.\n", encoding="utf-8")


def local(**settings):
    return LocalEmbeddingProvider(EmbeddingConfig(**settings), encode)


def test_only_a_complete_download_counts(installed):
    assert weights.weights_folder() is None
    write_weights()
    assert weights.weights_folder().name == defaults.LOCAL_REVISION
    (weights.weights_folder() / "model.safetensors").write_bytes(b"123")
    assert weights.weights_folder() is None
    blobs = weights._model_folder() / "blobs"
    blobs.mkdir()
    (blobs / "a.incomplete").write_bytes(b"12")
    assert weights.downloaded_percent() == 40


def test_the_download_asks_for_one_revision_and_enough_space(installed, monkeypatch):
    import huggingface_hub

    asked = []
    monkeypatch.setattr(huggingface_hub, "snapshot_download", lambda *a, **k: asked.append((a, k)))
    with pytest.raises(OSError, match="not complete"):
        weights.download_weights()
    assert asked[0][0] == (defaults.LOCAL_MODEL,)
    assert asked[0][1]["revision"] == defaults.LOCAL_REVISION
    assert not any(name.endswith(".py") for name in asked[0][1]["allow_patterns"])
    write_weights()
    weights.download_weights()
    monkeypatch.setattr(weights.shutil, "disk_usage", lambda folder: SimpleNamespace(free=0))
    with pytest.raises(OSError, match="0.5 GB of free disk space"):
        weights.download_weights()


def test_the_provider_says_why_it_cannot_answer(monkeypatch, tmp_path, started_processes):
    def reason(**settings):
        available, why = local(**settings).is_available()
        assert not available
        return why

    monkeypatch.setattr(weights, "missing_libraries", lambda: ["tokenizers"])
    assert "groundcontrol[local]" in reason()
    assert "disabled" in reason(enabled=False)
    assert defaults.LOCAL_MODEL in reason(model="other")
    assert "128, 256" in reason(output_dimensionality=100)
    local().start(tmp_path)
    assert not started_processes
    monkeypatch.setattr(weights, "missing_libraries", list)
    assert "next start" in reason()
    local().start(tmp_path)
    assert started_processes == [[str(tmp_path)]]
    process.failure_file().write_text("no network", encoding="utf-8")
    assert "could not be prepared: no network" in reason()
    monkeypatch.setattr(process, "is_running", lambda: True)
    assert "downloaded (0%)" in reason()
    monkeypatch.setattr(weights, "weights_folder", lambda: tmp_path)
    monkeypatch.setattr(library, "library_file", lambda: tmp_path / "missing")
    assert "being compiled" in reason()
    monkeypatch.setenv(library.SWITCH, "0")
    assert "switches off" in reason()


def test_libraries_are_found_without_importing_them(monkeypatch):
    monkeypatch.setattr(weights.importlib.util, "find_spec", lambda name: None if name == "tokenizers" else name)
    assert weights.missing_libraries() == ["tokenizers"]


def test_each_task_has_its_prefix_and_vectors_are_cut_and_normalized():
    seen = []

    def recorder(texts):
        seen.extend(texts)
        return [[3.0, 4.0] + [9.0] * 766 for _ in texts]

    provider = LocalEmbeddingProvider(EmbeddingConfig(output_dimensionality=128), recorder)
    assert provider.embed_texts([]) == []
    for task in EmbeddingTask:
        vector = provider.embed_texts(["pay"], task)[0]
        assert len(vector) == 128
        assert sum(x * x for x in vector) == pytest.approx(1)
    assert seen == [
        "title: none | text: pay",
        "task: search result | query: pay",
        "task: sentence similarity | query: pay",
    ]


def test_the_model_reads_only_local_files_and_cuts_long_texts(monkeypatch, tmp_path):
    from tokenizers import Tokenizer, models, pre_tokenizers

    words = Tokenizer(models.WordLevel({"money": 0, "login": 1, "?": 2}, unk_token="?"))
    words.pre_tokenizer = pre_tokenizers.Whitespace()
    words.enable_padding()
    words.save(str(tmp_path / "tokenizer.json"))
    opened = []

    def open_embedder(file, threads):
        opened.append((file, threads))
        return SimpleNamespace(embed=lambda texts: [[float(token) for token in text] for text in texts])

    monkeypatch.setattr(model, "open_embedder", open_embedder)
    encoder = model.load_encoder(tmp_path)
    assert encoder(["login money login", "other"]) == [[1, 0, 1], [2]]
    assert len(encoder(["money " * 3000])[0]) == model.LONGEST_TEXT
    assert opened[0][0] == tmp_path / "model.safetensors" and opened[0][1] >= 1


def test_the_process_answers_only_with_its_key(serving, ready, tmp_path):
    assert process.request({"op": "embed"}) is None
    server, _ = serving()
    wait_for(process.is_running)
    message = {"op": "embed", "texts": ["login", "a payment"], "wait": True}
    wait_for(lambda: process.request(message))
    assert process.request(message)["vectors"] == encode(message["texts"])
    provider = LocalEmbeddingProvider(EmbeddingConfig())
    assert provider.is_available() == (True, "Ready")
    assert provider.embed_texts(["money"]) == local().embed_texts(["money"])
    server._encoder = lambda texts: 1 / 0
    with pytest.raises(ValueError, match="division by zero"):
        provider.embed_texts(["money"])
    # A second process leaves the work to the first.
    asked = []
    server.add_project = asked.append
    EmbeddingServer().run(["shop"])
    assert asked == ["shop"]
    process.start(tmp_path)
    assert asked == ["shop", str(tmp_path)]
    del server.add_project
    target = json.loads(process.address_file().read_text(encoding="utf-8"))
    process.address_file().write_text(json.dumps(target | {"key": "00"}), encoding="utf-8")
    assert process.request(message) is None
    process.address_file().write_text(json.dumps(target), encoding="utf-8")
    assert process.request(message) is not None


def test_a_client_that_leaves_does_not_stop_the_process():
    class Gone:
        def __enter__(self):
            return self

        def __exit__(self, *error):
            return None

        def recv_bytes(self):
            raise EOFError

        def send_bytes(self, data):
            pytest.fail("Nobody listens")

    EmbeddingServer()._talk(Gone())


def test_pages_do_not_wait_for_the_model(ready, started_processes):
    provider = LocalEmbeddingProvider(EmbeddingConfig(), wait=False)
    with pytest.raises(ValueError, match="is starting"):
        provider.embed_texts(["money"])
    assert started_processes == [[]]
    server = EmbeddingServer()
    message = {"op": "embed", "texts": ["money"], "wait": False}
    assert server.answer(message) == {"error": process.STARTING}
    wait_for(lambda: server._encoder)
    assert server.answer(message) == {"vectors": encode(["money"])}
    with pytest.raises(ValueError, match="did not start in time"):
        LocalEmbeddingProvider(EmbeddingConfig()).embed_texts(["money"])


def test_a_slow_start_is_awaited(monkeypatch):
    answers = iter([None, None, {"vectors": [[1.0]]}])
    monkeypatch.setattr(process, "request", lambda message: next(answers))
    monkeypatch.setattr(process, "_START_SECONDS", 10)
    assert process.request_started({"op": "embed"}, wait=True) == {"vectors": [[1.0]]}


def test_the_process_downloads_then_updates_projects_until_idle(serving, monkeypatch, tmp_path):
    release = threading.Event()

    def download():
        release.wait(10)
        write_weights()

    monkeypatch.setattr(weights, "download_weights", download)
    engine = project(tmp_path)
    broken = tmp_path / "broken" / ".spec"
    broken.mkdir(parents=True)
    (broken / "config.json").write_text("{", encoding="utf-8")
    server, thread = serving([str(broken.parent), str(tmp_path)], idle_seconds=2)
    wait_for(process.is_running)
    assert "being downloaded" in engine.bootstrap()["search_by_meaning"]
    assert server.answer({"op": "embed", "texts": ["a"], "wait": True})["error"].endswith("downloaded.")
    assert process.request({"op": "index", "project": str(tmp_path)}) == {}
    release.set()
    wait_for(lambda: engine.rag.status()["indexed_chunks"])
    thread.join(20)
    assert not process.is_running()
    log = GroundControlEngine(tmp_path).rag
    assert log.store.indexed_state() == log._source_state()


def test_a_failed_download_is_reported_and_tried_again(serving, monkeypatch):
    def offline():
        raise OSError("no network\ndetails")

    monkeypatch.setattr(weights, "download_weights", offline)
    serving()[1].join(10)
    assert "could not be prepared: no network." in LocalEmbeddingProvider(EmbeddingConfig()).is_available()[1]
    monkeypatch.setattr(weights, "download_weights", lambda: (_ for _ in ()).throw(MemoryError()))
    serving()[1].join(10)
    assert "could not be prepared: MemoryError()." in LocalEmbeddingProvider(EmbeddingConfig()).is_available()[1]
    monkeypatch.setattr(weights, "download_weights", write_weights)
    serving()
    wait_for(lambda: LocalEmbeddingProvider(EmbeddingConfig()).is_available()[0])
    assert not process.failure_file().exists()


def test_the_process_compiles_before_it_downloads(serving, monkeypatch, tmp_path):
    missing = tmp_path / "library"
    monkeypatch.setattr(library, "library_file", lambda: missing)
    monkeypatch.setattr(weights, "download_weights", lambda: pytest.fail("Useless without the C library"))

    def no_compiler():
        raise NativeBuildError("No C compiler was found.")

    monkeypatch.setattr(embedding_server, "build_native_library", no_compiler)
    serving()[1].join(10)
    provider = LocalEmbeddingProvider(EmbeddingConfig())
    assert "could not be prepared: No C compiler was found. The next" in provider.is_available()[1]
    monkeypatch.setattr(embedding_server, "build_native_library", missing.touch)
    monkeypatch.setattr(weights, "download_weights", write_weights)
    serving()
    wait_for(lambda: provider.is_available()[0])


def test_the_listener_survives_strangers():
    from multiprocessing import AuthenticationError

    errors = iter([AuthenticationError(), ConnectionResetError(), OSError()])

    class Listener:
        def accept(self):
            raise next(errors)

    EmbeddingServer()._listen(Listener())
    assert not list(errors)


def test_a_removed_project_is_not_indexed(ready, tmp_path, monkeypatch):
    root = tmp_path / "shop"
    server = EmbeddingServer()
    server.index_project(str(root))
    assert not root.exists() and server._encoder is None
    root.mkdir()
    calls = []

    def encode_and_remove(texts):
        calls.append(texts)
        root.rmdir()
        return encode(texts)

    monkeypatch.setattr(embedding_server, "load_encoder", lambda folder: encode_and_remove)
    with pytest.raises(FileNotFoundError, match="was removed"):
        server.encode(["money"] * (embedding_server._BATCH + 1), root)
    assert len(calls) == 1


def test_browser_checks_leave_the_local_model_alone():
    checks = sorted(Path(__file__).parent.glob("live_*.py"))
    busy = [
        check.name
        for check in checks
        if "run_dashboard(" in (text := check.read_text(encoding="utf-8"))
        and "search_by_words(" not in text
        and "seed_project(" not in text  # It calls `search_by_words`.
    ]
    assert checks and not busy


def test_the_command_line_names_the_projects(monkeypatch):
    seen = []
    monkeypatch.setattr(sys, "argv", ["server", "shop"])
    monkeypatch.setattr(EmbeddingServer, "run", lambda self, projects: seen.append(projects))
    embedding_server.main()
    assert seen == [["shop"]]


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_the_process_is_independent_of_its_starter(monkeypatch, platform):
    starts = []

    def popen(command, **options):
        starts.append(options)
        if options.get("creationflags", 0) & process._OUTSIDE_JOB:
            raise PermissionError

    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(sys, "platform", platform)
    REAL_SPAWN(["shop"])
    if platform == "linux":
        assert [start["start_new_session"] for start in starts] == [True]
    else:
        assert [bool(start["creationflags"] & process._OUTSIDE_JOB) for start in starts] == [True, False]
        # A hidden console, and not a detached start, which would show a window (S073).
        assert all(start["creationflags"] & 0x08000000 for start in starts)
        assert not any(start["creationflags"] & 0x00000008 for start in starts)


def test_bootstrap_starts_the_download_only_when_something_is_missing(
    installed, tmp_path, monkeypatch, started_processes
):
    engine = project(tmp_path)
    result = CliRunner().invoke(app, ["--project", str(tmp_path), "bootstrap"])
    assert "next start" in json.loads(result.output)["data"]["search_by_meaning"]
    assert started_processes == [[str(tmp_path)]]
    write_weights()
    GroundControlEngine(tmp_path, embedding_provider=local()).update_vectors()
    engine.rag.start()
    downloads = [start for start in started_processes if start]
    assert len(downloads) == 1
    engine.create_node(node_id="S003", kind=NodeKind.spec, title="More")
    engine.rag.start()
    assert len([start for start in started_processes if start]) == 2


def test_every_search_finds_a_text_by_its_meaning(ready, tmp_path):
    engine = project(tmp_path, local())
    first = engine.todos.create("Payment button")["id"]
    engine.todos.create("Login form")
    write_page(tmp_path, "Refund")
    found = engine.search_advanced("money", mode="hybrid", entity_type="node")
    assert found["semantic_used"] and found["items"][0]["id"] == "S001"
    assert engine.todos.search("money")["items"][0]["id"] == first
    chapters = engine.wiki_queries.query("giveback")["chapters"]
    assert chapters[0]["title"] == "Refund"
    # The next search sees a changed text without a manual update.
    engine.create_node(node_id="S003", kind=NodeKind.spec, title="Transfer payment money")
    found = engine.search_advanced("money", mode="semantic", entity_type="node")
    assert "S003" in [item["id"] for item in found["items"]]
    engine.update_vectors()


def test_many_new_texts_are_left_to_the_background(ready, tmp_path, started_processes):
    provider = local()
    engine = project(tmp_path, provider)
    engine.update_vectors()
    for number in range(3):
        engine.todos.create(f"Payment {number}")
        engine.create_node(kind=NodeKind.spec, title=f"Payment {number}", node_id=f"S10{number}")
    provider.inline_limit = 1
    late = engine.search_advanced("money", mode="hybrid", entity_type="node")
    assert late["semantic_used"] and late["fallback_reason"] == IN_BACKGROUND
    assert late["items"][0]["id"] == "S001"
    assert engine.todos.search("money")["fallback_reason"] == IN_BACKGROUND
    assert started_processes


def test_a_failing_model_leaves_the_search_by_words(ready, tmp_path, monkeypatch):
    engine = project(tmp_path, local())
    engine.update_vectors()

    def fail(error):
        def embed(texts, task=EmbeddingTask.document):
            raise error

        with monkeypatch.context() as patch:
            patch.setattr(engine.rag.provider, "embed_texts", embed)
            return engine.search_advanced("Payment", mode="hybrid")

    found = fail(ValueError("busy"))
    assert found["fallback_reason"] == "busy" and found["items"][0]["id"] == "S001"
    assert fail(RuntimeError("broken"))["fallback_reason"] == "Search by meaning failed: broken"
    write_page(tmp_path, "Payment")
    monkeypatch.setattr(engine.wiki_queries, "_vectors", lambda: None)
    answer = engine.wiki_queries.query("Payment")
    assert answer["chapters"] and answer["fallback_reason"]


def test_folders_follow_the_caches_of_the_user(monkeypatch, tmp_path):
    import huggingface_hub.constants

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert tmp_path in REAL_STATE().parents
    monkeypatch.setattr(huggingface_hub.constants, "HF_HUB_CACHE", str(tmp_path))
    assert REAL_MODEL() == tmp_path / "models--google--embeddinggemma-2"


def test_vectors_of_another_size_are_not_compared(ready, tmp_path):
    engine = project(tmp_path, local())
    engine.update_vectors()
    config = engine.get_config()
    config.embedding.output_dimensionality = 128
    engine.repo.save_config(config)
    smaller = GroundControlEngine(tmp_path, embedding_provider=local(output_dimensionality=128))
    assert smaller.search_advanced("money", mode="semantic")["items"][0]["id"] == "S001"
    assert {index["dimensions"] for index in smaller.rag.status()["indexes"]} == {128}


def test_the_search_page_searches_again_when_the_model_is_ready(ready, tmp_path, monkeypatch):
    import asyncio

    from nicegui.testing import user_simulation

    from groundcontrol.dashboard import app as dash_app
    from groundcontrol.dashboard.state import DashboardContext, configure_context

    project(tmp_path)
    answers = {"encode": None}

    def engine(self):
        def embed(texts):
            if answers["encode"] is None:
                raise ValueError(process.STARTING)
            return answers["encode"](texts)

        return GroundControlEngine(tmp_path, embedding_provider=LocalEmbeddingProvider(EmbeddingConfig(), embed))

    monkeypatch.setattr(DashboardContext, "engine", engine)

    async def scenario():
        async with user_simulation() as user:
            configure_context(tmp_path)
            dash_app.register_all_pages(force=True)
            await user.open("/search?q=money")
            await user.should_see("The local model is starting")
            answers["encode"] = encode
            await tick(user, only="follow_model")
            await user.should_see("Payment rules")
            await user.should_not_see("The local model is starting")

    asyncio.run(scenario())
