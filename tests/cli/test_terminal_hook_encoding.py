import json
import os

import pytest

from tests.cli.test_terminal_hook import other_project
from tests.conftest import run_python

START = "from chitragupta.cli.terminal_hook import main; main()"
OTHERS = ["codex", "opencode"]


@pytest.fixture
def project(tmp_path):
    return other_project(tmp_path)


def _on_a_windows_code_page(root, harness, line, *, sent_as="utf-8", form=()):
    home = str(root.parent / "home")
    env = {
        "PATH": "/usr/bin",
        **{key: os.environ[key] for key in ("SYSTEMROOT",) if key in os.environ},
        **dict.fromkeys(("HOME", "USERPROFILE", "XDG_STATE_HOME", "LOCALAPPDATA"), home),
        "CHITRAGUPTA_PROJECT": str(root),
        "PYTHONIOENCODING": "cp1252",
    }
    call = {"tool_name": "Bash", "tool_input": {"command": line}, "tool_use_id": "c1"}
    if harness == "opencode":
        call = {"tool": "bash", "args": {"command": line}}
    payload = json.dumps(call, ensure_ascii=False)
    return run_python(
        "-c", START, *form, harness, cwd=root, env=env, input=payload, encoding=sent_as, check=False
    )


def _refused(done, harness):
    if harness == "opencode":
        return done.returncode == 0 and json.loads(done.stdout)["deny"]
    return done.returncode == 2


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("marks", ["‘’", "‚‛", "“„", "“”"])
def test_the_marks_of_a_refused_line_are_read_on_windows(project, harness, marks):
    done = _on_a_windows_code_page(project, harness, f"rm {marks[0]}papers/a.pdf{marks[1]}")
    assert _refused(done, harness)
    assert "names a protected path (papers/a.pdf)" in done.stdout + done.stderr


@pytest.mark.parametrize("harness", OTHERS)
def test_a_harmless_line_with_a_mark_no_code_page_holds_passes_on_windows(project, harness):
    done = _on_a_windows_code_page(project, harness, "echo “digital twin”")
    assert (done.returncode, done.stderr) == (0, "")
    assert not _refused(done, harness)


@pytest.mark.parametrize("harness", ["claude", *OTHERS])
def test_a_call_that_is_not_utf_8_is_refused(project, harness):
    done = _on_a_windows_code_page(project, harness, "echo ÿ", sent_as="latin-1")
    assert (done.returncode, done.stdout) == (2, "")
    assert "UnicodeDecodeError" in done.stderr


def test_the_event_after_a_call_with_a_mark_is_logged_on_windows(project):
    done = _on_a_windows_code_page(project, "claude", "echo “x”", form=("ran",))
    assert done.returncode == 0
    [log] = (project.parent / "home").rglob("security.jsonl")
    assert json.loads(log.read_text(encoding="utf-8"))["id"] == "c1"
