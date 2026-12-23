import argparse
import json
import shlex

import pytest

from chitragupta.cli import review as review_main
from chitragupta.cli.review import _verbatim_render
from chitragupta.cli.review import verbatim as verbatim_cli
from chitragupta.core import config
from chitragupta.core import overlap_index
from chitragupta.core import review
from chitragupta.core.review import verbatim_check as vc
from tests.cli._refusal import refusal_in
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.conftest import add_parsed_item, content_draft, filed_then
from tests.core.review.test_verbatim_check import _content_draft, _rendered_finding
from tests.core.review.test_verbatim_lexical import RESTATED, embedding, filed, published_dict


def cmd_scan(
    draft, min_run=None, gap=1, limit=None, write=False, formats=("md", "tex", "pdf"), as_json=False
):
    argv = ["scan", str(draft), "--gap", str(gap), "--formats", ",".join(formats)]
    argv += [] if min_run is None else ["--min-run", str(min_run)]
    argv += [] if limit is None else ["--limit", str(limit)]
    argv += ["--write"] if write else []
    argv += ["--json"] if as_json else []
    assert verbatim_cli.main(argv) == 0


def cmd_recheck(draft, baseline, as_json=False):
    argv = ["recheck", str(draft), "--baseline", str(baseline)] + (["--json"] if as_json else [])
    assert verbatim_cli.main(argv) == 0


def cmd_overlap(draft, citekey, n=8):
    assert verbatim_cli.main(["overlap", str(draft), citekey, "--n", str(n)]) == 0


def cmd_locate(citekey, *phrases):
    assert verbatim_cli.main(["locate", citekey, *phrases]) == 0


UNPRINTED = vc.NOT_YET_PRINTED


def format_scan(findings, min_run, suppressed=0, not_run=None):
    shown = {
        "findings": findings,
        "min_run": min_run,
        "suppressed": suppressed,
        "tiers_not_run": not_run or [],
        "allowlist": config.VERBATIM_ALLOWLIST_PATH.name,
    }
    return _verbatim_render.render_scan_report(shown).removesuffix("\n")


class TestCmdOverlap:
    def test_no_source_text_when_citekey_not_in_ledger(self, isolated_config, tmp_path, capsys):
        draft = content_draft(config, "draft.md")
        draft.write_text("Some claim citing smith_2024.\n")
        cmd_overlap(str(draft), "smith_2024")
        out = capsys.readouterr().out
        assert "no source text for smith_2024" in out

    def test_detects_verbatim_overlap_run(self, ledger_con, tmp_path, capsys):
        shared_phrase = "the quick brown fox jumps over the lazy dog repeatedly"
        add_parsed_item(
            ledger_con, tmp_path, "smith_2024", f"Intro text. {shared_phrase}. More text."
        )

        draft = content_draft(config, "draft.md")
        draft.write_text(f"As discussed [@smith_2024], {shared_phrase} in the study.\n")

        cmd_overlap(str(draft), "smith_2024", n=4)
        out = capsys.readouterr().out
        assert "words, pdf p." in out

    def test_overlap_run_extending_to_end_of_sentence(self, ledger_con, tmp_path, capsys):
        shared_phrase = "the quick brown fox jumps over the lazy dog"
        add_parsed_item(ledger_con, tmp_path, "smith_2024", f"Intro text. {shared_phrase}.")

        draft = content_draft(config, "draft.md")
        draft.write_text(f"As discussed [@smith_2024], {shared_phrase}\n")

        cmd_overlap(str(draft), "smith_2024", n=4)
        out = capsys.readouterr().out
        assert "words, pdf p." in out

    def test_a_citation_marker_does_not_weld_the_words_around_it(
        self, ledger_con, tmp_path, capsys
    ):
        shared_phrase = "brown fox jumps over"
        add_parsed_item(ledger_con, tmp_path, "smith_2024", f"Intro. {shared_phrase}. More.")

        draft = content_draft(config, "draft.md")
        draft.write_text(f"As shown, brown fox[@smith_2024]jumps over the rest.\n")

        cmd_overlap(str(draft), "smith_2024", n=4)
        assert "words, pdf p." in capsys.readouterr().out

    def test_no_overlap_found(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con, tmp_path, "smith_2024", "completely different vocabulary entirely"
        )

        draft = content_draft(config, "draft.md")
        draft.write_text("An original sentence mentioning smith_2024 with unrelated words.\n")

        cmd_overlap(str(draft), "smith_2024", n=8)
        out = capsys.readouterr().out
        assert "no verbatim run of >= 8 words found" in out

    def test_matches_output_captured_from_the_pre_index_implementation(
        self, ledger_con, tmp_path, capsys
    ):
        page1 = "Intro words padding here. alpha beta gamma delta epsilon continues on."
        page2 = "Unrelated content on the second page entirely different words."
        page3 = "Again we see alpha beta gamma delta reappear on a later page."
        add_parsed_item(ledger_con, tmp_path, "smith_2024", "\f".join([page1, page2, page3]))

        draft = content_draft(config, "draft.md")
        draft.write_text("As shown [@smith_2024], alpha beta gamma delta is the key phrase.\n")

        cmd_overlap(str(draft), "smith_2024", n=4)
        out = capsys.readouterr().out
        assert out == (
            "  [4 words, pdf p.1] alpha beta gamma delta\n"
            "      in: As shown [@smith_2024], alpha beta gamma delta is the key phrase. ...\n"
        )


class TestCmdLocate:
    def test_reports_best_matching_pages(self, fixture_repo, capsys):
        config.BIB_FILE_PATH.write_text("@article{smith_2024,\n  title = {T},\n}\n")
        parsed_dir = fixture_repo / "content" / "parsed"
        parsed_dir.mkdir(parents=True)
        (parsed_dir / "smith_2024.txt").write_text(
            "nothing relevant\fdigital twin simulation platform"
        )

        cmd_locate("smith_2024", "digital twin simulation")
        out = capsys.readouterr().out
        assert "smith_2024: 2 pdf pages" in out
        assert "digital twin simulation" in out


