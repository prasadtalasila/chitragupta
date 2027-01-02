import json
from pathlib import Path

import pytest

from chitragupta.core.review import _blocks, _citation_provenance_render
from chitragupta.core.review import citation_provenance as cp
from chitragupta.core import config, events, review
from chitragupta.core.policy import scope
from chitragupta.core.refusals import NotFound, OutsideProject
from chitragupta.core.corpus import passages
from chitragupta.core.draft import render_output
from chitragupta.core.draft.render_output._errors import MissingBinary
from tests.conftest import add_item, plant_sidecar


def _noted(emitted):
    return "".join(event["text"] for event in emitted)


class TestClaims:
    def test_reconstructs_a_sentence_across_wrapped_lines(self, isolated_config):
        draft = (
            "Simulation has become a cornerstone of developing\n"
            "and validating these systems\n"
            "[@zampetti_continuous_2023].\n"
        )
        ((line, citekey, claim),) = cp.claims(draft)

        assert citekey == "zampetti_continuous_2023"
        assert line == 3, "line number still points at the citation itself"
        assert claim.startswith("Simulation has become a cornerstone")
        assert "validating these systems" in claim

    def test_picks_the_citing_sentence_not_the_whole_paragraph(self, isolated_config):
        draft = (
            "Twins support what-if analysis [@a_2024]. Testing is a\n"
            "separate concern entirely [@b_2024].\n"
        )
        found = {k: c for _, k, c in cp.claims(draft)}

        assert "what-if" in found["a_2024"]
        assert "what-if" not in found["b_2024"]
        assert "separate concern" in found["b_2024"]

    def test_does_not_split_on_abbreviations(self, isolated_config):
        draft = "As Fig. 1 shows, the loop closes [@a_2024].\n"
        ((_, _, claim),) = cp.claims(draft)
        assert claim.startswith("As Fig. 1 shows")

    def test_strips_citation_markup_from_the_claim(self, isolated_config):
        draft = "Digital twins close the loop [@a_2024].\n"
        ((_, _, claim),) = cp.claims(draft)
        assert "[@" not in claim
        assert claim == "Digital twins close the loop."

    def test_closes_the_gap_the_marker_leaves(self, isolated_config):
        draft = "Systems integrate computation [@a_2024], or so it is claimed.\n"
        ((_, _, claim),) = cp.claims(draft)
        assert claim == "Systems integrate computation, or so it is claimed."
        assert "  " not in claim

    def test_a_narrative_citet_leaves_a_placeholder_in_the_grammar(self, isolated_config):
        draft = "The vocabulary of \\citet{a_2024} sharpens the claim.\n"
        ((_, _, claim),) = cp.claims(draft)
        assert claim == "The vocabulary of [...] sharpens the claim."

    def test_parenthetical_forms_are_still_removed_entirely(self, isolated_config):
        assert cp.claims("The loop closes \\citep{a_2024}, as measured.\n") == [
            (1, "a_2024", "The loop closes, as measured.")
        ]
        assert cp.claims("The loop closes \\cite{a_2024}, as measured.\n") == [
            (1, "a_2024", "The loop closes, as measured.")
        ]

    def test_the_placeholder_contributes_no_word_to_the_score(self, isolated_config):
        ((_, _, claim),) = cp.claims("The vocabulary of \\citet{a_2024} sharpens.\n")
        assert passages.distinctive(claim) == passages.distinctive("The vocabulary of sharpens.")

    def test_no_citations_yields_nothing(self, isolated_config):
        assert cp.claims("Plain prose with no citations.\n") == []

    def test_a_percent_sign_in_markdown_is_not_a_comment(self, isolated_config):
        assert [k for _, k, _ in cp.claims("Accuracy rose 30% [@a_2024].\n")] == ["a_2024"]

    def test_a_commented_out_citation_in_a_tex_draft_is_not_a_claim(self, isolated_config):
        add_item("a_2024")
        path = config.CONTENT_DIR / "d.tex"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Layers matter \\citep{a_2024}.\n% Dropped in review: \\citep{b_2024}\n")

        assert [f.citekey for f in cp.build_report(path).findings] == ["a_2024"]


