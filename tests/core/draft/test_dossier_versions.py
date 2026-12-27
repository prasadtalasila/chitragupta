import errno
import json
import os
import shlex
import shutil
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier import (
    _retrieval,
    _versions,
    _versions_commands,
    _versions_figures,
)
from chitragupta.core.draft.dossier._versions import VersionError
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from chitragupta.core.draft.spec import digest
from chitragupta.core.refusals import EnvironmentRefused
from tests.conftest import VERSIONED_DRAFT as _MD_DRAFT
from tests.conftest import versioned_draft as _draft


def _figure(draft, base, forms=(".tex", ".txt")):
    for suffix in forms:
        path = draft.parent / f"{base}{suffix}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{base}{suffix} body\n", encoding="utf-8")


def _versions_dir(draft):
    return dossier_dir(draft) / _versions.VERSIONS_DIR


def test_first_snapshot_is_001_and_holds_draft_figures_and_manifest(isolated_config):
    draft = _draft()
    _figure(draft, "figures/estimator-loop")

    snap = _versions.take(draft, trigger="mark-revision", revision_label="pass 1")

    assert snap.number == 1 and snap.ref == "001"
    assert snap.path == _versions_dir(draft) / "001"
    assert snap.source.read_bytes() == draft.read_bytes()
    figures = snap.path / "figures"
    assert (figures / "estimator-loop.tex").read_text() == "figures/estimator-loop.tex body\n"
    assert (figures / "estimator-loop.txt").read_text() == "figures/estimator-loop.txt body\n"
    manifest = json.loads((snap.path / "snapshot.json").read_text())
    assert set(manifest) == {
        "number",
        "label",
        "taken_at",
        "trigger",
        "revision_label",
        "fingerprint",
        "draft_name",
    }
    assert manifest["trigger"] == "mark-revision"
    assert manifest["revision_label"] == "pass 1"
    assert manifest["draft_name"] == "survey.md"
    assert manifest["label"] == ""


def test_only_figures_the_draft_names_are_copied(isolated_config):
    draft = _draft()
    _figure(draft, "figures/estimator-loop")
    _figure(draft, "figures/unused")

    snap = _versions.take(draft, trigger="mark-revision")

    assert sorted(p.name for p in (snap.path / "figures").iterdir()) == [
        "estimator-loop.tex",
        "estimator-loop.txt",
    ]


def test_a_named_figure_with_no_files_is_skipped_silently(isolated_config):
    draft = _draft()

    snap = _versions.take(draft, trigger="mark-revision")

    assert snap.source.is_file()
    assert not (snap.path / "figures").exists()


def test_mark_revision_snapshot_is_skipped_when_unchanged(isolated_config):
    draft = _draft()
    assert _versions.take(draft, trigger="mark-revision") is not None

    assert _versions.take(draft, trigger="mark-revision") is None
    assert [p.name for p in _versions_dir(draft).iterdir()] == ["001"]


def test_mark_revision_snapshot_is_taken_after_an_edit(isolated_config):
    draft = _draft()
    _versions.take(draft, trigger="mark-revision")
    draft.write_text(_MD_DRAFT + "\nmore\n", encoding="utf-8")

    assert _versions.take(draft, trigger="mark-revision").ref == "002"


def test_manual_snapshot_is_taken_even_when_unchanged(isolated_config):
    draft = _draft()
    _versions.take(draft, trigger="mark-revision")

    snap = _versions.take(draft, trigger="manual", label="milestone")

    assert snap is not None and snap.number == 2
    assert snap.trigger == "manual"


def test_label_becomes_a_slug_suffix(isolated_config):
    draft = _draft()
    _versions.take(draft, trigger="mark-revision")

    snap = _versions.take(draft, trigger="manual", label="Sent to supervisor")

    assert snap.path == _versions_dir(draft) / "002-sent-to-supervisor"
    assert snap.label == "Sent to supervisor"
    assert _versions.list_versions(draft)[1] == snap


@pytest.mark.parametrize("bad", ["", "  ", "123", "§ → ‽", "§4 →"])
def test_manual_label_refused(isolated_config, bad):
    draft = _draft()

    with pytest.raises(VersionError):
        _versions.take(draft, trigger="manual", label=bad)
    assert not _versions_dir(draft).exists()


