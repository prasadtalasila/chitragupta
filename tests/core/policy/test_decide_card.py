from dataclasses import replace

import pytest

from chitragupta.core import config
from chitragupta.core.agent_layout import terminal_layout
from chitragupta.core.policy import new_card
from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.core.policy.codex_calls import actions as codex_actions
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, TERMINAL, Scope
from chitragupta.core.policy.several import decide_all
from chitragupta.core.policy.terminal import answer
from chitragupta.core.profile import cards
from tests.kits.links import linked

FOLDER = "content/profiles/readers/cards"
MINE = f"{FOLDER}/civil-engineers.md"


@pytest.fixture
def project(layout, tmp_path):
    samples = tmp_path / "package" / "cards"
    samples.mkdir(parents=True)
    (samples / "ece.md").write_text("# ECE\n", encoding="utf-8")
    folder = layout.content / "profiles" / "readers" / "cards"
    folder.mkdir(parents=True)
    return replace(layout, reader_cards=folder, sample_cards=samples)


def verdict(project, path, scope=TERMINAL):
    return decide(WriteFile(path), scope, project).verdict


@pytest.mark.parametrize(
    "path", [MINE, f"./{MINE}", f"{FOLDER}/../cards/a1.md", f"{FOLDER}/{'a' * 40}.md"]
)
def test_a_new_card_is_saved_without_asking_in_a_terminal(project, path):
    decided = decide(WriteFile(path), TERMINAL, project)
    assert (decided.verdict, decided.reason) == ("allow", "listed")
    assert verdict(project, str(project.root / path)) == "allow"


def test_a_first_card_needs_no_folder(project):
    project.reader_cards.rmdir()
    assert verdict(project, MINE) == "allow"


@pytest.mark.parametrize("scope", [READ, Scope("content/drafts/rag/survey.md")])
def test_the_webapp_asks_about_a_new_card(project, scope):
    assert verdict(project, MINE, scope) == "ask"


def test_a_card_that_is_there_is_asked_about_as_soon_as_it_is(project):
    assert verdict(project, MINE) == "allow"
    (project.root / MINE).write_text("# Mine\n", encoding="utf-8")
    assert verdict(project, MINE) == "ask"
    (project.root / MINE).unlink()
    (project.root / MINE).mkdir()
    assert verdict(project, MINE) == "ask"


@pytest.mark.parametrize(
    "path",
    [
        f"{FOLDER}/ece.md",
        f"{FOLDER}/Civil.md",
        f"{FOLDER}/civil_engineers.md",
        f"{FOLDER}/civil--engineers.md",
        f"{FOLDER}/-civil.md",
        f"{FOLDER}/{'a' * 41}.md",
        f"{FOLDER}/civil.md\n",
        f"{FOLDER}/civil.txt",
        f"{FOLDER}/civil",
        f"{FOLDER}/.md",
        f"{FOLDER}/sub/civil.md",
        "content/profiles/readers/civil.md",
        "content/profiles/writers/cards/civil.md",
        "content/profiles/readers/cards.md",
        "profiles/readers/cards/civil.md",
    ],
)
def test_no_other_name_or_folder_is_written_without_asking(project, path):
    assert verdict(project, path) == "ask"


@pytest.mark.parametrize("target", ["notes.md", f"{FOLDER}/other-name.md"])
def test_a_link_with_a_cards_name_is_asked_about_even_when_it_leads_nowhere(project, target):
    linked(project.root / MINE, project.root / target)
    assert verdict(project, MINE) == "ask"


@pytest.mark.parametrize("part", ["cards", "readers", "profiles"])
def test_a_card_folder_that_is_a_link_is_asked_about(project, tmp_path, part):
    folder = next(
        p for p in (project.reader_cards, *project.reader_cards.parents) if p.name == part
    )
    moved = tmp_path / "moved"
    folder.rename(moved)
    linked(folder, moved)
    assert verdict(project, MINE) == "ask"


def test_a_shell_line_that_writes_a_card_asks(project):
    assert decide(Command(f"touch {MINE}"), TERMINAL, project).verdict == "ask"
    copied = Command("python -m chitragupta.profile card copy ece civil-engineers")
    assert decide(copied, TERMINAL, project).verdict == "ask"


def test_a_patch_that_adds_a_card_and_another_file_asks(project):
    found = codex_actions(
        "apply_patch", {"command": f"*** Begin Patch\n*** Add File: {MINE}\n+x\n*** Add File: x.md"}
    )
    assert decide_all(found[:1], TERMINAL, project).verdict == "allow"
    assert decide_all(found, TERMINAL, project).verdict == "ask"


@pytest.mark.parametrize(
    ("harness", "new", "there"),
    [("claude", "allow", "ask"), ("codex", "pass", "pass"), ("opencode", "pass", "pass")],
)
def test_only_claude_code_is_told_whether_to_ask(project, harness, new, there):
    def told():
        return answer([WriteFile(MINE)], harness, {}, project).verdict

    assert told() == new
    (project.root / MINE).write_text("# Mine\n", encoding="utf-8")
    assert told() == there


def test_a_layout_without_the_folders_asks(layout):
    assert verdict(layout, MINE) == "ask"


def test_the_terminals_layout_names_both_folders(isolated_config, tmp_path):
    found = terminal_layout(tmp_path)
    assert (found.reader_cards, found.sample_cards) == (
        config.READER_CARDS_DIR,
        config.SAMPLE_CARDS_DIR,
    )
    assert decide(WriteFile(str(config.READER_CARDS_DIR / "ece.md")), TERMINAL, found).verdict == (
        "ask"
    )


@pytest.mark.parametrize(
    "name",
    ["a", "a-b", "a1-2b", "a" * 40, "a" * 41, "A", "a--b", "a-", "", "a_b", "a.b", "é"]
    + ["con", "nul", "aux", "prn", "com1", "lpt9", "com", "com10", "con-1", "console"],
)
def test_a_cards_name_is_judged_as_the_core_judges_it(name):
    assert new_card.can_name(name) is cards.STORE.can_name(name)


def test_the_drafts_own_reader_is_no_card_an_agent_may_save(project):
    assert new_card.DRAFT_READER == cards.DRAFT_READER
    assert not new_card.can_name(cards.DRAFT_READER)
    assert verdict(project, f"{FOLDER}/{cards.DRAFT_READER}.md") == "ask"
