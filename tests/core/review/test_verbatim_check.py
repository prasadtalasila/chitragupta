import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from chitragupta.core.review import verbatim_check as vc

from chitragupta.core.review.verbatim_check._scan_notes import words_note
from chitragupta.core import config
from chitragupta.core import review
from chitragupta.core.overlap import chroma
from chitragupta.core import overlap
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.style import exceptions as style_exceptions
from chitragupta.core.review import _verbatim_run
from chitragupta.core.review.verbatim_check import _citekeys, _embed_match, lexical_scan, _scan
from chitragupta.core.review.verbatim_check._scan_cmd import INVOCATION as SCAN
from chitragupta.core.refusals import UsageRefused
from tests.conftest import add_parsed_item, content_draft, run_python


def printed(payload):
    return json.loads(json.dumps({k: v for k, v in payload.items() if k not in UNPRINTED}))


UNPRINTED = ("written", *vc.NOT_YET_PRINTED)


def ledger_pdf(citekey: str, stored: "str | None") -> None:
    config.LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = ledger.connect()
    try:
        con.execute(
            "INSERT INTO items (citekey, title, status, pdf_path, last_synced)"
            " VALUES (?, 'T', 'discovered', ?, '2026-01-01')",
            (citekey, stored),
        )
        con.commit()
    finally:
        con.close()


class TestPdfPath:
    def test_resolves_the_stored_relative_path_against_the_bib_directory(self, fixture_repo):
        pdf = fixture_repo / "pdfs" / "21" / "Smith - 2024 - Title.pdf"
        pdf.parent.mkdir(parents=True)
        pdf.write_bytes(b"%PDF-1.4")
        ledger_pdf("smith_2024", "pdfs/21/Smith - 2024 - Title.pdf")
        assert vc.pdf_path("smith_2024") == pdf

    def test_a_legacy_absolute_value_still_reads(self, fixture_repo):
        pdf = fixture_repo / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4")
        ledger_pdf("smith_2024", str(pdf))
        assert vc.pdf_path("smith_2024") == pdf

    def test_resolves_relative_to_bib_file_directory_not_repo_root(self, tmp_path, monkeypatch):
        bib_dir = tmp_path / "elsewhere"
        bib_dir.mkdir()
        monkeypatch.setattr(config, "BIB_FILE_PATH", bib_dir / "bibliography.bib")
        monkeypatch.setattr(config, "LEDGER_PATH", tmp_path / "content" / "ledger.sqlite")
        pdf = bib_dir / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4")
        ledger_pdf("smith_2024", "paper.pdf")
        assert vc.pdf_path("smith_2024") == pdf

    def test_no_pdf_recorded_returns_none(self, fixture_repo):
        ledger_pdf("smith_2024", None)
        assert vc.pdf_path("smith_2024") is None

    def test_a_recorded_pdf_missing_on_disk_returns_none(self, fixture_repo):
        ledger_pdf("smith_2024", "paper.pdf")
        assert vc.pdf_path("smith_2024") is None

    def test_a_citekey_with_no_row_returns_none(self, fixture_repo):
        ledger_pdf("other_2024", None)
        assert vc.pdf_path("smith_2024") is None

    def test_no_ledger_at_all_returns_none_rather_than_raising(self, fixture_repo):
        assert not config.LEDGER_PATH.exists()
        assert vc.pdf_path("anything_2024") is None


@pytest.mark.usefixtures("programs_on_path")
class TestPages:
    def test_falls_back_to_parsed_text_when_no_pdf(self, fixture_repo):
        config.BIB_FILE_PATH.write_text("@article{smith_2024,\n  title = {T},\n}\n")
        parsed_dir = fixture_repo / "content" / "parsed"
        parsed_dir.mkdir(parents=True)
        (parsed_dir / "smith_2024.txt").write_text("page one text\x00\x01\fpage two text")

        result = vc.pages("smith_2024")
        assert result == ["page one text  page two text"] or len(result) == 2

    def test_no_pdf_and_no_parsed_text_returns_empty(self, fixture_repo):
        config.BIB_FILE_PATH.write_text("@article{smith_2024,\n  title = {T},\n}\n")
        assert vc.pages("smith_2024") == []

    def test_a_traversal_citekey_reads_nothing_outside_parsed_dir(self, fixture_repo):
        config.BIB_FILE_PATH.write_text("@article{smith_2024,\n  title = {T},\n}\n")
        parsed_dir = fixture_repo / "content" / "parsed"
        parsed_dir.mkdir(parents=True)
        (fixture_repo / "content" / "secret.txt").write_text("must stay unread", encoding="utf-8")
        assert vc.pages("../secret") == []

    def test_parsed_fallback_respects_parsed_dir_override(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "BIB_FILE_PATH", tmp_path / "bibliography.bib")
        custom_parsed_dir = tmp_path / "custom-content" / "parsed"
        monkeypatch.setattr(config, "PARSED_DIR", custom_parsed_dir)
        custom_parsed_dir.mkdir(parents=True)
        (custom_parsed_dir / "smith_2024.txt").write_text("page one text")

        config.BIB_FILE_PATH.write_text("@article{smith_2024,\n  title = {T},\n}\n")
        assert vc.pages("smith_2024") == ["page one text"]

    def test_a_config_change_made_after_import_reaches_the_lookup(self, tmp_path, monkeypatch):
        bib = tmp_path / "bibliography.bib"
        parsed = tmp_path / "parsed"
        parsed.mkdir()
        monkeypatch.setattr(config, "BIB_FILE_PATH", bib)
        monkeypatch.setattr(config, "PARSED_DIR", parsed)
        (parsed / "smith_2024.txt").write_text("page one text", encoding="utf-8")
        bib.write_text("@article{smith_2024,\n  title = {T},\n}\n", encoding="utf-8")
        assert vc.pages("smith_2024") == ["page one text"]

    @pytest.mark.skipif(shutil.which("pdftotext") is None, reason="pdftotext not installed")
    def test_real_pdf_via_pdftotext(self, fixture_repo):
        pandoc, pdflatex = shutil.which("pandoc"), shutil.which("pdflatex")
        if not (pandoc and pdflatex):
            pytest.skip("pandoc/pdflatex not installed")

        md = fixture_repo / "doc.md"
        md.write_text("# Title\n\nSome distinctive verbatim content here.\n")
        pdf = fixture_repo / "paper.pdf"
        subprocess.run(
            ["pandoc", str(md), "-o", str(pdf), "--pdf-engine=pdflatex"],
            check=True,
            capture_output=True,
        )

        ledger_pdf("smith_2024", "paper.pdf")
        result = vc.pages("smith_2024")
        assert any("distinctive verbatim content" in p for p in result)

    def test_a_pdftotext_failure_falls_through_to_the_parsed_text(self, fixture_repo, monkeypatch):
        pdf = fixture_repo / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4 not really a pdf")
        ledger_pdf("smith_2024", "paper.pdf")
        parsed_dir = fixture_repo / "content" / "parsed"
        parsed_dir.mkdir(parents=True, exist_ok=True)
        (parsed_dir / "smith_2024.txt").write_text("the parsed fallback text")

        def refuse(*args, **kwargs):
            raise subprocess.CalledProcessError(1, "pdftotext")

        monkeypatch.setattr(vc._corpus, "_run", refuse)
        assert vc.pages("smith_2024") == ["the parsed fallback text"]

    def test_a_pdftotext_timeout_falls_through_to_the_parsed_text(self, fixture_repo, monkeypatch):
        pdf = fixture_repo / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4 not really a pdf")
        ledger_pdf("smith_2024", "paper.pdf")
        parsed_dir = fixture_repo / "content" / "parsed"
        parsed_dir.mkdir(parents=True, exist_ok=True)
        (parsed_dir / "smith_2024.txt").write_text("the parsed fallback text")
        monkeypatch.setattr(vc._corpus.config, "PARSER_DOCUMENT_TIMEOUT", 7.0)
        seen = {}

        def hang(*args, **kwargs):
            seen.update(kwargs)
            raise subprocess.TimeoutExpired("pdftotext", kwargs["timeout"])

        monkeypatch.setattr(vc._corpus, "_run", hang)
        assert vc.pages("smith_2024") == ["the parsed fallback text"]
        assert seen["timeout"] == 7.0

    def test_a_missing_pdftotext_binary_falls_through_too(self, fixture_repo, monkeypatch):
        pdf = fixture_repo / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4 not really a pdf")
        ledger_pdf("smith_2024", "paper.pdf")

        def refuse(*args, **kwargs):
            raise OSError("pdftotext not found")

        monkeypatch.setattr(vc._corpus, "_run", refuse)
        assert vc.pages("smith_2024") == []


class TestNorm:
    def test_tokenizes_lowercase_alnum(self):
        assert vc.norm("Hello, World! 123") == ["hello", "world", "123"]


class TestSentencesCiting:
    def test_returns_paragraphs_mentioning_citekey(self, tmp_path):
        draft = tmp_path / "draft.md"
        draft.write_text(
            "Paragraph one mentions [@smith_2024] here.\n\n"
            "Paragraph two does not.\n\n"
            "Paragraph three also cites [@smith_2024] again.\n"
        )
        result = vc.sentences_citing(str(draft), "smith_2024")
        assert len(result) == 2
        assert all("smith_2024" in p for p in result)

    def test_no_matching_paragraphs(self, tmp_path):
        draft = tmp_path / "draft.md"
        draft.write_text("Nothing relevant here.\n")
        assert vc.sentences_citing(str(draft), "smith_2024") == []

    def test_a_suffixed_sibling_does_not_match_the_bare_key(self, tmp_path):
        draft = tmp_path / "draft.md"
        draft.write_text(
            "Paragraph one cites only the suffixed sibling [@smith_2024a].\n\n"
            "Paragraph two cites the bare key [@smith_2024].\n"
        )
        result = vc.sentences_citing(str(draft), "smith_2024")
        assert len(result) == 1
        assert "Paragraph two" in result[0]

    def test_the_suffixed_sibling_itself_still_matches(self, tmp_path):
        draft = tmp_path / "draft.md"
        draft.write_text("Paragraph one cites only the suffixed sibling [@smith_2024a].\n")
        result = vc.sentences_citing(str(draft), "smith_2024a")
        assert len(result) == 1

    def test_a_tex_draft_is_read_as_latex(self, tmp_path):
        draft = tmp_path / "draft.tex"
        draft.write_text(
            "The ``one'' view \\citep{smith_2024} goes on, then ``two'' ends.\n\n"
            "Only a comment names it. % \\citep{smith_2024}\n",
            encoding="utf-8",
        )
        result = vc.sentences_citing(str(draft), "smith_2024")
        assert len(result) == 1
        assert result[0].startswith("The ``one'' view")


class TestMergeRuns:
    def test_consecutive_positions_always_merge_at_gap_zero(self):
        assert vc._merge_runs([0, 1, 2, 3], gap=0, n=8) == [[0, 1, 2, 3]]

    def test_single_word_edit_merges_at_gap_one_not_gap_zero(self):
        assert vc._merge_runs([0, 9], gap=1, n=8) == [[0, 9]]
        assert vc._merge_runs([0, 9], gap=0, n=8) == [[0], [9]]

    def test_far_apart_clusters_stay_separate_even_with_gap(self):
        assert vc._merge_runs([0, 1, 50, 51], gap=2, n=8) == [[0, 1], [50, 51]]

    def test_duplicate_positions_are_deduped(self):
        assert vc._merge_runs([5, 5, 5], gap=0, n=8) == [[5]]


class TestMergeSpans:
    def test_adjacent_spans_merge(self):
        assert vc._merge_spans([(0, 5, 1), (5, 9, 1)], gap=0) == [(0, 9, [(0, 5, 1), (5, 9, 1)])]

    def test_spans_within_gap_merge(self):
        result = vc._merge_spans([(0, 5, 1), (7, 12, 1)], gap=2)
        assert result == [(0, 12, [(0, 5, 1), (7, 12, 1)])]

    def test_spans_beyond_gap_stay_separate(self):
        result = vc._merge_spans([(0, 5, 1), (20, 25, 1)], gap=2)
        assert result == [(0, 5, [(0, 5, 1)]), (20, 25, [(20, 25, 1)])]

    def test_a_single_span_is_its_own_run(self):
        assert vc._merge_spans([(3, 8, 2)], gap=1) == [(3, 8, [(3, 8, 2)])]


