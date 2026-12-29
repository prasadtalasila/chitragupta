import importlib.metadata
import os
import sys

import pytest

import chitragupta.core.install as core_install
from chitragupta.cli import install
from chitragupta.core.refusals import Refusal
from tests.cli._purity import assert_renders_from_its_payload
from tests.conftest import run_python
from tests.kits.install import RecordedRun


class TestRefusals:
    @pytest.mark.parametrize("stage", ["python-deps", "dev-deps", "all", "gpu-torch"])
    def test_a_refused_stage_is_refused_by_name(self, stage, capsys):
        assert install.main([stage]) == 1
        err = capsys.readouterr().err
        assert stage in err
        assert core_install.REFUSED[stage] in err

    def test_refusal_never_touches_a_subprocess(self, monkeypatch):
        recorded = RecordedRun()
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        install.main(["python-deps"])
        assert recorded.calls == []


class TestOsDeps:
    def test_runs_the_shipped_script_with_the_os_deps_stage(self, monkeypatch):
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: f"/usr/bin/{b}")
        recorded = RecordedRun(returncode=0)
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        assert install.main(["os-deps"]) == 0
        ((command, _kwargs),) = recorded.calls
        assert command == ["/usr/bin/bash", str(core_install.SCRIPT), "os-deps"]

    def test_states_what_it_will_run_before_running_it(self, monkeypatch, capsys):
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: f"/usr/bin/{b}")
        monkeypatch.setattr(core_install.subprocess, "run", RecordedRun())
        install.main(["os-deps"])
        out = capsys.readouterr().out
        assert "About to run" in out
        assert "os-deps" in out

    def test_refuses_on_a_host_without_apt_get(self, monkeypatch, capsys):
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: None)
        recorded = RecordedRun()
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        assert install.main(["os-deps"]) == 1
        assert "Debian/Ubuntu" in capsys.readouterr().err
        assert recorded.calls == []

    def test_propagates_the_script_s_exit_code(self, monkeypatch):
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: f"/usr/bin/{b}")
        monkeypatch.setattr(core_install.subprocess, "run", RecordedRun(returncode=1))
        assert install.main(["os-deps"]) == 1


@pytest.fixture
def installed(monkeypatch):
    monkeypatch.setattr(importlib.metadata, "version", lambda _dist: "6.75.1")
    monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: "/usr/bin/bash")
    monkeypatch.setattr(core_install.sys, "platform", "linux")


@pytest.mark.parametrize("extra", ["enrich", "images"])
class TestExtras:
    def test_pip_installs_the_extra_then_matches_torch(self, monkeypatch, capsys, installed, extra):
        monkeypatch.setattr(core_install.sys, "executable", "/venv/bin/python")
        recorded = RecordedRun()
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        assert install.main([extra]) == 0
        assert [command for command, _kwargs in recorded.calls] == [
            ["/venv/bin/python", "-m", "pip", "install", f"chitragupta-cli[{extra}]==6.75.1"],
            ["/usr/bin/bash", str(core_install.SCRIPT), "gpu-torch"],
        ]
        assert "About to run" in capsys.readouterr().out

    def test_a_failing_pip_is_reported_not_swallowed(self, monkeypatch, installed, extra):
        recorded = RecordedRun(returncode=1)
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        assert install.main([extra]) == 1
        assert len(recorded.calls) == 1

    def test_a_failing_gpu_step_is_reported(self, monkeypatch, installed, extra):
        results = iter([0, 4])
        monkeypatch.setattr(
            core_install.subprocess, "run", lambda *a, **k: RecordedRun(returncode=next(results))
        )
        assert install.main([extra]) == 4

    def test_the_gpu_step_targets_the_running_interpreters_own_venv(
        self, monkeypatch, tmp_path, installed, extra
    ):
        base_python = tmp_path / "usr" / "bin" / "python3.13"
        base_python.parent.mkdir(parents=True)
        base_python.touch()
        venv_python = tmp_path / "some-venv" / "bin" / "python"
        venv_python.parent.mkdir(parents=True)
        venv_python.symlink_to(base_python)
        monkeypatch.setattr(core_install.sys, "executable", str(venv_python))
        recorded = RecordedRun()
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        assert install.main([extra]) == 0
        (_pip, (_command, kwargs)) = recorded.calls
        assert kwargs["env"]["CHITRAGUPTA_PYTHON"] == str(venv_python)
        assert "CHITRAGUPTA_PIP" not in kwargs["env"]

    def test_without_bash_the_extra_still_installs(self, monkeypatch, capsys, installed, extra):
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: None)
        recorded = RecordedRun()
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        assert install.main([extra]) == 0
        assert len(recorded.calls) == 1
        assert "pytorch.org" in capsys.readouterr().err

    def test_a_checkout_is_refused_with_its_equivalent(self, monkeypatch, capsys, extra):
        def not_installed(_dist):
            raise importlib.metadata.PackageNotFoundError

        monkeypatch.setattr(importlib.metadata, "version", not_installed)
        assert install.main([extra]) == 1
        assert core_install.CHECKOUT_EXTRA[extra] in capsys.readouterr().err


