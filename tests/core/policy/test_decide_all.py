import os
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from chitragupta.core.policy import cards
from chitragupta.core.policy.actions import Command, Layout, Network, ReadFile, Tool, WriteFile
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, Scope
from chitragupta.core.policy.several import decide_all

DRAFT = Path("content", "drafts", "rag", "survey.md")
FIGURE = Path("content", "drafts", "rag", "figures", "flow.tex")
SCOPES = [READ, Scope(DRAFT.as_posix())]


@pytest.fixture
def layout(tmp_path):
    root = tmp_path / "project"
    content = root / "content"
    (content / "drafts" / "rag" / "figures").mkdir(parents=True)
    scope_dir = tmp_path / "chitragupta-webapp-k3j9x2"
    scope_dir.mkdir()
    codex_home = tmp_path / "codex" / "chitragupta-webapp" / "0123456789abcdef"
    codex_home.mkdir(parents=True)
    return Layout(
        root=root,
        content=content,
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=content / "ledger.sqlite",
        scope_dir=scope_dir,
        drafts=content / "drafts",
        dossiers=content / "dossiers",
        rendered=content / "rendered",
        review=content / "review",
        runtime_dir=tmp_path / "state" / "chitragupta" / "5f0c2a9e41b7d3a8",
        codex_home=codex_home,
    )


def _shape(decision):
    return decision.verdict, decision.reason


def _write(path):
    return WriteFile(str(path))


ONE = [
    Command("ls /elsewhere"),
    Command("python -m chitragupta.draft gate a.md"),
    Command("python -m chitragupta.draft spec sign dt --by Ann"),
    Command("curl x"),
    ReadFile(str(DRAFT)),
    ReadFile("CLAUDE.md"),
    WriteFile(str(DRAFT)),
    WriteFile("papers/a.pdf"),
    Network("WebSearch"),
    Tool("Agent"),
    Tool("Grep"),
]


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("action", ONE)
def test_one_action_gives_exactly_decides_answer(layout, scope, action):
    assert decide_all((action,), scope, layout) == decide(action, scope, layout)


def test_no_action_is_refused_by_raising(layout):
    with pytest.raises(ValueError):
        decide_all((), READ, layout)


@pytest.mark.parametrize("scope", SCOPES)
def test_any_deny_wins_and_the_first_in_order_is_given(layout, scope):
    actions = (
        _write(DRAFT),
        _write(Path("papers", "a.pdf")),
        _write(layout.runtime_dir / "x"),
    )
    decided = decide_all(actions, scope, layout)
    assert decided == decide(actions[1], scope, layout)
    assert _shape(decided) == ("deny", "protected")


def test_every_allow_allows(layout):
    actions = (ReadFile(str(DRAFT)), ReadFile("AGENTS.md"), Tool("Agent"))
    decided = decide_all(actions, READ, layout)
    assert decided == decide(actions[0], READ, layout)
    assert decided.answers == () and decided.grants == ()


def test_an_ask_takes_the_strongest_reason_and_every_asking_grant(layout):
    actions = (ReadFile(str(DRAFT)), _write(DRAFT), _write(FIGURE))
    decided = decide_all(actions, READ, layout)
    assert _shape(decided) == ("ask", "outside_scope")
    assert decided.grants == (
        ("write", str((layout.root / DRAFT).resolve())),
        ("write", str((layout.root / FIGURE).resolve())),
    )
    assert decided.grant is None
    assert decided.answers == ("once", "conversation", "deny")
    assert decided.message is None


def test_the_bound_drafts_files_together_allow(layout):
    actions = (ReadFile(str(DRAFT)), _write(DRAFT), _write(FIGURE))
    assert decide_all(actions, SCOPES[1], layout).verdict == "allow"


OTHER = Path("content", "drafts", "kg", "review.md")


@pytest.mark.parametrize(
    "scope, actions, reason, bind",
    [
        (READ, (_write(DRAFT), _write(DRAFT)), "first_write", DRAFT),
        (READ, (ReadFile("AGENTS.md"), _write(DRAFT)), "first_write", DRAFT),
        (SCOPES[1], (_write(OTHER), _write(OTHER)), "other_draft", OTHER),
        (SCOPES[1], (_write(DRAFT), _write(OTHER)), "outside_scope", None),
        (READ, (_write(DRAFT), _write(OTHER)), "outside_scope", None),
        (READ, (_write(DRAFT), Command("ls /elsewhere")), "outside_scope", None),
        (SCOPES[1], (_write(OTHER), _write(FIGURE.parent / "x.png")), "outside_scope", None),
    ],
)
def test_a_bind_is_joined_only_when_every_call_is_allowed_under_it(
    layout, scope, actions, reason, bind
):
    decided = decide_all(actions, scope, layout)
    assert (decided.verdict, decided.reason) == ("ask", reason)
    assert decided.bind == (None if bind is None else bind.as_posix())
    assert ("draft" in decided.answers) == (bind is not None)
    assert cards.why(reason, decided.bind, scope.draft) in decided.card
    if bind is not None:
        assert decide_all(actions, Scope(decided.bind), layout).verdict == "allow"


