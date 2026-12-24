import pytest

from tests.skill_text import collapsed
from tests.test_skill_harness_copies import ROOTS, folder

SKILLS = (
    "survey-writer",
    "textbook-chapter-writer",
    "thesis-chapter-writer",
    "tutorial-writer",
    "deep-research",
    "draft-reviser",
)
STEP = (
    "`## Measured` ranges, `## Observed` and `## Conflicts` are the fields it uses. "
    'Then run `python -m chitragupta.draft preferences list` and follow each "Write" and '
    '"Leave out" line it prints under `Preferences`. The writing standards win over them, and '
    "none of them supports a claim. Leave its proposals to the user."
)
DONE = "`dossier style --check` has run"


def _text(harness, name):
    return collapsed((folder(harness, name) / "SKILL.md").read_text(encoding="utf-8"))


@pytest.mark.parametrize("harness", sorted(ROOTS))
@pytest.mark.parametrize("name", SKILLS)
def test_the_step_that_reads_the_dossier_lists_the_preferences(name, harness):
    text = _text(harness, name)
    assert text.count(STEP) == 1
    done = text[: text.index(DONE)].rindex("Done when")
    end = text.index(".", text.index(DONE))
    assert "and the preferences are listed" in text[done:end]


@pytest.mark.parametrize("harness", sorted(ROOTS))
def test_each_deep_research_writer_is_given_the_lines(harness):
    text = _text(harness, "deep-research")
    brief = text[text.index("dispatch `deep-research-writer` subagents") :]
    given = brief[: brief.index("stands in for the evidence")]
    assert 'the "Write" and "Leave out" lines, which the writing standards win over' in given


@pytest.mark.parametrize("harness", sorted(ROOTS))
def test_the_corpus_reviser_takes_the_step_from_the_draft_reviser(harness):
    text = _text(harness, "corpus-reviser")
    assert "## The loop`, steps 1 through 7, unchanged except for the two steps below" in text