class TestSkipgramTierPrecision:
    def test_a_repeating_source_block_reports_one_finding_not_several(self, ledger_con, tmp_path):
        block = (
            "alpha bexo gamov delka epsilo zenith etaro thelos iotara kappor lambdo muvex"
        ).split()
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            " ".join(block + ["filler"] * 3 + block),
        )
        swapped = [w if i % 2 == 0 else f"z{i}" for i, w in enumerate(block)]
        draft = tmp_path / "draft.md"
        draft.write_text("[@cited_2024] " + " ".join(swapped) + " end.\n")

        findings, _min_run, _suppressed, _ = vc.scan_findings(draft, min_run=8)

        assert [f["tier"] for f in findings] == ["skip-gram"]
        assert len(findings) == len({f["id"] for f in findings})

    def test_two_unrelated_numeric_tables_do_not_match(self, ledger_con, tmp_path):
        add_parsed_item(ledger_con, tmp_path, "unrelated_2021", "1 4 2 7 3 9 0 6 5 8 2 3 8 1")
        draft = tmp_path / "draft.md"
        draft.write_text("1 0 2 1 3 5 0 2 5 4 2 9 8 7\n")

        findings, _min_run, _suppressed, _ = vc.scan_findings(draft, min_run=8)

        assert findings == []


class TestSkipgramTierSourceSide:
    def _swapped_draft(self, ledger_con, tmp_path, block, source_extra=""):
        add_parsed_item(ledger_con, tmp_path, "cited_2024", " ".join(block) + source_extra)
        swapped = [w if i % 2 == 0 else f"z{i}" for i, w in enumerate(block)]
        draft = tmp_path / "draft.md"
        draft.write_text("[@cited_2024] " + " ".join(swapped) + " end.\n")
        return draft

    def test_the_finding_carries_the_matched_source_passage(self, ledger_con, tmp_path):
        block = (
            "alpha bexo gamov delka epsilo zenith etaro thelos iotara kappor lambdo muvex"
        ).split()
        draft = self._swapped_draft(ledger_con, tmp_path, block)

        findings, _, _, _ = vc.scan_findings(draft, min_run=8)

        [found] = [f for f in findings if f["tier"] == "skip-gram"]
        assert found["source_text"] is not None
        assert "alpha" in found["source_text"]
        assert "bexo" in found["source_text"]
        assert "z1" not in found["source_text"]
        assert found["source_text"] != found["fragment"]

    def test_the_source_passage_keeps_the_documents_own_casing(self, ledger_con, tmp_path):
        block = (
            "Alpha bexo Gamov delka Epsilo zenith Etaro thelos Iotara kappor Lambdo muvex"
        ).split()
        draft = self._swapped_draft(ledger_con, tmp_path, block)

        findings, _, _, _ = vc.scan_findings(draft, min_run=8)

        [found] = [f for f in findings if f["tier"] == "skip-gram"]
        assert "Alpha" in found["source_text"]
        assert found["fragment"].islower()


class TestSkipgramTierQuoting:
    def test_a_window_straddling_the_opening_quote_mark_is_still_quoted(self, ledger_con, tmp_path):
        block = (
            "alpha bexo gamov delka epsilo zenith etaro thelos iotara kappor lambdo muvex"
        ).split()
        add_parsed_item(ledger_con, tmp_path, "cited_2024", " ".join(block))
        swapped = [w if i % 2 == 0 else f"z{i}" for i, w in enumerate(block)]
        draft = tmp_path / "draft.md"
        draft.write_text(
            "[@cited_2024] " + " ".join(swapped[:2]) + ' "' + " ".join(swapped[2:]) + '" end.\n'
        )

        findings, _min_run, _suppressed, _ = vc.scan_findings(draft, min_run=8)

        [found] = [f for f in findings if f["tier"] == "skip-gram"]
        assert found["fragment"].startswith("alpha")
        assert found["quoted"] is True


class TestQuoteCharSpans:
    def test_straight_double_quotes_detected(self):
        spans = vc._quote_char_spans('before "a quoted phrase" after')
        assert spans
        assert spans[0] == (7, 24)

    def test_curly_double_quotes_detected(self):
        spans = vc._quote_char_spans("before “a quoted phrase” after")
        assert spans

    def test_blockquote_line_detected(self):
        spans = vc._quote_char_spans("> a blockquote line\nnot a quote\n")
        assert spans
        assert spans[0][0] == 0

    def test_no_quotes_returns_empty(self):
        assert vc._quote_char_spans("nothing quoted here at all") == []

    def test_an_inch_mark_does_not_open_a_span(self):
        text = 'The pipe is 6" across. Later the author writes "a real quotation" and stops.'
        spans = vc._quote_char_spans(text)
        assert [text[start:end] for start, end in spans] == ['"a real quotation"']

    def test_a_latex_umlaut_does_not_open_a_span(self):
        text = r'M\"uller builds a twin of the asset. He says "no".'
        spans = vc._quote_char_spans(text, latex=True)
        assert [text[start:end] for start, end in spans] == ['"no"']

    def test_a_one_character_quotation_is_its_own_span(self):
        text = 'The "A" variant was built to scale, unlike the "B" variant.'
        spans = vc._quote_char_spans(text)
        assert [text[start:end] for start, end in spans] == ['"A"', '"B"']

    def test_an_empty_quotation_is_its_own_span(self):
        text = 'Set it to "" and run it, then read "a quote".'
        spans = vc._quote_char_spans(text)
        assert [text[start:end] for start, end in spans] == ['""', '"a quote"']

    def test_a_span_does_not_cross_a_paragraph_break(self):
        text = 'He said "this was never closed.\n\nA new paragraph that must stay scannable.'
        assert vc._quote_char_spans(text) == []

    def test_a_real_quotation_spanning_two_lines_is_still_one_span(self):
        text = 'She wrote "a quotation that\nwraps across two lines" and stopped.'
        spans = vc._quote_char_spans(text)
        assert [text[start:end] for start, end in spans] == [
            '"a quotation that\nwraps across two lines"'
        ]


class TestMaskForScan:
    def test_blanks_fenced_code(self):
        text = "before\n```\n@dataclass\n```\nafter"
        masked = vc._mask_for_scan(text)
        assert "dataclass" not in masked
        assert "before" in masked
        assert "after" in masked

    def test_blanks_a_works_cited_section(self):
        text = "Prose.\n\n## Works cited\n\nSmith, Blockchain consensus.\n"
        masked = vc._mask_for_scan(text)
        assert "Smith" not in masked
        assert "Prose." in masked

    def test_blanks_inline_code(self):
        masked = vc._mask_for_scan("use `@property` here")
        assert "property" not in masked
        assert "use" in masked
        assert "here" in masked

    def test_blanks_references_section_onward(self):
        text = "Intro text here.\n\n## References\n\n[1] Some Title, Some Venue.\n"
        masked = vc._mask_for_scan(text)
        assert "Intro text here" in masked
        assert "Some Title" not in masked

    def test_no_references_section_leaves_text_untouched(self):
        text = "Just prose, no heading at all.\n"
        assert vc._mask_for_scan(text) == text

    def test_a_section_after_references_stays_scannable(self):
        text = (
            "Intro text here.\n\n"
            "## References\n\n[1] Some Title, Some Venue.\n\n"
            "## Appendix\n\nLifted prose that should still be scanned.\n"
        )
        masked = vc._mask_for_scan(text)
        assert "Some Title" not in masked
        assert "Lifted prose that should still be scanned." in masked


class TestTokenizeDraft:
    def test_flat_word_list_spans_paragraphs(self):
        text = "First paragraph words.\n\nSecond paragraph words.\n"
        words, _ = vc._tokenize_draft(text)
        assert [w.text for w in words] == [
            "first",
            "paragraph",
            "words",
            "second",
            "paragraph",
            "words",
        ]

    def test_paragraph_citekeys_tracks_citations_per_paragraph(self):
        text = "Cites [@smith_2024] here.\n\nCites nothing here.\n"
        _, paragraph_citekeys = vc._tokenize_draft(text)
        assert paragraph_citekeys == [{"smith_2024"}, set()]

    def test_citation_markers_are_not_in_the_word_stream(self):
        words, _ = vc._tokenize_draft("Text citing [@smith_2024] a source.\n")
        assert "smith_2024" not in [w.text for w in words]

    def test_words_inside_quotes_are_flagged_quoted(self):
        words, _ = vc._tokenize_draft('An unquoted word and "a quoted phrase" here.\n')
        by_text = {w.text: w.quoted for w in words}
        assert by_text["unquoted"] is False
        assert by_text["quoted"] is True

    def test_latex_cite_command_is_blanked(self):
        text = "Prior work \\citep[p.~3]{fixture_key_2000} agrees.\n"
        words, keys = vc._tokenize_draft(text, latex=True)
        assert [w.text for w in words] == ["prior", "work", "agrees"]
        assert "fixture_key_2000" in keys[0]

    @pytest.mark.parametrize(
        "command",
        [
            "\\citep[see \\citet{sample_dt_sync_2023}]{sample_dt_overview_2024}",
            "\\citep[{p.~[3]}]{sample_dt_overview_2024}",
            "\\parencite{sample_dt_overview_2024}",
            "\\cite x",
        ],
    )
    def test_every_latex_citation_command_the_gate_reads_is_blanked(self, command):
        words, _ = vc._tokenize_draft(f"Prior work {command} agrees.\n", latex=True)
        assert [w.text for w in words] == ["prior", "work", "agrees"]

    def test_two_latex_quotations_leave_every_word_and_citation(self):
        text = (
            "He says ``the digital twin'' \\citep{sample_dt_overview_2024} "
            "and that ``it must stay'' \\citep{sample_dt_sync_2023}."
        )
        words, cited = vc._tokenize_draft(text, latex=True)
        assert [w.text for w in words] == ("he says the digital twin and that it must stay".split())
        assert [w.text for w in words if w.quoted] == "the digital twin it must stay".split()
        assert cited == [{"sample_dt_overview_2024", "sample_dt_sync_2023"}]

    def test_a_latex_quotation_never_crosses_a_blank_line(self):
        words, _ = vc._tokenize_draft("``open one\n\ntwo'' three", latex=True)
        assert not any(w.quoted for w in words)

    @pytest.mark.parametrize(
        "maths",
        [
            "$f''(x)$",
            "$$f''(x)$$",
            "\\(f''(x)\\)",
            "$a \\$ f''(x)$",
            "\\[f''(x)\\]",
            "\\begin{equation}\nf''(x)\n\\end{equation}",
            "\\begin{align*}f''(x)\\end{align*}",
            "\\\\$f''(x)$",
            "\\\\[2pt] $f''(x)$",
        ],
    )
    def test_a_prime_in_latex_maths_closes_no_quotation(self, maths):
        words, _ = vc._tokenize_draft(f"``open one {maths} two three", latex=True)
        assert not any(w.quoted for w in words)
        words, _ = vc._tokenize_draft(f"``open {maths} two'' three", latex=True)
        assert [w.text for w in words if not w.quoted] == ["three"]

    @pytest.mark.parametrize(
        "before", ["It cost \\$5, a", "Break \\\\[2pt] then", "Take $x$ and $$y$$ as", "One $ sign"]
    )
    def test_a_dollar_sign_outside_the_quotation_leaves_it_quoted(self, before):
        words, _ = vc._tokenize_draft(f"{before} ``quoted'' word", latex=True)
        assert [w.text for w in words if w.quoted] == ["quoted"]

    def test_latex_quotes_are_not_read_in_markdown(self):
        assert vc._quote_char_spans("``one two''") == []

    def test_latex_cite_is_left_alone_without_the_flag(self):
        words, _ = vc._tokenize_draft("See \\citep{fixture_key_2000} now.\n")
        assert "2000" in [w.text for w in words]

    def test_bare_citekey_is_blanked(self):
        text = "Before fixture_key_2000 after words.\n"
        words, _ = vc._tokenize_draft(text, citekeys=frozenset({"fixture_key_2000"}))
        assert [w.text for w in words] == ["before", "after", "words"]
        after = words[1]
        assert text[after.char : after.char_end] == "after"

    def test_bare_citekey_match_is_whole_token_only(self):
        text = "x fixture_key_2000b and fixture_key_2000 end.\n"
        words, _ = vc._tokenize_draft(text, citekeys=frozenset({"fixture_key_2000"}))
        assert [w.text for w in words] == ["x", "fixture", "key", "2000b", "and", "end"]

    def test_an_all_letter_citekey_in_prose_is_read_as_a_word(self):
        text = "The theta wave and theta again.\n"
        words, _ = vc._tokenize_draft(text, citekeys=frozenset({"theta"}))
        assert [w.text for w in words] == ["the", "theta", "wave", "and", "theta", "again"]

    @pytest.mark.parametrize(
        "text", ["As @theta shows, it holds.\n", "As [@theta] shows, it holds.\n"]
    )
    def test_an_all_letter_citekey_beside_citation_syntax_is_blanked(self, text):
        words, _ = vc._tokenize_draft(text, citekeys=frozenset({"theta"}))
        assert [w.text for w in words] == ["as", "shows", "it", "holds"]

    @pytest.mark.parametrize(
        "text",
        [
            "As \\citet{theta} shows, it holds.\n",
            "As \\cite[p.~3]{theta} shows, it holds.\n",
            "As \\citep{other_2024, theta} shows, it holds.\n",
        ],
    )
    def test_an_all_letter_citekey_inside_a_latex_cite_is_blanked(self, text):
        words, _ = vc._tokenize_draft(text, latex=True, citekeys=frozenset({"theta", "other_2024"}))
        assert [w.text for w in words] == ["as", "shows", "it", "holds"]

    @pytest.mark.parametrize("key", ["sample_dt_sync_2023", "Smith2024", "doe:twins", "a-b"])
    def test_a_key_shaped_citekey_is_blanked_anywhere(self, key):
        words, _ = vc._tokenize_draft(f"Before {key} after.\n", citekeys=frozenset({key}))
        assert [w.text for w in words] == ["before", "after"]

    def test_an_all_letter_key_no_longer_cuts_a_copied_run(self, ledger_con, tmp_path):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", TestRecheck.SOURCE)
        add_parsed_item(ledger_con, tmp_path, "theta", "unrelated words only here")
        draft = content_draft(config, "draft.md")
        draft.write_text(f"First: {TestRecheck.SOURCE}.\n")
        findings, *_ = vc.scan_findings(str(draft))
        assert [(f["citekey"], f["span_words"]) for f in findings] == [("uncited_2024", 20)]

    def test_no_ledger_means_no_keys(self, monkeypatch):
        def no_ledger():
            raise ledger.NoLedger("none")

        monkeypatch.setattr(ledger, "reading", no_ledger)
        assert _citekeys._known_citekeys() == frozenset()

    def test_known_keys_come_from_the_ledger(self, ledger_con, tmp_path):
        add_parsed_item(ledger_con, tmp_path, "fixture_key_2000", "alpha beta")
        assert "fixture_key_2000" in _citekeys._known_citekeys()