class TestBlockShapedClaims:
    TABLE = (
        "Models fall into three families.\n"
        "\n"
        "| Model type | What it is built from | Typical use |\n"
        "|---|---|---|\n"
        "| Physics-based | Known structural equations [@a_2024] | Simulating a bridge |\n"
        "| Statistical | Measured hysteresis data [@b_2024] | Identifying behaviour |\n"
    )

    def test_a_table_row_is_the_claim_not_the_whole_table(self, isolated_config):
        found = {k: c for _, k, c in cp.claims(self.TABLE)}

        assert "Known structural equations" in found["a_2024"]
        assert "Measured hysteresis data" not in found["a_2024"], "the other row leaked in"
        assert "Model type" not in found["a_2024"], "the header row leaked in"

    def test_table_cells_read_as_prose(self, isolated_config):
        found = {k: c for _, k, c in cp.claims(self.TABLE)}

        assert (
            found["a_2024"] == "Physics-based -- Known structural equations -- Simulating a bridge"
        )
        assert "|" not in found["a_2024"], (
            "a raw pipe becomes a wall of \\textbar{} in the tex render"
        )
        assert "---" not in found["b_2024"], "the |---|---| separator row is not content"

    def test_two_citations_in_one_table_are_told_apart(self, isolated_config):
        found = {k: c for _, k, c in cp.claims(self.TABLE)}
        assert found["a_2024"] != found["b_2024"]

    def test_a_row_scores_on_its_own_words(self, isolated_config):
        add_item(
            "a_2024", parsed_text="known structural equations simulating a bridge deck\fpage two"
        )
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.TABLE)

        report = cp.build_report(path)
        row = next(f for f in report.findings if f.citekey == "a_2024")
        assert row.score >= config.PROVENANCE_GOOD_SCORE

    def test_the_report_quotes_the_row_not_the_table(self, isolated_config):
        add_item("a_2024", parsed_text="known structural equations\fpage two")
        add_item("b_2024", parsed_text="measured hysteresis data\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.TABLE)

        quoted = [
            line
            for line in _citation_provenance_render.render_markdown(
                cp.build_report(path), "cmd"
            ).splitlines()
            if line.startswith("> ")
        ]
        assert quoted, "the report quotes the citing claim"
        assert not any("|" in line for line in quoted)

    def test_a_list_item_is_the_claim_not_the_whole_list(self, isolated_config):
        draft = (
            "The building blocks are:\n"
            "\n"
            "- data, from sensors on the asset [@a_2024]\n"
            "- models, fitted to that data [@b_2024]\n"
            "- algorithms that act on both\n"
        )
        found = {k: c for _, k, c in cp.claims(draft)}

        assert found["a_2024"] == "data, from sensors on the asset"
        assert "models" not in found["a_2024"]

    def test_a_wrapped_list_item_keeps_its_continuation_lines(self, isolated_config):
        draft = (
            "- data, gathered from sensors placed on the asset itself and\n"
            "  sampled continuously [@a_2024]\n"
            "- models, fitted to that data [@b_2024]\n"
        )
        found = {k: c for _, k, c in cp.claims(draft)}

        assert found["a_2024"].startswith("data, gathered from sensors")
        assert "sampled continuously" in found["a_2024"]
        assert "models" not in found["a_2024"]

    def test_numbered_list_items_split_the_same_way(self, isolated_config):
        draft = (
            "1. First, calibrate the model [@a_2024]\n"
            "2. Then validate it against measurements [@b_2024]\n"
        )
        found = {k: c for _, k, c in cp.claims(draft)}

        assert found["a_2024"] == "First, calibrate the model"
        assert found["b_2024"] == "Then validate it against measurements"

    def test_a_heading_is_not_part_of_the_sentence_below_it(self, isolated_config):
        draft = (
            "## Standards and interoperability [@a_2024]\n"
            "The prose beneath it, with no blank line between [@b_2024].\n"
        )
        found = {k: c for _, k, c in cp.claims(draft)}

        assert found["a_2024"] == "Standards and interoperability"
        assert found["b_2024"] == "The prose beneath it, with no blank line between."

    def test_an_escaped_pipe_stays_inside_its_cell(self, isolated_config):
        draft = "| Notation | a \\| b means either [@a_2024] |\n"
        ((_, _, claim),) = cp.claims(draft)
        assert claim == "Notation -- a \\| b means either"

    def test_prose_paragraphs_are_untouched_by_block_splitting(self, isolated_config):
        draft = (
            "Simulation has become a cornerstone of developing\n"
            "and validating these systems\n"
            "[@a_2024]. A second sentence follows it.\n"
        )
        ((_, _, claim),) = cp.claims(draft)
        assert (
            claim
            == "Simulation has become a cornerstone of developing and validating these systems."
        )


class TestLatexBlockShapedClaims:
    TABULAR = (
        "Approaches differ in how they compose twins.\n"
        "\n"
        "\\begin{tabular}{lll}\n"
        "\\toprule\n"
        "Approach & Composition mechanism & Limitation \\\\\n"
        "\\midrule\n"
        "Ontology-driven & Shared semantic model \\citep{a_2024} & Heavy modelling effort \\\\\n"
        "Service-oriented & Message contracts \\citep{b_2024} & Weak behavioural guarantees \\\\\n"
        "\\bottomrule\n"
        "\\end{tabular}\n"
    )

    def test_a_tabular_row_is_the_claim_not_the_whole_table(self, isolated_config):
        found = {k: c for _, k, c in cp.claims(self.TABULAR)}

        assert "Shared semantic model" in found["a_2024"]
        assert "Message contracts" not in found["a_2024"], "the next row leaked in"
        assert found["a_2024"] != found["b_2024"]

    def test_table_markup_is_not_scored_as_content(self, isolated_config):
        found = {k: c for _, k, c in cp.claims(self.TABULAR)}

        for noise in ("begin", "tabular", "lll", "toprule", "midrule", "&", "\\\\"):
            assert noise not in found["a_2024"], f"{noise!r} is markup, not a claim"
        assert (
            found["a_2024"] == "Ontology-driven -- Shared semantic model -- Heavy modelling effort"
        )

    def test_a_row_wrapped_across_lines_is_one_claim(self, isolated_config):
        draft = (
            "\\begin{tabular}{ll}\n"
            "Ontology-driven & Shared semantic model with an agreed\n"
            "vocabulary \\citep{a_2024} \\\\\n"
            "Service-oriented & Message contracts \\citep{b_2024} \\\\\n"
            "\\end{tabular}\n"
        )
        found = {k: c for _, k, c in cp.claims(draft)}

        assert (
            found["a_2024"] == "Ontology-driven -- Shared semantic model with an agreed vocabulary"
        )
        assert "Message contracts" not in found["a_2024"]

    def test_an_escaped_ampersand_stays_inside_its_cell(self, isolated_config):
        draft = "Research \\& development & funded separately \\citep{a_2024} \\\\\n"
        ((_, _, claim),) = cp.claims(draft)
        assert claim == "Research \\& development -- funded separately"

    def test_an_itemize_item_is_the_claim_not_the_whole_list(self, isolated_config):
        draft = (
            "\\begin{itemize}\n"
            "  \\item data, gathered from sensors on the asset \\citep{a_2024}\n"
            "  \\item models, fitted to that data \\citep{b_2024}\n"
            "\\end{itemize}\n"
        )
        found = {k: c for _, k, c in cp.claims(draft)}

        assert found["a_2024"] == "data, gathered from sensors on the asset"
        assert "models" not in found["a_2024"]

    def test_a_row_scores_on_its_own_words(self, isolated_config):
        add_item("a_2024", parsed_text="shared semantic model heavy modelling effort\fpage two")
        path = config.CONTENT_DIR / "chapter.tex"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.TABULAR)

        report = cp.build_report(path)
        row = next(f for f in report.findings if f.citekey == "a_2024")
        assert row.score >= config.PROVENANCE_GOOD_SCORE

    def test_an_item_opened_on_the_environment_line_drops_its_marker(self, isolated_config):
        draft = "\\begin{itemize} \\item data from sensors \\citep{a_2024}\n"
        ((_, _, claim),) = cp.claims(draft)
        assert claim == "data from sensors"

    def test_a_sectioning_command_is_not_part_of_the_paragraph_below(self, isolated_config):
        draft = (
            "\\section{Standards and interoperability}\n"
            "The prose beneath it, with no blank line between \\citep{a_2024}.\n"
        )
        ((_, _, claim),) = cp.claims(draft)
        assert claim == "The prose beneath it, with no blank line between."

    def test_prose_running_straight_into_a_tabular_does_not_leak_into_the_first_row(
        self, isolated_config
    ):
        draft = (
            "The model families are as follows:\n"
            "\\begin{tabular}{ll}\n"
            "Physics-based & known structural laws \\citep{a_2024} \\\\\n"
            "\\end{tabular}\n"
        )
        ((_, _, claim),) = cp.claims(draft)
        assert claim == "Physics-based -- known structural laws"

    def test_a_sectioning_command_after_prose_opens_its_own_block(self, isolated_config):
        draft = (
            "A lead-in with no blank line after it:\n"
            "\\section{Standards and interoperability \\citep{a_2024}}\n"
        )
        ((_, _, claim),) = cp.claims(draft)
        assert claim == "Standards and interoperability"
        assert "lead-in" not in claim
        assert "\\section" not in claim, "the command is markup, not part of the heading"

    def test_latex_prose_is_untouched_by_block_splitting(self, isolated_config):
        draft = (
            "Simulation has become a cornerstone of developing\n"
            "and validating these systems \\citep{a_2024}. A second\n"
            "sentence follows it.\n"
        )
        ((_, _, claim),) = cp.claims(draft)
        assert (
            claim
            == "Simulation has become a cornerstone of developing and validating these systems."
        )


