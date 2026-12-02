import os
from pathlib import Path

import pytest

from chitragupta.core.refusals import ToolMissing, UsageRefused
from chitragupta.webapp.agent import harness


def _set_up(root, *names):
    configs = {"claude": Path(".claude", "settings.json"), "codex": Path(".codex", "hooks.json")}
    for name in names:
        path = root / configs[name]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"hooks": {}}', encoding="utf-8")
    return root


@pytest.fixture
def installed(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("claude", "claude.cmd"):
        program = bin_dir / name
        program.write_text("", encoding="utf-8")
        program.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir))
    return bin_dir


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    return root


def _never(names):
    pytest.fail(f"asked for {names}")


def test_the_one_harness_the_project_is_set_up_for_is_used(project, installed):
    chosen = harness.resolve(_set_up(project, "claude"), ask=_never)
    assert (chosen.name, chosen.title) == ("claude", "Claude Code")
    assert Path(chosen.program[0]).parent == installed


def test_the_flag_wins_over_the_project(project, installed):
    chosen = harness.resolve(_set_up(project, "claude", "codex"), "claude", ask=_never)
    assert chosen.name == "claude"


def test_several_ask_on_a_terminal(project, installed):
    seen = []
    chosen = harness.resolve(
        _set_up(project, "claude", "codex"), ask=lambda names: seen.append(names) or "claude"
    )
    assert seen == [["claude", "codex"]]
    assert chosen.name == "claude"


def test_several_with_no_terminal_refuse_naming_the_flag(project, installed):
    with pytest.raises(UsageRefused) as refused:
        harness.resolve(_set_up(project, "claude", "codex"))
    message = str(refused.value)
    assert "--agent claude" in message and "--agent codex" in message
    assert refused.value.exit_code == 2


def test_several_and_no_answer_refuse(project, installed):
    with pytest.raises(UsageRefused) as refused:
        harness.resolve(_set_up(project, "claude", "codex"), ask=lambda names: None)
    assert "no agent was chosen" in str(refused.value)


def test_none_refuses_naming_the_flag(project, installed):
    with pytest.raises(UsageRefused) as refused:
        harness.resolve(project, ask=_never)
    message = str(refused.value)
    assert "--agent claude" in message
    assert refused.value.exit_code == 2


@pytest.mark.parametrize("name, title", [("codex", "Codex"), ("opencode", "OpenCode")])
def test_codex_and_opencode_are_not_available_yet(project, installed, name, title):
    with pytest.raises(UsageRefused) as refused:
        harness.resolve(project, name)
    assert str(refused.value).startswith(f"{title} is not available in the webapp yet")
    assert refused.value.exit_code == 2


def test_a_codex_project_chosen_at_the_prompt_is_not_available_yet(project, installed):
    with pytest.raises(UsageRefused, match="Codex is not available"):
        harness.resolve(_set_up(project, "claude", "codex"), ask=lambda names: "codex")


def test_claude_missing_from_path_refuses_clearly(project, tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    with pytest.raises(ToolMissing) as refused:
        harness.resolve(_set_up(project, "claude"))
    message = str(refused.value)
    assert message.startswith("Claude Code is not installed")
    assert "`claude`" in message and "PATH" in message
    assert refused.value.exit_code == 2


def test_no_user_facing_text_names_an_issue():
    texts = [*harness.TITLES.values(), harness.NONE, harness.SEVERAL, harness.UNCHOSEN]
    texts += [harness.UNAVAILABLE, harness.MISSING]
    assert not [text for text in texts if "#" in text]


@pytest.mark.skipif(os.name == "nt", reason="the executable bit is POSIX")
def test_a_claude_that_is_not_executable_is_missing(project, tmp_path, monkeypatch):
    bin_dir = tmp_path / "plain"
    bin_dir.mkdir()
    (bin_dir / "claude").write_text("", encoding="utf-8")
    monkeypatch.setenv("PATH", str(bin_dir))
    with pytest.raises(ToolMissing):
        harness.resolve(_set_up(project, "claude"))


def test_the_webapp_knows_the_three_harnesses_the_cli_offers():
    assert harness.NAMES == ("claude", "codex", "opencode")
