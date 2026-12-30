import pytest

from chitragupta.core.figure._new import _NAME_RE
from chitragupta.core.policy import terminal_rows
from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import TERMINAL, Scope

PY = "python -m chitragupta"


@pytest.mark.parametrize(
    "path",
    ["content/drafts/a/a.md", "content/drafts/b/b.tex", "content/dossiers/a/a/feedback.json"],
)
def test_write_to_any_drafts_own_file_is_allowed(layout, path):
    assert decide(WriteFile(path), TERMINAL, layout).verdict == "allow"


def test_write_outside_drafts_asks(layout):
    decision = decide(WriteFile("notes.md"), TERMINAL, layout)
    assert (decision.verdict, decision.reason, decision.bind) == ("ask", "outside_scope", None)
    assert decision.grant == ("write", str((layout.root / "notes.md").resolve()))


def test_write_to_bib_is_denied(layout):
    assert decide(WriteFile("refs.bib"), TERMINAL, layout).verdict == "deny"


def test_a_non_draft_file_beside_a_draft_asks(layout):
    decision = decide(WriteFile("content/drafts/a/notes.txt"), TERMINAL, layout)
    assert (decision.verdict, decision.bind) == ("ask", None)


def test_draft_command_naming_a_draft_is_allowed(layout):
    line = f"{PY}.review coverage content/drafts/a/a.md"
    assert decide(Command(line), TERMINAL, layout).verdict == "allow"


def test_draft_command_with_a_path_outside_the_draft_asks(layout):
    line = f"{PY}.draft references content/drafts/a/a.md ../x.md"
    assert decide(Command(line), TERMINAL, layout).verdict == "ask"


def test_a_draft_command_without_a_draft_asks(layout):
    assert decide(Command(f"{PY}.draft references"), TERMINAL, layout).verdict == "ask"


def test_a_figures_command_in_any_drafts_figures_is_allowed(layout):
    line = f"{PY}.figure new content/drafts/a/figures/f"
    assert decide(Command(line), TERMINAL, layout).verdict == "allow"


@pytest.mark.parametrize("path", ["content/other/figures/f", "content/drafts/a/f", "f"])
def test_a_figures_command_outside_a_drafts_figures_asks(layout, path):
    assert decide(Command(f"{PY}.figure new {path}"), TERMINAL, layout).verdict == "ask"


def test_a_figures_command_with_a_path_outside_the_figures_asks(layout):
    line = f"{PY}.figure new content/drafts/a/figures/f ../x.tex"
    assert decide(Command(line), TERMINAL, layout).verdict == "ask"


def test_write_flag_still_asks(layout):
    line = f"{PY}.review coverage content/drafts/a/a.md --write notes/x.md"
    decision = decide(Command(line), TERMINAL, layout)
    assert (decision.verdict, decision.reason) == ("ask", "write_flag")
    assert decision.bind is None


def test_a_write_flag_on_the_named_draft_is_allowed(layout):
    line = f"{PY}.review coverage content/drafts/a/a.md --write"
    assert decide(Command(line), TERMINAL, layout).verdict == "allow"


def test_an_accepting_flag_asks_every_time(layout):
    line = f"{PY}.review agenda content/drafts/a/a.md --acc"
    decision = decide(Command(line), TERMINAL, layout)
    assert (decision.verdict, decision.reason) == ("ask", "every_time")


def test_sign_off_asks(layout):
    decision = decide(Command(f"{PY}.draft spec sign content/drafts/book"), TERMINAL, layout)
    assert (decision.verdict, decision.reason) == ("ask", "sign_off")


def test_terminal_decisions_never_bind(layout):
    lines = [
        Command(f"{PY}.review agenda content/drafts/a/a.md --acc"),
        Command(f"{PY}.draft spec sign content/drafts/book"),
        Command(f"{PY}.review coverage content/drafts/a/a.md --write ../x.md"),
        Command(f"{PY}.draft references content/drafts/a/a.md ../x.md"),
        WriteFile("notes.md"),
        WriteFile("content/drafts/a/notes.txt"),
    ]
    decisions = [decide(action, TERMINAL, layout) for action in lines]
    assert {d.verdict for d in decisions} == {"ask"}
    assert all(d.bind is None for d in decisions)


def test_a_log_write_with_a_figures_shaped_word_does_not_allow(layout):
    line = f"{PY}.draft retrieve search content/drafts/a/figures/x --log content/drafts/a/a.md"
    assert decide(Command(line), TERMINAL, layout).verdict == "ask"