def test_one_asking_action_among_allows_keeps_its_grant(layout):
    actions = (ReadFile(str(DRAFT)), _write(FIGURE))
    decided = decide_all(actions, READ, layout)
    assert decided.grants == (("write", str((layout.root / FIGURE).resolve())),)
    assert decided.answers == ("once", "conversation", "deny")


def test_the_same_grant_twice_is_held_once(layout):
    decided = decide_all((_write(DRAFT), _write(layout.root / DRAFT)), READ, layout)
    assert decided.grants == (("write", str((layout.root / DRAFT).resolve())),)


@pytest.mark.parametrize(
    "actions, reason",
    [
        ((_write(DRAFT), ReadFile("/elsewhere/CLAUDE.md")), "read_outside"),
        ((ReadFile("/elsewhere/CLAUDE.md"), _write(DRAFT)), "read_outside"),
        ((Tool("Grep"), _write(DRAFT)), "unknown_tool"),
    ],
)
def test_an_asking_action_with_no_grant_leaves_the_set_with_none(layout, actions, reason):
    decided = decide_all(actions, READ, layout)
    assert _shape(decided) == ("ask", reason)
    assert decided.grants == () and decided.grant is None
    assert decided.answers == ("once", "deny")


def test_the_card_names_why_and_lists_every_path_with_its_verdict(layout):
    actions = (ReadFile(str(layout.root / DRAFT)), _write(FIGURE), Tool("Agent"))
    card = decide_all(actions, READ, layout).card
    assert card == cards.several(
        cards.WHY["outside_scope"],
        [
            (DRAFT.as_posix(), "allow"),
            (FIGURE.as_posix(), "ask"),
            ("Agent", "allow"),
        ],
    )
    assert cards.WHY["outside_scope"] in card
    assert f"`{FIGURE.as_posix()}`: asks" in card
    assert f"`{DRAFT.as_posix()}`: allowed" in card


def test_the_card_shows_a_path_outside_the_root_whole_and_a_line_as_given(layout, tmp_path):
    outside = tmp_path / "elsewhere.md"
    actions = (_write(outside), Command("ls /elsewhere"))
    card = decide_all(actions, READ, layout).card
    assert f"`{outside.resolve().as_posix()}`: asks" in card
    assert "`ls /elsewhere`: asks" in card


def test_several_actions_keep_decides_row(layout):
    actions = (ReadFile(str(DRAFT)), Command(f"python -m chitragupta.draft render {DRAFT}"))
    assert decide_all(actions, READ, layout).row == 39


def test_a_held_grant_set_is_every_asking_actions_grant(layout):
    decided = decide_all((_write(DRAFT), Command("ls /elsewhere")), READ, layout)
    assert decided.grants == (
        ("write", str((layout.root / DRAFT).resolve())),
        ("line", "ls /elsewhere"),
    )


@pytest.mark.parametrize("action", [ReadFile, WriteFile])
@pytest.mark.parametrize("scope", SCOPES)
def test_a_file_in_the_codex_dir_denies(layout, action, scope):
    for path in (
        layout.codex_home / "auth.json",
        layout.codex_home,
        Path(str(layout.codex_home).upper()) / "config.toml",
    ):
        assert _shape(decide(action(str(path)), scope, layout)) == ("deny", "scope_file")


@pytest.mark.parametrize("scope", SCOPES)
def test_a_line_naming_the_codex_dir_in_any_form_denies(layout, scope):
    home = layout.codex_home
    for named in (str(home), home.as_posix(), home.name, str(home / "auth.json").upper()):
        decision = decide(Command(f"wc -c {named}"), scope, layout)
        assert _shape(decision) == ("deny", "scope_file"), named


def test_a_patch_touching_the_codex_dir_denies(layout):
    actions = (_write(DRAFT), _write(layout.codex_home / "config.toml"))
    assert _shape(decide_all(actions, READ, layout)) == ("deny", "scope_file")


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_file_reached_through_a_link_into_the_codex_dir_denies(layout):
    os.symlink(layout.codex_home, layout.content / "home")
    for action in (ReadFile, WriteFile):
        decided = decide(action(str(Path("content", "home", "auth.json"))), READ, layout)
        assert _shape(decided) == ("deny", "scope_file")


def test_with_no_codex_dir_its_files_are_ordinary(layout):
    layout = replace(layout, codex_home=None)
    decision = decide(ReadFile(str(Path("content", "a.md"))), READ, layout)
    assert _shape(decision) == ("allow", "read_root")
    assert _shape(decide(Command("md5sum 0123456789abcdef"), READ, layout)) == (
        "ask",
        "other_program",
    )


