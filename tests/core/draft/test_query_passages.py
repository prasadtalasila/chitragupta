import pytest

from chitragupta.core.draft.dossier._picks import CHANGED, chosen
from chitragupta.core.draft.paper_passages import paper_passages, passage_digest
from chitragupta.core.draft.query._passages import best_passages, resolve
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from tests.core.draft.query_kit import FACTORY, OVERVIEW, para, paper, ref

QUERY = "stale twin state"
TERMS = ["stale", "twin", "state"]


def best(*keys):
    return best_passages(list(keys), TERMS, QUERY)


def test_a_passage_is_numbered_as_the_reader_numbers_it(isolated_config):
    first, second = para("nothing to see"), para("a stale twin state", page=4)
    paper(OVERVIEW, [second, first], docling=[first, para("another opening"), second])
    (shown,) = best(OVERVIEW)[OVERVIEW]
    assert (shown["index"], shown["page"], shown["pickable"]) == (2, 4, True)
    assert paper_passages(OVERVIEW)["passages"][shown["index"]]["text"] == shown["text"]
    assert chosen(OVERVIEW, shown["index"], shown["digest"]).page == 4


def test_at_most_three_passages_a_paper_best_first(isolated_config):
    paper(
        OVERVIEW,
        [
            para("stale"),
            para("stale twin"),
            para("stale twin state"),
            para("twin"),
            para("stale twin state stale twin state"),
        ],
    )
    assert [p["index"] for p in best(OVERVIEW)[OVERVIEW]] == [4, 2, 1]


def test_a_tie_goes_to_the_earlier_passage(isolated_config):
    paper(OVERVIEW, [para("stale twin"), para("stale twin")])
    assert [p["index"] for p in best(OVERVIEW)[OVERVIEW]] == [0, 1]


def test_numbers_run_over_the_whole_result(isolated_config):
    paper(OVERVIEW, [para("stale twin"), para("stale")])
    paper(FACTORY, [para("twin state")])
    found = best(FACTORY, OVERVIEW)
    assert list(found) == [FACTORY, OVERVIEW]
    assert [p["number"] for shown in found.values() for p in shown] == [1, 2, 3]


def test_a_bibliography_entry_is_never_a_passage(isolated_config):
    paper(
        OVERVIEW,
        [
            para("a stale twin state"),
            para("References", label="section_header"),
            para("stale twin state stale twin state"),
        ],
    )
    assert [p["index"] for p in best(OVERVIEW)[OVERVIEW]] == [0]


def test_a_paper_without_a_sidecar_shows_windows_that_cannot_be_picked(isolated_config):
    paper(OVERVIEW, text="padding " * 40 + "a stale twin state")
    (shown,) = best(OVERVIEW)[OVERVIEW]
    assert (shown["kind"], shown["index"]) == ("window", 0)
    assert shown["page"] is None
    assert shown["pickable"] is False
    assert "a stale twin state" in shown["text"]


def test_a_ranked_paper_with_no_passage_match_still_shows_its_windows(isolated_config):
    paper(OVERVIEW, [para("nothing to see")], title="Stale Twin State")
    (shown,) = best(OVERVIEW)[OVERVIEW]
    assert shown["kind"] == "window"
    assert "Stale Twin State" in shown["text"]


@pytest.mark.parametrize("records", [[para("a stale twin state", page=3)], None])
def test_resolve_reads_the_text_again(isolated_config, records):
    paper(OVERVIEW, records, text="a stale twin state")
    shown = best(OVERVIEW)[OVERVIEW]
    assert resolve(QUERY, [ref(p) for p in shown]) == shown


def test_resolve_numbers_what_it_was_given(isolated_config):
    paper(OVERVIEW, [para("stale twin"), para("stale")])
    second = best(OVERVIEW)[OVERVIEW][1]
    assert resolve(QUERY, [ref(second)])[0]["number"] == 1


@pytest.mark.parametrize("records", [[para("a stale twin state")], None])
def test_resolve_refuses_a_changed_digest(isolated_config, records):
    paper(OVERVIEW, records, text="a stale twin state")
    held = [ref(p) for p in best(OVERVIEW)[OVERVIEW]]
    changed = None if records is None else [para("a stale twin state, revised")]
    paper(OVERVIEW, changed, text="a stale twin state, revised")
    with pytest.raises(Conflict, match=CHANGED):
        resolve(QUERY, held)


@pytest.mark.parametrize("index", [-1, 5])
@pytest.mark.parametrize("kind", ["passage", "window"])
def test_resolve_refuses_a_passage_that_is_gone(isolated_config, kind, index):
    paper(OVERVIEW, [para("a stale twin state")])
    held = ref(best(OVERVIEW)[OVERVIEW][0])
    with pytest.raises(Conflict, match=CHANGED):
        resolve(QUERY, [{**held, "kind": kind, "index": index}])


def test_a_page_of_a_paper_without_a_sidecar_is_no_passage(isolated_config):
    paper(OVERVIEW, text="a stale twin state")
    held = ref(best(OVERVIEW)[OVERVIEW][0])
    page = paper_passages(OVERVIEW)["passages"][0]
    assert page["text"] == "a stale twin state"
    with pytest.raises(Conflict, match=CHANGED):
        resolve(QUERY, [{**held, "kind": "passage", "digest": passage_digest(page["text"])}])


@pytest.mark.parametrize("kind", ["passage", "window"])
def test_a_paper_that_left_the_corpus_is_not_found(isolated_config, kind):
    paper(OVERVIEW, [para("a stale twin state")])
    held = {"citekey": FACTORY, "kind": kind, "index": 0, "digest": "0" * 64}
    with pytest.raises(NotFound, match=FACTORY):
        resolve(QUERY, [held])


def test_an_unusable_citekey_is_refused(isolated_config):
    paper(OVERVIEW, [para("a stale twin state")])
    held = {"citekey": "../outside", "kind": "passage", "index": 0, "digest": "0" * 64}
    with pytest.raises(UsageRefused, match="not a usable citekey"):
        resolve(QUERY, [held])