def test_label_slug_folds_accents_and_collapses_runs():
    assert _versions.label_slug("  Café -- Draft #2!  ") == "cafe-draft-2"


def test_duplicate_label_refused(isolated_config):
    draft = _draft()
    _versions.take(draft, trigger="manual", label="Sent to supervisor")

    with pytest.raises(VersionError, match="sent-to-supervisor"):
        _versions.take(draft, trigger="manual", label="sent  TO supervisor")


def test_unknown_trigger_refused(isolated_config):
    with pytest.raises(VersionError, match="trigger"):
        _versions.take(_draft(), trigger="cron")


def test_resolve_by_number_label_and_latest(isolated_config):
    draft = _draft()
    _versions.take(draft, trigger="mark-revision")
    labelled = _versions.take(draft, trigger="manual", label="Sent to supervisor")
    draft.write_text(_MD_DRAFT + "\nmore\n", encoding="utf-8")
    newest = _versions.take(draft, trigger="mark-revision")

    assert _versions.resolve(draft, "2") == labelled
    assert _versions.resolve(draft, "002") == labelled
    assert _versions.resolve(draft, "sent-to-supervisor") == labelled
    assert _versions.resolve(draft, "Sent to supervisor") == labelled
    assert _versions.resolve(draft, "002-sent-to-supervisor") == labelled
    assert _versions.resolve(draft, None) == newest == _versions.latest(draft)
    assert [s.number for s in _versions.list_versions(draft)] == [1, 2, 3]


def test_resolve_unknown_lists_what_exists(isolated_config):
    draft = _draft()
    _versions.take(draft, trigger="mark-revision")
    _versions.take(draft, trigger="manual", label="Sent to supervisor")

    with pytest.raises(VersionError) as raised:
        _versions.resolve(draft, "7")
    assert "001" in str(raised.value)
    assert "sent-to-supervisor" in str(raised.value)


def test_every_name_the_refusal_lists_resolves(isolated_config):
    draft = _draft()
    _versions.take(draft, trigger="mark-revision")
    _versions.take(draft, trigger="manual", label="webapp-bind-20261203-142500-62eb")

    with pytest.raises(VersionError) as raised:
        _versions.resolve(draft, "7")
    held = str(raised.value).split("It has: ")[1].rstrip(".").split(", ")
    assert [_versions.resolve(draft, name).number for name in held] == [1, 2]


def test_resolve_with_no_versions_names_mark_revision_and_against(isolated_config):
    draft = _draft()

    assert _versions.latest(draft) is None
    assert _versions.list_versions(draft) == []
    with pytest.raises(VersionError) as raised:
        _versions.resolve(draft, None)
    assert "mark-revision" in str(raised.value)
    assert "--against <file>" in str(raised.value)


def test_unfinished_and_foreign_directories_are_not_versions(isolated_config):
    draft = _draft()
    _versions.take(draft, trigger="mark-revision")
    (_versions_dir(draft) / ".tmp-002").mkdir()
    (_versions_dir(draft) / "notes").mkdir()

    assert [s.ref for s in _versions.list_versions(draft)] == ["001"]


def test_tex_fragment_snapshot_copies_its_figures(isolated_config):
    text = "\\section{Intro}\n\n\\input{figures/x.tex}\n%figure: figures/x\n"
    draft = _draft("chapter.tex", text)
    _figure(draft, "figures/x")

    snap = _versions.take(draft, trigger="mark-revision")

    assert snap.source == snap.path / "chapter.tex"
    assert (snap.path / "figures" / "x.tex").is_file()
    assert (snap.path / "figures" / "x.txt").is_file()


@pytest.mark.parametrize(
    "name, text",
    [
        ("survey.md", _MD_DRAFT),
        (
            "chapter.tex",
            "\\section{Intro}\n\n\\input{figures/estimator-loop.tex}\n"
            "%figure: figures/estimator-loop\n",
        ),
    ],
)
def test_a_crlf_draft_keeps_its_figures_and_stamps_fingerprint(isolated_config, name, text):
    draft = _draft(name, "")
    draft.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    _figure(draft, "figures/estimator-loop")

    snap = _versions.take(draft, trigger="mark-revision")

    assert snap.source.read_bytes() == draft.read_bytes()
    assert (snap.path / "figures" / "estimator-loop.tex").is_file()
    assert (snap.path / "figures" / "estimator-loop.txt").is_file()
    assert snap.fingerprint == digest(draft.read_text(encoding="utf-8"))


