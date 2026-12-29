import re

import pytest

from chitragupta.core.corpus import ledger
from chitragupta.core import overlap
from chitragupta.core.overlap import doc_index
from chitragupta.core.review import overlap_source_text
from tests.conftest import parsed_text
from tests.conftest import make_reference


def _parsed(ledger_con, tmp_path, citekey, text):
    pdf = tmp_path / f"{citekey}.pdf"
    pdf.write_bytes(b"%PDF-1.4 dummy")
    parsed = parsed_text(citekey, text)
    ledger.upsert_reference(ledger_con, make_reference(citekey=citekey, pdf_path=str(pdf)))
    ledger.mark_parsed(ledger_con, citekey, parsed)


class TestTheTokenisationMatchesTheIndexs:
    @pytest.mark.parametrize(
        "text",
        [
            "Configuration data is sent to the machine's DT via its HTTP Adapter.",
            'MiXeD-case, punctuation--heavy; e.g. "quoted" text and 3rd numerals.',
            "Section VI-A, IEEE 802.11, ISO/IEC 23247-1.",
            "",
            "!!! --- ...",
            "trailing whitespace   \n\n and newlines\t",
        ],
    )
    def test_it_agrees_with_norm_token_for_token(self, text):
        assert [word for _, _, word in doc_index.word_spans(text)] == overlap._norm(text)

    def test_a_span_keeps_the_documents_casing(self):
        spans = doc_index.word_spans("Configuration")
        assert [("Configuration")[start:end] for start, end, _ in spans] == ["Configuration"]


class TestRecoveringAPassage:
    @pytest.mark.parametrize(
        "text, start, end, expected",
        [
            pytest.param(
                "Alpha beta, the machine's DT gamma delta.",
                2,
                6,
                "the machine's DT",
                id="it returns the documents own text not a normalised form",
            ),
            pytest.param("Alpha Beta Gamma.", 1, 2, "Beta", id="a single token range works"),
            pytest.param(
                "one two three\ffour five six",
                3,
                5,
                "four five",
                id="positions are global across pages not reset per page",
            ),
            pytest.param(
                "one two three\ffour five six",
                1,
                5,
                "two three four five",
                id="a range straddling a page break returns both sides",
            ),
            pytest.param(
                "one two three",
                1,
                99,
                "two three",
                id="a range running past the end returns the prefix that exists",
            ),
        ],
    )
    def test_a_range_comes_back_as_written(self, ledger_con, tmp_path, text, start, end, expected):
        _parsed(ledger_con, tmp_path, "src_2024", text)
        assert overlap_source_text.source_span("src_2024", start, end) == expected

    @pytest.mark.parametrize(
        ("text", "start", "end", "expected"),
        [
            ("Le café crème brûlée est servi.", 1, 4, "café crème brûlée"),
            ("the \U0001d447\u210e heater and \ufb01ne words", 1, 4, "\U0001d447\u210e heater and"),
            ("Быстрая бурая лиса прыгает", 1, 3, "бурая лиса"),
            ("a cafe\u0301 b", 1, 2, "cafe\u0301"),
        ],
    )
    def test_text_outside_a_z_comes_back_as_written(
        self, ledger_con, tmp_path, text, start, end, expected
    ):
        _parsed(ledger_con, tmp_path, "src_2024", text)
        assert overlap_source_text.source_span("src_2024", start, end) == expected


class TestWhenThereIsNothingToReturn:
    def test_an_unknown_citekey_is_none(self, ledger_con, tmp_path):
        _parsed(ledger_con, tmp_path, "src_2024", "one two three")
        assert overlap_source_text.source_span("absent_2024", 0, 2) is None

    def test_no_ledger_at_all_is_none(self, isolated_config):
        assert overlap_source_text.source_span("src_2024", 0, 2) is None

    def test_a_range_entirely_past_the_document_is_none(self, ledger_con, tmp_path):
        _parsed(ledger_con, tmp_path, "src_2024", "one two three")
        assert overlap_source_text.source_span("src_2024", 50, 60) is None

    def test_an_empty_or_inverted_range_is_none(self, ledger_con, tmp_path):
        _parsed(ledger_con, tmp_path, "src_2024", "one two three")
        assert overlap_source_text.source_span("src_2024", 2, 2) is None
        assert overlap_source_text.source_span("src_2024", 3, 1) is None

    def test_a_document_with_no_words_is_none(self, ledger_con, tmp_path):
        _parsed(ledger_con, tmp_path, "src_2024", "--- !!! ...")
        assert overlap_source_text.source_span("src_2024", 0, 3) is None


class TestTheCache:
    def test_one_parse_per_citekey_per_process(self, ledger_con, tmp_path, monkeypatch):
        _parsed(ledger_con, tmp_path, "src_2024", "one two three four")
        reads = self._counted_reads(monkeypatch)

        for _ in range(5):
            assert overlap_source_text.source_span("src_2024", 0, 2) == "one two"

        assert len(reads) == 1

    def test_reparsed_text_under_the_same_citekey_is_not_served_stale(
        self, ledger_con, tmp_path, monkeypatch
    ):
        _parsed(ledger_con, tmp_path, "src_2024", "one two three")
        assert overlap_source_text.source_span("src_2024", 0, 2) == "one two"

        _parsed(ledger_con, tmp_path, "src_2024", "ALPHA BETA GAMMA")

        assert overlap_source_text.source_span("src_2024", 0, 2) == "ALPHA BETA"

    def test_an_unchanged_source_is_still_only_parsed_once(self, ledger_con, tmp_path, monkeypatch):
        _parsed(ledger_con, tmp_path, "src_2024", "one two three four")
        assert overlap_source_text.source_span("src_2024", 0, 2) == "one two"
        reads = self._counted_reads(monkeypatch)

        assert overlap_source_text.source_span("src_2024", 2, 4) == "three four"

        assert reads == []

    def _counted_reads(self, monkeypatch):
        reads = []
        original = overlap._pages_from_parsed_text
        monkeypatch.setattr(
            overlap,
            "_pages_from_parsed_text",
            lambda path: (reads.append(path), original(path))[1],
        )
        return reads


class TestAgainstTheRealTokenStream:
    def test_a_span_recovered_by_position_matches_the_index_tokenisation(
        self, ledger_con, tmp_path
    ):
        text = "The shadowing function of the DT validates the request, as detailed in VI-A."
        _parsed(ledger_con, tmp_path, "src_2024", text)
        tokens = overlap._norm(text)

        recovered = overlap_source_text.source_span("src_2024", 4, 9)

        assert overlap._norm(recovered) == tokens[4:9]
        assert recovered == "the DT validates the request"
        assert re.search(r"[A-Z]", recovered)