@pytest.mark.parametrize(
    "path",
    [
        "content/dossiers/a/a/steering.md",
        "content/dossiers/a/a/evidence.md",
        "content/dossiers/rag/survey/revisions.md",
        "content/dossiers/dt/new-draft/steering.md",
        "content/dossiers/top/math.md",
    ],
)
def test_a_file_write_to_any_drafts_dossier_file_is_allowed(layout, path):
    for given in (path, layout.root / path):
        decision = decide(WriteFile(str(given)), TERMINAL, layout)
        assert (decision.verdict, decision.reason) == ("allow", "listed")


def test_a_file_write_to_a_dossier_file_of_an_existing_tex_draft_is_allowed(layout):
    (layout.drafts / "rag" / "ch-2.tex").write_text("x", encoding="utf-8")
    decision = decide(WriteFile("content/dossiers/rag/ch-2/steering.md"), TERMINAL, layout)
    assert decision.verdict == "allow"


def test_scope_md_is_writable_by_a_file_tool_in_the_terminal(layout):
    decision = decide(WriteFile("content/dossiers/rag/survey/scope.md"), TERMINAL, layout)
    assert (decision.verdict, decision.reason) == ("allow", "listed")


@pytest.mark.parametrize(
    "path",
    [
        "content/dossiers/rag/survey/outline.md",
        "content/dossiers/rag/survey/versions",
        "content/dossiers/rag/survey/versions/v1/survey.md",
        "content/dossiers/rag/survey/versions/v1/steering.md",
        "content/dossiers/rag/survey/versions/steering.md",
        "content/dossiers/rag/survey/carries/20261214-101010-abcd.json",
        "content/dossiers/rag/survey/notes.md",
        "content/dossiers/steering.md",
        "content/dossiers/rag/figures/steering.md",
        "content/dossiers/rag/survey/sub/steering.md/x",
    ],
)
def test_a_file_write_to_the_rest_of_a_dossier_asks(layout, path):
    decision = decide(WriteFile(path), TERMINAL, layout)
    assert (decision.verdict, decision.reason, decision.bind) == ("ask", "outside_scope", None)


@pytest.mark.parametrize(
    "path",
    [
        "content/drafts/dt/figures/flow.tex",
        "content/drafts/dt/figures/flow.txt",
        "content/drafts/rag/figures/flow.tex",
        "content/drafts/figures/flow.tex",
        "content/drafts/a/b/figures/f.txt",
    ],
)
def test_a_file_write_to_any_drafts_figure_is_allowed(layout, path):
    for given in (path, layout.root / path):
        decision = decide(WriteFile(str(given)), TERMINAL, layout)
        assert (decision.verdict, decision.reason) == ("allow", "listed")


@pytest.mark.parametrize(
    "path",
    [
        "content/drafts/dt/figures/flow.pdf",
        "content/drafts/dt/figures/sub/flow.tex",
        "content/drafts/dt/figures",
        "content/figures/flow.tex",
        "figures/flow.tex",
        "content/drafts/dt/figures/figures/flow.tex",
    ],
)
def test_a_file_write_to_anything_else_in_figures_asks(layout, path):
    decision = decide(WriteFile(path), TERMINAL, layout)
    assert (decision.verdict, decision.reason, decision.bind) == ("ask", "outside_scope", None)


@pytest.mark.parametrize("figures", ["content/drafts/dt/figures", "content/drafts/rag/figures"])
def test_figure_new_with_a_name_and_layout_is_allowed_for_any_drafts_figures(layout, figures):
    line = f"{PY}.figure new {figures} flow --layout comparison"
    decision = decide(Command(line), TERMINAL, layout)
    assert (decision.verdict, decision.reason) == ("allow", "listed")


@pytest.mark.parametrize(
    "words",
    [
        "../flow --layout comparison",
        "sub/flow --layout comparison",
        "flow.tex --layout comparison",
        "flow ../x --layout comparison",
        "flow --layout ../x",
    ],
)
def test_figure_new_with_a_path_for_its_name_asks(layout, words):
    line = f"{PY}.figure new content/drafts/dt/figures {words}"
    assert decide(Command(line), TERMINAL, layout).verdict == "ask"


def test_a_figure_name_word_is_not_skipped_for_figure_look(layout):
    line = f"{PY}.figure look content/drafts/dt/figures/flow.tex flow"
    assert decide(Command(line), TERMINAL, layout).verdict == "ask"


