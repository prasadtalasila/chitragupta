from chitragupta.core.draft.apparatus import (
    EXERCISES,
    OBJECTIVES,
    SOLUTIONS,
    SUMMARY,
    pieces,
    solutions_body,
    solutions_span,
    without_solutions,
)


def test_pieces_reads_the_docs_variants():
    text = (
        "**Learning Objectives**\n\n## Exercises\n\n### Solutions and hints\n\n"
        "## Summary and where to go next\n"
    )
    assert pieces(text) == {OBJECTIVES, EXERCISES, SOLUTIONS, SUMMARY}


def test_pieces_ignores_case_and_reads_plain_objectives():
    assert pieces("## learning objectives\n\n## SUMMARY\n") == {OBJECTIVES, SUMMARY}
    assert pieces("### Objectives\n") == {OBJECTIVES}


def test_fenced_heading_is_not_apparatus():
    assert pieces("```\n## Exercises\n```\n") == set()


def test_span_stops_at_same_level_heading():
    text = "## Exercises\n\nE1\n\n### Hints\n\nh\n\n### Further\n\n## Summary\n"
    assert solutions_span(text) == (4, 8)


def test_span_stops_at_higher_level_heading():
    text = "## Exercises\n\n### Solutions and hints\n\ns\n\n## Summary\n"
    assert solutions_span(text) == (2, 6)


def test_span_at_end_of_file_runs_to_end():
    text = "## Exercises\n\n### Solutions and hints\n\ns1\n"
    assert solutions_span(text) == (2, 5)
    assert without_solutions(text) == "## Exercises\n\n"
    assert solutions_body(text).strip() == "s1"


def test_solutions_heading_outside_exercises_is_prose():
    text = "## Solutions to the scaling problem\n\nprose\n\n## Exercises\n\nE1\n"
    assert solutions_span(text) is None
    assert SOLUTIONS not in pieces(text)
    assert without_solutions(text) == text
    assert solutions_body(text) is None


def test_fenced_solutions_heading_is_not_a_span():
    text = "## Exercises\n\n```\n### Solutions and hints\n```\n"
    assert solutions_span(text) is None


def test_span_keeps_its_own_subheadings():
    text = "## Exercises\n\n### Solutions and hints\n\n#### Exercise 1\n\na\n\n## Summary\n"
    assert solutions_span(text) == (2, 8)
    assert "#### Exercise 1" in solutions_body(text)
    assert without_solutions(text) == "## Exercises\n\n## Summary\n"
