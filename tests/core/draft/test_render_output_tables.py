from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft import citation_gate, render_output
from chitragupta.core.draft.render_output import _tables
from tests.conftest import reported


DRAFT = """\
# Platforms

The platforms in <!-- tableref: start-here --> differ in what they ask
you to bring.

| Starting point | Core idea |
|---|---|
| DTaaS | One tenant-facing platform |

: Where to start when building a first twin.
<!-- table: start-here -->

A second table follows, and <!-- tableref: costs --> prices it.

| Tier | Cost |
|---|---|
| Hot | High |

: What each retention tier costs.
<!-- table: costs -->
"""


class TestTables:
    def test_reads_id_caption_and_number_in_document_order(self):
        found = _tables.tables(DRAFT)
        assert [(t.id, t.number) for t in found] == [("start-here", 1), ("costs", 2)]
        assert found[0].caption == "Where to start when building a first twin."

    def test_a_draft_with_no_table_marker_declares_nothing(self):
        assert _tables.tables("Just prose, and a `: colon` span.\n") == []

    def test_a_caption_line_without_a_marker_declares_nothing(self):
        assert _tables.tables("| A |\n|---|\n| 1 |\n\n: Uncaptured.\n") == []


class TestSubstituteLatexBound:
    def test_caption_carries_a_label_and_the_marker_goes(self):
        out = _tables.substitute(DRAFT, "pdf")
        assert ": Where to start when building a first twin.\\label{tab:start-here}" in out
        assert "<!-- table:" not in out

    def test_a_reference_becomes_a_latex_ref_not_a_number(self):
        out = _tables.substitute(DRAFT, "tex")
        assert "The platforms in `Table~\\ref{tab:start-here}`{=latex} differ" in out
        assert "<!-- tableref:" not in out

    def test_latex_and_tex_and_pdf_agree(self):
        assert _tables.substitute(DRAFT, "latex") == _tables.substitute(DRAFT, "pdf")


class TestSubstituteMarkdown:
    def test_the_caption_becomes_a_numbered_paragraph(self):
        out = _tables.substitute(DRAFT, "md")
        assert "**Table 1:** Where to start when building a first twin." in out
        assert "**Table 2:** What each retention tier costs." in out
        assert ": Where to start" not in out
        assert "<!-- table:" not in out

    def test_references_carry_the_literal_number(self):
        out = _tables.substitute(DRAFT, "md")
        assert "The platforms in Table 1 differ" in out
        assert "and Table 2 prices it" in out


class TestADraftThatReusesAnId:
    def test_captions_are_still_numbered_by_position(self):
        out = _tables.substitute(DRAFT + DRAFT, "md")
        assert out.count("**Table 1:**") == 1
        assert [line for line in out.splitlines() if line.startswith("**Table")][:3] == [
            "**Table 1:** Where to start when building a first twin.",
            "**Table 2:** What each retention tier costs.",
            "**Table 3:** Where to start when building a first twin.",
        ]


class TestSubstituteOtherPandocFormats:
    def test_docx_keeps_a_caption_and_gets_a_literal_number(self):
        out = _tables.substitute(DRAFT, "docx")
        assert ": Table 1: Where to start when building a first twin." in out
        assert "The platforms in Table 1 differ" in out

    def test_html_is_treated_the_same_way_as_docx(self):
        assert _tables.substitute(DRAFT, "html") == _tables.substitute(DRAFT, "docx")


class TestSubstituteLeavesAlone:
    def test_a_latex_fragment_is_untouched(self):
        fragment = (
            "See Table~\\ref{tab:start}.\n\n"
            "\\begin{table}\n\\caption{Where to start.}\\label{tab:start}\n"
            "\\begin{tabular}{ll}A & B\\\\\\end{tabular}\n\\end{table}\n"
        )
        assert _tables.substitute(fragment, "pdf") == fragment

    def test_an_unknown_reference_is_left_in_place(self):
        text = "As <!-- tableref: nowhere --> shows.\n"
        assert _tables.substitute(text, "md") == text


