import argparse
import json

from chitragupta.cli import review as review_main
from chitragupta.cli.review import figure as figure_cli
from chitragupta.core import config
from chitragupta.core import review
from chitragupta.core.review import figure_layout
from tests.cli._purity import assert_renders_from_its_payload
from tests.conftest import figure_shown, with_appended
from tests.core.review.test_figure_layout import _draft_with_figure


def text_of(draft, results):
    return figure_cli.render_report(figure_shown(draft, results))


class TestMeasurabilityReport:
    def test_the_text_report_no_longer_calls_an_unmeasured_figure_clean(self, tmp_path):
        results = [figure_layout.FigureResult(path=tmp_path / "figures" / "quiet.tex", boxes={})]

        text = text_of(tmp_path / "s.md", results)

        assert "No layout findings" not in text
        assert "quiet.tex" in text
        assert "names no node" in text

    def test_a_genuinely_clean_figure_still_says_it_is_not_a_verdict(self, tmp_path):
        results = [
            figure_layout.FigureResult(
                path=tmp_path / "figures" / "flow.tex",
                declared=["a"],
                boxes={
                    "a": (0.0, 0.0, 10.0, 10.0),
                    figure_layout.BBOX_NAME: (0.0, 0.0, 11.0, 11.0),
                },
            )
        ]

        text = text_of(tmp_path / "s.md", results)

        assert "No layout findings" in text
        assert "not a verdict" in text

    def test_an_unmeasured_name_is_printed_beside_the_findings_it_undermines(self, tmp_path):
        results = [
            figure_layout.FigureResult(
                path=tmp_path / "figures" / "tree.tex",
                declared=["source", "batch", "live"],
                boxes={
                    "source": (0.0, 0.0, 10.0, 10.0),
                    figure_layout.BBOX_NAME: (0.0, 0.0, 10.0, 300.0),
                },
            )
        ]

        text = text_of(tmp_path / "s.md", results)

        assert "protrudes" in text
        assert "declared but not measured: `batch`, `live`" in text

    def test_a_stranded_arrowhead_reaches_the_text_and_the_findings(self, tmp_path):
        results = [
            figure_layout.FigureResult(
                path=tmp_path / "figures" / "flow.tex",
                stranded=["46,36"],
            )
        ]

        text = text_of(tmp_path / "s.md", results)
        findings = figure_layout.payload(tmp_path / "s.md", results, "cmd")["findings"]

        assert "46,36" in text
        assert findings == [
            {
                "figure": str(tmp_path / "figures" / "flow.tex"),
                "kind": "stranded-arrowhead",
                "at": "46,36",
            }
        ]


class TestLoadsLibraryByHand:
    def test_it_reaches_the_text_and_the_findings(self, tmp_path):
        results = [
            figure_layout.FigureResult(
                path=tmp_path / "figures" / "flow.tex",
                by_hand=["tikz@node@reset@hook"],
            )
        ]

        text = text_of(tmp_path / "s.md", results)
        findings = figure_layout.payload(tmp_path / "s.md", results, "cmd")["findings"]

        assert "tikz@node@reset@hook" in text
        assert "preamble" in text
        assert findings == [
            {
                "figure": str(tmp_path / "figures" / "flow.tex"),
                "kind": "loads-library-by-hand",
                "internal": "tikz@node@reset@hook",
            }
        ]


class TestReport:
    def test_a_clean_draft_says_so(self, tmp_path):
        draft = tmp_path / "survey.md"
        draft.write_text("No figures.\n", encoding="utf-8")

        text = text_of(draft, [])

        assert "no figures" in text.lower()

    def test_the_continuous_score_is_labelled_as_advisory(self, tmp_path):
        draft = tmp_path / "survey.md"
        result = figure_layout.FigureResult(
            path=tmp_path / "figures" / "flow.tex",
            declared=["a"],
            boxes={"a": (0.0, 0.0, 10.0, 10.0), figure_layout.BBOX_NAME: (0.0, 0.0, 20.0, 10.0)},
        )

        text = text_of(draft, [result])

        assert "human-read only" in text
        assert "50" in text

    def test_two_runs_over_an_unchanged_draft_are_byte_identical(self, tmp_path):
        draft = _draft_with_figure(tmp_path, "\\node (a) {A};\n\\draw (a) -- (b);\n")
        results = figure_layout.check_draft(draft)

        assert text_of(draft, results) == text_of(draft, results)


class TestCli:
    def test_it_exits_zero_even_with_findings(self, tmp_path, isolated_config, capsys):
        config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        words = " ".join(f"word{n}" for n in range(30))
        draft = _draft_with_figure(config.DRAFTS_DIR, f"\\node (a) {{{words}}};\n")

        code = figure_cli.main([str(draft)])

        assert code == 0
        assert "30 words" in capsys.readouterr().out

    def test_a_missing_draft_exits_one(self, tmp_path, isolated_config, capsys):
        code = figure_cli.main([str(tmp_path / "nope.md")])

        assert code == 1

    def test_json_prints_the_payload(self, isolated_config, capsys):
        config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        draft = _draft_with_figure(config.DRAFTS_DIR, "\\node (a) {A};\n")

        code = figure_cli.main([str(draft), "--json"])

        assert code == 0
        assert json.loads(capsys.readouterr().out)["aid"] == "figure"

    def test_write_files_the_report_and_its_json_sibling(self, isolated_config):
        config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        draft = _draft_with_figure(config.DRAFTS_DIR, "\\node (a) {A};\n")

        assert figure_cli.main([str(draft), "--write", "--formats", "md"]) == 0
        assert review.report_path(draft, "figure").exists()
        assert review.report_path(draft, "figure", "json").exists()

    def test_flags_hang_off_a_parser_the_entry_point_supplies(self):
        sub = argparse.ArgumentParser().add_subparsers().add_parser("figure")
        figure_cli.build_parser(sub)

        args = sub.parse_args(["draft.md", "--json"])

        assert args.draft == "draft.md" and args.json is True


