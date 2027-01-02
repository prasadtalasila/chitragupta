import contextlib

import pytest

from chitragupta.core.corpus import ledger
from chitragupta.core.corpus import passages
from chitragupta.core.draft.paper_passages import build_paper, paper_passages, passage_digest
from chitragupta.core.refusals import NotFound, UsageRefused
from tests.conftest import add_item, plant_sidecar
from tests.document_schemas import mismatch

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
ANOMALY = "sample_ml_anomaly_2023"
INTEROP = "sample_std_interop_2021"
TITLE = "Digital Twins: Definitions, Distinctions, and a Short Taxonomy"


def _by_hand(citekey):
    con = ledger.connect()
    try:
        found, reason = passages.source_passages(con, citekey)
    finally:
        con.close()
    mapped = [
        {
            "page": p.page,
            "label": p.label,
            "text": p.text if p.quotable else p.page_text,
            "quotable": p.quotable,
        }
        for p in found
    ]
    return mapped, reason


RECORDS = [
    {"text": "Digital twins mirror a physical asset.", "label": "section_header", "page": 1},
    {"text": "| a | b |\n| - | - |", "label": "table", "page": 3},
    {"text": "A paragraph with no page."},
]


class TestEachRung:
    @pytest.mark.parametrize("docling", [True, False])
    def test_a_sidecar_rung_is_the_ladder_mapped(self, isolated_config, docling):
        add_item(OVERVIEW, parsed_text="page one\fpage two", title=TITLE)
        plant_sidecar(OVERVIEW, RECORDS, docling=docling)
        mapped, reason = _by_hand(OVERVIEW)
        payload = paper_passages(OVERVIEW)
        assert payload == {
            "citekey": OVERVIEW,
            "title": TITLE,
            "status": "parsed",
            "source": "docling",
            "reason": reason,
            "passages": mapped,
        }
        assert [p["label"] for p in payload["passages"]] == ["section_header", "table", None]
        assert payload["passages"][2]["page"] is None
        assert mismatch(payload, "api/paper") is None

    def test_the_parsed_pages_rung_is_the_ladder_mapped(self, isolated_config):
        add_item(FACTORY, parsed_text="first page\n\fsecond page\n")
        mapped, _ = _by_hand(FACTORY)
        payload = paper_passages(FACTORY)
        assert payload["source"] == "pages"
        assert payload["passages"] == mapped
        assert payload["passages"] == [
            {"page": 1, "label": None, "text": "first page", "quotable": False},
            {"page": 2, "label": None, "text": "second page", "quotable": False},
        ]
        assert mismatch(payload, "api/paper") is None

    @pytest.mark.usefixtures("programs_on_path")
    def test_the_pdftotext_rung_is_the_ladder_mapped(self, isolated_config, monkeypatch, tmp_path):
        pdf = tmp_path / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4")
        add_item(ANOMALY, pdf_path=str(pdf))

        class FakeRun:
            stdout = "page one\fpage two"

            def check_returncode(self):
                pass

        monkeypatch.setattr(passages.tex_engine, "run", lambda *a, **k: FakeRun())
        mapped, _ = _by_hand(ANOMALY)
        payload = paper_passages(ANOMALY)
        assert payload["source"] == "pages"
        assert payload["reason"] is None
        assert payload["passages"] == mapped
        assert [p["text"] for p in payload["passages"]] == ["page one", "page two"]


class TestEmptyAndUntitled:
    def test_a_paper_with_no_passages_is_the_empty_state_with_the_reason(self, isolated_config):
        add_item(INTEROP, parsed_text="page one\fpage two")
        con = ledger.connect()
        try:
            ledger.mark_parse_failed(con, INTEROP, "boom")
        finally:
            con.close()
        payload = paper_passages(INTEROP)
        assert payload["status"] == "parse_failed"
        assert payload["passages"] == []
        assert payload["source"] is None
        assert payload["reason"] == "status is parse_failed -- no current parsed text"
        assert mismatch(payload, "api/paper") is None

    def test_a_missing_title_is_null(self, isolated_config):
        add_item(SYNC, parsed_text="page one\fpage two", title=None)
        assert paper_passages(SYNC)["title"] is None