class TestScoring:
    def test_overlap_survives_paraphrase(self, isolated_config):
        passage = cp.Passage(
            page=1,
            words=cp.distinctive(
                "The digital twin supports what-if analysis of environmental changes"
            ),
        )
        score, best = cp.score_claim(
            "What-if analysis of environmental change is supported by the twin", [passage]
        )
        assert score > 0.5
        assert best is passage

    def test_unrelated_claim_scores_low(self, isolated_config):
        passage = cp.Passage(page=1, words=cp.distinctive("ontology metamodel safety resilience"))
        score, _ = cp.score_claim("Bang-bang controllers need hysteresis bands", [passage])
        assert score == 0.0

    def test_no_passages_scores_zero(self, isolated_config):
        assert cp.score_claim("anything at all", []) == (0.0, None)

    def test_claim_with_only_stopwords_scores_zero(self, isolated_config):
        passage = cp.Passage(page=1, words={"anything"})
        assert cp.score_claim("it is the", [passage]) == (0.0, None)


class TestReport:
    def test_orders_worst_match_first(self, isolated_config):
        add_item("good_2024", parsed_text="hysteresis band relay switching\fpage two")
        add_item("poor_2024", parsed_text="entirely unrelated ontology material\fpage two")
        draft = (
            "The hysteresis band stops relay switching [@good_2024].\n"
            "\n"
            "The hysteresis band stops relay switching [@poor_2024].\n"
        )
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(draft)

        report = cp.build_report(path)

        assert [f.citekey for f in report.findings] == ["poor_2024", "good_2024"]
        assert report.findings[0].score < report.findings[1].score

    def test_markdown_states_it_is_not_a_gate(self, isolated_config):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n")

        text = _citation_provenance_render.render_markdown(cp.build_report(path), "cmd")

        assert "review aid, not a gate" in text
        assert "does not adjudicate" in text

    def test_markdown_quotes_only_when_reading_order_exists(self, isolated_config):
        add_item("quotable_2024", parsed_text="ignored\fignored")
        plant_sidecar(
            "quotable_2024",
            [{"text": "Hysteresis prevents relay chatter.", "label": "text", "page": 7}],
        )
        add_item("paged_2024", parsed_text="hysteresis relay chatter\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "Hysteresis prevents relay chatter [@quotable_2024].\n"
            "\n"
            "Hysteresis prevents relay chatter [@paged_2024].\n"
        )

        text = _citation_provenance_render.render_markdown(cp.build_report(path), "cmd")

        assert "> Hysteresis prevents relay chatter." in text
        assert "Best match is on **page 1**" in text
        assert "(see chitragupta/core/corpus/passages/)" in text
        assert Path(passages.__file__).as_posix().endswith("/core/corpus/passages/__init__.py")

    def test_unreadable_source_is_explained_not_reported_as_unsupported(
        self, isolated_config, ledger_con
    ):
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("A claim about something [@ghost_2024].\n")

        report = cp.build_report(path)
        text = _citation_provenance_render.render_markdown(report, "cmd")

        assert "ghost_2024" in report.unreadable
        assert "Sources that could not be read" in text
        assert "not because the claim is unsupported" in text

    def test_draft_without_citations_says_so(self, isolated_config, ledger_con):
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Prose with no citations at all.\n")
        assert "No citations found" in _citation_provenance_render.render_markdown(
            cp.build_report(path), "cmd"
        )


