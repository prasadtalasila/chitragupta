import json
from pathlib import Path

import pytest

from chitragupta.core import config, envelope
from chitragupta.core.draft import dossier
from chitragupta.core import review
from chitragupta.core import events
from chitragupta.core.refusals import NotFound, OutsideProject
from chitragupta.core.review import _blocks, _claims, _uncited_render, _units, uncited_prose
from chitragupta.core.review.agenda import _identity, _items_findings, _sources
from tests.core.review.test_review_units import a_draft, draft_at


def report_for(draft: Path, genre: str | None = None) -> uncited_prose.Report:
    return uncited_prose.build_report(draft, *uncited_prose.resolve(draft, genre))


def found_text(draft: Path, genre: str | None = None) -> list[str]:
    return [f["sentence"] for f in uncited_prose.findings(report_for(draft, genre))]


class TestEachSentenceCarriesItsOwnLine:
    def test_a_five_sentence_block_reports_five_distinct_lines(self):
        text = "Alpha is true.\nBeta is true.\nGamma is true.\nDelta is true.\nEpsilon is true.\n"
        lines = [s.line for s in _claims.claim_sentences(text)]
        assert lines == [1, 2, 3, 4, 5]

    def test_a_wrapped_list_item_falls_back_to_the_blocks_first_line(self):
        text = "- Alpha claims one thing. Beta claims\n  another thing entirely.\n"
        lines = [s.line for s in _claims.claim_sentences(text)]
        assert lines == [1, 1]

    def test_a_table_row_or_tex_heading_first_line_is_never_plain(self):
        assert _blocks._is_plain_paragraph(["| a | b |", "| c | d |"]) is False
        assert _blocks._is_plain_paragraph(["\\section{Title}", "more"]) is False

    def test_a_plain_multiline_paragraph_still_maps_precisely(self):
        assert _blocks.line_of_offset(3, ["Alpha.", "Beta."], 0) == 3
        assert _blocks.line_of_offset(3, ["Alpha.", "Beta."], 7) == 4


class TestRegistration:
    def test_it_files_its_report_beside_the_others(self, isolated_config):
        draft = config.DRAFTS_DIR / "dt" / "survey.md"
        assert review.report_path(draft, "uncited") == (
            config.REVIEW_DIR / "dt" / "survey.uncited.md"
        )


class TestWhatIsAndIsNotAFinding:
    def test_a_cited_sentence_is_not_reported(self, isolated_config):
        draft = a_draft("Twins close the loop [@Kritzinger2018].\n")
        assert found_text(draft) == []

    def test_an_uncited_claim_is_reported(self, isolated_config):
        draft = a_draft("Most systems sold as digital twins are dashboards.\n")
        assert found_text(draft) == ["Most systems sold as digital twins are dashboards."]

    def test_only_the_uncited_sentence_of_a_citing_paragraph_is_reported(self, isolated_config):
        draft = a_draft(
            "The pump runs at 3 a.m. until the pot overflows.\n"
            "Coupling is what separates a twin from a shadow [@Kritzinger2018].\n"
        )
        assert found_text(draft) == ["The pump runs at 3 a.m. until the pot overflows."]

    def test_a_latex_citation_counts_as_a_citation(self, isolated_config):
        draft = a_draft("Twins close the loop \\citep{Kritzinger2018}.\n", name="thesis.tex")
        assert found_text(draft) == []

    def test_latex_quotes_around_a_citation_leave_the_sentence_cited(self, isolated_config):
        sentence = (
            "The ``twin model'' idea \\citep{sample_dt_overview_2024} is a ``mirror'' of the plant."
        )
        draft = a_draft(f"{sentence}\nA bare claim.\n", name="thesis.tex")
        assert found_text(draft) == ["A bare claim."]
        assert [s.text for s in report_for(draft).sentences][0] == sentence

    def test_claim_sentences_reads_markdown_unless_told_otherwise(self):
        text = "A ``term'' \\citep{sample_dt_overview_2024} and ``more''.\n"
        assert [s.cites for s in _claims.claim_sentences(text)] == [False]
        assert [s.cites for s in _claims.claim_sentences(text, latex=True)] == [True]


