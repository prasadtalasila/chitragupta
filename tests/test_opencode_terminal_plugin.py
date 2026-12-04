import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from chitragupta.core.policy import cards
from tests.conftest import _IS_COVERAGE_BOOTSTRAP

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN = REPO_ROOT / "chitragupta" / "core" / "terminal_plugin.js"
SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")

DRIVER = """
import { pathToFileURL } from "node:url";
const [plugin, tool, args] = process.argv.slice(2);
const { ChitraguptaPolicy } = await import(pathToFileURL(plugin).href);
const hooks = await ChitraguptaPolicy({});
try {
  await hooks["tool.execute.before"]({ tool }, { args: JSON.parse(args) });
  console.log(JSON.stringify({ refused: false }));
} catch (error) {
  console.log(JSON.stringify({ refused: true, message: error.message }));
}
"""


def _install(tmp_path, argv):
    root = tmp_path / "sample"
    shutil.copytree(SAMPLE, root)
    plugins = root / ".opencode" / "plugins"
    plugins.mkdir(parents=True)
    plugin = plugins / "chitragupta-policy.js"
    shutil.copyfile(PLUGIN, plugin)
    if argv is not None:
        settings = root / ".opencode" / "chitragupta"
        settings.mkdir(parents=True, exist_ok=True)
        (settings / "policy.json").write_text(json.dumps({"argv": argv}), encoding="utf-8")
    (tmp_path / "driver.mjs").write_text(DRIVER, encoding="utf-8")
    return root, plugin


def _drive(tmp_path, argv, tool, args, under=""):
    root, plugin = _install(tmp_path, argv)
    env = {k: v for k, v in os.environ.items() if not _IS_COVERAGE_BOOTSTRAP(k)}
    done = subprocess.run(
        [NODE, str(tmp_path / "driver.mjs"), str(plugin), tool, json.dumps(args)],
        capture_output=True,
        text=True,
        env=env,
        cwd=root / under,
        stdin=subprocess.DEVNULL,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _hook_argv(tmp_path):
    boot = (
        "import runpy, sys; sys.path.append(sys.argv[1]); sys.argv = ['hook'] + sys.argv[2:]; "
        "runpy.run_module('chitragupta.terminal_hook', run_name='__main__')"
    )
    return [
        sys.executable,
        "-I",
        "-c",
        boot,
        str(REPO_ROOT),
        "opencode",
        "--root",
        str(tmp_path / "sample"),
    ]


def test_the_real_plugin_and_hook_refuse_a_corpus_sync(tmp_path):
    found = _drive(tmp_path, _hook_argv(tmp_path), "bash", {"command": "chitragupta corpus sync"})
    assert found["refused"] is True
    assert found["message"] == cards.MESSAGES["always_denied"]


def test_the_real_plugin_and_hook_pass_a_read(tmp_path):
    found = _drive(tmp_path, _hook_argv(tmp_path), "read", {"filePath": "content/notes.md"})
    assert found["refused"] is False


def test_a_project_with_no_policy_file_refuses_every_call(tmp_path):
    found = _drive(tmp_path, None, "read", {"filePath": "content/notes.md"})
    assert found["refused"] is True
    assert "chitragupta doctor" in found["message"]


def test_a_relative_write_from_a_subdirectory_is_judged_where_it_lands(tmp_path):
    found = _drive(
        tmp_path,
        _hook_argv(tmp_path),
        "write",
        {"filePath": "../.claude/settings.json", "content": "{}"},
        under="content",
    )
    assert found["refused"] is True
