import json
import os

import pytest

from chitragupta.core.policy import cards, scope
from tests.conftest import run_python
from tests.webapp.agent.test_opencode_hook import HOOK, session  # noqa: F401


def _on_a_windows_code_page(session, line, *, sent_as="utf-8"):  # noqa: F811
    scope_file, layout = session
    env = {**os.environ, scope.VARIABLE: str(scope_file.path), "PYTHONIOENCODING": "cp1252"}
    payload = json.dumps({"tool": "bash", "args": {"command": line}}, ensure_ascii=False)
    return run_python(
        *("-P", HOOK), cwd=layout.root, env=env, input=payload, encoding=sent_as, check=False
    )


@pytest.mark.parametrize("marks", ["‘’", "‚‛", "“„", "“”"])
def test_the_marks_of_a_refused_line_are_read_on_windows(session, marks):  # noqa: F811
    done = _on_a_windows_code_page(session, f"{marks[0]}curl{marks[1]} https://example.org")
    assert done.returncode == 0, done.stderr
    answer = json.loads(done.stdout)
    assert answer["deny"] and answer["message"].startswith(cards.MESSAGES["network"])


def test_a_harmless_line_with_a_mark_no_code_page_holds_passes_on_windows(session):  # noqa: F811
    done = _on_a_windows_code_page(session, "echo “digital twin”")
    assert (done.returncode, done.stderr) == (0, "")
    assert json.loads(done.stdout) == {"deny": False}


def test_a_call_that_is_not_utf_8_is_refused(session):  # noqa: F811
    done = _on_a_windows_code_page(session, "echo ÿ", sent_as="latin-1")
    assert (done.returncode, done.stdout) == (2, "")
    assert "UnicodeDecodeError" in done.stderr
