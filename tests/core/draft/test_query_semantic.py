import sys
import types

import pytest

from chitragupta.core import config, install
from chitragupta.core.corpus.enrich import embed_index
from chitragupta.core.corpus.ledger_refusals import NoLedger
from chitragupta.core.draft.dossier._picks import CHANGED
from chitragupta.core.draft.query import _semantic, build_query_run, papers_of
from chitragupta.core.draft.query._passages import resolve
from chitragupta.core.draft.query._semantic import semantic_papers, semantic_state
from chitragupta.core.refusals import Conflict, NotFound, ToolMissing
from tests.core.corpus.test_enrich_embed_index import fake_enrich_deps  # noqa: F401
from tests.core.draft.query_kit import (
    ANOMALY,
    FACTORY,
    INTEROP,
    OVERVIEW,
    SYNC,
    para,
    paper,
    refs_of,
)

QUERY = "keeping twins true"


def words(stem, count):
    return " ".join(f"{stem}{i}" for i in range(count))


@pytest.fixture
def enriched(isolated_config, fake_enrich_deps, monkeypatch):  # noqa: F811
    for name in ("chromadb", "sentence_transformers"):
        monkeypatch.setattr(sys.modules[name], "__spec__", object())
    return fake_enrich_deps


@pytest.fixture
def index(enriched):
    client, _ = embed_index.get_client_and_model()
    collection = client.get_or_create_collection(embed_index.collection_name())

    def seed(*chunks):
        collection.query_response = {
            "ids": [[f"{key}::{i}" for key, i, _ in chunks]],
            "documents": [[text for _, _, text in chunks]],
            "metadatas": [[{"citekey": key, "title": "T"} for key, _, _ in chunks]],
            "distances": [[0.1 * n for n in range(len(chunks))]],
        }
        return collection

    return seed


def test_asks_for_k_times_the_per_source_cap(index, monkeypatch):
    asked = []
    index()
    monkeypatch.setattr(
        embed_index,
        "search",
        lambda query, k, whole, citekeys: asked.append((query, k, whole)) or [],
    )
    paper(OVERVIEW, [para("text")])
    monkeypatch.setattr(config, "EMBED_MAX_PASSAGES_PER_SOURCE", 5)
    assert semantic_papers(QUERY, 4) == ([], {})
    assert asked == [(QUERY, 20, True)]


def test_papers_are_ordered_by_their_best_chunk(index):
    keys = [SYNC, OVERVIEW, FACTORY]
    for key in keys:
        paper(key, [para(words(f"{key}x", 12))])
    index(*((key, 0, words(f"{key}x", 12)) for key in keys), (SYNC, 1, "loose words"))
    ranked, found = semantic_papers(QUERY, 2)
    assert ranked == keys[:2] == list(found)
    assert [p["number"] for shown in found.values() for p in shown] == [1, 2, 3]


def test_a_paper_shows_at_most_three_passages(index, monkeypatch):
    monkeypatch.setattr(config, "EMBED_MAX_PASSAGES_PER_SOURCE", 5)
    paper(OVERVIEW, [para(words(f"p{n}x", 12)) for n in range(5)])
    index(*((OVERVIEW, n, words(f"p{n}x", 12)) for n in (4, 2, 0, 1)))
    _, found = semantic_papers(QUERY, 1)
    assert [p["index"] for p in found[OVERVIEW]] == [4, 2, 0]


def test_no_passage_is_shown_twice(index):
    paper(OVERVIEW, [para(words("p", 20))])
    index((OVERVIEW, 0, words("p", 12)), (OVERVIEW, 1, words("p", 20)))
    _, found = semantic_papers(QUERY, 1)
    assert [p["index"] for p in found[OVERVIEW]] == [0]


def test_a_chunk_traces_to_the_passage_sharing_the_most_runs(index):
    first, second = words("a", 11), words("b", 14)
    paper(OVERVIEW, [para(first), para(second.upper(), page=7)])
    index((OVERVIEW, 0, f"{first}, {second}."))
    _, found = semantic_papers(QUERY, 1)
    (shown,) = found[OVERVIEW]
    assert (shown["kind"], shown["index"], shown["page"]) == ("passage", 1, 7)
    assert shown["pickable"] is True


def test_a_tie_goes_to_the_earlier_passage(index):
    paper(OVERVIEW, [para("x"), para(words("a", 12)), para(words("a", 12))])
    index((OVERVIEW, 0, words("a", 12)))
    _, found = semantic_papers(QUERY, 1)
    assert found[OVERVIEW][0]["index"] == 1


@pytest.fixture
def untraced(index):
    said = words("a", 9)
    paper(OVERVIEW, [para(said)], text=f"{said} and more")
    index((OVERVIEW, 0, f"{said} and more"))
    return build_query_run(QUERY, semantic=True)


def test_four_shared_runs_do_not_trace(untraced):
    (shown,) = untraced["papers"][0]["passages"]
    assert (shown["kind"], shown["index"], shown["page"]) == ("chunk", 0, None)
    assert shown["pickable"] is False
    assert shown["text"] == f"{words('a', 9)} and more"


def test_an_untraced_chunk_is_read_again_from_the_papers_text(untraced):
    assert papers_of(QUERY, refs_of(untraced)) == untraced["papers"]


def test_an_untraced_chunk_whose_text_changed_is_refused(untraced):
    paper(OVERVIEW, [para("new")], text="new text")
    with pytest.raises(Conflict, match=CHANGED):
        resolve(QUERY, refs_of(untraced))


def test_a_chunk_of_a_paper_that_left_is_not_found(untraced):
    (held,) = refs_of(untraced)
    with pytest.raises(NotFound, match=FACTORY):
        resolve(QUERY, [{**held, "citekey": FACTORY}])


