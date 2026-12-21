import pytest

import chitragupta.core.install as install
from tests.conftest import RecordedRun


class TestRemedy:
    @pytest.mark.parametrize("stage", ["os-deps", "enrich", "images"])
    def test_names_the_shipped_command(self, stage):
        assert install.remedy(stage) == f"`chitragupta install {stage}`"

    @pytest.mark.parametrize("stage", ["python-deps", "gpu-torch", "nonsense"])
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
    monkeypatch.setattr(install.sys, "platform", "linux")


def _planned(monkeypatch, stage):
    recorded = RecordedRun()
    monkeypatch.setattr(install.subprocess, "run", recorded)
    install.build_install(stage)
    return [command for command, _kwargs in recorded.calls]


class TestTheSteps:
    def test_os_deps_runs_the_shipped_script(self, monkeypatch, every_program):
        assert _planned(monkeypatch, "os-deps") == [
            ["/usr/bin/bash", str(install.SCRIPT), "os-deps"]
        ]

    @pytest.mark.parametrize("extra", ["enrich", "images"])
    def test_an_extra_pins_the_running_version_then_matches_torch_to_the_driver(
        self, monkeypatch, every_program, extra
    ):
        monkeypatch.setattr(install.importlib.metadata, "version", lambda _dist: "6.75.1")
        monkeypatch.setattr(install.sys, "executable", "/venv/bin/python")
        assert _planned(monkeypatch, extra) == [
            ["/venv/bin/python", "-m", "pip", "install", f"chitragupta-cli[{extra}]==6.75.1"],
            ["/usr/bin/bash", str(install.SCRIPT), "gpu-torch"],
        ]

    def test_without_bash_the_gpu_step_is_skipped_with_a_note(self, monkeypatch):
        monkeypatch.setattr(install.programs, "resolve_program", lambda b: None)
        monkeypatch.setattr(install.importlib.metadata, "version", lambda _dist: "6.75.1")
        monkeypatch.setattr(install.sys, "executable", "/venv/bin/python")
        recorded, seen = RecordedRun(), []
        monkeypatch.setattr(install.subprocess, "run", recorded)
        install.build_install("images", on_event=seen.append)
        assert [command for command, _kwargs in recorded.calls] == [
            ["/venv/bin/python", "-m", "pip", "install", "chitragupta-cli[images]==6.75.1"]
        ]
        _starting, notice = seen
        assert notice["kind"] == "notice"
        assert "https://pytorch.org/get-started/locally/" in notice["text"]

    def test_on_windows_the_gpu_step_is_skipped_even_with_a_bash(self, monkeypatch, every_program):
        monkeypatch.setattr(install.importlib.metadata, "version", lambda _dist: "6.75.1")
        monkeypatch.setattr(install.sys, "platform", "win32")
        recorded, seen = RecordedRun(), []
        monkeypatch.setattr(install.subprocess, "run", recorded)
        install.build_install("enrich", on_event=seen.append)
        assert len(recorded.calls) == 1
        assert any("pytorch.org" in str(event.get("text")) for event in seen)

    def test_the_skip_note_waits_for_pip_to_succeed(self, monkeypatch):
        monkeypatch.setattr(install.programs, "resolve_program", lambda b: None)
        monkeypatch.setattr(install.importlib.metadata, "version", lambda _dist: "6.75.1")
        monkeypatch.setattr(install.subprocess, "run", RecordedRun(returncode=2))
        seen = []
        install.build_install("images", on_event=seen.append)
        assert [event["kind"] for event in seen] == ["install_starting"]

    def test_gpu_torch_is_refused_naming_enrich(self, monkeypatch):
        with pytest.raises(install.InstallRefused, match="chitragupta install enrich"):
            _planned(monkeypatch, "gpu-torch")

    @pytest.mark.parametrize("stage", ["python-deps", "dev-deps", "all"])
    def test_a_repo_shaped_stage_is_refused(self, monkeypatch, stage):
        with pytest.raises(install.InstallRefused, match=stage):
            _planned(monkeypatch, stage)

    def test_no_bash_refuses_os_deps(self, monkeypatch):
        monkeypatch.setattr(install.programs, "resolve_program", lambda b: None)
        with pytest.raises(install.InstallRefused, match="bash"):
            _planned(monkeypatch, "os-deps")

    def test_a_checkout_refuses_enrich(self, monkeypatch):
        def not_installed(_dist):
            raise install.importlib.metadata.PackageNotFoundError

        monkeypatch.setattr(install.importlib.metadata, "version", not_installed)
        with pytest.raises(install.InstallRefused, match="python-deps") as raised:
            _planned(monkeypatch, "enrich")
        assert raised.value.__suppress_context__

    def test_a_checkout_refuses_images_naming_uv_sync(self, monkeypatch):
        def not_installed(_dist):
            raise install.importlib.metadata.PackageNotFoundError

        monkeypatch.setattr(install.importlib.metadata, "version", not_installed)
        with pytest.raises(
            install.InstallRefused, match="uv sync --active --inexact --locked --extra images"
        ):
            _planned(monkeypatch, "images")


