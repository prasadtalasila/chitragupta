import json
import shutil
from pathlib import Path

import pytest

from chitragupta.core import (
    config,
    ledger_paths,
    overlap_index,
    overlap_index_corpus,
    overlap_index_doc,
    review,
)
from chitragupta.core.draft import dossier
from chitragupta.core.draft.paper_passages import passage_digest
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import (
    _sources_cards,
    _verbatim_run,
    overlap_embed,
    verbatim_cards,
    verbatim_check,
)
from chitragupta.core.review.agenda._items_findings import verbatim_run_items
from chitragupta.core.review.agenda._sources import AidSource
from chitragupta.core.review.verbatim_check import _scan
from chitragupta.core.review.verbatim_check._scan_notes import _not_run_lines
from tests.conftest import accept_agenda_ids, content_draft

SAMPLE = Path(__file__).resolve().parents[3] / "docs/examples/sample-project/content"
SAMPLE_DRAFTS = ("survey.md", "staleness-tutorial.md", "staleness-chapter.md", "trust-chapter.tex")

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"

WORDS = (
    "alpha bexo gamov delka epsilo zenith etaro thelos iotara kappor "
    "lambdo muvex nurith xilon omikra pirov rhodan sigmar tauric upsil"
).split()
RESTATED = "quartz ember lantern harbor willow summit pebble orchard meadow glacier thistle canyon"
NEAR = " ".join(word if n % 2 else f"z{n}" for n, word in enumerate(WORDS[:12], 1))


def words(first, last):
    return " ".join(WORDS[first - 1 : last])


RUN = words(1, 12)


def written(text, name="d.md"):
    draft = content_draft(config, f"drafts/{name}")
    draft.write_text(text, encoding="utf-8")
    return draft


def cards_of(draft):
    return verbatim_cards.build_verbatim_cards(draft)["cards"]


def restated(text, passage=RESTATED, **over):
    at = text.index(passage)
    return {
        "id": "aaaaaaaaaaaa",
        "citekey": OVERVIEW,
        "page": 1,
        "end_page": 1,
        "tier": "embedding",
        "span_words": 12,
        "matched_words": 10,
        "start": 0,
        "line": text.count("\n", 0, at) + 1,
        "paragraph": 1,
        "end_paragraph": 1,
        "char_start": at,
        "char_end": at + len(passage),
        "draft_text": passage,
        "fragment": passage,
        "context": passage,
        "cites_source": False,
        "quoted": False,
        "score": 0.512,
        "source_text": "Quartz ember, lantern haven; willow summit.",
        "names": False,
        "aligned_citekeys": [OVERVIEW],
        "severity": "short",
    } | over


