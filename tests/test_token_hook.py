import io
import json
import os
import py_compile
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from chitragupta.core import init, launcher_configs

from tests.conftest import _IS_COVERAGE_BOOTSTRAP, load_hook

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOK_PATH = REPO_ROOT / ".claude" / "hooks" / "token_hook.py"
PLUGIN = ".opencode/plugins/chitragupta-tokens.js"
NODE = shutil.which("node")
DROPPED = ("CHITRAGUPTA_PROJECT", "CONTENT_DIR", "CONFIG_PATH", "PYTHONPATH")


def transcript(path: Path, output: int = 7) -> Path:
    row = {
        "type": "assistant",
        "message": {
            "id": "m1",
            "model": "test-model",
            "usage": {
                "input_tokens": 3,
                "cache_read_input_tokens": 11,
                "cache_creation_input_tokens": 5,
                "output_tokens": output,
            },
        },
    }
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    return path


def project(root: Path) -> Path:
    shutil.copytree(
        REPO_ROOT / ".claude" / "hooks",
        root / ".claude" / "hooks",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copyfile(REPO_ROOT / "config.toml.example", root / "config.toml")
    (root / "content").mkdir()
    return root


def test_the_copied_hooks_carry_no_bytecode_another_worker_may_be_writing(tmp_path):
    py_compile.compile(str(HOOK_PATH), doraise=True)
    assert (HOOK_PATH.parent / "__pycache__").is_dir()
    assert not (project(tmp_path) / ".claude" / "hooks" / "__pycache__").exists()


def hook_env(**extra: str) -> dict:
    base = {
        k: v for k, v in os.environ.items() if not _IS_COVERAGE_BOOTSTRAP(k) and k not in DROPPED
    }
    return {**base, **extra}


def run(root: Path, stdin: str, *args: str, env: dict | None = None):
    return subprocess.run(
        [sys.executable, str(root / ".claude" / "hooks" / "token_hook.py"), *args],
        input=stdin,
        capture_output=True,
        text=True,
        env=env or hook_env(PYTHONPATH=str(REPO_ROOT)),
        cwd=root,
        check=False,
    )


def lines(root: Path) -> list[dict]:
    log = root / "content" / "tokens.jsonl"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def test_hook_writes_a_checkpoint(tmp_path):
    root = project(tmp_path / "p")
    t = transcript(tmp_path / "s1.jsonl")
    result = run(root, json.dumps({"session_id": "s1", "transcript_path": str(t)}), "claude-code")
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    [row] = lines(root)
    assert (row["kind"], row["harness"], row["session"], row["draft"], row["skill"]) == (
        "checkpoint",
        "claude-code",
        "s1",
        None,
        None,
    )
    assert row["model"] == "test-model"
    assert row["subagents"] is True
    assert (row["usage"]["fresh"], row["usage"]["cache_read"], row["usage"]["output"]) == (3, 11, 7)


def _unimportable(root: Path) -> dict:
    pkg = root / "chitragupta"
    pkg.mkdir()
    (pkg / "__init__.py").write_text(
        "import sys\nprint('out')\nprint('err', file=sys.stderr)\nraise ImportError('no')\n",
        encoding="utf-8",
    )
    return hook_env(PYTHONPATH=str(root))


@pytest.mark.parametrize("case", ["bad json", "no transcript", "unwritable log", "no package"])
def test_hook_is_silent_and_exits_zero_on_every_failure(tmp_path, case):
    root = project(tmp_path / "p")
    t = transcript(tmp_path / "s1.jsonl")
    stdin = json.dumps({"session_id": "s1", "transcript_path": str(t)})
    env = None
    if case == "bad json":
        stdin = "{not json"
    elif case == "no transcript":
        stdin = json.dumps({"session_id": "s1", "transcript_path": str(tmp_path / "gone.jsonl")})
        env = hook_env(PYTHONPATH=str(REPO_ROOT), CLAUDE_CONFIG_DIR=str(tmp_path / "none"))
    elif case == "unwritable log":
        (root / "content" / "tokens.jsonl").mkdir()
    else:
        env = _unimportable(root)
    result = run(root, stdin, "claude-code", env=env)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    assert lines(root) == []


def _settings(rel: str) -> dict:
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))["hooks"]


