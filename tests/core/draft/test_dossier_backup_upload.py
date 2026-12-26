import errno
import os
import time

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier import DossierError, _archive_name, _archive_tokens
from chitragupta.core.draft.dossier._archive import restore
from chitragupta.core.draft.dossier._archive_name import keep_upload, sweep_uploads, upload_holder
from chitragupta.core.draft.dossier._backups import check_upload
from tests.archive_kit import cut, huge, tar_of, tar_with

SURVEY = "content/drafts/dt-overview/survey.md"


@pytest.fixture
def root(isolated_config, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def sent(root):
    return root / ".sent.tmp"


@pytest.mark.parametrize(
    "name, kept",
    [
        ("drafts-x.tar.gz", "drafts-x.tar.gz"),
        ("drafts-Topic_a.b-v001-2026-12-26.tar.gz", "drafts-Topic_a.b-v001-2026-12-26.tar.gz"),
        ("My backup.tar.gz", "drafts-my-backup.tar.gz"),
        ("drafts-x (1).tar.gz", "drafts-x-1.tar.gz"),
        ("copy.TGZ", "drafts-copy.tar.gz"),
        ("copy.gz", "drafts-copy.tar.gz"),
        ("Übersicht.tar.gz", "drafts-ubersicht.tar.gz"),
        ("概要.tar.gz", "drafts-backup.tar.gz"),
        ("..", "drafts-backup.tar.gz"),
        ("../../etc/passwd", "drafts-etc-passwd.tar.gz"),
        ("drafts-../../x.tar.gz", "drafts-x.tar.gz"),
        ("..\\..\\x\0y.tar.gz", "drafts-x-y.tar.gz"),
        ("drafts-x.tar.gz\n", "drafts-x.tar.gz"),
        ("drafts-.tar.gz", "drafts-drafts.tar.gz"),
        ("x" * 500, f"drafts-{'x' * 100}.tar.gz"),
    ],
)
def test_the_name_sent_only_names_a_file_in_the_project_folder(sent, name, kept):
    sent.write_bytes(b"sent")
    assert keep_upload(str(sent), name) == kept
    assert [path.name for path in config.PROJECT_ROOT.iterdir()] == [kept]
    assert (config.PROJECT_ROOT / kept).read_bytes() == b"sent"


def test_a_name_taken_between_the_look_and_the_create_is_not_replaced(sent, monkeypatch):
    taken = config.PROJECT_ROOT / "drafts-x.tar.gz"
    taken.write_bytes(b"mine")
    sent.write_bytes(b"sent")
    free, looks = _archive_name.free_path, []

    def late(path):
        looks.append(path)
        return path if len(looks) == 1 else free(path)

    monkeypatch.setattr(_archive_name, "free_path", late)
    assert keep_upload(str(sent), taken.name) == "drafts-x-2.tar.gz"
    assert taken.read_bytes() == b"mine"


def test_a_file_that_cannot_be_moved_leaves_no_name_taken(sent, monkeypatch):
    sent.write_bytes(b"sent")

    def full(*args):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "replace", full)
    with pytest.raises(OSError, match="No space left"):
        keep_upload(str(sent), "drafts-x.tar.gz")
    assert list(config.PROJECT_ROOT.iterdir()) == [sent]


def _refused(sent, draft=None):
    with pytest.raises(DossierError) as refused:
        check_upload(str(sent), draft)
    return str(refused.value)


def test_a_backup_of_the_draft_is_taken(sent):
    tar_of(sent, "drafts/dt-overview/survey.tex", "drafts/other/ch.md")
    check_upload(str(sent), SURVEY)
    check_upload(str(sent), None)


def test_a_backup_that_lacks_the_draft_names_those_it_holds(sent):
    tar_of(sent, "drafts/other/ch.md")
    assert _refused(sent, SURVEY) == (
        "This backup does not hold dt-overview/survey. It holds: other/ch."
    )


