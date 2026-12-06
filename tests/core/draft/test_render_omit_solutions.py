import pytest

from chitragupta.core.draft import render_output
from tests.conftest import figure_pair, pandoc_available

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
    out = render_output.render(str(textbook_chapter), "tex", fragment=True, omit_solutions=True)
    text = out.read_text(encoding="utf-8")
    assert "Name one twin." in text
    assert "All of it." in text
    assert "The pump twin." not in text
    assert "Solutions and hints" not in text


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_fragment_keeps_its_solutions_by_default(chapter):
    out = render_output.render(str(chapter), "tex", fragment=True)
    assert "The pump twin." in out.read_text(encoding="utf-8")


def test_omitting_solutions_needs_a_fragment(chapter):
    with pytest.raises(ValueError, match="fragment"):
        render_output.render(str(chapter), "tex", omit_solutions=True)


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_chapter_of_another_genre_keeps_its_solutions(chapter):
    out = render_output.render(str(chapter), "tex", fragment=True, omit_solutions=True)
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
    out = render_output.render(str(referencing_chapter), "tex", fragment=True, omit_solutions=True)
    side = out.with_name("ch-1.solutions.tex")
    solutions = side.read_text(encoding="utf-8")
    assert "Table~\\ref{tab:rates}" in solutions
    assert "Figure~\\ref{fig:fig1}" in solutions
    assert "tableref" not in solutions and "figureref" not in solutions
    assert "Read the rate of pump A." not in solutions
    assert "trace" not in out.read_text(encoding="utf-8")


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_chapter_that_lost_its_solutions_loses_its_solutions_file(textbook_chapter):
    out = render_output.render(str(textbook_chapter), "tex", fragment=True, omit_solutions=True)
    side = out.with_name("ch-1.solutions.tex")
    assert side.is_file()
    textbook_chapter.write_text(
        CHAPTER.replace("### Solutions and hints\n\nThe pump twin.\n\n", "")
    )
    render_output.render(str(textbook_chapter), "tex", fragment=True, omit_solutions=True)
    assert not side.exists()
