import pytest

from chitragupta.core import config
from chitragupta.core.draft import style_notes
from chitragupta.core.draft.style_notes import StyleNotesError
from tests.conftest import add_item

KEY = "sample_dt_sync_2023"
PAPER = (
    "Clock drift between the physical asset and its twin grows slowly until the "
    "synchronisation loop corrects it with a fresh sensor reading from the plant."
)
NOTE = "Short declarative sentences, mostly active voice, one claim per paragraph."


@pytest.fixture
def paper(ledger_con):
    add_item(KEY, PAPER)
    ledger_con.execute("UPDATE items SET pdf_hash = 'h1' WHERE citekey = ?", (KEY,))
    ledger_con.commit()
    return ledger_con


def test_a_written_note_reads_back_fresh(paper):
    path = style_notes.write(paper, KEY, NOTE)
    assert path == style_notes.note_path(KEY) == config.STYLE_NOTES_DIR / f"{KEY}.md"
    text = path.read_text(encoding="utf-8")
    assert text.startswith(f"# Style notes: {KEY}\n\n- fingerprint: ")
    result = style_notes.read(paper, KEY)
    assert result["citekey"] == KEY
    assert result["note"] == NOTE
    assert result["stale"] is False


def test_a_reparse_makes_it_stale_without_rewriting(paper):
    path = style_notes.write(paper, KEY, NOTE)
    before = path.read_bytes()
    config.PARSED_DIR.joinpath(f"{KEY}.txt").write_text("Different text.", encoding="utf-8")
    assert style_notes.read(paper, KEY)["stale"] is True
    assert path.read_bytes() == before


def test_a_note_for_a_citekey_gone_from_the_ledger_is_stale(paper):
    style_notes.write(paper, KEY, NOTE)
    paper.execute("DELETE FROM items WHERE citekey = ?", (KEY,))
    paper.commit()
    assert style_notes.read(paper, KEY)["stale"] is True


def test_nothing_written_reads_as_none(paper):
    assert style_notes.read(paper, KEY) is None


@pytest.mark.parametrize(
    "text", ["", "# Style notes: x\n\nno fingerprint line\n", "- fingerprint: a\n"]
)
def test_an_unreadable_or_headless_file_reads_as_none(paper, text):
    path = style_notes.note_path(KEY)
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    assert style_notes.read(paper, KEY) is None


def test_a_note_file_that_is_a_directory_reads_as_none(paper):
    style_notes.note_path(KEY).mkdir(parents=True)
    assert style_notes.read(paper, KEY) is None


def test_the_note_is_stripped_and_overwritten(paper):
    style_notes.write(paper, KEY, "  first  \n")
    style_notes.write(paper, KEY, NOTE)
    assert style_notes.read(paper, KEY)["note"] == NOTE


def test_an_empty_note_refuses(paper):
    with pytest.raises(StyleNotesError, match="cannot be empty"):
        style_notes.write(paper, KEY, "  \n")
    assert not style_notes.note_path(KEY).exists()


def test_an_unknown_citekey_refuses(paper):
    with pytest.raises(StyleNotesError, match="not in the ledger"):
        style_notes.write(paper, "sample_dt_factory_2022", NOTE)


def test_an_unparsed_citekey_refuses(paper):
    add_item("sample_dt_overview_2024")
    with pytest.raises(StyleNotesError, match="no parsed text"):
        style_notes.write(paper, "sample_dt_overview_2024", NOTE)


@pytest.mark.parametrize("key", ["../evil", "a/b", ""])
def test_an_unsafe_citekey_refuses(paper, key):
    with pytest.raises(StyleNotesError):
        style_notes.write(paper, key, NOTE)
    with pytest.raises(StyleNotesError):
        style_notes.note_path(key)


def test_a_note_copying_eight_words_refuses_and_writes_nothing(paper):
    note = "The paper says the physical asset and its twin grows slowly, we would not."
    with pytest.raises(
        StyleNotesError, match="the physical asset and its twin grows slowly.\\. Say"
    ):
        style_notes.write(paper, KEY, note)
    assert not style_notes.note_path(KEY).exists()


def test_seven_shared_words_pass(paper):
    style_notes.write(paper, KEY, "Between the physical asset and its twin, drift grows quickly.")
    assert style_notes.note_path(KEY).is_file()


def test_copied_runs_names_each_run_once_merged(paper):
    text = "intro. " + PAPER[:60] + " . unrelated words here now . " + PAPER[-60:]
    runs = style_notes.copied_runs(KEY, text)
    assert runs[0].startswith("clock drift between the physical asset")
    assert len(runs) == 2


def test_copied_runs_of_a_paper_without_text_refuses(ledger_con):
    add_item("sample_dt_overview_2024")
    with pytest.raises(StyleNotesError, match="cannot compare"):
        style_notes.copied_runs("sample_dt_overview_2024", "anything")


def test_a_short_text_has_no_runs(paper):
    assert style_notes.copied_runs(KEY, "too short") == []


def test_show_reports_missing_fresh_and_stale(paper):
    assert style_notes.build_style_notes_show(KEY)["state"] == "missing"
    style_notes.write(paper, KEY, NOTE)
    shown = style_notes.build_style_notes_show(KEY)
    assert (shown["state"], shown["note"]) == ("fresh", NOTE)
    config.PARSED_DIR.joinpath(f"{KEY}.txt").write_text("Other.", encoding="utf-8")
    assert style_notes.build_style_notes_show(KEY)["state"] == "stale"


def test_show_of_an_unsafe_key_refuses():
    with pytest.raises(StyleNotesError):
        style_notes.build_style_notes_show("../x")


def test_write_builder_returns_the_path(paper):
    payload = style_notes.build_style_notes_write(KEY, NOTE)
    assert payload["path"] == str(style_notes.note_path(KEY))


def test_the_writer_is_atomic_and_leaves_no_temp(paper):
    style_notes.write(paper, KEY, NOTE)
    assert [p.name for p in config.STYLE_NOTES_DIR.iterdir()] == [f"{KEY}.md"]
