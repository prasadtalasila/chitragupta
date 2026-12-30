import json
from pathlib import Path

import pytest

from chitragupta.core import review
from chitragupta.core import tikz
from chitragupta.core.review import figure_layout
from tests.conftest import needs_tikz
from tests.kits.review import figure_shown


class TestFiguresIn:
    def test_finds_a_markdown_drafts_marked_figure(self, tmp_path):
        (tmp_path / "figures").mkdir()
        figure = tmp_path / "figures" / "flow.tex"
        figure.write_text(
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}\n", encoding="utf-8"
        )
        draft = tmp_path / "survey.md"
        draft.write_text("Text.\n\n<!-- figure: figures/flow -->\n\nMore.\n", encoding="utf-8")

        assert figure_layout.figures_in(draft) == [figure]

    def test_drops_a_marker_naming_a_file_that_is_not_there(self, tmp_path):
        draft = tmp_path / "survey.md"
        draft.write_text("<!-- figure: figures/missing -->\n", encoding="utf-8")

        assert figure_layout.figures_in(draft) == []

    def test_finds_a_tex_fragments_real_input(self, tmp_path):
        (tmp_path / "figures").mkdir()
        figure = tmp_path / "figures" / "arch.tex"
        figure.write_text(
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}\n", encoding="utf-8"
        )
        draft = tmp_path / "chapter.tex"
        draft.write_text("\\input{figures/arch.tex}\n%figure: figures/arch\n", encoding="utf-8")

        assert figure_layout.figures_in(draft) == [figure]

    def test_a_draft_with_no_figures_yields_nothing(self, tmp_path):
        draft = tmp_path / "survey.md"
        draft.write_text("Prose only, no figure at all.\n", encoding="utf-8")

        assert figure_layout.figures_in(draft) == []


def _draft_with_figure(tmp_path, body: str, name: str = "flow"):
    (tmp_path / "figures").mkdir(exist_ok=True)
    (tmp_path / "figures" / f"{name}.tex").write_text(body, encoding="utf-8")
    draft = tmp_path / "survey.md"
    existing = draft.read_text(encoding="utf-8") if draft.exists() else "Prose.\n"
    draft.write_text(f"{existing}\n<!-- figure: figures/{name} -->\n", encoding="utf-8")
    return draft


class TestCheckDraft:
    def test_a_draft_with_no_figures_reports_nothing(self, tmp_path):
        draft = tmp_path / "survey.md"
        draft.write_text("No figures at all.\n", encoding="utf-8")

        assert figure_layout.check_draft(draft) == []

    def test_static_checks_run_without_any_compile(self, tmp_path, monkeypatch):
        def _no_tikz():
            raise figure_layout.MissingBinary("tikz.sty is not installed")

        monkeypatch.setattr(figure_layout, "require_tikz", _no_tikz)
        words = " ".join(f"word{n}" for n in range(30))
        draft = _draft_with_figure(tmp_path, f"\\node (a) {{{words}}};\n\\draw (a) -- (b);\n")

        results = figure_layout.check_draft(draft)

        assert len(results) == 1
        assert results[0].overlong == [("a", 30)]
        assert results[0].edges == [("a", "b")]
        assert results[0].boxes is None
        assert results[0].skipped

    def test_a_host_with_no_lualatex_skips_geometry_rather_than_crashing(
        self, tmp_path, monkeypatch
    ):
        def _no_lualatex(binary):
            raise figure_layout.MissingBinary(f"'{binary}' is not on PATH.")

        monkeypatch.setattr(figure_layout, "require_binary", _no_lualatex)
        draft = _draft_with_figure(tmp_path, "\\node (a) {A};\n")

        results = figure_layout.check_draft(draft)

        assert results[0].boxes is None
        assert "lualatex" in results[0].skipped

    @pytest.mark.slow
    @needs_tikz
    def test_a_broken_figure_does_not_stop_the_others(self, tmp_path):
        _draft_with_figure(tmp_path, "\\begin{tikzpicture}\n\\node (a) {\n", name="broken")
        draft = _draft_with_figure(
            tmp_path,
            "\\begin{tikzpicture}\n\\node (b) at (0,0) {B};\n\\end{tikzpicture}\n",
            name="fine",
        )

        results = {r.path.stem: r for r in figure_layout.check_draft(draft)}

        assert results["broken"].failed is not None
        assert results["fine"].failed is None
        assert results["fine"].boxes is not None

    @pytest.mark.slow
    @needs_tikz
    def test_overlapping_nodes_are_found_end_to_end(self, tmp_path):
        draft = _draft_with_figure(
            tmp_path,
            "\\begin{tikzpicture}\n"
            "\\node (a) at (0,0) {A long label here};\n"
            "\\node (b) at (0.3,0) {Another long label};\n"
            "\\end{tikzpicture}\n",
        )

        results = figure_layout.check_draft(draft)

        assert results[0].overlapping == [("a", "b")]


