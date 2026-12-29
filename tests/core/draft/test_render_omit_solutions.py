import pytest

from chitragupta.core.draft import render_output
from tests.conftest import pandoc_available
from tests.kits.figure import figure_pair

CHAPTER = (
    "# Twins\n\nA twin.\n\n## Exercises\n\n**Exercise 1.** Name one twin.\n\n"
    "### Solutions and hints\n\nThe pump twin.\n\n## Summary\n\nAll of it.\n"
)


@pytest.fixture
def chapter(isolated_config):
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = isolated_config.DRAFTS_DIR / "book" / "ch-1.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(CHAPTER, encoding="utf-8")
    return draft


@pytest.fixture
def textbook_chapter(chapter):
    from chitragupta.core.draft import dossier

    scope = dossier.dossier_dir(chapter) / "scope.md"
    scope.parent.mkdir(parents=True)
    scope.write_text("- genre: textbook-chapter\n", encoding="utf-8")
    return chapter


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_fragment_without_solutions_keeps_the_exercises(textbook_chapter):
    out = render_output.render(
        render_output.RenderRequest(
            str(textbook_chapter), "tex", fragment=True, omit_solutions=True
        )
    )
    text = out.read_text(encoding="utf-8")
    assert "Name one twin." in text
    assert "All of it." in text
    assert "The pump twin." not in text
    assert "Solutions and hints" not in text


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_fragment_keeps_its_solutions_by_default(chapter):
    out = render_output.render(render_output.RenderRequest(str(chapter), "tex", fragment=True))
    assert "The pump twin." in out.read_text(encoding="utf-8")


def test_omitting_solutions_needs_a_fragment(chapter):
    with pytest.raises(ValueError, match="fragment"):
        render_output.render(render_output.RenderRequest(str(chapter), "tex", omit_solutions=True))


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_chapter_of_another_genre_keeps_its_solutions(chapter):
    out = render_output.render(
        render_output.RenderRequest(str(chapter), "tex", fragment=True, omit_solutions=True)
    )
    assert "The pump twin." in out.read_text(encoding="utf-8")


REFERENCED = """\
# Twins

The rates are in <!-- tableref: rates -->.

| Pump | Rate |
|---|---|
| A | 4 |

: Pump rates.
<!-- table: rates -->

<!-- figure: figures/fig1 -->
The data flow.

## Exercises

**Exercise 1.** Read the rate of pump A.

### Solutions and hints

Read <!-- tableref: rates --> and trace <!-- figureref: fig1 -->.

## Summary

All of it.
"""


@pytest.fixture
def referencing_chapter(textbook_chapter):
    figure_pair(textbook_chapter.parent)
    textbook_chapter.write_text(REFERENCED, encoding="utf-8")
    return textbook_chapter


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_the_solutions_go_to_their_own_file_with_references_resolved(referencing_chapter):
    out = render_output.render(
        render_output.RenderRequest(
            str(referencing_chapter), "tex", fragment=True, omit_solutions=True
        )
    )
    side = out.with_name("ch-1.solutions.tex")
    solutions = side.read_text(encoding="utf-8")
    assert "Table~\\ref{tab:rates}" in solutions
    assert "Figure~\\ref{fig:fig1}" in solutions
    assert "tableref" not in solutions and "figureref" not in solutions
    assert "Read the rate of pump A." not in solutions
    assert "trace" not in out.read_text(encoding="utf-8")


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_chapter_that_lost_its_solutions_loses_its_solutions_file(textbook_chapter):
    out = render_output.render(
        render_output.RenderRequest(
            str(textbook_chapter), "tex", fragment=True, omit_solutions=True
        )
    )
    side = out.with_name("ch-1.solutions.tex")
    assert side.is_file()
    textbook_chapter.write_text(
        CHAPTER.replace("### Solutions and hints\n\nThe pump twin.\n\n", "")
    )
    render_output.render(
        render_output.RenderRequest(
            str(textbook_chapter), "tex", fragment=True, omit_solutions=True
        )
    )
    assert not side.exists()


