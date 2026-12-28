import io
import json
import re
from pathlib import Path

import pytest

from chitragupta.cli import draft
from chitragupta.cli.draft._query_render import render_run, render_show
from chitragupta.core import config
from chitragupta.core.draft.query import _store, build_query_run
from tests.cli._same_dict import assert_same_dict
from tests.core.draft.query_kit import FACTORY, INTEROP, OVERVIEW, collect, para, paper
from tests.fixed_day import DAY, fix_moment


@pytest.fixture
def corpus(isolated_config):
    paper(OVERVIEW, [para("a stale twin state", page=4)], title="Overview", year="2024")
    paper(FACTORY, text="a stale twin", title="Factory", year=None)


def test_the_text_shows_each_paper_then_its_numbered_passages(corpus, capsys):
    assert draft.main(["query", "run", "stale twin state"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[:2] == ["Overview", f"  {OVERVIEW} (2024)"]
    assert lines[2].startswith("  [1] p.4  a stale twin state substrate0")
    assert lines[4:6] == ["Factory", f"  {FACTORY}"]
    assert lines[6] == "  [2] p.?  Factory a stale twin"
    assert lines[-1] == "2 paper(s), ranked by keywords (BM25)."


def test_json_prints_the_payload(corpus, capsys):
    assert draft.main(["query", "run", "stale twin", "--k", "1", "--json"]) == 0
    found = json.loads(capsys.readouterr().out)
    assert found["verb"] == "draft query run"
    assert found["k"] == 1
    assert len(found["papers"]) == 1


def test_the_text_is_rendered_from_the_printed_document(corpus, capsys):
    assert_same_dict("draft query run", ["stale twin"], capsys)


def test_an_empty_result_says_why(corpus, capsys):
    assert draft.main(["query", "run", "zymurgy"]) == 0
    assert capsys.readouterr().out == "The corpus returned nothing for this query.\n"


def test_papers_with_no_text_are_counted(corpus, capsys):
    (config.PARSED_DIR / f"{FACTORY}.txt").unlink()
    draft.main(["query", "run", "stale twin"])
    assert "1 parsed paper(s) could not be searched" in capsys.readouterr().out


@pytest.mark.parametrize("k", ["0", "-1", "x"])
def test_k_counts_from_one(corpus, capsys, k):
    with pytest.raises(SystemExit) as exc:
        draft.main(["query", "run", "stale", "--k", k])
    assert exc.value.code == 2
    assert "--k" in capsys.readouterr().err


def test_no_ledger_is_one_line(isolated_config, capsys):
    assert draft.main(["query", "run", "stale"]) == 1
    assert "corpus sync" in capsys.readouterr().err


@pytest.mark.parametrize(
    "mode, reranked, said",
    [
        ("keyword", False, "keywords (BM25)"),
        ("semantic", False, "meaning"),
        ("semantic", True, "meaning, then reranked"),
    ],
)
def test_the_last_line_names_the_ranking(corpus, mode, reranked, said):
    payload = {**build_query_run("stale twin"), "mode": mode, "reranked": reranked}
    assert render_run(payload).endswith(f"2 paper(s), ranked by {said}.\n")


def test_semantic_without_an_index_is_refused_not_answered_by_keywords(corpus, capsys):
    assert draft.main(["query", "run", "stale twin", "--semantic"]) == 1
    printed = capsys.readouterr()
    assert printed.out == ""
    assert "Semantic search" in printed.err


def test_prompt_prints_the_prompt_after_the_results(corpus, capsys):
    draft.main(["query", "run", "stale twin", "--prompt"])
    printed = capsys.readouterr().out
    assert printed.index("ranked by") < printed.index("under 200 words")
    assert printed.endswith("\n")


@pytest.fixture
def saved(corpus, capsys, monkeypatch):
    fix_moment(monkeypatch, _store)
    held = build_query_run("stale twin", save=True)["saved"]
    capsys.readouterr()
    return held


def typed(monkeypatch, text):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))


def test_save_names_the_saved_query(corpus, capsys):
    draft.main(["query", "run", "stale twin", "--save"])
    last = capsys.readouterr().out.splitlines()[-1]
    assert re.fullmatch(r"Saved as \d{8}-stale-twin-[0-9a-f]{6}", last)


def test_list_shows_a_line_per_query_and_what_changed(saved, capsys, monkeypatch):
    typed(monkeypatch, "Twins drift.")
    draft.main(["query", "summary", saved])
    paper(OVERVIEW, [para("new")])
    (config.QUERIES_DIR / "20261223-broken-0a1b2c.json").write_text("x", encoding="utf-8")
    later = config.QUERIES_DIR / "20271223-later-0a1b2c.json"
    later.write_text('{"v": 2}', encoding="utf-8")
    capsys.readouterr()
    assert_same_dict("draft query list", [], capsys)
    draft.main(["query", "list"])
    out = capsys.readouterr().out
    assert f"{saved}\n  stale twin\n  {DAY}, keyword, 2 paper(s), 2 passage(s), summary" in out
    assert "corpus changed since" in out
    assert "20261223-broken-0a1b2c\n  damaged: it can only be deleted\n" in out
    assert "20271223-later-0a1b2c\n  written by a later version of chitragupta" in out


def test_list_says_when_there_is_nothing(corpus, capsys):
    draft.main(["query", "list"])
    assert capsys.readouterr().out == "No saved queries.\n"


def test_list_find_filters(saved, capsys):
    draft.main(["query", "list", "--find", "zymurgy"])
    assert capsys.readouterr().out == "No saved queries.\n"


