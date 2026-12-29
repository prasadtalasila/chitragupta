import pytest

from chitragupta.core.corpus import ledger
from chitragupta.core.draft import style_bare_citekeys, style_check
from tests.conftest import add_citable, make_reference
from tests.kits.draft import draft_with
from tests.skeleton_kit import set_line, skeleton

RULE = "chitragupta.BareCitekey"


@pytest.fixture
def corpus(ledger_con):
    for key in ("gil_survey_2024", "obaidat_hubcap_2022", "doe_2024", "doe_2024-1", "smith"):
        add_citable(ledger_con, key)
    ledger.upsert_reference(ledger_con, make_reference(citekey="web_page_2024"))
    return ledger_con


def found(draft):
    return [(f["line"], f["match"], f["repair"]) for f in style_bare_citekeys.findings(draft)]


class TestTheIssuesDraft:
    def test_a_dropped_at_and_a_code_span_are_both_reported(self, corpus, tmp_path):
        draft = draft_with(
            "# Bare key scratch\n\n"
            "The open-source frameworks gil_survey_2024 evaluates are listed in "
            "Table 1 [@gil_survey_2024].\n\n"
            "The corpus holds a duplicate, `obaidat_hubcap_2022`.\n",
            tmp_path,
        )
        assert found(draft) == [
            (3, "gil_survey_2024", "edit"),
            (5, "obaidat_hubcap_2022", "review"),
        ]

    def test_the_prose_repair_names_the_ieee_citation_to_write(self, corpus, tmp_path):
        draft = draft_with("Frameworks gil_survey_2024 evaluates.\n", tmp_path)
        (finding,) = style_bare_citekeys.findings(draft)
        assert finding["rule"] == RULE
        assert "[@gil_survey_2024]" in finding["message"]

    def test_the_code_span_message_points_at_revisions_md(self, corpus, tmp_path):
        draft = draft_with("A duplicate, `obaidat_hubcap_2022`.\n", tmp_path)
        (finding,) = style_bare_citekeys.findings(draft)
        assert "revisions.md" in finding["message"]


class TestWhatAReaderNeverSees:
    @pytest.mark.parametrize(
        "body",
        [
            "Cited [@gil_survey_2024].\n",
            "As @gil_survey_2024 shows.\n",
            "Cited [-@gil_survey_2024].\n",
            "Cited [see @gil_survey_2024, p. 3; @doe_2024].\n",
            "Braced @{gil_survey_2024}.\n",
            "Raw \\citep{gil_survey_2024}.\n",
            "<!-- single-source: only gil_survey_2024 in this packet -->\nProse.\n",
            "<!-- single-source: only `gil_survey_2024` here -->\nProse.\n",
            "```\npython -m chitragupta.draft gate gil_survey_2024\n```\n",
            "A [link](https://example.org/gil_survey_2024) here.\n",
            "A smith walked in.\n",
        ],
    )
    def test_nothing_is_reported(self, corpus, tmp_path, body):
        assert found(draft_with(body, tmp_path)) == []

    def test_the_references_sections_labels_are_not_reported(self, corpus, tmp_path):
        draft = draft_with(
            "# Survey\n\nCited [@gil_survey_2024].\n\n## 12. References\n\n"
            '[1] J. Gil, "A Survey," 2024. `gil_survey_2024`\n\n'
            "## Appendix\n\nThe duplicate obaidat_hubcap_2022.\n",
            tmp_path,
        )
        assert found(draft) == [(11, "obaidat_hubcap_2022", "edit")]

    def test_a_key_is_not_found_inside_a_longer_one(self, corpus, tmp_path):
        draft = draft_with("See doe_2024-1 here.\n", tmp_path)
        assert found(draft) == [(1, "doe_2024-1", "edit")]

    def test_an_emphasised_key_is_still_reported(self, corpus, tmp_path):
        draft = draft_with("Emphasis *doe_2024* and **gil_survey_2024**.\n", tmp_path)
        assert found(draft) == [(1, "doe_2024", "edit"), (1, "gil_survey_2024", "edit")]

    def test_a_word_that_only_starts_like_a_key_is_not_one(self, corpus, tmp_path):
        assert found(draft_with("The doe_2024_draft file.\n", tmp_path)) == []


class TestAKeyThatCannotBeCited:
    def test_an_unparsed_key_in_prose_is_left_to_a_person(self, corpus, tmp_path):
        draft = draft_with("The page web_page_2024 says so.\n", tmp_path)
        (finding,) = style_bare_citekeys.findings(draft)
        assert finding["repair"] == "review"
        assert "status no_pdf" in finding["message"]
        assert "[@web_page_2024]" not in finding["message"]