class TestBlockCites:
    def test_it_is_false_when_nothing_in_the_block_cites(self, isolated_config):
        draft = a_draft("Apply that to the pot.\n")
        assert uncited_prose.findings(report_for(draft))[0]["block_cites"] is False

    def test_it_is_true_when_a_sibling_sentence_cites(self, isolated_config):
        draft = a_draft("Three failure modes recur.\nClocks are the first [@Frasheri2022].\n")
        assert uncited_prose.findings(report_for(draft))[0]["block_cites"] is True

    def test_a_citation_split_across_a_line_break_still_cites(self):
        sentences = _claims.claim_sentences("Clocks drift \\citep\n{Frasheri2022}.\n")
        assert [(s.cites, s.block_cites) for s in sentences] == [(True, True)]

    def test_the_counts_separate_the_two(self, isolated_config):
        draft = a_draft("A bare claim.\n\nA framed claim.\nIts evidence [@Frasheri2022].\n")
        report = report_for(draft)
        assert (len(report.uncited), len(report.bare)) == (2, 1)


class TestTheExclusions:
    def test_the_reference_list_is_excluded(self, isolated_config):
        draft = a_draft(
            "A bare claim.\n\n"
            "## 7. References\n\n"
            '[1] W. Kritzinger et al., "Digital Twin in manufacturing," 2018.\n'
        )
        assert found_text(draft) == ["A bare claim."]

    @pytest.mark.parametrize("underline", ["==========", "---"])
    def test_a_setext_reference_list_is_excluded(self, isolated_config, underline):
        draft = a_draft(f"A bare claim.\n\nReferences\n{underline}\n\n[1] A paper, 2018.\n")
        assert found_text(draft) == ["A bare claim."]

    def test_a_setext_heading_in_a_latex_draft_is_not_read_as_markdown(self, isolated_config):
        draft = a_draft("A bare claim.\n\nReferences\n---\n\nAnother claim.\n", name="t.tex")
        assert "Another claim." in found_text(draft)

    def test_a_numbered_references_heading_still_matches(self, isolated_config):
        draft = a_draft("## 7. References\n\n[1] A paper.\n")
        assert found_text(draft) == []

    def test_a_latex_bibliography_heading_is_excluded(self, isolated_config):
        draft = a_draft("\\section*{Bibliography}\n\nA paper.\n", name="thesis.tex")
        assert found_text(draft) == []

    def test_a_latex_works_cited_heading_is_excluded(self, isolated_config):
        draft = a_draft("\\section*{Works Cited}\n\nA paper.\n", name="thesis.tex")
        assert found_text(draft) == []

    def test_headings_are_excluded(self, isolated_config):
        draft = a_draft("# Digital twins\n\n## 1. The connection is the twin\n")
        assert found_text(draft) == []

    def test_a_latex_heading_is_excluded(self, isolated_config):
        draft = a_draft("\\section{Architecture}\n", name="thesis.tex")
        assert found_text(draft) == []

    def test_a_latex_label_line_is_not_a_claim(self, isolated_config):
        draft = a_draft("\\label{sec:one}\n", name="thesis.tex")
        assert found_text(draft) == []

    def test_a_label_directly_before_prose_leaves_the_prose_a_claim(self, isolated_config):
        draft = a_draft("\\label{sec:one}\nA bare claim.\n\\label{sec:two}\n", name="thesis.tex")
        assert found_text(draft) == ["A bare claim."]

    def test_a_label_with_other_text_on_its_line_is_not_peeled(self):
        sentences = _claims.claim_sentences("A claim \\label{x} here.\n")
        assert [s.text for s in sentences] == ["A claim \\label{x} here."]

    def test_captions_are_excluded(self, isolated_config):
        draft = a_draft(
            "![A potted plant and its twin](figures/pot.png)\n\n"
            "Figure 1. The loop closes at the pump.\n\n"
            "Table 2: Where to start.\n"
        )
        assert found_text(draft) == []

    def test_a_latex_caption_is_excluded(self, isolated_config):
        draft = a_draft("\\caption{The loop closes at the pump.}\n", name="thesis.tex")
        assert found_text(draft) == []

    def test_a_pandoc_table_caption_is_excluded(self, isolated_config):
        draft = a_draft(
            "| Starting point | Core idea |\n"
            "|---|---|\n"
            "| Pattern catalog | Patterns to instantiate |\n\n"
            ": Where to start when building a first twin.\n"
            "<!-- table: start-here -->\n"
        )
        assert found_text(draft) == ["Pattern catalog -- Patterns to instantiate"]

    def test_an_inline_table_reference_does_not_reach_the_report(self, isolated_config):
        draft = a_draft("The platforms in <!-- tableref: start-here --> differ.\n")
        assert found_text(draft) == ["The platforms in Table differ."]

    def test_a_table_header_row_is_excluded_and_the_body_rows_are_not(self, isolated_config):
        draft = a_draft(
            "| Starting point | Core idea |\n"
            "|---|---|\n"
            "| Pattern catalog | Patterns to instantiate |\n"
        )
        assert found_text(draft) == ["Pattern catalog -- Patterns to instantiate"]

    def test_a_latex_table_header_row_is_excluded_and_the_body_rows_are_not(self, isolated_config):
        draft = a_draft(
            "\\begin{tabular}{lll}\n"
            "\\toprule\n"
            "Approach & Core idea & Limitation \\\\\n"
            "\\midrule\n"
            "Patterns & Instantiate them & Structure only \\\\\n"
            "\\bottomrule\n"
            "\\end{tabular}\n",
            name="thesis.tex",
        )
        assert found_text(draft) == ["Patterns -- Instantiate them -- Structure only"]

    def test_an_hline_ruled_header_row_is_a_known_gap(self, isolated_config):
        draft = a_draft(
            "\\begin{tabular}{ll}\n"
            "\\hline\n"
            "Approach & Core idea \\\\\n"
            "\\hline\n"
            "Patterns & Instantiate them \\\\\n"
            "\\end{tabular}\n",
            name="thesis.tex",
        )
        assert "Approach -- Core idea" in found_text(draft)

    def test_a_comment_only_block_is_excluded(self, isolated_config):
        draft = a_draft(
            "<!-- single-source: Foo2019 is the only paper covering X -->\n\n% A LaTeX comment.\n"
        )
        assert found_text(draft) == []

    @pytest.mark.parametrize(
        "marker",
        [
            "<!-- single-source: only paper on X -->",
            "<!-- own: framing -->",
            "% single-source: only paper on X",
        ],
    )
    def test_a_marker_touching_a_paragraph_does_not_hide_it(self, isolated_config, marker):
        above = a_draft(f"{marker}\nOne reading path.\n")
        below = a_draft(f"One reading path.\n{marker}\n", name="below.md")
        assert found_text(above) == ["One reading path."]
        assert found_text(below) == ["One reading path."]

    def test_a_figure_caption_is_excluded(self, isolated_config):
        draft = a_draft("<!-- figure: figures/fig1 -->\nOne reading path.\n")
        assert found_text(draft) == []

    def test_an_inline_figure_reference_does_not_reach_the_report(self, isolated_config):
        draft = a_draft("The flow in <!-- figureref: fig1 --> differs.\n")
        assert found_text(draft) == ["The flow in Figure differs."]

    def test_an_equation_caption_label_is_excluded(self, isolated_config):
        draft = a_draft("Equation 1: E = mc^2\n")
        assert found_text(draft) == []

    def test_an_inline_equation_reference_does_not_reach_the_report(self, isolated_config):
        draft = a_draft("Substituting <!-- equationref: energy --> gives the result.\n")
        assert found_text(draft) == ["Substituting Equation gives the result."]

    def test_fenced_code_is_excluded(self, isolated_config):
        draft = a_draft("```\nprint('the pot is dry')\n```\n")
        assert found_text(draft) == []

    def test_list_scaffolding_flattens_to_nothing_and_is_skipped(self, isolated_config):
        draft = a_draft("\\begin{itemize}\n\\item\n\\end{itemize}\n", name="thesis.tex")
        assert found_text(draft) == []

    def test_a_blockquote_is_reported_without_its_markers(self, isolated_config):
        draft = a_draft("> Method adapted from\n> hadufer/claude-storm (MIT).\n")
        assert found_text(draft) == ["Method adapted from hadufer/claude-storm (MIT)."]

    def test_a_list_item_with_prose_is_still_reported(self, isolated_config):
        draft = a_draft("- Most twins never close the loop.\n")
        assert found_text(draft) == ["Most twins never close the loop."]