def test_figure_names_dedupes_in_order():
    md = "<!-- figure: figures/b -->\n<!-- figure: figures/a -->\n<!-- figure: figures/b -->\n"
    tex = "\\input{figures/c.tex}\n%figure: figures/c\n% figure: figures/d\n"

    assert _versions_figures.figure_names(md, ".md") == ["figures/b", "figures/a"]
    assert _versions_figures.figure_names(tex, ".tex") == ["figures/c", "figures/d"]


def test_mark_revision_takes_no_label(isolated_config):
    with pytest.raises(VersionError, match="revision_label"):
        _versions.take(_draft(), trigger="mark-revision", label="pass 1")


def test_a_corrupt_manifest_is_reported_not_skipped(isolated_config):
    draft = _draft()
    snap = _versions.take(draft, trigger="mark-revision")
    (snap.path / _versions.SNAPSHOT_JSON).write_text("{not json", encoding="utf-8")

    with pytest.raises(VersionError, match="not a snapshot manifest"):
        _versions.list_versions(draft)


def test_a_failed_write_leaves_no_version_behind(isolated_config, monkeypatch):
    draft = _draft()

    def fail(*_args):
        raise OSError("disk full")

    monkeypatch.setattr(_versions, "_write", fail)
    with pytest.raises(OSError, match="disk full"):
        _versions.take(draft, trigger="mark-revision")
    assert list(_versions_dir(draft).iterdir()) == []


def test_mark_revision_takes_a_snapshot_with_its_label(isolated_config):
    draft = _draft()

    path = _retrieval.mark_revision(draft, "shorten §4")

    snap = _versions.latest(draft)
    assert snap.trigger == "mark-revision"
    assert snap.revision_label == "shorten §4" and snap.label == ""
    assert "| shorten §4 |" in path.read_text(encoding="utf-8")


def test_mark_revision_unchanged_draft_writes_row_but_no_snapshot(isolated_config):
    draft = _draft()
    _retrieval.mark_revision(draft, "pass 1")

    path = _retrieval.mark_revision(draft, "pass 2")

    assert [snap.ref for snap in _versions.list_versions(draft)] == ["001"]
    assert "| pass 2 |" in path.read_text(encoding="utf-8")


def test_mark_revision_on_a_missing_draft_writes_row_but_no_snapshot(isolated_config):
    draft = config.DRAFTS_DIR / "dt" / "nowhere.md"

    path = _retrieval.mark_revision(draft, "pass 1")

    assert "| pass 1 |" in path.read_text(encoding="utf-8")
    assert _versions.list_versions(draft) == []


def test_a_corrupt_snapshot_warns_but_still_marks_the_revision(isolated_config, emitted):
    draft = _draft()
    snap = _versions.take(draft, trigger="mark-revision")
    dossier.init(draft, "survey")
    (snap.path / _versions.SNAPSHOT_JSON).write_text("{not json", encoding="utf-8")

    path = _retrieval.mark_revision(draft, "pass 2")

    assert "| pass 2 |" in path.read_text(encoding="utf-8")
    assert [event["channel"] for event in emitted] == ["note", "note"]
    assert "authorship of" in emitted[0]["text"]
    assert all("not a snapshot manifest" in event["text"] for event in emitted)
    assert emitted[1]["text"].endswith("; no snapshot taken")


def test_export_restore_round_trip_keeps_versions(isolated_config, tmp_path):
    draft = _draft()
    _figure(draft, "figures/estimator-loop")
    dossier.init(draft, "survey")
    first = _versions.take(draft, trigger="mark-revision", revision_label="pass 1")
    draft.write_text(_MD_DRAFT + "\nmore\n", encoding="utf-8")
    _versions.take(draft, trigger="manual", label="sent to supervisor")
    held = sorted(
        path.relative_to(_versions_dir(draft)).as_posix()
        for path in _versions_dir(draft).rglob("*")
    )
    archive, _ = dossier.export([], tmp_path / "bundle.tar.gz")
    shutil.rmtree(dossier_dir(draft))

    dossier.restore(archive, force=True)

    restored = sorted(
        path.relative_to(_versions_dir(draft)).as_posix()
        for path in _versions_dir(draft).rglob("*")
    )
    assert restored == held
    assert [snap.ref for snap in _versions.list_versions(draft)] == ["001", "002"]
    assert _versions.resolve(draft, "1").source.read_bytes() == first.source.read_bytes()
    assert _versions.resolve(draft, "sent to supervisor").label == "sent to supervisor"


