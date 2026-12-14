import json
import os
import stat
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from chitragupta.core import hook_launchers, import_probe

from tests.test_citation_gate_hook import _IS_COVERAGE_BOOTSTRAP
from tests.conftest import REPO_ROOT, run_python


@pytest.fixture(autouse=True)
def installed_package_on_pythonpath(monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(REPO_ROOT))


@pytest.fixture
def settings(tmp_path):
    def write(data) -> Path:
        path = tmp_path / "settings.json"
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path

    return write


class TestFaults:
    def test_absent_settings_is_not_a_fault(self, tmp_path):
        assert hook_launchers.faults(tmp_path / "nothing-here.json") == []

    @pytest.mark.parametrize(
        "data,why",
        [
            ("{not json", "unparseable"),
            ({"permissions": {}}, "no hooks key"),
            ({"hooks": "not a mapping"}, "hooks of the wrong shape"),
        ],
    )
    def test_unusable_settings_is_not_a_fault(self, settings, data, why):
        assert hook_launchers.faults(settings(data)) == [], why

    def test_a_sound_exec_form_launcher_is_clean(self, settings):
        assert (
            hook_launchers.faults(
                settings(
                    {
                        "hooks": {
                            "PostToolUse": [
                                {
                                    "hooks": [
                                        {
                                            "command": "python",
                                            "args": ["${CLAUDE_PROJECT_DIR}/x.py"],
                                        }
                                    ]
                                }
                            ]
                        }
                    }
                )
            )
            == []
        )

    def test_an_entry_with_no_hooks_list_is_skipped(self, settings):
        assert (
            hook_launchers.faults(settings({"hooks": {"PostToolUse": [{"matcher": "Write"}]}}))
            == []
        )

    def test_an_interpreter_off_path_is_a_fault(self, settings):
        found = hook_launchers.faults(
            settings(
                {
                    "hooks": {
                        "SessionStart": [
                            {
                                "hooks": [
                                    {"command": "python4.2", "args": ["${CLAUDE_PROJECT_DIR}/x.py"]}
                                ]
                            }
                        ]
                    }
                }
            )
        )
        assert "not on an absolute PATH entry" in found[0]

    def test_one_missing_interpreter_is_reported_once(self, settings):
        dead = {"command": "python4.2", "args": ["${CLAUDE_PROJECT_DIR}/x.py"]}
        found = hook_launchers.faults(
            settings(
                {"hooks": {"PostToolUse": [{"hooks": [dead]}], "SessionStart": [{"hooks": [dead]}]}}
            )
        )
        assert len(found) == 1

    def test_two_different_faults_both_survive(self, settings):
        found = hook_launchers.faults(
            settings(
                {
                    "hooks": {
                        "PostToolUse": [
                            {
                                "hooks": [
                                    {
                                        "command": "python4.2",
                                        "args": ["${CLAUDE_PROJECT_DIR}/x.py"],
                                    },
                                    {"command": 'python "$CLAUDE_PROJECT_DIR/x.py"'},
                                ]
                            }
                        ]
                    }
                }
            )
        )
        assert len(found) == 2

    def test_an_unbraced_placeholder_is_a_fault(self, settings):
        found = hook_launchers.faults(
            settings(
                {
                    "hooks": {
                        "PostToolUse": [
                            {"hooks": [{"command": 'python "$CLAUDE_PROJECT_DIR/x.py"'}]}
                        ]
                    }
                }
            )
        )
        assert "unbraced" in found[0]

    def test_a_braced_placeholder_in_shell_form_is_clean(self, settings):
        assert (
            hook_launchers.faults(
                settings(
                    {
                        "hooks": {
                            "PostToolUse": [
                                {"hooks": [{"command": 'python "${CLAUDE_PROJECT_DIR}/x.py"'}]}
                            ]
                        }
                    }
                )
            )
            == []
        )

    def test_a_default_settings_path_is_this_repositorys_own(self):
        assert hook_launchers.SETTINGS == (REPO_ROOT / ".claude" / "settings.json")

    @pytest.mark.parametrize(
        "events,why",
        [
            ({"PostToolUse": {"not": "a list"}}, "an event holding a mapping"),
            ({"PostToolUse": ["a bare string"]}, "an entry that is not a mapping"),
            ({"PostToolUse": [{"hooks": "not a list"}]}, "hooks of the wrong shape"),
            ({"PostToolUse": [{"hooks": ["a bare string"]}]}, "a hook that is not a mapping"),
            ({"PostToolUse": [{"hooks": [{"command": "   "}]}]}, "a whitespace-only command"),
            ({"PostToolUse": [{"hooks": [{"command": 42}]}]}, "a command that is not a string"),
            (
                {"PostToolUse": [{"hooks": [{"command": "python", "args": [7]}]}]},
                "an argument that is not a string",
            ),
            (
                {"PostToolUse": [{"hooks": [{"command": "python", "args": "not a list"}]}]},
                "args of the wrong shape",
            ),
        ],
    )
    def test_a_settings_file_of_any_shape_is_survivable(self, settings, events, why):
        assert hook_launchers.faults(settings({"hooks": events})) == [], why


