import errno
import os
import tarfile

import pytest

from chitragupta.core import config, failures
from chitragupta.core.draft.dossier.archive import build_dossier_restore, export
from chitragupta.core.draft.dossier.archive.backups import build_dossier_backups


@pytest.fixture
def draft(isolated_config):
    path = config.DRAFTS_DIR / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"one\n")
    return path


@pytest.mark.parametrize(
    "failure", [(OSError, errno.ENOSPC, "No space left"), (KeyboardInterrupt,)]
)
@pytest.mark.parametrize("earlier", [None, b"an earlier backup"])
def test_an_export_that_stops_leaves_no_backup(draft, monkeypatch, failure, earlier):
    kind, *arguments = failure
    failure = kind(*arguments)
    out = config.PROJECT_ROOT / "drafts-a.tar.gz"
    if earlier:
        out.write_bytes(earlier)
    before = sorted(config.PROJECT_ROOT.iterdir())
    seen = []

    def stops(self, path, arcname):
        self.fileobj.write(b"half")
        seen.append(set(config.PROJECT_ROOT.iterdir()) - set(before))
        raise failure

    monkeypatch.setattr(tarfile.TarFile, "add", stops)
    with pytest.raises(kind) as stopped:
        export([], out)
    assert sorted(config.PROJECT_ROOT.iterdir()) == before
    assert earlier is None or out.read_bytes() == earlier
    ((hidden,),) = seen
    assert hidden.name.startswith(".")
    if isinstance(failure, OSError):
        assert str(failures.explained(stopped.value)).startswith(f"The disk is full: {out} ")


def test_a_folder_that_cannot_be_written_names_the_file_asked_for(draft, monkeypatch):
    out = config.PROJECT_ROOT / "drafts-a.tar.gz"
    monkeypatch.setattr(tarfile, "open", lambda name, *_, **__: _denied(name))
    with pytest.raises(PermissionError) as denied:
        export([], out)
    assert denied.value.filename == str(out)


def _denied(name):
    raise PermissionError(errno.EACCES, "Permission denied", str(name))


def test_another_files_failure_keeps_its_own_name(draft, monkeypatch):
    monkeypatch.setattr(tarfile.TarFile, "add", lambda self, path, arcname: _denied(path))
    with pytest.raises(PermissionError) as denied:
        export([], config.PROJECT_ROOT / "drafts-a.tar.gz")
    assert denied.value.filename == str(draft)


def test_an_export_replaces_the_file_it_is_told_to(draft):
    out = config.PROJECT_ROOT / "drafts-a.tar.gz"
    out.write_bytes(b"old")
    export([], out)
    (entry,) = build_dossier_backups()["backups"]
    assert (entry["problem"], entry["holds"]) == (None, "1 draft")


def test_a_file_with_a_second_hard_link_comes_back(draft):
    try:
        os.link(draft, draft.with_name("twin.md"))
    except OSError:
        pytest.skip("this disk has no hard links")
    out = config.PROJECT_ROOT / "drafts-a.tar.gz"
    export([], out)
    assert build_dossier_restore(str(out), force=True)["performed"]
