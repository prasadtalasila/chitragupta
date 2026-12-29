import json
import os
from types import SimpleNamespace

import pytest

from chitragupta.core import config, review
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.paper_passages import passage_digest
from chitragupta.core.review import _citation_provenance_render as prov_render
from chitragupta.core.review import citation_provenance as cp
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.mtime import iso_at
from chitragupta.core.refusals import Refusal
from chitragupta.core.review import (
    _sources_render,
    _run_record,
    claim_support,
    entailment,
    sources,
)
from chitragupta.core.review.agenda import _accept, build_agenda, collect_agenda
from tests.conftest import add_item, plant_sidecar

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
INTEROP = "sample_std_interop_2021"

MIRROR = "Digital twins mirror a physical asset."
STEP = "A twin keeps its state in step with the asset."
QUANTUM = "Factories schedule maintenance with quantum annealers."
WEATHER = "Weather is mild."
MATCHED = "Digital twins mirror a physical asset in real time."

DRAFT = (
    "# Twins\n"
    "\n"
    "## Mirrors\n"
    "\n"
    f"Digital twins mirror a physical asset [@{OVERVIEW}].\n"
    f"A twin keeps its state in step with the asset [@{SYNC}].\n"
    "\n"
    "## Factories\n"
    "\n"
    f"Factories schedule maintenance with quantum annealers [@{FACTORY}].\n"
)


class FakeEntailer:
    def __init__(self, scores, default=0.5):
        self.scores = scores
        self.default = default

    def score(self, pairs):
        return [self.scores.get(pair, self.default) for pair in pairs]


@pytest.fixture(autouse=True)
def _corpus(isolated_config):
    ledger.connect().close()
    add_item(OVERVIEW)
    plant_sidecar(
        OVERVIEW,
        [{"text": WEATHER, "page": 1, "label": "text"}, {"text": MATCHED, "page": 2}],
    )
    add_item(SYNC)
    plant_sidecar(SYNC, [{"text": "The twin keeps logs.", "page": 3, "label": "text"}])
    add_item(FACTORY)
    plant_sidecar(FACTORY, [{"text": "Lines run three shifts.", "page": 1, "label": "text"}])


def _draft(text=DRAFT):
    path = config.DRAFTS_DIR / "dt" / "survey.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _provenance(draft):
    cp.build_provenance(draft, formats=["md"])
    filed = review.report_path(draft, "provenance", "json")
    later = draft.stat().st_mtime + 10
    os.utime(filed, (later, later))


def _support(draft, monkeypatch, scores=None, default=0.5):
    entailer = FakeEntailer(scores or {}, default)
    monkeypatch.setattr(entailment, "open_entailer", lambda: (entailer, None))
    claim_support.build_support(draft, formats=["md"], write=True)


def _cards(draft):
    return {card["citekey"]: card for card in sources.build_sources(draft)["cards"]}


