import os
import subprocess
from pathlib import Path

import pytest

from chitragupta.core.refusals import ToolMissing, UsageRefused
from chitragupta.webapp.agent import harness


def _set_up(root, *names):
    configs = {
        "claude": Path(".claude", "settings.json"),
        "codex": Path(".codex", "hooks.json"),
        "opencode": Path(".opencode", "plugins", "chitragupta-gate.js"),
    }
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


@pytest.fixture
def opencode_prints(installed, monkeypatch):
    program = str(installed / "opencode")
    monkeypatch.setattr(harness.programs, "resolve_program", lambda name: program)
    rg = installed / ("rg.exe" if os.name == "nt" else "rg")
    rg.write_text("", encoding="utf-8")
    rg.chmod(0o755)

    def printing(printed):
        def run(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 0, printed, "")

        monkeypatch.setattr(harness.subprocess, "run", run)
        return rg

    return printing


@pytest.mark.parametrize("printed", ["1.19.6", "opencode 1.20.0", "2.0.0"])
def test_opencode_at_or_past_the_floor_is_chosen(project, installed, opencode_prints, printed):
    opencode_prints(printed)
    chosen = harness.resolve(project, "opencode")
    assert (chosen.name, chosen.title) == ("opencode", "OpenCode")
    assert chosen.program == (str(installed / "opencode"),)


@pytest.mark.parametrize("printed", ["1.19.5", "1.18.33", "no version"])
def test_opencode_older_than_the_floor_refuses(project, opencode_prints, printed):
    opencode_prints(printed)
    with pytest.raises(ToolMissing) as refused:
        harness.resolve(project, "opencode")
    assert str(refused.value).startswith("the webapp needs OpenCode 1.19.6 or later")
    assert refused.value.exit_code == 2


def test_opencode_without_ripgrep_refuses_naming_it(project, opencode_prints):
    opencode_prints("1.19.6").unlink()
    with pytest.raises(ToolMissing) as refused:
        harness.resolve(project, "opencode")
    message = str(refused.value)
    assert message.startswith("OpenCode needs ripgrep (`rg`) on PATH")
    assert "`sudo apt-get install ripgrep`" in message
    assert "`brew install ripgrep`" in message
    assert "`winget install BurntSushi.ripgrep.MSVC`" in message
    assert message.endswith("or add its directory to PATH")
    assert refused.value.exit_code == 2


def test_opencode_missing_from_path_names_its_install_command(project, installed):
    with pytest.raises(ToolMissing) as refused:
        harness.resolve(project, "opencode")
    message = str(refused.value)
    assert message.startswith("OpenCode is not installed")
    assert "npm install -g opencode-ai" in message


def _codex(bin_dir, printed):
    program = bin_dir / "codex"
    program.write_text(f"#!/bin/sh\necho '{printed}'\n", encoding="utf-8")
    program.chmod(0o755)
    return program


@pytest.fixture
def codex_prints(installed, monkeypatch):
    program = str(installed / "codex")
    monkeypatch.setattr(harness.programs, "resolve_program", lambda name: program)
    seen = []

    def printing(printed):
        def run(argv, **kwargs):
            seen.append((argv, kwargs))
            return subprocess.CompletedProcess(argv, 0, printed, "")

        monkeypatch.setattr(harness.subprocess, "run", run)
        return seen

    return printing


@pytest.mark.skipif(os.name == "nt", reason="a shell script stands in for codex")
def test_a_real_codex_program_is_asked_its_version(project, installed):
    _codex(installed, "codex-cli 0.173.0")
    chosen = harness.resolve(_set_up(project, "claude", "codex"), ask=lambda names: "codex")
    assert (chosen.name, chosen.title) == ("codex", "Codex")
    assert Path(chosen.program[0]).parent == installed


@pytest.mark.parametrize("printed", ["codex-cli 0.173.0", "codex-cli 0.174.2", "codex-cli 1.0.0"])
def test_codex_at_or_past_the_floor_is_chosen(project, installed, codex_prints, printed):
    seen = codex_prints(printed)
    chosen = harness.resolve(project, "codex")
    assert chosen.program == (str(installed / "codex"),)
    ((argv, kwargs),) = seen
    assert argv == [str(installed / "codex"), "--version"]
    assert kwargs["stdin"] == subprocess.DEVNULL and kwargs["timeout"] == harness.VERSION_TIMEOUT


@pytest.mark.parametrize("printed", ["codex-cli 0.172.9", "codex-cli 0.9.0", "no version here"])
def test_codex_older_than_the_floor_or_unknown_refuses(project, codex_prints, printed):
    codex_prints(printed)
    with pytest.raises(ToolMissing) as refused:
        harness.resolve(project, "codex")
    message = str(refused.value)
    assert message.startswith("the webapp needs Codex 0.173.0 or later")
    assert printed.split()[-1] in message or "found unknown" in message
    assert refused.value.exit_code == 2


def test_a_codex_whose_version_cannot_be_read_refuses(project, codex_prints, monkeypatch):
    def broken(*_args, **_kwargs):
        raise OSError("exec format error")

    monkeypatch.setattr(harness.subprocess, "run", broken)
    with pytest.raises(ToolMissing, match="found unknown"):
        harness.resolve(project, "codex")


def test_codex_missing_from_path_names_its_install_command(project, installed):
    with pytest.raises(ToolMissing) as refused:
        harness.resolve(project, "codex")
    message = str(refused.value)
    assert message.startswith("Codex is not installed")
    assert "npm install -g @openai/codex" in message


@pytest.mark.parametrize("windows", [True, False])
def test_codex_only_as_npms_cmd_shim_on_windows_is_refused_by_name(
    project, installed, monkeypatch, windows
):
    (installed / "codex.cmd").write_text("", encoding="utf-8")
    monkeypatch.setattr(harness, "WINDOWS", windows)
    with pytest.raises(ToolMissing) as refused:
        harness.resolve(project, "codex")
    message = str(refused.value)
    assert refused.value.exit_code == 2
    if windows:
        assert str(installed / "codex.cmd") in message
        assert "codex.exe" in message and "--agent claude" in message
    else:
        assert message.startswith("Codex is not installed")


def test_a_shim_only_in_a_relative_path_entry_on_windows_is_not_named(
    project, installed, tmp_path, monkeypatch
):
    (tmp_path / "here").mkdir()
    (tmp_path / "here" / "codex.cmd").write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", os.pathsep.join(["here", str(installed)]))
    monkeypatch.setattr(harness, "WINDOWS", True)
    with pytest.raises(ToolMissing, match="^Codex is not installed"):
        harness.resolve(project, "codex")


def test_a_project_set_up_only_for_opencode_is_detected(project, opencode_prints):
    opencode_prints("1.19.6")
    assert harness.resolve(_set_up(project, "opencode"), ask=_never).name == "opencode"


def test_an_opencode_project_beside_claude_asks_which(project, installed):
    seen = []
    harness.resolve(
        _set_up(project, "claude", "opencode"), ask=lambda names: seen.append(names) or "claude"
    )
    assert seen == [["claude", "opencode"]]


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
    texts += [harness.RIPGREP, harness.MISSING, harness.TOO_OLD, harness.SHIM_ONLY]
    texts += [*harness.INSTALL.values()]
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
