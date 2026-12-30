import pytest

from chitragupta.core.draft.carry import CarryRefused, outline
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.draft.carry.undo import undo_carry
from chitragupta.core.draft.dossier._glossary import glossary_entries
from chitragupta.core.draft.dossier.known_words import mark_known
from tests.core.draft.carry.conftest import READ_TIME, extend

TWO = "2. Keeping the twin true"
FIVE = "5. Gaps"
FOUR = "4. Integrating with everything else"


def _scope(sample, draft):
    return sample.dossier(draft) / "scope.md"


def _written(plan, path):
    return plan.writes[path].decode("utf-8")


def _replace(path, old, new):
    path.write_text(
        path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8", newline="\n"
    )


def test_a_used_term_is_appended_byte_for_byte_and_a_held_one_differing_warns(sample, elsewhere):
    extend(sample)
    _replace(_scope(sample, elsewhere), "genre: textbook-chapter", "genre: survey")
    plan = plan_carry(sample.survey, elsewhere, Request(section=FIVE))
    scope = _scope(sample, elsewhere)
    assert _written(plan, scope) == scope.read_text(encoding="utf-8") + READ_TIME
    assert plan.glossary == ["Read time (RT)"]
    assert any("own glossary definition of Staleness" in w for w in plan.warnings)
    assert "Glossary terms: Read time (RT)." in "".join(plan.appends.values())
    assert not any("SectionNoCheck" in item for item in plan.checklist)


def test_the_words_each_reader_knows_stay_with_their_own_draft(sample, elsewhere):
    extend(sample)
    mark_known(sample.survey, "ece-me", "broker", "It reads from a broker.", False)
    mark_known(elsewhere, "ece-me", "load", "A load.", False)
    plan = plan_carry(sample.survey, elsewhere, Request(section=FIVE))
    scope = _scope(sample, elsewhere)
    assert _written(plan, scope) == scope.read_text(encoding="utf-8") + READ_TIME
    assert "- load\n  > A load.\n" in _written(plan, scope)
    assert "broker" not in _written(plan, scope)


def test_the_abbreviation_alone_matches_and_a_textbook_target_gets_a_checklist_line(sample):
    extend(sample)
    _replace(sample.survey, "the Read time (RT) matters", "RT matters")
    _replace(sample.dossier(sample.survey) / "math.md", "**Read time (RT)**", "read time")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FIVE))
    assert plan.glossary == ["Read time (RT)"]
    assert any("SectionNoCheck" in item for item in plan.checklist)


def test_a_symbols_link_pulls_its_term_and_a_same_definition_is_quiet(sample, elsewhere):
    extend(sample)
    _replace(sample.survey, "the Read time (RT) matters", "it matters")
    _replace(
        _scope(sample, elsewhere),
        "- **Staleness** -- the age of a reading at the moment it is used.",
        "- **staleness** -- the age of a twin's newest\n  synchronised value.",
    )
    plan = plan_carry(sample.survey, elsewhere, Request(section=FIVE))
    assert plan.glossary == ["Read time (RT)"]
    assert not any("glossary definition" in w for w in plan.warnings)


def test_a_target_glossary_without_bullets_or_heading_takes_the_term(sample, elsewhere):
    extend(sample)
    scope = _scope(sample, elsewhere)
    text = scope.read_text(encoding="utf-8")
    head = text[: text.index("## Glossary")]
    scope.write_text(head + "## Glossary\n", encoding="utf-8", newline="\n")
    plan = plan_carry(sample.survey, elsewhere, Request(section=FIVE))
    assert "## Glossary\n\n- **Staleness** -- the age" in _written(plan, scope)
    scope.write_text(head.rstrip("\n"), encoding="utf-8", newline="\n")
    plan = plan_carry(sample.survey, elsewhere, Request(section=FIVE))
    assert _written(plan, scope).startswith(head.rstrip("\n") + "\n\n## Glossary\n\n- **")


