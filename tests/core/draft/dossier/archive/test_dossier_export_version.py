import json
import shutil
import tarfile

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError, _versions, dossier_dir
from chitragupta.core.draft.dossier import archive
from chitragupta.core.draft.dossier.archive import _version, name as _archive_name
from chitragupta.core.draft.snapshots import VersionError
from chitragupta.core.refusals import OutsideProject, UsageRefused
from tests.fixed_day import DAY, fix_day

NAME = "dt-for-engineers"
MARKER = "\n<!-- figure: figures/loop -->\n"


@pytest.fixture
def draft(isolated_config):
    path = config.DRAFTS_DIR / f"{NAME}.md"
    figure = path.parent / "figures" / "loop.tex"
    figure.parent.mkdir(parents=True)
    figure.write_text("one", encoding="utf-8")
    path.write_bytes(b"one" + MARKER.encode())
    dossier.init(path, "survey")
    (dossier_dir(path) / "steering.md").write_bytes(b"steer one")
    _versions.take(path, trigger=snapshots.MANUAL, label="first", with_dossier=True)
    path.write_bytes(b"two" + MARKER.encode())
    figure.write_text("two", encoding="utf-8")
    (dossier_dir(path) / "steering.md").write_bytes(b"steer two")
    (dossier_dir(path) / "math.md").write_text("later\n", encoding="utf-8")
    review = config.REVIEW_DIR / f"{NAME}.agenda.md"
    review.parent.mkdir(parents=True, exist_ok=True)
    review.write_text("report\n", encoding="utf-8")
    (config.CONTENT_DIR / "tokens.jsonl").write_text(
        json.dumps({"draft": f"{NAME}.md", "id": "a"}) + "\n", encoding="utf-8"
    )
    return path


@pytest.fixture
def here(tmp_path, monkeypatch):
    folder = tmp_path / "here"
    folder.mkdir()
    monkeypatch.chdir(folder)
    return folder


def _read(out, name=f"drafts/{NAME}.md"):
    with tarfile.open(out) as tar:
        return tar.extractfile(name).read()


def test_a_versions_backup_holds_that_text_at_the_live_path(draft, tmp_path):
    out, count = archive.export([NAME], tmp_path / "b.tar.gz", at="1")
    with tarfile.open(out) as tar:
        names = tar.getnames()
        assert tar.extractfile(f"drafts/{NAME}.md").read() == b"one" + MARKER.encode()
        assert tar.extractfile("drafts/figures/loop.tex").read() == b"one"
        assert tar.extractfile(f"dossiers/{NAME}/steering.md").read() == b"steer one"
        assert tar.pax_headers == {"CHITRAGUPTA.version": "001"}
    assert count == len(names) == len(set(names))
    assert f"dossiers/{NAME}/scope.md" in names
    assert f"dossiers/{NAME}/math.md" not in names
    assert not [n for n in names if "/versions/" in n or n.startswith("review/")]
    assert not [n for n in names if n.endswith("snapshot.json")]
    assert "tokens.jsonl" not in names


def test_a_whole_backup_names_no_version(draft, tmp_path):
    out, _ = archive.export([NAME], tmp_path / "b.tar.gz")
    with tarfile.open(out) as tar:
        assert "tokens.jsonl" in tar.getnames()
        assert tar.pax_headers == {}


@pytest.mark.parametrize("ref", ["first", "001-first", "001"])
def test_it_is_found_by_label_and_by_folder_name(draft, tmp_path, ref):
    out, _ = archive.export([NAME], tmp_path / "b.tar.gz", at=ref)
    assert _read(out).startswith(b"one")


def test_it_restores_with_no_change_to_the_format(draft, tmp_path):
    out, count = archive.export([NAME], tmp_path / "b.tar.gz", at="1")
    plan = archive.restore(out, force=True)
    assert draft.read_bytes() == b"one" + MARKER.encode()
    assert (dossier_dir(draft) / "steering.md").read_bytes() == b"steer one"
    assert len(plan.new + plan.overwrite + plan.joined) == count


def test_it_restores_where_the_draft_is_gone(draft, tmp_path):
    out, count = archive.export([NAME], tmp_path / "b.tar.gz", at="1")
    shutil.rmtree(config.CONTENT_DIR)
    assert len(archive.restore(out, force=True).new) == count
    assert draft.read_bytes().startswith(b"one")


def test_a_draft_in_a_topic_folder_is_named_by_its_path(draft, tmp_path):
    nested = config.DRAFTS_DIR / "dt" / "survey.v2.tex"
    nested.parent.mkdir()
    nested.write_text("one", encoding="utf-8")
    dossier.init(nested, "survey")
    _versions.take(nested, trigger=snapshots.MANUAL, label="first", with_dossier=True)
    out, _ = archive.export(["dt/survey.v2"], tmp_path / "b.tar.gz", at="first")
    assert _read(out, "drafts/dt/survey.v2.tex") == b"one"


@pytest.mark.parametrize("names", [[], [NAME, "other"]])
def test_at_needs_exactly_one_name(draft, tmp_path, names):
    with pytest.raises(UsageRefused, match="--at backs up one draft, so name exactly one"):
        archive.export(names, tmp_path / "b.tar.gz", at="1")
    assert not (tmp_path / "b.tar.gz").exists()


@pytest.mark.parametrize("name", ["dt", "nowhere", f"{NAME}.md", f"./{NAME}", "figures/loop"])
def test_at_refuses_a_name_that_is_no_draft(draft, tmp_path, name):
    (config.DRAFTS_DIR / "dt").mkdir()
    with pytest.raises(UsageRefused) as refused:
        archive.export([name], tmp_path / "b.tar.gz", at="1")
    assert str(refused.value) == (
        f"--at backs up one draft, and {name} names none. Give its path under content/drafts/ "
        "without the suffix, such as my-topic/survey."
    )