def _filled_dossier(draft):
    dossier.init(draft, "survey")
    folder = dossier_dir(draft)
    (folder / "math.md").write_text("| x | y |\n", encoding="utf-8")
    (folder / "notes").mkdir()
    (folder / "notes" / "deep.md").write_text("deep\n", encoding="utf-8")
    return folder


def test_a_dossier_snapshot_holds_the_dossier_s_top_level_files_only(isolated_config, tmp_path):
    draft = _draft()
    folder = _filled_dossier(draft)
    _versions.take(draft, trigger="mark-revision")
    outside = tmp_path / "secret.md"
    outside.write_text("not yours\n", encoding="utf-8")
    (folder / "linked.md").symlink_to(outside)

    snap = _versions.take(draft, trigger="manual", label="bind", with_dossier=True)

    copied = snap.path / _versions.DOSSIER_COPY
    regular = sorted(
        path.name for path in folder.iterdir() if path.is_file() and not path.is_symlink()
    )
    assert sorted(path.name for path in copied.iterdir()) == regular
    assert "math.md" in regular and "linked.md" not in regular
    for name in regular:
        assert (copied / name).read_bytes() == (folder / name).read_bytes()
    assert snap.source.read_bytes() == draft.read_bytes()
    manifest = json.loads((snap.path / "snapshot.json").read_text())
    assert "dossier" not in manifest


def test_a_plain_snapshot_holds_no_dossier(isolated_config):
    draft = _draft()
    _filled_dossier(draft)

    snap = _versions.take(draft, trigger="manual", label="plain")

    assert not (snap.path / _versions.DOSSIER_COPY).exists()


def test_a_failure_mid_dossier_copy_leaves_no_version(isolated_config, monkeypatch):
    draft = _draft()
    _filled_dossier(draft)
    copies = []
    real_copy = shutil.copyfile

    def copy_then_fail(source, target):
        if copies:
            raise OSError("disk full")
        copies.append(source)
        return real_copy(source, target)

    monkeypatch.setattr(_versions.shutil, "copyfile", copy_then_fail)
    with pytest.raises(OSError, match="disk full"):
        _versions.take(draft, trigger="manual", label="bind", with_dossier=True)
    assert copies
    assert list(_versions_dir(draft).iterdir()) == []


def test_a_label_keeps_its_meaning_over_a_directory_name(isolated_config):
    draft = _draft()
    _versions.take(draft, trigger="manual", label="first")
    labelled = _versions.take(draft, trigger="manual", label="001-first")

    assert _versions.resolve(draft, "001-first") == labelled
    assert _versions.resolve(draft, "002-001-first") == labelled


def _evidence(draft, text="# Evidence\n\nkept\n"):
    folder = dossier_dir(draft)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "evidence.md").write_text(text, encoding="utf-8")


def test_a_labelled_snapshot_keeps_the_dossier(isolated_config):
    draft = _draft()
    _evidence(draft)

    payload = build_dossier_snapshot(str(draft), "sent to supervisor")

    kept = _versions_dir(draft) / payload["snapshot"] / _versions.DOSSIER_COPY / "evidence.md"
    assert kept.read_text(encoding="utf-8") == "# Evidence\n\nkept\n"


def test_mark_revision_keeps_the_dossier(isolated_config):
    draft = _draft()
    _evidence(draft)

    _retrieval.mark_revision(draft, "pass 1")

    kept = _versions_dir(draft) / "001" / _versions.DOSSIER_COPY / "evidence.md"
    assert kept.read_text(encoding="utf-8") == "# Evidence\n\nkept\n"


def test_mark_revision_on_a_draft_with_no_dossier_yet_still_snapshots(isolated_config):
    draft = _draft()
    assert not dossier_dir(draft).exists()

    _retrieval.mark_revision(draft, "pass 1")

    assert (_versions_dir(draft) / "001" / _versions.DOSSIER_COPY).is_dir()