class TestWarnings:
    def test_a_table_with_no_caption_above_its_marker(self):
        text = "| A |\n|---|\n| 1 |\n\n<!-- table: bare -->\n"
        assert _tables.warnings(text) == [
            "`bare` has no caption line above its marker, so nothing numbers it"
        ]

    def test_a_reference_to_an_id_no_table_declares(self):
        assert _tables.warnings(DRAFT + "\nAlso <!-- tableref: ghost -->.\n") == [
            "`ghost` is referred to but no table declares it"
        ]

    def test_two_tables_claiming_one_id(self):
        found = _tables.warnings(DRAFT + DRAFT)
        assert "`costs` is declared by more than one table" in found
        assert "`start-here` is declared by more than one table" in found

    def test_a_clean_draft_warns_about_nothing(self):
        assert _tables.warnings(DRAFT) == []


EXAMPLE = """\
Write a table like this, and refer to it as `<!-- tableref: costs -->`:

````markdown
| A |
|---|
| 1 |

: An example caption.
<!-- table: demo -->

See <!-- tableref: start-here -->.
````

"""


class TestAMarkerShownInCode:
    def test_a_marker_inside_a_fenced_example_is_neither_numbered_nor_rewritten(self):
        out = _tables.substitute(EXAMPLE + DRAFT, "md")
        assert out.startswith(EXAMPLE)
        assert "**Table 1:** Where to start when building a first twin." in out
        assert "**Table 2:** What each retention tier costs." in out

    def test_the_latex_bound_forms_leave_the_example_alone_too(self):
        out = _tables.substitute(EXAMPLE + DRAFT, "pdf")
        assert out.startswith(EXAMPLE)
        assert "tab:demo" not in out
        assert "\\label{tab:start-here}" in out

    def test_an_example_table_takes_no_number_from_the_real_ones(self):
        found = _tables.tables(EXAMPLE + DRAFT, latex=False)
        assert [(t.id, t.number) for t in found] == [("start-here", 1), ("costs", 2)]

    def test_the_render_numbers_what_the_style_check_numbers(self):
        text = EXAMPLE + DRAFT
        checked = _tables.tables(citation_gate._blank_code(text))
        assert _tables.tables(text, latex=False) == checked

    def test_an_example_of_a_bare_marker_or_an_unknown_reference_is_not_warned_about(self):
        example = "````markdown\n<!-- table: bare -->\n\nSee <!-- tableref: nowhere -->.\n````\n\n"
        assert _tables.warnings(example + DRAFT) == []

    def test_a_latex_draft_is_read_by_latex_rules_not_markdown_ones(self):
        text = (
            "\\begin{verbatim}\n: An example caption.\n<!-- table: demo -->\n\\end{verbatim}\n\n"
            "    : An indented caption.\n    <!-- table: real -->\n"
        )
        found = _tables.tables(text, latex=True)
        assert [(t.id, t.number) for t in found] == [("real", 1)]
        assert "tab:real" in _tables.substitute(text, "pdf", latex=True)
        assert "tab:demo" not in _tables.substitute(text, "pdf", latex=True)

    def test_the_render_leaves_the_example_as_written(self, isolated_config, emitted):
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(EXAMPLE + DRAFT, encoding="utf-8")

        rendered = render_output.render(
            render_output.RenderRequest(str(draft), output_format="md")
        ).read_text(encoding="utf-8")

        assert rendered.startswith(EXAMPLE)
        assert "The platforms in Table 1 differ" in rendered
        assert "[table]" not in reported(emitted, "note")


class TestRenderIntegration:
    def _draft(self, text: str) -> Path:
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(text, encoding="utf-8")
        return draft

    def test_the_markdown_path_numbers_the_caption(self, isolated_config):
        out = render_output.render(
            render_output.RenderRequest(str(self._draft(DRAFT)), output_format="md")
        )

        rendered = out.read_text(encoding="utf-8")
        assert "**Table 1:** Where to start when building a first twin." in rendered
        assert "The platforms in Table 1 differ" in rendered

    def test_a_marker_problem_is_reported_on_the_markdown_path(self, isolated_config, emitted):
        draft = self._draft("| A |\n|---|\n| 1 |\n\n<!-- table: bare -->\n")

        render_output.render(render_output.RenderRequest(str(draft), output_format="md"))

        assert "[table] `bare` has no caption line" in reported(emitted, "note")