class TestRefusals:
    @pytest.mark.parametrize("citekey", ["..", "../config", "", "a/b"])
    def test_an_unsafe_key_is_a_usage_refusal_before_the_ledger_is_read(
        self, isolated_config, citekey
    ):
        with pytest.raises(UsageRefused) as caught:
            paper_passages(citekey)
        assert caught.value.http_status == 400
        assert "not a usable citekey" in str(caught.value)
        assert not isolated_config.LEDGER_PATH.exists()

    def test_an_unknown_key_is_not_found(self, isolated_config):
        add_item(OVERVIEW)
        with pytest.raises(NotFound, match=f"^{FACTORY} is not in the corpus$") as caught:
            paper_passages(FACTORY)
        assert caught.value.http_status == 404

    def test_no_ledger_is_refused_and_none_is_created(self, isolated_config):
        with pytest.raises(ledger.NoLedger) as caught:
            paper_passages(OVERVIEW)
        assert caught.value.http_status == 409
        assert not isolated_config.LEDGER_PATH.exists()

    def test_an_unreadable_ledger_is_refused(self, isolated_config):
        isolated_config.CONTENT_DIR.mkdir(parents=True)
        isolated_config.LEDGER_PATH.write_bytes(b"not a database, just bytes" * 40)
        with pytest.raises(ledger.UnreadableLedger) as caught:
            paper_passages(OVERVIEW)
        assert caught.value.http_status == 503


class TestConnection:
    @pytest.mark.parametrize("citekey", [OVERVIEW, FACTORY])
    def test_it_closes_the_connection_it_opened(self, isolated_config, monkeypatch, citekey):
        add_item(OVERVIEW, parsed_text="page one\fpage two")
        opened = []
        real = ledger.read_connection

        class Recording:
            def __init__(self):
                self.con = real()
                self.closed = False

            def execute(self, *args):
                return self.con.execute(*args)

            def close(self):
                self.closed = True
                self.con.close()

        def read_connection():
            opened.append(Recording())
            return opened[-1]

        monkeypatch.setattr(ledger, "read_connection", read_connection)
        with contextlib.suppress(NotFound):
            paper_passages(citekey)
        assert [con.closed for con in opened] == [True]


FIVE = [{"text": f"Passage number {n}.", "page": n + 1, "label": "text"} for n in range(5)]


def _five():
    add_item(OVERVIEW, title=TITLE)
    plant_sidecar(OVERVIEW, FIVE)


def _digest(n):
    return passage_digest(FIVE[n]["text"])


class TestPassageWindow:
    def test_passage_and_context_window(self, isolated_config):
        _five()
        document = build_paper(OVERVIEW, passage=_digest(2), context=1)
        assert [p["text"] for p in document["passages"]] == [
            "Passage number 1.",
            "Passage number 2.",
            "Passage number 3.",
        ]
        assert (document["focus"], document["first"]) == (2, 1)
        assert mismatch(document, "draft paper") is None

    def test_a_prefix_of_eight_digits_names_the_passage(self, isolated_config):
        _five()
        document = build_paper(OVERVIEW, passage=_digest(3)[:8])
        assert [p["text"] for p in document["passages"]] == ["Passage number 3."]
        assert (document["focus"], document["first"]) == (3, 3)

    def test_context_clamped_at_ends(self, isolated_config):
        _five()
        start = build_paper(OVERVIEW, passage=_digest(0), context=2)
        end = build_paper(OVERVIEW, passage=_digest(4), context=3)
        assert [p["page"] for p in start["passages"]] == [1, 2, 3]
        assert (start["focus"], start["first"]) == (0, 0)
        assert [p["page"] for p in end["passages"]] == [2, 3, 4, 5]
        assert (end["focus"], end["first"]) == (4, 1)

    def test_without_a_passage_the_whole_paper_is_shown(self, isolated_config):
        _five()
        document = build_paper(OVERVIEW)
        assert len(document["passages"]) == 5
        assert "focus" not in document and "first" not in document

    def test_unknown_digest_refused(self, isolated_config):
        _five()
        with pytest.raises(
            UsageRefused, match="(?i)this passage is no longer in the paper"
        ) as raised:
            build_paper(OVERVIEW, passage="0" * 64)
        assert raised.value.exit_code == 2

    @pytest.mark.parametrize("digest", ["abc", "XYZ12345", "0" * 65])
    def test_a_digest_that_is_not_one_is_refused(self, isolated_config, digest):
        _five()
        with pytest.raises(UsageRefused, match="8 to 64 lowercase hex digits"):
            build_paper(OVERVIEW, passage=digest)

    def test_a_negative_context_is_refused(self, isolated_config):
        _five()
        with pytest.raises(UsageRefused, match="--context"):
            build_paper(OVERVIEW, passage=_digest(1), context=-1)


PAGED = [
    {"text": "On page one.", "page": 1, "label": "text"},
    {"text": "First on page two.", "page": 2, "label": "text"},
    {"text": "A passage with no page."},
    {"text": "Last on page two.", "page": 2, "label": "text"},
    {"text": "On page three.", "page": 3, "label": "text"},
]