def test_a_last_bullet_without_a_newline_is_ended_before_the_term(sample, elsewhere):
    extend(sample)
    scope = _scope(sample, elsewhere)
    scope.write_text(scope.read_text(encoding="utf-8").rstrip("\n"), encoding="utf-8", newline="\n")
    plan = plan_carry(sample.survey, elsewhere, Request(section=FIVE))
    assert _written(plan, scope).endswith("  tolerates.\n" + READ_TIME)


TERMS = ["Staleness", "Read time (RT)"]
HEAD = "# Scope\n\n- genre: survey\n\n"
OLD = "- **Old** -- a word"
COMMENTED = {
    "a commented heading": (HEAD + "<!--\n## Glossary\n\nold\n-->\n", []),
    "a commented heading above a real one": (
        HEAD + "<!--\n## Glossary\n-->\n\n## Glossary\n\n## Reader\n\nA student.\n",
        [],
    ),
    "a comment beside the heading": (HEAD + "## Glossary <!-- terms -->\n", []),
    "a comment that starts beside the heading": (HEAD + "## Glossary <!-- terms\nmore\n-->\n", []),
    "a comment that starts in the last bullet": (
        HEAD + f"## Glossary\n\n{OLD} <!-- why\nmore -->\n\n## Reader\n\nA student.\n",
        ["Old"],
    ),
    "two comments that touch": (
        HEAD + f"## Glossary\n\n{OLD} <!-- why\nmore --> <!-- and\nmore -->\n",
        ["Old"],
    ),
    "a comment under the last bullet": (
        HEAD + f"## Glossary\n\n{OLD}\n<!-- why\nmore -->\n",
        ["Old"],
    ),
    "a comment that ends the file": (HEAD + f"## Glossary\n\n{OLD} <!-- why\nmore -->", ["Old"]),
}


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
@pytest.mark.parametrize("shape", COMMENTED)
def test_a_term_is_never_put_inside_a_comment_and_undo_gives_the_bytes_back(
    sample, elsewhere, shape, ending
):
    extend(sample)
    text, held = COMMENTED[shape]
    before = text.replace("\n", ending).encode("utf-8")
    scope = _scope(sample, elsewhere)
    scope.write_bytes(before)
    applied = apply_carry(plan_carry(sample.survey, elsewhere, Request(section=FIVE)))
    assert [entry.term for entry in glossary_entries(elsewhere)] == [*held, *TERMS]
    written = scope.read_bytes()
    assert written.count(b"\r\n") == (written.count(b"\n") if ending == "\r\n" else 0)
    undo_carry(elsewhere, applied["carry"])
    assert scope.read_bytes() == before


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_a_term_is_carried_with_the_whole_comment_it_starts(sample, elsewhere, ending):
    extend(sample)
    bullet = "- **Read time (RT)** -- the moment of use <!-- as in\nthe manual -->\n"
    source = _scope(sample, sample.survey)
    text = source.read_text(encoding="utf-8").replace(READ_TIME, bullet)
    source.write_bytes(text.replace("\n", ending).encode("utf-8"))
    before = (HEAD + "## Glossary\n\n## Reader\n\nA student. <!-- 2nd year -->\n").replace(
        "\n", ending
    )
    scope = _scope(sample, elsewhere)
    scope.write_bytes(before.encode("utf-8"))
    applied = apply_carry(plan_carry(sample.survey, elsewhere, Request(section=FIVE)))
    assert bullet.replace("\n", ending).encode("utf-8") in scope.read_bytes()
    assert [entry.term for entry in glossary_entries(elsewhere)] == TERMS
    undo_carry(elsewhere, applied["carry"])
    assert scope.read_bytes() == before.encode("utf-8")


def test_a_term_an_older_carry_left_in_a_comment_is_added_outside_it(sample, elsewhere):
    extend(sample)
    scope = _scope(sample, elsewhere)
    left = "<!--\n## Glossary\n\n" + READ_TIME + "-->\n"
    scope.write_bytes((HEAD + left).encode("utf-8"))
    apply_carry(plan_carry(sample.survey, elsewhere, Request(section=FIVE)))
    assert scope.read_bytes().startswith((HEAD + left).encode("utf-8"))
    assert [entry.term for entry in glossary_entries(elsewhere)] == TERMS


