from chitragupta.core.draft import spec

BOOK = """# Composable Twins

- author: Prasad Talasila
{policy}
## Part I {{#part-i}}

### What a twin is {{#ch-what}}

## Back matter {{#back}}

### Glossary {{#glossary}}
{pages}"""

SOLUTIONS = "\n### Solutions to selected exercises {#solutions}\n"
INDEX = "\n### Index {#index}\n"


def _parse(policy: str = "", pages: str = SOLUTIONS + INDEX) -> dict:
    return spec.parse(BOOK.format(policy=policy, pages=pages))


def _solutions_problems(parsed: dict) -> list[str]:
    return [problem for problem in parsed["problems"] if "solutions" in problem]


def test_no_line_is_back_matter():
    parsed = _parse()
    assert parsed["problems"] == []
    assert parsed["solutions"] == "back-matter"


def test_each_stated_policy_is_read():
    assert _parse("- solutions: back-matter\n")["solutions"] == "back-matter"
    assert _parse("- solutions: chapter-end\n", INDEX)["solutions"] == "chapter-end"
    assert _parse("- solutions: none\n", INDEX)["solutions"] == "none"
    assert _parse("- solutions: none\n", INDEX)["problems"] == []


def test_an_unknown_value_is_a_problem_naming_the_three():
    problems = _solutions_problems(_parse("- solutions: sometimes\n"))
    assert len(problems) == 1
    assert all(value in problems[0] for value in ("chapter-end", "back-matter", "none"))


def test_back_matter_without_the_page_is_refused():
    assert _solutions_problems(_parse("", INDEX))
    assert _solutions_problems(_parse("- solutions: back-matter\n", INDEX))


def test_an_outline_with_no_back_matter_is_refused_by_default():
    text = "# Book\n\n## Part I {#part-i}\n\n### One {#ch-1}\n"
    assert _solutions_problems(spec.parse(text))
    assert (
        spec.parse("# Book\n\n- solutions: none\n\n## Part I {#part-i}\n\n### One {#ch-1}\n")[
            "problems"
        ]
        == []
    )


def test_the_page_under_another_policy_is_refused():
    assert _solutions_problems(_parse("- solutions: none\n"))
    assert _solutions_problems(_parse("- solutions: chapter-end\n"))


def test_the_page_must_sit_directly_before_the_index():
    assert _solutions_problems(_parse("", INDEX + SOLUTIONS))
    between = SOLUTIONS + "\n### About the author {#about}\n" + INDEX
    assert _solutions_problems(_parse("", between))


def test_the_page_is_last_in_the_back_matter_without_an_index():
    assert _parse("", SOLUTIONS)["problems"] == []
    after = SOLUTIONS + "\n### About the author {#about}\n"
    assert _solutions_problems(_parse("", after))


def test_the_page_belongs_to_the_back_matter_only():
    text = BOOK.format(policy="", pages=INDEX).replace(
        "## Part I {#part-i}", "## Front matter {#front}\n" + SOLUTIONS + "\n## Part I {#part-i}"
    )
    assert _solutions_problems(spec.parse(text))


def test_the_page_has_no_sections():
    pages = SOLUTIONS + "\n#### Chapter one {#sol-1}\n" + INDEX
    assert _solutions_problems(_parse("", pages))


def test_a_policy_line_in_a_chapter_brief_is_not_the_books():
    text = BOOK.format(policy="", pages=SOLUTIONS + INDEX).replace(
        "### What a twin is {#ch-what}\n", "### What a twin is {#ch-what}\n\n- solutions: none\n"
    )
    assert spec.parse(text)["solutions"] == "back-matter"