class TestWriteReportAndCli:
    def test_writes_markdown_into_the_review_dir(self, isolated_config):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n")

        written = cp.write_report(path, ["md"])

        assert written["md"] == config.REVIEW_DIR / "d.provenance.md"
        assert written["md"].exists()

    def test_missing_render_binary_warns_and_still_returns_md(
        self, isolated_config, monkeypatch, emitted
    ):
        from chitragupta.core.draft import render_output

        def raise_missing(*a, **k):
            raise render_output.MissingBinary("pandoc not found")

        monkeypatch.setattr(render_output, "render", raise_missing)
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n")

        written = cp.write_report(path, ["md", "pdf"])

        assert "md" in written
        assert "pdf" not in written
        assert "pandoc not found" in _noted(emitted)

    def test_an_escaping_render_target_warns_and_still_returns_md(
        self, isolated_config, monkeypatch, emitted
    ):
        from chitragupta.core.draft import render_output

        def raise_outside(*a, **k):
            raise render_output.OutsideContentDir("content/rendered resolves to /elsewhere")

        monkeypatch.setattr(render_output, "render", raise_outside)
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n")

        written = cp.write_report(path, ["md", "pdf"])

        assert "md" in written
        assert "pdf" not in written
        assert "resolves to /elsewhere" in _noted(emitted)

    def test_pandoc_failure_warns_and_still_returns_md(self, isolated_config, monkeypatch, emitted):
        import subprocess

        from chitragupta.core.draft import render_output

        def raise_called_process_error(*a, **k):
            raise subprocess.CalledProcessError(
                43,
                ["pandoc"],
                output="",
                stderr="! LaTeX Error: Unicode character not set up for use with LaTeX.\n",
            )

        monkeypatch.setattr(render_output, "render", raise_called_process_error)
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n")

        written = cp.write_report(path, ["md", "pdf"])

        assert "md" in written
        assert "pdf" not in written
        err = _noted(emitted)
        assert "pandoc failed" in err
        assert "LaTeX Error" in err

    def test_pandoc_failure_with_no_stderr_falls_back_to_the_exception(
        self,
        isolated_config,
        monkeypatch,
        emitted,
    ):
        import subprocess

        from chitragupta.core.draft import render_output

        def raise_called_process_error(*a, **k):
            raise subprocess.CalledProcessError(43, ["pandoc"])

        monkeypatch.setattr(render_output, "render", raise_called_process_error)
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n")

        written = cp.write_report(path, ["md", "pdf"])

        assert "md" in written
        assert "pdf" not in written
        assert "pandoc failed" in _noted(emitted)


