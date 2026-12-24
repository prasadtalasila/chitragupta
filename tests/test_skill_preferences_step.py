import pytest

from tests.skill_text import REPO_ROOT, collapsed
from tests.test_skill_harness_copies import ROOTS, folder

SKILLS = (
    "survey-writer",
    "textbook-chapter-writer",
    "thesis-chapter-writer",
    "tutorial-writer",
    "deep-research",
)
RULES = (
    "under `Preferences`. The writing standards win over them, and "
    "none of them supports a claim. Its other lines ask nothing of you: a finding not reported is "
    "still a fault, and a proposal is the user's to answer."
)
STEP = (
    "`## Measured` ranges, `## Observed` and `## Conflicts` are the fields it uses. "
    'Then run `python -m chitragupta.draft preferences list` and follow each "Write" and '
    f'"Leave out" line it prints {RULES}'
)
REVISER_COMMANDS = (
    '--label "<one phrase, e.g. what the user asked for>" '
    "python -m chitragupta.draft preferences list ```"
)
REVISER_STEP = f'Follow each "Write" and "Leave out" line the list prints {RULES} If the dossier'
DONE = "`dossier style --check` has run"


def _text(harness, name):
    return collapsed((folder(harness, name) / "SKILL.md").read_text(encoding="utf-8"))


@pytest.mark.parametrize("harness", sorted(ROOTS))
@pytest.mark.parametrize("name", SKILLS)
def test_the_step_that_reads_the_dossier_lists_the_preferences(name, harness):
    text = _text(harness, name)
    assert text.count(STEP) == 1
    _done_when_names_the_list(text)


@pytest.mark.parametrize("harness", sorted(ROOTS))
def test_the_draft_reviser_lists_them_in_the_block_that_marks_the_revision(harness):
    text = _text(harness, "draft-reviser")
    assert text.count(REVISER_COMMANDS) == 1
    assert text.count(REVISER_STEP) == 1
    _done_when_names_the_list(text)


def _done_when_names_the_list(text):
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


def test_the_section_writers_own_file_names_the_lines_it_is_given():
    text = (REPO_ROOT / ".claude" / "agents" / "deep-research-writer.md").read_text(
        encoding="utf-8"
    )
    given = collapsed(text[text.index("## Input") : text.index("## Writing standards")])
    assert 'The "Write" and "Leave out" lines, if any' in given
    assert "The writing standards win over them, and none of them supports a claim." in given
