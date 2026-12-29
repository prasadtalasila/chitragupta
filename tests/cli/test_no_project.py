import json
import os
import shutil

import pytest

from tests.cli.test_help_everywhere import TREE
from tests.conftest import REPO_ROOT, run_python

NEEDS_NO_PROJECT = {"init", "install", "doctor"}
LEAVES = [
    path
    for path in TREE
    if path
    and path[0] not in NEEDS_NO_PROJECT
    and not any(other[: len(path)] == path and other != path for other in TREE)
]
LEAF_IDS = [" ".join(path) for path in LEAVES]
SAMPLE = [["corpus", "ledger"], ["draft", "gate"], ["review", "agenda"], ["enrich"], ["webapp"]]
SHIMS = {
    "corpus": ["ledger"],
    "draft": ["gate", "x.md"],
    "review": ["agenda", "x"],
    "enrich": [],
    "figure": ["check", "x"],
    "sync": [],
}
INIT = "chitragupta init"
# What a command's parser demands before it can look for a project.
REQUIRED = {("config", "get"): ["parser.ocr"], ("config", "set"): ["parser.ocr", "true"]}


def _env(**extra):
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("CONFIG_PATH", "CHITRAGUPTA_PROJECT")
    }
    return {**env, "COLUMNS": "80", **extra}


def _expected(path):
    return 3 if path[:2] == ["draft", "gate"] else 2


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    site = tmp_path_factory.mktemp("site-packages")
    shutil.copytree(
        REPO_ROOT / "chitragupta",
        site / "chitragupta",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return site


@pytest.fixture(scope="module")
def empty(tmp_path_factory):
    return tmp_path_factory.mktemp("no-project")


def _pip(installed, empty, *argv):
    env = _env(PYTHONPATH=str(installed))
    return run_python("-m", *argv, cwd=empty, env=env)


def _checkout(empty, *argv):
    env = _env(CONFIG_PATH=str(empty / "config.toml"), CHITRAGUPTA_PROJECT=str(empty))
    return run_python("-m", *argv, cwd=empty, env=env)


@pytest.mark.parametrize("path", LEAVES, ids=LEAF_IDS)
def test_a_checkout_without_a_config_refuses_every_command_in_one_message(path, empty):
    result = _checkout(empty, "chitragupta", *path, *REQUIRED.get(tuple(path), []))
    assert result.returncode == _expected(path), result.stderr
    assert "Traceback" not in result.stderr
    assert "cp config.toml.example config.toml" in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize("path", SAMPLE, ids=[" ".join(p) for p in SAMPLE])
def test_an_installed_package_without_a_project_says_to_init(path, installed, empty):
    result = _pip(installed, empty, "chitragupta", *path)
    assert result.returncode == _expected(path), result.stderr
    assert "Traceback" not in result.stderr
    assert result.stderr.startswith("No chitragupta project here")
    assert f"no config.toml found from {empty.resolve()} upward" in result.stderr
    assert f"Run `{INIT}`" in result.stderr
    assert "example" not in result.stderr
    assert result.stderr.count("\n") == 1


@pytest.mark.parametrize("module", sorted(SHIMS))
def test_every_module_shim_refuses_cleanly(module, installed, empty):
    args = SHIMS[module]
    result = _pip(installed, empty, f"chitragupta.{module}", *args)
    assert result.returncode == _expected([module, *args]), result.stderr
    assert "Traceback" not in result.stderr
    assert result.stderr.startswith("No chitragupta project here")


def test_the_gate_never_passes_for_want_of_a_project(installed, empty):
    result = _pip(installed, empty, "chitragupta.draft", "gate", "x.md")
    assert result.returncode not in (0, 1)
    assert result.stdout == ""


@pytest.mark.parametrize("kind", ["pip", "checkout"])
def test_doctor_reports_the_toolchain_and_says_there_is_no_project(kind, installed, empty):
    if kind == "pip":
        result = _pip(installed, empty, "chitragupta", "doctor")
        fix = "run `chitragupta init`"
    else:
        result = _checkout(empty, "chitragupta", "doctor")
        fix = "run `cp config.toml.example config.toml`"
    assert result.returncode == 0, result.stderr
    assert "Traceback" not in result.stderr
    assert f"[project] no project yet: {fix}" in result.stdout
    assert "] pandoc " in result.stdout
    assert "the enrich extra" in result.stdout


def test_doctor_json_carries_the_same_line(installed, empty):
    result = _pip(installed, empty, "chitragupta", "doctor", "--json")
    assert result.returncode == 0, result.stderr
    checks = json.loads(result.stdout)["checks"]
    assert {"tag": "project", "message": "no project yet: run `chitragupta init`"} in checks
    assert all(set(check) == {"tag", "message"} for check in checks)


@pytest.mark.parametrize("argv", [["--version"], ["install", "--help"]], ids=" ".join)
def test_what_a_new_install_runs_first_still_works(argv, installed, empty):
    result = _pip(installed, empty, "chitragupta", *argv)
    assert result.returncode == 0, result.stderr
    assert "Traceback" not in result.stderr
    assert result.stdout.strip()


def test_init_dry_run_needs_no_project(empty):
    result = _checkout(empty, "chitragupta", "init", "--dry-run")
    assert result.returncode == 0, result.stderr
    assert "Traceback" not in result.stderr
    assert not (empty / "config.toml").exists()
