import json

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style.spelling import words
from chitragupta.core.refusals import Conflict, UsageRefused
from tests.conftest import content_draft


@pytest.fixture
def draft(isolated_config):
    path = content_draft(isolated_config, "drafts/topic/survey.md")
    path.write_text("x\n", encoding="utf-8")
    return path


def ledger_row(title, fields):
    with ledger.connection() as con:
        con.execute(
            "INSERT INTO items (citekey, title, status, bib_fields, last_synced)"
            " VALUES ('sample_dt_overview_2024', ?, 'parsed', ?, '2026-01-01')",
            (title, fields),
        )
        con.commit()


def held():
    return config.SPELLING_WORDS_PATH.read_bytes()


class TestWordList:
    def test_no_file_is_no_words(self, isolated_config):
        assert words.read_words() == []

    def test_add_then_read(self, isolated_config):
        assert words.add_word("cosimulation")
        assert words.read_words() == ["cosimulation"]

    def test_a_duplicate_in_another_case_is_not_added(self, isolated_config):
        words.add_word("Kalman")
        assert not words.add_word("kalman")
        assert held() == b"Kalman\n"

    def test_a_possessive_is_added_as_its_word(self, isolated_config):
        words.add_word("Kalman’s")
        assert words.read_words() == ["Kalman"]

    def test_a_hand_edited_file_keeps_its_comments(self, isolated_config):
        config.SPELLING_WORDS_PATH.parent.mkdir(parents=True)
        config.SPELLING_WORDS_PATH.write_bytes(b"# mine\r\n\r\nKalman\r\n  cosim  \r\n")
        assert words.read_words() == ["Kalman", "cosim"]
        words.add_word("digitaltwin")
        assert held() == b"# mine\r\n\r\nKalman\r\n  cosim  \r\ndigitaltwin\r\n"
        assert words.remove_word("KALMAN")
        assert held() == b"# mine\r\n\r\n  cosim  \r\ndigitaltwin\r\n"

    def test_a_last_line_without_an_end_is_ended_first(self, isolated_config):
        config.SPELLING_WORDS_PATH.parent.mkdir(parents=True)
        config.SPELLING_WORDS_PATH.write_bytes(b"Kalman")
        words.add_word("cosim")
        assert held() == b"Kalman\ncosim\n"

    def test_removing_an_absent_word_changes_nothing(self, isolated_config):
        assert not words.remove_word("Kalman")
        assert not config.SPELLING_WORDS_PATH.exists()

    @pytest.mark.parametrize("word", ["", "two words", " Kalman", "#note", "a\x00b"])
    def test_what_is_not_one_word_is_refused(self, isolated_config, word):
        with pytest.raises(UsageRefused):
            words.add_word(word)
        with pytest.raises(UsageRefused):
            words.remove_word(word)

    def test_a_file_that_is_not_utf8_is_refused(self, isolated_config):
        config.SPELLING_WORDS_PATH.parent.mkdir(parents=True)
        config.SPELLING_WORDS_PATH.write_bytes(b"\xff\n")
        with pytest.raises(UsageRefused):
            words.read_words()

    def test_a_held_lock_is_a_conflict(self, isolated_config, monkeypatch):
        from chitragupta.core import _file_lock

        def busy(path):
            raise _file_lock.Busy

        monkeypatch.setattr(_file_lock, "held", busy)
        with pytest.raises(Conflict):
            words.add_word("Kalman")


class TestKnownWords:
    def test_no_ledger_and_no_dossier_gives_the_word_list_alone(self, draft):
        words.add_word("Kalman")
        assert words.known_words(draft) == {"kalman"}

    def test_a_draft_outside_the_drafts_has_no_glossary(self, isolated_config, tmp_path):
        assert words.known_words(tmp_path / "loose.md") == set()

    def test_glossary_terms_are_known(self, draft):
        folder = dossier.dossier_dir(draft)
        folder.mkdir(parents=True)
        (folder / dossier.SCOPE_MD).write_text(
            "# Scope\n\n## Glossary\n\n- **Cosim twin** -- a pair.\n", encoding="utf-8"
        )
        assert words.known_words(draft) == {"cosim", "twin"}

    def test_a_changed_glossary_is_read_again(self, draft):
        folder = dossier.dossier_dir(draft)
        folder.mkdir(parents=True)
        scope = folder / dossier.SCOPE_MD
        scope.write_text("# Scope\n\n## Glossary\n\n- **Aaa** -- a.\n", encoding="utf-8")
        words.known_words(draft)
        scope.write_text("# Scope\n\n## Glossary\n\n- **Bbbbb** -- b.\n", encoding="utf-8")
        assert words.known_words(draft) == {"bbbbb"}

    def test_ledger_words_come_from_author_surnames_and_titles(self, draft):
        ledger_row(
            "A {Cosim} Study",
            json.dumps({"author": "Kritzinger, Werner and Ada G{o\u0308}del", "journal": "Zzz"}),
        )
        assert words.known_words(draft) == {"a", "cosim", "study", "kritzinger", "gödel"}

    @pytest.mark.parametrize("fields", [None, "not json", "[]"])
    def test_a_row_without_readable_fields_gives_its_title(self, draft, fields):
        ledger_row("Twin", fields)
        assert words.known_words(draft) == {"twin"}

    def test_an_unreadable_ledger_gives_no_ledger_words(self, draft):
        config.LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.LEDGER_PATH.write_bytes(b"not a database" * 100)
        assert words.known_words(draft) == set()


class TestIsKnown:
    @pytest.mark.parametrize("word", ["Kalman", "KALMAN", "Kalman's", "kalman’s"])
    def test_a_possessive_and_another_case_stay_known(self, word):
        assert words.is_known(word, frozenset({"kalman"}))

    def test_a_listed_possessive_form_is_known(self):
        assert words.is_known("O’Brien's", frozenset({"o'brien"}))

    def test_another_word_is_not(self):
        assert not words.is_known("Kalmen", frozenset({"kalman"}))