def test_a_figure_name_the_terminal_skips_is_one_figure_new_accepts():
    for name in ("flow", "a-b_c", "x1", "_x"):
        assert terminal_rows.FIGURE_NAME.fullmatch(name)
        assert _NAME_RE.fullmatch(name)
    for name in ("../x", "a/b", "a.tex", "-x", "", "a b", "~x", "$x"):
        assert not terminal_rows.FIGURE_NAME.fullmatch(name)


@pytest.mark.parametrize(
    "words",
    ["fix content/drafts/a/a.md 3fa9c21", "dismiss content/drafts/a/a.md 3fa9c21.a7b2 --reason x"],
)
def test_a_style_verbs_finding_id_is_not_read_as_a_path(layout, words):
    assert decide(Command(f"{PY}.draft style {words}"), TERMINAL, layout).verdict == "allow"


def test_a_style_verbs_path_in_place_of_an_id_asks(layout):
    line = f"{PY}.draft style fix content/drafts/a/a.md ../x.md"
    assert decide(Command(line), TERMINAL, layout).verdict == "ask"


@pytest.mark.parametrize(
    "paths",
    ["/etc", "", "content/other/figures", "content/drafts/a/figures notes/x", "-- --check"],
)
def test_figure_sync_without_check_asks_unless_every_path_is_a_drafts_figures(layout, paths):
    decision = decide(Command(f"{PY}.figure sync {paths}".rstrip()), TERMINAL, layout)
    assert (decision.verdict, decision.row) == ("ask", 91)


@pytest.mark.parametrize(
    "paths",
    ["content/drafts/a/figures", "content/drafts/a/figures/f.tex content/drafts/a/figures/g.tex"],
)
def test_figure_sync_of_a_named_drafts_figures_is_allowed(layout, paths):
    assert decide(Command(f"{PY}.figure sync {paths}"), TERMINAL, layout).verdict == "allow"


@pytest.mark.parametrize("check", ["--check", "--check /etc", "--check content/drafts/a/figures"])
def test_figure_sync_check_is_a_read_in_the_terminal(layout, check):
    decision = decide(Command(f"{PY}.figure sync {check}"), TERMINAL, layout)
    assert decision.verdict == ("ask" if "/etc" in check else "allow")


@pytest.mark.parametrize("against", ["2", "002-sent", "'sent to supervisor'", "--format pdf"])
def test_a_diff_against_a_snapshot_is_allowed(layout, against):
    option = against if against.startswith("--") else f"--against {against}"
    line = f"{PY}.draft diff content/drafts/a/a.md {option}"
    assert decide(Command(line), TERMINAL, layout).verdict == "allow"


@pytest.mark.parametrize(
    ("against", "reason"),
    [
        ("/outside/private.md", "read_outside"),
        ("content/drafts/b/b.md", "write_flag"),
        ("notes/old.md", "write_flag"),
    ],
)
def test_a_diff_against_a_file_off_the_named_draft_asks(layout, against, reason):
    line = f"{PY}.draft diff content/drafts/a/a.md --against {against} --format pdf"
    decision = decide(Command(line), TERMINAL, layout)
    assert (decision.verdict, decision.reason) == ("ask", reason)


def test_an_answer_word_of_points_is_no_path_in_the_terminal_scope(layout):
    settle = f"{PY}.draft dossier points content/drafts/a/a.md --settle 3fa9c21a"
    assert decide(Command(f"{settle} same"), TERMINAL, layout).verdict == "allow"
    assert decide(Command(f"{settle} ../x.md"), TERMINAL, layout).verdict == "ask"


@pytest.mark.parametrize("stage, verdict", [("skeleton", "allow"), ("../x.md", "ask")])
def test_a_stage_is_no_path_in_the_terminal_scope(layout, stage, verdict):
    line = f"{PY}.draft dossier stage content/drafts/a/a.md {stage}"
    assert decide(Command(line), TERMINAL, layout).verdict == verdict


@pytest.mark.parametrize("scope", [Scope(None), Scope("content/drafts/rag/survey.md"), TERMINAL])
def test_an_agent_is_asked_before_it_writes_a_reader_card(layout, scope):
    path = "content/profiles/readers/cards/mine.md"
    decision = decide(WriteFile(path), scope, layout)
    assert (decision.verdict, decision.reason) == ("ask", "outside_scope")
    assert decision.grant == ("write", str((layout.root / path).resolve()))