class TestBands:
    @pytest.mark.parametrize(
        "score,expected",
        [
            (0.0, "no support found"),
            (0.19, "no support found"),
            (0.20, "weak"),
            (0.49, "weak"),
            (0.50, "supported"),
            (1.0, "supported"),
        ],
    )
    def test_band_boundaries(self, isolated_config, score, expected):
        assert _citation_provenance_render._band(score) == expected

    def test_thresholds_are_configurable(self, isolated_config, monkeypatch):
        monkeypatch.setattr(config, "PROVENANCE_WEAK_SCORE", 0.9)
        assert _citation_provenance_render._band(0.5) == "no support found"


class TestEdgeShapes:
    def test_draft_ending_without_a_trailing_blank_line(self, isolated_config):
        add_item("a_2024", parsed_text="hysteresis relay\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Intro paragraph.\n\nThe hysteresis relay matters [@a_2024].")

        ((_, _, claim),) = cp.claims(path.read_text())
        assert claim == "The hysteresis relay matters."

    def test_a_suffixed_sibling_does_not_match_the_bare_key(self, isolated_config):
        text = "First one [@smith2020a]. Second one [@smith2020]."
        assert cp.claims(text) == [
            (1, "smith2020a", "First one."),
            (1, "smith2020", "Second one."),
        ]

    def test_claim_with_no_matching_words_reports_no_passage(self, isolated_config):
        add_item("a_2024", parsed_text="ontology metamodel\fresilience safety")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Hysteresis prevents chatter [@a_2024].\n")

        text = _citation_provenance_render.render_markdown(cp.build_report(path), "cmd")
        assert "No passage in the source matched" in text

    def test_md_only_request_skips_the_render_import(self, isolated_config):
        add_item("a_2024", parsed_text="hysteresis\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Hysteresis matters [@a_2024].\n")
        assert set(cp.write_report(path, ["md"])) == {"md"}

    def test_renders_tex_when_the_renderer_succeeds(self, isolated_config, monkeypatch, tmp_path):
        from chitragupta.core.draft import render_output

        out = tmp_path / "r.tex"
        out.write_text("tex")
        monkeypatch.setattr(render_output, "render", lambda *a, **k: out)
        add_item("a_2024", parsed_text="hysteresis\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Hysteresis matters [@a_2024].\n")

        written = cp.write_report(path, ["md", "tex"])
        assert written["tex"].name == "r.tex"

    def test_blank_lines_between_paragraphs_close_each_span(self, isolated_config):
        spans = _blocks.paragraph_spans(["one", "", "two", "", "three"])
        assert spans == [(1, 1, "one"), (3, 3, "two"), (5, 5, "three")]

    def test_leading_blank_lines_are_not_a_paragraph(self, isolated_config):
        assert _blocks.paragraph_spans(["", "", "body"]) == [(3, 3, "body")]

    def test_trailing_blank_line_closes_the_last_span(self, isolated_config):
        assert _blocks.paragraph_spans(["body", ""]) == [(1, 1, "body")]

    def test_same_citekey_cited_twice_reads_the_source_once(self, isolated_config, monkeypatch):
        add_item("a_2024", parsed_text="hysteresis relay chatter\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "Hysteresis prevents chatter [@a_2024].\n\nThe relay depends on hysteresis [@a_2024].\n"
        )

        calls = []
        real = cp.source_passages
        monkeypatch.setattr(
            cp, "source_passages", lambda con, key: calls.append(key) or real(con, key)
        )

        report = cp.build_report(path)

        assert len(report.findings) == 2
        assert calls == ["a_2024"], "second citation must reuse the cached passages"