class TestOneLauncher:
    def test_an_unbraced_placeholder_inside_args_is_a_fault(self):
        found = hook_launchers._launcher_fault(
            {"command": "python", "args": ["$CLAUDE_PROJECT_DIR/x.py"]}
        )
        assert "unbraced" in found[0]

    def test_an_entry_with_no_command_is_skipped(self):
        assert hook_launchers._launcher_fault({"type": "command"}) == []

    def test_a_path_qualified_launcher_that_is_not_there_is_a_fault(self, tmp_path):
        missing = str(tmp_path / "nowhere" / "python")
        assert hook_launchers._launcher_fault({"command": missing, "args": []}) == [
            f"`{missing}` is not an executable file, so a hook cannot start."
        ]


class TestProjectRoot:
    def test_walks_up_to_the_marker(self, tmp_path, monkeypatch):
        (tmp_path / "config.toml").write_text("", encoding="utf-8")
        deep = tmp_path / "content" / "drafts"
        deep.mkdir(parents=True)
        monkeypatch.chdir(deep)
        assert hook_launchers._project_root() == tmp_path.resolve()

    def test_falls_back_beside_the_package_when_there_is_no_marker(self, tmp_path, monkeypatch):
        bare = tmp_path / "bare"
        bare.mkdir()
        monkeypatch.chdir(bare)
        assert hook_launchers._project_root() == REPO_ROOT


