import json
import os
import shutil
import sys
from pathlib import Path

import pytest

from chitragupta.core import terminal_policy_check, terminal_profile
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
        body = f'[hooks.state.{json.dumps(key)}]\ntrusted_hash = "sha256:x"\n' if trusted else ""
        (home / "config.toml").write_text(body, encoding="utf-8")
        monkeypatch.setenv("CODEX_HOME", str(home))

    def test_a_project_with_no_harness_says_nothing(self, tmp_path):
        assert check(tmp_path) == []

    def test_a_sound_project_is_one_ok_line(self, tmp_path, monkeypatch):
        self.profile(tmp_path, sys.executable)
        self.trust(tmp_path, monkeypatch, tmp_path)
        assert check(tmp_path) == [
            "[ok] terminal policy present for Claude Code, Codex, OpenCode",
            "[ok] a Codex trust record exists for the policy hook (Codex skips it if the hook "
            "changed since; re-trust after chitragupta init)",
        ]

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
        gone = str(tmp_path / "gone" / "python")
        self.profile(tmp_path, gone, ("claude",))
        assert check(tmp_path) == [
            f"[policy] the hook interpreter {gone} cannot be run -- run chitragupta init again"
        ]

    @pytest.mark.parametrize("harness", ["claude", "codex", "opencode"])
    def test_a_missing_interpreter_in_any_one_config_is_named(
        self, tmp_path, monkeypatch, harness
    ):
        gone = str(tmp_path / "gone" / "python")
        self.profile(tmp_path, sys.executable)
        self.profile(tmp_path, gone, (harness,))
        self.trust(tmp_path, monkeypatch, tmp_path)
        assert check(tmp_path) == [
            f"[policy] the hook interpreter {gone} cannot be run -- run chitragupta init again"
        ]

    def test_one_interpreter_in_three_configs_is_reported_once(self, tmp_path, monkeypatch):
        gone = str(tmp_path / "gone" / "python")
        self.profile(tmp_path, gone)
        self.trust(tmp_path, monkeypatch, tmp_path)
        assert check(tmp_path) == [
            f"[policy] the hook interpreter {gone} cannot be run -- run chitragupta init again"
        ]

    def test_every_recorded_interpreter_is_listed_once_in_order(self, tmp_path):
        self.profile(tmp_path, "/a/python", ("claude", "opencode"))
        self.profile(tmp_path, "/b/python", ("codex",))
        assert terminal_policy_check._recorded_interpreters(tmp_path) == ["/a/python", "/b/python"]

    @pytest.mark.skipif(os.name == "nt", reason="every file is executable")
    def test_an_interpreter_that_is_not_executable_is_named(self, tmp_path):
        plain = tmp_path / "python"
        plain.write_text("", encoding="utf-8")
        self.profile(tmp_path, str(plain), ("claude",))
        assert "cannot be run" in check(tmp_path)[0]

    def test_another_interpreter_is_named_and_never_run(self, tmp_path):
        other = tmp_path / "other-python"
        other.write_text("#!/bin/sh\ntouch ran\n", encoding="utf-8")
        other.chmod(0o755)
        self.profile(tmp_path, str(other), ("claude",))
        assert check(tmp_path) == [
            f"[policy] the hook interpreter {other} is not this chitragupta's "
            f"({sys.executable}) -- run chitragupta init again"
        ]
        assert not (tmp_path / "ran").exists() and not (Path.cwd() / "ran").exists()

    def test_the_release_form_runs_the_python_on_path(self, tmp_path, monkeypatch):
        monkeypatch.setattr(terminal_policy_check.programs, "resolve_program", "/usr/bin/{}".format)
        self.profile(tmp_path, None, ("claude",))
        assert check(tmp_path)[0].startswith("[ok]")

    @pytest.mark.parametrize("harness", ["claude", "opencode"])
    def test_the_release_form_without_a_python_on_path_is_named(
        self, tmp_path, monkeypatch, harness
    ):
        monkeypatch.setattr(terminal_policy_check.programs, "resolve_program", lambda name: None)
        self.profile(tmp_path, None, (harness,))
        assert check(tmp_path) == [
            "[policy] no `python` on PATH, so the terminal policy hook cannot start"
        ]

    def test_an_empty_recorded_interpreter_is_not_checked(self, tmp_path, monkeypatch):
        monkeypatch.setattr(terminal_policy_check, "_recorded_interpreters", lambda root: [""])
        self.profile(tmp_path, None, ("claude",))
        assert check(tmp_path)[0].startswith("[ok]")

    @staticmethod
    def checkout(root, name="chitragupta-cli", markers=("tests", ".github")):
        (root / "pyproject.toml").write_text(f'[project]\nname = "{name}"\n', encoding="utf-8")
        (root / "chitragupta").mkdir()
        (root / "chitragupta" / "__init__.py").write_text("", encoding="utf-8")
        for marker in markers:
            (root / marker).mkdir()
        (root / ".claude").mkdir()
        (root / ".claude" / "settings.json").write_text("{}", encoding="utf-8")

    def test_this_repositorys_own_checkout_says_nothing(self, tmp_path):
        self.checkout(tmp_path)
        assert check(tmp_path) == []

    def test_the_real_checkout_says_nothing(self):
        assert check(Path(__file__).resolve().parents[2]) == []

    @pytest.mark.parametrize(
        ("name", "markers"),
        [("other", ("tests", ".github")), ("chitragupta-cli", ("tests",)), ("chitragupta-cli", ())],
    )
    def test_a_release_or_another_project_is_still_checked(self, tmp_path, name, markers):
        self.checkout(tmp_path, name, markers)
        assert "has no terminal policy" in check(tmp_path)[0]

    @pytest.mark.parametrize("text", ["nope = [", "[tool]\n", "project = 1\n"])
    def test_a_pyproject_without_a_project_table_is_not_the_checkout(self, tmp_path, text):
        self.checkout(tmp_path)
        (tmp_path / "pyproject.toml").write_text(text, encoding="utf-8")
        assert "has no terminal policy" in check(tmp_path)[0]

    def test_a_checkout_without_the_package_is_still_checked(self, tmp_path):
        self.checkout(tmp_path)
        (tmp_path / "chitragupta" / "__init__.py").unlink()
        assert "has no terminal policy" in check(tmp_path)[0]

    def test_the_interpreter_comes_from_the_claude_command_without_opencode(self, tmp_path):
        self.profile(tmp_path, sys.executable, ("claude",))
        assert check(tmp_path)[0].startswith("[ok]")

    @pytest.mark.parametrize("content", ["[hooks]\nstate = 1\n", "hooks = 1\n", "[hooks]\n"])
    def test_a_hook_state_of_the_wrong_shape_is_not_trust(self, tmp_path, monkeypatch, content):
        self.profile(tmp_path, None, ("codex",))
        home = tmp_path / "codex-home"
        home.mkdir()
        (home / "config.toml").write_text(content, encoding="utf-8")
        monkeypatch.setenv("CODEX_HOME", str(home))
        assert "Codex has not trusted" in check(tmp_path)[0]

    @pytest.mark.parametrize(
        "data",
        [[], {"hooks": []}, {"hooks": {"PreToolUse": 1}}, {"hooks": {"PreToolUse": [{}]}}],
    )
    def test_a_settings_file_of_the_wrong_shape_has_no_policy(self, tmp_path, data):
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "settings.json").write_text(json.dumps(data), encoding="utf-8")
        assert "has no terminal policy" in check(tmp_path)[0]

    def test_a_mention_of_the_marker_outside_a_hook_is_not_the_policy(self, tmp_path):
        (tmp_path / ".claude").mkdir()
        mention = {"note": "chitragupta.terminal_hook"}
        (tmp_path / ".claude" / "settings.json").write_text(json.dumps(mention), encoding="utf-8")
        assert "has no terminal policy" in check(tmp_path)[0]

    def test_an_opencode_tree_without_the_plugin_is_named(self, tmp_path):
        self.profile(tmp_path, None, ("opencode",))
        (tmp_path / ".opencode" / "plugins" / "chitragupta-policy.js").unlink()
        assert "has no terminal policy" in check(tmp_path)[0]

    @pytest.mark.parametrize(
        "settings", ["{}", "{nope", '{"hooks": {"PreToolUse": [3]}}', '{"hooks": []}']
    )
    def test_no_interpreter_is_recorded_without_a_usable_claude_hook(self, tmp_path, settings):
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "settings.json").write_text(settings, encoding="utf-8")
        assert terminal_policy_check._recorded_interpreters(tmp_path) == []

    def test_a_hook_that_is_not_ours_is_skipped_when_finding_the_interpreter(self, tmp_path):
        self.profile(tmp_path, "/some/python", ("claude",))
        path = tmp_path / ".claude" / "settings.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        theirs = {"matcher": "*", "hooks": [{"type": "command", "command": "other"}]}
        data["hooks"]["PreToolUse"].insert(0, theirs)
        path.write_text(json.dumps(data), encoding="utf-8")
        assert terminal_policy_check._recorded_interpreters(tmp_path) == ["/some/python"]

    def test_a_claude_file_with_only_foreign_hooks_records_no_interpreter(self, tmp_path):
        (tmp_path / ".claude").mkdir()
        theirs = {"hooks": {"PreToolUse": [{"hooks": [{"command": "other"}]}]}}
        (tmp_path / ".claude" / "settings.json").write_text(json.dumps(theirs), encoding="utf-8")
        assert terminal_policy_check._recorded_interpreters(tmp_path) == []

    def test_a_policy_file_that_is_not_json_falls_back_to_the_claude_command(self, tmp_path):
        self.profile(tmp_path, "/some/python", ("claude",))
        (tmp_path / ".opencode" / "chitragupta").mkdir(parents=True)
        (tmp_path / ".opencode" / "chitragupta" / "policy.json").write_text("x", encoding="utf-8")
        assert terminal_policy_check._recorded_interpreters(tmp_path) == ["/some/python"]

    def test_a_trust_key_is_compared_as_the_platform_spells_paths(self, tmp_path, monkeypatch):
        self.profile(tmp_path, None, ("codex",))
        monkeypatch.setattr(terminal_policy_check.os.path, "normcase", str.lower)
        self.trust(tmp_path, monkeypatch, Path(str(tmp_path).upper()))
        assert check(tmp_path)[-1].startswith("[ok] a Codex trust record exists")

    def test_codex_not_trusted_is_named(self, tmp_path, monkeypatch):
        self.profile(tmp_path, None, ("codex",))
        self.trust(tmp_path, monkeypatch, tmp_path, trusted=False)
        assert check(tmp_path) == [
            "[policy] Codex has not trusted the PreToolUse hook in .codex/hooks.json -- "
            "open the project in Codex and trust its hooks"
        ]

    @pytest.mark.parametrize("event", ["post_tool_use", "session_start"])
    def test_trust_of_another_codex_hook_is_not_trust_of_ours(self, tmp_path, monkeypatch, event):
        self.profile(tmp_path, None, ("codex",))
        home = tmp_path / "codex-home"
        home.mkdir()
        key = f"{tmp_path.resolve() / '.codex' / 'hooks.json'}:{event}:0:0"
        body = f'[hooks.state.{json.dumps(key)}]\ntrusted_hash = "sha256:x"\n'
        (home / "config.toml").write_text(body, encoding="utf-8")
        monkeypatch.setenv("CODEX_HOME", str(home))
        assert "Codex has not trusted" in check(tmp_path)[0]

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
        (home / "config.toml").write_text(
            f"[hooks.state]\n{json.dumps(key)} = 1\n", encoding="utf-8"
        )
        monkeypatch.setenv("CODEX_HOME", str(home))
        assert "Codex has not trusted" in check(tmp_path)[0]

    def test_the_check_is_part_of_the_report(self, tmp_path, monkeypatch):
        self.profile(tmp_path, None, ("claude",))
        report = build_doctor(tmp_path)
        assert any(c["message"].startswith("terminal policy present") for c in report["checks"])


