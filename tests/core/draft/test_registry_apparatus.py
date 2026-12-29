import pytest

from chitragupta.core.draft import dossier, registry
from chitragupta.core.draft.registry import RegistryProblems, _pages
from chitragupta.core.draft.registry._commands import build_registry_build
from chitragupta.core.draft.spec._commands import build_spec_sign
from tests.conftest import pandoc_available
from tests.kits.book import accept_unit as accept, write_book_spec

OUTLINE = """# Composable Twins

{policy}
## Front matter {{#front}}

### Preface {{#preface}}

## Part I {{#part-i}}

### What a twin is {{#ch-2}}

### What a twin costs {{#ch-3}}

## Back matter {{#back}}

### Glossary {{#glossary}}
{page}"""

PAGE = "\n### Solutions to selected exercises {#solutions}\n"

COMPLETE = (
    "**Learning Objectives**\n\n- one\n\n## Exercises\n\n**Exercise 1.** Do it.\n\n"
    "### Solutions and hints\n\nDone.\n\n## Summary\n\nAll of it.\n"
)
NO_SOLUTIONS = COMPLETE.replace("### Solutions and hints\n\nDone.\n\n", "")


@pytest.fixture
def make_book(book_dir, example_ledger):
    def make(policy=None):
        line = f"- solutions: {policy}\n" if policy else ""
        page = PAGE if policy in (None, "back-matter") else ""
        write_book_spec(book_dir, OUTLINE.format(policy=line, page=page))
        build_spec_sign(str(book_dir))
        return book_dir

    return make


def textbook(book, unit_id, body):
    path = accept(book, unit_id, body)
    scope = dossier.dossier_dir(path) / "scope.md"
    scope.parent.mkdir(parents=True, exist_ok=True)
    scope.write_text("# Scope\n\n- genre: textbook-chapter\n", encoding="utf-8")
    return path


def apparatus(book):
    return [
        message for kind, message in registry.findings(registry.build(book)) if kind == "apparatus"
    ]


def test_a_missing_summary_is_reported(make_book):
    book = make_book()
    textbook(book, "ch-2", COMPLETE)
    textbook(book, "ch-3", COMPLETE.replace("## Summary\n\nAll of it.\n", ""))
    assert apparatus(book) == [
        "ch-3 has no summary heading; every textbook chapter in this book has one"
    ]


def test_missing_objectives_and_exercises_are_reported(make_book):
    book = make_book("none")
    textbook(book, "ch-2", "## Summary\n\nAll.\n")
    found = apparatus(book)
    assert "ch-2 has no objectives heading; every textbook chapter in this book has one" in found
    assert "ch-2 has no exercises heading; every textbook chapter in this book has one" in found


def test_none_allows_solutions_and_their_absence(make_book):
    book = make_book("none")
    textbook(book, "ch-2", COMPLETE)
    textbook(book, "ch-3", NO_SOLUTIONS)
    assert apparatus(book) == []


def test_back_matter_reports_only_exercises_without_solutions(make_book):
    book = make_book("back-matter")
    textbook(book, "ch-2", COMPLETE)
    textbook(book, "ch-3", NO_SOLUTIONS)
    assert apparatus(book) == [
        "ch-3 has Exercises but no Solutions and hints; the book's policy is back-matter"
    ]


def test_no_line_is_back_matter(make_book):
    book = make_book()
    textbook(book, "ch-2", NO_SOLUTIONS)
    assert apparatus(book) == [
        "ch-2 has Exercises but no Solutions and hints; the book's policy is back-matter"
    ]


def test_chapter_end_reports_exercises_without_solutions(make_book):
    book = make_book("chapter-end")
    textbook(book, "ch-2", NO_SOLUTIONS)
    assert apparatus(book) == [
        "ch-2 has Exercises but no Solutions and hints; the book's policy is chapter-end"
    ]


def test_a_second_exercises_section_without_solutions_is_reported(make_book):
    book = make_book("back-matter")
    second = COMPLETE.replace(
        "## Summary", "## Exercises again\n\n**Exercise 2.** More.\n\n## Summary"
    )
    textbook(book, "ch-2", second)
    textbook(book, "ch-3", COMPLETE + "\n## Exercises, part two\n\nE\n\n### Hints\n\nh\n")
    assert apparatus(book) == [
        "ch-2 has 1 Exercises section(s) with no Solutions and hints under them; "
        "the book's policy is back-matter"
    ]


def test_front_matter_and_other_genres_are_not_read(make_book):
    book = make_book("chapter-end")
    textbook(book, "preface", "Why I wrote this.\n")
    accept(book, "ch-2", "A survey chapter.\n")
    assert apparatus(book) == []


def test_the_solutions_rows_carry_their_citekeys(make_book):
    book = make_book()
    textbook(book, "ch-2", COMPLETE.replace("Done.", "Done, as [@smith_example_2024] shows."))
    rows = {row["unit"]: row for row in registry.build(book)["apparatus"]}
    assert rows["ch-2"]["solutions_citekeys"] == ["smith_example_2024"]
    assert registry.build(book)["solutions_policy"] == "back-matter"


