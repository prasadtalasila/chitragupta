import re

import pytest

from chitragupta.core import config, init
from chitragupta.core.agent_layout import terminal_layout
from chitragupta.core.draft.dossier._card import with_card
from chitragupta.core.policy import scope
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.decide import decide
from chitragupta.core.profile import HEADINGS
from chitragupta.core.profile.cards import DRAFT_READER
from tests.skill_text import REPO_ROOT, collapsed
from tests.test_skill_harness_copies import ROOTS, folder

CARD = ".claude/skills-common/references/writing-for-a-card.md"
STEPS = ".claude/skills-common/references/genre-steps.md"
CRITIQUE = ".claude/skills-common/references/critique.md"
GENRES = (
    "survey-writer",
    "textbook-chapter-writer",
    "thesis-chapter-writer",
    "tutorial-writer",
    "deep-research",
    "skeleton-writer",
)
DIRECT = (
    "draft-reviser",
    "corpus-reviser",
    "agenda-reviser",
    "skeleton-expander",
    "section-feedback",
)
LINE = "`- card:` line"

harnesses = pytest.mark.parametrize("harness", sorted(ROOTS))


def skill(harness, name):
    return collapsed((folder(harness, name) / "SKILL.md").read_text(encoding="utf-8"))


def shared(path):
    return (REPO_ROOT / path).read_text(encoding="utf-8")


def opening_step():
    return collapsed(shared(STEPS).split("## 3. ", 1)[1].split("\n## ", 1)[0])


@harnesses
@pytest.mark.parametrize("name", GENRES)
def test_a_genre_skill_opens_the_step_that_names_the_card_file(name, harness):
    assert re.search(rf"`{re.escape(STEPS)}` (?:§2 and )?§3", skill(harness, name))
    assert f"If there is one, read `{CARD}` now" in opening_step()


def test_the_opening_step_says_a_digest_does_not_use_the_card():
    assert "A verbatim digest keeps its papers' words" in opening_step()
    assert "`- genre: digest`" in shared(CARD)


@harnesses
@pytest.mark.parametrize("name", DIRECT)
def test_each_other_skill_names_the_card_file_once_with_its_condition(name, harness):
    said = skill(harness, name)
    assert said.count(CARD) == 1
    at = said.index(CARD)
    near = said[at - 80 : at + len(CARD) + 50]
    assert LINE in near and "`scope.md`" in near and re.search(r"\b[Ii]f\b", near)


def test_the_critique_keeps_to_the_card():
    assert f"If `scope.md` has a {LINE}, keep to `{CARD}`" in collapsed(shared(CRITIQUE))


@harnesses
def test_each_section_writer_is_given_the_scope_that_names_the_card(harness):
    brief = skill(harness, "deep-research").split("dispatch `deep-research-writer` subagents", 1)[1]
    given = brief.split("stands in for the evidence", 1)[0]
    assert f"the path of `scope.md` as `CARD` if it has a {LINE}" in given
    agent = collapsed(shared(".claude/agents/deep-research-writer.md"))
    taken = agent[agent.index("## Input") : agent.index("## Writing standards")]
    assert "- `CARD`, if given" in taken and f"Read `{CARD}` and follow it" in taken


@harnesses
def test_a_read_through_takes_the_named_card_then_the_drafts_then_its_own_reader(harness):
    step = skill(harness, "reader-read-through").split("## 1. ", 1)[1].split("## 2. ", 1)[0]
    order = ("if the user named one", f"on the {LINE} of `scope.md`", f"`{DRAFT_READER}`")
    places = [step.index(words) for words in order]
    assert places == sorted(places)
    assert "With no such line, or if that card is not in the list or has problems there" in step


@harnesses
def test_the_read_through_message_does_not_say_how_the_draft_was_made(harness):
    message = skill(harness, "reader-read-through").split("```text", 1)[1].split("```", 1)[0]
    assert "- card:" not in message and "writing-for-a-card.md" not in message


def test_the_card_file_names_only_headings_a_card_has():
    named = set(re.findall(r"`## ([^`]+)`", shared(CARD)))
    assert named == set(HEADINGS)


def test_the_line_the_skills_look_for_is_the_line_that_is_recorded():
    assert "- card: mine" in with_card("# Scope\n\n- language: en-GB\n", "mine").splitlines()


def commands():
    block = re.search(r"```bash\n(.*?)```", shared(CARD), re.S).group(1)
    return [line.strip().replace("<name>", "ece-me") for line in block.splitlines() if line.strip()]


def test_an_agent_may_run_each_command_the_card_file_gives(isolated_config):
    layout = terminal_layout(config.CONTENT_DIR.parent)
    assert len(commands()) == 2
    for command in commands():
        for each in (scope.READ, scope.TERMINAL):
            assert decide(Command(command), each, layout).verdict == "allow", command


def test_no_skill_tells_an_agent_to_set_the_card():
    texts = [p for root in ROOTS.values() for p in root.glob("*/SKILL.md")]
    texts += (REPO_ROOT / ".claude" / "skills-common").rglob("*.md")
    assert [p for p in texts if "set-card" in p.read_text(encoding="utf-8")] == []


def test_a_new_project_gets_the_card_file(tmp_path):
    init.scaffold(tmp_path / "project")
    found = (tmp_path / "project" / CARD).read_text(encoding="utf-8")
    assert found.replace("python -P -m", "python -m") == shared(CARD)


def test_the_known_words_are_those_of_every_part_as_the_other_texts_say():
    said = collapsed(shared(CARD))
    assert "The words in the `###` parts under `## Reader` in `scope.md` are known too" in said
    assert "so use them without explaining them" in opening_step()