class TestCmdScan:
    def test_planted_verbatim_run_from_cited_source_is_flagged(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "As shown [@cited_2024], alpha beta gamma delta epsilon zeta eta theta appears here.\n"
        )

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "cited_2024" in out
        assert "UNCITED SOURCE" not in out

    def test_one_word_edit_variant_of_the_cited_run_still_merges_at_default_gap(
        self, ledger_con, tmp_path, capsys
    ):
        source_text = (
            "one two three four five six seven eight nine ten eleven twelve "
            "thirteen fourteen fifteen sixteen seventeen eighteen"
        )
        add_parsed_item(ledger_con, tmp_path, "cited_2024", source_text)
        edited = source_text.replace("nine", "ninexx")
        draft = content_draft(config, "draft.md")
        draft.write_text(f"As shown [@cited_2024], {edited} end.\n")

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "18 words" in out
        assert "17 matched" in out

    def test_planted_run_from_uncited_source_is_flagged(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "uncited_2024",
            "lorem ipsum dolor sit amet consectetur adipiscing elit sed do",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "As shown [@other_2024], lorem ipsum dolor sit amet consectetur "
            "adipiscing elit sed do appears here.\n"
        )
        add_parsed_item(ledger_con, tmp_path, "other_2024", "completely unrelated filler text")

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "uncited_2024" in out
        assert "UNCITED SOURCE" in out

    def test_planted_run_in_connective_prose_citing_nothing_is_flagged(
        self, ledger_con, tmp_path, capsys
    ):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "connective_2024",
            "the quick brown fox jumps over the lazy dog while running",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "Some cited claim [@other_2024].\n\n"
            "The quick brown fox jumps over the lazy dog while running fast.\n\n"
            "Another cited claim [@other_2024].\n"
        )
        add_parsed_item(ledger_con, tmp_path, "other_2024", "completely unrelated filler text")

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "connective_2024" in out
        assert "UNCITED SOURCE" in out

    def test_clean_paraphrase_does_not_flag(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "structural health monitoring relies on continuous sensor data acquisition "
            "combined with periodic model recalibration to remain trustworthy",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "Keeping a monitoring system trustworthy over time [@cited_2024] means "
            "revisiting its parameters as fresh readings arrive, not fitting it once "
            "and walking away.\n"
        )

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "no verbatim run" in out

    def test_quoted_run_is_flagged_quoted(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            'As [@cited_2024] puts it, "alpha beta gamma delta epsilon zeta eta theta" exactly.\n'
        )

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "quoted" in out

    def test_a_run_straddling_the_opening_quote_mark_is_still_quoted(
        self, ledger_con, tmp_path, capsys
    ):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            'As [@cited_2024] puts it, alpha beta gamma "delta epsilon zeta eta theta" exactly.\n'
        )

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "quoted" in out

    def test_a_run_touching_no_quotation_at_all_is_not_quoted(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "As [@cited_2024] puts it, alpha beta gamma delta epsilon zeta eta theta exactly.\n"
        )

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "quoted" not in out

    def test_cites_source_checks_every_paragraph_a_run_spans(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "This paragraph cites nothing at all but ends with alpha beta gamma delta.\n\n"
            "epsilon zeta eta theta continues here [@cited_2024] in the next paragraph.\n"
        )

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "cited_2024" in out
        assert "UNCITED SOURCE" not in out

    def test_tier_is_exact(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con, tmp_path, "cited_2024", "alpha beta gamma delta epsilon zeta eta theta"
        )
        draft = content_draft(config, "draft.md")
        draft.write_text("[@cited_2024] alpha beta gamma delta epsilon zeta eta theta end.\n")

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "tier=exact" in out

    def test_no_findings_prints_message(self, ledger_con, tmp_path, capsys):
        draft = content_draft(config, "draft.md")
        draft.write_text("Nothing to see here at all.\n")

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "no verbatim run of >= 8 words found anywhere in the draft" in out

    def test_run_shorter_than_min_run_is_filtered_out(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con, tmp_path, "cited_2024", "alpha beta gamma delta epsilon zeta eta theta"
        )
        draft = content_draft(config, "draft.md")
        draft.write_text("[@cited_2024] alpha beta gamma delta epsilon zeta eta theta end.\n")

        cmd_scan(str(draft), min_run=20)
        out = capsys.readouterr().out
        assert "no verbatim run of >= 20 words found" in out

    def test_limit_truncates_findings(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con, tmp_path, "a_2024", "alpha beta gamma delta epsilon zeta eta theta"
        )
        add_parsed_item(ledger_con, tmp_path, "b_2024", "one two three four five six seven eight")
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "[@a_2024] alpha beta gamma delta epsilon zeta eta theta.\n\n"
            "[@b_2024] one two three four five six seven eight.\n"
        )

        cmd_scan(str(draft), limit=1)
        out = capsys.readouterr().out
        assert out.count("tier=exact") == 1

    def test_run_spanning_a_page_break_merges_into_one_finding(self, ledger_con, tmp_path, capsys):
        words = [f"w{i}" for i in range(30)]
        page1, page2 = " ".join(words[:15]), " ".join(words[15:])
        add_parsed_item(ledger_con, tmp_path, "split_2024", page1 + "\f" + page2)
        draft = content_draft(config, "draft.md")
        draft.write_text(f"[@split_2024] {' '.join(words)} end.\n")

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert out.count("tier=exact") == 1
        assert "30 words" in out
        assert "pdf p.1-2" in out

    def test_page_boundary_short_remainder_is_recovered_by_the_merge(
        self, ledger_con, tmp_path, capsys
    ):
        words = [f"w{i}" for i in range(30)]
        page1, page2 = " ".join(words[:25]), " ".join(words[25:])
        add_parsed_item(ledger_con, tmp_path, "split_2024", page1 + "\f" + page2)
        draft = content_draft(config, "draft.md")
        draft.write_text(f"[@split_2024] {' '.join(words)} end.\n")

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert out.count("tier=exact") == 1
        assert "30 words" in out
        assert "pdf p.1" in out
        assert "w25" in out

    def test_unrelated_matches_either_side_of_a_page_break_stay_separate(
        self, ledger_con, tmp_path, capsys
    ):
        page1 = "alpha beta gamma delta epsilon zeta eta theta"
        page2 = "iota kappa lambda mu nu xi omicron pi"
        add_parsed_item(ledger_con, tmp_path, "mixed_2024", page1 + "\f" + page2)
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "[@mixed_2024] alpha beta gamma delta epsilon zeta eta theta filler "
            "iota kappa lambda mu nu xi omicron pi end.\n"
        )

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert out.count("tier=exact") == 2
        assert "pdf p.1" in out
        assert "pdf p.2" in out
        assert "pdf p.1-2" not in out