class TestTheChild:
    def test_it_inherits_the_streams(self, monkeypatch, every_program):
        recorded = RecordedRun(returncode=4)
        monkeypatch.setattr(install.subprocess, "run", recorded)
        assert install.build_install("os-deps")["returncode"] == 4
        assert recorded.calls == [
            (["/usr/bin/bash", str(install.SCRIPT), "os-deps"], {"check": False})
        ]

    def test_only_the_gpu_step_names_the_running_interpreter(self, monkeypatch, every_program):
        monkeypatch.setattr(install.importlib.metadata, "version", lambda _dist: "6.75.1")
        recorded = RecordedRun()
        monkeypatch.setattr(install.subprocess, "run", recorded)
        monkeypatch.setattr(install.sys, "executable", "/venv/bin/python")
        install.build_install("enrich")
        ((_pip, pip_kwargs), (_gpu, gpu_kwargs)) = recorded.calls
        assert pip_kwargs == {"check": False}
        assert gpu_kwargs["env"]["CHITRAGUPTA_PYTHON"] == "/venv/bin/python"

    def test_a_failing_pip_stops_before_the_gpu_step(self, monkeypatch, every_program):
        monkeypatch.setattr(install.importlib.metadata, "version", lambda _dist: "6.75.1")
        recorded = RecordedRun(returncode=3)
        monkeypatch.setattr(install.subprocess, "run", recorded)
        payload = install.build_install("images")
        assert payload["returncode"] == 3
        assert len(recorded.calls) == 1
        assert payload["commands"] == [recorded.calls[0][0]]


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
        assert payload == {"stage": "os-deps", "commands": [command], "returncode": 2}

    def test_a_refusal_emits_nothing_and_starts_nothing(self, monkeypatch):
        recorded, seen = RecordedRun(), []
        monkeypatch.setattr(install.subprocess, "run", recorded)
        with pytest.raises(install.InstallRefused):
            install.build_install("all", on_event=seen.append)
        assert (seen, recorded.calls) == ([], [])

    def test_each_step_leaves_as_an_event_before_it_starts(self, monkeypatch, every_program):
        monkeypatch.setattr(install.importlib.metadata, "version", lambda _dist: "6.75.1")
        monkeypatch.setattr(install.subprocess, "run", RecordedRun())
        seen = []
        payload = install.build_install("enrich", on_event=seen.append)
        assert [event["stage"] for event in seen] == ["enrich", "gpu-torch"]
        assert [event["command"] for event in seen] == payload["commands"]

    def test_with_no_sink_the_event_is_dropped(self, monkeypatch, every_program, capsys):
        monkeypatch.setattr(install.importlib.metadata, "version", lambda _dist: "6.75.1")
        monkeypatch.setattr(install.subprocess, "run", RecordedRun())
        assert install.build_install("enrich")["returncode"] == 0
        assert capsys.readouterr() == ("", "")


def test_the_verdict_is_the_childs_return_code():
    assert install.install_verdict({"stage": "os-deps", "commands": [], "returncode": 7}) == 7