def test_mark_revision_snapshots_an_unchanged_draft_whose_latest_version_has_no_dossier(
    isolated_config,
):
    draft = _draft()
    _evidence(draft)
    _versions.take(draft, trigger="mark-revision")

    _retrieval.mark_revision(draft, "pass 1")

    latest = _versions.list_versions(draft)[-1]
    assert latest.number == 2
    assert (latest.path / _versions.DOSSIER_COPY / "evidence.md").is_file()


def test_mark_revision_snapshots_an_unchanged_draft_whose_dossier_changed(isolated_config):
    draft = _draft()
    _evidence(draft)
    _retrieval.mark_revision(draft, "pass 1")
    _evidence(draft, "# Evidence\n\nrevised\n")

    _retrieval.mark_revision(draft, "pass 2")

    latest = _versions.list_versions(draft)[-1]
    assert latest.number == 2
    kept = latest.path / _versions.DOSSIER_COPY / "evidence.md"
    assert kept.read_text(encoding="utf-8") == "# Evidence\n\nrevised\n"


def test_mark_revision_skips_when_only_its_own_retrieval_log_moved(isolated_config):
    draft = _draft()
    _evidence(draft)
    _retrieval.mark_revision(draft, "pass 1")

    _retrieval.mark_revision(draft, "pass 2")

    assert len(_versions.list_versions(draft)) == 1


def _numbers(draft):
    return sorted(child.name for child in _versions_dir(draft).iterdir())


def test_a_snapshot_placed_after_the_listing_takes_the_next_number(isolated_config, monkeypatch):
    draft = _draft()
    listed = _versions._numbered_dirs
    nested, calls = [], []

    def racing(path):
        found = listed(path)
        calls.append(path)
        if len(calls) == 2:
            nested.append(_versions.take(path, trigger="manual", label="other"))
        return found

    monkeypatch.setattr(_versions, "_numbered_dirs", racing)
    mine = _versions.take(draft, trigger="manual", label="mine")
    assert (nested[0].number, mine.number) == (1, 2)
    assert _numbers(draft) == ["001-other", "002-mine"]


def test_a_snapshot_taken_while_another_is_written_takes_the_next_number(
    isolated_config, monkeypatch
):
    draft = _draft()
    write = _versions._write
    nested, started = [], []

    def racing(*args):
        if not started:
            started.append(True)
            nested.append(_versions.take(draft, trigger="manual", label="other"))
        write(*args)

    monkeypatch.setattr(_versions, "_write", racing)
    mine = _versions.take(draft, trigger="manual", label="mine")
    assert (mine.number, nested[0].number) == (1, 2)
    assert _numbers(draft) == ["001-mine", "002-other"]
    assert [s.ref for s in _versions.list_versions(draft)] == ["001", "002"]


def test_a_staging_folder_a_killed_snapshot_left_is_swept_once_stale(isolated_config):
    draft = _draft()
    _versions.take(draft, trigger="mark-revision")
    root = _versions_dir(draft)
    stale, fresh, gone = root / ".tmp-002", root / ".tmp-abcd1234", root / ".tmp-gone-001"
    for folder in (stale, fresh, gone):
        folder.mkdir()
        (folder / draft.name).write_text("half\n", encoding="utf-8")
    hour_ago = stale.stat().st_mtime - _versions.STALE_SECONDS - 1
    for folder in (stale, gone):
        os.utime(folder, (hour_ago, hour_ago))

    snap = _versions.take(draft, trigger="manual", label="next")

    assert not stale.exists() and fresh.is_dir() and gone.is_dir()
    assert snap.ref == "002"


def test_a_staging_folder_another_snapshot_just_placed_does_not_stop_the_sweep(
    isolated_config, monkeypatch
):
    draft = _draft()
    _versions.take(draft, trigger="mark-revision")
    placed = _versions_dir(draft) / ".tmp-777"
    real_glob = Path.glob
    monkeypatch.setattr(Path, "glob", lambda self, pattern: [*real_glob(self, pattern), placed])

    snap = _versions.take(draft, trigger="manual", label="next")

    assert snap.ref == "002"


def test_a_failed_write_leaves_no_staging_folder(isolated_config, monkeypatch):
    draft = _draft()

    def fails(*_args):
        raise OSError("disk full")

    monkeypatch.setattr(_versions, "_write", fails)
    with pytest.raises(OSError, match="disk full"):
        _versions.take(draft, trigger="manual", label="x")
    assert _numbers(draft) == []


