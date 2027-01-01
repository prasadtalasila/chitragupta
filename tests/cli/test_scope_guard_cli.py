import contextlib
import io
import json
import os
import shlex
import shutil
from pathlib import Path

import pytest

from chitragupta.cli import main as front
from chitragupta.core import results
from chitragupta.core.policy import scope
from tests.conftest import REPO_ROOT, run_python
from tests.core.policy.test_guard import REFUSED_ROWS, _call, _snapshot

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
DRAFT = Path("content", "drafts", "twin-basics", "ch-staleness.md")
BASELINE = Path("content", "review", "dt-overview", "survey.agenda.json")
BASELINED = Path("content", "drafts", "dt-overview", "survey.md")
REFUSED = "may only read"


@pytest.fixture
def project(tmp_path):
    copy = tmp_path / "sample-project"
    shutil.copytree(SAMPLE, copy)
    return copy


@pytest.fixture
def read_scope(tmp_path):
    path = tmp_path / "scope-0123456789abcdef"
    path.write_text("read\n", encoding="utf-8")
    return path


def _env(read_scope=None):
    env = {key: value for key, value in os.environ.items() if key != scope.VARIABLE}
    if read_scope is not None:
        env[scope.VARIABLE] = str(read_scope)
    return env


def _run(project, args, read_scope=None):
    return run_python("-m", *args, cwd=project, env=_env(read_scope))


ABBREVIATED = [
    ["chitragupta.review", "agenda", str(BASELINED), "--basel", str(BASELINE)],
    ["chitragupta.review", "agenda", str(BASELINED), f"--baseline={BASELINE}"],
    ["chitragupta.review", "coverage", str(DRAFT), "--query", "twin", "--wri"],
    ["chitragupta.corpus", "discover", "twin", "--ou", "x.json"],
]


@pytest.mark.parametrize("args", ABBREVIATED, ids=lambda args: args[-2])
def test_an_abbreviated_or_equals_write_flag_is_refused_and_changes_no_file(
    project, read_scope, args
):
    before = _snapshot(project)
    done = _run(project, args, read_scope)
    assert done.returncode == 1, done.stderr
    assert REFUSED in done.stderr and "Traceback" not in done.stderr
    assert done.stdout == ""
    assert _snapshot(project) == before


@pytest.mark.parametrize("args", ABBREVIATED, ids=lambda args: args[-2])
def test_under_json_the_refusal_is_a_write_scope_document(project, read_scope, args):
    before = _snapshot(project)
    done = _run(project, [*args, "--json"], read_scope)
    document = json.loads(done.stdout)
    assert done.returncode == 1
    assert document["refusal"]["reason"] == "write_scope"
    assert document["refusal"]["exit_code"] == 1
    assert _snapshot(project) == before


@pytest.mark.parametrize("args", ABBREVIATED, ids=lambda args: args[-2])
def test_with_the_variable_unset_the_guard_refuses_nothing(project, args):
    done = _run(project, args)
    assert REFUSED not in done.stderr + done.stdout
    assert "No ledger" in done.stderr + done.stdout


def test_an_always_filing_aid_under_read_prints_its_report_and_files_nothing(project, read_scope):
    args = ["chitragupta.review", "agenda", str(DRAFT), "--formats", "md"]
    before = _snapshot(project)
    guarded = _run(project, args, read_scope)
    assert guarded.returncode == 0, guarded.stderr
    assert _snapshot(project) == before
    unset = _run(project, args)
    assert unset.returncode == 0, unset.stderr
    filed = project / "content" / "review" / "twin-basics" / "ch-staleness.agenda.md"
    written = [f"  md   {filed}", f"  json {filed.with_suffix('.json')}"]
    assert unset.stdout.splitlines() == [*written, *guarded.stdout.splitlines()]
    assert unset.stderr == guarded.stderr


def test_an_unregistered_command_is_refused_under_any_scope(project, read_scope):
    read_scope.write_text("draft:content/drafts/twin-basics/ch-staleness.md\n", encoding="utf-8")
    done = _run(project, ["chitragupta", "init", "fresh"], read_scope)
    assert done.returncode == 1 and "`init`" in done.stderr
    assert not (project / "fresh").exists()