class TestAllowlistSuppression:
    def _write_allowlist(self, *phrases):
        config.VERBATIM_ALLOWLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        joined = ", ".join(f'"{p}"' for p in phrases)
        config.VERBATIM_ALLOWLIST_PATH.write_text(f"phrases = [{joined}]\n")

    def test_a_finding_entirely_covered_by_the_allowlist_is_suppressed(
        self, ledger_con, tmp_path, capsys
    ):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text("[@cited_2024] alpha beta gamma delta epsilon zeta eta theta end.\n")
        self._write_allowlist("alpha beta gamma delta epsilon zeta eta theta")

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "no verbatim run" in out
        assert "1 finding(s) suppressed by the allowlist" in out

    def test_a_short_allowlisted_phrase_inside_a_much_longer_run_does_not_suppress_it(
        self, ledger_con, tmp_path, capsys
    ):
        words = [f"w{i}" for i in range(20)]
        words[9:12] = ["alpha", "beta", "gamma"]
        source_text = " ".join(words)
        add_parsed_item(ledger_con, tmp_path, "cited_2024", source_text)
        draft = content_draft(config, "draft.md")
        draft.write_text(f"[@cited_2024] {source_text} end.\n")
        self._write_allowlist("alpha beta gamma")

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "20 words" in out
        assert "suppressed" not in out

    def test_a_skipgram_finding_entirely_covered_by_the_allowlist_is_suppressed(
        self, ledger_con, tmp_path, capsys
    ):
        words = "alpha bexo gamov delka epsilo zenith etaro thelos iotara".split()
        text = " ".join(words)
        add_parsed_item(ledger_con, tmp_path, "cited_2024", text)
        draft = content_draft(config, "draft.md")
        draft.write_text(f"[@cited_2024] {text} end.\n")
        self._write_allowlist(text)

        cmd_scan(str(draft))
        out = capsys.readouterr().out
        assert "no verbatim run" in out
        assert "suppressed by the allowlist" in out

    def test_a_malformed_allowlist_is_a_usage_error_not_a_silent_empty_list(
        self, ledger_con, tmp_path
    ):
        draft = _content_draft(tmp_path, "Anything.\n")
        config.VERBATIM_ALLOWLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.VERBATIM_ALLOWLIST_PATH.write_text("not valid toml [[[")

        assert verbatim_cli.main(["scan", str(draft)]) == 2


class TestEveryRenderedSurfaceCarriesTheLocators:
    def _finding(self, **overrides):
        base = _rendered_finding("exact")
        base.update({"line": 35, "paragraph": 9, "end_paragraph": 9, "page": 7, "end_page": 7})
        base.update(overrides)
        return base

    def test_the_terminal_form(self):
        printed = format_scan([self._finding()], 8)
        assert "pdf p.7, draft line 35, paragraph 9" in printed

    def test_a_multi_paragraph_run_reports_the_range(self):
        printed = format_scan([self._finding(end_paragraph=10)], 8)
        assert "paragraphs 9-10" in printed

    def test_a_finding_from_a_report_predating_the_fields_degrades_key_by_key(self):
        finding = self._finding()
        del finding["paragraph"]
        del finding["end_paragraph"]
        printed = format_scan([finding], 8)
        assert "draft line 35" in printed
        assert "paragraph" not in printed

    def test_no_locator_at_all_prints_no_empty_brackets(self):
        finding = self._finding()
        for key in ("line", "paragraph", "end_paragraph"):
            del finding[key]
        printed = format_scan([finding], 8)
        assert "pdf p.7]" in printed
        assert "draft ," not in printed


class TestBothSidesOfAnEmbeddingFinding:
    def test_the_terminal_form_prints_both_sides_too(self):
        printed = format_scan([_rendered_finding("embedding")], 8)
        assert "draft:  the draft s own words flattened" in printed
        assert "source: The source's own, differently worded sentence." in printed

    def test_the_terminal_form_leaves_a_deterministic_tier_unlabelled(self):
        printed = format_scan([_rendered_finding("exact")], 8)
        assert "      the draft s own words flattened" in printed
        assert "draft:" not in printed


