import dataclasses
import gzip
import sys
import tarfile

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier import DossierError, _archive_checks
from chitragupta.core.draft.dossier._archive import restore
from chitragupta.core.draft.dossier._backups import build_dossier_backups
from tests.archive_kit import headers_only, huge, tar_of

ELSEWHERE = " In a terminal, `draft dossier restore` takes larger backups."
TOO_LARGE = f"It unpacks to more than 2 GB, so the rest was not read.{ELSEWHERE}"
TOO_MANY = "It holds too many files, or too long names, to read safely."
TOO_DEEP = "It cannot be read: its headers are nested too deeply or need too much memory."


@pytest.fixture
def archive(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    config.PROJECT_ROOT.mkdir(parents=True, exist_ok=True)
    return config.PROJECT_ROOT / "drafts-a.tar.gz"


def _limit(monkeypatch, name, **bounds):
    found = getattr(_archive_checks, name)
    monkeypatch.setattr(_archive_checks, name, dataclasses.replace(found, **bounds))


def _problem():
    (entry,) = build_dossier_backups()["backups"]
    assert entry["problem"] is None or entry["drafts"] == []
    return entry["problem"]


def _trailing(archive, count):
    tar_of(archive, "drafts/a.md")
    whole = gzip.decompress(archive.read_bytes())
    archive.write_bytes(gzip.compress(whole + b"\0" * count))
    return len(whole)


def test_a_member_past_the_limit_is_not_read(archive):
    huge(archive)
    assert _problem() == TOO_LARGE


def test_what_follows_the_last_file_counts_too(archive, monkeypatch):
    size = _trailing(archive, 100_000)
    _limit(monkeypatch, "SENT", unpacked=size + 99_999)
    assert _problem() == TOO_LARGE
    _limit(monkeypatch, "SENT", unpacked=size + 100_000)
    assert _problem() is None


@pytest.mark.parametrize("size", ["0", str(3 << 30)])
def test_a_sparse_file_is_refused_since_its_size_is_only_claimed(archive, size):
    info = tarfile.TarInfo("drafts/a.md")
    info.pax_headers = {"GNU.sparse.map": "0,0", "GNU.sparse.size": size}
    tar_of(archive, info)
    assert _problem().startswith("'drafts/a.md' is not a regular file")


def test_a_file_that_claims_less_than_nothing_is_refused(archive):
    info = tarfile.TarInfo("drafts/a.md")
    info.pax_headers = {"size": "-5"}
    tar_of(archive, info)
    assert _problem()


def test_a_damaged_header_does_not_pass_for_the_end(archive):
    tar_of(archive, "drafts/a.md", "drafts/b.md", "drafts/c.md")
    whole = bytearray(gzip.decompress(archive.read_bytes()))
    whole[512] ^= 1
    archive.write_bytes(gzip.compress(whole))
    assert _problem() == "It cannot be read: one of its headers is damaged."
    with pytest.raises(DossierError, match="one of its headers is damaged"):
        restore(archive)


def test_more_files_than_the_list_reads_are_told_where_to_go_and_restored(archive, monkeypatch):
    tar_of(archive, *(f"drafts/a{number}.md" for number in range(100)))
    assert _problem() is None
    _limit(monkeypatch, "SENT", files=99)
    assert _problem() == TOO_MANY + ELSEWHERE
    assert len(restore(archive).new) == 100


def test_more_files_than_restore_reads_are_refused_in_a_true_sentence(archive, monkeypatch):
    tar_of(archive, "drafts/a.md", "drafts/b.md")
    _limit(monkeypatch, "OWN", files=1)
    with pytest.raises(DossierError) as refused:
        restore(archive)
    assert str(refused.value) == f"{TOO_MANY} Nothing was restored."


def test_a_deep_name_the_list_refuses_is_still_restored(archive):
    tar_of(archive, "drafts/" + "x/" * 100 + "a.md")
    assert _problem() == TOO_MANY + ELSEWHERE
    assert len(restore(archive).new) == 1


@pytest.mark.parametrize(
    "name", ["drafts/" + "x/" * 256 + "a.md", "drafts/" + "y" * 200 + "/y" * 2000]
)
def test_a_name_past_what_a_file_system_holds_is_refused_by_restore_too(archive, name):
    tar_of(archive, name)
    with pytest.raises(DossierError) as refused:
        restore(archive)
    assert str(refused.value) == f"{TOO_MANY} Nothing was restored."


TOO_LONG = "Its headers are too long to read safely."


@pytest.mark.parametrize("bound", ["headers", "records"])
def test_headers_have_a_total_of_their_own(archive, monkeypatch, bound):
    files = []
    for number in range(20):
        info = tarfile.TarInfo(f"drafts/{number}.md")
        info.pax_headers = {f"k{key}": "v" for key in range(50)}
        files.append(info)
    tar_of(archive, *files)
    assert _problem() is None
    _limit(monkeypatch, "SENT", **{bound: 900})
    assert _problem() == f"{TOO_LONG}{ELSEWHERE}"
    assert len(restore(archive).new) == 20
    _limit(monkeypatch, "OWN", **{bound: 900})
    with pytest.raises(DossierError) as refused:
        restore(archive)
    assert str(refused.value) == f"{TOO_LONG} Nothing was restored."


def _ordinary(number):
    name = (
        f"dossiers/dt-overview/survey/versions/{number:05d}-labelled-version/dossier/style-fixed.md"
    )
    info = tarfile.TarInfo(name)
    info.mtime = 1_700_000_000.1234567
    return info


@pytest.mark.parametrize("bounds, files", [("SENT", 200_000), ("OWN", 1_000_000)])
def test_as_many_ordinary_files_as_a_bound_names_fit_in_the_others(archive, bounds, files):
    found = getattr(_archive_checks, bounds)
    count = 100
    tar_of(archive, *map(_ordinary, range(count)))
    kept = []
    with _archive_checks._BoundedTar.open(archive, mode="r:gz", bounds=found) as tar:
        for name, _ in _archive_checks.safe_members(tar, found):
            kept.append(sys.getsizeof(name))
        read = tar.fileobj
        assert found.files == files
        assert read.headers / count * files < found.headers
        assert read.records / count * files < found.records
        assert sum(kept) / count * files < found.names


def test_a_backup_of_96_000_files_is_listed_and_restored(archive):
    headers_only(archive, *map(_ordinary, range(95_999)), tarfile.TarInfo("drafts/a.md"))
    assert _problem() is None
    assert len(restore(archive).new) == 96_000


def test_headers_alone_count_towards_the_limit(archive, monkeypatch):
    tar_of(archive, *["drafts/a.md"] * 100)
    _limit(monkeypatch, "SENT", unpacked=20_000)
    assert _problem() == TOO_LARGE


def test_a_file_kept_for_a_restore_drops_what_only_its_header_needed(archive):
    info = tarfile.TarInfo("drafts/a.md")
    info.uname = "u" * 40_000
    info.pax_headers = {"comment": "x" * 10_000}
    tar_of(archive, info)
    with _archive_checks.checked_archive(archive) as (_, (kept,)):
        assert (kept.pax_headers, kept.uname, kept.gname, kept.linkname) == ({}, "", "", "")


def test_one_header_may_not_fill_the_memory(archive):
    info = tarfile.TarInfo("drafts/a.md")
    info.pax_headers = {"comment": "x" * 100_000}
    tar_of(archive, info)
    assert _problem() == TOO_DEEP


def test_a_global_header_that_every_file_would_copy_is_refused(archive):
    tar_of(archive, "drafts/a.md", header={f"k{number}": "x" for number in range(1000)})
    assert _problem() == TOO_DEEP


GLOBAL = "It cannot be read: its global header sets a file's own name or size."


@pytest.mark.parametrize("key", ["path", "linkpath", "size", "GNU.sparse.name"])
def test_a_global_header_may_not_say_what_each_file_says(archive, key):
    tar_of(archive, "drafts/a.md", header={key: "1"})
    assert _problem() == GLOBAL


def _repeated(archive, count=3000):
    # A few KB that would name 3,000 files by 60,000 characters each.
    tar_of(archive, *["drafts/a.md"] * count, header={"path": "drafts/" + "a" * 60_000})
    assert archive.stat().st_size < 50_000


def _counting(monkeypatch):
    seen, checks = [], _archive_checks.safe_members

    def counted(archive, bounds):
        for found in checks(archive, bounds):
            seen.append(found)
            yield found

    monkeypatch.setattr(_archive_checks, "safe_members", counted)
    return seen


def test_a_small_file_that_gives_every_file_one_long_name_stops_at_the_first(archive, monkeypatch):
    seen = _counting(monkeypatch)
    _repeated(archive)
    assert _problem() == GLOBAL
    with pytest.raises(DossierError, match="its global header sets"):
        restore(archive)
    assert seen == []


def test_names_that_add_up_stop_before_the_next_is_kept(archive, monkeypatch):
    names = [f"drafts/{number:03d}.md" for number in range(100)]
    tar_of(archive, *names)
    _limit(monkeypatch, "SENT", names=sys.getsizeof(names[0]) * 10)
    _limit(monkeypatch, "OWN", names=sys.getsizeof(names[0]) * 10)
    seen = _counting(monkeypatch)
    assert _problem() == TOO_MANY + ELSEWHERE
    assert len(seen) == 10
    with pytest.raises(DossierError, match="^It holds too many files"):
        restore(archive)


def test_restore_reads_no_more_headers_than_the_list_does(archive):
    info = tarfile.TarInfo("drafts/a.md")
    info.pax_headers = {"comment": "x" * 100_000}
    tar_of(archive, info)
    with pytest.raises(DossierError, match="need too much memory"):
        restore(archive)


def test_restore_takes_a_backup_past_the_lists_limit(archive, monkeypatch):
    size = _trailing(archive, 100_000)
    _limit(monkeypatch, "SENT", unpacked=size)
    assert _problem() == TOO_LARGE
    assert restore(archive, force=True).performed


@pytest.mark.parametrize(
    "name",
    [
        "drafts/" + "x" * 300 + ".md",
        "drafts/" + "x" * 256 + "/a.md",
    ],
)
def test_a_name_too_long_for_any_disk_is_refused(archive, name):
    tar_of(archive, "drafts/a.md", name)
    told = f"{name[:60]!r}... is too long a name for a file. Refusing the whole archive."
    assert _problem() == told
    with pytest.raises(DossierError) as refused:
        restore(archive)
    assert str(refused.value) == told


def _folder(name):
    info = tarfile.TarInfo(name)
    info.type = tarfile.DIRTYPE
    return info


@pytest.mark.parametrize(
    "members, name",
    [
        (["drafts/z", "drafts/z/b.md"], "drafts/z"),
        (["drafts/z/b.md", "drafts/z-a.md", "drafts/z"], "drafts/z"),
        (["drafts/z", "drafts/z/y/x/b.md"], "drafts/z"),
        (["drafts/z.md", _folder("drafts/z.md")], "drafts/z.md"),
        ([_folder("drafts/z.md/"), "drafts/z.md"], "drafts/z.md"),
        (["dossiers"], "dossiers"),
        (["drafts/Z", "drafts/z/b.md"], "drafts/Z"),
        (["drafts/\u00c4", "drafts/\u00e4/y/b.md"], "drafts/\u00c4"),
    ],
)
def test_a_name_that_is_a_file_and_a_folder_is_refused(archive, members, name):
    tar_of(archive, "drafts/a.md", *members)
    told = f"{name!r} is a file and a folder in the archive. Refusing the whole archive."
    assert _problem() == told
    with pytest.raises(DossierError) as refused:
        restore(archive)
    assert str(refused.value) == told


def test_names_that_only_begin_alike_are_taken(archive):
    tar_of(
        archive, "drafts/z.md", "drafts/z", "drafts/z-a/b.md", _folder("drafts/y"), "drafts/y/c.md"
    )
    assert _problem() is None


def test_files_and_folders_that_differ_only_in_case_are_taken(archive):
    tar_of(archive, "drafts/A.md", "drafts/a.md", _folder("drafts/B"), "drafts/b/c.md")
    assert _problem() is None
