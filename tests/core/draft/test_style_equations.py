import pytest

from chitragupta.core.draft import style_equations
from tests.conftest import REPO_ROOT
from tests.kits.draft import draft_with

EQUATION = "<!-- equation: energy -->\n<!-- math -->\n```\nE = m * c^2\n```\n"


def rules(findings: list[dict]) -> list[str]:
    return [finding["rule"] for finding in findings]


class TestOrphanMarker:
    def test_a_marker_with_no_math_block_is_reported(self, tmp_path):
        body = "# S\n\n<!-- equation: bare -->\n\nprose, no math marker\n"
        found = style_equations.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.EquationOrphanMarker"]

    def test_a_well_formed_equation_is_not_orphaned(self, tmp_path):
        body = f"# S\n\nAs <!-- equationref: energy --> shows.\n\n{EQUATION}"
        assert style_equations.findings(draft_with(body, tmp_path)) == []

    def test_a_draft_with_no_equation_marker_reports_nothing(self, tmp_path):
        assert style_equations.findings(draft_with("# S\n\nJust prose.\n", tmp_path)) == []

    def test_an_unmarked_math_block_is_not_a_finding(self, tmp_path):
        body = "# S\n\n<!-- math -->\n```\nx = 1\n```\n"
        assert style_equations.findings(draft_with(body, tmp_path)) == []


class TestFencedExamplesAreReadAsReal:
    def test_a_documented_example_is_read_as_a_real_equation(self, tmp_path):
        body = f"# S\n\nLike this:\n\n{EQUATION}"
        found = style_equations.findings(draft_with(body, tmp_path))
        assert "chitragupta.EquationUnreferenced" in rules(found)


class TestIds:
    def test_two_equations_claiming_one_id(self, tmp_path):
        body = f"# S\n\nAs <!-- equationref: energy --> shows.\n\n{EQUATION}\n{EQUATION}"
        assert "chitragupta.EquationDuplicateId" in rules(
            style_equations.findings(draft_with(body, tmp_path))
        )

    def test_an_id_that_is_not_kebab_case(self, tmp_path):
        body = (
            "# S\n\nAs <!-- equationref: Energy_1 --> shows.\n\n"
            "<!-- equation: Energy_1 -->\n<!-- math -->\n```\nE = m * c^2\n```\n"
        )
        assert "chitragupta.EquationMalformedId" in rules(
            style_equations.findings(draft_with(body, tmp_path))
        )

    def test_a_reference_to_an_id_no_equation_declares(self, tmp_path):
        body = (
            f"# S\n\nAs <!-- equationref: ghost --> shows, and "
            f"<!-- equationref: energy --> too.\n\n{EQUATION}"
        )
        found = style_equations.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.EquationUnknownRef"]
        assert found[0]["match"] == "ghost"


class TestUnreferenced:
    def test_an_equation_no_sentence_points_at(self, tmp_path):
        body = f"# S\n\nProse that never mentions it.\n\n{EQUATION}"
        found = style_equations.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.EquationUnreferenced"]
        assert found[0]["match"] == "energy"
        assert "explain" in found[0]["message"]


class TestReferencedOutsideItsSection:
    def test_the_only_reference_sits_in_another_section(self, tmp_path):
        body = f"## One\n\nAs <!-- equationref: energy --> shows.\n\n## Two\n\n{EQUATION}"
        found = style_equations.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.EquationRefOutsideSection"]

    def test_a_reference_in_the_same_section_is_clean(self, tmp_path):
        body = f"## One\n\nProse.\n\n## Two\n\nAs <!-- equationref: energy --> shows.\n\n{EQUATION}"
        assert style_equations.findings(draft_with(body, tmp_path)) == []

    def test_a_draft_with_no_headings_at_all_has_one_section(self, tmp_path):
        body = f"As <!-- equationref: energy --> shows.\n\n{EQUATION}"
        assert style_equations.findings(draft_with(body, tmp_path)) == []


class TestFindingShape:
    def test_every_finding_carries_what_the_report_prints(self, tmp_path):
        body = "# S\n\n<!-- equation: bare -->\n\nno block\n"
        found = style_equations.findings(draft_with(body, tmp_path))
        assert set(found[0]) == {"rule", "match", "line", "message", "severity", "count", "repair"}
        assert found[0]["count"] == 1
        assert found[0]["severity"] == "suggestion"

    def test_a_latex_fragment_is_left_to_its_own_numbering(self, tmp_path):
        fragment = tmp_path / "chapter.tex"
        fragment.write_text("\\[E = mc^2\\]\n", encoding="utf-8")
        assert style_equations.findings(fragment) == []


SAMPLE_CHAPTER = (
    REPO_ROOT
    / "docs"
    / "examples"
    / "sample-project"
    / "content"
    / "drafts"
    / "dt-overview"
    / "staleness-chapter.md"
)