def _edit(draft, old, new):
    draft.write_text(draft.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    later = review.report_path(draft, "provenance", "json").stat().st_mtime + 10
    os.utime(draft, (later, later))


def _edit_unfiled(draft, old, new):
    draft.write_text(draft.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")


def _accepted(draft, *ids):
    _accept.write(draft, [{"id": each} for each in ids], "cmd")


class TestCards:
    def test_card_per_citation_in_line_order(self):
        draft = _draft()
        _provenance(draft)
        found = sources.build_sources(draft)["cards"]
        assert [(c["line"], c["citekey"]) for c in found] == [
            (5, OVERVIEW),
            (6, SYNC),
            (10, FACTORY),
        ]
        assert [c["id"] for c in found] == [
            prov_render.finding_id(OVERVIEW, MIRROR),
            prov_render.finding_id(SYNC, STEP),
            prov_render.finding_id(FACTORY, QUANTUM),
        ]
        assert [c["claim"] for c in found] == [MIRROR, STEP, QUANTUM]

    def test_the_cards_are_in_line_order_whatever_order_the_citations_are_found_in(
        self, monkeypatch
    ):
        draft = _draft()
        _provenance(draft)
        found = sources.citing
        monkeypatch.setattr(sources, "citing", lambda *a, **k: found(*a, **k)[::-1])
        payload = sources.build_sources(draft)
        assert [card["line"] for card in payload["cards"]] == [5, 6, 10]
        assert [s["citekeys"][0]["citekey"] for s in payload["sentences"]] == [
            OVERVIEW,
            SYNC,
            FACTORY,
        ]

    def test_band_maps_to_state(self):
        draft = _draft()
        _provenance(draft)
        found = _cards(draft)
        assert [(found[k]["band"], found[k]["state"]) for k in (OVERVIEW, SYNC, FACTORY)] == [
            ("supported", "supported"),
            ("weak", "weak"),
            ("no support found", "no support"),
        ]

    def test_the_passage_carries_its_digest_index_and_count(self):
        draft = _draft()
        _provenance(draft)
        assert _cards(draft)[OVERVIEW]["passage"] == {
            "page": 2,
            "text": MATCHED,
            "digest": passage_digest(MATCHED),
            "index": 1,
            "count": 2,
        }

    def test_a_reparsed_paper_keeps_the_digest_and_loses_the_index(self):
        draft = _draft()
        _provenance(draft)
        plant_sidecar(OVERVIEW, [{"text": "Rewritten entirely.", "page": 1}])
        passage = _cards(draft)[OVERVIEW]["passage"]
        assert passage["digest"] == passage_digest(MATCHED)
        assert (passage["index"], passage["count"]) == (None, 1)

    def test_a_paper_that_left_the_corpus_has_no_index(self):
        draft = _draft()
        _provenance(draft)
        con = ledger.connect()
        con.execute("DELETE FROM items WHERE citekey = ?", (OVERVIEW,))
        con.commit()
        con.close()
        passage = _cards(draft)[OVERVIEW]["passage"]
        assert (passage["index"], passage["count"]) == (None, 0)

    def test_unreadable_source_keeps_note_and_no_score(self, monkeypatch):
        add_item(INTEROP)
        draft = _draft(f"Interfaces follow the standard [@{INTEROP}].\n")
        _provenance(draft)
        _support(draft, monkeypatch)
        [card] = sources.build_sources(draft)["cards"]
        assert card["note"] and "no parsed text" in card["note"]
        assert card["passage"] is None
        assert card["support"] == {
            "score": None,
            "same_passage": False,
            "passage": None,
            "passage_known": False,
            "stale": False,
        }

    def test_a_page_only_source_has_a_page_and_no_digest(self, monkeypatch):
        add_item(INTEROP, parsed_text="interfaces follow standards\fsecond page")
        draft = _draft(f"Interfaces follow the standard [@{INTEROP}].\n")
        _provenance(draft)
        _support(draft, monkeypatch)
        [card] = sources.build_sources(draft)["cards"]
        assert card["note"] is None
        assert card["passage"] == {
            "page": 1,
            "text": None,
            "digest": None,
            "index": None,
            "count": 2,
        }
        assert card["support"]["score"] is None

    def test_each_card_carries_its_sentence_span_and_an_edited_one_none(self):
        draft = _draft()
        _provenance(draft)
        assert _cards(draft)[FACTORY]["span"] == {
            "from_line": 10,
            "from_col": 0,
            "to_line": 10,
            "to_col": len(DRAFT.splitlines()[9]),
        }
        _edit(draft, "with quantum annealers", "by hand")
        assert _cards(draft)[FACTORY]["span"] is None

    def test_an_edited_sentence_has_no_evidence(self):
        draft = _draft()
        _provenance(draft)
        _edit(draft, "with quantum annealers", "by hand")
        payload = sources.build_sources(draft)
        card = {c["citekey"]: c for c in payload["cards"]}[FACTORY]
        assert (card["state"], card["band"], card["passage"]) == ("edited", None, None)
        assert card["agenda_ids"] == []
        assert payload["provenance_report"] == "stale"

    def test_with_no_provenance_report_every_citation_is_an_unchecked_card(self):
        payload = sources.build_sources(_draft())
        assert payload["provenance_report"] == "missing"
        assert [(c["citekey"], c["state"], c["band"]) for c in payload["cards"]] == [
            (OVERVIEW, "unchecked", None),
            (SYNC, "unchecked", None),
            (FACTORY, "unchecked", None),
        ]
        assert all(card["span"] for card in payload["cards"])
        assert all(not card["passage"] and not card["agenda_ids"] for card in payload["cards"])
        assert payload["citations"] == 3

    def test_an_unchecked_card_still_shows_a_support_score(self, monkeypatch):
        draft = _draft()
        _support(draft, monkeypatch)
        payload = sources.build_sources(draft)
        assert {c["state"] for c in payload["cards"]} == {"unchecked"}
        assert any(c["support"] and c["support"]["score"] is not None for c in payload["cards"])

    def test_an_unchecked_card_prints_as_not_checked_yet(self):
        card = sources.build_sources(_draft())["cards"][0]
        text = "\n".join(_sources_render.card_lines(card))
        assert "not checked yet" in text
        assert "no passage until provenance runs" in text

    def test_the_support_report_is_described_without_a_provenance_report(self, monkeypatch):
        draft = _draft()
        _support(draft, monkeypatch)
        payload = sources.build_sources(draft)
        assert (payload["support_report"], payload["changed_since_support"]) == ("current", 0)
        _edit_unfiled(draft, "with quantum annealers", "by hand")
        payload = sources.build_sources(draft)
        assert (payload["support_report"], payload["changed_since_support"]) == ("stale", 1)

    def test_a_current_report_says_current(self):
        draft = _draft()
        _provenance(draft)
        payload = sources.build_sources(draft)
        assert payload["provenance_report"] == "current"
        assert (payload["verb"], payload["aid"]) == ("review sources", "provenance")
        assert payload["command"] == sources.INVOCATION.command({"draft": draft})

    def test_the_cards_name_the_fingerprint_of_the_text_they_were_built_from(self):
        draft = _draft()
        _provenance(draft)
        payload = sources.build_sources(draft)
        assert payload["fingerprint"] == fingerprint([draft])
        _edit_unfiled(draft, "Weather", "Climate")
        _edit_unfiled(draft, "with quantum", "by quantum")
        assert (
            sources.build_sources(draft)["fingerprint"]
            == fingerprint([draft])
            != payload["fingerprint"]
        )

    @pytest.mark.parametrize("ending, last_line", [("\r\r\n", 3), ("\r", 2), ("\r\n", 2)])
    def test_a_draft_with_other_line_endings_is_current_after_a_recheck(self, ending, last_line):
        draft = _draft()
        text = f"A twin keeps its state in step\nwith the asset [@{SYNC}].\n"
        draft.write_bytes(text.replace("\n", ending).encode("utf-8"))
        cp.recheck(draft)
        payload = sources.build_sources(draft)
        assert payload["provenance_report"] == "current"
        [card] = payload["cards"]
        assert card["state"] != "edited"
        assert card["span"]["to_line"] == last_line
        assert payload["fingerprint"] == fingerprint([draft])

    def test_a_draft_outside_content_is_refused(self, tmp_path):
        outside = tmp_path / "loose.md"
        outside.write_text(DRAFT, encoding="utf-8")
        with pytest.raises(Refusal):
            sources.build_sources(outside)


class TestSupport:
    def test_no_support_report_gives_none(self):
        draft = _draft()
        _provenance(draft)
        payload = sources.build_sources(draft)
        assert {c["support"] is None for c in payload["cards"]} == {True}
        assert (payload["support_report"], payload["changed_since_support"]) == ("missing", 0)

    def test_support_same_passage_true_when_digests_match(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        _support(draft, monkeypatch, {(MATCHED, MIRROR): 0.9, (WEATHER, MIRROR): 0.1})
        assert _cards(draft)[OVERVIEW]["support"] == {
            "score": 0.9,
            "same_passage": True,
            "passage": None,
            "passage_known": True,
            "stale": False,
        }

    def test_support_different_passage_carries_its_page(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        _support(draft, monkeypatch, {(MATCHED, MIRROR): 0.1, (WEATHER, MIRROR): 0.88})
        support = _cards(draft)[OVERVIEW]["support"]
        assert (support["score"], support["same_passage"]) == (0.88, False)
        assert support["passage"] == {
            "page": 1,
            "text": None,
            "digest": passage_digest(WEATHER),
            "index": 0,
            "count": 2,
        }

    def test_a_support_report_from_before_passages_were_filed_says_so(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        _support(draft, monkeypatch, {(MATCHED, MIRROR): 0.1, (WEATHER, MIRROR): 0.88})
        filed = sources._filed_reports.filed(draft, "support")
        for finding in filed["findings"]:
            del finding["passage"]
        review.write_json(draft, "support", filed)
        support = _cards(draft)[OVERVIEW]["support"]
        assert support == {
            "score": 0.88,
            "same_passage": False,
            "passage": None,
            "passage_known": False,
            "stale": False,
        }
        assert _cards(draft)[OVERVIEW]["state"] == "supported"

    def test_support_stale_when_id_absent(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        _support(draft, monkeypatch)
        _edit(draft, "with quantum annealers", "by hand")
        _provenance(draft)
        payload = sources.build_sources(draft)
        card = {c["citekey"]: c for c in payload["cards"]}[FACTORY]
        assert card["support"] == {
            "score": None,
            "same_passage": False,
            "passage": None,
            "passage_known": False,
            "stale": True,
        }
        assert (payload["support_report"], payload["changed_since_support"]) == ("stale", 1)

    def test_the_last_filed_run_says_when_and_how_long(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        payload = sources.build_sources(draft)
        assert (payload["support_modified"], payload["support_seconds"]) == (None, None)
        ticks = iter([100.0, 562.34])
        monkeypatch.setattr(claim_support, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
        _support(draft, monkeypatch)
        payload = sources.build_sources(draft)
        assert payload["support_seconds"] == 462.3
        assert payload["support_modified"] == iso_at(review.report_path(draft, "support", "json"))

    def test_a_printed_support_run_records_no_time(self, monkeypatch):
        draft = _draft()
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        claim_support.build_support(draft, formats=["md"])
        assert not _run_record.run_path(draft, "support").exists()

    def test_an_unreadable_run_record_gives_no_time(self):
        draft = _draft()
        path = _run_record.run_path(draft, "support")
        path.parent.mkdir(parents=True, exist_ok=True)
        for text in ("{", "[]", '{"seconds": "slow"}', '{"seconds": -1}'):
            path.write_text(text, encoding="utf-8")
            assert _run_record.last_seconds(draft, "support") is None
        path.write_text('{"seconds": 7}', encoding="utf-8")
        assert _run_record.last_seconds(draft, "support") == 7.0

    def test_the_support_formats_are_those_filed_or_md(self, monkeypatch):
        draft = _draft()
        assert sources.build_sources(draft)["support_formats"] == ["md"]
        _support(draft, monkeypatch)
        review.report_path(draft, "support", "tex").write_text("x", encoding="utf-8")
        assert sources.build_sources(draft)["support_formats"] == ["md", "tex"]

    def test_a_current_support_report_says_current(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        _support(draft, monkeypatch)
        payload = sources.build_sources(draft)
        assert (payload["support_report"], payload["changed_since_support"]) == ("current", 0)

    def test_an_unreadable_report_counts_as_missing(self):
        draft = _draft()
        _provenance(draft)
        review.report_path(draft, "support", "json").write_text("{", encoding="utf-8")
        assert sources.build_sources(draft)["support_report"] == "missing"
        review.report_path(draft, "provenance", "json").write_text("[]", encoding="utf-8")
        assert sources.build_sources(draft)["provenance_report"] == "missing"


class TestAgendaIds:
    def test_agenda_ids_match_agenda_items(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        _support(draft, monkeypatch)
        items = collect_agenda(draft).items
        for card in sources.build_sources(draft)["cards"]:
            raised = {
                item.id
                for item in items
                if item.citekey == card["citekey"]
                and item.cls in ("unsupported-claim", "claim-support")
            }
            assert set(card["agenda_ids"]) == raised, card["citekey"]

    def test_a_supported_card_offers_only_its_support_id(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        assert _cards(draft)[OVERVIEW]["agenda_ids"] == []
        _support(draft, monkeypatch)
        assert len(_cards(draft)[OVERVIEW]["agenda_ids"]) == 1
        assert len(_cards(draft)[SYNC]["agenda_ids"]) == 2

    def test_accepted_ids_are_the_recorded_ones(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        assert _cards(draft)[SYNC]["accepted_ids"] == []
        unsupported = _cards(draft)[SYNC]["agenda_ids"]
        _accept.apply(draft, collect_agenda(draft), unsupported)
        _support(draft, monkeypatch)
        card = _cards(draft)[SYNC]
        assert len(card["agenda_ids"]) == 2
        assert card["accepted_ids"] == unsupported
        assert card["state"] == "accepted"
        _accept.unaccept(draft, card["accepted_ids"])
        assert _cards(draft)[SYNC]["state"] == "weak"

    def test_an_edited_card_has_no_accepted_ids(self):
        draft = _draft()
        _provenance(draft)
        _accepted(draft, *_cards(draft)[FACTORY]["agenda_ids"])
        _edit(draft, "with quantum annealers", "by hand")
        assert _cards(draft)[FACTORY]["accepted_ids"] == []

    def test_accepting_the_ids_through_the_agenda_accepts_the_card(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        _support(draft, monkeypatch)
        card = _cards(draft)[SYNC]
        _accept.apply(draft, collect_agenda(draft), card["agenda_ids"])
        assert _cards(draft)[SYNC]["state"] == "accepted"

    def test_accept_then_undo_leaves_no_entry_and_an_edit_reopens_a_new_card(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        _support(draft, monkeypatch)
        ids = _cards(draft)[SYNC]["agenda_ids"]
        build_agenda(draft, accept=ids, formats=["md"])
        assert _cards(draft)[SYNC]["state"] == "accepted"
        build_agenda(draft, unaccept=ids, formats=["md"])
        assert _accept.load(draft).records == []
        before = _cards(draft)[SYNC]["id"]
        _edit(draft, "in step with", "in line with")
        cp.recheck(draft)
        card = _cards(draft)[SYNC]
        assert card["id"] != before
        assert (card["state"], card["accepted_ids"]) == ("weak", [])


def _card(card_id, score, band="supported", stale=False, known=True):
    return {
        "id": card_id,
        "band": band,
        "support": {
            "score": score,
            "same_passage": known,
            "passage": None,
            "passage_known": known,
            "stale": stale,
        },
    }


class TestCheckRank:
    def test_check_is_lowest_scores_among_supported_wording(self):
        cards = [_card("a", 0.9), _card("b", 0.2), _card("c", 0.5), _card("d", 0.1, "weak")]
        assert sources.check_ids(cards, 2) == {"b", "c"}

    def test_check_ignores_stale_or_missing_support(self):
        cards = [
            _card("a", 0.9),
            _card("b", None, stale=True, known=False),
            {"id": "c", "band": "supported", "support": None},
            {"id": "e", "band": None, "support": None},
        ]
        assert sources.check_ids(cards, 5) == {"a"}

    def test_check_ignores_a_score_whose_passage_is_not_recorded(self):
        assert sources.check_ids([_card("a", 0.1, known=False), _card("b", 0.9)], 1) == {"b"}

    def test_duplicate_id_counted_once(self):
        cards = [_card("a", 0.1), _card("a", 0.1), _card("b", 0.3), _card("c", 0.9)]
        assert sources.check_ids(cards, 2) == {"a", "b"}

    def test_ties_break_on_the_id(self):
        assert sources.check_ids([_card("b", 0.4), _card("a", 0.4)], 1) == {"a"}


SUPPORTED = (
    "## Mirrors\n"
    "\n"
    f"Digital twins mirror a physical asset [@{OVERVIEW}].\n"
    "\n"
    f"Twins mirror assets [@{OVERVIEW}].\n"
    "\n"
    f"The twin keeps logs always [@{SYNC}].\n"
)
LOGS = "The twin keeps logs always."
LOG_PASSAGE = "The twin keeps logs."
SHORT = "Twins mirror assets."


class TestCheckState:
    def _filed(self, monkeypatch):
        draft = _draft(SUPPORTED)
        _provenance(draft)
        scores = {(MATCHED, MIRROR): 0.9, (WEATHER, SHORT): 0.2, (LOG_PASSAGE, LOGS): 0.4}
        _support(draft, monkeypatch, scores, 0.1)
        return draft

    def _states(self, draft):
        return {c["claim"]: c["state"] for c in sources.build_sources(draft)["cards"]}

    def test_check_count_from_config(self, monkeypatch):
        draft = self._filed(monkeypatch)
        monkeypatch.setattr(config, "REVIEW_CHECK_COUNT", 1)
        assert self._states(draft) == {MIRROR: "supported", SHORT: "check", LOGS: "supported"}
        monkeypatch.setattr(config, "REVIEW_CHECK_COUNT", 2)
        assert self._states(draft) == {MIRROR: "supported", SHORT: "check", LOGS: "check"}

    def test_accepted_cards_stay_in_rank(self, monkeypatch):
        draft = self._filed(monkeypatch)
        monkeypatch.setattr(config, "REVIEW_CHECK_COUNT", 1)
        short = {c["claim"]: c for c in sources.build_sources(draft)["cards"]}[SHORT]
        _accepted(draft, *short["agenda_ids"])
        assert self._states(draft) == {MIRROR: "supported", SHORT: "accepted", LOGS: "supported"}

    def test_accepted_state_when_any_agenda_id_recorded(self, monkeypatch):
        draft = _draft()
        _provenance(draft)
        _support(draft, monkeypatch)
        unsupported, support_id = _cards(draft)[SYNC]["agenda_ids"]
        _accepted(draft, unsupported)
        assert _cards(draft)[SYNC]["state"] == "accepted"
        _accepted(draft, support_id)
        assert _cards(draft)[SYNC]["state"] == "accepted"

    def test_accepted_card_returns_when_it_becomes_check_unaccepted(self, monkeypatch):
        draft = self._filed(monkeypatch)
        monkeypatch.setattr(config, "REVIEW_CHECK_COUNT", 1)
        section = "Mirrors"
        unsupported = sources._sources_cards.item_id(
            "provenance", "unsupported-claim", section, OVERVIEW, SHORT
        )
        _accepted(draft, unsupported)
        assert self._states(draft)[SHORT] == "check"

    def test_an_edited_card_stays_edited_whatever_was_accepted(self, monkeypatch):
        draft = self._filed(monkeypatch)
        ids = [i for c in sources.build_sources(draft)["cards"] for i in c["agenda_ids"]]
        _accepted(draft, *ids)
        _edit(draft, "Twins mirror assets", "Twins mirror many assets")
        assert self._states(draft)["Twins mirror many assets."] == "edited"


class TestRepeatedCitations:
    def test_the_same_key_twice_in_one_sentence_is_one_card(self):
        draft = _draft(f"Twins mirror assets [@{OVERVIEW}] and states [@{OVERVIEW}].\n")
        _provenance(draft)
        assert len(sources.build_sources(draft)["cards"]) == 1

    def test_two_identical_sentences_are_two_cards_counted_once(self, monkeypatch):
        draft = _draft(
            f"Twins mirror assets [@{OVERVIEW}].\n\nTwins mirror assets [@{OVERVIEW}].\n"
            f"\nThe twin keeps logs always [@{SYNC}].\n"
        )
        _provenance(draft)
        _support(draft, monkeypatch, {(WEATHER, SHORT): 0.2, (LOG_PASSAGE, LOGS): 0.3}, 0.1)
        monkeypatch.setattr(config, "REVIEW_CHECK_COUNT", 2)
        found = sources.build_sources(draft)["cards"]
        assert [c["line"] for c in found] == [1, 3, 5]
        assert found[0]["id"] == found[1]["id"]
        assert [c["state"] for c in found] == ["check", "check", "check"]

    def test_two_sentences_on_one_line_are_two_cards_with_their_own_passages(self):
        draft = _draft(f"{MIRROR[:-1]} [@{OVERVIEW}]. {WEATHER[:-1]} [@{OVERVIEW}].\n")
        _provenance(draft)
        first, second = sources.build_sources(draft)["cards"]
        assert (first["passage"]["text"], second["passage"]["text"]) == (MATCHED, WEATHER)
        assert first["key"] != second["key"]

    def test_identical_sentences_share_an_id_and_not_a_key(self):
        draft = _draft(f"Twins drift [@{SYNC}]. Twins drift [@{SYNC}].\n")
        _provenance(draft)
        first, second = sources.build_sources(draft)["cards"]
        assert first["id"] == second["id"]
        assert first["key"] != second["key"]

    def test_an_edited_card_keeps_a_key_of_its_own_sentence(self):
        draft = _draft(f"Lines run. Twins drift [@{SYNC}].\n")
        _provenance(draft)
        _edit(draft, "drift", "wander")
        [card] = sources.build_sources(draft)["cards"]
        assert (card["state"], card["span"]) == ("edited", None)
        assert card["key"] == f"{card['id']}:1:11"

    def test_a_report_newer_than_the_draft_that_lacks_a_sentence_is_stale(self):
        draft = _draft()
        _provenance(draft)
        path = review.report_path(draft, "provenance", "json")
        filed = json.loads(path.read_text(encoding="utf-8"))
        filed["findings"].pop()
        path.write_text(json.dumps(filed), encoding="utf-8")
        later = draft.stat().st_mtime + 10
        os.utime(path, (later, later))
        assert sources.build_sources(draft)["provenance_report"] == "stale"
        cp.recheck(draft)
        os.utime(path, (later, later))
        assert sources.build_sources(draft)["provenance_report"] == "current"

    @pytest.mark.parametrize("findings", [None, 7, {}, ["x"], [{}], [{"id": []}]])
    def test_a_report_with_malformed_findings_is_stale(self, findings):
        draft = _draft()
        _provenance(draft)
        path = review.report_path(draft, "provenance", "json")
        path.write_text(json.dumps({"findings": findings}), encoding="utf-8")
        later = draft.stat().st_mtime + 10
        os.utime(path, (later, later))
        payload = sources.build_sources(draft)
        assert payload["provenance_report"] == "stale"
        assert {card["state"] for card in payload["cards"]} == {"edited"}

    def test_line_cards_count_lines_as_the_cards_do(self):
        draft = _draft(f"Lines\u2028run.\n\nTwins\ndrift [@{SYNC}].\n")
        found = cp.build_provenance(draft, formats=["md"], line=3)["cards"]
        assert [(card["line"], card["claim"]) for card in found] == [(4, "Twins drift.")]
