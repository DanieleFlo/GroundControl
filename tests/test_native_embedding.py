"""The model in C gives the vectors of PyTorch on every device, and the comparisons of Python (S083)."""

from __future__ import annotations

import math
import random
import subprocess
from array import array

import pytest

from groundcontrol.native import embedder, library
from groundcontrol.retrieval import provider
from groundcontrol.services import native_build
from tests import tiny_model

needs_compiler = pytest.mark.skipif(not any(native_build._compilers()), reason="No C compiler on this computer")
# Every 64th number of the vectors that transformers 5.27.1 and PyTorch 2.16.0 computed in float32.
PYTORCH = [
    [0.059419, -0.044784, 0.017962, -0.065709, 0.007787, -0.018781,
     -0.047553, -0.029952, -0.022329, 0.045776, -0.006464, 0.016928],
    [-0.032456, -0.000517, 0.007649, -0.090142, 0.011543, -0.011654,
     -0.062566, 0.003456, -0.05203, 0.060555, -0.04857, 0.020751],
    [0.000694, -0.035022, 0.040289, 0.021931, -0.064228, -0.040898,
     -0.003103, -0.029908, 0.001781, -0.010172, -0.0204, 0.012305],
    [0.010959, -0.016749, 0.019393, 0.023937, -0.065507, -0.02784,
     -0.002414, -0.045978, -0.008935, -0.014882, -0.028903, 0.01055],
    [0.002457, 0.006595, 0.00752, -0.013176, 0.046472, -0.019011,
     -0.008419, -0.026155, 0.024492, -0.063383, -0.030396, 0.057627],
]


@pytest.fixture(scope="module", autouse=True)
def own_library(tmp_path_factory):
    """Compile once for all these tests, away from the library of the user."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("XDG_CACHE_HOME", str(tmp_path_factory.mktemp("cache")))
        patch.delenv(library.SWITCH, raising=False)
        library.load.cache_clear()
        if any(native_build._compilers()):
            native_build.build_native_library()
        yield
    library.load.cache_clear()


@pytest.fixture(scope="module")
def tiny(tmp_path_factory):
    return tiny_model.write(tmp_path_factory.mktemp("model") / "model.safetensors")


def assert_as_pytorch(vectors):
    for vector, expected in zip(vectors, PYTORCH, strict=True):
        assert math.sumprod(vector, vector) == pytest.approx(1, abs=1e-5)
        assert vector[::64] == pytest.approx(expected, abs=2e-5)


@needs_compiler
def test_the_sources_compile_without_warnings(tmp_path):
    compiler, options = next(native_build._compilers())
    command = [compiler, *library.BUILD_OPTIONS, "-Wall", "-Wextra", "-Werror", *library.SOURCES,
               "-o", tmp_path / "library", *options, *library.LINK_OPTIONS]
    done = subprocess.run(list(map(str, command)), capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


@needs_compiler
@pytest.mark.parametrize("threads", [1, 4])
def test_the_processor_gives_the_vectors_of_pytorch(tiny, threads):
    assert_as_pytorch(embedder.open_embedder(tiny, threads, card=False).embed(tiny_model.TEXTS))


@needs_compiler
@pytest.mark.parametrize("shared", [False, True])
def test_a_card_gives_the_vectors_of_pytorch(tiny, shared):
    card = embedder.open_embedder(tiny, 1, shared_card=shared)._fast_card()
    if card is None:
        pytest.skip("This computer has no such graphics card")
    assert_as_pytorch(card.embed(tiny_model.TEXTS))
    with pytest.raises(ValueError, match="unknown token"):
        card.embed([[tiny_model.VOCABULARY]])


@needs_compiler
def test_thm_text_groups_keep_every_text(tiny):
    """Grouping changes neither the number, the order nor the vectors of the texts, as in the Lean model."""
    engine = embedder.open_embedder(tiny, 2, card=False)
    texts = [*tiny_model.TEXTS, *reversed(tiny_model.TEXTS), [3] * 512, [4], [5] * 513]
    together = engine.embed(texts)
    assert len(together) == len(texts)
    for text, vector in zip(texts, together, strict=True):
        assert vector == pytest.approx(engine.embed([text])[0], abs=1e-5)


@needs_compiler
def test_only_texts_that_the_model_knows_are_computed(tiny):
    engine = embedder.open_embedder(tiny, 1, card=False)
    for wrong in ([], [tiny_model.VOCABULARY], [1] * (embedder.LONGEST_TEXT + 1)):
        with pytest.raises(ValueError, match="A text is empty"):
            engine.embed([[1], wrong])
    assert len(engine.embed([[1] * embedder.LONGEST_TEXT])) == 1


@needs_compiler
def test_another_model_is_not_opened(tmp_path):
    header = tiny_model.weights()[0]
    norm, table = "language_model.norm.weight", "language_model.embed_tokens.weight"
    first, last = header[norm]["data_offsets"]
    changes = (
        {norm: header[norm] | {"dtype": "F16"}},
        {norm: header[norm] | {"shape": [256, 2]}},
        {norm: header[norm] | {"data_offsets": [first, last + 2]}},
        {norm: header[norm] | {"data_offsets": [10**9, 10**9 + last - first]}},
        {norm: {}},
        {table: {}},
    )
    for changed in changes:
        with pytest.raises(ValueError, match="does not contain the expected model"):
            embedder.open_embedder(tiny_model.write(tmp_path / "model", **changed), 1)


@needs_compiler
def test_a_computer_that_cannot_run_the_model_gets_a_reason(tiny, monkeypatch):
    class Refusing:
        def gc_embed_open(self, *model):
            return None

    monkeypatch.setattr(embedder, "load", Refusing)
    with pytest.raises(ValueError, match="AVX2"):
        embedder.open_embedder(tiny, 1)
    monkeypatch.setattr(embedder, "load", lambda: None)
    with pytest.raises(ValueError, match="C library"):
        embedder.open_embedder(tiny, 1)


def test_large_work_goes_to_the_card_until_it_fails():
    closed, opened, answers = [], [], iter([0, 2])

    def engine(name, run):
        return embedder._Engine(name, run, closed.append)

    def compute(handle, tokens, lengths, count, vectors):
        vectors[0] = handle
        return 0

    def card(handle, tokens, lengths, count, vectors):
        vectors[0] = handle
        return next(answers)

    def open_card():
        opened.append(1)
        return engine(2, card)

    both = embedder.Embedder(engine(1, compute), open_card)
    small, large = [[1] * (embedder.CARD_TOKENS - 1)], [[1] * embedder.CARD_TOKENS]
    assert both.embed(small)[0][0] == 1 and not opened
    assert both.embed(large)[0][0] == 2
    assert both.embed(large)[0][0] == 1 and closed == [2]
    assert both.embed(large)[0][0] == 1 and opened == [1]


@pytest.mark.parametrize("native", [pytest.param(True, marks=needs_compiler), False])
def test_comparisons_give_the_ranking_of_python(monkeypatch, native):
    if not native:
        monkeypatch.setattr(library, "load", lambda: None)
    source = random.Random(5)
    vectors = [[source.uniform(-1, 1) for _ in range(131)] for _ in range(40)] + [[0.0] * 131]
    wanted, stored = vectors[0], [array("f", vector).tobytes() for vector in vectors]
    expected = [provider.cosine_similarity(wanted, array("f", vector)) for vector in stored]
    assert provider.cosine_similarities(wanted, stored) == pytest.approx(expected, abs=1e-12)
    assert provider.cosine_similarities(wanted, []) == []
    assert provider.cosine_similarities(wanted, [stored[0], b"1234"]) == pytest.approx([1, 0])