class TestMeasurability:
    def test_a_figure_that_names_no_node_measured_nothing(self):
        result = tikz.FigureResult(path=Path("flow.tex"), boxes={})

        assert result.nothing_measurable is True
        assert result.has_findings is True

    def test_a_figure_with_a_measured_node_did_measure_something(self):
        result = tikz.FigureResult(
            path=Path("flow.tex"), declared=["a"], boxes={"a": (0.0, 0.0, 1.0, 1.0)}
        )

        assert result.nothing_measurable is False
        assert result.unmeasured == []

    def test_an_uncompiled_figure_makes_no_claim_either_way(self):
        skipped = tikz.FigureResult(path=Path("f.tex"), skipped="no tikz.sty")
        failed = tikz.FigureResult(path=Path("f.tex"), failed="! Missing $ inserted.")

        assert skipped.nothing_measurable is False
        assert failed.nothing_measurable is False

    def test_a_name_that_did_not_come_back_is_reported(self):
        result = tikz.FigureResult(
            path=Path("tree.tex"),
            declared=["source", "batch", "live"],
            boxes={"source": (0.0, 0.0, 1.0, 1.0)},
        )

        assert result.unmeasured == ["batch", "live"]
        assert result.nothing_measurable is False

    def test_the_pictures_own_bounding_box_does_not_count_as_a_measured_node(self):
        result = tikz.FigureResult(
            path=Path("flow.tex"), boxes={tikz.BBOX_NAME: (0.0, 0.0, 10.0, 10.0)}
        )

        assert result.nothing_measurable is True

    def test_check_draft_records_what_the_figure_declared(self, tmp_path, monkeypatch):
        def _no_tikz():
            raise figure_layout.MissingBinary("tikz.sty is not installed")

        monkeypatch.setattr(figure_layout, "require_tikz", _no_tikz)
        draft = _draft_with_figure(tmp_path, "\\node (a) at (0,0) {A};\n\\node (b) at (2,0) {B};\n")

        assert figure_layout.check_draft(draft)[0].declared == ["a", "b"]

    @pytest.mark.slow
    @needs_tikz
    def test_an_anonymous_figure_is_reported_as_unmeasurable_end_to_end(self, tmp_path):
        draft = _draft_with_figure(
            tmp_path,
            "\\begin{tikzpicture}\n\\draw (0,0) rectangle (2,1);\n\\end{tikzpicture}\n",
        )

        result = figure_layout.check_draft(draft)[0]

        assert result.failed is None
        assert result.nothing_measurable is True