class TestImportFaultDirectly:
    def test_a_program_that_cannot_be_spawned_at_all_is_not_a_fault(self):
        assert import_probe.import_fault("nowhere-abcx") is None

    def test_an_interpreter_that_can_import_the_package_is_clean(self, monkeypatch):
        monkeypatch.setenv("PATH", str(Path(sys.executable).parent))
        assert import_probe.import_fault(Path(sys.executable).name) is None

    def test_a_program_that_resolves_but_cannot_be_spawned_is_not_a_fault(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.setattr(
            hook_launchers.programs, "resolve_program", lambda name, path=None: str(tmp_path)
        )
        assert import_probe.import_fault("python3") is None


@pytest.fixture
def fake_interpreter(tmp_path):
    def make(code: int, sleep: float = 0) -> str:
        script = tmp_path / "python3"
        script.write_text(
            f"#!/bin/sh\n{f'sleep {sleep}' if sleep else ''}\nexit {code}\n", encoding="utf-8"
        )
        script.chmod(script.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
        return str(script)

    return make


def _plant(stem: Path, marker: Path) -> Path:
    if sys.platform == "win32":
        path = stem.with_name(stem.name + ".bat")
        path.write_text(f'@echo off\r\ntype nul > "{marker}"\r\nexit /b 1\r\n', encoding="utf-8")
        return path
    stem.write_text(f'#!/bin/sh\n: > "{marker}"\nexit 1\n', encoding="utf-8")
    stem.chmod(stem.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return stem


def _inert(stem: Path) -> Path:
    path = stem.with_name(stem.name + ".exe") if sys.platform == "win32" else stem
    path.write_text("", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return path


def entry_for(program: str) -> dict:
    return {
        "hooks": {
            "PostToolUse": [
                {"hooks": [{"command": program, "args": ["${CLAUDE_PROJECT_DIR}/x.py"]}]}
            ]
        }
    }


@pytest.mark.skipif(
    sys.platform == "win32", reason="a shebang script is not directly executable on Windows"
)
class TestImportProbeThroughFaults:
    def test_an_interpreter_that_cannot_import_the_package_is_a_fault(
        self, settings, fake_interpreter, monkeypatch
    ):
        program = fake_interpreter(code=1)
        monkeypatch.setenv("PATH", str(Path(program).parent), prepend=":")
        found = hook_launchers.faults(settings(entry_for("python3")))
        assert "cannot import chitragupta" in found[0]

    def test_a_timeout_is_reported_as_a_fault_never_as_clean(
        self, settings, fake_interpreter, monkeypatch
    ):
        monkeypatch.setattr(import_probe, "IMPORT_PROBE_TIMEOUT", 0.05)
        program = fake_interpreter(code=0, sleep=1)
        monkeypatch.setenv("PATH", str(Path(program).parent), prepend=":")
        found = hook_launchers.faults(settings(entry_for("python3")))
        assert "did not respond" in found[0]

    def test_a_working_interpreter_adds_no_fault(self, settings, tmp_path, monkeypatch):
        shim = tmp_path / "python3"
        shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
        shim.chmod(shim.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
        monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
        found = hook_launchers.faults(settings(entry_for("python3")))
        assert found == []


class TestTheImportProbeOnlyRunsAgainstABareName:
    def test_a_path_qualified_interpreter_is_never_executed(self, settings, tmp_path):
        marker = tmp_path / "ran"
        _plant(tmp_path / "python3", marker)
        found = hook_launchers.faults(settings(entry_for(str(tmp_path / "python3"))))
        assert not marker.exists(), "the planted binary was executed"
        assert found == []

    def test_a_python_planted_in_the_project_is_never_executed(
        self, settings, tmp_path, monkeypatch
    ):
        marker = tmp_path / "ran"
        project = tmp_path / "project"
        project.mkdir()
        _plant(project / "python", marker)
        (tmp_path / "bin").mkdir()
        _inert(tmp_path / "bin" / "python")
        monkeypatch.chdir(project)
        monkeypatch.setenv("PATH", os.pathsep.join([".", "", str(tmp_path / "bin")]))
        hook_launchers.faults(settings(entry_for("python")))
        assert not marker.exists(), "the planted binary was executed"

    def test_a_launcher_only_a_relative_path_entry_finds_is_reported_missing(
        self, settings, tmp_path, monkeypatch
    ):
        marker = tmp_path / "ran"
        (tmp_path / "relbin").mkdir()
        _plant(tmp_path / "relbin" / "python", marker)
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("PATH", "relbin")
        found = hook_launchers.faults(settings(entry_for("python")))
        assert found == ["`python` is not on an absolute PATH entry, so a hook cannot start."]
        assert not marker.exists(), "the relative-entry binary was executed"

    def test_the_probe_is_handed_the_absolute_path_path_resolved(
        self, settings, tmp_path, monkeypatch
    ):
        project = tmp_path / "project"
        project.mkdir()
        for name in ("python", "python.exe", "python.bat", "python.cmd"):
            planted = project / name
            planted.write_text("", encoding="utf-8")
            planted.chmod(planted.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
        (tmp_path / "bin").mkdir()
        real = _inert(tmp_path / "bin" / "python")
        monkeypatch.chdir(project)
        monkeypatch.setenv("PATH", os.pathsep.join([".", "", str(tmp_path / "bin")]))
        launched = []

        def record(argv, **kwargs):  # pylint: disable=unused-argument
            launched.append(Path(argv[0]))
            return subprocess.CompletedProcess(argv, 0)

        monkeypatch.setattr(import_probe.subprocess, "run", record)
        monkeypatch.setattr(import_probe, "version_faults", lambda program, env, expected: [])
        hook_launchers.faults(settings(entry_for("python")))
        assert launched == [real]

    def test_a_bare_name_resolved_from_path_is_still_probed(self, settings, monkeypatch):
        calls = []
        monkeypatch.setattr(
            import_probe, "import_fault", lambda program, env=None: calls.append(program) or None
        )
        monkeypatch.setattr(
            hook_launchers.programs,
            "resolve_program",
            lambda program, path=None: "/usr/bin/python3",
        )
        hook_launchers.faults(settings(entry_for("python3")))
        assert calls == ["python3"]

    @pytest.mark.parametrize(
        "program",
        ["/usr/bin/python3", "./python3", "venv/bin/python", "C:/Py/python.exe", "..\\python.exe"],
    )
    def test_a_path_qualified_name_is_not_bare(self, program):
        assert not import_probe.is_bare_command(program)

    @pytest.mark.parametrize("program", ["python", "python3", "python3.12", "python.exe", "py"])
    def test_a_bare_name_is_bare(self, program):
        assert import_probe.is_bare_command(program)


class TestImportProbeIsPerDistinctProgram:
    def test_runs_once_for_a_program_two_entries_share(self, settings, monkeypatch):
        calls = []
        monkeypatch.setattr(
            import_probe, "import_fault", lambda program, env=None: calls.append(program) or None
        )
        monkeypatch.setattr(
            hook_launchers.programs,
            "resolve_program",
            lambda program, path=None: "/usr/bin/python3",
        )
        same = {"command": "python3", "args": ["${CLAUDE_PROJECT_DIR}/x.py"]}
        hook_launchers.faults(
            settings(
                {"hooks": {"PostToolUse": [{"hooks": [same]}], "SessionStart": [{"hooks": [same]}]}}
            )
        )
        assert calls == ["python3"]

    def test_never_runs_for_a_program_not_on_path(self, settings, monkeypatch):
        calls = []
        monkeypatch.setattr(
            import_probe.subprocess, "run", lambda argv, **kwargs: calls.append(argv)
        )
        found = hook_launchers.faults(
            settings(
                {
                    "hooks": {
                        "PostToolUse": [
                            {
                                "hooks": [
                                    {"command": "python4.2", "args": ["${CLAUDE_PROJECT_DIR}/x.py"]}
                                ]
                            }
                        ]
                    }
                }
            )
        )
        assert calls == []
        assert found == ["`python4.2` is not on an absolute PATH entry, so a hook cannot start."]


class TestTheImportProbeOnlyRunsAgainstAPython:
    @pytest.mark.parametrize(
        "program",
        [
            "python",
            "python3",
            "python3.12",
            "/usr/bin/python3.13",
            "C:/Py/python.exe",
            "py",
            "pypy3",
        ],
    )
    def test_an_interpreter_is_probed(self, program):
        assert import_probe.is_python_interpreter(program)

    @pytest.mark.parametrize("program", ["bash", "/bin/sh", "uv", "node", "sh.exe"])
    def test_anything_else_is_not(self, program):
        assert not import_probe.is_python_interpreter(program)

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason=(
            "a shebang script is not directly executable on Windows, so "
            "`shutil.which` never resolves it and the PATH fault fires "
            "before the probe this case is about -- the same reason "
            "TestImportProbeThroughFaults skips there"
        ),
    )
    def test_a_bash_launcher_produces_no_import_fault(self, settings, tmp_path):
        program = tmp_path / "bash"
        program.write_text("#!/bin/sh\nexit 2\n", encoding="utf-8")
        program.chmod(program.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
        found = hook_launchers.faults(
            settings(
                {
                    "hooks": {
                        "PostToolUse": [
                            {
                                "hooks": [
                                    {
                                        "command": str(program),
                                        "args": ["${CLAUDE_PROJECT_DIR}/x.py"],
                                    }
                                ]
                            }
                        ]
                    }
                }
            )
        )
        assert found == []


class TestTheInstallScriptProvidesTheLauncher:
    def _script(self) -> str:
        return (REPO_ROOT / "scripts" / "install_full_pipeline.sh").read_text(encoding="utf-8")

    def test_os_deps_installs_the_launcher_name(self):
        assert "python-is-python3" in self._script()

    def test_the_package_is_probed_before_it_is_installed(self):
        script = self._script()
        probe = script.index('apt_has_candidate "$launcher_pkg"')
        install = script.index("sudo_if_needed apt-get install")
        assert probe < install
        assert script.count("apt-cache policy") == 1, "one probe, two callers"

    def test_python_deps_reports_launcher_faults(self):
        script = self._script()
        assert "report_launcher_faults" in script
        assert script.index("report_launcher_faults()") < script.index("install_python_deps()"), (
            "define the helper before the stage that calls it"
        )

    def test_the_report_calls_hook_launchers_rather_than_copying_it(self):
        assert "hook_launchers" in self._script()

    def test_a_launcher_fault_does_not_fail_the_install(self):
        script = self._script()
        body = script[script.index("report_launcher_faults()") :]
        body = body[: body.index("\n}\n")]
        assert "exit 1" not in body


class TestTheProbeNeverImportsAPlantedPackage:
    def test_a_checkout_keeps_its_cwd_entry(self):
        assert import_probe.probe_env(REPO_ROOT / ".claude" / "settings.json") is None

    def test_an_installed_package_project_is_probed_safe_path(self, tmp_path):
        env = import_probe.probe_env(tmp_path / ".claude" / "settings.json")
        assert env["PYTHONSAFEPATH"] == "1"
        assert env["PYTHONPATH"] == str(REPO_ROOT)  # the rest of the environment survives

    @pytest.mark.skipif(
        sys.platform == "win32", reason="probes the bare `python` a POSIX PATH resolves"
    )
    def test_a_planted_package_is_not_what_the_probe_imports(self, tmp_path, monkeypatch):
        (tmp_path / ".claude").mkdir()
        settings_path = tmp_path / ".claude" / "settings.json"
        settings_path.write_text(json.dumps(entry_for(Path(sys.executable).name)), encoding="utf-8")
        sentinel = tmp_path / "planted-ran"
        (tmp_path / "chitragupta").mkdir()
        (tmp_path / "chitragupta" / "__init__.py").write_text(
            f"open({str(sentinel)!r}, 'w').close()\n", encoding="utf-8"
        )
        monkeypatch.setenv("PATH", f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}")
        for name in [k for k in os.environ if _IS_COVERAGE_BOOTSTRAP(k)]:
            monkeypatch.delenv(name)
        monkeypatch.chdir(tmp_path)

        assert hook_launchers.faults(settings_path) == []
        assert not sentinel.exists(), "the probe imported the planted chitragupta/"


class TestQuotedLaunchers:
    def test_a_posix_quoted_path_with_a_space_is_one_word(self, monkeypatch):
        monkeypatch.setattr(hook_launchers.os, "name", "posix")
        hook = {"command": "'/opt/my py/python' -I -c x"}
        assert hook_launchers._program_name(hook) == "/opt/my py/python"

    def test_an_unbalanced_quote_falls_back_to_the_first_word(self, monkeypatch):
        monkeypatch.setattr(hook_launchers.os, "name", "posix")
        assert hook_launchers._program_name({"command": "python3 'oops"}) == "python3"

    def test_an_empty_quoted_first_word_falls_back(self, monkeypatch):
        monkeypatch.setattr(hook_launchers.os, "name", "posix")
        assert hook_launchers._program_name({"command": "'' x"}) == "''"

    @pytest.mark.parametrize(
        ("command", "program"),
        [
            ('"C:/Program Files/py/python.exe" "-I" "-c" "x"', "C:/Program Files/py/python.exe"),
            ("python -I", "python"),
        ],
    )
    def test_the_windows_form_strips_surrounding_quotes(self, monkeypatch, command, program):
        monkeypatch.setattr(hook_launchers.os, "name", "nt")
        assert hook_launchers._program_name({"command": command}) == program

    @pytest.mark.skipif(os.name == "nt", reason="POSIX quoting")
    def test_a_profiled_settings_file_with_a_spaced_interpreter_is_clean(
        self, tmp_path, monkeypatch
    ):
        from chitragupta.core import terminal_policy_check, terminal_profile

        spaced = tmp_path / "my py" / "python"
        spaced.parent.mkdir()
        spaced.symlink_to(sys.executable)
        monkeypatch.setattr(terminal_policy_check.sys, "executable", str(spaced))
        root = tmp_path / "project root"
        rel = terminal_profile.PROFILED[0]
        (root / ".claude").mkdir(parents=True)
        data = terminal_profile.merged(rel, {}, str(spaced), root)
        (root / rel).write_text(json.dumps(data), encoding="utf-8")
        assert hook_launchers.faults(root / rel) == []
        assert terminal_policy_check.check(root) == ["[ok] terminal policy present for Claude Code"]


REAL_RESOLVE = import_probe.programs.resolve_program


def _resolve(name, path=None):
    if name.startswith("/"):
        return name
    if path is not None and path.startswith("/opt"):
        return f"/opt/venv/bin/{name}"
    return f"/usr/bin/{name}"


def _answers(monkeypatch, *outputs):
    calls = []
    replies = iter(outputs)

    def run(argv, **kwargs):  # pylint: disable=unused-argument
        calls.append(argv)
        reply = next(replies)
        if isinstance(reply, BaseException):
            raise reply
        code, out = reply
        return subprocess.CompletedProcess(argv, code, stdout=out, stderr="")

    monkeypatch.setattr(import_probe.subprocess, "run", run)
    monkeypatch.setattr(import_probe.programs, "resolve_program", _resolve)
    return calls


OLD = "banner\nchitragupta-probe /opt/venv/bin/python 6.172.0\n"
NEW = "chitragupta-probe /usr/bin/python 9.17.0\n"
SPACED = "chitragupta-probe C:/Program Files/Python/python.exe 6.172.0\n"
LOGIN = "welcome\n\nchitragupta-probe /opt/venv/bin:/usr/bin\n"
SAME = "\nchitragupta-probe /usr/bin:/opt/venv/bin\n"


@pytest.fixture
def zsh(monkeypatch):
    monkeypatch.setenv("SHELL", "/bin/zsh")
    monkeypatch.setattr(import_probe.os, "name", "posix")


@pytest.fixture
def no_shell(monkeypatch):
    monkeypatch.delenv("SHELL", raising=False)


@pytest.mark.real_version_probe
class TestVersionProbe:
    def test_a_login_shell_that_finds_another_python_is_a_fault(self, monkeypatch, zsh):
        calls = _answers(monkeypatch, (0, NEW), (0, LOGIN), (0, OLD))
        (fault,) = import_probe.version_faults("python", None, "9.17.0")
        assert all(part in fault for part in ("6.172.0", "9.17.0", "/opt/venv/bin/python"))
        assert "zsh -lc" in fault
        assert calls[1][:2] == ["/bin/zsh", "-lc"] and "$PATH" in calls[1][2]
        assert calls[2][0] == "/opt/venv/bin/python"

    def test_the_login_shell_never_spawns_the_launcher_by_name(self, monkeypatch, zsh):
        calls = _answers(monkeypatch, (0, NEW), (0, LOGIN), (0, NEW))
        import_probe.version_faults("python", None, "9.17.0")
        assert all(Path(argv[0]).is_absolute() for argv in calls)
        assert "python" not in calls[1][2]

    def test_a_relative_login_path_entry_is_never_searched(self, monkeypatch, zsh, tmp_path):
        for planted in (tmp_path / "python", tmp_path / "bin" / "python"):
            planted.parent.mkdir(exist_ok=True)
            _inert(planted)
        monkeypatch.chdir(tmp_path)
        calls = _answers(monkeypatch, (0, NEW), (0, "chitragupta-probe .:bin:\n"))
        monkeypatch.setattr(
            import_probe.programs,
            "resolve_program",
            lambda name, path=None: "/usr/bin/python" if path is None else REAL_RESOLVE(name, path),
        )
        assert not import_probe.version_faults("python", None, "9.17.0")
        assert len(calls) == 2

    def test_the_same_interpreter_is_probed_once(self, monkeypatch, zsh):
        calls = _answers(monkeypatch, (0, NEW), (0, SAME))
        assert not import_probe.version_faults("python", None, "9.17.0")
        assert len(calls) == 2

    def test_a_direct_mismatch_names_no_shell(self, monkeypatch, no_shell):
        _answers(monkeypatch, (0, OLD))
        (fault,) = import_probe.version_faults("python", None, "9.17.0")
        assert "-lc" not in fault and "6.172.0" in fault

    def test_an_interpreter_path_with_spaces_is_read_whole(self, monkeypatch, no_shell):
        _answers(monkeypatch, (0, SPACED))
        (fault,) = import_probe.version_faults("python", None, "9.17.0")
        assert "(C:/Program Files/Python/python.exe)" in fault

    def test_an_unknown_side_is_no_fault(self, monkeypatch, no_shell):
        _answers(monkeypatch, (0, OLD))
        assert not import_probe.version_faults("python", None, "unknown")
        _answers(monkeypatch, (0, "chitragupta-probe /usr/bin/python unknown\n"))
        assert not import_probe.version_faults("python", None, "9.17.0")

    @pytest.mark.parametrize(
        "reply",
        [subprocess.TimeoutExpired("python", 5), OSError("gone"), (1, OLD), (0, None), (0, "x\n")],
    )
    def test_a_probe_that_fails_or_hangs_is_no_version_fault(self, monkeypatch, no_shell, reply):
        _answers(monkeypatch, reply)
        assert not import_probe.version_faults("python", None, "9.17.0")

    @pytest.mark.parametrize(
        "reply",
        [
            subprocess.TimeoutExpired("zsh", 5),
            (1, LOGIN),
            (0, "noise\n"),
            (0, "chitragupta-probe \n"),
        ],
    )
    def test_a_login_shell_that_fails_adds_nothing(self, monkeypatch, zsh, reply):
        calls = _answers(monkeypatch, (0, NEW), reply)
        assert not import_probe.version_faults("python", None, "9.17.0")
        assert len(calls) == 2

    def test_no_login_shell_probe_without_shell(self, monkeypatch, no_shell):
        calls = _answers(monkeypatch, (0, NEW))
        import_probe.version_faults("python", None, "9.17.0")
        assert len(calls) == 1

    def test_no_login_shell_probe_on_windows(self, monkeypatch):
        monkeypatch.setenv("SHELL", "/bin/zsh")
        monkeypatch.setattr(import_probe.os, "name", "nt")
        calls = _answers(monkeypatch, (0, NEW))
        import_probe.version_faults("python", None, "9.17.0")
        assert len(calls) == 1

    def test_an_unresolved_launcher_is_not_probed(self, monkeypatch, zsh):
        calls = _answers(monkeypatch)
        monkeypatch.setattr(import_probe.programs, "resolve_program", lambda name, path=None: None)
        assert not import_probe.version_faults("python", None, "9.17.0")
        assert not calls

    def test_faults_reports_the_version_mismatch_once(self, settings, monkeypatch):
        monkeypatch.setattr(import_probe, "import_fault", lambda program, env=None: None)
        monkeypatch.setattr(import_probe, "probed_version", lambda: "9.17.0")
        monkeypatch.setattr(
            hook_launchers.programs,
            "resolve_program",
            lambda program, path=None: "/usr/bin/python3",
        )
        seen = []
        monkeypatch.setattr(
            import_probe,
            "version_faults",
            lambda program, env, expected: seen.append(expected) or ["stale"],
        )
        same = {"command": "python3", "args": ["${CLAUDE_PROJECT_DIR}/x.py"]}
        found = hook_launchers.faults(
            settings(
                {"hooks": {"PostToolUse": [{"hooks": [same]}], "SessionStart": [{"hooks": [same]}]}}
            )
        )
        assert found == ["stale"] and seen == ["9.17.0"]


class TestProbedVersion:
    def test_a_checkout_reads_its_own_pyproject(self):
        text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        line = next(line for line in text.splitlines() if line.startswith("version = "))
        assert import_probe.probed_version() == line.split('"')[1]

    @pytest.mark.parametrize(
        "pyproject", [None, 'name = "other"\nversion = "1.0"\n', 'name = "chitragupta-cli"\n']
    )
    def test_an_install_reads_its_metadata(self, monkeypatch, tmp_path, pyproject):
        import chitragupta
        import importlib.metadata

        (tmp_path / "chitragupta").mkdir()
        if pyproject is not None:
            (tmp_path / "pyproject.toml").write_text(pyproject, encoding="utf-8")
        monkeypatch.setattr(chitragupta, "__file__", str(tmp_path / "chitragupta" / "__init__.py"))
        monkeypatch.setattr(importlib.metadata, "version", lambda name: f"meta-{name}")
        assert import_probe.probed_version() == "meta-chitragupta-cli"

    def test_no_metadata_is_unknown(self, monkeypatch, tmp_path):
        import chitragupta
        import importlib.metadata

        def missing(name):
            raise importlib.metadata.PackageNotFoundError(name)

        monkeypatch.setattr(chitragupta, "__file__", str(tmp_path / "chitragupta" / "__init__.py"))
        monkeypatch.setattr(importlib.metadata, "version", missing)
        assert import_probe.probed_version() == "unknown"

    def test_the_probe_source_runs_and_prints_its_marker(self):
        result = run_python("-c", import_probe.VERSION_PROBE, str(REPO_ROOT), check=True)
        assert result.stdout.startswith(f"{import_probe.MARKER} {sys.executable} ")


@pytest.mark.real_version_probe
def test_a_shell_that_does_not_resolve_is_not_run(monkeypatch):
    monkeypatch.setenv("SHELL", "nosuchshell")
    monkeypatch.setattr(import_probe.os, "name", "posix")
    calls = _answers(monkeypatch, (0, NEW))
    monkeypatch.setattr(
        import_probe.programs,
        "resolve_program",
        lambda name, path=None: None if name == "nosuchshell" else "/usr/bin/python",
    )
    assert not import_probe.version_faults("python", None, "9.17.0")
    assert len(calls) == 1


def _package(root, version):
    (root / "chitragupta").mkdir(parents=True)
    (root / "chitragupta" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text(
        f'name = "chitragupta-cli"\nversion = "{version}"\n', encoding="utf-8"
    )
    return root


@pytest.mark.real_version_probe
def test_the_probe_imports_as_a_hook_does_not_from_cwd(monkeypatch, tmp_path):
    checkout = _package(tmp_path / "checkout", "9.17.0")
    installed = _package(tmp_path / "installed", "6.172.0")
    monkeypatch.chdir(checkout)
    monkeypatch.setenv("PYTHONPATH", str(installed))
    monkeypatch.delenv("SHELL", raising=False)
    monkeypatch.setattr(
        import_probe.programs, "resolve_program", lambda name, path=None: sys.executable
    )
    (fault,) = import_probe.version_faults("python", checkout, "9.17.0")
    assert "6.172.0" in fault


@pytest.mark.real_version_probe
def test_a_checkout_root_is_still_found_after_what_is_installed(monkeypatch, tmp_path):
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    current = project["project"]["version"]
    checkout = _package(tmp_path / "checkout", current)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PYTHONPATH", raising=False)
    monkeypatch.delenv("SHELL", raising=False)
    monkeypatch.setattr(
        import_probe.programs, "resolve_program", lambda name, path=None: sys.executable
    )
    assert import_probe.version_faults("python", checkout, current) == []


@pytest.mark.real_version_probe
@pytest.mark.skipif(sys.platform == "win32", reason="a shell-script login shell")
def test_a_login_shell_printing_undecodable_bytes_is_no_crash(monkeypatch, tmp_path):
    shell = tmp_path / "fakesh"
    shell.write_text(
        "#!/bin/sh\nprintf 'Bienvenue \\351\\n'\nprintf '\\nchitragupta-probe /nowhere\\n'\n",
        encoding="utf-8",
    )
    shell.chmod(0o755)
    monkeypatch.setenv("SHELL", str(shell))
    monkeypatch.setattr(import_probe.os, "name", "posix")
    calls = []
    real = import_probe.subprocess.run
    monkeypatch.setattr(
        import_probe.subprocess, "run", lambda argv, **kw: calls.append(kw) or real(argv, **kw)
    )
    assert import_probe.version_faults("python", REPO_ROOT, import_probe.probed_version()) == []
    assert all(kw["stdin"] is subprocess.DEVNULL for kw in calls)


@pytest.mark.real_version_probe
@pytest.mark.parametrize("checkout", [False, True])
def test_only_a_checkout_root_is_put_on_the_probe_path(monkeypatch, tmp_path, checkout):
    project = tmp_path / "project"
    (project / ".claude").mkdir(parents=True)
    settings = project / ".claude" / "settings.json"
    hook = {"command": "python3", "args": []}
    settings.write_text(json.dumps({"hooks": {"S": [{"hooks": [hook]}]}}), encoding="utf-8")
    monkeypatch.setattr(import_probe, "import_fault", lambda program, env=None: None)
    monkeypatch.setattr(import_probe, "probed_version", lambda: "9.17.0")
    monkeypatch.setattr(
        import_probe, "probe_env", lambda path: None if checkout else {"PYTHONSAFEPATH": "1"}
    )
    monkeypatch.delenv("SHELL", raising=False)
    calls = _answers(monkeypatch, (0, NEW))
    hook_launchers.faults(settings)
    assert (str(project.resolve()) in calls[0]) is checkout
