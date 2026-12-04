import json
import subprocess
import sys

import pytest

from chitragupta.core import terminal_policy_check
from chitragupta.core.doctor import build_doctor
from chitragupta.core.terminal_policy_check import check


class TestCheckTerminalPolicy:
    @staticmethod
    def profile(root, python, harnesses=("claude", "codex", "opencode")):
        from chitragupta.core import terminal_profile

        rels = {"claude": 0, "codex": 1, "opencode": 2}
        for name in harnesses:
            rel = terminal_profile.PROFILED[rels[name]]
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            data = terminal_profile.merged(rel, {}, python, root)
            path.write_text(json.dumps(data), encoding="utf-8")
        if "opencode" in harnesses:
            for rel, content in terminal_profile.extra_files(python, root).items():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_bytes(content)

    @staticmethod
    def trust(tmp_path, monkeypatch, root, trusted=True):
        home = tmp_path / "codex-home"
        home.mkdir()
        key = f"{root.resolve() / '.codex' / 'hooks.json'}:pre_tool_use:0:0"
        body = f'[hooks.state."{key}"]\ntrusted_hash = "sha256:x"\n' if trusted else ""
        (home / "config.toml").write_text(body, encoding="utf-8")
        monkeypatch.setenv("CODEX_HOME", str(home))

    @staticmethod
    def importing(monkeypatch, code=0):
        calls = []

        def run(argv, **kwargs):
            calls.append(argv)
            return subprocess.CompletedProcess(argv, code)

        monkeypatch.setattr(terminal_policy_check.subprocess, "run", run)
        return calls

    def test_a_project_with_no_harness_says_nothing(self, tmp_path):
        assert check(tmp_path) == []

    def test_a_sound_project_is_one_ok_line(self, tmp_path, monkeypatch):
        self.profile(tmp_path, sys.executable)
        self.trust(tmp_path, monkeypatch, tmp_path)
        calls = self.importing(monkeypatch)
        assert check(tmp_path) == ["[ok] terminal policy present for Claude Code, Codex, OpenCode"]
        assert calls == [[sys.executable, "-I", "-c", "import chitragupta.terminal_hook"]]

    def test_a_settings_file_without_our_entry_is_named(self, tmp_path):
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "settings.json").write_text("{}", encoding="utf-8")
        assert check(tmp_path) == [
            "[policy] .claude/settings.json has no terminal policy -- run chitragupta init"
        ]

    def test_an_opencode_tree_without_the_policy_file_is_named(self, tmp_path):
        (tmp_path / ".opencode").mkdir()
        (tmp_path / ".opencode" / "opencode.json").write_text("{}", encoding="utf-8")
        (line,) = check(tmp_path)
        assert line.startswith("[policy] .opencode/opencode.json has no terminal policy")

    def test_an_unreadable_file_is_named(self, tmp_path):
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "settings.json").write_text("{nope", encoding="utf-8")
        (line,) = check(tmp_path)
        assert line.startswith("[policy] .claude/settings.json could not be read (")

    def test_a_missing_interpreter_is_named(self, tmp_path):
        self.profile(tmp_path, str(tmp_path / "gone" / "python"), ("claude",))
        assert check(tmp_path) == [
            f"[policy] the hook interpreter {tmp_path / 'gone' / 'python'} cannot import "
            "chitragupta -- run chitragupta init again"
        ]

    @pytest.mark.parametrize("code", [1, 2])
    def test_an_interpreter_that_cannot_import_is_named(self, tmp_path, monkeypatch, code):
        self.profile(tmp_path, sys.executable, ("claude",))
        self.importing(monkeypatch, code)
        (line,) = check(tmp_path)
        assert "cannot import chitragupta" in line

    def test_an_interpreter_that_cannot_launch_is_named(self, tmp_path, monkeypatch):
        self.profile(tmp_path, sys.executable, ("claude",))

        def run(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, 1)

        monkeypatch.setattr(terminal_policy_check.subprocess, "run", run)
        (line,) = check(tmp_path)
        assert "cannot import chitragupta" in line

    def test_the_release_form_is_not_probed(self, tmp_path, monkeypatch):
        self.profile(tmp_path, None, ("claude",))
        calls = self.importing(monkeypatch)
        assert check(tmp_path)[0].startswith("[ok]")
        assert calls == []

    def test_the_interpreter_comes_from_the_claude_command_without_opencode(
        self, tmp_path, monkeypatch
    ):
        self.profile(tmp_path, sys.executable, ("claude",))
        calls = self.importing(monkeypatch)
        check(tmp_path)
        assert calls[0][0] == sys.executable

    @pytest.mark.parametrize(
        "settings", ["{}", "{nope", '{"hooks": {"PreToolUse": [3]}}', '{"hooks": []}']
    )
    def test_no_interpreter_is_recorded_without_a_usable_claude_hook(self, tmp_path, settings):
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "settings.json").write_text(settings, encoding="utf-8")
        assert terminal_policy_check._recorded_interpreter(tmp_path) is None

    def test_a_hook_that_is_not_ours_is_skipped_when_finding_the_interpreter(self, tmp_path):
        self.profile(tmp_path, "/some/python", ("claude",))
        path = tmp_path / ".claude" / "settings.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        theirs = {"matcher": "*", "hooks": [{"type": "command", "command": "other"}]}
        data["hooks"]["PreToolUse"].insert(0, theirs)
        path.write_text(json.dumps(data), encoding="utf-8")
        assert terminal_policy_check._recorded_interpreter(tmp_path) == "/some/python"

    def test_a_claude_file_with_only_foreign_hooks_records_no_interpreter(self, tmp_path):
        (tmp_path / ".claude").mkdir()
        theirs = {"hooks": {"PreToolUse": [{"hooks": [{"command": "other"}]}]}}
        (tmp_path / ".claude" / "settings.json").write_text(json.dumps(theirs), encoding="utf-8")
        assert terminal_policy_check._recorded_interpreter(tmp_path) is None

    def test_a_policy_file_that_is_not_json_falls_back_to_the_claude_command(self, tmp_path):
        self.profile(tmp_path, "/some/python", ("claude",))
        (tmp_path / ".opencode" / "chitragupta").mkdir(parents=True)
        (tmp_path / ".opencode" / "chitragupta" / "policy.json").write_text("x", encoding="utf-8")
        assert terminal_policy_check._recorded_interpreter(tmp_path) == "/some/python"

    def test_codex_not_trusted_is_named(self, tmp_path, monkeypatch):
        self.profile(tmp_path, None, ("codex",))
        self.trust(tmp_path, monkeypatch, tmp_path, trusted=False)
        assert check(tmp_path) == [
            "[policy] Codex has not trusted .codex/hooks.json -- open the project in Codex "
            "and trust its hooks"
        ]

    def test_codex_with_no_config_is_not_trusted(self, tmp_path, monkeypatch):
        self.profile(tmp_path, None, ("codex",))
        monkeypatch.setenv("CODEX_HOME", str(tmp_path / "nowhere"))
        assert "Codex has not trusted" in check(tmp_path)[0]

    def test_codex_home_defaults_to_the_users(self, tmp_path, monkeypatch):
        self.profile(tmp_path, None, ("codex",))
        monkeypatch.delenv("CODEX_HOME", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path / "home"))
        monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
        assert "Codex has not trusted" in check(tmp_path)[0]

    def test_a_hook_state_that_is_not_a_table_is_not_trust(self, tmp_path, monkeypatch):
        self.profile(tmp_path, None, ("codex",))
        home = tmp_path / "codex-home"
        home.mkdir()
        key = f"{tmp_path.resolve() / '.codex' / 'hooks.json'}:x"
        (home / "config.toml").write_text(f'[hooks.state]\n"{key}" = 1\n', encoding="utf-8")
        monkeypatch.setenv("CODEX_HOME", str(home))
        assert "Codex has not trusted" in check(tmp_path)[0]

    def test_the_check_is_part_of_the_report(self, tmp_path, monkeypatch):
        self.profile(tmp_path, None, ("claude",))
        report = build_doctor(tmp_path)
        assert any(c["message"].startswith("terminal policy present") for c in report["checks"])
