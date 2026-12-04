import pytest

from tests.conftest import REPO_ROOT

GENRE_STEPS = REPO_ROOT / ".claude" / "skills-common" / "references" / "genre-steps.md"
REVISERS = [
    REPO_ROOT / ".claude" / "skills" / "draft-reviser" / "SKILL.md",
    REPO_ROOT / ".agents" / "skills" / "draft-reviser" / "SKILL.md",
    REPO_ROOT / ".opencode" / "skills" / "draft-reviser-opencode" / "SKILL.md",
]


def _paragraph(path, field):
    text = path.read_text(encoding="utf-8")
    return next(block for block in text.split("\n\n") if field in block)


def test_the_genre_steps_record_each_pick_as_a_quote_in_its_own_words():
    said = " ".join(_paragraph(GENRE_STEPS, "`picks:`").split())
    assert "`evidence.md`" in said and "`quote:` is that span verbatim" in said
    assert "Never write `outline.md`" in said


@pytest.mark.parametrize("path", REVISERS, ids=lambda path: path.parts[-3])
def test_draft_reviser_names_the_field_in_the_step_that_reads_it(path):
    said = " ".join(_paragraph(path, "`picks:`").split())
    assert "`evidence.md`" in said and "`quote:` verbatim" in said
    assert "ask where it goes" in said


@pytest.mark.parametrize("path", [GENRE_STEPS, *REVISERS], ids=lambda path: path.parts[-3])
def test_no_skill_text_names_an_issue_or_a_pull_request(path):
    assert "#1272" not in path.read_text(encoding="utf-8")