def test_show_prints_the_numbers_send_takes(saved, capsys):
    document = assert_same_dict("draft query show", [saved], capsys)
    draft.main(["query", "show", saved])
    out = capsys.readouterr().out
    assert out.startswith(f"stale twin\n  {saved}, saved {document['saved_at'][:10]}, keyword\n")
    assert "  [1] p.?  Factory a stale twin" in out
    assert "  [2] p.4  a stale twin state" in out
    assert "Summary" not in out


def test_show_prints_the_summary_and_that_the_corpus_changed(saved, capsys, monkeypatch):
    typed(monkeypatch, f"Twins drift [@{INTEROP}]. " + "word " * 200)
    draft.main(["query", "summary", saved])
    paper(OVERVIEW, [para("new")])
    capsys.readouterr()
    draft.main(["query", "show", saved])
    out = capsys.readouterr().out
    assert "The corpus has changed since, so the results and summary may be out of date." in out
    assert "Summary written by the agent\nTwins drift" in out
    assert f"Cites papers it was not given: {INTEROP}" in out
    assert "Longer than 200 words (202)" in out


def test_show_copy_prints_only_the_copied_text(saved, capsys):
    draft.main(["query", "show", saved, "--copy"])
    assert capsys.readouterr().out.startswith("Query: stale twin\nKeyword search, ")


def test_words_sets_the_length_asked_for_and_checked(saved, capsys, monkeypatch):
    draft.main(["query", "run", "stale twin", "--prompt", "--words", "350"])
    assert "under 350 words" in capsys.readouterr().out
    typed(monkeypatch, "word " * 101)
    draft.main(["query", "summary", saved, "--words", "100"])
    assert "Longer than 100 words (101)" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [["--prompt", "--words", "49"], ["--words", "300"]])
def test_words_it_cannot_use_exit_2(corpus, capsys, argv):
    assert draft.main(["query", "run", "stale twin", *argv]) == 2
    assert "--words" in capsys.readouterr().err


def test_summary_is_read_from_stdin(saved, capsys, monkeypatch):
    typed(monkeypatch, "Twins drift.")
    assert draft.main(["query", "summary", saved, "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["summary"]["text"] == "Twins drift."
    assert render_show(document).count("Summary written by the agent") == 1


def test_the_summary_text_is_rendered_from_the_printed_document(saved, capsys, monkeypatch):
    typed(monkeypatch, "Twins drift.")
    monkeypatch.setattr("chitragupta.core.draft.query._store.now", lambda: "2026-12-23T10:00:00Z")
    document = assert_same_dict(
        "draft query summary", [saved], capsys, between=lambda: typed(monkeypatch, "Twins drift.")
    )
    assert document["summary"]["text"] == "Twins drift."


def test_delete_says_what_it_deleted(saved, capsys):
    held = (config.QUERIES_DIR / f"{saved}.json").read_text(encoding="utf-8")

    def again():
        (config.QUERIES_DIR / f"{saved}.json").write_text(held, encoding="utf-8")

    assert_same_dict("draft query delete", [saved], capsys, between=again)
    assert draft.main(["query", "delete", saved]) == 1
    assert "There is no saved query" in capsys.readouterr().err
    again()
    draft.main(["query", "delete", saved])
    assert capsys.readouterr().out == f"deleted {saved}\n"


def test_a_bad_id_exits_2(corpus, capsys):
    assert draft.main(["query", "show", "../x"]) == 2
    assert "not the id of a saved query" in capsys.readouterr().err


@pytest.fixture
def sendable(drafted, capsys):
    records = [para("harbour tidal crane", page=4)]
    paper(OVERVIEW, records, docling=records, title="Overview")
    held = build_query_run("harbour crane", save=True)["saved"]
    capsys.readouterr()
    return [held, "--draft", str(drafted), "--heading", "5. Gaps"]


def test_send_shows_the_lines_and_apply_writes_them(sendable, capsys):
    document = assert_same_dict("draft query send", [*sendable, "--passages", "1"], capsys)
    outline = Path(config.DOSSIERS_DIR.parent.parent) / document["outline"]
    draft.main(["query", "send", *sendable, "--passages", "1"])
    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"Would add to 5. Gaps in {document['outline']}:"
    assert "\n  - harbour crane\n  - `sample_dt_overview_2024`, p. 4: harbour tidal crane" in out
    assert "There is no outline yet, so it is built from the draft's headings first." in out
    assert "--apply writes it." in out
    draft.main(["query", "send", *sendable, "--passages", "1", "--apply"])
    assert capsys.readouterr().out.startswith("Added to 5. Gaps in ")
    draft.main(["query", "send", *sendable, "--apply"])
    assert capsys.readouterr().out == "Already there. Nothing was added.\n"
    assert outline.name == "outline.md"


@pytest.mark.parametrize("missing", ["--draft", "--heading"])
def test_send_needs_a_draft_and_a_heading(sendable, capsys, missing):
    at = sendable.index(missing)
    with pytest.raises(SystemExit) as exc:
        draft.main(["query", "send", *sendable[:at], *sendable[at + 2 :]])
    assert exc.value.code == 2


def test_a_collection_is_named_in_every_text(corpus, capsys):
    collect(twins=[OVERVIEW])
    assert draft.main(["query", "run", "stale twin", "--collection", "twins", "--save"]) == 0
    out = capsys.readouterr().out
    assert "1 paper(s) in Digital Twins, ranked by keywords (BM25)." in out
    held = out.splitlines()[-1].removeprefix("Saved as ")
    draft.main(["query", "list"])
    assert "keyword in Digital Twins, 1 paper(s)" in capsys.readouterr().out
    draft.main(["query", "show", held])
    assert ", keyword in Digital Twins\n" in capsys.readouterr().out


def test_an_unknown_collection_exits_2(corpus, capsys):
    assert draft.main(["query", "run", "stale twin", "--collection", "nowhere"]) == 2
    assert "no collection 'nowhere'" in capsys.readouterr().err
