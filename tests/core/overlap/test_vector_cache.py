import pytest

from chitragupta.core import config
from chitragupta.core.overlap import chroma, vector_cache

np = pytest.importorskip("numpy")


class FakeModel:
    def __init__(self):
        self.calls = []

    def encode(self, texts, show_progress_bar, normalize_embeddings):
        self.calls.append(list(texts))
        return np.array([[float(len(t)), float(ord(t[0]))] for t in texts], dtype=np.float32)


@pytest.fixture
def overlap_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OVERLAP_DIR", tmp_path / "overlap")
    return tmp_path / "overlap"


def test_a_text_repeated_in_one_call_is_encoded_once():
    model = FakeModel()
    vectors = chroma.Embedder(model).encode(["bb", "a", "bb"])
    assert model.calls == [["bb", "a"]]
    assert vectors.tolist() == [[2.0, 98.0], [1.0, 97.0], [2.0, 98.0]]


def test_a_text_seen_by_an_earlier_call_is_not_encoded_again():
    model = FakeModel()
    embedder = chroma.Embedder(model)
    embedder.encode(["bb", "a"])
    vectors = embedder.encode(["a", "ccc"])
    assert model.calls == [["bb", "a"], ["ccc"]]
    assert vectors.tolist() == [[1.0, 97.0], [3.0, 99.0]]


def test_a_call_with_nothing_new_does_not_reach_the_model():
    model = FakeModel()
    embedder = chroma.Embedder(model)
    embedder.encode(["a"])
    assert embedder.encode(["a"]).tolist() == [[1.0, 97.0]]
    assert model.calls == [["a"]]


def test_a_second_scan_reads_a_sources_vectors_from_disk(overlap_dir):
    first = chroma.Embedder(FakeModel()).encode_source("smith2020", ["a", "bb"])
    model = FakeModel()
    second = chroma.Embedder(model).encode_source("smith2020", ["a", "bb"])
    assert model.calls == []
    assert second.dtype == first.dtype
    assert second.tolist() == first.tolist()


@pytest.mark.parametrize("changed", ["texts", "model"])
def test_a_stale_entry_is_encoded_again(overlap_dir, monkeypatch, changed):
    chroma.Embedder(FakeModel()).encode_source("smith2020", ["a", "bb"])
    texts = ["a", "bb"]
    if changed == "texts":
        texts = ["a", "ccc"]
    else:
        monkeypatch.setattr(config, "EMBEDDING_MODEL", "another/model")
    model = FakeModel()
    chroma.Embedder(model).encode_source("smith2020", texts)
    assert model.calls == [texts]


@pytest.mark.parametrize("content", [b"", b"not a zip", b"PK\x03\x04torn"])
def test_an_unreadable_entry_is_encoded_again_and_replaced(overlap_dir, content):
    chroma.Embedder(FakeModel()).encode_source("smith2020", ["a"])
    vector_cache.path_for("smith2020").write_bytes(content)
    model = FakeModel()
    assert chroma.Embedder(model).encode_source("smith2020", ["a"]).tolist() == [[1.0, 97.0]]
    assert model.calls == [["a"]]
    again = FakeModel()
    chroma.Embedder(again).encode_source("smith2020", ["a"])
    assert again.calls == []


def test_a_cache_that_cannot_be_written_does_not_fail_the_scan(overlap_dir):
    overlap_dir.write_text("a file where the folder should be", encoding="utf-8")
    vectors = chroma.Embedder(FakeModel()).encode_source("smith2020", ["a"])
    assert vectors.tolist() == [[1.0, 97.0]]


def test_no_texts_give_no_rows():
    model = FakeModel()
    assert len(chroma.Embedder(model).encode([])) == 0
    assert model.calls == []
