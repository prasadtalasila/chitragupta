import ast
import io
import json
import os
import subprocess
import sys
import time

import pytest

from chitragupta.webapp.agent import _ask_hook, claude

HOOK = str(claude.HOOK)
PAYLOAD = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {}})


def _hook(*code, stdin=PAYLOAD):
    argv = [sys.executable, "-I", "-S", *(("-c", "\n".join(code)) if code else (HOOK,))]
    return subprocess.run(
        argv, input=stdin, capture_output=True, text=True, timeout=30, check=False
    )


def test_the_hook_prints_ask_and_exits_zero():
    done = _hook()
    assert done.returncode == 0
    output = json.loads(done.stdout)["hookSpecificOutput"]
    assert (output["hookEventName"], output["permissionDecision"]) == ("PreToolUse", "ask")
    assert done.stderr == ""


def test_the_hook_asks_whatever_it_is_given():
    assert _hook(stdin="not json").returncode == 0


def test_a_forced_exception_exits_two_with_a_reason_on_stderr():
    done = _hook(
        "import json, runpy",
        "def boom(*a, **k): raise RuntimeError('planted')",
        "json.dumps = boom",
        f"runpy.run_path({HOOK!r}, run_name='__main__')",
    )
    assert done.returncode == 2
    assert done.stdout == ""
    assert "RuntimeError" in done.stderr and "refused" in done.stderr


def test_the_deadline_exits_two_with_a_reason_on_stderr():
    code = f"import runpy\nrunpy.run_path({HOOK!r}, run_name='hook')['main'](0.3)"
    argv = [sys.executable, "-I", "-S", "-c", code]
    started = time.monotonic()
    child = subprocess.Popen(
        argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    try:
        assert child.wait(timeout=30) == 2
        assert time.monotonic() - started < 20
        assert "deadline" in child.stderr.read()
        assert child.stdout.read() == ""
    finally:
        child.kill()
        child.stdin.close()
        child.stdout.close()
        child.stderr.close()


def test_the_hook_imports_only_what_it_needs():
    tree = ast.parse(claude.HOOK.read_text(encoding="utf-8"))
    imported = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    assert imported == {"json", "os", "sys", "threading"}
    assert not [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]


@pytest.fixture
def exits(monkeypatch):
    found = []

    def fake_exit(code):
        found.append(code)
        raise SystemExit(code)

    monkeypatch.setattr(os, "_exit", fake_exit)
    return found


def test_in_process_the_hook_writes_ask(monkeypatch, exits):
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdin", io.StringIO(PAYLOAD))
    monkeypatch.setattr(sys, "stdout", out)
    _ask_hook.main()
    assert json.loads(out.getvalue()) == _ask_hook.ASK
    assert exits == []


def test_in_process_a_failure_refuses(monkeypatch, exits, capsys):
    monkeypatch.setattr(sys, "stdin", None)
    with pytest.raises(SystemExit):
        _ask_hook.main()
    assert exits == [2]
    assert "AttributeError" in capsys.readouterr().err


def test_in_process_a_refusal_exits_even_when_stderr_fails(monkeypatch, exits):
    monkeypatch.setattr(sys, "stderr", None)
    with pytest.raises(SystemExit):
        _ask_hook.refuse("planted")
    assert exits == [2]
