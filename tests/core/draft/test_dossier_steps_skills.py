import re

import pytest

from chitragupta.core.draft.dossier import GENRES
from chitragupta.core.draft.dossier._steps_table import (
    AGENDA_SKILL,
    SKILLS,
    STAGES,
    TABLES,
    TaskSpec,
)
from tests.conftest import REPO_ROOT

SKILLS_DIR = REPO_ROOT / ".claude" / "skills"
COMMON = re.compile(r"\.claude/skills-common/references/[a-z-]+\.md")
NUMBERED = re.compile(r"^(\d+[a-z]?)\. \*\*", re.MULTILINE)
PHASE = re.compile(r"^## Phase (\d+)", re.MULTILINE)


def skill_text(skill: str) -> str:
    text = (SKILLS_DIR / skill / "SKILL.md").read_text(encoding="utf-8")
    named = sorted(set(COMMON.findall(text)))
    return "\n".join([text, *((REPO_ROOT / path).read_text(encoding="utf-8") for path in named)])


def skill_steps(genre: str) -> set[str]:
    text = (SKILLS_DIR / SKILLS[genre] / "SKILL.md").read_text(encoding="utf-8")
    return set((PHASE if genre == "deep-research" else NUMBERED).findall(text))


def tasks(genre: str) -> list[TaskSpec]:
    return list(TABLES[genre])


def test_every_genre_but_the_research_paper_has_a_table():
    assert sorted(TABLES) == sorted(genre for genre in GENRES if genre != "research-paper")
    assert sorted(SKILLS) == sorted(TABLES)


@pytest.mark.parametrize("genre", sorted(TABLES))
def test_every_numbered_step_is_named_by_a_task(genre):
    named = {step for task in tasks(genre) for step in task.steps}
    assert skill_steps(genre) - named == set()


@pytest.mark.parametrize("genre", sorted(TABLES))
def test_every_task_names_only_steps_the_skill_has(genre):
    named = {step for task in tasks(genre) for step in task.steps}
    assert named - skill_steps(genre) == set()


@pytest.mark.parametrize("genre", sorted(TABLES))
def test_only_the_agenda_task_names_no_step(genre):
    assert [task.id for task in tasks(genre) if not task.steps] == ["agenda"]


@pytest.mark.parametrize("genre", sorted(TABLES))
def test_every_command_is_in_the_skill_or_a_reference_it_names(genre):
    for task in tasks(genre):
        text = skill_text(AGENDA_SKILL if task.rule == "agenda" else SKILLS[genre])
        for command in task.commands:
            assert f"python -m chitragupta.{command}" in text, (task.id, command)


@pytest.mark.parametrize("genre", sorted(TABLES))
def test_the_stages_are_the_six_in_order_and_each_has_a_task_that_records(genre):
    order = [task.stage for task in tasks(genre)]
    assert sorted(set(order), key=order.index) == [stage for stage, _ in STAGES]
    assert order == sorted(order, key=[stage for stage, _ in STAGES].index)
    for stage, _ in STAGES:
        rules = {task.rule for task in tasks(genre) if task.stage == stage}
        assert rules - {"unrecorded"}, stage


@pytest.mark.parametrize("genre", sorted(TABLES))
def test_task_ids_are_unique_within_a_genre(genre):
    ids = [task.id for task in tasks(genre)]
    assert len(ids) == len(set(ids))


def test_a_step_missing_from_the_table_is_caught(monkeypatch):
    survey = tuple(task for task in TABLES["survey"] if task.id != "steering")
    monkeypatch.setitem(TABLES, "survey", survey)
    named = {step for task in tasks("survey") for step in task.steps}
    assert skill_steps("survey") - named == {"14"}