def test_the_webapp_is_refused_under_a_scope(project, read_scope):
    done = _run(project, ["chitragupta", "webapp", "--no-browser"], read_scope)
    assert done.returncode == 1 and "`webapp`" in done.stderr


def _argv(registry, row, draft):
    _, values = _call(registry, row)
    values = {
        key: draft if value == "x" else [draft] if value == ["x"] else value
        for key, value in values.items()
    }
    if row.verb == "draft dossier stage":
        values["stage"] = "skeleton"
    if row.verb == "draft dossier set-card":
        values["card"] = "ece-me"
    words = [w for w in shlex.split(results.INVOCATIONS[row.verb].command(values)) if w != "--json"]
    layer = words[2].removeprefix("chitragupta").removeprefix(".")
    extra = [
        f"--{flag}" for flag in ("accept", "unaccept", "reject", "unreject") if flag in row.when
    ]
    extra = [*extra, "x"] if extra else []
    return [layer, *words[3:], *extra] if layer else [*words[3:], *extra]


@pytest.mark.parametrize("as_json", [[], ["--json"]], ids=["text", "json"])
@pytest.mark.parametrize("row", REFUSED_ROWS, ids=lambda row: f"row{row.number}")
def test_every_write_row_is_refused_by_its_cli_without_a_traceback(
    registry, isolated_config, tmp_path, read_scope, monkeypatch, row, as_json
):
    draft = isolated_config.DRAFTS_DIR / "twin-basics" / "ch-staleness.md"
    draft.parent.mkdir(parents=True)
    shutil.copyfile(SAMPLE / DRAFT, draft)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(scope.VARIABLE, str(read_scope))
    monkeypatch.setattr("sys.stdin", io.StringIO("A summary.\n"))
    before = _snapshot(tmp_path)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = front.main([*_argv(registry, row, str(draft)), *as_json])
    assert code == 1
    assert f"`{row.verb}" in out.getvalue() + err.getvalue()
    assert "write_scope" in out.getvalue() or not as_json
    assert _snapshot(tmp_path) == before


BOUND_DRAFT = Path("content", "drafts", "dt-overview", "survey.md")

UNBOUND = [
    ["chitragupta.draft", "retrieve", "search", "twin", "--lo", str(DRAFT)],
    [
        "chitragupta.draft",
        "retrieve",
        "evidence",
        "twin",
        "--citekey",
        "<citekey>",
        f"--log={DRAFT}",
    ],
    ["chitragupta.draft", "render", str(BOUND_DRAFT), "--output-d", "content/elsewhere"],
    ["chitragupta.review", "coverage", str(DRAFT), "--query", "twin", "--wri"],
]


@pytest.mark.parametrize("args", UNBOUND, ids=lambda args: args[-2])
def test_under_a_draft_scope_an_abbreviated_flag_off_its_paths_is_refused(
    project, read_scope, args
):
    read_scope.write_text(f"draft:{BOUND_DRAFT.as_posix()}\n", encoding="utf-8")
    before = _snapshot(project)
    done = _run(project, args, read_scope)
    assert done.returncode == 1, done.stderr
    assert f"may write only `{BOUND_DRAFT.as_posix()}`" in done.stderr + done.stdout
    assert "Traceback" not in done.stderr
    assert _snapshot(project) == before


@pytest.mark.parametrize(
    "args",
    [
        ["chitragupta.draft", "retrieve", "search", "twin", "--lo", str(BOUND_DRAFT)],
        ["chitragupta.review", "coverage", str(BOUND_DRAFT), "--query", "twin", "--wri"],
    ],
    ids=["--lo", "--wri"],
)
def test_under_a_draft_scope_an_abbreviated_flag_on_its_paths_passes_the_guard(
    project, read_scope, args
):
    read_scope.write_text(f"draft:{BOUND_DRAFT.as_posix()}\n", encoding="utf-8")
    done = _run(project, args, read_scope)
    assert "may write only" not in done.stderr + done.stdout
    assert "No ledger" in done.stderr + done.stdout