class TestPage:
    def test_a_page_runs_from_its_first_passage_to_its_last(self, isolated_config):
        add_item(OVERVIEW, title=TITLE)
        plant_sidecar(OVERVIEW, PAGED)
        document = build_paper(OVERVIEW, page=2)
        assert [p["text"] for p in document["passages"]] == [r["text"] for r in PAGED[1:4]]
        assert document["first"] == 1
        assert "focus" not in document
        assert mismatch(document, "draft paper") is None

    @pytest.mark.parametrize("page", [9, 0, -1])
    def test_a_page_with_no_passage_is_refused(self, isolated_config, page):
        _five()
        with pytest.raises(UsageRefused) as raised:
            build_paper(OVERVIEW, page=page)
        assert str(raised.value) == f"This paper has no passage on page {page}."
        assert raised.value.exit_code == 2

    def test_a_page_of_a_paper_with_no_passages_is_refused_with_the_reason(self, isolated_config):
        add_item(INTEROP, parsed_text="page one\fpage two")
        con = ledger.connect()
        try:
            ledger.mark_parse_failed(con, INTEROP, "boom")
        finally:
            con.close()
        with pytest.raises(UsageRefused) as raised:
            build_paper(INTEROP, page=1)
        assert str(raised.value) == (
            "This paper has no passage on page 1: status is parse_failed -- no current parsed text."
        )

    def test_a_page_and_a_passage_together_are_refused(self, isolated_config):
        _five()
        with pytest.raises(UsageRefused, match="^Give --page or --passage, not both.$"):
            build_paper(OVERVIEW, page=2, passage=_digest(1))


BOXED = [
    {"text": "On page one.", "page": 1, "label": "text", "bbox": [50, 700, 300, 600]},
    {"text": "Lower on page one.", "page": 1, "label": "text", "bbox": [50, 580.5, 300, 500]},
    {"text": "No box on page two.", "page": 2, "label": "text"},
]


class TestPlace:
    @pytest.fixture(autouse=True)
    def boxed(self, isolated_config):
        add_item(OVERVIEW, title=TITLE)
        plant_sidecar(OVERVIEW, BOXED)

    def test_a_place_answers_the_passage_with_its_index_and_box(self):
        document = build_paper(OVERVIEW, page=1, at=["60,570", "200,510"])
        assert (document["selection"], document["focus"], document["first"]) == ("one", 1, 1)
        assert document["box"] == [50, 580.5, 300, 500]
        assert [p["text"] for p in document["passages"]] == ["Lower on page one."]
        assert document["command"].endswith("--page 1 --at 60,570 --at 200,510 --json")
        assert mismatch(document, "draft paper") is None

    @pytest.mark.parametrize(
        ("at", "selection"), [(["400,20"], "none"), (["60,650", "60,570"], "several")]
    )
    def test_no_single_passage_holds_no_passages(self, at, selection):
        document = build_paper(OVERVIEW, page=1, at=at)
        assert (document["selection"], document["passages"]) == (selection, [])
        assert not {"focus", "first", "box"} & document.keys()
        assert mismatch(document, "draft paper") is None

    def test_the_words_find_what_no_box_does(self):
        document = build_paper(OVERVIEW, page=2, at=["60,570"], words="box on page two")
        assert (document["selection"], document["focus"], document["box"]) == ("one", 2, None)

    def test_a_page_with_no_passages_is_none_not_a_refusal(self):
        assert build_paper(OVERVIEW, page=9, at=["60,570"])["selection"] == "none"

    def test_a_digest_answers_its_box(self):
        document = build_paper(OVERVIEW, passage=passage_digest("On page one."), context=1)
        assert document["box"] == [50, 700, 300, 600]
        assert "selection" not in document

    def test_a_passage_without_a_box_says_none(self):
        assert build_paper(OVERVIEW, passage=passage_digest("No box on page two."))["box"] is None

    @pytest.mark.parametrize("bbox", [[1, 2, 3], [1, 2, None, 4], "box", [1, 2, 3, float("inf")]])
    def test_a_box_that_is_not_four_numbers_is_none(self, bbox):
        plant_sidecar(OVERVIEW, [{**BOXED[0], "bbox": bbox}])
        assert build_paper(OVERVIEW, passage=passage_digest("On page one."))["box"] is None

    @pytest.mark.parametrize(
        ("asked", "said"),
        [
            ({"at": ["1,2"]}, "Give --page with --at."),
            ({"page": 1, "words": "twin"}, "Give --at with --words."),
            ({"page": 1, "at": ["3"]}, "--at takes X,Y in PDF points."),
            ({"page": 1, "at": ["a,b"]}, "--at takes X,Y in PDF points."),
            ({"page": 1, "at": ["nan,1"]}, "--at takes X,Y in PDF points."),
        ],
    )
    def test_a_place_that_makes_no_sense_is_refused(self, asked, said):
        with pytest.raises(UsageRefused) as raised:
            build_paper(OVERVIEW, **asked)
        assert str(raised.value) == said