def identity(texts):
    return list(texts)


def test_the_page_collects_each_chapters_solutions_in_outline_order(make_book):
    book = make_book()
    textbook(book, "ch-3", COMPLETE.replace("Done.", "Third."))
    textbook(book, "ch-2", COMPLETE.replace("Done.", "Second."))
    page = _pages.solutions_page(registry.build(book), identity)
    assert page.index("\\section*{\\Cref{ch-2}: What a twin is}") < page.index(
        "\\section*{\\Cref{ch-3}: What a twin costs}"
    )
    assert page.index("\\input{ch-2.solutions.tex}") < page.index("\\input{ch-3.solutions.tex}")
    assert "Second." not in page
    assert "\\chapter*{Solutions to selected exercises}" in page


def test_no_solutions_means_no_page(make_book):
    book = make_book()
    textbook(book, "ch-2", NO_SOLUTIONS)
    assert _pages.solutions_page(registry.build(book), identity) is None


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_page_with_nothing_to_show_removes_last_runs_file(make_book, tmp_path):
    book = make_book()
    textbook(book, "ch-2", COMPLETE)
    target = tmp_path / "solutions.tex"
    build_registry_build(str(book), solutions=str(target))
    assert target.is_file()
    textbook(book, "ch-2", NO_SOLUTIONS)
    build_registry_build(str(book), solutions=str(target))
    assert not target.exists()


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_build_writes_the_page_with_pandoc(make_book, tmp_path):
    book = make_book()
    textbook(book, "ch-2", COMPLETE.replace("Done.", "Done with `x = 1`."))
    target = tmp_path / "solutions.tex"
    payload = build_registry_build(str(book), solutions=str(target))
    assert payload["pages"] == [{"target": str(target), "what": "solutions", "written": True}]
    assert "\\section*{\\Cref{ch-2}: What a twin is}" in target.read_text(encoding="utf-8")


def test_build_writes_nothing_when_no_chapter_has_solutions(make_book, tmp_path):
    book = make_book()
    textbook(book, "ch-2", NO_SOLUTIONS)
    target = tmp_path / "solutions.tex"
    payload = build_registry_build(str(book), solutions=str(target))
    assert payload["pages"] == [{"target": str(target), "what": "solutions", "written": False}]
    assert not target.exists()


def test_a_citing_solution_refuses_the_page(make_book, tmp_path):
    book = make_book()
    textbook(book, "ch-2", COMPLETE.replace("Done.", "Done [@smith_example_2024]."))
    target = tmp_path / "solutions.tex"
    with pytest.raises(RegistryProblems) as refused:
        build_registry_build(str(book), solutions=str(target))
    assert refused.value.problems[0][0] == "solutions"
    assert "smith_example_2024" in refused.value.problems[0][1]
    assert not target.exists()


def test_another_policy_refuses_the_page(make_book, tmp_path):
    book = make_book("chapter-end")
    textbook(book, "ch-2", COMPLETE)
    with pytest.raises(RegistryProblems) as refused:
        build_registry_build(str(book), solutions=str(tmp_path / "solutions.tex"))
    assert "chapter-end" in refused.value.problems[0][1]


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_numbered_chapter_title_stays_a_heading(book_dir, example_ledger, tmp_path):
    outline = OUTLINE.format(policy="", page=PAGE).replace("What a twin is", "1. Basics")
    write_book_spec(book_dir, outline)
    build_spec_sign(str(book_dir))
    textbook(book_dir, "ch-2", COMPLETE)
    target = tmp_path / "solutions.tex"
    build_registry_build(str(book_dir), solutions=str(target))
    page = target.read_text(encoding="utf-8")
    assert "\\section*{\\Cref{ch-2}: 1. Basics}" in page
    assert "enumerate" not in page


def test_an_empty_glossary_or_symbol_list_removes_last_runs_file(make_book, tmp_path):
    book = make_book()
    textbook(book, "ch-2", COMPLETE)
    glossary, notation = tmp_path / "glossary.tex", tmp_path / "notation.tex"
    glossary.write_text("stale", encoding="utf-8")
    notation.write_text("stale", encoding="utf-8")
    build_registry_build(str(book), glossary=str(glossary), notation=str(notation))
    assert not glossary.exists()
    assert not notation.exists()


def test_a_pandoc_failure_on_the_page_is_a_conversion_error(make_book, tmp_path, monkeypatch):
    from chitragupta.core.draft.registry import _commands
    from chitragupta.core.draft.render_output._errors import ConversionError

    def broken(texts):
        raise OSError("pandoc vanished")

    book = make_book()
    textbook(book, "ch-2", COMPLETE)
    monkeypatch.setattr(_commands, "markdown_to_latex", broken)
    with pytest.raises(ConversionError, match="pandoc vanished"):
        build_registry_build(str(book), solutions=str(tmp_path / "solutions.tex"))