def test_a_long_list_of_drafts_is_cut(sent):
    tar_of(sent, *(f"drafts/d{number:02d}.md" for number in range(25)))
    assert _refused(sent, SURVEY).endswith("d18, d19 and 5 more.")


@pytest.mark.parametrize("draft", [None, SURVEY])
def test_a_backup_with_no_draft_is_refused(sent, draft):
    tar_of(sent, "dossiers/dt-overview/survey/scope.md")
    assert _refused(sent, draft) == "This backup holds no drafts."


def test_a_backup_that_cannot_be_read_says_why(sent):
    cut(tar_of(sent, "drafts/a.md"))
    assert _refused(sent).startswith("This file cannot be read as a backup: Compressed file ended")


def test_a_backup_that_unpacks_past_the_limit_is_refused(sent):
    huge(sent)
    assert _refused(sent) == (
        "It unpacks to more than 2 GB, so the rest was not read. In a terminal, "
        "`draft dossier restore` takes larger backups."
    )


BAD = "tokens.jsonl line 2 in the archive is not a token record. Refusing the whole archive."


def _with_log(sent, data):
    return tar_with(sent, {"drafts/a.md": b"x", "tokens.jsonl": data})


def test_a_bad_token_line_is_refused_in_restores_words(sent):
    _with_log(sent, b'{"draft":"a.md"}\nnot json\n')
    assert _refused(sent) == BAD
    with pytest.raises(DossierError) as refused:
        restore(sent)
    assert str(refused.value) == BAD


def test_a_backup_with_good_token_lines_is_taken(sent):
    _with_log(sent, b'{"draft":"a.md"}\n')
    check_upload(str(sent), None)


@pytest.mark.parametrize("name, most", [("LOG_LIMIT", 40), ("LOG_LINES", 2), ("LOG_LINE", 15)])
def test_a_token_log_past_a_limit_is_not_parsed(sent, monkeypatch, name, most):
    _with_log(sent, b'{"draft":"a.md"}\n' * 3)
    check_upload(str(sent), None)
    monkeypatch.setattr(_archive_tokens, name, most)
    monkeypatch.setattr(_archive_tokens, "_parsed", lambda raw: pytest.fail("parsed"))
    assert _refused(sent) == (
        "tokens.jsonl in the archive is larger than a token log gets: 16 MB, 250,000 lines, or "
        "64 KB in one line. In a terminal, `draft dossier restore` takes a larger one."
    )


DAY = 86_400
OLD = f".upload-{'0' * 32}.tmp"


def _aged(path, seconds):
    path.write_bytes(b"part")
    when = time.time() - seconds
    os.utime(path, (when, when))
    return path


def test_only_an_old_upload_that_was_never_finished_is_swept(root):
    _aged(root / OLD, DAY + 60)
    others = [
        _aged(root / f".upload-{'1' * 32}.tmp", DAY - 60),
        _aged(root / ".upload-notes.tmp", 2 * DAY),
        _aged(root / f"x{OLD}", 2 * DAY),
        _aged(root / "drafts-a.tar.gz", 2 * DAY),
    ]
    folder = root / f".upload-{'2' * 32}.tmp"
    folder.mkdir()
    os.utime(folder, (1, 1))
    sweep_uploads()
    assert sorted(root.iterdir()) == sorted([*others, folder])


def test_the_sweep_follows_no_link(root, tmp_path_factory):
    kept = _aged(tmp_path_factory.mktemp("elsewhere") / "mine", 2 * DAY)
    link = root / OLD
    try:
        link.symlink_to(kept)
        os.utime(link, (1, 1), follow_symlinks=False)
    except (OSError, NotImplementedError):
        pytest.skip("links not supported here")
    sweep_uploads()
    assert link.is_symlink() and kept.exists()


def test_a_new_holder_is_one_the_sweep_knows(root):
    _aged(upload_holder(), 2 * DAY)
    sweep_uploads()
    assert list(root.iterdir()) == []