class TestScanWrite:
    def _planted(self, ledger_con, tmp_path, name="dt/survey.md"):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = config.DRAFTS_DIR / name
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(
            "As shown [@cited_2024], alpha beta gamma delta epsilon zeta eta theta appears here.\n"
        )
        return draft

    def test_off_by_default(self, ledger_con, isolated_config, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        cmd_scan(str(draft))
        assert not config.REVIEW_DIR.exists()

    def test_write_lands_in_the_mirrored_review_dir(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md"])

        report = config.REVIEW_DIR / "dt" / "survey.verbatim.md"
        assert report.is_file()
        text = report.read_text()
        assert "Review aid, not a gate" in text
        assert "cited_2024" in text
        assert "not a clean bill of health" in text

    def test_a_clean_draft_still_writes_a_report(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        add_parsed_item(ledger_con, tmp_path, "cited_2024", "wholly unrelated source text here")
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("Entirely original prose that shares nothing.\n")

        cmd_scan(str(draft), write=True, formats=["md"])

        text = (config.REVIEW_DIR / "survey.verbatim.md").read_text()
        assert "No verbatim run" in text

    def test_limit_is_recorded_in_the_command_line(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), limit=1, write=True, formats=["md"])

        text = (config.REVIEW_DIR / "dt" / "survey.verbatim.md").read_text()
        assert "--limit 1" in text

    def test_the_recorded_command_regenerates_the_file(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md"])

        text = (config.REVIEW_DIR / "dt" / "survey.verbatim.md").read_text()
        assert "--write" in text

    def test_two_runs_over_unchanged_input_are_byte_identical(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)
        report = config.REVIEW_DIR / "dt" / "survey.verbatim.md"

        cmd_scan(str(draft), write=True, formats=["md"])
        first = report.read_bytes()
        cmd_scan(str(draft), write=True, formats=["md"])

        assert report.read_bytes() == first

    def test_a_short_run_lands_under_the_short_heading(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)  # an 8-word run, below LONG_RUN_WORDS

        cmd_scan(str(draft), write=True, formats=["md"])

        text = (config.REVIEW_DIR / "dt" / "survey.verbatim.md").read_text()
        assert "### Short runs" in text
        assert "### Long verbatim runs" not in text
        assert "### Quoted runs" not in text

    def test_a_long_run_lands_under_the_long_heading(self, ledger_con, tmp_path):
        source_text = " ".join(f"tok{i}" for i in range(20))
        add_parsed_item(ledger_con, tmp_path, "cited_2024", source_text)
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(f"[@cited_2024] {source_text} end.\n")

        cmd_scan(str(draft), write=True, formats=["md"])

        text = (config.REVIEW_DIR / "survey.verbatim.md").read_text()
        assert f"### Long runs (>= {vc.LONG_RUN_WORDS} words of evidence)" in text
        assert "### Short verbatim runs" not in text

    def test_a_quoted_and_cited_run_lands_under_the_quoted_heading(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta",
        )
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(
            'As [@cited_2024] puts it, "alpha beta gamma delta epsilon zeta eta theta" exactly.\n'
        )

        cmd_scan(str(draft), write=True, formats=["md"])

        text = (config.REVIEW_DIR / "survey.verbatim.md").read_text()
        assert "### Quoted runs" in text
        assert "### Short verbatim runs" not in text

    def test_report_names_the_allowlist_file_when_none_is_configured(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md"])

        text = (config.REVIEW_DIR / "dt" / "survey.verbatim.md").read_text()
        assert "Allowlist: none configured" in text

    def test_the_allowlist_path_is_shown_relative_to_the_project(
        self, ledger_con, tmp_path, monkeypatch
    ):
        draft = self._planted(ledger_con, tmp_path)
        monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)

        cmd_scan(str(draft), write=True, formats=["md"])

        text = (config.REVIEW_DIR / "dt" / "survey.verbatim.md").read_text()
        line = next(line for line in text.splitlines() if line.startswith("- Allowlist:"))
        assert line == (
            f"- Allowlist: none configured (`{config.CONTENT_DIR.name}/verbatim_allowlist.toml`"
            " not found)"
        )

    def test_report_records_the_allowlist_path_and_suppressed_count(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)
        config.VERBATIM_ALLOWLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.VERBATIM_ALLOWLIST_PATH.write_text(
            'phrases = ["alpha beta gamma delta epsilon zeta eta theta"]\n'
        )

        cmd_scan(str(draft), write=True, formats=["md"])

        text = (config.REVIEW_DIR / "dt" / "survey.verbatim.md").read_text()
        assert str(config.VERBATIM_ALLOWLIST_PATH) in text
        assert "1 finding(s) suppressed" in text

    def test_report_caveats_when_limit_truncated_before_bucketing(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), limit=1, write=True, formats=["md"])

        text = (config.REVIEW_DIR / "dt" / "survey.verbatim.md").read_text()
        assert "capped at `--limit 1`" in text

    def test_report_has_no_limit_caveat_when_limit_is_unset(self, ledger_con, tmp_path):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md"])

        text = (config.REVIEW_DIR / "dt" / "survey.verbatim.md").read_text()
        assert "capped at" not in text


class TestScanPayload:
    def _planted(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "uncited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "Connective prose citing nobody: alpha beta gamma delta epsilon zeta eta theta.\n"
        )
        return draft

    def test_prints_valid_json_instead_of_the_text_form(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), as_json=True)

        payload = json.loads(capsys.readouterr().out)
        assert payload["aid"] == "verbatim"
        assert payload["draft"] == str(draft)
        assert [f["citekey"] for f in payload["findings"]] == ["uncited_2024"]

    def test_carries_the_reporting_floor_that_produced_it(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), min_run=9, gap=2, limit=5, as_json=True)

        payload = json.loads(capsys.readouterr().out)
        assert (payload["min_run"], payload["gap"], payload["limit"]) == (9, 2, 5)

    def test_the_default_min_run_is_reported_as_the_number_it_resolved_to(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), as_json=True)

        assert json.loads(capsys.readouterr().out)["min_run"] == overlap_index.DEFAULT_N

    def test_a_finding_carries_exactly_the_published_fields(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), as_json=True)

        finding = json.loads(capsys.readouterr().out)["findings"][0]
        assert list(finding) == [
            "id",
            "citekey",
            "page",
            "end_page",
            "tier",
            "span_words",
            "matched_words",
            "start",
            "line",
            "paragraph",
            "end_paragraph",
            "char_start",
            "char_end",
            "draft_text",
            "fragment",
            "context",
            "cites_source",
            "quoted",
            "score",
            "source_text",
            "names",
            "aligned_citekeys",
            "severity",
        ]

    def test_the_flags_are_booleans_not_the_printed_labels(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), as_json=True)

        out = capsys.readouterr().out
        assert "UNCITED SOURCE" not in out
        finding = json.loads(out)["findings"][0]
        assert finding["cites_source"] is False
        assert finding["quoted"] is False

    def test_a_quoted_run_from_a_cited_source_sets_both_bits(self, ledger_con, tmp_path, capsys):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            'As [@cited_2024] puts it, "alpha beta gamma delta epsilon zeta eta theta" exactly.\n'
        )

        cmd_scan(str(draft), as_json=True)

        finding = json.loads(capsys.readouterr().out)["findings"][0]
        assert finding["cites_source"] is True
        assert finding["quoted"] is True

    def test_it_serialises_the_same_findings_the_text_form_prints(
        self, ledger_con, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        findings, min_run, suppressed, _ = vc.scan_findings(str(draft))
        cmd_scan(str(draft), as_json=True)
        payload = json.loads(capsys.readouterr().out)

        assert payload["suppressed"] == suppressed
        assert len(payload["findings"]) == len(findings)
        for serialised, finding in zip(payload["findings"], findings):
            assert serialised["fragment"] == finding["fragment"]
            assert serialised["span_words"] == finding["span_words"]
            assert serialised["severity"] == vc._bucket(finding)
            expected = vc._flags(finding)
            assert (not serialised["cites_source"]) == ("UNCITED SOURCE" in expected)
            assert serialised["quoted"] == ("quoted" in expected)

    def test_start_is_a_word_offset_into_the_normalised_stream(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), as_json=True)

        finding = json.loads(capsys.readouterr().out)["findings"][0]
        words, _ = vc._tokenize_draft(draft.read_text())
        start, end = finding["start"], finding["start"] + finding["span_words"]
        assert " ".join(w.text for w in words[start:end]) == finding["fragment"]