def test_a_move_lists_a_term_the_source_no_longer_uses_and_keeps_it(sample):
    extend(sample)
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FIVE, move=True))
    assert _scope(sample, sample.survey) not in plan.writes
    assert (
        "Glossary term Read time (RT) is no longer used in the source; its glossary keeps it."
        in plan.checklist
    )


OUTLINE = (
    "# Outline\n\n<!-- ## 4. Integrating with everything else -->\n\n"
    "## 3. Using the state stream\n\nbrief: analytics\n\n"
    "## 4. Integrating with everything else\n\nbrief: integration\nqueries:\n- registry\n\n"
    "## 5. Gaps\n\nbrief: gaps\n"
)


def _outlines(sample, target_text):
    (sample.dossier(sample.survey) / "outline.md").write_text(
        OUTLINE, encoding="utf-8", newline="\n"
    )
    if target_text is not None:
        (sample.dossier(sample.chapter) / "outline.md").write_text(
            target_text, encoding="utf-8", newline="\n"
        )


def test_an_outline_entry_is_appended_and_a_move_takes_it_out_of_the_source(sample):
    _outlines(sample, "# Outline\n\n## Summary\n\nbrief: wrap up\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR, move=True))
    target = _written(plan, sample.dossier(sample.chapter) / "outline.md")
    assert target == (
        "# Outline\n\n## Summary\n\nbrief: wrap up\n\n"
        "## 4. Integrating with everything else\n\nbrief: integration\nqueries:\n- registry\n"
    )
    assert plan.outline == [FOUR]
    source = _written(plan, sample.dossier(sample.survey) / "outline.md")
    assert source == OUTLINE.replace(
        "## 4. Integrating with everything else\n\nbrief: integration\nqueries:\n- registry\n\n", ""
    )


def test_a_target_entry_is_kept_and_a_target_without_an_outline_gets_none(sample):
    _outlines(sample, "## 4. Integrating with everything else\n\nbrief: mine\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert sample.dossier(sample.chapter) / "outline.md" not in plan.writes
    assert any("its own entry for" in w for w in plan.warnings)
    (sample.dossier(sample.chapter) / "outline.md").unlink()
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert "The target has no outline.md, so no outline entry is carried." in plan.warnings
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert plan.outline == [] and not any("outline" in w for w in plan.warnings)


def test_a_symlinked_outline_in_the_target_is_refused(sample, tmp_path):
    outside = tmp_path / "outline.md"
    outside.write_text("## Other\n\nbrief: x\n", encoding="utf-8", newline="\n")
    _outlines(sample, None)
    (sample.dossier(sample.chapter) / "outline.md").symlink_to(outside)
    with pytest.raises(CarryRefused, match="symlink"):
        plan_carry(sample.survey, sample.chapter, Request(section=FOUR))


def test_a_title_the_carried_text_repeats_appends_its_outline_entry_once(sample):
    _outlines(sample, "# Outline\n\n## Summary\n\nbrief: wrap up\n")
    text = f"## {FOUR}\n\nOne.\n\n### {FIVE}\n\nTwo.\n\n### {FIVE}\n\nThree.\n"
    edit = outline.target_edit(text, sample.survey, sample.chapter)
    written = edit.files[sample.dossier(sample.chapter) / "outline.md"]
    assert edit.entries == [FOUR, FIVE]
    assert written.count(f"## {FIVE}\n") == 1


@pytest.mark.parametrize(
    "target_text", [None, "## 4. Integrating with everything else\n\nbrief: x\n"]
)
def test_a_move_keeps_the_source_entry_nothing_carried(sample, target_text):
    _outlines(sample, target_text)
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR, move=True))
    assert plan.outline == []
    assert sample.dossier(sample.survey) / "outline.md" not in plan.writes
