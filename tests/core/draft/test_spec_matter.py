import pytest

from chitragupta.core.draft import spec
from chitragupta.core.draft.spec._commands import build_spec_sign
from tests.conftest import REPO_ROOT
from tests.fixed_day import DAY, fix_day

FULL = """# Composable Twins

- solutions: none
- author: Prasad Talasila
- reader: practising engineers

## Front matter {#front}

### Preface {#preface}

### List of Figures {#figures}

## Part I {#part-i}

### What a twin is {#ch-what}

#### The model half {#sec-model}

#### The data half {#sec-data}

## Appendices {#appendices}

### Installing the toolchain {#app-install}

## Back matter {#back}

### Glossary {#glossary}

### List of Symbols {#symbols}

### List of Tables {#tables}

### About the author {#about}
"""


def _problems(text: str) -> list[str]:
    return spec.parse(text)["problems"]


def test_a_book_with_all_three_reserved_parts_in_place_parses_clean():
    parsed = spec.parse(FULL)
    assert parsed["problems"] == []
    assert parsed["author"] == "Prasad Talasila"


def test_each_entry_knows_which_matter_it_belongs_to():
    by_id = {entry["id"]: entry for entry in spec.parse(FULL)["units"]}
    assert spec.matter(by_id["preface"]) == "front"
    assert spec.matter(by_id["front"]) == "front"
    assert spec.matter(by_id["app-install"]) == "appendices"
    assert spec.matter(by_id["about"]) == "back"
    assert spec.matter(by_id["sec-model"]) is None
    assert spec.matter(by_id["ch-what"]) is None


def test_generated_pages_are_named_as_such():
    assert spec.GENERATED == ("glossary", "symbols", "figures", "tables", "solutions", "index")


def test_the_index_belongs_to_the_back_matter_only():
    text = FULL.replace(
        "### Preface {#preface}\n\n", "### Preface {#preface}\n\n### Index {#index}\n\n"
    )
    assert any("`index`" in problem and "back matter" in problem for problem in _problems(text))


def test_front_matter_after_a_part_is_a_problem():
    text = FULL.replace("## Front matter {#front}\n\n### Preface {#preface}\n\n", "")
    text = text.replace(
        "## Appendices", "## Front matter {#front}\n\n### Preface {#preface}\n\n## Appendices"
    )
    assert any("`front`" in problem and "first part" in problem for problem in _problems(text))


def test_back_matter_before_another_part_is_a_problem():
    text = FULL + "\n## Part II {#part-ii}\n\n### Later {#ch-later}\n"
    assert any("`back`" in problem and "last part" in problem for problem in _problems(text))


def test_appendices_before_an_ordinary_part_is_a_problem():
    text = FULL.replace(
        "## Back matter {#back}",
        "## Part II {#part-ii}\n\n### Later {#ch-later}\n\n## Back matter {#back}",
    )
    assert any("`appendices`" in problem for problem in _problems(text))


def test_a_generated_page_inside_an_ordinary_part_is_a_problem():
    text = FULL.replace(
        "### What a twin is {#ch-what}",
        "### Glossary {#glossary-x}\n\n### What a twin is {#ch-what}",
    )
    assert _problems(text) == []  # an ordinary id that only looks like one is fine
    text = FULL.replace("### List of Tables {#tables}\n\n", "").replace(
        "### What a twin is {#ch-what}",
        "### List of Tables {#tables}\n\n### What a twin is {#ch-what}",
    )
    assert any("`tables`" in problem and "generates" in problem for problem in _problems(text))


def test_a_generated_page_cannot_have_sections():
    text = FULL.replace(
        "### Glossary {#glossary}\n", "### Glossary {#glossary}\n\n#### Terms {#sec-terms}\n"
    )
    assert any("`glossary`" in problem and "no sections" in problem for problem in _problems(text))


def test_a_reserved_id_at_the_wrong_level_is_a_problem():
    text = FULL.replace("#### The data half {#sec-data}", "#### The data half {#back}")
    assert any("`back`" in problem and "`##`" in problem for problem in _problems(text))
    text = FULL.replace("## Part I {#part-i}", "## Glossary {#glossary}")
    assert any("`glossary`" in problem for problem in _problems(text))


def test_an_outline_with_no_reserved_parts_parses_with_a_policy_and_no_solutions_page():
    text = "# T\n\n- solutions: none\n\n## Part I {#part-i}\n\n### One {#ch-1}\n\n#### A {#sec-a}\n"
    parsed = spec.parse(text)
    assert parsed["problems"] == []
    assert parsed["author"] is None


def test_the_author_line_is_read_only_from_the_preamble():
    text = "# T\n\n## Part I {#part-i}\n\n### One {#ch-1}\n\n- author: Not The Author\n"
    assert spec.parse(text)["author"] is None
    text = "# T\n\n-   author:   Jane  Doe  \n\n## Part I {#part-i}\n\n### One {#ch-1}\n"
    assert spec.parse(text)["author"] == "Jane  Doe"


def test_the_author_line_inside_a_fence_or_before_the_title_is_not_read():
    text = (
        "- author: Stray\n\n# T\n\n```\n- author: Fenced\n```\n\n"
        "## Part I {#part-i}\n\n### One {#ch-1}\n"
    )
    assert spec.parse(text)["author"] is None


def test_the_year_is_the_calendar_year_the_sign_off_runs_in(monkeypatch):
    from chitragupta.core.draft.spec import _scaffold

    fix_day(monkeypatch, _scaffold)
    assert str(_scaffold._this_year()) == DAY[:4]


def test_a_generated_page_is_no_cross_reference_target(signed_book_with_matter):
    from chitragupta.core.draft import registry

    anchors = set(registry.build(signed_book_with_matter)["anchors"])
    assert "preface" in anchors
    assert anchors.isdisjoint(spec.GENERATED)


@pytest.fixture
def signed_book_with_matter(book_dir, example_ledger):
    from tests.kits.book import write_book_spec

    write_book_spec(book_dir, FULL)
    build_spec_sign(str(book_dir))
    return book_dir


def test_the_example_outline_the_docs_link_to_parses():
    path = REPO_ROOT / "docs" / "examples" / "dossiers" / "book" / "spec.md"
    assert spec.parse(path.read_text(encoding="utf-8"))["problems"] == []