class TestReportPathMirrorsTheDraft:
    def test_two_drafts_sharing_a_filename_write_separate_reports(self, isolated_config):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        paths = {}
        for topic in ("topic-a", "topic-b"):
            draft = config.DRAFTS_DIR / topic / "survey.md"
            draft.parent.mkdir(parents=True, exist_ok=True)
            draft.write_text(f"The hysteresis band matters in {topic} [@a_2024].\n")
            paths[topic] = cp.write_report(draft, ["md"])["md"]

        assert paths["topic-a"] != paths["topic-b"], (
            "both topics wrote the same provenance report; one silently overwrote the other"
        )
        assert paths["topic-a"] == config.REVIEW_DIR / "topic-a" / "survey.provenance.md"
        assert paths["topic-b"] == config.REVIEW_DIR / "topic-b" / "survey.provenance.md"
        assert "topic-a" in paths["topic-a"].read_text()
        assert "topic-b" in paths["topic-b"].read_text()

    def test_a_flat_draft_keeps_the_path_it_always_had(self, isolated_config):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("The hysteresis band matters [@a_2024].\n")

        written = cp.write_report(draft, ["md"])

        assert written["md"] == config.REVIEW_DIR / "survey.provenance.md"

    def test_a_draft_outside_drafts_dir_has_no_path_to_mirror(self, isolated_config):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        draft = config.CONTENT_DIR / "loose.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("The hysteresis band matters [@a_2024].\n")

        written = cp.write_report(draft, ["md"])

        assert written["md"] == config.REVIEW_DIR / "loose.provenance.md"


class TestBuildProvenance:
    def _draft(self):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n", encoding="utf-8")
        return path

    def test_a_missing_draft_is_not_found(self, isolated_config):
        with pytest.raises(NotFound, match="No such draft"):
            cp.build_provenance(config.CONTENT_DIR / "nope.md")

    def test_a_draft_outside_content_is_refused(self, isolated_config, tmp_path):
        outside = tmp_path / "outside.md"
        outside.write_text("[@a_2024]\n", encoding="utf-8")
        with pytest.raises(OutsideProject, match="outside the content directory"):
            cp.build_provenance(outside)

    def test_it_files_both_and_returns_the_filed_json_then_what_was_written(self, isolated_config):
        path = self._draft()
        payload = cp.build_provenance(path, formats=["md"])
        filed = review.report_path(path, "provenance", "json")
        assert json.loads(filed.read_text(encoding="utf-8")) == {
            key: value for key, value in payload.items() if key != "written"
        }
        assert list(payload)[-2:] == ["written", "notes"]
        assert payload["written"] == {
            "md": str(review.report_path(path, "provenance")),
            "json": str(filed),
        }

    def test_the_command_records_json(self, isolated_config):
        payload = cp.build_provenance(self._draft(), formats=["md"])
        assert payload["command"].endswith(" --json")

    def test_the_report_and_its_payload_record_the_same_command(self, isolated_config):
        path = self._draft()
        payload = cp.build_provenance(path, formats=["md"])
        markdown = review.report_path(path, "provenance").read_text(encoding="utf-8")
        assert f"- Command: `{payload['command']}`" in markdown.splitlines()
        assert payload["command"].endswith(" --formats md --json")

    def test_the_report_is_filed_by_the_time_the_run_ends(self, isolated_config):
        path = self._draft()
        seen = []
        with events.sink(
            lambda e: seen.append((e["kind"], review.report_path(path, "provenance").exists()))
        ):
            cp.build_provenance(path, formats=["md"])
        assert seen == [(review.REPORT_READY, False)]
        assert review.report_path(path, "provenance").exists()


