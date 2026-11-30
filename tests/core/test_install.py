import pytest

import chitragupta.core.install as install
from tests.conftest import RecordedRun


class TestRemedy:
    def test_names_the_shipped_command(self):
        assert install.remedy("os-deps") == "`chitragupta install os-deps`"

    @pytest.mark.parametrize("stage", ["python-deps", "nonsense"])
    def test_a_stage_that_does_not_run_is_refused(self, stage):
        with pytest.raises(ValueError):
            install.remedy(stage)


class TestEnrichRemedy:
    def test_names_the_command_for_each_project_shape(self):
        text = install.enrich_remedy()
        assert "in a git checkout, `bash scripts/install_full_pipeline.sh python-deps`" in text
        assert "in an installed project, `chitragupta install enrich`" in text


@pytest.fixture
def every_program(monkeypatch):
    monkeypatch.setattr(install.programs, "resolve_program", lambda b: f"/usr/bin/{b}")


class TestPlanInstall:
    def test_os_deps_runs_the_shipped_script(self, every_program):
        assert install.plan_install("os-deps") == ["/usr/bin/bash", str(install.SCRIPT), "os-deps"]

    def test_enrich_pins_the_running_version(self, monkeypatch):
        monkeypatch.setattr(install.importlib.metadata, "version", lambda _dist: "6.75.1")
        monkeypatch.setattr(install.sys, "executable", "/venv/bin/python")
        assert install.plan_install("enrich") == [
            "/venv/bin/python",
            "-m",
            "pip",
            "install",
            "chitragupta-cli[enrich]==6.75.1",
        ]

    def test_gpu_torch_runs_the_shipped_script(self, every_program):
        assert install.plan_install("gpu-torch")[1:] == [
            str(install.SCRIPT),
            "gpu-torch",
        ]

    @pytest.mark.parametrize("stage", ["python-deps", "dev-deps", "all"])
    def test_a_repo_shaped_stage_is_refused(self, stage):
        with pytest.raises(install.InstallRefused, match=stage):
            install.plan_install(stage)

    @pytest.mark.parametrize("stage", ["os-deps", "gpu-torch"])
    def test_no_bash_is_refused(self, monkeypatch, stage):
        monkeypatch.setattr(install.programs, "resolve_program", lambda b: None)
        with pytest.raises(install.InstallRefused, match="bash"):
            install.plan_install(stage)

    def test_a_checkout_refuses_enrich(self, monkeypatch):
        def not_installed(_dist):
            raise install.importlib.metadata.PackageNotFoundError

        monkeypatch.setattr(install.importlib.metadata, "version", not_installed)
        with pytest.raises(install.InstallRefused, match="python-deps") as raised:
            install.plan_install("enrich")
        assert raised.value.__suppress_context__


class TestTheChild:
    def test_it_inherits_the_streams(self, monkeypatch, every_program):
        recorded = RecordedRun(returncode=4)
        monkeypatch.setattr(install.subprocess, "run", recorded)
        assert install.build_install("os-deps")["returncode"] == 4
        assert recorded.calls == [
            (["/usr/bin/bash", str(install.SCRIPT), "os-deps"], {"check": False})
        ]

    def test_gpu_torch_names_the_running_interpreter(self, monkeypatch, every_program):
        recorded = RecordedRun()
        monkeypatch.setattr(install.subprocess, "run", recorded)
        monkeypatch.setattr(install.sys, "executable", "/venv/bin/python")
        install.build_install("gpu-torch")
        ((_command, kwargs),) = recorded.calls
        assert set(kwargs) == {"check", "env"}
        assert kwargs["env"]["CHITRAGUPTA_PYTHON"] == "/venv/bin/python"


class TestBuildInstall:
    def test_the_plan_leaves_as_an_event_before_the_child_starts(self, monkeypatch, every_program):
        order = []

        def child(command, **kwargs):
            order.append("child")
            return RecordedRun(returncode=2)

        monkeypatch.setattr(install.subprocess, "run", child)
        payload = install.build_install("os-deps", on_event=order.append)
        command = ["/usr/bin/bash", str(install.SCRIPT), "os-deps"]
        assert order == [
            {"kind": "install_starting", "stage": "os-deps", "command": command},
            "child",
        ]
        assert payload == {"stage": "os-deps", "command": command, "returncode": 2}

    def test_a_refusal_emits_nothing_and_starts_nothing(self, monkeypatch):
        recorded, seen = RecordedRun(), []
        monkeypatch.setattr(install.subprocess, "run", recorded)
        with pytest.raises(install.InstallRefused):
            install.build_install("all", on_event=seen.append)
        assert (seen, recorded.calls) == ([], [])

    def test_with_no_sink_the_event_is_dropped(self, monkeypatch, every_program, capsys):
        monkeypatch.setattr(install.subprocess, "run", RecordedRun())
        assert install.build_install("gpu-torch")["returncode"] == 0
        assert capsys.readouterr() == ("", "")


def test_the_verdict_is_the_childs_return_code():
    assert install.install_verdict({"stage": "os-deps", "command": [], "returncode": 7}) == 7
