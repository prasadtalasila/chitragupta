import os
import sys
import tarfile
from datetime import datetime

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError, _versions
from chitragupta.core.draft.dossier import archive
from chitragupta.core.draft.dossier.archive import backups
from chitragupta.core.draft.dossier.archive.name import free_archive_name
from chitragupta.core.draft.dossier.archive.backups import build_dossier_backups
from chitragupta.core.refusals import NotFound
from tests.archive_kit import cut, nested, tar_of, wrong_sum


@pytest.fixture
def draft(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    return _draft("topic/survey")


def _draft(name, suffix=".md"):
    path = config.DRAFTS_DIR / f"{name}{suffix}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"one\n")
    dossier.init(path, "survey")
    return path


def _export(*names, at=None):
    out = free_archive_name(list(names), at, config.PROJECT_ROOT)
    return archive.export(list(names), out, at=at)[0]


def _tar(name, *members, header=None):
    return tar_of(config.PROJECT_ROOT / name, *members, header=header)


def _holds(draft=None):
    return [entry["holds"] for entry in build_dossier_backups(draft and str(draft))["backups"]]


def test_a_project_with_no_backup_lists_none(draft):
    payload = build_dossier_backups(str(draft))
    assert (payload["name"], payload["backups"]) == ("topic/survey", [])
    assert build_dossier_backups()["name"] is None


def test_an_entry_has_the_files_facts(draft):
    out = _export("topic/survey")
    os.utime(out, (1_700_000_000, 1_700_000_000))
    (entry,) = build_dossier_backups(str(draft))["backups"]
    assert entry == {
        "archive": out.name,
        "size": out.stat().st_size,
        "made_at": datetime.fromtimestamp(1_700_000_000).isoformat(),
        "drafts": ["topic/survey"],
        "version": None,
        "holds": "the draft",
        "problem": None,
    }


def test_a_backup_with_versions_says_so(draft):
    _versions.take(draft, trigger=snapshots.MANUAL, label="first", with_dossier=True)
    _export("topic/survey")
    assert _holds(draft) == ["the draft and all its versions"]
    assert _holds() == ["1 draft"]


@pytest.mark.parametrize("asked", [True, False])
def test_a_versions_backup_names_the_version(draft, asked):
    _versions.take(draft, trigger=snapshots.MANUAL, label="first", with_dossier=True)
    _export("topic/survey", at="first")
    (entry,) = build_dossier_backups(str(draft) if asked else None)["backups"]
    assert (entry["version"], entry["holds"]) == ("001", "version 001 only")


@pytest.mark.parametrize(
    "others, with_it, without",
    [(1, "this draft and 1 other", "2 drafts"), (3, "this draft and 3 others", "4 drafts")],
)
def test_a_backup_of_several_drafts_counts_the_others(draft, others, with_it, without):
    _versions.take(draft, trigger=snapshots.MANUAL, label="first", with_dossier=True)
    for number in range(others):
        _draft(f"other-{number}")
    _export()
    assert _holds(draft) == [with_it]
    assert _holds() == [without]


def test_a_draft_in_two_formats_counts_once(draft):
    draft.with_suffix(".tex").write_bytes(b"one\n")
    _export("topic/survey")
    (entry,) = build_dossier_backups(str(draft))["backups"]
    assert (entry["drafts"], entry["holds"]) == (["topic/survey"], "the draft")


def test_folders_figures_and_reports_are_no_drafts(draft):
    folder = tarfile.TarInfo("drafts/topic.md")
    folder.type = tarfile.DIRTYPE
    _tar(
        "drafts-a.tar.gz",
        folder,
        "drafts/topic/survey.md",
        "drafts/topic/figures/loop.tex",
        "drafts/topic/figures/loop.txt",
        "review/topic/survey.agenda.md",
        "tokens.jsonl",
    )
    assert build_dossier_backups()["backups"][0]["drafts"] == ["topic/survey"]


@pytest.mark.parametrize(
    "member",
    [
        "dossiers/topic/survey/versions/notes.md",
        "dossiers/topic/survey/versions/001-first/survey.md",
        "dossiers/topic/survey/versions/old/snapshot.json",
        "dossiers/topic/other/versions/001-first/snapshot.json",
    ],
)
def test_versions_are_claimed_only_where_the_draft_has_a_version_folder(draft, member):
    _tar("drafts-a.tar.gz", "drafts/topic/survey.md", member)
    assert _holds(draft) == ["the draft"]


def test_a_backup_of_a_dossier_alone_says_so(draft):
    _tar("drafts-a.tar.gz", "dossiers/topic/survey/scope.md")
    assert _holds() == _holds(draft) == ["no drafts, files of 1 dossier"]
    _tar(
        "drafts-a.tar.gz",
        "dossiers/topic/survey/versions/001/survey.md",
        "review/topic/survey.agenda.md",
        "drafts/topic/figures/loop.tex",
        "drafts/elsewhere/figures/loop.tex",
    )
    said = "no drafts, files of 1 dossier, 3 other files"
    assert _holds() == _holds(draft) == [said]
    _tar("drafts-a.tar.gz", "dossiers/topic/survey/scope.md", "drafts/topic/other.md")
    assert _holds(draft) == ["this draft's dossier and 1 draft"]
    _tar("drafts-a.tar.gz", "rendered/topic/survey.pdf")
    assert (_holds(), _holds(draft)) == (["no drafts"], [])


@pytest.mark.parametrize(
    "names",
    [("review/topic/survey.agenda.md",), ("review/topic/survey.accepted.json",)]
    + [("drafts/topic/figures/loop.tex", "drafts/topic/figures/loop.png")],
)
def test_a_backup_of_other_files_alone_is_listed_with_the_draft_they_are_of(draft, names):
    _tar("drafts-a.tar.gz", *names)
    other = _draft("elsewhere/survey")
    said = f"no drafts, {len(names)} other file{'s' if len(names) > 1 else ''}"
    assert (_holds(), _holds(draft), _holds(other)) == ([said], [said], [])


@pytest.mark.parametrize("value", ["1", "0001", "000", "first", "001\n", "٠٠١", ""])
def test_a_version_header_of_another_shape_is_no_header(draft, value):
    _tar("drafts-a.tar.gz", "drafts/topic/survey.md", header={"CHITRAGUPTA.version": value})
    (entry,) = build_dossier_backups(str(draft))["backups"]
    assert (entry["version"], entry["holds"]) == (None, "the draft")


def test_a_thousandth_version_is_named(draft):
    _tar("drafts-a.tar.gz", "drafts/topic/survey.md", header={"CHITRAGUPTA.version": "1000"})
    assert _holds(draft) == ["version 1000 only"]


@pytest.mark.parametrize(
    "extra, holds",
    [
        ("drafts/other.md", "this draft and 1 other"),
        (
            "dossiers/topic/survey/versions/002/snapshot.json",
            "the draft and all its versions",
        ),
    ],
)
def test_a_version_header_the_names_deny_is_no_header(draft, extra, holds):
    header = {"CHITRAGUPTA.version": "001"}
    _tar("drafts-a.tar.gz", "drafts/topic/survey.md", extra, header=header)
    (entry,) = build_dossier_backups(str(draft))["backups"]
    assert (entry["version"], entry["holds"]) == (None, holds)


def test_with_a_draft_only_the_backups_that_hold_it_are_listed_newest_first(draft):
    other = _draft("other")
    old, new = _export("topic/survey"), _export("topic/survey")
    _export("other")
    os.utime(old, (1_700_000_000, 1_700_000_000))
    payload = build_dossier_backups(str(draft))
    assert [entry["archive"] for entry in payload["backups"]] == [new.name, old.name]
    assert len(build_dossier_backups(str(other))["backups"]) == 1
    assert len(build_dossier_backups()["backups"]) == 3


def _bad_name(path):
    _tar(path.name, "drafts/a\udcff.md")


@pytest.mark.parametrize(
    "damage, why",
    [
        (lambda path: path.write_bytes(b"not a tar"), "not a gzip file"),
        (lambda path: path.write_bytes(b""), "empty file"),
        (cut, "ended before"),
        (wrong_sum, "CRC check failed"),
        (_bad_name, "can't encode"),
    ],
)
@pytest.mark.parametrize("asked", [True, False])
def test_a_damaged_file_is_listed_with_its_reason(draft, damage, why, asked):
    out = _export("topic/survey")
    damage(out)
    (entry,) = build_dossier_backups(str(draft) if asked else None)["backups"]
    assert entry["problem"].startswith("It cannot be read: ")
    assert why in entry["problem"]
    assert (entry["drafts"], entry["version"], entry["holds"]) == ([], None, "")


@pytest.mark.skipif(
    sys.platform == "win32" or os.geteuid() == 0, reason="needs a mode that denies reading"
)
def test_a_file_that_may_not_be_read_names_no_path(draft):
    _export("topic/survey").chmod(0)
    (entry,) = build_dossier_backups(str(draft))["backups"]
    assert entry["problem"] == "It cannot be read: Permission denied"


@pytest.mark.parametrize("asked", [True, False])
def test_an_unsafe_archive_is_listed_with_its_reason(draft, asked):
    _tar("drafts-a.tar.gz", "drafts/topic/survey.md", "drafts/../../evil.md")
    (entry,) = build_dossier_backups(str(draft) if asked else None)["backups"]
    assert entry["problem"] == (
        "'drafts/../../evil.md' escapes the extraction directory. Refusing the whole archive."
    )
    assert (entry["drafts"], entry["holds"]) == ([], "")


def test_a_folder_in_the_project_folder_is_not_a_backup(draft):
    (config.PROJECT_ROOT / "drafts-a.tar.gz").mkdir()
    assert build_dossier_backups()["backups"] == []


def test_a_link_in_the_project_folder_is_not_followed(draft, tmp_path_factory):
    elsewhere = tmp_path_factory.mktemp("elsewhere") / "drafts-b.tar.gz"
    _export("topic/survey").rename(elsewhere)
    try:
        (config.PROJECT_ROOT / "drafts-b.tar.gz").symlink_to(elsewhere)
    except OSError:
        pytest.skip("symlinks not supported here")
    assert build_dossier_backups()["backups"] == []


def _held(draft):
    return [entry["archive"] for entry in build_dossier_backups(str(draft))["backups"]]


def test_a_backup_gone_before_its_facts_are_read_is_left_out(draft, monkeypatch):
    good, gone = _export("topic/survey"), _export("topic/survey")
    named = backups.names_a_backup

    def removing(name):
        gone.unlink(missing_ok=True)
        return named(name)

    monkeypatch.setattr(backups, "names_a_backup", removing)
    assert _held(draft) == [good.name]


def test_a_backup_gone_while_another_is_read_is_left_out(draft, monkeypatch):
    gone, good = _export("topic/survey"), _export("topic/survey")
    os.utime(gone, (1, 1))
    names = backups.file_names

    def removing(path):
        gone.unlink()
        return names(path)

    monkeypatch.setattr(backups, "file_names", removing)
    assert _held(draft) == [good.name]


def test_an_archive_of_endless_headers_is_listed_with_its_reason(draft):
    good, bad = _export("topic/survey"), config.PROJECT_ROOT / "drafts-nested.tar.gz"
    nested(bad)
    os.utime(bad, (1, 1))
    first, second = build_dossier_backups(str(draft))["backups"]
    assert (first["archive"], first["problem"]) == (good.name, None)
    assert (second["archive"], second["drafts"]) == (bad.name, [])
    assert second["problem"] == (
        "It cannot be read: its headers are nested too deeply or need too much memory."
    )


def test_a_file_name_that_is_no_text_is_listed_escaped_with_its_reason(draft):
    good, bad = _export("topic/survey"), config.PROJECT_ROOT / "drafts-\udcff.tar.gz"
    bad.write_bytes(good.read_bytes())
    os.utime(bad, (1, 1))
    first, second = build_dossier_backups(str(draft))["backups"]
    assert (first["archive"], first["problem"]) == (good.name, None)
    shown = r"\xed\xb3\xbf" if sys.platform == "win32" else r"\xff"
    assert second["archive"] == f"drafts-{shown}.tar.gz"
    assert (second["drafts"], second["holds"]) == ([], "")
    assert second["problem"] == "Its file name is not valid UTF-8 text. Rename the file to use it."


def test_only_a_backups_name_in_the_root_itself_is_listed(draft):
    out = _export("topic/survey")
    out.rename(config.PROJECT_ROOT / "copy.tar.gz")
    _export("topic/survey").rename(config.CONTENT_DIR / "drafts-a.tar.gz")
    assert build_dossier_backups()["backups"] == []


def test_nothing_is_written(draft):
    _export("topic/survey")
    before = sorted(config.PROJECT_ROOT.rglob("*"))
    build_dossier_backups(str(draft))
    assert sorted(config.PROJECT_ROOT.rglob("*")) == before


def test_an_unknown_draft_is_refused(draft):
    with pytest.raises(NotFound, match="^No such draft: "):
        build_dossier_backups(str(config.DRAFTS_DIR / "missing.md"))


def test_a_file_outside_the_drafts_is_refused(draft):
    outside = config.PROJECT_ROOT / "notes.md"
    outside.write_bytes(b"x")
    with pytest.raises(DossierError, match="is not under"):
        build_dossier_backups(str(outside))
