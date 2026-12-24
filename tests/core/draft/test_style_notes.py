import os

import pytest

from chitragupta.core import config, events, results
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


OTHER = "sample_dt_factory_2022"
OLD_READ = (
    "[note] content/style-notes/ is read, but its place is now content/style/citekeys/. "
    "Move its files there."
)
OLD_NOT_READ = (
    "[note] content/style-notes/ still holds a note that is not read: content/style/citekeys/ "
    "has a newer one. Delete the old one."
)


class TestTheMove:
    @pytest.fixture(autouse=True)
    def named_from_the_project(self, isolated_config, monkeypatch):
        monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)

    @pytest.fixture
    def notes(self):
        seen = []
        with events.sink(lambda event: seen.append(event["text"])):
            yield seen

    @pytest.fixture
    def papers(self, paper):
        add_item(OTHER, "A second paper about something else entirely.")
        paper.execute("UPDATE items SET pdf_hash = 'h2' WHERE citekey = ?", (OTHER,))
        paper.commit()
        return paper

    @pytest.fixture
    def in_old(self, papers):
        def place(citekey, note=NOTE):
            old = config.CONTENT_DIR / "style-notes" / f"{citekey}.md"
            old.parent.mkdir(exist_ok=True)
            return style_notes.write(papers, citekey, note).rename(old)

        return place

    def test_notes_in_the_old_folder_are_shown_with_one_note_over_two_papers(
        self, papers, in_old, notes
    ):
        in_old(KEY)
        in_old(OTHER, "Hedged claims.")
        config.PARSED_DIR.joinpath(f"{OTHER}.txt").write_text("Changed.", encoding="utf-8")
        first, second = (style_notes.read(papers, key) for key in (KEY, OTHER))
        assert (first["note"], first["stale"]) == (NOTE, False)
        assert (second["note"], second["stale"]) == ("Hedged claims.", True)
        assert notes == [OLD_READ]

    def test_show_says_fresh_and_carries_the_note(self, in_old):
        in_old(KEY)
        shown = style_notes.build_style_notes_show(KEY)
        assert (shown["state"], shown["note"], shown["notes"]) == ("fresh", NOTE, [OLD_READ])

    def test_a_paper_with_no_note_sends_none_though_another_is_in_the_old_folder(self, in_old):
        in_old(OTHER)
        shown = style_notes.build_style_notes_show(KEY)
        assert (shown["state"], shown["notes"]) == ("missing", [])

    def test_a_write_goes_to_the_new_folder_and_removes_only_that_papers_old_note(
        self, papers, in_old, notes
    ):
        mine, other = in_old(KEY), in_old(OTHER)
        path = style_notes.write(papers, KEY, "Rewritten.")
        assert path == config.CONTENT_DIR / "style" / "citekeys" / f"{KEY}.md"
        assert style_notes.read(papers, KEY)["note"] == "Rewritten."
        assert (mine.exists(), other.is_file()) == (False, True)
        assert notes == []

    @pytest.mark.parametrize("note", ["", PAPER])
    def test_a_refused_write_removes_nothing(self, papers, in_old, note):
        old = in_old(KEY)
        with pytest.raises(StyleNotesError):
            style_notes.write(papers, KEY, note)
        assert old.is_file()
        assert not style_notes.note_path(KEY).exists()

    def test_a_write_that_fails_keeps_the_old_note(self, papers, in_old, monkeypatch):
        old = in_old(KEY)

        def full(path, _text):
            raise OSError(28, "No space left on device", str(path))

        monkeypatch.setattr(style_notes, "write_atomically", full)
        with pytest.raises(OSError, match="No space"):
            style_notes.write(papers, KEY, "Rewritten.")
        assert old.is_file()

    def test_with_a_note_in_both_folders_the_new_one_is_read(self, papers, in_old, notes):
        old = in_old(KEY, "The old one.")
        style_notes.note_path(KEY).write_bytes(old.read_bytes().replace(b"old", b"new"))
        assert style_notes.read(papers, KEY)["note"] == "The new one."
        assert old.is_file()
        assert notes == [OLD_NOT_READ]

    def test_two_papers_with_a_note_in_both_folders_send_one_note(self, papers, in_old, notes):
        for key in (KEY, OTHER):
            style_notes.note_path(key).write_bytes(in_old(key).read_bytes())
            assert style_notes.read(papers, key)["note"] == NOTE
        assert notes == [OLD_NOT_READ]

    def test_a_note_moved_while_it_is_read_is_found_in_its_new_place(
        self, papers, in_old, monkeypatch
    ):
        in_old(KEY)

        def moved_meanwhile(_key):
            style_notes.write(papers, KEY, "Rewritten.")
            return False

        monkeypatch.setattr(results, "once", moved_meanwhile)
        assert style_notes.read(papers, KEY)["note"] == "Rewritten."

    @pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
    @pytest.mark.parametrize("linked", ["STYLE_NOTES_DIR", "OLD_STYLE_NOTES_DIR"])
    def test_a_folder_linked_to_the_other_keeps_the_note_and_sends_none(
        self, papers, monkeypatch, notes, linked
    ):
        link = getattr(config, linked)
        real = ({config.STYLE_NOTES_DIR, config.OLD_STYLE_NOTES_DIR} - {link}).pop()
        real.mkdir(parents=True)
        link.parent.mkdir(exist_ok=True)
        link.symlink_to(real, target_is_directory=True)
        for note in (NOTE, "Rewritten."):
            style_notes.write(papers, KEY, note)
            assert style_notes.read(papers, KEY)["note"] == note
        assert [path.name for path in real.iterdir()] == [f"{KEY}.md"]
        assert notes == []

    def test_an_empty_new_note_never_falls_back_to_the_old_one(self, papers, in_old):
        in_old(KEY)
        style_notes.note_path(KEY).write_text("", encoding="utf-8")
        assert style_notes.read(papers, KEY) is None

    def test_an_old_note_that_cannot_be_deleted_is_a_note_and_the_write_stands(
        self, papers, in_old, monkeypatch, notes
    ):
        old = in_old(KEY)

        def denied(path, missing_ok=False):
            raise PermissionError(13, "Permission denied", str(path))

        monkeypatch.setattr(type(old), "unlink", denied)
        style_notes.write(papers, KEY, "Rewritten.")
        assert style_notes.read(papers, KEY)["note"] == "Rewritten."
        assert notes == [
            f"[note] content/style-notes/{KEY}.md could not be deleted (Permission denied). "
            f"content/style/citekeys/{KEY}.md is read now, so delete the old one.",
            OLD_NOT_READ,
        ]

    def test_an_unsafe_citekey_reaches_neither_folder(self, papers):
        outside = config.CONTENT_DIR / "evil.md"
        outside.write_text("Keep me.", encoding="utf-8")
        config.OLD_STYLE_NOTES_DIR.mkdir()
        for call in (
            lambda: style_notes.note_places("../evil"),
            lambda: style_notes.read(papers, "../evil"),
            lambda: style_notes.write(papers, "../evil", NOTE),
        ):
            with pytest.raises(StyleNotesError, match="cannot name a file"):
                call()
        assert outside.read_text("utf-8") == "Keep me."
