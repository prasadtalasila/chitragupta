import hashlib
import json

import pytest

from chitragupta.core import config
from chitragupta.core._journal import recover
from chitragupta.core._journal_steps import journal_dir, write_draft_file
from chitragupta.core.refusals import Conflict
from tests.journal_named import refused, unfinished


def _temps(folder):
    return sorted(path.name for path in folder.iterdir() if path.name not in ("a.md", "b.md"))


def test_it_writes_text_and_bytes_whole(journal_files):
    write_draft_file("The stamp", journal_files / "a.md", "new a\n")
    write_draft_file("The stamp", journal_files / "b.md", b"new b\r\n")
    assert (journal_files / "a.md").read_text(encoding="utf-8") == "new a\n"
    assert (journal_files / "b.md").read_bytes() == b"new b\r\n"
    assert _temps(journal_files) == ["gone.md"]


def test_it_creates_a_missing_file(journal_files):
    write_draft_file("The stamp", journal_files / "c.md", "c")
    assert (journal_files / "c.md").read_text() == "c"


def test_it_refuses_while_an_unfinished_journal_names_the_file(journal_files):
    unfinished(journal_files / "a.md")
    with pytest.raises(Conflict) as raised:
        write_draft_file("The stamp", journal_files / "a.md", "new a")
    assert str(raised.value) == refused("The stamp")
    assert (journal_files / "a.md").read_bytes() == b"old a"
    assert _temps(journal_files) == ["gone.md"]


def test_a_journal_written_by_the_current_release_still_refuses_and_is_recovered(journal_files):
    target = journal_files / "a.md"
    temp = journal_files / ".a.md.old-1.jtmp"
    temp.write_bytes(b"carried a")
    body = {
        "id": "old-1",
        "what": "The carry",
        "steps": [
            {
                "op": "write",
                "path": "content/drafts/t/a.md",
                "temp": "content/drafts/t/.a.md.old-1.jtmp",
                "sha256": hashlib.sha256(b"carried a").hexdigest(),
                "replaces": hashlib.sha256(b"old a").hexdigest(),
                "done": False,
            }
        ],
        "made": [],
    }
    journal_dir().mkdir()
    (journal_dir() / "old-1.committed.json").write_text(json.dumps(body, indent=1))
    with pytest.raises(Conflict) as raised:
        write_draft_file("The stamp", target, "mine")
    assert str(raised.value) == refused("The stamp", "old-1")
    [(txid, outcome)] = recover()
    assert (txid, outcome.unplaced, outcome.overwritten) == ("old-1", [], [])
    assert target.read_bytes() == b"carried a"
    write_draft_file("The stamp", target, "mine")
    assert target.read_text() == "mine"
    assert config.CONTENT_DIR.is_dir()
