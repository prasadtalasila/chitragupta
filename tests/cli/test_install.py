import os
import sys

import pytest

import chitragupta.core.install as core_install
from chitragupta.cli import install
from chitragupta.core.refusals import Refusal
from tests.cli._purity import assert_renders_from_its_payload
from tests.conftest import RecordedRun, run_python


class TestRefusals:
    @pytest.mark.parametrize("stage", ["python-deps", "dev-deps", "all"])
    def test_a_repo_shaped_stage_is_refused_by_name(self, stage, capsys):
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


class TestEnrich:
    def test_pip_installs_the_extra_at_the_running_version(self, monkeypatch, capsys):
        monkeypatch.setattr(core_install.importlib.metadata, "version", lambda _dist: "6.75.1")
        monkeypatch.setattr(core_install.sys, "executable", "/venv/bin/python")
        recorded = RecordedRun()
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        assert install.main(["enrich"]) == 0
        ((command, _kwargs),) = recorded.calls
        assert command == [
            "/venv/bin/python",
            "-m",
            "pip",
            "install",
            "chitragupta-cli[enrich]==6.75.1",
        ]
        assert "About to run" in capsys.readouterr().out

    def test_a_failing_pip_is_reported_not_swallowed(self, monkeypatch):
        monkeypatch.setattr(core_install.importlib.metadata, "version", lambda _dist: "6.75.1")
        monkeypatch.setattr(core_install.subprocess, "run", RecordedRun(returncode=1))
        assert install.main(["enrich"]) == 1

    def test_a_checkout_is_refused_with_the_install_script_equivalent(self, monkeypatch, capsys):
        def not_installed(_dist):
            raise core_install.importlib.metadata.PackageNotFoundError

        monkeypatch.setattr(core_install.importlib.metadata, "version", not_installed)
        assert install.main(["enrich"]) == 1
        assert "bash scripts/install_full_pipeline.sh python-deps" in capsys.readouterr().err


class TestGpuTorch:
    def test_targets_the_running_interpreters_own_venv(self, monkeypatch, tmp_path):
        fake_python = tmp_path / "some-venv" / "bin" / "python"
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: "/usr/bin/bash")
        monkeypatch.setattr(core_install.sys, "executable", str(fake_python))
        recorded = RecordedRun()
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        assert install.main(["gpu-torch"]) == 0
        ((command, kwargs),) = recorded.calls
        assert command == ["/usr/bin/bash", str(core_install.SCRIPT), "gpu-torch"]
        assert kwargs["env"]["CHITRAGUPTA_PYTHON"] == str(fake_python)
        assert "CHITRAGUPTA_PIP" not in kwargs["env"]

    def test_stays_inside_the_venv_when_python_is_a_symlink(self, monkeypatch, tmp_path):
        base_python = tmp_path / "usr" / "bin" / "python3.13"
        base_python.parent.mkdir(parents=True)
        base_python.touch()
        venv_python = tmp_path / "some-venv" / "bin" / "python"
        venv_python.parent.mkdir(parents=True)
        venv_python.symlink_to(base_python)
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: "/usr/bin/bash")
        monkeypatch.setattr(core_install.sys, "executable", str(venv_python))
        recorded = RecordedRun()
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        assert install.main(["gpu-torch"]) == 0
        ((_command, kwargs),) = recorded.calls
        assert kwargs["env"]["CHITRAGUPTA_PYTHON"] == str(venv_python)

    def test_refuses_without_bash(self, monkeypatch, capsys):
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: None)
        recorded = RecordedRun()
        monkeypatch.setattr(core_install.subprocess, "run", recorded)
        assert install.main(["gpu-torch"]) == 1
        assert "bash" in capsys.readouterr().err
        assert recorded.calls == []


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
        for stage in ("os-deps", "gpu-torch", *core_install.REFUSED):
            assert stage in out
        assert "refuse" in out


class TestAboutToRun:
    def test_os_deps_says_it_needs_root_and_joins_with_spaces(self):
        line = install._about_to_run("os-deps", ["/usr/bin/bash", "my script.sh", "os-deps"])
        assert line == "About to run (needs root): /usr/bin/bash my script.sh os-deps"

    def test_enrich_quotes_the_bracketed_requirement(self):
        line = install._about_to_run("enrich", ["py", "-m", "pip", "install", "a[b]==1"])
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

    def test_gpu_torch_prints_nothing_of_its_own(self, monkeypatch, capsys):
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: "/usr/bin/bash")
        monkeypatch.setattr(core_install.subprocess, "run", RecordedRun())
        assert install.main(["gpu-torch"]) == 0
        assert capsys.readouterr() == ("", "")


class TestExitCode:
    @pytest.mark.parametrize("returncode", [0, 3, -9])
    def test_main_exits_with_the_childs_code(self, monkeypatch, returncode):
        monkeypatch.setattr(core_install.programs, "resolve_program", lambda b: "/usr/bin/bash")
        monkeypatch.setattr(core_install.subprocess, "run", RecordedRun(returncode=returncode))
        assert install.main(["gpu-torch"]) == returncode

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
        assert install.render_text({"stage": "gpu-torch", "command": [], "returncode": 0}) == ""

    def test_it_renders_from_its_payload_alone(self, tmp_path, monkeypatch):
        payload = {"stage": "os-deps", "command": ["bash", "s", "os-deps"], "returncode": 1}
        assert_renders_from_its_payload(install.render_text, payload, tmp_path, monkeypatch)
