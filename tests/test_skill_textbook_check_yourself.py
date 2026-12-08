import re

import pytest

from tests.skill_text import REPO_ROOT, collapsed

COPIES = (
    ".claude/skills/textbook-chapter-writer/SKILL.md",
    ".agents/skills/textbook-chapter-writer/SKILL.md",
    ".opencode/skills/textbook-chapter-writer-opencode/SKILL.md",
)
REFERENCE = ".claude/skills/textbook-chapter-writer/references/check-yourself.md"
GENRE = "docs/writing-standards/genres/textbook-chapter.md"


def read(path: str) -> str:
    return collapsed((REPO_ROOT / path).read_text(encoding="utf-8"))


def step(text: str, number: int) -> str:
    found = re.search(rf"(?:^| ){number}\. (\*\*.*?)(?= {number + 1}\. \*\*|$)", text)
    assert found, number
    return found.group(1)


@pytest.mark.parametrize("path", COPIES)
def test_step_8_writes_the_check_yourself_blocks(path):
    body = step(read(path), 8)
    assert body.startswith("**Check yourself blocks.**")
    assert REFERENCE in body
    assert "::: {.check}" in body
    assert "SectionNoCheck" in body
    assert "Done when" in body


@pytest.mark.parametrize("path", COPIES)
def test_the_later_steps_moved_down_by_one(path):
    text = read(path)
    assert step(text, 7).startswith("**Add a figure")
    assert step(text, 9).startswith("**Close the loop.**")
    assert step(text, 10).startswith("**Read it once as the student.**")
    assert step(text, 13).startswith("**Never write a citekey")
    assert step(text, 19).startswith("**Stamp the draft fingerprint, then present.**")
    assert " 20. **" not in text


@pytest.mark.parametrize("path", COPIES)
def test_references_to_other_steps_follow_the_renumbering(path):
    text = read(path)
    assert "as step 13 does" in text
    assert "not a repeat of step 11" in text
    assert "step 12 does" not in text


def test_the_reference_states_the_block_and_its_rules():
    raw = (REPO_ROOT / REFERENCE).read_text(encoding="utf-8")
    text = collapsed(raw)
    assert "::: {.check}" in text
    assert "**Check yourself.**" in text
    assert "*Answer: (" in text
    assert "rebutted by a sentence in the same section" in text
    assert "never a joke" in text
    assert "cites nothing" in text
    assert "a blank line between options" in text
    assert "(a) A: forty sensors and a faithful replica is more of a twin.\n\n(b)" in raw
    for apparatus in ("Before You Start", "Summary", "Exercises", "Glossary", "References"):
        assert apparatus in text
    assert "Teaching Tech Together" in text
    assert "Lesson Development Training" in text


def test_the_genre_page_names_the_block():
    text = read(GENRE)
    assert "Check yourself" in text
    assert "SectionNoCheck" in text