def test_a_chunk_of_a_paper_whose_text_is_gone_is_refused(untraced):
    (config.PARSED_DIR / f"{OVERVIEW}.txt").unlink()
    with pytest.raises(Conflict, match=CHANGED):
        resolve(QUERY, refs_of(untraced))


def test_a_paper_with_no_numbered_passages_shows_the_chunk(index):
    paper(OVERVIEW, text=words("a", 30))
    index((OVERVIEW, 0, words("a", 30)))
    _, found = semantic_papers(QUERY, 1)
    assert [p["kind"] for p in found[OVERVIEW]] == ["chunk"]


def test_a_chunk_of_a_paper_the_ledger_lost_is_left_out(index):
    paper(OVERVIEW, [para(words("a", 12))])
    index((INTEROP, 0, words("a", 12)), (OVERVIEW, 0, words("a", 12)))
    ranked, _ = semantic_papers(QUERY, 1)
    assert ranked == [OVERVIEW]


@pytest.mark.parametrize("rerank", [True, False])
def test_the_payload_names_a_semantic_search(index, monkeypatch, rerank):
    paper(ANOMALY, [para(words("a", 12))], title="Anomaly")
    index((ANOMALY, 0, words("a", 12)))
    monkeypatch.setattr(config, "RERANK", rerank)
    monkeypatch.setattr("chitragupta.core.corpus.enrich._rerank.rerank", lambda _query, hits: hits)
    found = build_query_run(QUERY, semantic=True)
    assert (found["mode"], found["terms"], found["reranked"]) == ("semantic", [], rerank)
    assert (found["papers"][0]["title"], found["reason"]) == ("Anomaly", None)


def test_nothing_found_says_so(index):
    paper(OVERVIEW, [para("text")])
    index()
    found = build_query_run(QUERY, semantic=True)
    assert (found["papers"], found["reason"]) == ([], "The corpus returned nothing for this query.")


def test_a_blank_query_opens_nothing(index, monkeypatch):
    paper(OVERVIEW, [para("text")])
    monkeypatch.setattr(embed_index, "search", None)
    assert build_query_run("  ", semantic=True)["papers"] == []


def test_state_opens_no_index(enriched, monkeypatch):
    class Fails(types.ModuleType):
        def __getattr__(self, name):
            raise AssertionError(f"{name} was used")

    config.CHROMA_DIR.mkdir(parents=True)
    for name in ("chromadb", "sentence_transformers"):
        module = Fails(name)
        module.__spec__ = object()
        monkeypatch.setitem(sys.modules, name, module)
    assert semantic_state() == {"available": True, "reason": None}


@pytest.mark.parametrize("missing", ["chromadb", "sentence_transformers"])
def test_missing_packages_have_their_own_reason(enriched, monkeypatch, missing):
    config.CHROMA_DIR.mkdir(parents=True)
    paper(OVERVIEW, [para("text")])
    monkeypatch.setitem(sys.modules, missing, None)
    reason = _semantic.NO_PACKAGES.format(remedy=install.enrich_remedy())
    assert semantic_state() == {"available": False, "reason": reason}
    with pytest.raises(NotFound) as exc:
        build_query_run(QUERY, semantic=True)
    assert str(exc.value) == reason


def test_a_missing_index_has_its_own_reason(enriched):
    paper(OVERVIEW, [para("text")])
    assert semantic_state() == {"available": False, "reason": _semantic.NO_INDEX}
    with pytest.raises(NotFound) as exc:
        build_query_run(QUERY, semantic=True)
    assert str(exc.value) == _semantic.NO_INDEX


def test_an_index_of_another_model_is_refused_by_the_search(index, monkeypatch):
    paper(OVERVIEW, [para("text")])
    index()
    monkeypatch.setattr(config, "EMBEDDING_MODEL", "another/model")
    assert semantic_state()["available"] is True
    with pytest.raises(NotFound) as exc:
        build_query_run(QUERY, semantic=True)
    assert str(exc.value) == _semantic.NO_COLLECTION


def test_packages_that_are_there_but_do_not_import_are_refused(index, monkeypatch):
    paper(OVERVIEW, [para("text")])
    monkeypatch.setattr("chitragupta.core.overlap_chroma.optional_stack", lambda: None)
    with pytest.raises(NotFound, match="Semantic search needs the enrich packages"):
        build_query_run(QUERY, semantic=True)


def test_no_ledger_is_refused_before_the_models_load(index, monkeypatch):
    monkeypatch.setattr(embed_index, "search", None)
    assert not config.LEDGER_PATH.exists()
    with pytest.raises(NoLedger):
        build_query_run(QUERY, semantic=True)


def test_a_model_that_will_not_load_is_a_refusal_with_its_own_words(index, monkeypatch):
    def fails(*_args, **_kwargs):
        raise RuntimeError("the cross-encoder could not be loaded")

    paper(OVERVIEW, [para("text")])
    monkeypatch.setattr(embed_index, "search", fails)
    with pytest.raises(ToolMissing, match="cross-encoder could not be loaded"):
        build_query_run(QUERY, semantic=True)


def test_a_bibliography_entry_is_never_a_passage(index):
    entry = words("cited", 12)
    paper(
        OVERVIEW,
        [
            para("a study"),
            para("References", label="section_header"),
            {"text": entry, "label": "list_item", "page": 9},
        ],
    )
    index((OVERVIEW, 0, entry))
    _, found = semantic_papers(QUERY, 1)
    assert [(p["kind"], p["pickable"]) for p in found[OVERVIEW]] == [("chunk", False)]