class TestMeasurabilityReport:
    def test_unmeasurability_is_a_finding_in_the_json(self, tmp_path):
        results = [tikz.FigureResult(path=tmp_path / "figures" / "quiet.tex", boxes={})]

        body = figure_layout.payload(tmp_path / "s.md", results, "cmd")

        assert [f["kind"] for f in body["findings"]] == ["nothing-measurable"]

    def test_the_unmeasured_names_are_a_diagnostic_and_never_a_finding(self, tmp_path):
        results = [
            tikz.FigureResult(
                path=tmp_path / "figures" / "tree.tex",
                declared=["source", "batch"],
                boxes={
                    "source": (0.0, 0.0, 2.0, 2.0),
                    tikz.BBOX_NAME: (0.0, 0.0, 2.0, 2.0),
                },
            )
        ]

        body = figure_layout.payload(tmp_path / "s.md", results, "cmd")

        assert body["figures"][0]["names_declared"] == ["source", "batch"]
        assert body["figures"][0]["names_unmeasured"] == ["batch"]
        assert body["findings"] == []

    def test_the_shipped_geometry_checked_key_keeps_its_meaning(self, tmp_path):
        results = [tikz.FigureResult(path=tmp_path / "figures" / "quiet.tex", boxes={})]

        figures = figure_layout.payload(tmp_path / "s.md", results, "cmd")["figures"]

        assert figures[0]["geometry_checked"] is True
        assert figures[0]["names_declared"] == []

    def test_the_markdown_says_it_too(self, tmp_path):
        results = [tikz.FigureResult(path=tmp_path / "figures" / "quiet.tex", boxes={})]

        body = figure_layout.render_markdown(figure_shown(tmp_path / "s.md", results))

        assert "names no node" in body
        assert "Nothing to report" not in body

    def test_check_draft_finds_a_stranded_arrowhead_without_any_compile(
        self, tmp_path, monkeypatch
    ):
        def _no_tikz():
            raise figure_layout.MissingBinary("tikz.sty is not installed")

        monkeypatch.setattr(figure_layout, "require_tikz", _no_tikz)
        draft = _draft_with_figure(
            tmp_path, "\\draw[->] (46,36) -- (46,44);\n\\draw[->] (46,32) -- (46,36);\n"
        )

        assert figure_layout.check_draft(draft)[0].stranded == ["46,36"]


class TestLoadsLibraryByHand:
    def test_a_plain_load_is_fine(self):
        assert tikz.loads_library_by_hand(r"\usetikzlibrary{positioning}") == []

    def test_clearing_the_loaded_flag(self):
        source = r"\expandafter\let\csname tikz@library@positioning@loaded\endcsname\relax"

        assert tikz.loads_library_by_hand(source) == ["tikz@library@positioning@loaded"]

    def test_touching_the_node_reset_hook(self):
        assert tikz.loads_library_by_hand(r"\let\savedhook\tikz@node@reset@hook") == [
            "tikz@node@reset@hook"
        ]

    def test_both_generations_in_one_file(self):
        source = "\\csname tikz@library@fit@loaded\\endcsname\n\\let\\s\\tikz@node@reset@hook\n"

        assert tikz.loads_library_by_hand(source) == [
            "tikz@library@fit@loaded",
            "tikz@node@reset@hook",
        ]

    def test_a_dotted_library_name(self):
        source = r"\csname tikz@library@arrows.meta@loaded\endcsname"

        assert tikz.loads_library_by_hand(source) == ["tikz@library@arrows.meta@loaded"]

    def test_a_repeat_is_named_once(self):
        source = "\\tikz@node@reset@hook\n\\tikz@node@reset@hook\n"

        assert tikz.loads_library_by_hand(source) == ["tikz@node@reset@hook"]

    def test_a_commented_out_workaround_is_not_flagged(self):
        assert tikz.loads_library_by_hand("% \\tikz@node@reset@hook") == []

    def test_it_counts_as_a_finding(self, tmp_path):
        result = tikz.FigureResult(
            path=tmp_path / "figures" / "flow.tex", by_hand=["tikz@node@reset@hook"]
        )

        assert result.has_findings

    def test_check_draft_finds_one_without_any_compile(self, tmp_path, monkeypatch):
        def _no_tikz():
            raise figure_layout.MissingBinary("tikz.sty is not installed")

        monkeypatch.setattr(figure_layout, "require_tikz", _no_tikz)
        draft = _draft_with_figure(
            tmp_path, "\\let\\saved\\tikz@node@reset@hook\n\\node (a) {A};\n"
        )

        assert figure_layout.check_draft(draft)[0].by_hand == ["tikz@node@reset@hook"]


class TestReport:
    def test_the_json_payload_carries_the_reviews_envelope(self, tmp_path, isolated_config):
        from chitragupta.core import config

        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("No figures.\n", encoding="utf-8")

        payload = figure_layout.payload(draft, [], "cmd")

        assert payload["aid"] == "figure"
        assert "notice" in payload and "version" in payload
        assert payload["findings"] == []