PRE_FIX_DEFINITIONS = (
    "## 3.2 Definitions\n\n"
    "Let a reading be a pair \\(v, t_w\\): a value and the time it was\n"
    "written. A reader at time \\(t_r\\) observes **staleness**\n"
    "\\(s = t_r - t_w\\). A **staleness budget** \\(B\\) is the largest \\(s\\) a\n"
    "given decision tolerates; a reading with \\(s > B\\) is **stale for that\n"
    "decision**.\n"
)

PRE_FIX_BUDGET = (
    "## 3.4 Worked example: choosing a budget\n\n"
    "therefore tolerate at most \\(10 - 4 = 6\\,\\text{s}\\) between the jam\n"
)


def delimiter_findings(found: list[dict]) -> list[dict]:
    return [f for f in found if f["rule"] == "chitragupta.TexMathDelimiter"]


class TestTexMathDelimiters:
    def test_the_sample_chapters_inline_math_is_reported_per_span(self, tmp_path):
        found = delimiter_findings(
            style_equations.findings(draft_with(PRE_FIX_DEFINITIONS, tmp_path))
        )
        assert [(f["line"], f["match"]) for f in found] == [
            (3, "\\(v, t_w\\)"),
            (4, "\\(t_r\\)"),
            (5, "\\(s = t_r - t_w\\)"),
            (5, "\\(B\\)"),
            (5, "\\(s\\)"),
            (6, "\\(s > B\\)"),
        ]

    def test_the_message_names_the_dollar_form_and_the_standard(self, tmp_path):
        found = delimiter_findings(style_equations.findings(draft_with(PRE_FIX_BUDGET, tmp_path)))
        assert found[0]["line"] == 3
        assert found[0]["message"].startswith("Write `$10 - 4 = 6\\,\\text{s}$`, not")
        assert "mathematics.md §12" in found[0]["message"]
        assert found[0]["repair"] == "edit"

    def test_inline_math_may_run_onto_the_next_line(self, tmp_path):
        body = "# S\n\nwith \\(s =\nt_r\\) here.\n"
        found = delimiter_findings(style_equations.findings(draft_with(body, tmp_path)))
        assert [f["line"] for f in found] == [3]
        assert "`$s = t_r$`" in found[0]["message"]

    def test_a_blank_line_ends_the_search_for_a_closer(self, tmp_path):
        body = "# S\n\nan escaped \\( paren.\n\nAnother \\) paragraph.\n"
        assert delimiter_findings(style_equations.findings(draft_with(body, tmp_path))) == []

    def test_displayed_tex_math_names_the_double_dollar_form(self, tmp_path):
        body = "# S\n\nThe law:\n\n\\[\nm(t) = m_0 - k\\,t\n\\]\n"
        found = delimiter_findings(style_equations.findings(draft_with(body, tmp_path)))
        assert [f["line"] for f in found] == [5]
        assert "`$$m(t) = m_0 - k\\,t$$`" in found[0]["message"]

    def test_escaped_brackets_around_words_are_markdown_not_math(self, tmp_path):
        body = "# S\n\nThe source writes \\[sic\\] and \\[1\\] here.\n"
        assert delimiter_findings(style_equations.findings(draft_with(body, tmp_path))) == []

    def test_code_spans_fences_and_comments_are_not_prose(self, tmp_path):
        body = (
            "# S\n\nWrite `\\(x\\)` in a `.tex` draft.\n\n"
            "```latex\n\\(y\\) and \\[z = 1\\]\n```\n\n"
            "<!-- \\(w\\) -->\n"
        )
        assert delimiter_findings(style_equations.findings(draft_with(body, tmp_path))) == []

    def test_an_escaped_backslash_opens_nothing(self, tmp_path):
        body = "# S\n\nA path C:\\\\(x\\) stays.\n"
        assert delimiter_findings(style_equations.findings(draft_with(body, tmp_path))) == []

    def test_dollar_math_is_clean(self, tmp_path):
        body = "# S\n\nA reader observes $s = t_r - t_w$, and\n\n$$B = 4\\,\\text{s}$$\n"
        assert delimiter_findings(style_equations.findings(draft_with(body, tmp_path))) == []

    def test_the_committed_sample_chapter_is_clean(self):
        assert delimiter_findings(style_equations.findings(SAMPLE_CHAPTER)) == []


class TestTexMathInsideAQuotation:
    @pytest.mark.parametrize(
        "body", ['It says "at \\(s = 2\\) it fails" here.\n', "> At \\(s = 2\\) it fails.\n"]
    )
    def test_is_left_to_a_person(self, tmp_path, body):
        (finding,) = delimiter_findings(style_equations.findings(draft_with(body, tmp_path)))
        assert (finding["match"], finding["repair"]) == ("\\(s = 2\\)", "review")