class TestProjectTerms:
    NAME = "National Institute of Standards and Technology"

    @pytest.fixture(autouse=True)
    def _isolated(self, monkeypatch):
        config.VERBATIM_ALLOWLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(_citekeys, "_known_citekeys", lambda: frozenset())
        monkeypatch.setattr(lexical_scan, "_known_citekeys", lambda: frozenset())

    def _scan(self, ledger_con, tmp_path, monkeypatch, draft_text, terms):
        monkeypatch.setattr(style_exceptions, "terms", lambda: terms)
        add_parsed_item(ledger_con, tmp_path, "cited_2024", f"{self.NAME} sets the rule")
        draft = tmp_path / "draft.md"
        draft.write_text(draft_text)
        return vc.scan_findings(draft)

    def test_declared_term_suppresses_a_run_it_accounts_for(
        self, ledger_con, tmp_path, monkeypatch
    ):
        text = f"[@cited_2024] {self.NAME} sets the rule here.\n"
        findings, _, suppressed, _ = self._scan(
            ledger_con, tmp_path, monkeypatch, text, (self.NAME,)
        )
        assert findings == []
        assert suppressed >= 1

    def test_without_the_term_the_run_is_reported(self, ledger_con, tmp_path, monkeypatch):
        text = f"[@cited_2024] {self.NAME} sets the rule here.\n"
        findings, _, suppressed, _ = self._scan(ledger_con, tmp_path, monkeypatch, text, ())
        assert findings
        assert suppressed == 0

    def test_term_across_a_line_break_is_masked(self, ledger_con, tmp_path, monkeypatch):
        text = "[@cited_2024] National Institute of\nStandards and Technology sets the rule here.\n"
        findings, _, suppressed, _ = self._scan(
            ledger_con, tmp_path, monkeypatch, text, (self.NAME,)
        )
        assert findings == []
        assert suppressed >= 1

    def test_tex_draft_cite_command_is_not_a_run(self, ledger_con, tmp_path, monkeypatch):
        monkeypatch.setattr(style_exceptions, "terms", lambda: ())
        run = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu"
        add_parsed_item(ledger_con, tmp_path, "cited_2024", f"{run} citep p 3 cited 2024")
        draft = tmp_path / "draft.tex"
        draft.write_text(f"Intro {run} \\citep[p.~3]{{cited_2024}}.\n")
        findings, *_ = vc.scan_findings(draft)
        assert findings
        assert all("citep" not in f["draft_text"].lower() for f in findings)


class TestParagraphs:
    def test_splits_exactly_where_the_plain_split_splits(self):
        text = "one\n\ntwo\n  \nthree"
        assert [para for _, para in vc._paragraphs(text)] == re.split(r"\n\s*\n", text)

    def test_each_paragraph_knows_where_it_starts(self):
        text = "one\n\ntwo\n  \nthree"
        for offset, para in vc._paragraphs(text):
            assert text[offset : offset + len(para)] == para

    def test_a_single_paragraph_starts_at_zero(self):
        assert vc._paragraphs("just one") == [(0, "just one")]


class TestLowerOffsets:
    def test_ascii_takes_the_identity_fast_path(self):
        lowered, offsets = vc._lower_offsets("Digital Twin")
        assert lowered == "digital twin"
        assert offsets is None

    def test_a_length_changing_character_gets_a_real_mapping(self):
        lowered, offsets = vc._lower_offsets("İstanbul")
        assert len(lowered) == 9
        assert offsets is not None
        assert offsets[0] == 0
        assert offsets[1] == 0
        assert offsets[2] == 1  # "s"

    def test_the_mapping_covers_every_character_of_the_result(self):
        lowered, offsets = vc._lower_offsets("AİB")
        assert len(offsets) == len(lowered)


class TestLineAt:
    def test_a_position_on_the_first_line_is_line_one(self):
        text = "first\nsecond\nthird"
        assert vc._line_at(vc._newline_offsets(text), 0) == 1

    def test_a_position_after_a_break_is_the_next_line(self):
        text = "first\nsecond\nthird"
        assert vc._line_at(vc._newline_offsets(text), text.index("second")) == 2
        assert vc._line_at(vc._newline_offsets(text), text.index("third")) == 3

    def test_the_newline_character_itself_belongs_to_the_line_it_ends(self):
        text = "first\nsecond"
        assert vc._line_at(vc._newline_offsets(text), text.index("\n")) == 1

    def test_a_text_with_no_breaks_is_all_line_one(self):
        text = "one single line"
        offsets = vc._newline_offsets(text)
        assert offsets == []
        assert vc._line_at(offsets, len(text) - 1) == 1

    def test_it_agrees_with_counting_newlines_at_every_position(self):
        text = "alpha\n\nbeta gamma\ndelta\n\n\nepsilon"
        offsets = vc._newline_offsets(text)
        for pos in range(len(text)):
            assert vc._line_at(offsets, pos) == text.count("\n", 0, pos) + 1


class TestDraftWordOffsets:
    def _spans(self, text):
        words, _ = vc._tokenize_draft(text)
        return [(w.text, text[w.char : w.char_end]) for w in words]

    def test_offsets_slice_the_original_casing_back_out(self):
        assert self._spans("Digital Twin here.\n") == [
            ("digital", "Digital"),
            ("twin", "Twin"),
            ("here", "here"),
        ]

    def test_offsets_survive_a_paragraph_break(self):
        assert self._spans("First para.\n\nSecond Para.\n") == [
            ("first", "First"),
            ("para", "para"),
            ("second", "Second"),
            ("para", "Para"),
        ]

    def test_offsets_survive_a_blanked_citation_marker(self):
        assert self._spans("Twins [@smith_2024] matter.\n") == [
            ("twins", "Twins"),
            ("matter", "matter"),
        ]

    def test_a_marker_with_no_space_around_it_no_longer_welds_two_words(self):
        words, _ = vc._tokenize_draft("twins[@smith_2024]matter\n")
        assert [w.text for w in words] == ["twins", "matter"]

    def test_offsets_survive_a_blanked_code_fence(self):
        text = "Before.\n\n```\nfenced code\n```\n\nAfter.\n"
        assert self._spans(text) == [("before", "Before"), ("after", "After")]

    def test_offsets_survive_a_length_changing_lowercase(self):
        assert self._spans("The İstanbul result.\n") == [
            ("the", "The"),
            ("i\u0307stanbul", "İstanbul"),
            ("result", "result"),
        ]

    def test_offsets_survive_ligatures_and_combining_marks(self):
        assert self._spans("A \ufb01ne cafe\u0301 \U0001d447\u210e.\n") == [
            ("a", "A"),
            ("fine", "\ufb01ne"),
            ("café", "cafe\u0301"),
            ("th", "\U0001d447\u210e"),
        ]

    def test_the_word_stream_is_unchanged_by_carrying_offsets(self):
        text = "The İstanbul Result.\n"
        words, _ = vc._tokenize_draft(text)
        assert [w.text for w in words] == vc.norm(text)


class TestCmdScan:
    def test_min_run_below_index_n_is_rejected(self, ledger_con, tmp_path):
        draft = content_draft(config, "draft.md")
        draft.write_text("Anything.\n")

        with pytest.raises(UsageRefused, match="--min-run must be >=") as raised:
            vc.build_verbatim_scan(draft, min_run=4)
        assert "size, chitragupta.core.overlap.DEFAULT_N) --" in str(raised.value)
        assert isinstance(overlap.DEFAULT_N, int)


class TestMaskAllowlisted:
    def test_masks_a_contiguous_occurrence(self):
        words = ["the", "internet", "of", "things", "is", "growing"]
        mask = vc._mask_allowlisted(words, [("internet", "of", "things")])
        assert mask == [False, True, True, True, False, False]

    def test_no_match_returns_all_false(self):
        words = ["alpha", "beta", "gamma"]
        assert vc._mask_allowlisted(words, [("delta", "epsilon")]) == [False, False, False]

    def test_a_phrase_longer_than_the_span_is_skipped_not_erroring(self):
        words = ["alpha", "beta"]
        assert vc._mask_allowlisted(words, [("alpha", "beta", "gamma")]) == [False, False]

    def test_an_empty_phrase_is_skipped(self):
        assert vc._mask_allowlisted(["alpha"], [()]) == [False]

    def test_overlapping_phrases_or_together_without_double_counting(self):
        words = ["alpha", "beta", "gamma"]
        mask = vc._mask_allowlisted(words, [("alpha", "beta", "gamma"), ("beta",)])
        assert mask == [True, True, True]


class TestMaskAllowlistedStemmed:
    def test_masks_a_stemmed_contiguous_occurrence(self):
        words = ["the", "internets", "of", "things", "is", "growing"]
        mask = vc._mask_allowlisted_stemmed(words, [("internet", "of", "things")])
        assert mask == [False, True, True, True, False, False]

    def test_a_phrase_that_stems_to_nothing_is_skipped(self):
        words = ["alpha", "beta"]
        assert vc._mask_allowlisted_stemmed(words, [("the", "of")]) == [False, False]

    def test_a_phrase_longer_than_the_span_is_skipped_not_erroring(self):
        words = ["alpha", "beta"]
        assert vc._mask_allowlisted_stemmed(words, [("alpha", "beta", "gamma")]) == [False, False]

    def test_no_match_returns_all_false(self):
        words = ["alpha", "beta", "gamma"]
        assert vc._mask_allowlisted_stemmed(words, [("delta", "epsilon")]) == [False, False, False]