class TestATexUnit:
    def test_an_escaped_key_in_prose_is_reported_with_citep(self, corpus, tmp_path):
        draft = tmp_path / "chapter.tex"
        draft.write_text(
            "Intro.\n% gil_survey_2024 in a comment\n"
            "The frameworks gil\\_survey\\_2024 evaluates \\citep{doe_2024}.\n"
        )
        (finding,) = style_bare_citekeys.findings(draft)
        assert (finding["line"], finding["match"], finding["repair"]) == (
            3,
            "gil_survey_2024",
            "edit",
        )
        assert "\\citep{gil_survey_2024}" in finding["message"]

    def test_a_texttt_key_is_the_code_span_case(self, corpus, tmp_path):
        draft = tmp_path / "chapter.tex"
        draft.write_text("A duplicate, \\texttt{obaidat\\_hubcap\\_2022}.\n")
        assert found(draft) == [(1, "obaidat_hubcap_2022", "review")]

    def test_a_texttt_that_is_not_a_key_is_not_reported(self, corpus, tmp_path):
        draft = tmp_path / "chapter.tex"
        draft.write_text("Run \\texttt{make\\_figures} first.\n")
        assert found(draft) == []


class TestNoLedger:
    def test_no_ledger_gives_no_findings(self, isolated_config, tmp_path):
        assert found(draft_with("Frameworks gil_survey_2024 evaluates.\n", tmp_path)) == []


class TestAKeyInsideAQuotation:
    @pytest.mark.parametrize(
        "body",
        [
            'It says "as gil_survey_2024 shows" here.\n',
            "> It says gil_survey_2024\n> shows.\n",
        ],
    )
    def test_is_left_to_a_person(self, corpus, tmp_path, body):
        draft = draft_with(body, tmp_path)
        assert found(draft) == [(1, "gil_survey_2024", "review")]
        assert "quotation" in style_bare_citekeys.findings(draft)[0]["message"]

    @pytest.mark.parametrize(
        "body",
        [
            "It says ``as gil\\_survey\\_2024 shows'' here.\n",
            "\\begin{quote}as gil\\_survey\\_2024 shows\\end{quote}\n",
        ],
    )
    def test_is_left_to_a_person_in_latex(self, corpus, tmp_path, body):
        draft = tmp_path / "chapter.tex"
        draft.write_text(body, encoding="utf-8")
        assert found(draft) == [(1, "gil_survey_2024", "review")]

    def test_the_same_key_outside_one_does_not_hand_it_to_an_agent(self, corpus, tmp_path):
        draft = draft_with(
            'As gil_survey_2024 shows.\n\nIt says "as gil_survey_2024 shows" here.\n', tmp_path
        )
        report = style_check.check(draft, override="en-GB", propose=False)
        (finding,) = [f for f in report["findings"] if f["rule"] == RULE]
        assert (finding["count"], finding["line"], finding["repair"]) == (2, 1, "review")
        assert "quotation" in finding["message"]


class TestASkeletonsMarkerLines:
    TEXT = (
        "## A\n\n**Unused pick:** doe_2024, p. 3\ngil_survey_2024 agrees.\n\n"
        "**Not grounded:** `obaidat_hubcap_2022` has none\n\nStray doe_2024.\n\n"
        "**Serves:** 1\n\n```\n**Unused pick:** x\n```\n"
    )

    @pytest.mark.parametrize("stage", ["skeleton-planned", "skeleton", "expanding"])
    def test_only_the_line_that_opens_an_entry_is_skipped(self, corpus, stage):
        draft = skeleton(self.TEXT)
        set_line(draft, stage)
        assert found(draft) == [(4, "gil_survey_2024", "edit"), (8, "doe_2024", "edit")]

    def test_a_tex_skeletons_are_skipped_too(self, corpus):
        text = "\\section{A}\n\n\\textbf{Unused pick:} doe\\_2024\n\nStray doe\\_2024.\n"
        draft = skeleton(text, name="topic/c.tex", genre="thesis-chapter")
        set_line(draft, "skeleton")
        assert found(draft) == [(5, "doe_2024", "edit")]

    @pytest.mark.parametrize("stage", ["draft", "revised", None])
    def test_a_draft_that_is_no_skeleton_reports_every_line(self, corpus, stage):
        draft = skeleton("**Exercise:** Read doe_2024.\n")
        if stage:
            set_line(draft, stage)
        assert found(draft) == [(1, "doe_2024", "edit")]


class TestKeysInsideEveryCommandShape:
    @pytest.mark.parametrize(
        "body",
        [
            "As \\citep[{[p.~3]}]{gil_survey_2024} said.\n",
            "As \\citep[see also \\citealt{doe_2024}]{gil_survey_2024} said.\n",
            "As \\citep[{see]{doe_2024}}]{gil_survey_2024} said.\n",
        ],
    )
    def test_a_key_inside_a_citation_command_is_not_bare(self, corpus, tmp_path, body):
        draft = tmp_path / "chapter.tex"
        draft.write_text(body, encoding="utf-8")
        assert found(draft) == []
