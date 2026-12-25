from chitragupta.core.draft.apparatus import (
    EXERCISES,
    OBJECTIVES,
    SOLUTIONS,
    SUMMARY,
    is_textbook,
    marked,
    pieces,
    solutions_body,
    solutions_span,
    unanswered,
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


def test_only_a_heading_directly_under_exercises_is_the_span():
    text = (
        "## Exercises\n\n### Exercise 1\n\n#### Hints\n\nh\n\n"
        "### Solutions and hints\n\ns\n\n## Summary\n"
    )
    assert solutions_span(text) == (8, 12)
    assert "#### Hints" in without_solutions(text)


def test_is_textbook_reads_the_dossier_genre(isolated_config):
    from chitragupta.core.draft import dossier

    draft = isolated_config.DRAFTS_DIR / "book" / "ch-1.md"
    draft.parent.mkdir(parents=True)
    draft.write_text("# One\n", encoding="utf-8")
    assert not is_textbook(draft)
    scope = dossier.dossier_dir(draft) / "scope.md"
    scope.parent.mkdir(parents=True)
    scope.write_text("- genre: textbook-chapter\n", encoding="utf-8")
    assert is_textbook(draft)


def test_sibling_solutions_and_hints_headings_are_one_span():
    text = "## Exercises\n\nE\n\n### Hints\n\nh\n\n### Solutions\n\ns\n\n## Summary\n"
    assert solutions_span(text) == (4, 12)


def test_a_draft_outside_the_drafts_tree_is_not_a_textbook(isolated_config, tmp_path):
    draft = tmp_path / "loose.md"
    draft.write_text("# Loose\n", encoding="utf-8")
    assert not is_textbook(draft)


TWO_EXERCISE_SECTIONS = (
    "# Ch\n\n## Part A\n\n### Exercises\n\nE1\n\n#### Solutions and hints\n\nS1\n\n"
    "## Part B\n\n### Exercises\n\nE2\n\n#### Solutions and hints\n\nS2\n\n## Summary\n\nDone.\n"
)


def test_every_solutions_block_is_cut_from_the_chapter():
    assert without_solutions(TWO_EXERCISE_SECTIONS) == (
        "# Ch\n\n## Part A\n\n### Exercises\n\nE1\n\n"
        "## Part B\n\n### Exercises\n\nE2\n\n## Summary\n\nDone.\n"
    )


def test_every_solutions_block_is_collected_in_order():
    assert solutions_body(TWO_EXERCISE_SECTIONS) == "S1\n\nS2\n"


def test_every_solutions_block_goes_between_one_pair_of_marks_after_the_last_exercises():
    text = marked(TWO_EXERCISE_SECTIONS, "BEGIN", "END")
    assert text.count("BEGIN") == text.count("END") == 1
    before, rest = text.split("BEGIN", 1)
    body, after = rest.split("END", 1)
    assert "S1" not in before and "S2" not in before and "Solutions and hints" not in text
    assert body.strip() == "S1\n\nS2"
    assert before.rstrip().endswith("E2")
    assert after.strip() == "## Summary\n\nDone."


def test_unanswered_counts_each_exercises_section_without_solutions():
    assert unanswered(TWO_EXERCISE_SECTIONS) == 0
    assert unanswered("## Exercises\n\nE\n\n## Exercises\n\nE\n\n### Hints\n\nh\n") == 1
    assert unanswered("## Exercises\n\nE\n\n## Exercises, continued\n\nE\n") == 2
    assert unanswered("## Exercises\n\n### Exercise 1\n\n#### Hints\n\nh\n") == 1
    assert unanswered("## Summary\n") == 0