class TestCli:
    def test_the_recorded_command_carries_the_flags_used(self, tmp_path):
        command = figure_layout.INVOCATION.command({"draft": tmp_path / "d.md", "write": True})

        assert "--json" in command and "--write" in command


class TestMarkdownReport:
    def test_it_names_every_figure_it_checked(self, tmp_path):
        results = [tikz.FigureResult(path=tmp_path / "figures" / "flow.tex")]

        body = figure_layout.render_markdown(figure_shown(tmp_path / "s.md", results))

        assert "flow.tex" in body
        assert "edge list" in body.lower()

    def test_a_draft_with_no_figures_says_so(self, tmp_path):
        body = figure_layout.render_markdown(figure_shown(tmp_path / "s.md", []))

        assert "No figures found" in body

    def test_the_emptiness_proportion_is_never_a_finding(self, tmp_path):
        results = [
            tikz.FigureResult(
                path=tmp_path / "figures" / "flow.tex",
                declared=["a"],
                boxes={
                    "a": (0.0, 0.0, 5.0, 5.0),
                    tikz.BBOX_NAME: (0.0, 0.0, 100.0, 100.0),
                },
            )
        ]

        body = figure_layout.payload(tmp_path / "s.md", results, "cmd")

        assert body["figures"][0]["empty_fraction"] > 0.9
        assert not any("empt" in f["kind"] for f in body["findings"])

    def test_protrusion_and_overlap_do_become_findings(self, tmp_path):
        results = [
            tikz.FigureResult(
                path=tmp_path / "figures" / "flow.tex",
                declared=["a", "b"],
                boxes={
                    "a": (0.0, 0.0, 40.0, 10.0),
                    "b": (20.0, 0.0, 60.0, 10.0),
                    tikz.BBOX_NAME: (0.0, 0.0, 60.0, 300.0),
                },
            )
        ]

        kinds = {
            f["kind"] for f in figure_layout.payload(tmp_path / "s.md", results, "cmd")["findings"]
        }

        assert kinds == {"node-overlap", "content-protrusion"}

    def test_the_markdown_still_names_a_figure_it_had_nothing_to_say_about(self, tmp_path):
        results = [tikz.FigureResult(path=tmp_path / "figures" / "quiet.tex")]

        body = figure_layout.render_markdown(figure_shown(tmp_path / "s.md", results))

        assert "quiet.tex" in body
        assert "Nothing to report" in body


class TestBuildFigure:
    def test_it_files_the_json_document_without_the_shown_fields(self, isolated_config):
        from chitragupta.core import config

        config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        draft = _draft_with_figure(config.DRAFTS_DIR, "\\node (a) {A};\n")
        payload = figure_layout.build_figure(draft, formats=["md"], write=True)
        filed = json.loads(review.report_path(draft, "figure", "json").read_text("utf-8"))
        shown = {k: v for k, v in payload.items() if k != "written"}
        assert {k: v for k, v in shown.items() if k not in figure_layout.NOT_YET_PRINTED} == filed
        assert set(payload["written"]) == {"md", "json"}

    def test_it_shows_the_report_with_the_fields_the_text_needs(self, isolated_config, emitted):
        from chitragupta.core import config

        config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        draft = config.DRAFTS_DIR / "survey.md"
        draft.write_text("No figures.\n", encoding="utf-8")
        payload = figure_layout.build_figure(draft)
        [event] = emitted
        assert event["report"]["geometry_skipped"] == ""
        assert event["report"]["finding_figure"] == []
        assert payload["written"] == {}

    def test_extras_index_each_finding_by_its_figure(self, tmp_path):
        quiet = tikz.FigureResult(path=tmp_path / "a.tex")
        loud = tikz.FigureResult(path=tmp_path / "b.tex", stranded=["0,0", "1,1"])
        skipped = tikz.FigureResult(path=tmp_path / "c.tex", skipped="no lualatex")
        assert figure_layout.extras([quiet, loud, skipped]) == {
            "geometry_skipped": "",
            "finding_figure": [1, 1],
        }
        assert figure_layout.extras([skipped])["geometry_skipped"] == "no lualatex"