class TestTheGenreDecidesWhetherUncitedProseIsAFinding:
    @pytest.mark.parametrize("genre", ["survey", "thesis-chapter", "deep-research"])
    def test_uncited_prose_is_exceptional_in_a_citing_genre(self, isolated_config, genre):
        draft = a_draft("A bare claim.\n", genre=genre)
        assert found_text(draft) == ["A bare claim."]

    @pytest.mark.parametrize("genre", ["textbook-chapter", "tutorial"])
    def test_uncited_prose_is_ordinary_in_an_original_prose_genre(self, isolated_config, genre):
        draft = a_draft("A bare claim.\n", genre=genre)
        assert found_text(draft) == []

    def test_the_counts_are_reported_whatever_the_genre(self, isolated_config):
        draft = a_draft("A bare claim.\n", genre="tutorial")
        assert len(report_for(draft).uncited) == 1

    def test_an_unrecorded_genre_gets_the_strict_reading(self, isolated_config):
        draft = draft_at()
        draft.write_text("A bare claim.\n", encoding="utf-8")
        assert found_text(draft) == ["A bare claim."]
        assert report_for(draft).genre_source == "nothing"

    def test_a_genre_scope_md_does_not_recognise_gets_the_strict_reading(self, isolated_config):
        draft = a_draft("A bare claim.\n", genre="monograph")
        report = report_for(draft)
        assert (report.genre, report.standing) == ("monograph", "exceptional")

    def test_the_genre_override_wins(self, isolated_config):
        draft = a_draft("A bare claim.\n", genre="survey")
        report = report_for(draft, "tutorial")
        assert (report.standing, report.genre_source) == ("ordinary", "--genre")

    def test_every_genre_has_a_standing(self):
        assert set(_units.UNCITED_PROSE) == set(dossier.GENRES)

    def test_every_standing_is_one_of_the_two(self):
        assert set(_units.UNCITED_PROSE.values()) <= set(_units.STANDINGS)

    def test_the_report_has_a_sentence_for_every_standing(self):
        assert set(_uncited_render._STANDING) == set(_units.STANDINGS)