def _split(chapter, text, **options):
    chapter.write_text(text, encoding="utf-8")
    out = render_output.render(
        render_output.RenderRequest(
            str(chapter), "tex", fragment=True, omit_solutions=True, **options
        )
    )
    side = out.with_name("ch-1.solutions.tex")
    return out.read_text(encoding="utf-8"), side.read_text(encoding="utf-8")


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_footnote_defined_inside_the_solutions_still_serves_the_chapter(textbook_chapter):
    text = (
        "# Twins\n\nA twin.[^a]\n\n## Exercises\n\n**Exercise 1.** Name one.\n\n"
        "### Solutions and hints\n\nThe pump.\n\n[^a]: Footnote text.\n"
    )
    chapter, solutions = _split(textbook_chapter, text)
    assert "\\footnote{Footnote text.}" in chapter
    assert "[^a]" not in solutions and "\\^{}a" not in chapter


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_solution_reaches_a_footnote_and_a_heading_defined_in_the_chapter(textbook_chapter):
    text = (
        "# Twins\n\nA twin.\n\n## Exercises\n\n**Exercise 1.** Name one.\n\n"
        "### Solutions and hints\n\nThe pump,[^b] as [the summary](#summary) says.\n\n"
        "## Summary\n\nAll of it.\n\n[^b]: Solution note.\n"
    )
    chapter, solutions = _split(textbook_chapter, text)
    assert "\\footnote{Solution note.}" in solutions
    assert "ch-1-summary" in solutions
    assert "\\label{ch-1-summary}" in chapter


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_the_index_is_placed_once_over_the_whole_chapter(textbook_chapter, tmp_path):
    import json

    terms = tmp_path / "index-terms.json"
    table = {"t1": {"spellings": ["digital twin"], "defined_in": [], "always": []}}
    data = {"min_mentions": 2, "skip_sections": ["Exercises"], "terms": table}
    terms.write_text(json.dumps(data), encoding="utf-8")
    text = (
        "# Twins\n\nA digital twin. Another digital twin.\n\n## Exercises\n\n"
        "**Exercise 1.** Name one.\n\n### Solutions and hints\n\n"
        "A digital twin, and a digital twin again.\n\n## Summary\n\nAll.\n"
    )
    chapter, solutions = _split(textbook_chapter, text, index_terms=str(terms))
    assert "\\index{" in chapter
    assert "\\index{" not in solutions
    sidecar = json.loads(
        (
            textbook_chapter.parent.parent.parent / "rendered" / "book" / "ch-1.index.json"
        ).read_text()
    )
    assert "t1" in json.dumps(sidecar)


def test_omitting_solutions_needs_tex(chapter):
    with pytest.raises(ValueError, match="tex"):
        render_output.render(
            render_output.RenderRequest(str(chapter), "md", fragment=True, omit_solutions=True)
        )


def test_the_marks_fence_a_textbook_chapters_solutions(textbook_chapter, tmp_path):
    from chitragupta.core.draft.render_output import _with_solution_marks

    marked = _with_solution_marks(CHAPTER, textbook_chapter, tmp_path / "ch-1.tex", True)
    assert "%chitragupta-solutions-begin" in marked
    assert "%chitragupta-solutions-end" in marked
    assert "### Solutions and hints" not in marked
    assert "The pump twin." in marked


def test_no_marks_without_the_flag_or_for_another_genre(textbook_chapter, chapter, tmp_path):
    from chitragupta.core.draft.render_output import _with_solution_marks

    out = tmp_path / "ch-1.tex"
    assert _with_solution_marks(CHAPTER, textbook_chapter, out, False) == CHAPTER
    assert _with_solution_marks(CHAPTER, chapter.with_name("other.md"), out, True) == CHAPTER


def test_a_chapter_without_solutions_drops_its_old_solutions_file(textbook_chapter, tmp_path):
    from chitragupta.core.draft.render_output import _with_solution_marks

    side = tmp_path / "ch-1.solutions.tex"
    side.write_text("stale", encoding="utf-8")
    text = CHAPTER.replace("### Solutions and hints\n\nThe pump twin.\n\n", "")
    assert _with_solution_marks(text, textbook_chapter, tmp_path / "ch-1.tex", True) == text
    assert not side.exists()


def test_the_split_moves_the_marked_lines_beside_the_fragment(tmp_path):
    from chitragupta.core.draft.render_output import _split_solutions

    out = tmp_path / "ch-1.tex"
    out.write_text(
        "Before.\n%chitragupta-solutions-begin\nSolved.\n%chitragupta-solutions-end\nAfter.\n",
        encoding="utf-8",
    )
    _split_solutions(out)
    assert out.read_text(encoding="utf-8") == "Before.\nAfter.\n"
    assert (tmp_path / "ch-1.solutions.tex").read_text(encoding="utf-8") == "Solved.\n"


def test_the_split_leaves_unmarked_and_non_tex_output_alone(tmp_path):
    from chitragupta.core.draft.render_output import _split_solutions

    tex, pdf = tmp_path / "a.tex", tmp_path / "a.pdf"
    tex.write_text("Plain.\n", encoding="utf-8")
    pdf.write_bytes(b"%PDF-\xff")
    _split_solutions(tex)
    _split_solutions(pdf)
    assert tex.read_text(encoding="utf-8") == "Plain.\n"
    assert not (tmp_path / "a.solutions.tex").exists()