class TestLoadAllowlistPhrases:
    def test_missing_file_returns_empty_list(self, isolated_config):
        assert vc._load_allowlist_phrases() == []

    def test_flattens_all_four_categories(self, isolated_config):
        config.VERBATIM_ALLOWLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.VERBATIM_ALLOWLIST_PATH.write_text(
            'acronyms = ["IoT"]\n'
            'phrases = ["software defined networking"]\n'
            'definitions = ["A digital twin is a virtual copy."]\n'
            'paragraphs = ["Some longer boilerplate paragraph text here."]\n'
        )
        phrases = vc._load_allowlist_phrases()
        assert ("iot",) in phrases
        assert ("software", "defined", "networking") in phrases
        assert ("a", "digital", "twin", "is", "a", "virtual", "copy") in phrases
        assert ("some", "longer", "boilerplate", "paragraph", "text", "here") in phrases

    def test_a_category_that_normalizes_to_nothing_is_dropped(self, isolated_config):
        config.VERBATIM_ALLOWLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.VERBATIM_ALLOWLIST_PATH.write_text('phrases = ["!!!", "alpha"]\n')
        assert vc._load_allowlist_phrases() == [("alpha",)]

    def test_missing_categories_default_to_empty(self, isolated_config):
        config.VERBATIM_ALLOWLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.VERBATIM_ALLOWLIST_PATH.write_text('phrases = ["alpha"]\n')
        assert vc._load_allowlist_phrases() == [("alpha",)]

    def test_malformed_toml_raises(self, isolated_config):
        config.VERBATIM_ALLOWLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.VERBATIM_ALLOWLIST_PATH.write_text("not valid toml [[[")
        with pytest.raises(ValueError, match="malformed TOML"):
            vc._load_allowlist_phrases()

    def test_an_unreadable_path_raises_valueerror_not_oserror(self, isolated_config):
        config.VERBATIM_ALLOWLIST_PATH.mkdir(parents=True, exist_ok=True)
        with pytest.raises(ValueError, match="cannot read allowlist"):
            vc._load_allowlist_phrases()

    def test_a_non_string_entry_raises(self, isolated_config):
        config.VERBATIM_ALLOWLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.VERBATIM_ALLOWLIST_PATH.write_text("phrases = [1, 2]\n")
        with pytest.raises(ValueError, match="'phrases' must be a list of strings"):
            vc._load_allowlist_phrases()

    def test_an_unknown_key_raises_rather_than_loading_as_empty(self, isolated_config):
        config.VERBATIM_ALLOWLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.VERBATIM_ALLOWLIST_PATH.write_text('pharses = ["alpha"]\n')
        with pytest.raises(ValueError, match=r"unknown key\(s\) \['pharses'\]"):
            vc._load_allowlist_phrases()


class TestBucket:
    def _finding(self, matched_words, quoted, cites_source):
        return {
            "span_words": matched_words + 100,
            "matched_words": matched_words,
            "quoted": quoted,
            "cites_source": cites_source,
        }

    def test_a_run_at_or_above_the_threshold_is_long(self):
        assert (
            vc._bucket(self._finding(vc.LONG_RUN_WORDS, quoted=False, cites_source=True)) == "long"
        )

    def test_a_run_below_the_threshold_is_short(self):
        assert (
            vc._bucket(self._finding(vc.LONG_RUN_WORDS - 1, quoted=False, cites_source=True))
            == "short"
        )

    def test_quoted_and_cited_is_the_quoted_bucket_regardless_of_length(self):
        assert vc._bucket(self._finding(50, quoted=True, cites_source=True)) == "quoted"

    def test_quoted_but_uncited_buckets_by_length_instead(self):
        assert vc._bucket(self._finding(50, quoted=True, cites_source=False)) == "long"
        assert vc._bucket(self._finding(5, quoted=True, cites_source=False)) == "short"


class TestParagraphLocator:
    def test_a_run_in_the_first_paragraph_is_paragraph_one(self, ledger_con, tmp_path):
        shared = "the quick brown fox jumps over the lazy dog repeatedly today"
        draft = _content_draft(tmp_path, f"{shared}\n")
        add_parsed_item(ledger_con, tmp_path, "src_2024", f"Intro. {shared}. More.")

        findings, _, _, _ = vc.scan_findings(str(draft))

        assert findings[0]["paragraph"] == 1
        assert findings[0]["end_paragraph"] == 1

    def test_paragraphs_are_counted_not_lines(self, ledger_con, tmp_path):
        shared = "the quick brown fox jumps over the lazy dog repeatedly today"
        body = f"First para.\n\nSecond para,\nwrapped over two lines.\n\n{shared}\n"
        draft = _content_draft(tmp_path, body)
        add_parsed_item(ledger_con, tmp_path, "src_2024", f"Intro. {shared}. More.")

        findings, _, _, _ = vc.scan_findings(str(draft))

        found = findings[0]
        assert found["paragraph"] == 3
        assert found["line"] == 6


class TestEveryRenderedSurfaceCarriesTheLocators:
    def test_the_markdown_report(self):
        rendered = vc.render_scan_markdown(
            Path("content/drafts/t/survey.md"), vc.ScanResult([_located_finding()], 8), "cmd"
        )
        assert "p.7" in rendered
        assert "At draft line 35, paragraph 9." in rendered


class TestBucketTitle:
    def test_long(self):
        assert vc._bucket_title("long") == f"Long runs (>= {vc.LONG_RUN_WORDS} words of evidence)"

    def test_long_does_not_claim_the_words_were_matched(self):
        assert "matched" not in vc._bucket_title("long")

    def test_short(self):
        assert vc._bucket_title("short") == "Short runs"

    def test_quoted(self):
        assert vc._bucket_title("quoted") == "Quoted runs"


def _rendered_finding(tier, **overrides) -> dict:
    finding = {
        "citekey": "source_2024",
        "page": 7,
        "end_page": 7,
        "tier": tier,
        "span_words": 31,
        "matched_words": 31,
        "fragment": "the draft s own words flattened",
        "context": "before the draft s own words flattened after",
        "cites_source": True,
        "quoted": False,
        "score": 0.404 if tier == "embedding" else None,
        "source_text": "The source's own, differently worded sentence."
        if tier == "embedding"
        else None,
    }
    finding.update(overrides)
    return finding


def _located_finding(**overrides):
    base = _rendered_finding("exact")
    base.update({"line": 35, "paragraph": 9, "end_paragraph": 9, "page": 7, "end_page": 7})
    base.update(overrides)
    return base


class TestWordsNote:
    def test_a_deterministic_tier_reports_matched_words_unchanged(self):
        assert words_note(_rendered_finding("exact")) == "31 words"

    def test_a_deterministic_tier_still_qualifies_a_partial_match(self):
        finding = _rendered_finding("skip-gram", span_words=40, matched_words=23)
        assert words_note(finding) == "40 words, 23 matched"

    def test_an_embedding_finding_says_aligned_not_matched(self):
        assert words_note(_rendered_finding("embedding")) == "31 words aligned"
        assert "matched" not in words_note(_rendered_finding("embedding"))

    def test_an_embedding_finding_names_the_sentence_units_when_they_differ(self):
        finding = _rendered_finding("embedding", span_words=40, matched_words=23)
        assert words_note(finding) == "40 words aligned, 23 in matched sentence(s)"


class TestBothSidesOfAnEmbeddingFinding:
    def test_a_deterministic_tier_prints_one_unlabelled_block(self):
        rendered = vc.render_scan_markdown(
            Path("content/drafts/t/survey.md"),
            vc.ScanResult([_rendered_finding("exact")], 8),
            "cmd",
        )
        assert "> the draft s own words flattened" in rendered
        assert "\nDraft:\n" not in rendered
        assert "\nSource:\n" not in rendered

    def test_an_embedding_finding_prints_both_sides_labelled(self):
        rendered = vc.render_scan_markdown(
            Path("content/drafts/t/survey.md"),
            vc.ScanResult([_rendered_finding("embedding")], 8),
            "cmd",
        )
        assert "\nDraft:\n" in rendered
        assert "\nSource:\n" in rendered
        assert rendered.index("\nDraft:\n") < rendered.index("\nSource:\n")
        assert "the draft s own words flattened" in rendered.replace("**", "")
        assert "The source's own, differently worded sentence." in rendered.replace("**", "")

    def test_a_source_passage_containing_newlines_stays_one_blockquote(self):
        finding = _rendered_finding(
            "embedding", source_text="The source's own\nwording, wrapped\n\nacross lines."
        )

        rendered = vc.render_scan_markdown(
            Path("content/drafts/t/survey.md"), vc.ScanResult([finding], 8), "cmd"
        )

        lines = rendered.splitlines()
        quote = lines[lines.index("Source:") + 2]
        assert quote.startswith("> ")
        assert {"wording,", "wrapped", "across", "lines."} <= set(
            quote.replace("**", "").replace("~~", "").split()
        )


def scan_command(draft, min_run, limit=None, write=False):
    arguments = {"draft": draft, "min_run": min_run, "gap": 1, "limit": limit, "write": write}
    return SCAN.command(arguments)


class TestScanCommand:
    def test_leaves_the_default_floor_out_whether_given_or_resolved(self):
        assert scan_command("d.md", 8) == "python -m chitragupta.review verbatim scan d.md --json"
        assert scan_command("d.md", None) == scan_command("d.md", 8)

    def test_records_a_floor_other_than_the_default(self):
        assert scan_command("d.md", 12) == (
            "python -m chitragupta.review verbatim scan d.md --min-run 12 --json"
        )

    def test_records_a_limit_only_when_one_was_given(self):
        assert "--limit" not in scan_command("d.md", 8)
        assert "--limit 3" in scan_command("d.md", 8, limit=3)

    def test_records_write_and_json(self):
        command = scan_command("d.md", 8, write=True)
        assert command.endswith("--write --json")

    def test_a_draft_path_with_a_space_stays_re_runnable(self):
        assert "'my draft.md'" in scan_command("my draft.md", 8)