SIGN = Command("python -m chitragupta.draft spec sign dt --by Ann")
HUMAN = Command("python -m chitragupta.draft dossier restore a.tar.gz --force")


@pytest.mark.parametrize("first", [True, False])
def test_a_sign_off_joined_with_another_call_is_refused_whole(layout, first):
    actions = (SIGN, _write(DRAFT)) if first else (_write(DRAFT), SIGN)
    decided = decide_all(actions, READ, layout)
    assert _shape(decided) == ("deny", "sign_off")
    assert decided.grants == () and decided.answers == ()
    assert "on its own" in decided.message


def test_a_sign_off_alone_still_asks(layout):
    assert _shape(decide_all((SIGN,), READ, layout)) == ("ask", "sign_off")


@pytest.mark.parametrize("first", [True, False])
def test_every_time_outranks_a_granted_ask_and_carries_no_grant(layout, first):
    actions = (HUMAN, _write(DRAFT)) if first else (_write(DRAFT), HUMAN)
    decided = decide_all(actions, READ, layout)
    assert _shape(decided) == ("ask", "every_time")
    assert decided.grants == () and decided.answers == ("once", "deny")


@pytest.mark.parametrize(
    "actions, reason",
    [
        ((Tool("Grep"), Command("ls | wc")), "unknown_tool"),
        ((HUMAN, ReadFile("CLAUDE.md")), "every_time"),
        ((Command("ls | wc"), _write(DRAFT)), "not_plain"),
    ],
)
def test_the_reason_and_answers_do_not_depend_on_the_order(layout, actions, reason):
    forward = decide_all(actions, READ, layout)
    backward = decide_all(tuple(reversed(actions)), READ, layout)
    assert _shape(forward) == _shape(backward) == ("ask", reason)
    assert forward.answers == backward.answers == ("once", "deny")
    assert forward.grants == backward.grants == ()


def _chain(layout, line, scope=READ):
    return decide_all((Command(line),), scope, layout)


@pytest.mark.parametrize("scope", SCOPES)
def test_a_chain_of_reads_inside_the_roots_is_allowed(layout, scope):
    line = "ls content/drafts content/drafts/rag; ls content/dossiers && cat " + DRAFT.as_posix()
    assert _shape(_chain(layout, line, scope)) == ("allow", "read_root")


def test_a_chain_asks_with_its_strongest_reason_and_every_parts_grant(layout):
    decided = _chain(layout, "ls content/drafts; cat content/drafts/rag/survey.md && make test")
    assert _shape(decided) == ("ask", "other_program")
    assert decided.grants == (("line", "make test"),)
    assert "conversation" in decided.answers
    assert "- `ls content/drafts`: allowed" in decided.card
    assert "- `make test`: asks" in decided.card


@pytest.mark.parametrize(
    "line",
    [
        "uname -a; ls content",
        "cd content/drafts; cat rag/survey.md",
        "time cd content; ls drafts",
        "setopt chase_links; ls content",
        "ln -s papers content/x; cat content/x/a.pdf",
        "touch content/a; ls content",
        "cat /elsewhere/README.md; ls content",
        "python -m chitragupta.draft render content/drafts/rag/survey.md; ls content",
    ],
)
def test_a_chain_with_anything_but_an_allowed_read_before_its_last_command_stays_unplain(
    layout, line
):
    assert _shape(_chain(layout, line)) == ("ask", "not_plain")
    assert _chain(layout, line).grants == ()


def test_a_chain_part_asks_as_it_would_alone(layout):
    alone = decide(Command("grep -r x content"), READ, layout)
    decided = _chain(layout, "ls content; grep -r x content")
    assert _shape(decided) == _shape(alone)
    assert decided.answers == alone.answers


def test_a_chain_with_a_denied_part_is_denied(layout):
    assert _chain(layout, "ls content; curl x").verdict == "deny"


@pytest.mark.parametrize(
    "line",
    [
        "ls content; python -m chitragupta.draft spec sign dt --by Ann",
        "ls content; python -m chitragupta.draft dossier init content/drafts/x/y.md",
        "uname -a; chitragupta draft gate a.md",
    ],
)
def test_a_chain_holding_a_chitragupta_command_that_asks_stays_one_unplain_ask(layout, line):
    assert decide_all((Command(line),), READ, layout) == decide(Command(line), READ, layout)
    assert _shape(_chain(layout, line)) == ("ask", "not_plain")


def test_a_chain_beside_another_call_joins_its_grants(layout):
    decided = decide_all((Command("ls content; uname -a"), Command("make test")), READ, layout)
    assert decided.grants == (("line", "uname -a"), ("line", "make test"))


def test_a_pipe_still_asks_once_only(layout):
    assert _shape(_chain(layout, "ls content | sort")) == ("ask", "not_plain")