class TestMain:
    def test_an_unknown_stage_is_rejected_by_argparse(self, capsys):
        with pytest.raises(SystemExit) as excinfo:
            install.main(["not-a-real-stage"])
        assert excinfo.value.code != 0

    def test_help_exits_zero(self):
        with pytest.raises(SystemExit) as excinfo:
            install.main(["--help"])
        assert excinfo.value.code == 0

    def test_help_does_not_print_the_module_docstring(self):
        assert install.DESCRIPTION != install.__doc__
        assert "\n\n" not in install.DESCRIPTION

    def test_help_says_which_stages_actually_run(self, capsys):
        with pytest.raises(SystemExit):
            install.main(["--help"])
        out = capsys.readouterr().out
        for stage in ("os-deps", "enrich", "images", *core_install.REFUSED):
            assert stage in out
        assert "refuse" in out


class TestAboutToRun:
    def test_os_deps_says_it_needs_root_and_joins_with_spaces(self):
        line = install._about_to_run("os-deps", ["/usr/bin/bash", "my script.sh", "os-deps"])
        assert line == "About to run (needs root): /usr/bin/bash my script.sh os-deps"

    @pytest.mark.parametrize("extra", ["enrich", "images"])
    def test_an_extra_quotes_the_bracketed_requirement(self, extra):
        line = install._about_to_run(extra, ["py", "-m", "pip", "install", "a[b]==1"])
        assert line == "About to run: py -m pip install 'a[b]==1'"

    def test_gpu_torch_announces_nothing(self):
        assert install._about_to_run("gpu-torch", ["bash", "s", "gpu-torch"]) is None

    def test_another_event_prints_as_any_notice_does(self, capsys):
        install.render_event({"kind": "notice", "channel": "note", "text": "[note] x"})
        assert capsys.readouterr() == ("", "[note] x\n")

    def test_the_line_is_on_stdout_before_the_child_starts(self, monkeypatch, capsys):
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: f"/usr/bin/{b}")
        printed = []

        def child(command, **kwargs):
            printed.append(capsys.readouterr())
            return RecordedRun(returncode=0)

        monkeypatch.setattr(core_install.subprocess, "run", child)
        assert install.main(["os-deps"]) == 0
        expected = f"About to run (needs root): /usr/bin/bash {core_install.SCRIPT} os-deps\n"
        assert printed == [(expected, "")]
        assert capsys.readouterr() == ("", "")

    @pytest.mark.skipif(
        sys.platform == "win32", reason="the fake bash and apt-get are POSIX shell scripts"
    )
    @pytest.mark.parametrize("argv", [["chitragupta", "install"], ["chitragupta.install"]])
    @pytest.mark.parametrize("returncode", [0, 3])
    def test_a_piped_stdout_gets_the_line_first(self, tmp_path, argv, returncode):
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        for name in ("bash", "apt-get"):
            (bin_dir / name).write_text(
                f'#!/bin/sh\necho "fake {name}: $*"\nexit {returncode}\n', encoding="utf-8"
            )
            (bin_dir / name).chmod(0o755)
        env = {k: v for k, v in os.environ.items() if k != "PYTHONUNBUFFERED"}
        env["PATH"] = str(bin_dir)
        result = run_python("-m", *argv, "os-deps", cwd=tmp_path, env=env, encoding="utf-8")
        bash = bin_dir / "bash"
        assert result.stdout.splitlines() == [
            f"About to run (needs root): {bash} {core_install.SCRIPT} os-deps",
            f"fake bash: {core_install.SCRIPT} os-deps",
        ]
        assert result.returncode == returncode

    def test_the_gpu_step_prints_nothing_of_its_own(self, monkeypatch, capsys):
        monkeypatch.setattr(core_install.sys, "platform", "linux")
        monkeypatch.setattr(importlib.metadata, "version", lambda _dist: "6.75.1")
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: "/usr/bin/bash")
        monkeypatch.setattr(core_install.subprocess, "run", RecordedRun())
        assert install.main(["images"]) == 0
        assert capsys.readouterr().out.count("\n") == 1


class TestExitCode:
    @pytest.mark.parametrize("returncode", [0, 3, -9])
    def test_main_exits_with_the_childs_code(self, monkeypatch, returncode):
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: "/usr/bin/bash")
        monkeypatch.setattr(core_install.subprocess, "run", RecordedRun(returncode=returncode))
        assert install.main(["os-deps"]) == returncode

    @pytest.mark.parametrize("stage", ["python-deps", "dev-deps", "all"])
    def test_a_refused_stage_is_one_line_on_stderr(self, stage, capsys):
        assert install.main([stage]) == 1
        assert capsys.readouterr() == (
            "",
            f"'{stage}' is not reachable from an installed package -- "
            f"the pip equivalent is: {core_install.REFUSED[stage]}\n",
        )

    def test_a_refusal_it_does_not_raise_itself_escapes(self, monkeypatch):
        def refused(*_args, **_kwargs):
            raise Refusal("not install's")

        monkeypatch.setattr(install, "build_install", refused)
        with pytest.raises(Refusal, match="not install's"):
            install.main(["os-deps"])


class TestRenderText:
    def test_nothing_follows_the_child(self):
        assert install.render_text({"stage": "images", "commands": [], "returncode": 0}) == ""

    def test_it_renders_from_its_payload_alone(self, tmp_path, monkeypatch):
        payload = {"stage": "os-deps", "commands": [["bash", "s", "os-deps"]], "returncode": 1}
        assert_renders_from_its_payload(install.render_text, payload, tmp_path, monkeypatch)