class TestFindingLocators:
    def _payload(self, draft, capsys, **kwargs):
        return printed(vc.build_verbatim_scan(draft, **kwargs))

    def _planted(self, ledger_con, tmp_path, prefix="Connective prose citing nobody: "):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "uncited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(f"{prefix}Alpha Beta gamma delta epsilon zeta eta theta.\n")
        return draft

    def test_draft_text_slices_the_draft_as_written(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)

        finding = self._payload(draft, capsys)["findings"][0]

        text = draft.read_text()
        assert text[finding["char_start"] : finding["char_end"]] == finding["draft_text"]

    def test_draft_text_keeps_the_casing_the_normalised_fragment_lost(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        finding = self._payload(draft, capsys)["findings"][0]

        assert finding["fragment"] == "alpha beta gamma delta epsilon zeta eta theta"
        assert finding["draft_text"] == "Alpha Beta gamma delta epsilon zeta eta theta"

    def test_draft_text_keeps_a_citation_marker_sitting_inside_the_run(
        self, ledger_con, tmp_path, capsys
    ):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text("Text: alpha beta gamma [@cited_2024] delta epsilon zeta eta theta.\n")

        finding = self._payload(draft, capsys)["findings"][0]

        assert "[@cited_2024]" in finding["draft_text"]
        assert "cited_2024" not in finding["fragment"]

    def test_line_is_the_one_based_line_of_the_runs_first_word(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path, prefix="Heading line.\n\nSecond line: ")

        finding = self._payload(draft, capsys)["findings"][0]

        assert finding["line"] == 3

    def test_a_run_spanning_a_line_break_carries_the_break(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "uncited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text("Prose: alpha beta gamma delta\nepsilon zeta eta theta.\n")

        finding = self._payload(draft, capsys)["findings"][0]

        assert "\n" in finding["draft_text"]
        assert (
            draft.read_text()[finding["char_start"] : finding["char_end"]] == finding["draft_text"]
        )

    def test_the_span_covers_interior_punctuation_but_stops_at_the_last_word(
        self, ledger_con, tmp_path, capsys
    ):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "uncited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text('Prose: "Alpha beta-gamma, delta epsilon zeta eta theta." End.\n')

        finding = self._payload(draft, capsys)["findings"][0]

        text = draft.read_text()
        assert finding["draft_text"] == "Alpha beta-gamma, delta epsilon zeta eta theta"
        assert text[finding["char_end"] : finding["char_end"] + 2] == '."'
        assert text[finding["char_start"] - 1] == '"'

    def test_the_id_is_stable_across_an_edit_elsewhere_in_the_draft(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)
        before = self._payload(draft, capsys)["findings"][0]

        draft.write_text("A new opening sentence.\n\n" + draft.read_text())
        after = self._payload(draft, capsys)["findings"][0]

        assert before["id"] == after["id"]
        assert before["start"] != after["start"]

    def test_the_id_changes_when_the_matched_wording_changes(self, ledger_con, tmp_path, capsys):
        source = (
            "one two three four five six seven eight nine ten eleven twelve "
            "thirteen fourteen fifteen sixteen seventeen eighteen"
        )
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", source)
        draft = content_draft(config, "draft.md")
        draft.write_text(f"Prose: {source} end.\n")
        before = self._payload(draft, capsys)["findings"][0]

        draft.write_text(draft.read_text().replace(" nine ", " ninexx "))
        after = self._payload(draft, capsys)["findings"][0]

        assert before["span_words"] == after["span_words"] == 18
        assert before["id"] != after["id"]

    def test_the_id_is_a_short_hex_digest(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)

        finding = self._payload(draft, capsys)["findings"][0]

        assert re.fullmatch(r"[0-9a-f]{12}", finding["id"])

    def test_an_unscannable_request_still_raises_rather_than_emitting_json(
        self, ledger_con, tmp_path
    ):
        draft = content_draft(config, "draft.md")
        draft.write_text("Anything.\n")

        with pytest.raises(UsageRefused, match="--min-run must be >="):
            vc.build_verbatim_scan(draft, min_run=4)


class TestRecheck:
    SOURCE = (
        "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu "
        "nu xi omicron pi rho sigma tau upsilon"
    )
    OTHER = (
        "one two three four five six seven eight nine ten eleven twelve "
        "thirteen fourteen fifteen sixteen"
    )

    def _planted(self, ledger_con, tmp_path):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", self.SOURCE)
        add_parsed_item(ledger_con, tmp_path, "other_2024", self.OTHER)
        draft = content_draft(config, "draft.md")
        draft.write_text(f"First: {self.SOURCE}.\n\nSecond: {self.OTHER}.\n")
        return draft

    def _baseline(self, draft, tmp_path, **kwargs):
        findings, min_run, suppressed, not_run = vc.scan_findings(str(draft), **kwargs)
        command = SCAN.command({"draft": str(draft), **kwargs, "min_run": min_run})
        payload = vc.scan_payload(
            str(draft),
            vc.ScanResult(
                findings,
                min_run,
                gap=kwargs.get("gap", 1),
                limit=kwargs.get("limit"),
                suppressed=suppressed,
                not_run=not_run,
            ),
            command,
        )
        path = tmp_path / "baseline.json"
        path.write_text(json.dumps(payload, indent=2))
        return path

    def _recheck(self, draft, baseline, capsys):
        return printed(vc.build_verbatim_recheck(draft, str(baseline)))

    def test_an_unchanged_draft_resolves_nothing_and_breaks_nothing(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)

        result = self._recheck(draft, baseline, capsys)

        assert result["resolved"] == []
        assert result["new"] == []
        assert result["objective_delta"] == 0
        assert len(result["persisting"]) == 2

    def test_a_repaired_finding_reports_as_resolved(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        target = next(
            f
            for f in json.loads(baseline.read_text())["findings"]
            if f["citekey"] == "uncited_2024"
        )

        draft.write_text(
            draft.read_text().replace(
                target["draft_text"], "a wholly unrelated sentence of our own"
            )
        )
        result = self._recheck(draft, baseline, capsys)

        assert [f["id"] for f in result["resolved"]] == [target["id"]]
        assert target["id"] not in [f["id"] for f in result["persisting"]]
        assert result["objective_delta"] == -1

    def test_the_edit_can_be_built_from_the_baselines_own_draft_text(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)

        for finding in json.loads(baseline.read_text())["findings"]:
            assert finding["draft_text"] in draft.read_text()

    def test_a_rewrite_that_introduces_new_overlap_reports_it_as_new(
        self, ledger_con, tmp_path, capsys
    ):
        third = (
            "red orange yellow green blue indigo violet white black grey "
            "silver golden copper bronze"
        )
        draft = self._planted(ledger_con, tmp_path)
        add_parsed_item(ledger_con, tmp_path, "third_2024", third)
        baseline = self._baseline(draft, tmp_path)
        target = next(
            f
            for f in json.loads(baseline.read_text())["findings"]
            if f["citekey"] == "uncited_2024"
        )

        draft.write_text(draft.read_text().replace(target["draft_text"], third))
        result = self._recheck(draft, baseline, capsys)

        assert [f["id"] for f in result["resolved"]] == [target["id"]]
        assert [f["citekey"] for f in result["new"]] == ["third_2024"]
        assert result["objective_delta"] == 0

    def test_two_identical_runs_share_an_id_and_one_repair_understates(
        self, ledger_con, tmp_path, capsys
    ):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", self.SOURCE)
        draft = content_draft(config, "draft.md")
        draft.write_text(f"First: {self.SOURCE}.\n\nAgain: {self.SOURCE}.\n")
        baseline = self._baseline(draft, tmp_path)
        assert len({f["id"] for f in json.loads(baseline.read_text())["findings"]}) == 1

        draft.write_text(f"First: {self.SOURCE}.\n\nAgain: nothing borrowed here.\n")
        result = self._recheck(draft, baseline, capsys)

        assert result["resolved"] == []
        assert result["objective_delta"] == -1

    def test_the_floor_comes_from_the_baseline_not_from_a_flag(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path, min_run=18, gap=2)

        result = self._recheck(draft, baseline, capsys)

        assert (result["min_run"], result["gap"]) == (18, 2)
        assert [f["citekey"] for f in result["persisting"]] == ["uncited_2024"]

    def test_objective_counts_exclude_the_quoted_bucket(self, ledger_con, tmp_path, capsys):
        add_parsed_item(ledger_con, tmp_path, "cited_2024", self.SOURCE)
        draft = content_draft(config, "draft.md")
        draft.write_text(f'As [@cited_2024] has it, "{self.SOURCE}" exactly.\n')
        baseline = self._baseline(draft, tmp_path)

        result = self._recheck(draft, baseline, capsys)

        assert [f["severity"] for f in result["persisting"]] == ["quoted"]
        assert (result["objective_before"], result["objective_after"]) == (0, 0)

    def test_objective_counts_exclude_the_embedding_tier(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        embed_finding = dict(payload["findings"][0])
        embed_finding.update({"id": "synthetic-embedding-finding", "tier": "embedding"})
        payload["findings"].append(embed_finding)
        baseline.write_text(json.dumps(payload, indent=2))

        result = self._recheck(draft, baseline, capsys)

        assert result["objective_before"] == 2
        assert "synthetic-embedding-finding" in [f["id"] for f in result["resolved"]]

    def test_a_baseline_missing_tier_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        for finding in payload["findings"]:
            del finding["tier"]
        baseline.write_text(json.dumps(payload, indent=2))

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(baseline))
        assert "tier" in str(exc.value)

    def test_no_drift_warning_on_an_unchanged_host(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)

        result = self._recheck(draft, baseline, capsys)

        assert result["warnings"] == []

    def test_a_baseline_recording_different_tier_availability_warns(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        payload["tiers_not_run"] = []
        baseline.write_text(json.dumps(payload, indent=2))

        result = self._recheck(draft, baseline, capsys)

        assert any("tier availability changed" in w for w in result["warnings"])

    def test_a_baseline_with_a_different_corpus_key_warns(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        payload["corpus_key"] = "corpus-some-other-model"
        baseline.write_text(json.dumps(payload, indent=2))

        result = self._recheck(draft, baseline, capsys)

        assert any("corpus key changed" in w for w in result["warnings"])

    def test_a_baseline_missing_tiers_not_run_is_not_treated_as_a_mismatch(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        del payload["tiers_not_run"]
        baseline.write_text(json.dumps(payload, indent=2))

        result = self._recheck(draft, baseline, capsys)

        assert result["warnings"] == []

    def test_a_baseline_missing_corpus_key_is_not_treated_as_a_mismatch(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        del payload["corpus_key"]
        baseline.write_text(json.dumps(payload, indent=2))

        result = self._recheck(draft, baseline, capsys)

        assert result["warnings"] == []

    def test_a_finding_whose_source_left_the_index_is_not_resolved(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        (config.PARSED_DIR / "other_2024.txt").unlink()

        result = self._recheck(draft, baseline, capsys)

        assert result["resolved"] == []
        assert result["objective_delta"] == 0
        assert [f["citekey"] for f in result["persisting"]] == ["uncited_2024"]
        assert any("other_2024" in w and "not compared" in w for w in result["warnings"])

    def test_with_every_source_gone_nothing_is_resolved(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        shutil.move(str(config.PARSED_DIR), str(tmp_path / "away"))

        result = self._recheck(draft, baseline, capsys)

        assert (result["resolved"], result["new"], result["objective_delta"]) == ([], [], 0)
        assert (result["objective_before"], result["objective_after"]) == (0, 0)

    def test_a_baseline_finding_with_a_malformed_citekey_reads_as_resolved_not_a_crash(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        payload["findings"].append({**payload["findings"][0], "id": "odd", "citekey": ["x"]})
        baseline.write_text(json.dumps(payload))

        result = self._recheck(draft, baseline, capsys)

        assert [f["id"] for f in result["resolved"]] == ["odd"]

    def test_a_real_repair_beside_a_gone_source_is_still_resolved(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        (config.PARSED_DIR / "other_2024.txt").unlink()
        draft.write_text(f"Second: {self.OTHER}.\n")

        result = self._recheck(draft, baseline, capsys)

        assert [f["citekey"] for f in result["resolved"]] == ["uncited_2024"]
        assert result["objective_delta"] == -1

    def test_a_baseline_of_another_draft_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        other = content_draft(config, "other.md")
        other.write_text("Nothing copied here at all.\n")
        baseline = self._baseline(draft, tmp_path)

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(other, str(baseline))
        assert exc.value.exit_code == 2
        assert "draft.md" in str(exc.value) and "other.md" in str(exc.value)

    def test_a_baseline_of_the_same_stem_with_another_suffix_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        latex = draft.with_suffix(".tex")
        latex.write_text("Nothing copied here at all.\n")
        baseline = self._baseline(draft, tmp_path)

        with pytest.raises(UsageRefused):
            vc.build_verbatim_recheck(latex, str(baseline))

    @pytest.mark.parametrize(
        "recorded", ["/moved/elsewhere/content/draft.md", "content\\draft.md", None]
    )
    def test_a_baseline_of_this_draft_from_elsewhere_or_older_is_accepted(
        self, ledger_con, tmp_path, capsys, recorded
    ):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        if recorded is None:
            del payload["draft"]
        else:
            payload["draft"] = recorded
        baseline.write_text(json.dumps(payload))

        assert self._recheck(draft, baseline, capsys)["objective_delta"] == 0

    def test_a_capped_baseline_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path, limit=1)

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(baseline))
        assert "--limit" in str(exc.value)

    def test_a_baseline_that_is_not_json_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        baseline = tmp_path / "baseline.json"
        baseline.write_text("not json at all")

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(baseline))
        assert "not a verbatim scan payload" in str(exc.value)

    def test_a_missing_baseline_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(tmp_path / "nope.json"))
        assert "nope.json" in str(exc.value)

    def test_a_baseline_predating_the_locators_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        baseline = tmp_path / "baseline.json"
        baseline.write_text(
            json.dumps(
                {
                    "aid": "verbatim",
                    "min_run": 8,
                    "gap": 1,
                    "limit": None,
                    "findings": [{"citekey": "uncited_2024", "span_words": 20, "severity": "long"}],
                }
            )
        )

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(baseline))
        assert "predates" in str(exc.value)

    def test_a_baseline_missing_its_floor_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        baseline = tmp_path / "baseline.json"
        baseline.write_text(json.dumps({"aid": "verbatim", "limit": None, "findings": []}))

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(baseline))
        assert "predates" in str(exc.value)

    def test_an_empty_baseline_is_not_mistaken_for_an_old_one(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = tmp_path / "baseline.json"
        baseline.write_text(
            json.dumps({"aid": "verbatim", "min_run": 8, "gap": 1, "limit": None, "findings": []})
        )

        result = self._recheck(draft, baseline, capsys)

        assert result["objective_before"] == 0
        assert len(result["new"]) == 2

    def test_a_baseline_missing_a_field_recheck_prints_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        for finding in payload["findings"]:
            del finding["end_page"]
        baseline.write_text(json.dumps(payload, indent=2))

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(baseline))
        assert "end_page" in str(exc.value)

    @pytest.mark.parametrize("key", ["min_run", "gap"])
    @pytest.mark.parametrize("value", ["8", 8.0, True, None, [8]])
    def test_a_non_int_min_run_or_gap_is_refused_not_typeerrored(
        self, ledger_con, tmp_path, key, value
    ):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        payload[key] = value
        baseline.write_text(json.dumps(payload, indent=2))

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(baseline))
        assert key in str(exc.value)

    def test_every_field_recheck_prints_is_one_scan_actually_writes(self):
        assert set(vc._BASELINE_FIELDS) <= set(vc._PAYLOAD_FIELDS) | {"severity"}

    def test_a_findings_list_of_the_wrong_shape_is_refused_not_crashed_on(
        self, ledger_con, tmp_path
    ):
        draft = self._planted(ledger_con, tmp_path)
        baseline = tmp_path / "baseline.json"
        baseline.write_text(
            json.dumps(
                {
                    "aid": "verbatim",
                    "min_run": 8,
                    "gap": 1,
                    "limit": None,
                    "findings": [42],
                }
            )
        )

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(baseline))
        assert "predates" in str(exc.value)

    def test_another_aids_payload_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        baseline = tmp_path / "baseline.json"
        baseline.write_text(json.dumps({"aid": "coverage", "findings": []}))

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(baseline))
        assert "not a verbatim scan payload" in str(exc.value)

    def _reversioned(self, draft, tmp_path, version):
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        payload["version"] = version
        baseline.write_text(json.dumps(payload, indent=2))
        return baseline

    def test_a_baseline_from_an_earlier_release_series_is_refused(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._reversioned(draft, tmp_path, "5.4.0")

        with pytest.raises(UsageRefused) as exc:
            vc.build_verbatim_recheck(draft, str(baseline))
        assert "5.4.0" in str(exc.value)
        assert "Re-scan" in str(exc.value)

    def test_a_patch_level_difference_is_accepted_silently(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        current = ".".join(review.version().split(".")[:2])
        baseline = self._reversioned(draft, tmp_path, f"{current}.99")

        result = self._recheck(draft, baseline, capsys)

        assert result["baseline_version"] == f"{current}.99"
        assert len(result["persisting"]) == 2

    def test_an_unknowable_version_is_not_treated_as_a_mismatch(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._reversioned(draft, tmp_path, "unknown")

        result = self._recheck(draft, baseline, capsys)

        assert result["baseline_version"] == "unknown"

    def test_a_non_string_version_is_not_treated_as_a_mismatch(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._reversioned(draft, tmp_path, 5)

        result = self._recheck(draft, baseline, capsys)

        assert result["baseline_version"] == 5

    def test_it_publishes_findings_in_the_same_shape_scan_does(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)

        result = self._recheck(draft, baseline, capsys)

        expected = list(json.loads(baseline.read_text())["findings"][0])
        for finding in result["persisting"] + result["new"]:
            assert list(finding) == expected

    def test_the_payload_carries_the_envelope_every_aid_shares(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)

        result = self._recheck(draft, baseline, capsys)

        assert result["aid"] == "verbatim"
        assert result["draft"] == str(draft)
        assert "never a verdict" in result["notice"]
        assert "recheck" in result["command"]
        assert result["baseline"] == str(baseline)


def _content_draft(tmp_path, text, name="draft.md"):
    path = tmp_path / "content" / "drafts" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


class TestCliDispatch:
    def test_overlap_mode_via_subprocess(self, tmp_path):
        draft = _content_draft(tmp_path, "Some claim citing nonexistent_key_2024.\n")

        result = run_python(
            "-m",
            "chitragupta.review",
            "verbatim",
            "overlap",
            str(draft),
            "nonexistent_key_2024",
            env={**os.environ, "CONTENT_DIR": str(tmp_path / "content")},
        )
        assert result.returncode == 0
        assert "no source text for nonexistent_key_2024" in result.stdout

    def test_scan_mode_via_subprocess(self, ledger_con, tmp_path):
        draft = _content_draft(tmp_path, "Nothing to see here at all.\n")

        result = run_python(
            "-m",
            "chitragupta.review",
            "verbatim",
            "scan",
            str(draft),
            "--min-run",
            "8",
            "--gap",
            "1",
            env={**os.environ, "CONTENT_DIR": str(tmp_path / "content")},
        )
        assert result.returncode == 0
        assert "no verbatim run" in result.stdout

    def test_scan_json_mode_via_subprocess_prints_only_the_payload(self, ledger_con, tmp_path):
        draft = _content_draft(tmp_path, "Nothing to see here at all.\n")

        result = run_python(
            "-m",
            "chitragupta.review",
            "verbatim",
            "scan",
            str(draft),
            "--json",
            env={**os.environ, "CONTENT_DIR": str(tmp_path / "content")},
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["aid"] == "verbatim"

    def test_locate_needs_no_draft_and_so_skips_the_draft_check(self, tmp_path):
        result = run_python(
            "-m",
            "chitragupta.review",
            "verbatim",
            "locate",
            "nonexistent_key_2024",
            "a phrase",
            env={**os.environ, "CONTENT_DIR": str(tmp_path / "content")},
        )
        assert result.returncode == 0, result.stderr
        assert "nonexistent_key_2024" in result.stdout

    def test_a_draft_outside_the_content_dir_is_refused(self, tmp_path):
        outside = tmp_path / "outside.md"
        outside.write_text("Anything.\n")

        result = run_python(
            "-m",
            "chitragupta.review",
            "verbatim",
            "scan",
            str(outside),
            env={**os.environ, "CONTENT_DIR": str(tmp_path / "content")},
        )
        assert result.returncode == 1
        assert "outside the content directory" in result.stderr

    def test_unknown_mode_is_a_usage_error(self, tmp_path):
        result = run_python("-m", "chitragupta.review", "verbatim", "bogus-mode")
        assert result.returncode == 2
        assert "invalid choice: 'bogus-mode'" in result.stderr

    def test_no_mode_prints_this_aids_usage_and_exits_zero(self, tmp_path):
        result = run_python("-m", "chitragupta.review", "verbatim")
        assert result.returncode == 0
        assert "Usage: python -m chitragupta.review verbatim" in result.stdout

    def test_overlap_mode_missing_arguments_exits_cleanly(self, tmp_path):
        result = run_python("-m", "chitragupta.review", "verbatim", "overlap", "only-one-arg")
        assert result.returncode == 2
        assert "Usage: python -m chitragupta.review verbatim overlap" in result.stderr

    def test_scan_mode_missing_draft_exits_cleanly(self, tmp_path):
        result = run_python("-m", "chitragupta.review", "verbatim", "scan")
        assert result.returncode == 2
        assert "Usage: python -m chitragupta.review verbatim scan" in result.stderr

    def test_overlap_mode_extra_positional_argument_exits_cleanly(self, tmp_path):
        result = run_python(
            "-m", "chitragupta.review", "verbatim", "overlap", "draft.md", "citekey", "extra"
        )
        assert result.returncode == 2
        assert "unrecognized arguments: extra" in result.stderr

    def test_overlap_mode_n_below_one_exits_cleanly(self, tmp_path):
        result = run_python(
            "-m", "chitragupta.review", "verbatim", "overlap", "draft.md", "citekey", "--n", "0"
        )
        assert result.returncode == 2
        assert "--n must be >= 1" in result.stderr

    def test_scan_mode_extra_positional_argument_exits_cleanly(self, tmp_path):
        result = run_python("-m", "chitragupta.review", "verbatim", "scan", "draft.md", "extra")
        assert result.returncode == 2
        assert "unrecognized arguments: extra" in result.stderr

    def test_scan_mode_negative_gap_exits_cleanly(self, tmp_path):
        result = run_python(
            "-m", "chitragupta.review", "verbatim", "scan", "draft.md", "--gap", "-1"
        )
        assert result.returncode == 2
        assert "--gap must be >= 0" in result.stderr

    def test_scan_mode_limit_zero_exits_cleanly(self, tmp_path):
        result = run_python(
            "-m", "chitragupta.review", "verbatim", "scan", "draft.md", "--limit", "0"
        )
        assert result.returncode == 2
        assert "--limit must be >= 1" in result.stderr

    def test_scan_mode_min_run_below_index_n_exits_cleanly(self, ledger_con, tmp_path):
        draft = _content_draft(tmp_path, "Anything.\n")

        result = run_python(
            "-m",
            "chitragupta.review",
            "verbatim",
            "scan",
            str(draft),
            "--min-run",
            "4",
            env={**os.environ, "CONTENT_DIR": str(tmp_path / "content")},
        )
        assert result.returncode == 2
        assert "--min-run must be >=" in result.stderr

    def test_locate_mode_missing_arguments_exits_cleanly(self, tmp_path):
        result = run_python("-m", "chitragupta.review", "verbatim", "locate", "only-one-arg")
        assert result.returncode == 2
        assert "Usage: python -m chitragupta.review verbatim locate" in result.stderr


class FakeScopeEmbedder:
    def __init__(self, scores):
        self.scores = scores

    def encode(self, texts):
        return list(texts)

    def encode_source(self, citekey, texts):
        return self.encode(texts)

    def encode_lists(self, texts):
        return [[float(len(text))] for text in texts]

    def similarity(self, left, right):
        return [
            [
                max(
                    (score for (a, b), score in self.scores.items() if a in first and b in second),
                    default=0.0,
                )
                for second in right
            ]
            for first in left
        ]


@pytest.fixture
def tier3(monkeypatch, ledger_con):
    def install(scores, sections=None, missing=frozenset()):
        class FakeCollection:
            def get(self, where, include=None, limit=None, offset=None):
                if include == ["embeddings"]:
                    return {"ids": [], "embeddings": []}
                wanted = where["citekey"]["$in"]
                rows = [{"citekey": k} for k in wanted if k not in missing][offset or 0 :]
                return {"ids": [f"row{i}" for i in range(len(rows))], "metadatas": rows}

        scope = _embed_match.Scope(
            sections if sections is not None else {"Section": ["source_2024"]},
            FakeCollection(),
            ledger_con,
            FakeScopeEmbedder(scores),
        )
        monkeypatch.setattr(_embed_match, "open_scope", lambda draft: (scope, None))
        monkeypatch.setattr(style_exceptions, "terms", lambda: ())
        return scope

    return install


def _tier3_draft(text):
    path = config.DRAFTS_DIR / "topic" / "draft.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _add_sidecar(citekey, records):
    path = config.DOCLING_DIR / f"{citekey}.passages.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records), encoding="utf-8")


class TestEmbeddingTier:
    def test_a_restatement_is_reported_with_its_tier_and_score(self, ledger_con, tmp_path, tier3):
        add_parsed_item(ledger_con, tmp_path, "source_2024", "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [
                {
                    "text": "Firms save their return on investment while adapting to "
                    "modern technologies with minimal risk.",
                    "label": "text",
                    "page": 9,
                },
            ],
        )
        tier3({("protecting", "save their"): 0.95})
        draft = _tier3_draft(
            "# Section\n\nThe study reports a strategy of protecting profit "
            "while adopting new tooling at low exposure.\n"
        )

        findings, _min_run, _suppressed, not_run = vc.scan_findings(str(draft))

        [found] = [f for f in findings if f["tier"] == "embedding"]
        assert found["citekey"] == "source_2024"
        assert found["page"] == found["end_page"] == 9
        assert found["score"] > 0
        assert not_run == []

    def test_the_finding_locates_itself_in_the_draft_as_written(self, ledger_con, tmp_path, tier3):
        add_parsed_item(ledger_con, tmp_path, "source_2024", "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [
                {"text": "A restated claim about the subject.", "label": "text", "page": 2},
            ],
        )
        tier3({("protecting", "restated claim"): 0.95})
        body = "# Section\n\nThe study reports a strategy of protecting profit here.\n"
        draft = _tier3_draft(body)

        findings, _, _, _ = vc.scan_findings(str(draft))

        [found] = [f for f in findings if f["tier"] == "embedding"]
        assert body[found["char_start"] : found["char_end"]] == found["draft_text"]

    def test_the_finding_carries_the_source_passage_it_aligned_against(
        self, ledger_con, tmp_path, tier3
    ):
        add_parsed_item(ledger_con, tmp_path, "source_2024", "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [
                {"text": "A restated claim about the subject.", "label": "text", "page": 2},
            ],
        )
        tier3({("protecting", "restated claim"): 0.95})
        draft = _tier3_draft(
            "# Section\n\nThe study reports a strategy of protecting profit here.\n"
        )

        findings, _, _, _ = vc.scan_findings(str(draft))

        [found] = [f for f in findings if f["tier"] == "embedding"]
        assert found["source_text"] == "A restated claim about the subject."
        assert found["source_text"] != found["fragment"]

    def test_a_deterministic_tier_reports_no_separate_source_side(self, ledger_con, tmp_path):
        draft = _content_draft(
            tmp_path, "A phrase repeated verbatim from the corpus source text here.\n"
        )
        add_parsed_item(
            ledger_con,
            tmp_path,
            "source_2024",
            "A phrase repeated verbatim from the corpus source text here.",
        )

        findings, _, _, _ = vc.scan_findings(str(draft))

        assert findings
        assert all(f["source_text"] is None for f in findings)

    def test_a_passage_a_deterministic_tier_already_found_is_not_reported_twice(
        self, ledger_con, tmp_path, tier3
    ):
        shared = "alpha beta gamma delta epsilon zeta eta theta iota kappa"
        add_parsed_item(ledger_con, tmp_path, "source_2024", shared)
        _add_sidecar(
            "source_2024",
            [
                {"text": shared + ".", "label": "text", "page": 1},
            ],
        )
        tier3({("alpha", "alpha"): 0.95})
        draft = _tier3_draft(f"# Section\n\n{shared} and then some more prose.\n")

        findings, _, _, _ = vc.scan_findings(str(draft))

        assert [f["tier"] for f in findings if f["tier"] == "embedding"] == []
        assert any(f["tier"] == "exact" for f in findings)

    def test_a_real_paraphrase_survives_the_cap_when_the_same_section_also_quotes(
        self, ledger_con, tmp_path, tier3
    ):
        shared = "alpha beta gamma delta epsilon zeta eta theta iota kappa"
        add_parsed_item(ledger_con, tmp_path, "quoted_2024", shared)
        _add_sidecar("quoted_2024", [{"text": shared + ".", "label": "text", "page": 1}])
        add_parsed_item(ledger_con, tmp_path, "paraphrased_2024", "unrelated corpus text")
        _add_sidecar(
            "paraphrased_2024",
            [
                {
                    "text": "Firms save their return on investment while adapting to "
                    "modern technologies with minimal risk.",
                    "label": "text",
                    "page": 9,
                },
            ],
        )
        tier3(
            {("alpha", "alpha"): 0.95, ("protecting", "save their"): 0.85},
            sections={"Section": ["quoted_2024", "paraphrased_2024"]},
        )
        draft = _tier3_draft(
            f"# Section\n\n{shared} and then some more prose. The study reports a "
            "strategy of protecting profit while adopting new tooling at low "
            "exposure.\n"
        )

        findings, _, _, _ = vc.scan_findings(str(draft))

        [embed] = [f for f in findings if f["tier"] == "embedding"]
        assert embed["citekey"] == "paraphrased_2024"
        assert embed["page"] == embed["end_page"] == 9
        assert any(f["tier"] == "exact" for f in findings)

    def test_the_allowlist_suppresses_a_tier_three_finding_too(
        self, ledger_con, tmp_path, tier3, monkeypatch
    ):
        add_parsed_item(ledger_con, tmp_path, "source_2024", "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [
                {"text": "A restated claim about the subject.", "label": "text", "page": 2},
            ],
        )
        boilerplate = (
            "the digital twin consistency framework applies here as described in the standard"
        )
        tier3({("digital twin", "restated claim"): 0.95})
        draft = _tier3_draft(f"# Section\n\n{boilerplate}.\n")
        config.VERBATIM_ALLOWLIST_PATH.write_text(
            f'phrases = ["{boilerplate}"]\n', encoding="utf-8"
        )

        findings, _, suppressed, _ = vc.scan_findings(str(draft))

        assert [f for f in findings if f["tier"] == "embedding"] == []
        assert suppressed == 1

    def test_an_alignment_shorter_than_the_floor_is_not_reported(self, ledger_con, tmp_path, tier3):
        add_parsed_item(ledger_con, tmp_path, "source_2024", "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [
                {"text": "A restated claim about the subject.", "label": "text", "page": 2},
            ],
        )
        tier3({("brief", "restated claim"): 0.95})
        draft = _tier3_draft("# Section\n\nA brief note.\n")

        findings, _, suppressed, _ = vc.scan_findings(str(draft))

        assert [f for f in findings if f["tier"] == "embedding"] == []
        assert suppressed == 0

    def test_an_allowlist_that_covers_only_part_of_a_span_leaves_it_reported(
        self, ledger_con, tmp_path, tier3
    ):
        add_parsed_item(ledger_con, tmp_path, "source_2024", "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [
                {"text": "A restated claim about the subject.", "label": "text", "page": 2},
            ],
        )
        tier3({("digital twin", "restated claim"): 0.95})
        draft = _tier3_draft(
            "# Section\n\nthe digital twin consistency framework applies here as "
            "described in the standard.\n"
        )
        config.VERBATIM_ALLOWLIST_PATH.write_text('acronyms = ["digital twin"]\n', encoding="utf-8")

        findings, _, suppressed, _ = vc.scan_findings(str(draft))

        assert [f["tier"] for f in findings if f["tier"] == "embedding"] == ["embedding"]
        assert suppressed == 0

    def test_an_alignment_straddling_the_opening_quote_mark_is_still_quoted(
        self, ledger_con, tmp_path, tier3
    ):
        add_parsed_item(ledger_con, tmp_path, "source_2024", "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [
                {
                    "text": "Firms save their return on investment while adapting to "
                    "modern technologies with minimal risk.",
                    "label": "text",
                    "page": 9,
                },
            ],
        )
        tier3({("protecting", "save their"): 0.95})
        draft = _tier3_draft(
            '# Section\n\nThe study reports a strategy of "protecting profit '
            'while adopting new tooling at low exposure".\n'
        )

        findings, _min_run, _suppressed, _ = vc.scan_findings(str(draft))

        [found] = [f for f in findings if f["tier"] == "embedding"]
        assert found["fragment"].startswith("the study reports")
        assert found["quoted"] is True

    def test_an_unavailable_tier_is_named_with_its_reason_not_silently_empty(
        self, ledger_con, tmp_path
    ):
        draft = tmp_path / "draft.md"
        draft.write_text("Some prose with no dossier anywhere.\n")

        findings, _, _, not_run = vc.scan_findings(str(draft))

        assert findings == []
        assert [entry["tier"] for entry in not_run] == ["embedding", *LEXICAL]
        assert "no dossier" in not_run[0]["reason"]

    def test_a_dossier_naming_no_section_of_this_draft_says_how_to_fix_it(
        self, ledger_con, tmp_path, tier3
    ):
        tier3({}, sections={"A Heading That Was Renamed": ["source_2024"]})
        draft = _tier3_draft("# Current Heading\n\nProse under it.\n")

        _findings, _, _, not_run = vc.scan_findings(str(draft))

        assert "sections.md" in not_run[0]["reason"]
        assert "--citekeys --write" in not_run[0]["reason"]
        assert (
            "`python -m chitragupta.draft dossier sections <draft> --citekeys --write`"
            in not_run[0]["reason"]
        )

    def test_a_partly_renamed_dossier_still_scans_the_matched_section_and_says_so(
        self, ledger_con, tmp_path, tier3
    ):
        add_parsed_item(ledger_con, tmp_path, "source_2024", "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [{"text": "A restated claim about the subject.", "label": "text", "page": 2}],
        )
        tier3(
            {("protecting", "restated claim"): 0.95},
            sections={"Current Heading": ["source_2024"], "A Heading That Was Renamed": ["k_2024"]},
        )
        draft = _tier3_draft(
            "# Current Heading\n\nThe study reports a strategy of protecting profit here.\n"
        )

        findings, _, _, not_run = vc.scan_findings(str(draft))

        assert any(f["tier"] == "embedding" for f in findings)
        [entry] = [e for e in not_run if "1 of 2" in e["reason"]]
        assert entry["partial"] is True
        assert "renamed" in entry["reason"]
        assert (
            "`python -m chitragupta.draft dossier sections <draft> --citekeys --write` last ran"
            in entry["reason"]
        )

    def test_the_denominator_counts_every_recorded_section_not_only_the_ones_with_prose(
        self, ledger_con, tmp_path, tier3
    ):
        add_parsed_item(ledger_con, tmp_path, "source_2024", "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [{"text": "A restated claim about the subject.", "label": "text", "page": 2}],
        )
        tier3(
            {("protecting", "restated claim"): 0.95},
            sections={
                "Current Heading": ["source_2024"],
                "Empty Heading": ["k_2024"],
                "A Heading That Was Renamed": ["k_2024"],
            },
        )
        draft = _tier3_draft(
            "# Current Heading\n\nThe study reports a strategy of protecting profit here.\n"
            "\n# Empty Heading\n\n# Trailing\n\nMore unrelated prose.\n"
        )

        _findings, _, _, not_run = vc.scan_findings(str(draft))

        [entry] = [e for e in not_run if "section(s) the dossier's" in e["reason"]]
        assert "1 of 3" in entry["reason"]

    def test_a_cited_source_absent_from_the_collection_is_named_as_a_partial_gap(
        self, ledger_con, tmp_path, tier3
    ):
        add_parsed_item(ledger_con, tmp_path, "source_2024", "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [{"text": "A restated claim about the subject.", "label": "text", "page": 2}],
        )
        tier3({("protecting", "restated claim"): 0.95}, missing={"source_2024"})
        draft = _tier3_draft(
            "# Section\n\nThe study reports a strategy of protecting profit here.\n"
        )

        _findings, _, _, not_run = vc.scan_findings(str(draft))

        [entry] = [e for e in not_run if "1 cited source" in e["reason"]]
        assert entry["partial"] is True
        assert "enrich" in entry["reason"]

    def test_no_cited_source_with_a_sidecar_is_a_tier_that_did_not_run(
        self, ledger_con, tmp_path, tier3
    ):
        for citekey in ("source_2024", "other_2024"):
            add_parsed_item(ledger_con, tmp_path, citekey, "unrelated corpus text")
        tier3({}, sections={"Section": ["source_2024", "other_2024"]})
        draft = _tier3_draft("# Section\n\nThe study reports a strategy here.\n")

        payload = vc.build_verbatim_scan(draft, write=True, formats=["md"])

        [entry] = payload["tiers_not_run"]
        assert entry["partial"] is False
        assert "none of the 2 cited source(s)" in entry["reason"]
        assert "`python -m chitragupta.enrich --stages docling`" in entry["reason"]
        assert _verbatim_run.last(draft) == (None, None)
        report = review.report_path(draft, "verbatim", "md").read_text(encoding="utf-8")
        assert "tier embedding did not run: none of the 2" in report
        assert "checked against all three tiers" not in " ".join(report.split())

    def test_a_cited_source_without_a_sidecar_is_named_as_a_partial_gap(
        self, ledger_con, tmp_path, tier3
    ):
        for citekey in ("source_2024", "other_2024"):
            add_parsed_item(ledger_con, tmp_path, citekey, "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [{"text": "A restated claim about the subject.", "label": "text", "page": 2}],
        )
        tier3(
            {("protecting", "restated claim"): 0.95},
            sections={"Section": ["source_2024", "other_2024"]},
        )
        draft = _tier3_draft(
            "# Section\n\nThe study reports a strategy of protecting profit here.\n"
        )

        payload = vc.build_verbatim_scan(draft, write=True, formats=["md"])

        assert [f["tier"] for f in payload["findings"]] == ["embedding"]
        [entry] = payload["tiers_not_run"]
        assert entry["partial"] is True
        assert "1 of 2 cited source(s)" in entry["reason"]
        assert _verbatim_run.last(draft)[0] is not None

    def test_sources_without_a_sidecar_do_not_crowd_out_the_one_with_it(
        self, ledger_con, tmp_path, tier3
    ):
        bare = ["other_2024", "cited_2024", "smith_2024", "quoted_2024", "a_2024"]
        assert len(bare) == _embed_match.SHORTLIST_SOURCES
        for citekey in [*bare, "source_2024"]:
            add_parsed_item(ledger_con, tmp_path, citekey, "unrelated corpus text")
        _add_sidecar(
            "source_2024",
            [{"text": "A restated claim about the subject.", "label": "text", "page": 2}],
        )
        tier3(
            {("protecting", "restated claim"): 0.95},
            sections={"Section": [*bare, "source_2024"]},
        )
        draft = _tier3_draft(
            "# Section\n\nThe study reports a strategy of protecting profit here.\n"
        )

        findings, _, _, [entry] = vc.scan_findings(str(draft))

        assert [f["citekey"] for f in findings] == ["source_2024"]
        assert entry["partial"] is True and "5 of 6 cited source(s)" in entry["reason"]