class TestFindingLocators:
    def test_a_clean_draft_emits_an_empty_list_not_the_prose(self, ledger_con, tmp_path, capsys):
        draft = content_draft(config, "draft.md")
        draft.write_text("Nothing to see here at all.\n")

        cmd_scan(str(draft), as_json=True)

        out = capsys.readouterr().out
        assert "no verbatim run" not in out
        assert json.loads(out)["findings"] == []


class TestScanJsonSibling:
    def _planted(self, ledger_con, tmp_path, name="dt/survey.md"):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "cited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = config.DRAFTS_DIR / name
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(
            "As shown [@cited_2024], alpha beta gamma delta epsilon zeta eta theta appears here.\n"
        )
        return draft

    def test_written_without_json_being_asked_for(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md"])

        sibling = config.REVIEW_DIR / "dt" / "survey.verbatim.json"
        assert json.loads(sibling.read_text())["findings"][0]["citekey"] == "cited_2024"

    def test_it_is_reported_like_the_report_itself(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md"])

        assert "survey.verbatim.json" in capsys.readouterr().out

    def test_stdout_stays_pure_json_when_both_flags_are_given(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md"], as_json=True)

        captured = capsys.readouterr()
        json.loads(captured.out)  # raises if the summary leaked into it
        assert "survey.verbatim.json" in captured.err

    def test_what_it_prints_is_what_it_files_then_what_was_written(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md"], as_json=True)

        printed = capsys.readouterr().out
        filed = review.report_path(draft, "verbatim", "json")
        written = {"md": str(review.report_path(draft, "verbatim")), "json": str(filed)}
        assert printed == filed_then(filed.read_text(encoding="utf-8"), written=written)

    def test_two_runs_over_unchanged_input_are_byte_identical(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)
        sibling = config.REVIEW_DIR / "dt" / "survey.verbatim.json"

        cmd_scan(str(draft), write=True, formats=["md"])
        first = sibling.read_bytes()
        cmd_scan(str(draft), write=True, formats=["md"])

        assert sibling.read_bytes() == first

    def test_the_recorded_command_regenerates_the_file(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), limit=1, write=True, formats=["md"], as_json=True)

        command = json.loads(capsys.readouterr().out)["command"]
        assert "--limit 1" in command
        assert "--write" in command
        assert "--json" in command

    def test_the_report_and_its_payload_record_the_same_command(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md"])

        review_dir = config.REVIEW_DIR / "dt"
        command = json.loads((review_dir / "survey.verbatim.json").read_text())["command"]
        assert f"- Command: `{command}`" in (review_dir / "survey.verbatim.md").read_text()

    def test_naming_json_in_formats_still_yields_the_payload(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md", "json"])

        sibling = config.REVIEW_DIR / "dt" / "survey.verbatim.json"
        assert json.loads(sibling.read_text())["aid"] == "verbatim"

    def test_a_clean_draft_still_files_a_payload(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        add_parsed_item(ledger_con, tmp_path, "cited_2024", "wholly unrelated source text here")
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("Entirely original prose that shares nothing.\n")

        cmd_scan(str(draft), write=True, formats=["md"])

        assert (
            json.loads((config.REVIEW_DIR / "survey.verbatim.json").read_text())["findings"] == []
        )

    def test_the_payload_says_it_is_not_a_verdict(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        draft = self._planted(ledger_con, tmp_path)

        cmd_scan(str(draft), write=True, formats=["md"])

        payload = json.loads((config.REVIEW_DIR / "dt" / "survey.verbatim.json").read_text())
        assert "never a verdict" in payload["notice"]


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
        draft.write_text(f"First: {self.SOURCE}.\n\nSecond: {self.OTHER}.\n", encoding="utf-8")
        return draft

    def _baseline(self, draft, tmp_path):
        payload = vc.build_verbatim_scan(draft)
        path = tmp_path / "baseline.json"
        path.write_text(
            json.dumps({k: v for k, v in payload.items() if k not in UNPRINTED}, indent=2),
            encoding="utf-8",
        )
        return path

    def test_the_text_form_prints_the_drift_warning(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)
        payload = json.loads(baseline.read_text())
        payload["corpus_key"] = "corpus-some-other-model"
        baseline.write_text(json.dumps(payload, indent=2))

        cmd_recheck(str(draft), str(baseline))

        assert "warning: corpus key changed" in capsys.readouterr().out

    def test_the_text_form_names_every_bucket_of_the_comparison(self, ledger_con, tmp_path, capsys):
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

        cmd_recheck(str(draft), str(baseline))

        out = capsys.readouterr().out
        assert "resolved (1)" in out
        assert "persisting (1)" in out
        assert "new (0)" in out
        assert target["id"] in out

    def test_the_text_form_states_the_objective_delta(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = self._baseline(draft, tmp_path)

        cmd_recheck(str(draft), str(baseline))

        assert "2 -> 2" in capsys.readouterr().out


class TestBoundedInt:
    def test_casts_a_valid_value(self):
        assert verbatim_cli._bounded_int(1, "--n")("12") == 12

    def test_a_non_integer_is_a_usage_error(self):
        to_int = verbatim_cli._bounded_int(1, "--n")
        with pytest.raises(argparse.ArgumentTypeError) as exc:
            to_int("not-a-number")
        assert "not a valid value" in str(exc.value)

    def test_a_below_minimum_value_is_a_usage_error(self):
        to_int = verbatim_cli._bounded_int(1, "--n")
        with pytest.raises(argparse.ArgumentTypeError) as exc:
            to_int("0")
        assert "--n must be >= 1" in str(exc.value)


class TestMainInProcess:
    def test_no_argv_prints_usage_and_exits_zero(self, capsys):
        assert verbatim_cli.main([]) == 0
        assert "Usage:" in capsys.readouterr().out

    def test_dispatches_a_mode(self, ledger_con, tmp_path, capsys):
        draft = _content_draft(tmp_path, "Nothing to see here at all.\n")

        assert verbatim_cli.main(["scan", str(draft)]) == 0
        assert "no verbatim run of >= 8 words found" in capsys.readouterr().out

    def test_the_json_flag_reaches_the_scan(self, ledger_con, tmp_path, capsys):
        draft = _content_draft(tmp_path, "Nothing to see here at all.\n")

        assert verbatim_cli.main(["scan", str(draft), "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["findings"] == []

    def test_a_draft_outside_content_exits_one(self, isolated_config, tmp_path, capsys):
        outside = tmp_path / "not-in-content.md"
        outside.write_text("Anything.\n")

        assert verbatim_cli.main(["scan", str(outside)]) == 1

    def test_dispatches_overlap(self, isolated_config, tmp_path, capsys):
        draft = _content_draft(tmp_path, "Some claim citing nonexistent_key_2024.\n")

        assert verbatim_cli.main(["overlap", str(draft), "nonexistent_key_2024"]) == 0
        assert "no source text for nonexistent_key_2024" in capsys.readouterr().out

    def test_dispatches_locate_without_a_draft(self, isolated_config, capsys):
        assert verbatim_cli.main(["locate", "nonexistent_key_2024", "a phrase"]) == 0
        assert "nonexistent_key_2024" in capsys.readouterr().out

    def test_dispatches_recheck(self, ledger_con, tmp_path, capsys):
        draft = _content_draft(tmp_path, "Nothing to see here at all.\n")
        baseline = tmp_path / "baseline.json"
        baseline.write_text(
            json.dumps({"aid": "verbatim", "min_run": 8, "gap": 1, "limit": None, "findings": []})
        )

        assert verbatim_cli.main(["recheck", str(draft), "--baseline", str(baseline)]) == 0
        assert "objective findings (long + short): 0 -> 0 (+0)" in capsys.readouterr().out

    def test_an_unusable_baseline_exits_two(self, isolated_config, tmp_path, capsys):
        draft = _content_draft(tmp_path, "Anything.\n")
        baseline = tmp_path / "baseline.json"
        baseline.write_text(json.dumps({"aid": "verbatim", "findings": [], "limit": 5}))

        assert verbatim_cli.main(["recheck", str(draft), "--baseline", str(baseline)]) == 2
        assert "--limit 5" in capsys.readouterr().err

    def test_lexical_without_write_is_refused(self, isolated_config, tmp_path, capsys):
        draft = _content_draft(tmp_path, "Anything.\n")

        assert verbatim_cli.main(["scan", str(draft), "--lexical"]) == 2
        assert "--lexical needs --write" in capsys.readouterr().err

    @pytest.mark.parametrize(
        ("flag", "value"),
        [("--min-run", "8"), ("--gap", "1"), ("--limit", "5"), ("--formats", "md,tex,pdf")],
    )
    def test_lexical_refuses_a_flag_it_takes_from_the_report(
        self, isolated_config, tmp_path, capsys, flag, value
    ):
        draft = _content_draft(tmp_path, "Anything.\n")

        argv = ["scan", str(draft), "--write", "--lexical", flag, value]
        assert verbatim_cli.main(argv) == 2
        assert f"--lexical takes no {flag}:" in capsys.readouterr().err
        assert not review.report_path(draft, "verbatim", "json").exists()

    def test_lexical_with_write_refiles_the_report(self, ledger_con, tmp_path, capsys):
        draft = _content_draft(tmp_path, "Anything.\n")

        assert verbatim_cli.main(["scan", str(draft), "--write", "--lexical", "--json"]) == 0
        assert "did not run" in capsys.readouterr().out
        assert review.report_path(draft, "verbatim", "json").exists()

    def test_an_unscannable_request_exits_two(self, ledger_con, tmp_path, capsys):
        draft = _content_draft(tmp_path, "Anything.\n")

        assert verbatim_cli.main(["scan", str(draft), "--min-run", "4"]) == 2


class TestReportingWhatDidNotRun:
    def test_the_printed_form_names_the_tier_and_the_reason(self):
        text = format_scan([], 8, 0, [{"tier": "embedding", "reason": "no dossier"}])
        assert "tier embedding did not run: no dossier" in text

    def test_a_partial_entrys_bullet_line_does_not_say_did_not_run(self):
        text = format_scan(
            [], 8, 0, [{"tier": "embedding", "reason": "1 of 2 renamed", "partial": True}]
        )
        assert "did not run" not in text
        assert "ran, but not against everything" in text

    def test_the_printed_form_still_says_did_not_run_for_a_tier_that_never_ran(self):
        text = format_scan([], 8, 0, [{"tier": "embedding", "reason": "no dossier"}])
        assert "tier embedding did not run: no dossier" in text


class TestRegistration:
    def test_the_aid_is_in_both_tables(self):
        assert "verbatim" in review.AIDS
        assert review_main.AIDS["verbatim"][0] is verbatim_cli


class TestTheTextPath:
    def test_it_prints_the_text_and_never_the_json(self, ledger_con, tmp_path, capsys, monkeypatch):
        add_parsed_item(
            ledger_con, tmp_path, "uncited_2024", "alpha beta gamma delta epsilon zeta eta theta"
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "Prose citing nobody: alpha beta gamma delta epsilon zeta eta theta.\n",
            encoding="utf-8",
        )
        cmd_scan(draft)
        out = capsys.readouterr().out
        assert "uncited_2024" in out
        assert not out.lstrip().startswith("{")

    def test_the_allowlist_name_is_kept_off_the_json(self, ledger_con, capsys):
        draft = content_draft(config, "draft.md")
        draft.write_text("Nothing to see here at all.\n", encoding="utf-8")
        cmd_scan(draft, write=True, formats=("md",), as_json=True)
        captured = capsys.readouterr()
        filed = review.report_path(draft, "verbatim", "json")
        written = {"md": str(review.report_path(draft, "verbatim")), "json": str(filed)}
        assert captured.out == filed_then(filed.read_text(encoding="utf-8"), written=written)
        assert "allowlist" not in json.loads(captured.out)


class TestRenderText:
    def _planted(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con, tmp_path, "uncited_2024", "alpha beta gamma delta epsilon zeta eta theta"
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "As shown [@cited_2024], alpha beta gamma delta epsilon zeta eta theta.\n",
            encoding="utf-8",
        )
        return draft

    def test_scan_renders_from_its_payload(self, ledger_con, tmp_path, monkeypatch):
        draft = self._planted(ledger_con, tmp_path)
        payload = vc.build_verbatim_scan(draft, formats=["md"], write=True)
        assert_renders_from_its_payload(
            verbatim_cli.RENDERS["scan"], payload, tmp_path, monkeypatch
        )

    def test_scan_is_what_a_filed_run_prints(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        payload = vc.build_verbatim_scan(draft, formats=["md"], write=True)
        cmd_scan(draft, write=True, formats=("md",))
        assert capsys.readouterr().out == verbatim_cli.RENDERS["scan"](payload)

    def test_recheck_renders_from_its_payload(self, ledger_con, tmp_path, monkeypatch):
        draft = self._planted(ledger_con, tmp_path)
        baseline = vc.build_verbatim_scan(draft, formats=["md"], write=True)["written"]["json"]
        payload = vc.build_verbatim_recheck(draft, baseline)
        assert_renders_from_its_payload(
            verbatim_cli.RENDERS["recheck"], payload, tmp_path, monkeypatch
        )

    def test_recheck_is_what_the_command_prints(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = vc.build_verbatim_scan(draft, formats=["md"], write=True)["written"]["json"]
        payload = vc.build_verbatim_recheck(draft, baseline)
        cmd_recheck(draft, baseline)
        assert capsys.readouterr().out == verbatim_cli.RENDERS["recheck"](payload)

    def test_overlap_renders_from_its_payload(self, ledger_con, tmp_path, monkeypatch):
        add_parsed_item(ledger_con, tmp_path, "smith_2024", "Intro. brown fox jumps over. More.")
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "As shown [@smith_2024], brown fox jumps over the rest.\n", encoding="utf-8"
        )
        payload = vc.build_verbatim_overlap(draft, "smith_2024", 4)
        assert payload["runs"]
        assert_renders_from_its_payload(
            verbatim_cli.RENDERS["overlap"], payload, tmp_path, monkeypatch
        )

    def test_overlap_without_a_source_renders_too(self, isolated_config, tmp_path, monkeypatch):
        draft = content_draft(config, "draft.md")
        draft.write_text("Some claim citing smith_2024.\n", encoding="utf-8")
        payload = vc.build_verbatim_overlap(draft, "smith_2024")
        assert payload["source_found"] is False
        assert_renders_from_its_payload(
            verbatim_cli.RENDERS["overlap"], payload, tmp_path, monkeypatch
        )

    def test_locate_renders_from_its_payload(self, fixture_repo, tmp_path, monkeypatch):
        config.BIB_FILE_PATH.write_text(
            "@article{smith_2024,\n  title = {T},\n}\n", encoding="utf-8"
        )
        parsed_dir = fixture_repo / "content" / "parsed"
        parsed_dir.mkdir(parents=True)
        (parsed_dir / "smith_2024.txt").write_text(
            "nothing relevant\fdigital twin platform", encoding="utf-8"
        )
        payload = vc.build_verbatim_locate("smith_2024", ["digital twin"])
        assert payload["pages"] == 2
        assert_renders_from_its_payload(
            verbatim_cli.RENDERS["locate"], payload, tmp_path, monkeypatch
        )

    def test_the_four_modes_are_the_census_modes(self):
        assert set(verbatim_cli.BUILDS) == set(verbatim_cli.RENDERS)
        assert set(verbatim_cli.BUILDS) == {"overlap", "scan", "recheck", "locate"}


class TestRefusals:
    def test_overlap_on_a_missing_draft_exits_one(self, isolated_config, capsys):
        missing = config.DRAFTS_DIR / "nope.md"
        assert verbatim_cli.main(["overlap", str(missing), "smith_2024"]) == 1
        assert capsys.readouterr().err == f"No such draft: {missing}\n"

    def test_recheck_outside_content_exits_one(self, isolated_config, tmp_path, capsys):
        outside = tmp_path / "loose.md"
        outside.write_text("x\n", encoding="utf-8")
        assert verbatim_cli.main(["recheck", str(outside), "--baseline", "b.json"]) == 1
        assert "outside the content directory" in capsys.readouterr().err

    def test_a_missing_scan_draft_exits_one_with_json_too(self, isolated_config, capsys):
        missing = config.DRAFTS_DIR / "nope.md"
        assert verbatim_cli.main(["scan", str(missing), "--json"]) == 1
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "review verbatim scan", "not_found", 1)
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.review", "verbatim", "scan", str(missing), "--json"]
        )
        assert captured.err == f"No such draft: {missing}\n"

    @pytest.mark.parametrize("where", ["missing", "outside"])
    def test_an_overlap_refused_under_json_names_the_overlap_it_refused(
        self, isolated_config, tmp_path, where, capsys
    ):
        draft = config.DRAFTS_DIR / "nope.md"
        if where == "outside":
            draft = tmp_path / "loose.md"
            draft.write_text("x\n", encoding="utf-8")
        argv = ["overlap", str(draft), "smith_2024", "--n", "4"]
        assert verbatim_cli.main(argv) == 1
        text = capsys.readouterr()
        assert verbatim_cli.main([*argv, "--json"]) == 1
        captured = capsys.readouterr()
        reason = "not_found" if where == "missing" else "outside_project"
        document = refusal_in(captured.out, "review verbatim overlap", reason, 1)
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.review", "verbatim", *argv, "--json"]
        )
        assert (text.out, captured.err) == ("", text.err)

    def test_a_missing_recheck_draft_under_json_names_the_recheck_it_refused(
        self, isolated_config, capsys
    ):
        missing = config.DRAFTS_DIR / "nope.md"
        argv = ["recheck", str(missing), "--baseline", "b.json", "--json"]
        assert verbatim_cli.main(argv) == 1
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "review verbatim recheck", "not_found", 1)
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.review", "verbatim", *argv]
        )
        assert captured.err == f"No such draft: {missing}\n"


class TestTextAndJsonAreOneDict:
    def _planted(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "uncited_2024",
            "alpha beta gamma delta epsilon zeta eta theta iota kappa",
        )
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "Connective prose citing nobody: alpha beta gamma delta epsilon zeta eta theta.\n",
            encoding="utf-8",
        )
        return draft

    def test_scan(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        argv = [str(draft), "--write", "--formats", "md"]
        document = assert_same_dict("review verbatim scan", argv, capsys)
        assert document["verb"] == "review verbatim scan"
        assert document["findings"]

    def test_recheck(self, ledger_con, tmp_path, capsys):
        draft = self._planted(ledger_con, tmp_path)
        baseline = vc.build_verbatim_scan(draft, formats=["md"], write=True)["written"]["json"]
        argv = [str(draft), "--baseline", baseline]
        document = assert_same_dict("review verbatim recheck", argv, capsys)
        assert document["verb"] == "review verbatim recheck"

    def test_overlap(self, ledger_con, tmp_path, capsys):
        add_parsed_item(ledger_con, tmp_path, "smith_2024", "Intro. brown fox jumps over. More.")
        draft = content_draft(config, "draft.md")
        draft.write_text(
            "As shown [@smith_2024], brown fox jumps over the rest.\n", encoding="utf-8"
        )
        argv = [str(draft), "smith_2024", "--n", "4"]
        document = assert_same_dict("review verbatim overlap", argv, capsys)
        assert list(document) == [
            "verb",
            "command",
            "version",
            "citekey",
            "n",
            "source_found",
            "runs",
            "notes",
        ]
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.review", "verbatim", "overlap", *argv, "--json"]
        )
        assert document["runs"]

    def test_overlap_without_a_source(self, isolated_config, capsys):
        draft = content_draft(config, "draft.md")
        draft.write_text("Some claim citing smith_2024.\n", encoding="utf-8")
        argv = [str(draft), "smith_2024"]
        document = assert_same_dict("review verbatim overlap", argv, capsys)
        assert document["source_found"] is False
        assert document["command"].endswith(" smith_2024 --json")

    def test_locate(self, fixture_repo, capsys):
        config.BIB_FILE_PATH.write_text(
            "@article{smith_2024,\n  title = {T},\n}\n", encoding="utf-8"
        )
        parsed_dir = fixture_repo / "content" / "parsed"
        parsed_dir.mkdir(parents=True)
        (parsed_dir / "smith_2024.txt").write_text(
            "nothing relevant\fdigital twin platform", encoding="utf-8"
        )
        argv = ["smith_2024", "digital twin", "platform"]
        document = assert_same_dict("review verbatim locate", argv, capsys)
        assert list(document) == [
            "verb",
            "command",
            "version",
            "citekey",
            "pages",
            "phrases",
            "notes",
        ]
        assert document["command"] == (
            "python -m chitragupta.review verbatim locate smith_2024 'digital twin' platform --json"
        )


def test_a_lexical_refile_says_tier_three_did_not_run_on_this_text(ledger_con, monkeypatch, capsys):
    text = f"Intro.\n\n{RESTATED} tail.\n"
    draft = content_draft(config, "drafts/w.md")
    draft.write_text(text, encoding="utf-8")
    embedding(monkeypatch, [published_dict(filed(text, RESTATED))])
    vc.build_verbatim_scan(draft, write=True)
    capsys.readouterr()

    verbatim_cli.main(["scan", str(draft), "--write", "--lexical"])

    terminal = capsys.readouterr().out
    markdown = review.report_path(draft, "verbatim", "md").read_text(encoding="utf-8")
    for shown in (terminal, markdown):
        assert "did not run on this text" in shown
        assert "from an earlier run" in shown
    assert "ran and the findings below are real" not in markdown
    assert "kept only where their words are unchanged" in " ".join(markdown.split())
    assert "restatements left out" not in terminal + markdown

    draft.write_text(text.replace("quartz", "topaz"), encoding="utf-8")
    verbatim_cli.main(["scan", str(draft), "--write", "--lexical"])

    terminal = capsys.readouterr().out
    markdown = review.report_path(draft, "verbatim", "md").read_text(encoding="utf-8")
    for shown in (terminal, markdown):
        assert "restatements left out, their words changed since that run: 1" in shown


@pytest.mark.parametrize("flags", [[], ["--write", "--lexical"]])
def test_a_scan_with_no_ledger_refuses_instead_of_reporting_a_clean_draft(
    isolated_config, capsys, flags
):
    draft = content_draft(config, "drafts/n.md")
    draft.write_text("Plain words only.\n", encoding="utf-8")

    assert review_main.main(["verbatim", "scan", str(draft), *flags]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("[error] No ledger at ")

    assert review_main.main(["verbatim", "scan", str(draft), *flags, "--json"]) == 1
    refusal_in(capsys.readouterr().out, "review verbatim scan", "no_ledger", 1)


@pytest.mark.parametrize("flags", [[], ["--json"]])
def test_a_recheck_with_no_ledger_refuses_instead_of_resolving_every_finding(
    ledger_con, tmp_path, capsys, flags
):
    phrase = "shared phrase appears in both the source paper and here"
    add_parsed_item(ledger_con, tmp_path, "smith_2024", phrase)
    draft = content_draft(config, "drafts/n.md")
    draft.write_text(f"The {phrase}.\n", encoding="utf-8")
    baseline = tmp_path / "baseline.json"
    scanned = vc.build_verbatim_scan(draft)
    assert scanned["findings"]
    baseline.write_text(json.dumps(scanned), encoding="utf-8")
    before = baseline.read_bytes()
    ledger_con.close()
    config.LEDGER_PATH.unlink()

    argv = ["verbatim", "recheck", str(draft), "--baseline", str(baseline), *flags]
    assert review_main.main(argv) == 1
    captured = capsys.readouterr()
    if flags:
        refusal_in(captured.out, "review verbatim recheck", "no_ledger", 1)
    else:
        assert captured.out == ""
        assert captured.err.startswith("[error] No ledger at ")
    assert baseline.read_bytes() == before