def test_no_free_number_within_the_tries_is_refused(isolated_config, monkeypatch):
    draft = _draft()
    monkeypatch.setattr(_versions, "_TRIES", 2)
    for name in (".tmp-001", ".tmp-002"):
        (_versions_dir(draft) / name).mkdir(parents=True)
    with pytest.raises(VersionError, match="No free snapshot number"):
        _versions.take(draft, trigger="manual", label="x")
    assert _numbers(draft) == [".tmp-001", ".tmp-002"]


def _boundaries(draft):
    log = dossier_dir(draft) / "retrieval.md"
    lines = log.read_text(encoding="utf-8").splitlines() if log.is_file() else []
    return [line.split(" | ")[2] for line in lines if "| revision |" in line]


def test_new_revision_takes_the_version_even_when_nothing_changed(isolated_config):
    draft = _draft()
    dossier.init(draft, "survey")

    build_dossier_snapshot(str(draft), "a", new_revision=True)
    build_dossier_snapshot(str(draft), "b", new_revision=True)

    assert [snap.label for snap in _versions.list_versions(draft)] == ["a", "b"]
    assert _versions.resolve(draft, "b").number == 2


def test_new_revision_adds_one_boundary_row_with_the_label(isolated_config):
    draft = _draft()
    dossier.init(draft, "survey")

    build_dossier_snapshot(str(draft), "to ben |  draft 2", new_revision=True)

    assert _boundaries(draft) == ["to ben \\| draft 2"]
    kept = _versions.latest(draft).path / _versions.DOSSIER_COPY / "retrieval.md"
    assert "| revision |" not in kept.read_text(encoding="utf-8")


def test_a_snapshot_adds_no_boundary_unless_asked(isolated_config):
    draft = _draft()
    dossier.init(draft, "survey")

    build_dossier_snapshot(str(draft), "a")

    assert _boundaries(draft) == []


def test_new_revision_on_a_draft_with_no_dossier_writes_the_log(isolated_config):
    draft = _draft()

    build_dossier_snapshot(str(draft), "a", new_revision=True)

    assert _boundaries(draft) == ["a"]


def test_a_refused_label_adds_no_boundary(isolated_config):
    draft = _draft()
    dossier.init(draft, "survey")
    log = dossier_dir(draft) / "retrieval.md"
    before = log.read_bytes()

    with pytest.raises(VersionError, match="is all digits, which would be read"):
        build_dossier_snapshot(str(draft), "123", new_revision=True)

    assert log.read_bytes() == before
    assert _versions.list_versions(draft) == []


def test_a_snapshot_that_fails_adds_no_boundary(isolated_config, monkeypatch):
    draft = _draft()
    dossier.init(draft, "survey")

    def full(*args):
        raise OSError("disk full")

    monkeypatch.setattr(_versions, "_write", full)
    with pytest.raises(OSError, match="disk full"):
        build_dossier_snapshot(str(draft), "a", new_revision=True)

    assert _boundaries(draft) == []


def test_a_boundary_that_cannot_be_written_keeps_the_version(isolated_config):
    draft = _draft()
    (dossier_dir(draft) / "retrieval.md").mkdir(parents=True)

    with pytest.raises(EnvironmentRefused, match=r"retrieval\.md") as refused:
        build_dossier_snapshot(str(draft), "a", new_revision=True)

    assert [snap.label for snap in _versions.list_versions(draft)] == ["a"]
    assert str(refused.value).splitlines()[1:] == [_kept(draft, "a", "a")]
    assert "run this again" not in str(refused.value)


def _kept(draft, slug, label):
    return (
        f"The version was kept, as 001-{slug}, but its revision row is missing. Once this is "
        f"fixed, `draft dossier mark-revision {shlex.quote(str(draft))} --label {label}` adds the "
        "row."
    )


def test_a_boundary_that_fails_for_another_reason_also_says_the_version_was_kept(
    isolated_config, monkeypatch
):
    def failing(*args):
        raise OSError(errno.EIO, "Input/output error")

    monkeypatch.setattr(_versions_commands, "append_revision", failing)
    draft = _draft()
    with pytest.raises(EnvironmentRefused) as refused:
        build_dossier_snapshot(str(draft), "sent to Ben", new_revision=True)

    told = _kept(draft, "sent-to-ben", "'sent to Ben'")
    assert str(refused.value) == f"[Errno {errno.EIO}] Input/output error\n{told}"
