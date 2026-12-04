import pytest

from chitragupta.core.draft.dossier._steps_table import TEXTBOOK
from tests.skill_text import REPO_ROOT, collapsed

COPIES = (
    ".claude/skills/textbook-chapter-writer/SKILL.md",
    ".agents/skills/textbook-chapter-writer/SKILL.md",
    ".opencode/skills/textbook-chapter-writer-opencode/SKILL.md",
)
REFERENCE = ".claude/skills/textbook-chapter-writer/references/textbook.md"
GENRE = "docs/writing-standards/genres/textbook-chapter.md"


def read(path: str) -> str:
    return collapsed((REPO_ROOT / path).read_text(encoding="utf-8"))


@pytest.mark.parametrize("path", COPIES)
def test_step_2_writes_the_background_and_nothing_else_opens_the_chapter(path):
    text = read(path)
    assert "2. **Write the Background**" in text
    assert "at most 150 words" in text
    assert (
        "Done when Before You Start holds Background then Learning Objectives, and nothing else."
        in text
    )
    assert "State scope and prerequisites" not in text


def test_the_reference_gives_the_background_rule_and_keeps_scope_in_the_dossier():
    text = read(REFERENCE)
    assert "Scope and prerequisites sit near the top" not in text
    assert "**Before You Start holds two parts: Background, then the objectives.**" in text
    assert "even though the chapter no longer prints them" in text


def test_the_genre_standard_overrides_core_section_3_and_rereads_for_it():
    text = read(GENRE)
    assert "## 🧭 Before You Start" in text
    assert "core §3 is met by Background plus Learning Objectives" in text
    assert "a Before You Start that holds anything but Background and" in text


def test_the_core_section_3_points_to_the_textbook_override():
    text = read("docs/WRITING-STANDARDS.md")
    assert "genres/textbook-chapter.md#-before-you-start" in text


def test_the_dossier_step_is_labelled_objectives_and_background():
    labels = {task.id: task.label for task in TEXTBOOK}
    assert labels["objectives"] == "Objectives and background"