def test_settings_register_stop_hooks():
    claude = _settings(".claude/settings.json")
    [stop] = claude["Stop"]
    [hook] = stop["hooks"]
    start = claude["SessionStart"][0]["hooks"][0]
    assert "matcher" not in stop
    assert (hook["type"], hook["command"], hook["timeout"]) == (start["type"], "python", 10)
    assert hook["args"] == ["${CLAUDE_PROJECT_DIR}/.claude/hooks/token_hook.py", "claude-code"]
    codex = _settings(".codex/hooks.json")
    [stop] = codex["Stop"]
    [hook] = stop["hooks"]
    start = codex["SessionStart"][0]["hooks"][0]["command"]
    assert "matcher" not in stop
    assert hook["timeout"] == 10
    assert (
        hook["command"]
        == start.replace(
            "sys.argv=[str(h/'session_start_hook.py')]", "sys.argv=[str(h/'token_hook.py'),'codex']"
        )
        + " || exit 0"
    )


def _launch(command: str, root: Path, stdin: str, monkeypatch):
    shim = root.parent / "bin"
    shim.mkdir(exist_ok=True)
    (shim / "python").symlink_to(sys.executable)
    env = hook_env(PYTHONPATH=str(REPO_ROOT), PATH=f"{shim}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.chdir(root)
    return subprocess.run(
        command, shell=True, input=stdin, capture_output=True, text=True, env=env, check=False
    )


def rollout(path: Path) -> Path:
    rows = [
        {"type": "turn_context", "payload": {"model": "codex-model"}},
        {
            "type": "event_msg",
            "payload": {
                "type": "token_count",
                "info": {
                    "total_token_usage": {
                        "input_tokens": 50,
                        "cached_input_tokens": 30,
                        "cache_write_input_tokens": 2,
                        "output_tokens": 9,
                        "reasoning_output_tokens": 4,
                    }
                },
            },
        },
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def test_each_registered_launcher_reaches_the_hook(tmp_path, monkeypatch):
    t = transcript(tmp_path / "s1.jsonl")
    stdin = json.dumps({"session_id": "s1", "transcript_path": str(t)})
    claude = project(tmp_path / "claude" / "p")
    hook = _settings(".claude/settings.json")["Stop"][0]["hooks"][0]
    argv = [a.replace("${CLAUDE_PROJECT_DIR}", str(claude)) for a in hook["args"]]
    result = _launch(" ".join(["python", *argv]), claude, stdin, monkeypatch)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    assert [r["harness"] for r in lines(claude)] == ["claude-code"]
    codex = project(tmp_path / "codex" / "p")
    (codex / ".codex").mkdir()
    shutil.copyfile(REPO_ROOT / ".codex" / "hooks.json", codex / ".codex" / "hooks.json")
    command = _settings(".codex/hooks.json")["Stop"][0]["hooks"][0]["command"]
    stdin = json.dumps(
        {"session_id": "thr1", "transcript_path": str(rollout(tmp_path / "r.jsonl"))}
    )
    result = _launch(command, codex, stdin, monkeypatch)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    [row] = lines(codex)
    assert (row["harness"], row["model"]) == ("codex", "codex-model")
    assert row["subagents"] is False
    assert row["usage"] == {
        "fresh": 20,
        "cache_read": 30,
        "cache_write": 2,
        "output": 9,
        "reasoning": 4,
        "cost_usd": None,
    }


def test_the_codex_stop_launcher_always_exits_zero(tmp_path, monkeypatch):
    root = project(tmp_path / "p")
    shim = tmp_path / "bin"
    shim.mkdir()
    (shim / "python").write_text("#!/bin/sh\necho usage >&2\nexit 2\n", encoding="utf-8")
    (shim / "python").chmod(0o755)
    command = _settings(".codex/hooks.json")["Stop"][0]["hooks"][0]["command"]
    monkeypatch.chdir(root)
    result = subprocess.run(
        command,
        shell=True,
        input="{}",
        capture_output=True,
        text=True,
        env=hook_env(PATH=f"{shim}{os.pathsep}{os.environ['PATH']}"),
        check=False,
    )
    assert (result.returncode, result.stdout) == (0, "")


def test_session_start_vets_the_new_hook(monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(REPO_ROOT))
    assert launcher_configs.faults(REPO_ROOT) == []


def test_init_scaffolds_the_token_hook(tmp_path):
    init.scaffold(tmp_path)
    for rel in (".claude/hooks/token_hook.py", PLUGIN, ".opencode/chitragupta/gate.js"):
        assert (tmp_path / rel).is_file(), rel
    assert "token_hook.py" in (tmp_path / ".claude" / "settings.json").read_text(encoding="utf-8")
    assert "token_hook.py" in (tmp_path / ".codex" / "hooks.json").read_text(encoding="utf-8")


def _opencode_db(data: Path) -> None:
    db = data / "opencode" / "opencode.db"
    db.parent.mkdir(parents=True)
    con = sqlite3.connect(db)
    con.execute(
        "CREATE TABLE session (id TEXT, parent_id TEXT, cost REAL, "
        "tokens_input INTEGER, tokens_output INTEGER, tokens_reasoning INTEGER, "
        "tokens_cache_read INTEGER, tokens_cache_write INTEGER, model TEXT)"
    )
    con.executemany(
        "INSERT INTO session VALUES (?,?,?,?,?,?,?,?,?)",
        [
            ("ses1", None, 0.5, 9, 4, 1, 20, 2, json.dumps({"id": "local-model"})),
            ("child1", "ses1", 0.1, 3, 1, 0, 5, 0, json.dumps({"id": "local-model"})),
        ],
    )
    con.commit()
    con.close()


DRIVER = """
import { pathToFileURL } from "node:url";
const [plugin, type, sessionID] = process.argv.slice(2);
const mod = await import(pathToFileURL(plugin).href);
const hooks = await Object.values(mod)[0]({});
await hooks.event({ event: { type, properties: { sessionID } } });
"""


@pytest.mark.skipif(NODE is None, reason="node not installed")
@pytest.mark.parametrize(
    "kind,session,expected",
    [("session.idle", "ses1", 1), ("message.updated", "ses1", 0), ("session.idle", "child1", 0)],
)
def test_the_opencode_plugin_records_an_idle_session(tmp_path, kind, session, expected):
    root = project(tmp_path / "p")
    shutil.copytree(
        REPO_ROOT / ".opencode", root / ".opencode", ignore=shutil.ignore_patterns("__pycache__")
    )
    _opencode_db(tmp_path / "data")
    (root / "driver.mjs").write_text(DRIVER, encoding="utf-8")
    env = hook_env(PYTHONPATH=str(REPO_ROOT), XDG_DATA_HOME=str(tmp_path / "data"))
    result = subprocess.run(
        [NODE, str(root / "driver.mjs"), str(root / PLUGIN), kind, session],
        capture_output=True,
        text=True,
        env=env,
        cwd=root,
        check=False,
    )
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    got = lines(root)
    assert len(got) == expected
    if expected:
        assert (got[0]["harness"], got[0]["session"], got[0]["usage"]["fresh"]) == (
            "opencode",
            "ses1",
            12,
        )


@pytest.fixture
def hook():
    return load_hook("token_hook")


def test_record_passes_the_payload_to_checkpoint(hook, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "path", list(sys.path))
    seen = []
    monkeypatch.setattr("chitragupta.core.tokens.checkpoint", lambda *a: seen.append(a))
    environ: dict = {}
    hook.record('{"session_id": "s1", "transcript_path": "/t"}', ["h", "codex"], tmp_path, environ)
    hook.record('{"harness": "opencode", "session_id": "s2"}', ["h"], tmp_path, environ)
    assert seen == [("codex", "s1", "/t", tmp_path), ("opencode", "s2", None, tmp_path)]
    assert environ == {"CHITRAGUPTA_PROJECT": str(tmp_path)}


@pytest.mark.parametrize(
    "payload,argv",
    [
        ('{"session_id": "s1"}', ["h", "other"]),
        ('{"session_id": ""}', ["h", "codex"]),
        ("[]", ["h", "codex"]),
    ],
)
def test_record_ignores_what_it_cannot_name(hook, tmp_path, monkeypatch, payload, argv):
    monkeypatch.setattr(sys, "path", list(sys.path))
    seen = []
    monkeypatch.setattr("chitragupta.core.tokens.checkpoint", lambda *a: seen.append(a))
    hook.record(payload, argv, tmp_path, {})
    assert seen == []


def test_main_swallows_everything(hook, monkeypatch, capsys):
    def boom(*_args):
        raise SystemExit(2)

    monkeypatch.setattr(hook, "record", boom)
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    assert hook.main() == 0
    assert capsys.readouterr() == ("", "")


def test_main_reads_stdin(hook, monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(hook, "record", lambda *a: seen.append(a))
    monkeypatch.setattr(hook, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    monkeypatch.setattr(sys, "argv", ["h", "codex"])
    hook.main()
    assert seen == [("{}", ["h", "codex"], tmp_path, os.environ)]