class TestFindingIdentity:
    def test_it_is_stable_across_runs(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        assert found_ids(draft) == found_ids(draft)

    def test_it_survives_an_unrelated_edit(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        before = found_ids(draft)
        draft.write_text("Something else entirely [@A].\n\nA bare claim.\n", encoding="utf-8")
        assert found_ids(draft) == before

    def test_it_survives_a_citation_arriving_elsewhere_in_the_block(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        before = found_ids(draft)
        draft.write_text("A bare claim.\nIts neighbour [@A].\n", encoding="utf-8")
        assert found_ids(draft) == before
        assert uncited_prose.findings(report_for(draft))[0]["block_cites"] is True

    def test_citing_the_sentence_itself_removes_the_finding(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        assert found_ids(draft)
        draft.write_text("A bare claim [@A].\n", encoding="utf-8")
        assert found_ids(draft) == []


def found_ids(draft: Path) -> list[str]:
    return [f["id"] for f in uncited_prose.findings(report_for(draft))]


class TestTheReportIsAnArtefactThatDiffs:
    def test_two_runs_are_byte_identical(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        report = report_for(draft)
        found = uncited_prose.findings(report)
        assert _uncited_render.render_markdown(
            report, "cmd", found
        ) == _uncited_render.render_markdown(report, "cmd", found)

    def test_the_markdown_carries_no_date(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        report = report_for(draft)
        body = _uncited_render.render_markdown(report, "cmd", [])
        assert "2026" not in body

    def test_the_report_opens_with_the_not_a_verdict_banner(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        body = _uncited_render.render_markdown(report_for(draft), "cmd", [])
        assert review.BANNER in body

    def test_it_says_which_genre_and_standing_it_measured_under(self, isolated_config):
        draft = a_draft("A bare claim.\n", genre="tutorial")
        body = _uncited_render.render_markdown(report_for(draft), "cmd", [])
        assert "tutorial" in body
        assert "ordinary" in body

    def test_it_says_the_genre_was_not_recorded_when_it_was_not(self, isolated_config):
        draft = draft_at()
        draft.write_text("A bare claim.\n", encoding="utf-8")
        body = _uncited_render.render_markdown(report_for(draft), "cmd", [])
        assert "not recorded" in body

    def test_the_findings_are_listed_bare_blocks_first(self, isolated_config):
        draft = a_draft("A framed claim.\nIts evidence [@A].\n\nA bare claim.\n")
        assert found_text(draft) == ["A bare claim.", "A framed claim."]


class TestClaimBlocks:
    def test_yields_the_blocks_claim_sentences_is_built_from(self):
        text = (
            "# Title\n\nFirst para one. First para two.\n\n"
            "## Second\n\nSecond para [@smith_example_2024].\n\n"
            "## References\n\n[1] S. Smith, 2024.\n"
        )
        blocks = _claims.claim_blocks(text)
        assert [(line, prose) for line, _, prose in blocks] == [
            (3, "First para one. First para two."),
            (7, "Second para [@smith_example_2024]."),
        ]
        assert blocks[0][1] == ["First para one. First para two."]
        assert [s.text for s in _claims.claim_sentences(text)] == [
            "First para one.",
            "First para two.",
            "Second para [@smith_example_2024].",
        ]


class TestBuildUncited:
    def test_a_missing_draft_is_not_found(self, isolated_config):
        with pytest.raises(NotFound, match="No such draft"):
            uncited_prose.build_uncited(config.DRAFTS_DIR / "nope.md")

    def test_a_draft_outside_the_content_directory_is_refused(self, isolated_config, tmp_path):
        outside = tmp_path / "elsewhere.md"
        outside.write_text("A bare claim.\n", encoding="utf-8")
        with pytest.raises(OutsideProject):
            uncited_prose.build_uncited(outside)

    def test_the_payload_is_the_report_then_what_was_written(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        payload = uncited_prose.build_uncited(draft, genre="survey")
        command = uncited_prose.INVOCATION.command({"draft": draft, "genre": "survey"})
        expected = uncited_prose.uncited_payload(report_for(draft, "survey"), command)
        placed = review.placed(envelope.envelope("review uncited", command), expected)
        assert payload == {**placed, "written": {}, "notes": []}
        assert list(payload)[-2:] == ["written", "notes"]
        assert not review.report_path(draft, "uncited").exists()

    def test_write_files_the_report_and_its_json(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        payload = uncited_prose.build_uncited(draft, formats=["md"], write=True)
        filed = review.report_path(draft, "uncited", "json")
        assert payload["written"] == {
            "md": str(review.report_path(draft, "uncited")),
            "json": str(filed),
        }
        assert json.loads(filed.read_text(encoding="utf-8"))["command"].endswith(
            "--write --formats md --json"
        )

    def test_the_report_is_shown_before_it_is_filed(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        seen = []
        with events.sink(
            lambda e: seen.append((e["kind"], review.report_path(draft, "uncited").exists()))
        ):
            uncited_prose.build_uncited(draft, formats=["md"], write=True)
        assert seen == [(review.REPORT_READY, False)]


SAMPLE_DRAFTS = (
    Path(__file__).resolve().parents[3] / "docs/examples/sample-project/content/drafts/dt-overview"
)


def payload_for(draft: Path, genre: str | None = None) -> dict:
    return dict(uncited_prose.uncited_payload(report_for(draft, genre), "review uncited"))


class TestFindingsCarryTheAgendasIdentity:
    @pytest.mark.parametrize(
        ("name", "genre"),
        [
            ("survey.md", "survey"),
            ("staleness-chapter.md", "survey"),
            ("trust-chapter.tex", "survey"),
        ],
    )
    def test_finding_ids_equal_agenda_item_ids(self, name, genre):
        draft = SAMPLE_DRAFTS / name
        payload = payload_for(draft, genre)
        source = _sources.AidSource(available=True, data=payload)
        sections = dossier.sections(draft.read_text(encoding="utf-8"))
        items = _items_findings.uncited_claim_items(source, sections)
        assert payload["findings"]
        assert [f["id"] for f in payload["findings"]] == [i.id for i in items]

    def test_sentence_before_first_heading_has_no_section(self, tmp_path):
        draft = tmp_path / "d.md"
        draft.write_text("Twins drift without any resync at all.\n\n## One\n\nBody text here.\n")
        found = uncited_prose.findings(report_for(draft, "survey"))[0]
        assert found["section"] is None
        assert found["id"] == _identity.item_id(
            "uncited", "uncited-claim", None, None, found["sentence"]
        )

    def test_section_rename_changes_id(self, tmp_path):
        ids = []
        for heading in ("## One", "## Two"):
            draft = tmp_path / "d.md"
            draft.write_text(f"{heading}\n\nTwins drift without any resync at all.\n")
            ids.append(uncited_prose.findings(report_for(draft, "survey"))[0]["id"])
        assert ids[0] != ids[1]


def lines_of(name: str) -> list[str]:
    return (SAMPLE_DRAFTS / name).read_text(encoding="utf-8").splitlines()


class TestSentenceSpan:
    def sentences_of(self, name: str) -> list[_claims.Sentence]:
        return _claims.claim_sentences((SAMPLE_DRAFTS / name).read_text(encoding="utf-8"))

    def test_exact_in_plain_paragraph(self):
        found = next(
            s for s in self.sentences_of("survey.md") if s.text.startswith("A twin is only as")
        )
        assert found.span == {"from_line": 22, "from_col": 0, "to_line": 22, "to_col": 58}

    def test_multi_line(self):
        lines = lines_of("survey.md")
        found = next(s for s in self.sentences_of("survey.md") if s.text.startswith("This survey"))
        assert (found.span["from_line"], found.span["to_line"]) == (16, 18)
        assert found.span["to_col"] == len(lines[17].rstrip())

    def test_inline_code_keeps_the_exact_span(self):
        found = _claims.claim_sentences("Twins use `code` to drift. Second line.\n")
        assert found[0].span == {"from_line": 1, "from_col": 0, "to_line": 1, "to_col": 26}
        assert found[1].span["from_col"] == 27

    def test_non_plain_block_gets_the_whole_block(self):
        found = _claims.claim_sentences("- Alpha one. Beta two.\n")
        assert [s.span for s in found] == [
            {"from_line": 1, "from_col": 0, "to_line": 1, "to_col": 22}
        ] * 2

    def test_duplicate_in_paragraph_has_its_own_span(self):
        found = _claims.claim_sentences("Twins drift.\nTwins drift.\n")
        assert [(s.span["from_line"], s.span["to_line"]) for s in found] == [(1, 1), (2, 2)]

    def test_latex_finding_has_a_span_inside_its_block(self):
        draft = SAMPLE_DRAFTS / "trust-chapter.tex"
        lines = draft.read_text(encoding="utf-8").splitlines()
        blocks = _blocks.spans(lines)
        found = payload_for(draft, "survey")["findings"]
        assert found
        for f in found:
            first, last, _ = next(b for b in blocks if b[0] <= f["line"] <= b[1])
            assert f["span"]["from_line"] == f["line"]
            assert first <= f["span"]["from_line"] <= f["span"]["to_line"] <= last

    @pytest.mark.parametrize(
        ("text", "index", "expected"),
        [
            ("Alpha <!-- tableref: t --> beta gamma. Delta here.\n", 1, "Delta here."),
            ("Alpha one. Beta <!-- figureref: f --> two here.\n", 0, "Alpha one."),
            (
                "Alpha <!-- equationref: e --> beta gamma. Delta.\n",
                0,
                "Alpha <!-- equationref: e --> beta gamma.",
            ),
            ("A <!-- tableref: a --> <!-- figureref: b --> go. Next one.\n", 1, "Next one."),
        ],
    )
    def test_columns_map_exactly_through_a_marker(self, text, index, expected):
        span = _claims.claim_sentences(text)[index].span
        assert text.splitlines()[0][span["from_col"] : span["to_col"]] == expected

    def test_a_comment_line_inside_a_paragraph_is_not_remapped(self):
        text = "First line here.\n<!-- tableref: t --> Second here. Third one.\n"
        last = _claims.claim_sentences(text)[-1].span
        assert text.splitlines()[last["from_line"] - 1][last["from_col"] :].startswith("Third")

    def test_offsets_inside_a_marker_map_to_its_edges(self):
        line = "Alpha <!-- tableref: t --> beta."
        assert _claims._raw_column(line, 8, False) == 5
        assert _claims._raw_column(line, 8, True) == 27

    def test_sentences_are_otherwise_unchanged(self):
        pinned = json.loads((Path(__file__).parent / "claim_sentences_pinned.json").read_text())
        for name, rows in pinned.items():
            got = [[s.line, s.text, s.cites, s.block_cites] for s in self.sentences_of(name)]
            assert got == rows