class TestScanWithNoLedger:
    @pytest.mark.parametrize("lexical", [False, True])
    def test_it_refuses_and_leaves_the_filed_report_alone(self, isolated_config, lexical):
        draft = content_draft(config, "drafts/d.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")
        filed = review.write_json(draft, "verbatim", {"findings": []})
        before = filed.read_bytes()

        with pytest.raises(ledger.NoLedger, match="corpus sync"):
            vc.build_verbatim_scan(draft, write=True, lexical=lexical)

        assert filed.read_bytes() == before
        assert not config.LEDGER_PATH.exists()

    def test_a_ledger_with_nothing_parsed_is_still_scanned(self, ledger_con):
        draft = content_draft(config, "drafts/d.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")

        assert vc.build_verbatim_scan(draft)["findings"] == []


class TestReportingWhatDidNotRun:
    def test_the_written_report_distinguishes_never_ran_from_found_nothing(self):
        incomplete = vc.render_scan_markdown(
            Path("content/drafts/d.md"),
            vc.ScanResult([], 8, not_run=[{"tier": "embedding", "reason": "no dossier"}]),
            "cmd",
        )
        complete = vc.render_scan_markdown(
            Path("content/drafts/d.md"), vc.ScanResult([], 8, not_run=[]), "cmd"
        )
        assert "this run was" in incomplete and "not complete" in incomplete
        assert "The tier that can see one did" in incomplete
        assert "not complete" not in complete
        assert "checked against all three tiers" in complete

    def test_a_partial_gap_reads_differently_from_a_tier_that_never_ran(self):
        partial = vc.render_scan_markdown(
            Path("content/drafts/d.md"),
            vc.ScanResult(
                [],
                8,
                not_run=[
                    {
                        "tier": "embedding",
                        "reason": "1 of 2 section(s) ... renamed",
                        "partial": True,
                    }
                ],
            ),
            "cmd",
        )
        assert "this run was" in partial and "not complete" in partial
        assert "The tier that can see one did" not in partial
        assert "1 of 2 section(s)" in partial

    def test_the_payload_carries_what_did_not_run(self, ledger_con, tmp_path, capsys):
        draft = content_draft(config, "draft.md")
        draft.write_text("Prose with no dossier anywhere at all.\n")

        payload = printed(vc.build_verbatim_scan(draft))
        assert payload["tiers_not_run"][0]["tier"] == "embedding"

    def test_the_payload_carries_the_corpus_key(self, ledger_con, tmp_path, capsys):
        draft = content_draft(config, "draft.md")
        draft.write_text("Prose with no dossier anywhere at all.\n")

        payload = printed(vc.build_verbatim_scan(draft))
        assert payload["corpus_key"] == chroma.corpus_key()

    def test_a_score_rides_inside_the_tier_note_only_when_there_is_one(self):
        assert vc.tier_note({"tier": "exact", "score": None}) == "tier=exact"
        assert vc.tier_note({"tier": "embedding", "score": 0.41}) == ("tier=embedding, score=0.41")


