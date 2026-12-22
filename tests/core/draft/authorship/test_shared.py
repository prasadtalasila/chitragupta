import json
import shutil
import subprocess
import tarfile

import pytest

from chitragupta.core import config
from chitragupta.core.draft.authorship import Run, _store, labelled, person_step, start
from chitragupta.core.draft.authorship._shared import join_lines
from chitragupta.core.draft.dossier import _archive
from tests.core.draft.authorship.helpers import (
    by_author,
    journal,
    make_draft,
    tree,
    write,
    writing_as,
)

ATTRIBUTES = "journal/*.jsonl merge=union\n"
IGNORED = "labels.json\nhead.*\nopen.json\n.lock\n"
BASE = "The twin receives sensor data from the asset.\n"
ANA = "The twin streams sensor data from the asset.\n"
BEN = "The twin receives live sensor data from the asset.\n"
MERGED = "The twin streams live sensor data from the asset.\n"


def _read(draft, name):
    return (_store.folder(draft) / name).read_text(encoding="utf-8")


def test_git_files(isolated_config):
    draft = make_draft("one\n")
    person_step(draft)

    assert _read(draft, ".gitattributes") == ATTRIBUTES
    assert _read(draft, ".gitignore") == IGNORED


def test_git_files_come_to_a_journal_from_an_earlier_release(isolated_config):
    draft = make_draft("one\n")
    person_step(draft)
    (_store.folder(draft) / ".gitignore").unlink()
    (_store.folder(draft) / ".gitattributes").write_text("mine\n", encoding="utf-8")
    person_step(draft)

    assert (_read(draft, ".gitignore"), _read(draft, ".gitattributes")) == (IGNORED, "mine\n")


def test_a_draft_with_nothing_to_record_gets_no_git_files(isolated_config):
    draft = make_draft()
    person_step(draft)

    assert not (_store.folder(draft) / ".gitignore").exists()


def _git(*args, code=0):
    done = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=config.CONTENT_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == code, done.stderr
    return done.stdout


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
@pytest.mark.parametrize("names", [("ana", "ben"), ("person", "person")])
def test_a_real_git_merge_conflicts_only_in_the_draft(isolated_config, names):
    draft = make_draft(BASE)
    person_step(draft)
    _git("init", "-q", "-b", "main")
    for branch, name, text in [("main", None, None), ("other", names[1], BEN)]:
        if name is None:
            _git("add", "-A")
            _git("commit", "-qm", "base")
            continue
        _git("switch", "-qc", branch)
        write(draft, text)
        with writing_as(name):
            person_step(draft)
        _git("add", "-A")
        _git("commit", "-qm", branch)
    _git("switch", "-q", "main")
    write(draft, ANA)
    with writing_as(names[0]):
        person_step(draft)
        _git("add", "-A")
        _git("commit", "-qm", "ours")
        _git("merge", "-q", "other", code=1)
        unmerged = _git("diff", "--name-only", "--diff-filter=U").splitlines()
        write(draft, MERGED)
        person_step(draft)

    assert unmerged == [draft.relative_to(config.CONTENT_DIR).as_posix()]
    assert journal(draft, names[0])[-1]["kind"] == "merge"
    found = labelled(draft, [])
    whose = {unit.text: who for unit, who in zip(found.units, found.labels.authors, strict=True)}
    assert (whose["streams"], whose["live"]) == names


def _names(archive):
    with tarfile.open(archive) as tar:
        return {name.rsplit("authorship/", 1)[-1] for name in tar.getnames()}


def test_export_records_first(isolated_config, tmp_path):
    draft = make_draft("one\n")
    person_step(draft)
    start(draft, Run("codex", "s1"))
    write(draft, "one two\n")
    with writing_as("ana"):
        out, _ = _archive.export([], tmp_path / "b.tar.gz")

    assert by_author(labelled(draft, [])) == {"person": 1, "ana": 1}
    assert {"journal/ana.jsonl", "journal/person.jsonl", ".gitignore"} <= _names(out)
    assert not {"open.json", ".lock"} & _names(out)
    assert (_store.folder(draft) / "open.json").is_file()


def test_export_starts_no_journal(isolated_config, tmp_path):
    draft = make_draft("one\n")
    _archive.export([], tmp_path / "b.tar.gz")

    assert not _store.folder(draft).exists()


def test_export_by_name_records_only_that_draft(isolated_config, tmp_path):
    drafts = [make_draft("one\n", name=f"{name}.md") for name in ("a", "b")]
    for draft in drafts:
        person_step(draft)
        write(draft, "one two\n")
    _archive.export(["book/a"], tmp_path / "b.tar.gz")

    assert [len(journal(draft)) for draft in drafts] == [2, 1]


def test_restore_joins_journals(isolated_config, tmp_path):
    draft = make_draft(BASE)
    person_step(draft)
    path = _store.folder(draft) / "journal" / "ana.jsonl"
    with writing_as("ana"):
        write(draft, ANA)
        out, _ = _archive.export([], tmp_path / "b.tar.gz")
        theirs = path.read_bytes()
        path.unlink()
        write(draft, BEN)
        person_step(draft)
        ours = path.read_bytes()
    before = tree(config.CONTENT_DIR)

    planned = _archive.restore(out)
    assert tree(config.CONTENT_DIR) == before
    plan = _archive.restore(out, force=True)

    kept = _store.folder(draft) / "journal" / "person.jsonl"
    for found in (planned, plan):
        assert found.joined == [path, kept]
        assert not {path, kept} & set(found.overwrite)
    assert path.read_bytes() == ours + theirs
    assert len(journal(draft)) == 1


def test_a_journal_only_the_archive_has_is_new(isolated_config, tmp_path):
    draft = make_draft("one\n")
    person_step(draft)
    out, _ = _archive.export([], tmp_path / "b.tar.gz")
    path = _store.journal_path(draft)
    held = path.read_bytes()
    path.unlink()

    plan = _archive.restore(out, force=True)

    assert path in plan.new and not plan.joined
    assert path.read_bytes() == held


def _line(name):
    return json.dumps({"id": name}).encode() + b"\n"


@pytest.mark.parametrize(
    ("here", "there", "added", "after"),
    [
        (_line("a"), _line("a") + _line("b"), 1, _line("a") + _line("b")),
        (_line("a"), _line("a"), 0, _line("a")),
        (_line("a") + b'{"id": "to', _line("b"), 1, _line("a") + b'{"id": "to\n' + _line("b")),
        (_line("a"), b'[]\n{"id"\n{}\n\n' + _line("b"), 1, _line("a") + _line("b")),
        (_line("a").rstrip(), _line("b"), 1, _line("a") + _line("b")),
        (_line("a"), _line("b") + _line("b").rstrip(), 1, _line("a") + _line("b")),
    ],
)
def test_join_lines(tmp_path, here, there, added, after):
    path = tmp_path / "journal" / "ana.jsonl"
    path.parent.mkdir()
    path.write_bytes(here)

    assert join_lines(path, there) == added
    assert path.read_bytes() == after
