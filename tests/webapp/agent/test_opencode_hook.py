import io
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest

from chitragupta.core.policy import cards, scope
from chitragupta.core.policy.actions import Layout
from chitragupta.core.policy import opencode_calls as oa
from chitragupta.webapp.agent import _opencode_hook, _opencode_plugin_files
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from tests.conftest import REPO_ROOT, run_python
from tests.kits.hook_input import typed

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
DRAFT = "content/drafts/twin-basics/ch-staleness.md"
HOOK = str(_opencode_plugin_files.HOOK)
PY = "python -m chitragupta"


@pytest.fixture
def session(tmp_path):
    root = tmp_path / "sample"
    shutil.copytree(SAMPLE, root)
    home = tmp_path / "share" / "opencode" / "chitragupta-webapp"
    (home / "data" / "opencode").mkdir(parents=True)
    scope_dir = ScopeDirectory(tmp_path)
    scope_file = scope_dir.new_file()
    layout = Layout(
        root=root,
        content=root / "content",
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=root / "content" / "ledger.sqlite",
        scope_dir=scope_dir.path,
        drafts=root / "content" / "drafts",
        dossiers=root / "content" / "dossiers",
        rendered=root / "content" / "rendered",
        review=root / "content" / "review",
        runtime_dir=tmp_path / "state" / "chitragupta" / "5f0c2a9e41b7d3a8",
        opencode_home=home,
    )
    _opencode_plugin_files.write(scope_file.path, layout, {})
    yield scope_file, layout
    scope_dir.remove()


def _run(session, call, *, env=None, argv=(HOOK,)):
    scope_file, layout = session
    child = {**os.environ, scope.VARIABLE: str(scope_file.path)} if env is None else env
    stdin = call if isinstance(call, str) else json.dumps(call)
    return run_python("-P", *argv, input=stdin, env=child, cwd=layout.root, timeout=60, check=False)


def _answer(session, tool, args):
    done = _run(session, {"tool": tool, "args": args})
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


DENIED = [
    (f"{PY}.corpus sync", "always_denied"),
    ("chitragupta corpus sync", "always_denied"),
    ("cg webapp", "always_denied"),
    ("python -m chitragupta.cli.__main__ corpus sync", "always_denied"),
    ("curl https://example.org", "network"),
    ("git push", "network"),
    ("\u201ccurl\u201d https://example.org", "network"),
    ("echo $OPENCODE_SERVER_PASSWORD", "scope_file"),
    ("env -u CHITRAGUPTA_WRITE_SCOPE_FILE ls", "scope_file"),
    ("cat ~/.local/state/chitragupta/0123456789abcdef/open.html", "scope_file"),
]


@pytest.mark.parametrize("line, reason", DENIED)
@pytest.mark.parametrize("bound", ["read", f"draft:{DRAFT}"])
def test_every_always_denied_spelling_denies_under_each_scope(session, line, reason, bound):
    scope_file, _ = session
    scope_file.first = bound
    scope_file.write()
    answer = _answer(session, "bash", {"command": line})
    assert answer == {"deny": True, "message": cards.MESSAGES[reason]}


def test_a_line_naming_the_scope_directory_or_the_home_denies(session):
    _, layout = session
    for path in (layout.scope_dir, layout.opencode_home):
        answer = _answer(session, "bash", {"command": f"ls {path.as_posix()}"})
        assert answer == {"deny": True, "message": cards.MESSAGES["scope_file"]}


@pytest.mark.parametrize(
    "tool, args",
    [
        ("bash", {"command": f"{PY}.draft spec sign content/drafts/twin-basics --by=Ana"}),
        ("bash", {"command": "env"}),
        ("bash", {"command": f"{PY}.draft gate {DRAFT}"}),
        ("bash", {"command": "ls", "workdir": "content"}),
        ("write", {"filePath": "content/notes.md", "content": "x"}),
        ("edit", {"filePath": DRAFT, "oldString": "a", "newString": "b"}),
        ("read", {"filePath": "README.md"}),
        ("skill", {"name": "survey-writer"}),
        ("todowrite", {"todos": []}),
        ("invalid", {"tool": "probe"}),
    ],
)
def test_a_call_that_asks_or_is_allowed_passes(session, tool, args):
    assert _answer(session, tool, args) == {"deny": False}