LEXICAL = ("exact", "skip-gram")


def lexical_not_run(not_run):
    return [entry for entry in not_run if entry["tier"] in LEXICAL]


class TestLexicalReach:
    def _scan(self, draft):
        return vc.scan_findings(str(draft))

    def test_a_scan_with_its_parsed_text_moved_away_says_the_lexical_tiers_did_not_run(
        self, ledger_con, tmp_path
    ):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", TestRecheck.SOURCE)
        draft = content_draft(config, "draft.md")
        draft.write_text(f"First: {TestRecheck.SOURCE}.\n")
        assert lexical_not_run(self._scan(draft)[3]) == []
        shutil.move(str(config.PARSED_DIR), str(tmp_path / "away"))
        findings, _, _, not_run = self._scan(draft)
        assert findings == []
        entries = lexical_not_run(not_run)
        assert [entry["tier"] for entry in entries] == list(LEXICAL)
        assert all(entry["partial"] is False for entry in entries)
        assert "none of the ledger's 1 parsed source" in entries[0]["reason"]

    def test_a_scan_missing_some_parsed_text_says_it_ran_on_part(self, ledger_con, tmp_path):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", TestRecheck.SOURCE)
        gone = add_parsed_item(ledger_con, tmp_path, "other_2024", TestRecheck.OTHER)
        Path(gone).unlink()
        draft = content_draft(config, "draft.md")
        draft.write_text(f"First: {TestRecheck.SOURCE}.\n")
        findings, _, _, not_run = self._scan(draft)
        assert [f["citekey"] for f in findings] == ["uncited_2024"]
        entries = lexical_not_run(not_run)
        assert all(entry["partial"] is True for entry in entries)
        assert "1 of the ledger's 2 parsed sources" in entries[0]["reason"]
        assert "other_2024" in entries[0]["reason"]

    def test_many_missing_sources_are_named_in_part(self, ledger_con, tmp_path):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", TestRecheck.SOURCE)
        for n in range(5):
            Path(add_parsed_item(ledger_con, tmp_path, f"gone_{n}_2024", "x y z")).unlink()
        draft = content_draft(config, "draft.md")
        draft.write_text("Anything.\n")
        reason = lexical_not_run(self._scan(draft)[3])[0]["reason"]
        assert "5 of the ledger's 6 parsed sources" in reason
        assert "gone_0_2024, gone_1_2024, gone_2_2024 and 2 more" in reason

    def test_a_ledger_with_nothing_parsed_says_nothing_was_compared(self, ledger_con):
        draft = content_draft(config, "draft.md")
        draft.write_text("Plain words only.\n")
        entries = lexical_not_run(self._scan(draft)[3])
        assert [(e["tier"], e["partial"]) for e in entries] == [(t, False) for t in LEXICAL]
        assert "no parsed source" in entries[0]["reason"]

    @pytest.mark.parametrize(
        "text",
        [
            "Быстрая бурая лиса перепрыгивает через ленивую собаку и бежит домой к реке",
            "Η γρήγορη καφέ αλεπού πηδά πάνω από τον τεμπέλη σκύλο και τρέχει στο σπίτι",
            "Le café crème était très apprécié des élèves pendant la récréation à l'école",
            "तेज भूरी लोमड़ी आलसी कुत्ते के ऊपर कूदती है और घर की ओर भागती है",
        ],
    )
    def test_a_copy_in_letters_outside_a_z_is_found(self, ledger_con, tmp_path, text):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", text)
        draft = content_draft(config, "draft.md")
        body = f"{text}.\n"
        draft.write_text(body, encoding="utf-8")
        findings, _, _, not_run = self._scan(draft)
        assert [f["citekey"] for f in findings] == ["uncited_2024"]
        assert (
            body[findings[0]["char_start"] : findings[0]["char_end"]] == findings[0]["draft_text"]
        )
        assert findings[0]["draft_text"] == text
        assert lexical_not_run(not_run) == []

    def test_a_mostly_chinese_draft_says_the_lexical_tiers_could_not_read_it(
        self, ledger_con, tmp_path
    ):
        text = "敏捷的棕色狐狸跳过了懒狗然后跑回家去了河边的小屋里面休息一下"
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", text)
        draft = content_draft(config, "draft.md")
        draft.write_text(f"{text}.\n", encoding="utf-8")
        findings, _, _, not_run = self._scan(draft)
        entries = lexical_not_run(not_run)
        assert findings == []
        assert [(e["tier"], e["partial"]) for e in entries] == [(t, False) for t in LEXICAL]
        assert (
            "100% of the draft's letters are in scripts written without spaces"
            in entries[0]["reason"]
        )

    def test_a_partly_chinese_draft_says_it_read_part(self, ledger_con, tmp_path):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", TestRecheck.SOURCE)
        draft = content_draft(config, "draft.md")
        draft.write_text("Plain English words here. 敏捷的棕色狐狸跳过了懒狗。\n", encoding="utf-8")
        entries = lexical_not_run(self._scan(draft)[3])
        assert [e["partial"] for e in entries] == [True, True]
        assert (
            "% of the draft's letters are in scripts written without spaces" in entries[0]["reason"]
        )

    def test_a_mostly_cyrillic_draft_raises_no_entry(self, ledger_con, tmp_path):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", TestRecheck.SOURCE)
        draft = content_draft(config, "draft.md")
        draft.write_text("Быстрая бурая лиса перепрыгивает собаку.\n", encoding="utf-8")
        assert lexical_not_run(self._scan(draft)[3]) == []

    @pytest.mark.parametrize(
        "text", ["The café serves crème brûlée to the naïve.\n", "When α ≥ 0.05 the gain holds.\n"]
    )
    def test_accents_and_a_symbol_raise_no_entry(self, ledger_con, tmp_path, text):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", TestRecheck.SOURCE)
        draft = content_draft(config, "draft.md")
        draft.write_text(text, encoding="utf-8")
        assert lexical_not_run(self._scan(draft)[3]) == []

    def test_a_lexical_refile_says_so_from_this_run_not_the_filed_one(
        self, ledger_con, tmp_path, capsys
    ):
        add_parsed_item(ledger_con, tmp_path, "uncited_2024", TestRecheck.SOURCE)
        draft = content_draft(config, "drafts/d.md")
        draft.write_text(f"First: {TestRecheck.SOURCE}.\n")
        vc.build_verbatim_scan(draft, write=True, formats=["md"])
        shutil.move(str(config.PARSED_DIR), str(tmp_path / "away"))
        refiled = printed(vc.build_verbatim_scan(draft, write=True, lexical=True))
        assert [e["tier"] for e in lexical_not_run(refiled["tiers_not_run"])] == list(LEXICAL)
        shutil.move(str(tmp_path / "away"), str(config.PARSED_DIR))
        again = printed(vc.build_verbatim_scan(draft, write=True, lexical=True))
        assert lexical_not_run(again["tiers_not_run"]) == []

    def test_the_written_report_says_the_lexical_tiers_did_not_read_everything(self):
        entry = {"reason": "none of the ledger's 3 parsed sources has text", "partial": False}
        body = vc.render_scan_markdown(
            Path("content/drafts/d.md"),
            vc.ScanResult(
                [], 8, not_run=[{"tier": "exact", **entry}, {"tier": "skip-gram", **entry}]
            ),
            "cmd",
        )
        assert "The exact and skip-gram tiers did not compare" in body
        assert body.count("none of the ledger's 3 parsed sources has text") == 1
        assert "checked against all three tiers" not in body


class TestNamesHeavy:
    def test_an_organisation_name_is_names_heavy(self):
        from chitragupta.core.review.verbatim_check._names import names_heavy

        text = "established by the National Institute of Standards and Technology in"
        assert names_heavy(text) is True

    @pytest.mark.parametrize(
        "text",
        [
            pytest.param(
                "the model is updated from sensor data at each step", id="lowercase prose is not"
            ),
            pytest.param("Data. Models", id="sentence initial words do not count"),
            pytest.param("", id="empty is not"),
            pytest.param("of the National", id="one content word is not"),
        ],
    )
    def test_what_is_not_names_heavy(self, text):
        from chitragupta.core.review.verbatim_check._names import names_heavy

        assert names_heavy(text) is False