class TestMarkdownReport:
    def test_a_failed_compile_reaches_both_the_text_and_the_findings(self, tmp_path):
        results = [
            figure_layout.FigureResult(
                path=tmp_path / "figures" / "broken.tex",
                failed="! Missing $ inserted.",
            )
        ]

        text = text_of(tmp_path / "s.md", results)
        findings = figure_layout.payload(tmp_path / "s.md", results, "cmd")["findings"]

        assert "does not compile" in text
        assert [f["kind"] for f in findings] == ["does-not-compile"]

    def test_overlap_and_protrusion_are_named_in_the_printed_text(self, tmp_path):
        results = [
            figure_layout.FigureResult(
                path=tmp_path / "figures" / "flow.tex",
                declared=["a", "b"],
                boxes={
                    "a": (0.0, 0.0, 40.0, 10.0),
                    "b": (20.0, 0.0, 60.0, 10.0),
                    figure_layout.BBOX_NAME: (0.0, 0.0, 60.0, 300.0),
                },
            )
        ]

        text = text_of(tmp_path / "s.md", results)

        assert "overlap" in text
        assert "protrudes" in text

    def test_a_figure_with_nothing_to_say_gets_no_empty_heading(self, tmp_path):
        results = [figure_layout.FigureResult(path=tmp_path / "figures" / "quiet.tex")]

        text = text_of(tmp_path / "s.md", results)

        assert "quiet.tex" not in text
        assert "No layout findings" in text

    def test_a_clean_figure_says_it_is_not_a_verdict(self, tmp_path):
        results = [
            figure_layout.FigureResult(
                path=tmp_path / "figures" / "flow.tex",
                declared=["a"],
                boxes={
                    "a": (0.0, 0.0, 10.0, 10.0),
                    figure_layout.BBOX_NAME: (0.0, 0.0, 11.0, 11.0),
                },
            )
        ]

        text = text_of(tmp_path / "s.md", results)

        assert "not a verdict" in text

    def test_a_skipped_host_is_reported_rather_than_silently_dropped(self, tmp_path):
        results = [
            figure_layout.FigureResult(
                path=tmp_path / "figures" / "flow.tex",
                skipped="tikz.sty is not installed",
            )
        ]

        text = text_of(tmp_path / "s.md", results)

        assert "geometry not checked" in text
        assert (
            figure_layout.payload(tmp_path / "s.md", results, "cmd")["figures"][0][
                "geometry_checked"
            ]
            is False
        )


class TestRegistration:
    def test_the_aid_is_in_both_tables(self):
        assert "figure" in review.AIDS
        assert "figure" in review_main.AIDS


class TestTheJson:
    def test_it_is_the_filed_document_then_what_was_written(
        self, isolated_config, capsys
    ):
        config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        draft = _draft_with_figure(config.DRAFTS_DIR, "\\node (a) {A};\n")
        args = ["figure", str(draft), "--json", "--write", "--formats", "md"]
        assert review_main.main(args) == 0
        captured = capsys.readouterr()
        filed = review.report_path(draft, "figure", "json")
        written = {"md": str(review.report_path(draft, "figure")), "json": str(filed)}
        assert captured.out == with_appended(filed.read_text("utf-8"), written=written)
        assert not set(figure_layout.NOT_YET_PRINTED) & set(json.loads(captured.out))
        assert "figure.md" in captured.err


class TestRenderText:
    def test_it_renders_from_its_payload(self, isolated_config, tmp_path, monkeypatch):
        config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        words = " ".join(f"word{n}" for n in range(30))
        draft = _draft_with_figure(config.DRAFTS_DIR, f"\\node (a) {{{words}}};\n")
        payload = figure_layout.build_figure(draft, formats=["md"], write=True)
        assert_renders_from_its_payload(figure_cli.render_text, payload, tmp_path, monkeypatch)

    def test_it_is_what_a_filed_run_prints(self, isolated_config, capsys):
        config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        draft = _draft_with_figure(config.DRAFTS_DIR, "\\node (a) {A};\n\\draw (a) -- (b);\n")
        payload = figure_layout.build_figure(draft, formats=["md"], write=True)
        assert figure_cli.main([str(draft), "--write", "--formats", "md"]) == 0
        assert capsys.readouterr().out == figure_cli.render_text(payload)

    def test_a_figure_named_twice_is_reported_twice(self, tmp_path):
        result = figure_layout.FigureResult(path=tmp_path / "f.tex", stranded=["1,0"])
        text = text_of(tmp_path / "s.md", [result, result])
        assert text.count("an arrowhead lands mid-line at `(1,0)`") == 2

    def test_it_has_a_standalone_parser_too(self):
        assert isinstance(figure_cli.build_parser(), argparse.ArgumentParser)