def file_report(draft, findings, **over):
    report = {"min_run": 8, "gap": 1, "tiers_not_run": [], "findings": findings} | over
    path = review.report_path(draft, "verbatim", "json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report), encoding="utf-8")


def text_at(text, span):
    lines = text.split("\n")
    assert span["from_line"] == span["to_line"]
    return lines[span["from_line"] - 1][span["from_col"] : span["to_col"]]


class TestTheCard:
    def test_a_copied_run_is_a_card(self, paper):
        paper(OVERVIEW, RUN)
        text = f"# Twins\n\nSome say \N{BRAIN} {RUN}. [@{OVERVIEW}]\n"
        draft = written(text)
        payload = verbatim_cards.build_verbatim_cards(draft)
        [card] = payload["cards"]
        assert text_at(text, card["span"]) == RUN
        assert card["line"] == card["span"]["from_line"] == 3
        assert (card["kind"], card["state"], card["score"]) == ("copied", "open", None)
        assert (card["citekey"], card["page"], card["end_page"]) == (OVERVIEW, 1, 1)
        assert (card["cites_source"], card["quoted"], card["matched_words"]) == (True, False, 12)
        assert card["draft"] == [{"text": RUN, "mark": "none"}]
        assert card["source"] is None
        assert card["quote"] == {"match": RUN, "text": f'"{RUN}"'}
        assert card["id"] == verbatim_check.finding_id(OVERVIEW, 1, RUN)
        assert payload["verb"] == "review verbatim-cards"
        assert payload["aid"] == "verbatim"
        assert payload["fingerprint"] == fingerprint([draft])
        assert (payload["note"], payload["latex"], payload["scan_running"]) == (None, False, False)

    def test_a_near_copy_marks_both_sides(self, paper):
        paper(OVERVIEW, RUN.title())
        [card] = cards_of(written(f"Here {NEAR}.\n"))
        assert card["kind"] == "near copy"
        assert card["quote"] is None
        assert {"text": "z2", "mark": "changed"} in card["draft"]
        assert {"text": "Bexo", "mark": "changed"} in card["source"]
        assert {"text": "Alpha ", "mark": "none"} == card["source"][0]

    def test_a_run_with_a_word_changed_is_a_near_copy(self, paper):
        paper(OVERVIEW, words(1, 20))
        text = words(1, 20).replace("iotara", "other")
        [card] = cards_of(written(f"Some say {text} [@{OVERVIEW}].\n"))
        assert (card["kind"], card["matched_words"]) == ("near copy", 19)
        assert (card["source"], card["quote"]) == (None, None)
        assert card["draft"] == [{"text": text, "mark": "none"}]

    def test_a_symbol_the_draft_left_out_stops_the_quotation(self, paper):
        paper(OVERVIEW, f"{words(1, 6)} \N{NOT EQUAL TO} {words(7, 12)}")
        [card] = cards_of(written(f"Some say {RUN} [@{OVERVIEW}].\n"))
        assert (card["kind"], card["quote"]) == ("copied", None)
        assert card["passage"] is not None

    def test_a_latex_draft_says_so(self, paper):
        paper(OVERVIEW, RUN)
        draft = written(f"Some say {RUN} \\citep{{{OVERVIEW}}}.\n", "d.tex")
        payload = verbatim_cards.build_verbatim_cards(draft)
        assert payload["latex"] is True
        assert payload["cards"][0]["quote"]["text"] == f"``{RUN}''"

    def test_cards_are_in_draft_order(self, paper):
        paper(OVERVIEW, f"{words(1, 8)} zz {words(9, 20)}")
        text = f"First {words(1, 8)} one.\n\nThen {RESTATED} two.\n\nLast {words(9, 20)} three.\n"
        draft = written(text)
        file_report(draft, [restated(text)])
        assert [card["line"] for card in cards_of(draft)] == [1, 3, 5]

    def test_crlf_lines_keep_a_restated_card(self, paper):
        paper(OVERVIEW, RUN)
        text = f"Some words.\n\nThen {RESTATED.replace('pebble ', 'pebble' + chr(10))} two.\n"
        draft = written(text)
        file_report(draft, [restated(text, text[text.index("quartz") : text.index(" two")])])
        draft.write_bytes(text.replace("\n", "\r\n").encode())
        [card] = cards_of(draft)
        assert (card["span"]["from_line"], card["span"]["to_line"]) == (3, 4)


class TestOneCardPerPassage:
    def test_contained_runs_make_one_card(self, paper):
        paper(OVERVIEW, words(1, 16))
        paper(SYNC, f"page one\f{words(3, 12)}")
        draft = written(f"# Twins\n\nSome say {words(1, 16)}.\n")
        [card] = cards_of(draft)
        assert (card["citekey"], card["matched_words"]) == (OVERVIEW, 16)
        assert card["also"] == [{"citekey": SYNC, "page": 2, "end_page": 2}]
        ids = {i.id for i in agenda_items(draft, _scan.scan_findings(draft)[0])}
        assert len(ids) == 2
        assert set(card["agenda_ids"]) == ids

    def test_overlap_without_containment_is_two(self, paper):
        paper(OVERVIEW, words(1, 12))
        paper(SYNC, words(5, 20))
        cards = cards_of(written(f"Some say {words(1, 20)}.\n"))
        assert [(card["citekey"], card["also"]) for card in cards] == [(OVERVIEW, []), (SYNC, [])]

    @pytest.mark.parametrize(
        ("cite", "shown", "other"),
        [
            (f" [@{SYNC}]", SYNC, OVERVIEW),
            ("", OVERVIEW, SYNC),
            (f" [@{SYNC}; @{OVERVIEW}]", OVERVIEW, SYNC),
        ],
    )
    def test_among_equals_the_cited_paper_is_shown(self, paper, cite, shown, other):
        paper(OVERVIEW, RUN)
        paper(SYNC, RUN)
        [card] = cards_of(written(f"Some say {RUN}{cite}.\n"))
        assert card["citekey"] == shown
        assert [also["citekey"] for also in card["also"]] == [other]

    def test_two_pages_of_one_paper_are_one_card(self, paper):
        paper(OVERVIEW, f"{RUN}\funrelated words\f{RUN}")
        [card] = cards_of(written(f"Some say {RUN}.\n"))
        assert card["page"] == 1
        assert card["also"] == [{"citekey": OVERVIEW, "page": 3, "end_page": 3}]
        assert len(card["agenda_ids"]) == 1

    def test_the_same_page_twice_is_listed_once(self, paper):
        paper(OVERVIEW, f"{words(1, 16)} apart {words(3, 12)}")
        [card] = cards_of(written(f"Some say {words(1, 16)}.\n"))
        assert card["also"] == []
        assert len(card["agenda_ids"]) == 2

    def test_the_same_words_twice_in_one_section_are_two_cards(self, paper):
        paper(OVERVIEW, RUN)
        draft = written(f"# Twins\n\nSome say {RUN}.\n\nOthers say {RUN}.\n")
        first, second = cards_of(draft)
        assert first["id"] == second["id"]
        assert first["agenda_ids"] == second["agenda_ids"]
        assert (first["line"], second["line"]) == (3, 5)


class TestState:
    @pytest.mark.parametrize(("cite", "state"), [("", "open"), (f" [@{OVERVIEW}]", "cited")])
    def test_restated_and_cited_is_cited(self, paper, cite, state):
        paper(OVERVIEW, RUN)
        text = f"Some words.\n\nThen {RESTATED}{cite}.\n"
        draft = written(text)
        file_report(draft, [restated(text)])
        [card] = cards_of(draft)
        assert (card["kind"], card["state"], card["score"]) == ("restated", state, 0.512)
        assert card["quote"] is None
        assert "".join(run["text"] for run in card["source"]) == restated(text)["source_text"]

    @pytest.mark.parametrize(
        ("cite", "source", "shown"),
        [("", False, False), (f" [@{OVERVIEW}]", True, True), (f" [@{SYNC}]", True, False)],
    )
    def test_whether_the_shown_paper_is_the_one_cited(self, paper, cite, source, shown):
        paper(OVERVIEW, words(1, 14))
        paper(SYNC, RUN)
        [card] = cards_of(written(f"Some say {words(1, 14)}{cite}.\n"))
        assert card["citekey"] == OVERVIEW
        assert (card["cites_source"], card["cites_shown"]) == (source, shown)

    def test_copied_and_cited_is_open(self, paper):
        paper(OVERVIEW, RUN)
        [card] = cards_of(written(f"Some say {RUN} [@{OVERVIEW}].\n"))
        assert (card["cites_source"], card["state"]) == (True, "open")

    def test_quoted_and_cited_has_no_card(self, paper):
        paper(OVERVIEW, RUN)
        assert cards_of(written(f'Some say "{RUN}" [@{OVERVIEW}].\n')) == []

    def test_quoted_and_uncited_is_open(self, paper):
        paper(OVERVIEW, RUN)
        [card] = cards_of(written(f'Some say "{RUN}".\n'))
        assert (card["quoted"], card["state"], card["quote"]) == (True, "open", None)

    def test_accepted_only_when_every_id_is_recorded(self, paper):
        paper(OVERVIEW, words(1, 16))
        paper(SYNC, words(3, 12))
        draft = written(f"Some say {words(1, 16)}.\n")
        ids = cards_of(draft)[0]["agenda_ids"]
        accept_agenda_ids(draft, ids[1:])
        [card] = cards_of(draft)
        assert (card["state"], card["accepted_ids"]) == ("open", ids[1:])
        accept_agenda_ids(draft, ids)
        [card] = cards_of(draft)
        assert (card["state"], card["accepted_ids"]) == ("accepted", ids)


def agenda_items(draft, findings):
    findings = [_scan.published(f) for f in findings]
    sections = dossier.sections(draft.read_text(encoding="utf-8"))
    return verbatim_run_items(AidSource(available=True, data={"findings": findings}), sections)


class TestAgendaIds:
    @pytest.mark.parametrize("name", SAMPLE_DRAFTS)
    def test_agenda_ids_are_the_agendas(self, paper, name):
        source = (SAMPLE / "drafts/dt-overview" / name).read_text(encoding="utf-8")
        lines = [line.split() for line in source.splitlines()]
        runs = [" ".join(line[:14]) for line in lines if len(line) >= 14]
        paper(OVERVIEW, " apart ".join(runs[::2]))
        paper(FACTORY, " apart ".join(runs[::3]))
        draft = content_draft(config, f"drafts/dt-overview/{name}")
        draft.write_text(source, encoding="utf-8")
        filed = review.report_path(draft, "verbatim", "json")
        filed.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(SAMPLE / "review/dt-overview" / filed.name, filed)

        verbatim_check.build_verbatim_scan(draft, write=True, lexical=True)

        report = json.loads(filed.read_text(encoding="utf-8"))
        items = verbatim_run_items(AidSource(available=True, data=report), dossier.sections(source))
        cards = cards_of(draft)
        assert cards
        assert {i for card in cards for i in card["agenda_ids"]} == {item.id for item in items}
        assert not any(card["needs_refile"] for card in cards)

    def test_needs_refile_until_the_filed_report_has_the_ids(self, paper):
        paper(OVERVIEW, RUN)
        draft = written(f"Some say {RUN}.\n")
        assert cards_of(draft)[0]["needs_refile"] is True
        file_report(draft, [])
        assert cards_of(draft)[0]["needs_refile"] is True
        verbatim_check.build_verbatim_scan(draft, write=True, lexical=True)
        assert cards_of(draft)[0]["needs_refile"] is False

    def test_a_filed_id_the_agenda_refuses_as_stale_needs_a_refile(self, paper):
        paper(OVERVIEW, RUN)
        draft = written(f"Some say {RUN}.\n")
        verbatim_check.build_verbatim_scan(draft, write=True, lexical=True)
        draft.write_text(f"Some say {RUN.replace('bexo ', 'bexo, ')}.\n", encoding="utf-8")
        assert cards_of(draft)[0]["needs_refile"] is True

    def test_a_report_without_a_findings_list_holds_no_ids(self, paper):
        paper(OVERVIEW, RUN)
        draft = written(f"Some say {RUN}.\n")
        file_report(draft, "gone")
        assert cards_of(draft)[0]["needs_refile"] is True


class TestRestatements:
    def test_an_older_report_still_makes_cards(self, paper):
        paper(OVERVIEW, RUN)
        text = f"Some words.\n\nThen {RESTATED} [@{OVERVIEW}].\n"
        draft = written(text)
        old = restated(text)
        for field in ("aligned_citekeys", "names", "source_text"):
            del old[field]
        file_report(draft, [old])
        [card] = cards_of(draft)
        assert (card["kind"], card["state"]) == ("restated", "cited")
        assert card["source"] is None
        assert card["passage"] is None
        assert card["draft"] == [{"text": RESTATED, "mark": "none"}]

    def test_a_reason_filed_without_partial_means_the_tier_did_not_run(self, paper):
        paper(OVERVIEW, RUN)
        draft = written(f"Some say {RUN}.\n")
        _verbatim_run.record(draft, 101.4)
        file_report(draft, [], tiers_not_run=[{"tier": "embedding", "reason": "none"}])
        payload = verbatim_cards.build_verbatim_cards(draft)
        assert len(payload["cards"]) == 1
        assert payload["restatements"]["run_at"] is None
        assert payload["restatements"]["not_run"] == [
            {"tier": "embedding", "reason": "none", "partial": False}
        ]

    def test_a_filed_finding_without_a_tier_is_no_restatement(self, paper):
        paper(OVERVIEW, RUN)
        text = f"Some say {RUN}.\n\nThen {RESTATED}.\n"
        draft = written(text)
        old = restated(text)
        del old["tier"]
        file_report(draft, [old])
        payload = verbatim_cards.build_verbatim_cards(draft)
        assert [card["kind"] for card in payload["cards"]] == ["copied"]
        assert payload["restatements"]["changed"] == 0

    def test_the_last_full_run_and_what_changed_since(self, paper):
        paper(OVERVIEW, RUN)
        text = f"Then {RESTATED}.\n"
        draft = written(text)
        partial = {"tier": "embedding", "reason": "one section", "partial": True}
        earlier = {"tier": "embedding", "reason": "older", "partial": True, "earlier": True}
        file_report(draft, [restated(text)], tiers_not_run=[partial, earlier])
        _verbatim_run.record(draft, 101.4)
        draft.write_text("Then nothing alike.\n", encoding="utf-8")
        payload = verbatim_cards.build_verbatim_cards(draft)
        assert payload["cards"] == []
        assert payload["restatements"] == {
            "run_at": _verbatim_run.last(draft)[0],
            "seconds": 101.4,
            "changed": 1,
            "not_run": [partial],
        }

    def test_what_changed_outlives_a_lexical_refile(self, paper):
        paper(OVERVIEW, RUN)
        second = " ".join(reversed(RESTATED.split()))
        text = f"Then {RESTATED}.\n\nAnd {second}.\n"
        draft = written(text)
        file_report(draft, [restated(text), restated(text, second, id="bbbbbbbbbbbb")])
        _verbatim_run.record(draft, 101.4)

        def changed():
            return verbatim_cards.build_verbatim_cards(draft)["restatements"]["changed"]

        assert changed() == 0
        draft.write_text(text.replace("Then quartz", "Then topaz"), encoding="utf-8")
        assert changed() == 1
        verbatim_check.build_verbatim_scan(draft, write=True, lexical=True)
        assert changed() == 1
        draft.write_text("Neither is left.\n", encoding="utf-8")
        assert changed() == 2

    @pytest.mark.parametrize("filed", [False, True])
    def test_a_report_without_restatements_has_no_run_date(self, paper, filed):
        paper(OVERVIEW, RUN)
        draft = written("Then nothing alike.\n")
        _verbatim_run.record(draft, 101.4)
        never = {"tier": "embedding", "reason": "no enrich stack", "partial": False}
        if filed:
            file_report(draft, [], tiers_not_run=[never])
        found = verbatim_cards.build_verbatim_cards(draft)["restatements"]
        assert (found["run_at"], found["seconds"]) == (None, 101.4)
        assert found["not_run"] == [never if filed else verbatim_cards.NEVER_RUN]

    def test_an_unsynced_project_has_no_cards_and_says_why(self, ledger_con):
        payload = verbatim_cards.build_verbatim_cards(written(f"Some say {RUN}.\n"))
        assert payload["cards"] == []
        [entry] = payload["restatements"]["not_run"]
        assert "has not been run for this draft" in entry["reason"]

    def test_the_filed_floor_is_used_and_never_its_limit(self, paper):
        paper(OVERVIEW, f"{words(1, 8)} apart {words(9, 20)}")
        draft = written(f"First {words(1, 8)}.\n\nThen some {words(9, 20)}.\n")
        assert len(cards_of(draft)) == 2
        file_report(draft, [], min_run=12, limit=0)
        assert [card["matched_words"] for card in cards_of(draft)] == [12]

    def test_a_floor_the_index_cannot_honour_is_refused(self, paper):
        paper(OVERVIEW, RUN)
        draft = written(f"Some say {RUN}.\n")
        file_report(draft, [], min_run=2)
        with pytest.raises(UsageRefused, match="min-run"):
            verbatim_cards.build_verbatim_cards(draft)


def test_a_digest_has_a_note_and_no_cards(paper):
    paper(OVERVIEW, RUN)
    draft = written(f"Some say {RUN}.\n")
    dossier.init(draft, "digest")
    payload = verbatim_cards.build_verbatim_cards(draft)
    assert payload["cards"] == []
    assert payload["note"] == "A review digest is copied source text by design: no cards."


@pytest.mark.parametrize(
    "filed, formats",
    [((), ["md"]), (("md", "pdf"), ["md", "pdf"]), (("json", "tex"), ["md", "tex"])],
)
def test_the_formats_are_the_ones_a_full_run_files_again(paper, filed, formats):
    draft = written(f"{words(1, 12)}.\n")
    for suffix in filed:
        path = review.report_path(draft, "verbatim", suffix)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
    assert verbatim_cards.build_verbatim_cards(draft)["formats"] == formats


def _snapshot(skip=None):
    return {
        path: (path.read_bytes(), path.stat().st_mtime_ns)
        for path in config.CONTENT_DIR.rglob("*")
        if path.is_file() and (skip is None or skip not in path.parents)
    }


def test_the_read_writes_nothing(paper):
    paper(OVERVIEW, RUN)
    text = f"Some say {RUN}.\n\nThen {RESTATED}.\n"
    draft = written(text)
    file_report(draft, [restated(text)])
    before = _snapshot()
    assert len(cards_of(draft)) == 2
    assert _snapshot(skip=config.OVERLAP_DIR) == before
    warm = _snapshot()
    cards_of(draft)
    assert _snapshot() == warm


def test_the_read_never_loads_the_embedder(paper, monkeypatch):
    def loaded(*_args, **_kwargs):
        raise AssertionError("the embedding tier was opened")

    monkeypatch.setattr(overlap_embed, "open_scope", loaded)
    paper(OVERVIEW, RUN)
    text = f"Some say {RUN}.\n\nThen {RESTATED}.\n"
    draft = written(text)
    file_report(draft, [restated(text)])
    assert [card["kind"] for card in cards_of(draft)] == ["copied", "restated"]


class TestPassage:
    def _pages(self, monkeypatch, pages):
        asked = []

        def passages(citekey):
            asked.append(citekey)
            return {"passages": [{"page": page, "text": text} for page, text in pages]}

        monkeypatch.setattr(_sources_cards, "paper_passages", passages)
        return asked

    def test_passage_holds_the_source_words(self, paper, monkeypatch):
        paper(OVERVIEW, f"{RUN}\f{words(13, 20)} {words(1, 4)}")
        holding = f"Before {RUN.upper()}, after."
        asked = self._pages(
            monkeypatch,
            [(1, words(1, 5)), (None, RUN), (1, holding), (2, RUN), (2, words(13, 20))],
        )
        draft = written(f"Some say {RUN}.\n\nThen {words(13, 20)}.\n")
        first, second = cards_of(draft)
        assert first["passage"] == {
            "page": 1,
            "text": None,
            "digest": passage_digest(holding),
            "index": 2,
            "count": 5,
        }
        assert second["passage"]["digest"] == passage_digest(words(13, 20))
        assert asked == [OVERVIEW]

    def test_among_equals_the_words_in_order_then_the_shortest_win(self, paper, monkeypatch):
        paper(OVERVIEW, RUN)
        scattered = " x ".join(reversed(RUN.split()))
        pages = [(1, scattered), (1, f"{RUN} and more"), (1, f"{RUN} end"), (1, f"{RUN} and so")]
        self._pages(monkeypatch, pages)
        [card] = cards_of(written(f"Some say {RUN}.\n"))
        assert card["passage"]["index"] == 2

    def test_the_words_are_found_where_the_paper_numbers_its_pages_otherwise(
        self, paper, monkeypatch
    ):
        paper(OVERVIEW, RUN)
        pages = [(9, RUN), (None, RUN), (1, f"{words(1, 7)} more"), (3, f"so {RUN}")]
        self._pages(monkeypatch, pages)
        [card] = cards_of(written(f"Some say {RUN}.\n"))
        assert (card["page"], card["passage"]["page"], card["passage"]["index"]) == (1, 3, 3)

    @pytest.mark.parametrize("others", [[], [(1, words(1, 11))]])
    def test_a_citation_inside_the_run_does_not_hide_its_passage(self, paper, monkeypatch, others):
        paper(OVERVIEW, RUN)
        long = f"Before it all {RUN} and a good deal more after."
        self._pages(monkeypatch, [*others, (2, long)])
        [card] = cards_of(written(f"Some {words(1, 6)} [@{OVERVIEW}] {words(7, 12)}.\n"))
        assert card["passage"]["digest"] == passage_digest(long)
        assert card["quote"] is None

    def test_the_fullest_passage_on_the_page_needs_half_the_words(self, paper, monkeypatch):
        paper(OVERVIEW, RUN)
        draft = written(f"Some say {RUN}.\n")
        self._pages(monkeypatch, [(1, words(1, 6)), (1, words(1, 8)), (2, words(1, 11))])
        assert cards_of(draft)[0]["passage"]["index"] == 1
        self._pages(monkeypatch, [(1, words(1, 5))])
        assert cards_of(draft)[0]["passage"] is None

    def test_a_passage_sharing_no_word_is_not_named(self, paper, monkeypatch):
        paper(OVERVIEW, RUN)
        self._pages(monkeypatch, [(1, "something else")])
        assert cards_of(written(f"Some say {RUN}.\n"))[0]["passage"] is None

    def test_a_paper_that_cannot_be_read_has_none(self, paper, monkeypatch):
        paper(OVERVIEW, RUN)
        text = f"Then {RESTATED}.\n"
        draft = written(text)
        file_report(draft, [restated(text, citekey=SYNC)])
        assert cards_of(draft)[0]["passage"] is None
        monkeypatch.setattr(config, "LEDGER_PATH", config.LEDGER_PATH.with_name("absent.sqlite"))
        assert cards_of(draft)[0]["passage"] is None

    def test_a_copy_with_no_readable_passage_cannot_be_quoted(self, paper, monkeypatch):
        paper(OVERVIEW, RUN)
        monkeypatch.setattr(_sources_cards.Papers, "shown", lambda *_args: [])
        [copied] = cards_of(written(f"Some say {RUN} [@{OVERVIEW}].\n", "e.md"))
        assert (copied["passage"], copied["quote"]) == (None, None)


def test_the_default_floor_is_the_indexes(paper):
    paper(OVERVIEW, RUN)
    assert cards_of(written(f"Some say {words(1, overlap_index.DEFAULT_N - 1)}.\n")) == []


class TestARebuildForATokenizerChange:
    def _an_index_of_the_old_tokenizer(self, paper, monkeypatch):
        paper(OVERVIEW, RUN)
        current = overlap_index_doc._TOKENIZER_VERSION
        for version in (2, current):
            monkeypatch.setattr(overlap_index_doc, "_TOKENIZER_VERSION", version)
            monkeypatch.setattr(overlap_index_corpus, "_DOC_TOKENIZER_VERSION", version)
            if version == 2:
                overlap_index.build_corpus_index()
        return written(f"Some say {RUN} [@{OVERVIEW}].\n")

    def test_the_cards_say_so_in_their_notes(self, paper, monkeypatch):
        draft = self._an_index_of_the_old_tokenizer(paper, monkeypatch)
        payload = verbatim_cards.build_verbatim_cards(draft)
        assert payload["notes"] == [overlap_index_corpus.REBUILDING]
        assert payload["cards"]

    def test_the_scan_says_so_in_its_notes(self, paper, monkeypatch):
        draft = self._an_index_of_the_old_tokenizer(paper, monkeypatch)
        assert overlap_index_corpus.REBUILDING in verbatim_check.build_verbatim_scan(draft)["notes"]


class TestSourcesWithoutParsedText:
    def _gone(self, ledger_con, *citekeys):
        for citekey in citekeys:
            [(path,)] = ledger_con.execute(
                "SELECT parsed_path FROM items WHERE citekey = ?", (citekey,)
            ).fetchall()
            ledger_paths.parsed_file(path).unlink()

    def _scan_lines(self, draft):
        scanned = verbatim_check.build_verbatim_scan(draft)["tiers_not_run"]
        lexical = [entry for entry in scanned if entry["tier"] in ("exact", "skip-gram")]
        return _not_run_lines(lexical)

    def test_no_text_at_all_is_said_in_the_notes(self, paper, ledger_con):
        paper(OVERVIEW, RUN)
        paper(SYNC, words(13, 20))
        self._gone(ledger_con, OVERVIEW, SYNC)
        draft = written(f"Some say {RUN}.\n")
        payload = verbatim_cards.build_verbatim_cards(draft)
        assert payload["cards"] == []
        assert payload["notes"] == self._scan_lines(draft)
        assert payload["notes"][0] == (
            "tier exact did not run: none of the ledger's 2 parsed sources has its text on "
            "disk, so nothing was compared -- restore `content/parsed/`, or re-parse with "
            "`chitragupta corpus sync --reparse`"
        )
        assert payload["notes"][1].startswith("tier skip-gram did not run: ")

    def test_some_text_missing_is_said_as_a_partial_run(self, paper, ledger_con):
        paper(OVERVIEW, RUN)
        paper(SYNC, words(13, 20))
        self._gone(ledger_con, SYNC)
        draft = written(f"Some say {RUN}.\n")
        payload = verbatim_cards.build_verbatim_cards(draft)
        assert len(payload["cards"]) == 1
        assert payload["notes"] == self._scan_lines(draft)
        assert [note.split(":")[0] for note in payload["notes"]] == [
            "tier exact ran, but not against everything",
            "tier skip-gram ran, but not against everything",
        ]

    def test_every_text_present_adds_no_note(self, paper):
        paper(OVERVIEW, RUN)
        payload = verbatim_cards.build_verbatim_cards(written(f"Some say {RUN}.\n"))
        assert payload["notes"] == []
