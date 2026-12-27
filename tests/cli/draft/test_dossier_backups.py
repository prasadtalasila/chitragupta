import io
import json
import os
import shutil
import tarfile

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core import config
from tests.archive_kit import tar_with
from tests.cli._same_dict import assert_same_dict

MADE = 1_700_000_000


@pytest.fixture
def draft(dossier_draft, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    monkeypatch.chdir(config.PROJECT_ROOT)
    return dossier_draft


def _export(*names):
    assert dossier_cli.main(["export", *names, "--out", "drafts-a.tar.gz"]) == 0


def test_without_a_draft_each_backup_is_followed_by_its_drafts(draft, capsys):
    for number in range(11):
        (config.DRAFTS_DIR / f"b{number:02}.md").write_bytes(b"x\n")
    _export()
    capsys.readouterr()
    assert dossier_cli.main(["backups"]) == 0
    first, *names = capsys.readouterr().out.splitlines()
    assert first.startswith("  drafts-a.tar.gz  ")
    assert first.endswith(" KiB  12 drafts")
    assert len(names) == 11
    assert names[-1] == "    ... and 2 more"


def test_with_a_draft_each_backup_is_one_line(draft, capsys):
    name = draft.relative_to(config.DRAFTS_DIR).with_suffix("").as_posix()
    _export(name)
    os.utime("drafts-a.tar.gz", (MADE, MADE))
    capsys.readouterr()
    assert dossier_cli.main(["backups", str(draft)]) == 0
    (line,) = capsys.readouterr().out.splitlines()
    assert "  2023-11-1" in line
    assert line.endswith("  the draft")


def test_a_damaged_backup_shows_its_reason(draft, capsys):
    (config.PROJECT_ROOT / "drafts-a.tar.gz").write_bytes(b"x")
    assert dossier_cli.main(["backups", str(draft)]) == 0
    assert "KiB  It cannot be read: not a gzip file" in capsys.readouterr().out


def test_no_name_reaches_the_terminal_raw(draft, capsys):
    name = "a\u2028  drafts-forged.tar.gz\u202e"
    with tarfile.open("drafts-a.tar.gz", "w:gz") as tar:
        tar.addfile(tarfile.TarInfo(f"drafts/{name}.md"), io.BytesIO())
    shutil.copyfile("drafts-a.tar.gz", "drafts-\udcff.tar.gz")
    assert dossier_cli.main(["backups"]) == 0
    text = capsys.readouterr().out
    text.encode()
    assert r"    a\u2028  drafts-forged.tar.gz\u202e" in text.splitlines()
    assert all(line.isprintable() for line in text.splitlines())
    assert dossier_cli.main(["backups", "--json"]) == 0
    listed = json.loads(capsys.readouterr().out)["backups"]
    assert [name] in [entry["drafts"] for entry in listed]


@pytest.mark.parametrize("name", ["e\x1b[31mvil", "a\nb", "a\x9bb"])
def test_a_restore_refuses_a_control_character_and_prints_it_escaped(draft, capsys, name):
    tar_with("drafts-a.tar.gz", {"drafts/plain.md": b"x", f"drafts/{name}.md": b"x"})
    assert dossier_cli.main(["restore", "drafts-a.tar.gz", "--force"]) == 1
    text = capsys.readouterr().err
    assert "has a control character in its name" in text and "rename the file" in text
    assert all(line.isprintable() for line in text.splitlines()) and name not in text
    assert not (config.DRAFTS_DIR / "plain.md").exists()


def test_a_path_a_restore_names_never_reaches_the_terminal_raw(draft, capsys):
    (config.DRAFTS_DIR / "a\u202eb.md").write_bytes(b"mine\n")
    tar_with("drafts-a.tar.gz", {"drafts/a\u202eb.md": b"theirs\n"})
    assert dossier_cli.main(["restore", "drafts-a.tar.gz"]) == 0
    text = capsys.readouterr().out
    assert r"a\u202eb.md" in text and "\u202e" not in text


def test_no_backup_says_how_to_make_one(draft, capsys):
    name = draft.relative_to(config.DRAFTS_DIR).with_suffix("").as_posix()
    dossier_cli.main(["backups"])
    dossier_cli.main(["backups", str(draft)])
    assert capsys.readouterr().out == (
        "No backup files in the project folder yet; `dossier export` makes one.\n"
        f"No backup files of {name} in the project folder yet; `dossier export` makes one.\n"
    )


def test_an_unknown_draft_is_an_error(draft, capsys):
    assert dossier_cli.main(["backups", str(draft.with_name("missing.md"))]) == 1
    assert capsys.readouterr().err.startswith("[error] No such draft: ")


def test_the_text_and_the_document_hold_the_same(draft, capsys):
    _export()
    capsys.readouterr()
    document = assert_same_dict("draft dossier backups", [str(draft)], capsys)
    assert [entry["holds"] for entry in document["backups"]] == ["the draft"]
