import pytest

from chitragupta.core.draft import dossier, registry
from chitragupta.core.draft.spec._commands import build_spec_sign
from tests.conftest import accept_unit as accept
from tests.conftest import write_book_spec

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
        "ch-3 has no summary heading; every textbook chapter in this book needs one"
    ]


def test_missing_objectives_and_exercises_are_reported(make_book):
    book = make_book("none")
    textbook(book, "ch-2", "## Summary\n\nAll.\n")
    found = apparatus(book)
    assert "ch-2 has no objectives heading; every textbook chapter in this book needs one" in found
    assert "ch-2 has no exercises heading; every textbook chapter in this book needs one" in found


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
