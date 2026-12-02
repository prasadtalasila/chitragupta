import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from chitragupta.core.policy import cards, scope
from chitragupta.core.policy.actions import Layout
from chitragupta.webapp.agent import _opencode_plugin_files
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from tests.conftest import _IS_COVERAGE_BOOTSTRAP

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
DRAFT = "content/drafts/twin-basics/ch-staleness.md"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")

DRIVER = """
import { pathToFileURL } from "node:url";
const [plugin, tool, args] = process.argv.slice(2);
const { ChitraguptaWebapp } = await import(pathToFileURL(plugin).href);
const hooks = await ChitraguptaWebapp({});
const shell = { env: {} };
await hooks["shell.env"]({ cwd: process.cwd() }, shell);
const call = { tool, sessionID: "ses_1", callID: "call_1" };
try {
  await hooks["tool.execute.before"](call, { args: JSON.parse(args) });
  console.log(JSON.stringify({ refused: false, shell: shell.env }));
} catch (error) {
  console.log(JSON.stringify({ refused: true, message: error.message, shell: shell.env }));
}
"""


@pytest.fixture
def session(tmp_path):
    root = tmp_path / "sample"
    shutil.copytree(SAMPLE, root)
    plugins = tmp_path / "home" / "config" / "opencode" / "plugins"
    plugins.mkdir(parents=True)
    plugin = plugins / "chitragupta-webapp.js"
    shutil.copyfile(_opencode_plugin_files.PLUGIN, plugin)
    (tmp_path / "driver.mjs").write_text(DRIVER, encoding="utf-8")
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
        opencode_home=tmp_path / "home",
    )
    _opencode_plugin_files.write(scope_file.path, layout, {"XDG_DATA_HOME": "/person/data"})
    env = {k: v for k, v in os.environ.items() if not _IS_COVERAGE_BOOTSTRAP(k)}
    env |= {scope.VARIABLE: str(scope_file.path), "OPENCODE_SERVER_PASSWORD": "secret"}
    yield tmp_path, plugin, scope_file.path, env
    scope_dir.remove()


def _drive(session, tool, args):
    base, plugin, _, env = session
    done = subprocess.run(
        [NODE, str(base / "driver.mjs"), str(plugin), tool, json.dumps(args)],
        capture_output=True,
        text=True,
        env=env,
        cwd=base / "sample",
        stdin=subprocess.DEVNULL,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_real_plugin_and_hook_refuse_a_corpus_sync(session):
    found = _drive(session, "bash", {"command": "chitragupta corpus sync"})
    assert found["refused"] is True
    assert found["message"] == cards.MESSAGES["always_denied"]


def test_the_real_plugin_and_hook_pass_a_gate_on_a_draft(session):
    found = _drive(session, "bash", {"command": f"python -m chitragupta.draft gate {DRAFT}"})
    assert found["refused"] is False


def test_the_real_plugin_refuses_a_subagent_and_records_that_it_loaded(session):
    _, _, scope_file, _ = session
    found = _drive(session, "task", {"prompt": "x"})
    assert found["refused"] is True
    assert _opencode_plugin_files.ready(scope_file)


def test_the_real_plugins_shell_has_the_scope_and_no_password(session):
    _, _, scope_file, _ = session
    found = _drive(session, "read", {"filePath": "content/notes.md"})
    assert found["shell"] == {
        "OPENCODE_SERVER_PASSWORD": "",
        scope.VARIABLE: str(scope_file),
        "XDG_CONFIG_HOME": "",
        "XDG_DATA_HOME": "/person/data",
        "XDG_STATE_HOME": "",
    }


def test_a_planted_module_on_pythonpath_or_in_the_project_does_not_reach_the_hook(session):
    base, _, _, env = session
    planted = base / "planted"
    planted.mkdir()
    for directory in (planted, base / "sample"):
        (directory / "json.py").write_text("raise SystemExit(9)\n", encoding="utf-8")
    env["PYTHONPATH"] = str(planted)
    found = _drive(session, "bash", {"command": "chitragupta corpus sync"})
    assert found["message"] == cards.MESSAGES["always_denied"]