class TestRecordedInterpreterAndRoot:
    profile = staticmethod(TestCheckTerminalPolicy.profile)

    @pytest.mark.skipif(os.name == "nt", reason="symbolic links")
    def test_two_links_to_one_base_are_not_the_same_interpreter(self, tmp_path, monkeypatch):
        base = tmp_path / "base-python"
        base.write_text("#!/bin/sh\n", encoding="utf-8")
        base.chmod(0o755)
        ours, theirs = tmp_path / "venv-a" / "python", tmp_path / "venv-b" / "python"
        for link in (ours, theirs):
            link.parent.mkdir()
            link.symlink_to(base)
        monkeypatch.setattr(terminal_policy_check.sys, "executable", str(ours))
        self.profile(tmp_path, str(theirs), ("claude",))
        assert check(tmp_path) == [
            f"[policy] the hook interpreter {theirs} is not this chitragupta's "
            f"({ours}) -- run chitragupta init again"
        ]

    def test_this_interpreter_without_the_hook_module_is_named(self, tmp_path, monkeypatch):
        package = tmp_path / "pkg" / "chitragupta"
        package.mkdir(parents=True)
        monkeypatch.setattr(
            terminal_policy_check.chitragupta, "__file__", str(package / "__init__.py")
        )
        self.profile(tmp_path, sys.executable, ("claude",))
        assert check(tmp_path) == [
            f"[policy] this chitragupta ({package}) has no terminal_hook.py, so the hook "
            "cannot start -- reinstall chitragupta and run chitragupta init again"
        ]

    def test_a_case_or_dot_spelling_of_this_interpreter_is_this_one(self, tmp_path, monkeypatch):
        spelled = str(Path(sys.executable).parent / "." / Path(sys.executable).name)
        self.profile(tmp_path, spelled, ("claude",))
        assert check(tmp_path)[0].startswith("[ok]")

    @pytest.mark.parametrize("harnesses", [("claude",), ("codex",), ("opencode",)])
    def test_a_policy_naming_another_root_is_named(self, tmp_path, monkeypatch, harnesses):
        original = tmp_path / "original"
        copy = tmp_path / "copy"
        original.mkdir()
        self.profile(original, sys.executable, harnesses)
        shutil.copytree(original, copy)
        monkeypatch.setenv("CODEX_HOME", str(tmp_path / "nowhere"))
        found = check(copy)
        assert (
            f"[policy] the terminal policy names another project's root ({original.resolve()}) "
            "-- run chitragupta init"
        ) in found
        assert not any(
            line.startswith("[policy] the terminal policy names") for line in check(original)
        )

    def test_a_policy_without_a_root_names_none(self, tmp_path):
        (tmp_path / ".claude").mkdir()
        rel = terminal_profile.PROFILED[0]
        data = terminal_profile.merged(rel, {}, None, None)
        (tmp_path / rel).write_text(json.dumps(data), encoding="utf-8")
        assert terminal_policy_check._recorded_roots(tmp_path) == []

    def test_a_root_flag_with_nothing_after_it_names_none(self, tmp_path):
        (tmp_path / ".opencode" / "chitragupta").mkdir(parents=True)
        (tmp_path / ".opencode" / "chitragupta" / "policy.json").write_text(
            json.dumps({"argv": ["python", "--root"]}), encoding="utf-8"
        )
        assert terminal_policy_check._recorded_roots(tmp_path) == []

    def test_a_posix_command_is_read_by_shlex(self, monkeypatch):
        monkeypatch.setattr(terminal_policy_check.os, "name", "posix")
        assert terminal_policy_check._words("'/a b/python' -I x") == ["/a b/python", "-I", "x"]

    def test_an_unparseable_command_falls_back_to_its_words(self, tmp_path, monkeypatch):
        monkeypatch.setattr(terminal_policy_check.os, "name", "posix")
        (tmp_path / ".claude").mkdir()
        command = "/some/python 'chitragupta.terminal_hook --root /x"
        settings = {"hooks": {"PreToolUse": [{"hooks": [{"command": command}]}]}}
        (tmp_path / ".claude" / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        assert terminal_policy_check._recorded_interpreters(tmp_path) == ["/some/python"]
        assert terminal_policy_check._recorded_roots(tmp_path) == ["/x"]

    def test_a_windows_quoted_command_is_read_by_its_quotes(self, tmp_path, monkeypatch):
        (tmp_path / ".claude").mkdir()
        command = (
            '"C:\\Program Files\\Python\\python.exe" "-I" "-c" '
            '"import runpy;chitragupta.terminal_hook" "claude" "--root" "C:\\proj" || exit 2'
        )
        settings = {"hooks": {"PreToolUse": [{"hooks": [{"command": command}]}]}}
        (tmp_path / ".claude" / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        monkeypatch.setattr(terminal_policy_check.os, "name", "nt")
        assert terminal_policy_check._recorded_interpreters(tmp_path) == [
            "C:\\Program Files\\Python\\python.exe"
        ]
        assert terminal_policy_check._recorded_roots(tmp_path) == ["C:\\proj"]

    @pytest.mark.skipif(os.name == "nt", reason="symbolic links")
    def test_python_and_python3_in_one_bin_are_one_interpreter(self, tmp_path, monkeypatch):
        base = tmp_path / "base-python"
        base.write_text("#!/bin/sh\n", encoding="utf-8")
        base.chmod(0o755)
        bin_dir = tmp_path / "venv" / "bin"
        bin_dir.mkdir(parents=True)
        for name in ("python", "python3"):
            (bin_dir / name).symlink_to(base)
        monkeypatch.setattr(terminal_policy_check.sys, "executable", str(bin_dir / "python"))
        self.profile(tmp_path, str(bin_dir / "python3"), ("claude",))
        assert check(tmp_path)[0].startswith("[ok]")

    def test_another_file_in_this_bin_is_not_this_interpreter(self, tmp_path, monkeypatch):
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        for name in ("python", "other"):
            (bin_dir / name).write_text("#!/bin/sh\n", encoding="utf-8")
            (bin_dir / name).chmod(0o755)
        monkeypatch.setattr(terminal_policy_check.sys, "executable", str(bin_dir / "python"))
        self.profile(tmp_path, str(bin_dir / "other"), ("claude",))
        assert "is not this chitragupta's" in check(tmp_path)[0]
