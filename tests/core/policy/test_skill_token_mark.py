import re

import pytest

from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.terminal import answer
from tests.test_skill_harness_copies import ROOTS, folder

MARKED = (
    "survey-writer",
    "draft-reviser",
    "deep-research",
    "review-digest",
    "textbook-chapter-writer",
    "thesis-chapter-writer",
    "tutorial-writer",
    "corpus-reviser",
    "agenda-reviser",
    "book-assembler",
    "skeleton-writer",
    "skeleton-expander",
)
HARNESSES = ("claude", "codex", "opencode")
FENCE = re.compile(r"^( *)```bash\n(.*?)^\1```\n(.*?)(?=^ *```|^#|^ *\d+\. \*\*|\Z)", re.M | re.S)
BOOK_MARK = "tokens mark content/rendered/"
PLACES = {"<path>": "rag/a.md", "<slug>": "a", "<topic>/<name>": "rag/a", "<book>": "rag"}


def _closing(name, root):
    text = (folder(root, name) / "SKILL.md").read_text(encoding="utf-8")
    found = [m for m in FENCE.finditer(text) if "tokens mark" in m.group(2)]
    assert len(found) == 1
    lines = [line.strip() for line in found[0].group(2).splitlines() if line.strip()]
    return lines, found[0].group(3)


def _concrete(line):
    for place, value in PLACES.items():
        line = line.replace(place, value)
    return line


@pytest.mark.parametrize("root", ROOTS)
@pytest.mark.parametrize("name", MARKED)
def test_the_mark_closes_a_block_and_is_not_run_together(name, root):
    lines, after = _closing(name, root)
    assert lines[-1].startswith("python -m chitragupta.draft tokens mark ")
    assert len(lines) == 2
    assert "together" not in after
    assert "own command" in after


@pytest.mark.parametrize("harness", HARNESSES)
@pytest.mark.parametrize("root", ROOTS)
@pytest.mark.parametrize("name", MARKED)
def test_each_closing_line_alone_passes_the_terminal_policy(layout, name, root, harness):
    lines, _ = _closing(name, root)
    for line in lines:
        got = answer([Command(_concrete(line))], harness, {}, layout)
        if BOOK_MARK in line:
            assert got.reason == "outside_scope"
            assert got.verdict == ("ask" if harness == "claude" else "pass")
            continue
        assert got.verdict in ("allow", "pass"), (line, got)
        assert got.reason == "listed", (line, got)


@pytest.mark.parametrize("joint", ["; ", " && "])
@pytest.mark.parametrize("harness", HARNESSES)
def test_the_stamp_and_mark_joined_get_the_answer_each_gets_alone(layout, harness, joint):
    lines, _ = _closing("draft-reviser", harness)
    lines = [_concrete(line) for line in lines]
    assert "dossier stamp" in lines[0]
    joined = answer([Command(joint.join(lines))], harness, {}, layout)
    alone = answer([Command(lines[-1])], harness, {}, layout)
    assert (joined.verdict, joined.reason) == (alone.verdict, alone.reason)