class TestRecheck:
    TEXT = (
        "The hysteresis band matters [@a_2024].\n"
        "\n"
        "Page two holds the rest [@a_2024].\n"
        "\n"
        "Nothing is parsed for this one [@b_2024].\n"
    )
    PASSAGES = [
        {"text": "The hysteresis band matters a lot.", "page": 1},
        {"text": "Page two holds the rest of it.", "page": 2},
    ]

    def _draft(self, text=TEXT):
        add_item("a_2024")
        plant_sidecar("a_2024", self.PASSAGES)
        add_item("b_2024")
        path = config.DRAFTS_DIR / "t" / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def _counted(self, monkeypatch):
        calls = []
        real = cp.score_claim

        def counting(claim, found):
            calls.append(claim)
            return real(claim, found)

        monkeypatch.setattr(cp, "score_claim", counting)
        return calls

    def _filed(self, path):
        return json.loads(review.report_path(path, "provenance", "json").read_text("utf-8"))

    def test_recheck_without_report_runs_all(self, isolated_config, monkeypatch):
        path = self._draft()
        calls = self._counted(monkeypatch)
        report = cp.recheck(path)
        assert len(calls) == 3
        assert len(report.findings) == 3

    def test_recheck_reuses_unchanged_findings(self, isolated_config, monkeypatch):
        path = self._draft()
        cp.recheck(path)
        path.write_text(
            self.TEXT.replace("holds the rest", "holds everything else"), encoding="utf-8"
        )
        calls = self._counted(monkeypatch)
        cp.recheck(path)
        assert sorted(calls) == [
            "Nothing is parsed for this one.",
            "Page two holds everything else.",
        ]

    def test_a_noted_finding_is_rescored_and_its_note_does_not_spread(
        self, isolated_config, monkeypatch
    ):
        path = self._draft()
        cp.recheck(path)
        assert "b_2024" in self._filed(path)["unreadable"]
        plant_sidecar("b_2024", [{"text": "Nothing is parsed here, they said.", "page": 1}])
        report = cp.recheck(path)
        assert report.unreadable == {}
        assert {f.citekey: f.note for f in report.findings} == {"a_2024": None, "b_2024": None}

    def test_a_finding_whose_passage_left_the_paper_is_rescored(self, isolated_config, monkeypatch):
        path = self._draft()
        cp.recheck(path)
        plant_sidecar("a_2024", [self.PASSAGES[1], {"text": "Bands matter.", "page": 1}])
        calls = self._counted(monkeypatch)
        cp.recheck(path)
        assert sorted(calls) == ["Nothing is parsed for this one.", "The hysteresis band matters."]

    def test_a_malformed_filed_finding_is_rescored(self, isolated_config, monkeypatch):
        path = self._draft()
        claim = "The hysteresis band matters."
        malformed = [
            "not a finding",
            {"citekey": "a_2024"},
            {"id": _citation_provenance_render.finding_id("a_2024", claim), "note": None},
            {
                "id": _citation_provenance_render.finding_id("a_2024", "Page two holds the rest."),
                "note": None,
                "score": "high",
                "passage": {"page": 2, "text": self.PASSAGES[1]["text"]},
            },
        ]
        review.write_json(path, "provenance", {"findings": malformed})
        calls = self._counted(monkeypatch)
        cp.recheck(path)
        assert len(calls) == 3

    def test_a_filed_row_whose_id_is_not_a_string_is_skipped(self, isolated_config, monkeypatch):
        path = self._draft()
        cp.recheck(path)
        filed = self._filed(path)
        intact = [row["claim"] for row in filed["findings"]]
        filed["findings"].insert(0, {"id": ["a_2024"]})
        review.write_json(path, "provenance", filed)
        calls = self._counted(monkeypatch)
        cp.recheck(path)
        assert calls == ["Nothing is parsed for this one."]
        assert [row["claim"] for row in self._filed(path)["findings"]] == intact

    def test_recheck_files_report(self, isolated_config):
        path = self._draft()
        cp.recheck(path)
        filed = self._filed(path)
        assert filed["verb"] == "review provenance"
        assert filed["command"].endswith(" --formats md --json")
        assert filed["notes"] == []
        markdown = review.report_path(path, "provenance").read_text(encoding="utf-8")
        assert f"- Command: `{filed['command']}`" in markdown.splitlines()

    @pytest.mark.parametrize("corpus_changed", [False, True])
    def test_recheck_result_equals_full_run(self, isolated_config, corpus_changed):
        path = self._draft()
        cp.build_provenance(path, formats=["md"])
        if corpus_changed:
            plant_sidecar("a_2024", [{"text": "The band of hysteresis.", "page": 4}])
            plant_sidecar("b_2024", [{"text": "Nothing parsed, this one.", "page": 1}])
        path.write_text("Intro line.\n\n" + self.TEXT.replace("holds the", "keeps the"), "utf-8")
        cp.recheck(path)
        rechecked = self._filed(path)
        cp.build_provenance(path, formats=["md"])
        full = self._filed(path)
        assert rechecked["findings"] == full["findings"]
        assert rechecked["unreadable"] == full["unreadable"]

    def test_a_render_filed_earlier_is_filed_again(self, isolated_config, monkeypatch):
        path = self._draft()
        tex = review.report_path(path, "provenance", "tex")
        tex.parent.mkdir(parents=True, exist_ok=True)
        review.report_path(path, "provenance").write_text("earlier", encoding="utf-8")
        tex.write_text("stale", encoding="utf-8")
        asked = []

        def rendered(draft, aid, body, formats):
            asked.append(list(formats))
            review.report_path(draft, aid).write_text(body, encoding="utf-8")
            tex.write_text("fresh", encoding="utf-8")
            return {"md": review.report_path(draft, aid), "tex": tex}

        monkeypatch.setattr(review, "write", rendered)
        cp.recheck(path)
        assert asked == [["md", "tex"]]
        assert tex.read_text(encoding="utf-8") == "fresh"
        assert self._filed(path)["command"].endswith(" --formats md,tex --json")

    def test_a_render_that_cannot_be_filed_again_is_left_out_and_noted(
        self, isolated_config, monkeypatch
    ):
        path = self._draft()
        pdf = review.report_path(path, "provenance", "pdf")
        pdf.parent.mkdir(parents=True, exist_ok=True)
        review.report_path(path, "provenance").write_text("earlier", encoding="utf-8")
        pdf.write_bytes(b"%PDF stale")

        def unavailable(*_args, **_kwargs):
            raise MissingBinary("lualatex is not installed")

        monkeypatch.setattr(render_output, "render", unavailable)
        cp.recheck(path)
        assert pdf.read_bytes() == b"%PDF stale"
        assert review.filed_formats(path, "provenance") == ["md"]
        [note] = self._filed(path)["notes"]
        assert "skipped pdf -- lualatex is not installed" in note

    def test_only_notes_are_filed_and_every_event_still_reaches_the_caller(
        self, isolated_config, monkeypatch, emitted
    ):
        path = self._draft()

        def noisy(draft_path, formats, report=None):
            events.emit(events.Notice(kind="notice", channel="report", text="shown"))
            events.emit(events.Notice(kind="notice", channel="note", text="kept"))
            return {}

        monkeypatch.setattr(cp, "write_report", noisy)
        cp.recheck(path)
        assert [event["text"] for event in emitted] == ["shown", "kept"]
        assert self._filed(path)["notes"] == ["kept"]

    def test_the_recheck_flag_rescores_only_changed_sentences_and_files_what_was_filed(
        self, isolated_config, monkeypatch
    ):
        path = self._draft()
        cp.build_provenance(path, formats=["md"])
        path.write_text(self.TEXT.replace("holds the rest", "holds everything else"), "utf-8")
        calls = self._counted(monkeypatch)
        payload = cp.build_provenance(path, formats=["md", "tex", "pdf"], recheck=True)
        assert sorted(calls) == [
            "Nothing is parsed for this one.",
            "Page two holds everything else.",
        ]
        assert set(payload["written"]) == {"md", "json"}
        assert payload["command"].endswith(" --recheck --json")
        assert self._filed(path)["command"].endswith(" --formats md --json")
        assert "Page two holds everything else." in {
            f["claim"] for f in self._filed(path)["findings"]
        }

    def test_the_recheck_flag_files_nothing_under_the_read_scope(self, isolated_config):
        path = self._draft()
        with scope.override(scope.READ):
            payload = cp.build_provenance(path, recheck=True)
        assert payload["written"] == {}
        assert not review.report_path(path, "provenance", "json").exists()