@pytest.mark.parametrize(
    "tool, args, reason",
    [
        ("write", {"filePath": "papers/bibliography.bib"}, "protected"),
        ("edit", {"filePath": "papers/files/x.pdf"}, "protected"),
        ("write", {"filePath": "opencode.json"}, "protected"),
        ("read", {"filePath": "{home}/data/opencode/auth.json"}, "scope_file"),
        ("write", {"filePath": "{home}/config/opencode/opencode.json"}, "scope_file"),
        ("webfetch", {"url": "https://example.org"}, "network"),
    ],
)
def test_a_protected_write_the_home_and_the_network_deny(session, tool, args, reason):
    home = session[1].opencode_home.as_posix()
    shown = {key: value.format(home=home) for key, value in args.items()}
    assert _answer(session, tool, shown) == {"deny": True, "message": cards.MESSAGES[reason]}


def test_a_patch_over_a_draft_and_the_bibliography_denies(session):
    text = (
        f"*** Begin Patch\n*** Update File: {DRAFT}\n@@\n-a\n+b\n"
        "*** Update File: papers/bibliography.bib\n@@\n-a\n+b\n*** End Patch"
    )
    answer = _answer(session, "apply_patch", {"patchText": text})
    assert answer == {"deny": True, "message": cards.MESSAGES["protected"]}


@pytest.mark.parametrize(
    "tool, args, message",
    [
        ("task", {"prompt": "x"}, oa.NO_SUBAGENT),
        ("skill", {"name": "customize-opencode"}, oa.OWN_SKILL),
        ("apply_patch", {"patchText": "nothing"}, oa.UNREADABLE_PATCH),
    ],
)
def test_a_call_refused_before_decide_denies_with_its_message(session, tool, args, message):
    assert _answer(session, tool, args) == {"deny": True, "message": message}


def test_a_missing_scope_variable_exits_two(session):
    env = {k: v for k, v in os.environ.items() if k != scope.VARIABLE}
    done = _run(session, {"tool": "read", "args": {}}, env=env)
    assert (done.returncode, done.stdout) == (2, "")
    assert "KeyError" in done.stderr


def test_a_missing_layout_exits_two(session):
    scope_file, _ = session
    Path(str(scope_file.path) + _opencode_hook.LAYOUT_SUFFIX).unlink()
    done = _run(session, {"tool": "read", "args": {}})
    assert (done.returncode, done.stdout) == (2, "")
    assert "refused" in done.stderr


@pytest.mark.parametrize("stdin", ["not json", "{}", '{"tool": "bash"}', "[]"])
def test_an_unreadable_call_exits_two(session, stdin):
    done = _run(session, stdin)
    assert (done.returncode, done.stdout) == (2, "")


def test_a_forced_exception_exits_two_with_a_reason_on_stderr(session):
    code = (
        "import runpy\n"
        "from chitragupta.core.policy import several\n"
        "def boom(*a, **k): raise RuntimeError('planted')\n"
        "several.decide_all = boom\n"
        f"runpy.run_path({HOOK!r}, run_name='__main__')\n"
    )
    done = _run(session, {"tool": "read", "args": {"filePath": "a.md"}}, argv=("-c", code))
    assert (done.returncode, done.stdout) == (2, "")
    assert "RuntimeError" in done.stderr


def test_the_deadline_exits_two_with_a_reason_on_stderr(session):
    code = (
        "import runpy, sys, time\n"
        "read = {'read': lambda self: time.sleep(60), 'buffer': property(lambda self: self)}\n"
        "sys.stdin = type('Stalled', (), read)()\n"
        f"runpy.run_path({HOOK!r}, run_name='hook')['main'](0.3)\n"
    )
    started = time.monotonic()
    done = _run(session, "", argv=("-c", code))
    assert (done.returncode, done.stdout) == (2, "")
    assert time.monotonic() - started < 20
    assert "deadline" in done.stderr