def test_at_refuses_a_name_two_drafts_share(draft, tmp_path):
    draft.with_suffix(".tex").write_text("x", encoding="utf-8")
    with pytest.raises(UsageRefused) as refused:
        archive.export([NAME], tmp_path / "b.tar.gz", at="1")
    assert str(refused.value) == (
        f"--at backs up one draft, and {NAME} names {NAME}.md and {NAME}.tex. Rename one of them, "
        "then export again."
    )


def test_at_refuses_with_rendered(draft, tmp_path):
    with pytest.raises(UsageRefused, match="--at does not go with --with-rendered"):
        archive.export([NAME], tmp_path / "b.tar.gz", with_rendered=True, at="1")


def test_a_version_with_no_dossier_copy_is_refused(draft, tmp_path):
    _versions.take(draft, trigger=snapshots.MANUAL, label="plain")
    with pytest.raises(VersionError) as refused:
        archive.export([NAME], tmp_path / "b.tar.gz", at="plain")
    assert str(refused.value) == "002-plain holds no dossier, so it cannot be backed up."
    assert not (tmp_path / "b.tar.gz").exists()


def test_an_unknown_version_is_refused_with_the_ones_there_are(draft, tmp_path):
    with pytest.raises(VersionError, match="has no version '7'. It has: 001-first"):
        archive.export([NAME], tmp_path / "b.tar.gz", at="7")


def test_a_version_of_another_file_with_the_same_stem_is_refused(draft, tmp_path):
    draft.rename(draft.with_suffix(".tex"))
    with pytest.raises(VersionError) as refused:
        archive.export([NAME], tmp_path / "b.tar.gz", at="1")
    assert str(refused.value) == (
        f"001-first is a snapshot of {NAME}.md, not of {NAME}.tex, so it cannot be backed up."
    )


def test_a_live_path_that_leaves_the_folder_is_refused_in_words_for_a_backup(
    draft, tmp_path, monkeypatch
):
    real = config.resolves_inside
    monkeypatch.setattr(
        config, "resolves_inside", lambda path, root: path.name != "loop.tex" and real(path, root)
    )
    with pytest.raises(OutsideProject, match="so 001-first cannot be backed up. Remove"):
        archive.export([NAME], tmp_path / "b.tar.gz", at="1")


def test_version_members_names_every_file_for_the_archive(draft):
    snap, members = _version.version_members(NAME, "1")
    assert snap.ref == "001"
    assert (snap.source, f"drafts/{NAME}.md") in members
    assert [name for _, name in members] == sorted(name for _, name in members)


def test_a_second_backup_the_same_day_takes_a_new_name(draft, here, monkeypatch):
    fix_day(monkeypatch, _archive_name)
    made = [archive.build_dossier_export([NAME])["archive"] for _ in range(3)]
    stem = f"drafts-{NAME}-{DAY}"
    assert made == [f"{stem}.tar.gz", f"{stem}-2.tar.gz", f"{stem}-3.tar.gz"]
    made = [archive.build_dossier_export([NAME], at="first")["archive"] for _ in range(2)]
    stem = f"drafts-{NAME}-v001-{DAY}"
    assert made == [f"{stem}.tar.gz", f"{stem}-2.tar.gz"]
    assert archive.build_dossier_export([])["archive"] == f"drafts-all-{DAY}.tar.gz"


def test_a_dangling_link_counts_as_a_name_in_use(here, monkeypatch):
    monkeypatch.setattr(_archive_name.os.path, "lexists", lambda path: path.name == "b.tar.gz")
    assert _archive_name.free_path(here / "b.tar.gz") == here / "b-2.tar.gz"


def test_the_payload_counts_a_versions_files(draft, here):
    payload = archive.build_dossier_export([NAME], at="1")
    with tarfile.open(here / payload["archive"]) as tar:
        assert payload["count"] == len(tar.getnames())
    assert payload["tokens_lines"] == 0
    assert payload["command"].endswith(f"dossier export {NAME} --at 1 --json")


def test_out_is_written_where_it_says(draft, tmp_path):
    out = tmp_path / "b.tar.gz"
    out.write_bytes(b"earlier")
    assert archive.build_dossier_export([NAME], out=str(out), at="1")["archive"] == str(out)
    assert _read(out).startswith(b"one")
    archive.build_dossier_export([NAME], out=str(out))
    assert _read(out).startswith(b"two")
    assert [p.name for p in tmp_path.glob("*.tar.gz")] == ["b.tar.gz"]


def test_a_version_records_no_author_of_the_live_text(draft, tmp_path):
    folder = dossier_dir(draft) / "authorship"
    before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    archive.export([NAME], tmp_path / "b.tar.gz", at="1")
    assert {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()} == before


def test_at_with_no_snapshots_says_so(isolated_config, tmp_path):
    path = config.DRAFTS_DIR / "new.md"
    path.parent.mkdir(parents=True)
    path.write_text("x", encoding="utf-8")
    with pytest.raises(VersionError, match="new.md has no snapshots yet") as said:
        archive.export(["new"], tmp_path / "b.tar.gz", at="1")
    assert "`dossier snapshot`" in str(said.value) and "--against" not in str(said.value)
    with pytest.raises(VersionError, match="`dossier snapshot`"):
        archive.build_dossier_export(["new"], at="1")
    with pytest.raises(DossierError, match="Nothing to export"):
        archive.export(["nowhere"], tmp_path / "b.tar.gz")
