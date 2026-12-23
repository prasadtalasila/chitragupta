import os

import pytest

from chitragupta.core import config
from chitragupta.core.draft.query import _changed
from chitragupta.core.draft.query._changed import corpus_digest
from tests._ledger_items import add_item, plant_sidecar
from tests.core.draft.query_kit import FACTORY, OVERVIEW, SYNC, para, paper


@pytest.fixture
def corpus(isolated_config):
    paper(OVERVIEW, [para("one")])
    paper(SYNC, text="two")
    return corpus_digest("keyword")


def test_an_unchanged_corpus_gives_the_same_digest(corpus):
    assert corpus_digest("keyword") == corpus


def test_a_new_mtime_does_not_change_it(corpus):
    os.utime(config.PARSED_DIR / f"{SYNC}.txt", (1, 1))
    assert corpus_digest("keyword") == corpus


@pytest.mark.parametrize(
    "change",
    [
        lambda: paper(SYNC, text="too"),
        lambda: paper(FACTORY, text="three"),
        lambda: paper(OVERVIEW, [para("won")], text=f"{para('one')['text']}"),
        lambda: plant_sidecar(OVERVIEW, [para("one")], docling=True),
        lambda: (config.PARSED_DIR / f"{SYNC}.txt").unlink(),
    ],
)
def test_a_changed_corpus_changes_it(corpus, change):
    change()
    assert corpus_digest("keyword") != corpus


def test_a_paper_with_no_parsed_text_has_a_digest(corpus):
    add_item(FACTORY)
    assert corpus_digest("keyword") != corpus


def test_a_paper_that_is_not_parsed_does_not_count(corpus):
    from chitragupta.core.corpus import ledger

    add_item(FACTORY)
    with ledger.connection() as con:
        con.execute("UPDATE items SET status = 'discovered' WHERE citekey = ?", (FACTORY,))
        con.commit()
    assert corpus_digest("keyword") == corpus


def test_the_embedding_model_counts_for_a_semantic_query_only(corpus, monkeypatch):
    semantic = corpus_digest("semantic")
    assert semantic != corpus
    monkeypatch.setattr(config, "EMBEDDING_MODEL", "another/model")
    assert corpus_digest("semantic") != semantic
    assert corpus_digest("keyword") == corpus


def test_a_file_that_has_not_changed_is_not_read_twice(corpus, monkeypatch):
    read = []
    real = _changed._digest

    def counted(path):
        read.append(path.name)
        return real(path)

    monkeypatch.setattr(_changed, "_digest", counted)
    corpus_digest("keyword")
    assert read == []
    paper(SYNC, text="longer than before")
    corpus_digest("keyword")
    assert read == [f"{SYNC}.txt"]
