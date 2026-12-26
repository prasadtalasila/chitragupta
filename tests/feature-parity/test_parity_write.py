import hashlib
import json
import re
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest
from _parity_cases_write import CASES, LOOSE, REDLINE
from _parity_project import SURVEY, change_the_corpus, run_cli
from _parity_run import cli, compare, request

from chitragupta.core import config
from chitragupta.core.policy import scope
from chitragupta.webapp._routes import draft_writes, project_writes, review_writes

FOLDERS = ("content", "papers")
ROUTES = {
    route.path: route
    for module in (draft_writes, review_writes, project_writes)
    for route in module.ROUTES
}
PDFTOTEXT = shutil.which("pdftotext") or "pdftotext"
# Windows' CI leg has no pandoc: there both sides refuse alike, which the case still compares.
PANDOC = shutil.which("pandoc") is not None
DATED = ("docProps/core.xml",)
# latexdiff dates each side's file in the redline's header.
STAMPED = re.compile(rb"%DIF (?:DEL|ADD) [^\n]*")
CACHES = ("content/retrieval_index.json", "content/retrieval_passage_index.json")


def _loose(root, monkeypatch):
    (root / LOOSE).write_text("# Notes\n\nNo citations.\n", encoding="utf-8")


def _no_ledger(root, monkeypatch):
    config.LEDGER_PATH.unlink()


def _corpus_changed(root, monkeypatch):
    change_the_corpus(root)


def _no_tools(root, monkeypatch):
    empty = root.parent / "no-tools"
    empty.mkdir(exist_ok=True)
    monkeypatch.setenv("PATH", str(empty))


def _digested(root, monkeypatch):
    done = run_cli(root, "review", "digest", SURVEY, "--formats", "md")
    assert done.returncode == 0, done.stderr


def _snapshotted(root, monkeypatch):
    done = run_cli(root, "draft", "dossier", "snapshot", SURVEY, "--label", "first")
    assert done.returncode == 0, done.stderr


SETUPS = {
    "snapshotted": _snapshotted,
    "digested": _digested,
    "loose": _loose,
    "no_ledger": _no_ledger,
    "corpus_changed": _corpus_changed,
    "no_tools": _no_tools,
}


def _digest(path):
    if path.name == "snapshot.json":
        recorded = json.loads(path.read_text(encoding="utf-8"))
        recorded.pop("taken_at", None)
        return recorded
    if path.suffix == ".log":
        return "a compiler's log, dated"
    if path.name.endswith((".support.run.json", ".coverage.run.json", ".verbatim.run.json")):
        return "a run's duration, timed"
    if path.suffix == ".pdf":
        done = subprocess.run([PDFTOTEXT, str(path), "-"], capture_output=True, check=True)
        return hashlib.sha256(done.stdout).hexdigest()
    if path.name.endswith(".tar.gz"):
        with tarfile.open(path) as archive:
            return {m.name: archive.extractfile(m).read() for m in archive if m.isfile()}
    if path.suffix == ".docx":
        with zipfile.ZipFile(path) as archive:
            return {name: archive.read(name) for name in archive.namelist() if name not in DATED}
    text = STAMPED.sub(b"%DIF", path.read_bytes())
    return hashlib.sha256(text).hexdigest()


def files(root):
    found = {}
    for folder in FOLDERS:
        for path in sorted((root / folder).rglob("*")):
            relative = path.relative_to(root).as_posix()
            if path.is_file() and not relative.startswith(CACHES):
                found[relative] = _digest(path)
    return found


def _restore(root, source):
    for folder in FOLDERS:
        shutil.rmtree(root / folder, ignore_errors=True)
        shutil.copytree(source / folder, root / folder, symlinks=True)


def _changes(before, after):
    return {
        name: after.get(name)
        for name in before.keys() | after.keys()
        if before.get(name) != after.get(name)
    }


def _side(project, run):
    before = files(project)
    answer = run()
    return answer, _changes(before, files(project))


# The setup runs once, so both sides start from the same bytes, a filed
# baseline's date included; what it sets in the environment holds for both.
def both(case, client, recorder, project, monkeypatch, tmp_path):
    with monkeypatch.context() as scoped:
        if case.setup:
            SETUPS[case.setup](project, scoped)
        start = tmp_path / "start"
        _restore(start, project)
        cli_side, cli_changes = _side(project, lambda: cli(case))
        _restore(project, start)
        for archive in project.glob("drafts-*.tar.gz"):
            archive.unlink()
        recorder.taken()
        response, changes = _side(project, lambda: request(client, case))
        calls = recorder.taken()
    body = response.json()
    hidden = ROUTES[case.path].unprinted
    shown = {key: value for key, value in body.items() if key not in hidden}
    compare(case, response.status_code, shown, cli_side, calls, scope.UNRESTRICTED)
    assert changes == cli_changes, case.label
    return response.status_code, body, changes


FAST = [case for case in CASES if not case.slow]
SLOW = [case for case in CASES if case.slow]


@pytest.mark.parametrize("case", FAST, ids=[case.label for case in FAST])
def test_each_write_route_answers_and_writes_what_the_cli_does(
    client, recorder, project, monkeypatch, tmp_path, case
):
    status, _, _ = both(case, client, recorder, project, monkeypatch, tmp_path)
    assert status == (case.status if PANDOC or not case.pandoc else 503)


@pytest.mark.slow
@pytest.mark.parametrize("case", SLOW, ids=[case.label for case in SLOW])
def test_each_compiling_write_route_answers_and_writes_what_the_cli_does(
    client, recorder, project, monkeypatch, tmp_path, case
):
    status, body, changes = both(case, client, recorder, project, monkeypatch, tmp_path)
    print(
        "STATUS",
        case.label,
        status,
        body.get("refusal"),
        body.get("render_refused"),
        body.get("pdf"),
    )
    if case.path == REDLINE:
        redline = Path(body["redline"]).relative_to(project).as_posix()
        assert redline.endswith(".diff.pdf") and changes[redline]
