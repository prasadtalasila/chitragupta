import errno
import sqlite3

import pytest

from chitragupta.core import _atomic_write, config, init, results
from chitragupta.core.config_load import ConfigValueError, load
from chitragupta.core.corpus import ledger, ledger_refusals, seed_topics
from chitragupta.core import acronyms
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.citation_gate import build_gate
from chitragupta.core.draft.dossier._discover import build_dossier_discover
from chitragupta.core.failures import explained
from chitragupta.core.refusals import EnvironmentRefused

BINARY = b"\xff\xfe\x00"


@pytest.mark.parametrize(
    ("code", "told"),
    [
        (errno.EACCES, "Permission denied: /p/f"),
        (errno.EPERM, "Permission denied: /p/f"),
        (errno.EROFS, "/p/f is on a read-only file system"),
        (errno.ENOSPC, "The disk is full: /p/f"),
        (errno.EISDIR, "/p/f is a folder"),
        (errno.ENOTDIR, "/p/f cannot be used: a folder is needed"),
        (errno.EEXIST, "/p/f cannot be created"),
    ],
)
def test_a_file_problem_names_the_file_and_the_fix(code, told):
    message = str(explained(OSError(code, "whatever", "/p/f")))
    assert message.startswith(told)
    assert message.endswith("then run this again.")


@pytest.mark.parametrize(
    "exc",
    [
        OSError("no code"),
        OSError(errno.EACCES, "no file"),
        FileNotFoundError(errno.ENOENT, "missing", "/p/f"),
        KeyError("k"),
    ],
)
def test_what_is_not_recognised_is_not_explained(exc):
    assert explained(exc) is None


def test_a_temporary_copy_is_told_as_the_file_it_stands_for(tmp_path):
    temp = _atomic_write.temp_sibling(tmp_path / "survey.md")
    message = str(explained(PermissionError(errno.EACCES, "denied", str(temp))))
    assert message.startswith(f"Permission denied: {tmp_path / 'survey.md'}.")


def test_a_file_that_is_not_text_is_named_with_the_byte(tmp_path):
    path = tmp_path / "survey.md"
    path.write_bytes(b"ab" + BINARY)
    with pytest.raises(UnicodeDecodeError) as raised:
        path.read_text(encoding="utf-8")
    message = str(explained(raised.value))
    assert message.startswith(f"{path} is not UTF-8 text (byte 0xff at position 2).")


def test_a_decode_error_with_no_file_on_the_stack_still_says_what_is_wrong():
    with pytest.raises(UnicodeDecodeError) as raised:
        BINARY.decode("utf-8")
    assert str(explained(raised.value)).startswith("A file this command reads is not UTF-8")


def test_a_builder_refuses_with_its_envelope(isolated_config):
    draft = isolated_config.DRAFTS_DIR / "t" / "survey.md"
    draft.parent.mkdir(parents=True)
    draft.write_bytes(BINARY)
    with pytest.raises(EnvironmentRefused, match="survey.md is not UTF-8 text") as raised:
        build_gate([str(draft)])
    document = results.refusal_document(raised.value)
    assert (document["verb"], document["refusal"]["exit_code"]) == ("draft gate", 3)


def test_the_gate_raises_what_nothing_explains(isolated_config, monkeypatch):
    draft = isolated_config.DRAFTS_DIR / "survey.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text("Text.\n", encoding="utf-8")

    def broken(*_args):
        raise OSError("a bug")

    monkeypatch.setattr(citation_gate, "_check", broken)
    with pytest.raises(OSError, match="a bug"):
        build_gate([str(draft)])


@pytest.mark.parametrize(
    ("data", "told"), [(b"[[[", "is not valid TOML: "), (BINARY, "is not UTF-8 text")]
)
def test_a_config_that_cannot_be_read_names_the_file(data, told, tmp_path):
    path = tmp_path / "config.toml"
    path.write_bytes(data)
    with pytest.raises(ConfigValueError, match=told) as raised:
        load(path)
    assert str(path) in str(raised.value)


def test_a_binary_acronym_file_is_skipped_and_a_binary_seed_file_refused(tmp_path):
    path = tmp_path / "words.toml"
    path.write_bytes(BINARY)
    assert acronyms._load(path) == {}
    with pytest.raises(seed_topics.SeedTopicsError, match="could not be parsed"):
        seed_topics.load(path)


def test_discover_with_no_dossiers_carries_every_key(isolated_config):
    payload = build_dossier_discover()
    assert (payload["truncated"], payload["total"], payload["rows"]) == (False, 0, [])


def test_init_where_no_folder_can_be_made_is_refused(tmp_path, monkeypatch):
    def nowhere(*_args, **_kwargs):
        raise FileNotFoundError(errno.ENOENT, "No such file or directory", "/proc/nope")

    monkeypatch.setattr(init, "scaffold", nowhere)
    with pytest.raises(init.ScaffoldTargetUnsafe, match="cannot be created there"):
        init.build_init(tmp_path)


def test_init_on_a_file_does_not_advise_moving_it(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("", encoding="utf-8")
    with pytest.raises(init.ScaffoldTargetUnsafe, match="is a file, not a directory"):
        init.build_init(path)


def test_a_ledger_that_is_not_a_database_is_refused_to_the_writer(isolated_config):
    config.LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.LEDGER_PATH.write_text("not a database" * 100, encoding="utf-8")
    with pytest.raises(ledger_refusals.LedgerUnusable, match="Move it aside"):
        with ledger.connection():
            pass


def test_a_ledger_that_is_a_folder_is_refused_to_the_writer(isolated_config):
    config.LEDGER_PATH.mkdir(parents=True)
    with pytest.raises(ledger_refusals.LedgerUnusable, match="could not open the file"):
        with ledger.connection():
            pass


@pytest.mark.parametrize(
    ("name", "told"),
    [
        ("SQLITE_BUSY", "another process is writing"),
        ("SQLITE_READONLY", "is read-only"),
        ("SQLITE_FULL", "the disk is full"),
    ],
)
def test_the_writers_refusal_names_the_cause(name, told, tmp_path):
    error = sqlite3.OperationalError("planted")
    error.sqlite_errorname = name
    assert told in str(ledger_refusals.unusable(tmp_path / "ledger.sqlite", error))


def test_a_wrong_statement_is_a_bug_and_not_the_ledgers_fault(isolated_config):
    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        with ledger.connection() as con:
            con.execute("SELECT * FROM nowhere")