HEAVY = (
    "argparse",
    "sqlite3",
    "fastapi",
    "starlette",
    "uvicorn",
    "chitragupta.cli",
    "chitragupta.core.corpus",
    "chitragupta.core.draft",
    "chitragupta.core.config",
    "chitragupta.core.ledger",
)
LIGHT = {
    "chitragupta",
    "chitragupta.core",
    "chitragupta.webapp",
    "chitragupta.webapp.agent",
    "chitragupta.core.policy.opencode_calls",
    "chitragupta.webapp.agent._opencode_hook",
}


def test_the_hook_loads_no_layer_config_or_web_framework():
    code = (
        "import json, sys\n"
        "import chitragupta.webapp.agent._opencode_hook\n"
        "print(json.dumps(sorted(sys.modules)))\n"
    )
    done = run_python("-P", "-c", code, stdin=subprocess.DEVNULL, timeout=60)
    assert done.returncode == 0, done.stderr
    loaded = json.loads(done.stdout)
    assert [name for name in loaded if name.startswith(HEAVY)] == []
    ours = {name for name in loaded if name.split(".")[0] == "chitragupta"}
    assert {name for name in ours if not name.startswith("chitragupta.core.policy")} <= LIGHT


def test_a_layout_survives_its_document(session):
    _, layout = session
    full = replace(
        layout,
        codex_home=layout.root / "c",
        home=layout.root,
        codex_dirs=(layout.root / ".codex", layout.root / "x"),
        opencode_home=None,
    )
    document = json.loads(json.dumps(_opencode_hook.layout_document(full)))
    assert _opencode_hook.read_layout(document) == full


def test_in_process_the_hook_answers(session, monkeypatch, exits):
    scope_file, _ = session
    out = io.StringIO()
    call = {"tool": "bash", "args": {"command": f"{PY}.corpus sync"}}
    monkeypatch.setenv(scope.VARIABLE, str(scope_file.path))
    monkeypatch.setattr(sys, "stdin", typed(json.dumps(call)))
    monkeypatch.setattr(sys, "stdout", out)
    _opencode_hook.main()
    assert json.loads(out.getvalue()) == {
        "deny": True,
        "message": cards.MESSAGES["always_denied"],
    }
    assert exits == []


def test_in_process_an_allowed_call_passes(session, monkeypatch):
    scope_file, layout = session
    monkeypatch.setenv(scope.VARIABLE, str(scope_file.path))
    call = {"tool": "read", "args": {"filePath": str(layout.content / "notes.md")}}
    assert _opencode_hook.answer(call, str(scope_file.path)) == {"deny": False}


def test_in_process_a_failure_refuses(monkeypatch, exits, capsys):
    monkeypatch.delenv(scope.VARIABLE, raising=False)
    with pytest.raises(SystemExit):
        _opencode_hook.main()
    assert exits == [2]
    assert "KeyError" in capsys.readouterr().err


def test_in_process_a_refusal_exits_even_when_stderr_fails(monkeypatch, exits):
    monkeypatch.setattr(sys, "stderr", None)
    with pytest.raises(SystemExit):
        _opencode_hook.refuse("planted")
    assert exits == [2]


def test_in_process_a_refused_call_denies_with_its_message(session):
    scope_file, _ = session
    call = {"tool": "task", "args": {}}
    answer = _opencode_hook.answer(call, str(scope_file.path))
    assert answer == {"deny": True, "message": oa.NO_SUBAGENT}


@pytest.mark.parametrize("tool", ["glob", "grep"])
@pytest.mark.parametrize("above", [0, 1])
def test_a_search_at_or_above_the_opencode_home_denies(session, tool, above):
    _, layout = session
    path = [layout.opencode_home, layout.opencode_home.parent][above]
    args = {"pattern": "auth.json", "path": str(path)}
    assert _answer(session, tool, args) == {"deny": True, "message": oa.SEARCH_REACHES}
