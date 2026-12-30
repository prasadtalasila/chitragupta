import os

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier import DossierError, dossier_dir
from chitragupta.core.draft.dossier._argument import argument_fields
from chitragupta.core.draft.dossier._draft_fingerprint import stamp
from chitragupta.core.draft.dossier.known_words import (
    Word,
    forget_known,
    known_words,
    mark_known,
    with_word,
    without_word,
    words_in,
)
from chitragupta.core.draft.dossier._scope_read import filled_fields
from chitragupta.core.draft.dossier.known_words import reader_text
from chitragupta.core.draft.scope_md import (
    recorded_corpus,
    recorded_draft_digest,
    recorded_genre,
    recorded_style,
)
from chitragupta.core.refusals import Conflict, NotFound

SCOPE = "# Scope\n\n- genre: survey\n\n## Reader\n\nAn engineer.\n\n## Covers\n\nTwins.\n"
SAID = "The report reads from a message broker."
SHAPES = {
    "between": SCOPE,
    "tight": "# Scope\n## Reader\nAn engineer.\n## Covers\nTwins.\n",
    "last": "# Scope\n\n## Reader\n\nAn engineer.\n",
    "last, blank lines": "# Scope\n\n## Reader\n\nAn engineer.\n\n\n",
    "last, no line end": "# Scope\n\n## Reader\n\nAn engineer.",
    "empty": "## Reader",
    "a comment": "## Reader\n\n<!-- Who?\n### ece-me\n- hidden -->\n\n## Covers\n",
    "other parts": "## Reader\n\nx\n\n### Background\n\n- not a word\n\n### me\n- load\n\n## Covers\n",
    "words": "## Reader\n\n### ece-me\n- load\n  > A load.\n\n\n## Covers\n",
    "words, no line end": "## Reader\n\n### ece-me\n- load",
}


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
@pytest.mark.parametrize("bom", ["", "﻿"])
@pytest.mark.parametrize("shape", SHAPES)
def test_a_word_taken_off_gives_back_every_byte(shape, bom, ending):
    before = bom + SHAPES[shape].replace("\n", ending)
    after = with_word(before, "ece-me", "broker", SAID, False)
    assert Word("broker", (SAID,)) in words_in(after, "ece-me").words
    assert ending == "\n" or ending not in before or "\n" not in after.replace("\r\n", "")
    assert without_word(after, "ece-me", "Broker") == before


def test_the_file_reads_as_the_format_says():
    assert with_word(SCOPE, "ece-me", "broker", SAID, False) == SCOPE.replace(
        "\n## Covers", f"\n### ece-me\n\n- broker\n  > {SAID}\n\n## Covers"
    )


HOSTILE = [
    "# Heading",
    "## Covers",
    "### ece-me",
    "- a bullet",
    "> a quote",
    "one\n## Covers\n- two",
    "a\r\nb",
    "<!-- hidden",
    "<\\!-- shown -->",
    "style: bibtex:x",
    "corpus: 3 citekeys, digest `abc`",
    "draft digest: `0123456789ab`",
    "stage\\: skeleton",
    "a\x00b\x1b[31mc d\ud800",
    "\\textbf{load} % not a comment",
    "Bayes' theorem  and more",
    "क्‍ष",
]


@pytest.mark.parametrize("term", HOSTILE)
@pytest.mark.parametrize("sentence", ["A sentence.", *HOSTILE])
def test_a_term_or_sentence_comes_back_and_breaks_nothing(term, sentence):
    def plain(text):
        return " ".join(text.replace("\x00", "").replace("\x1b", "").replace("\ud800", "").split())

    after = with_word(SCOPE, "ece-me", term, sentence, False)
    assert words_in(after, "ece-me") == ([Word(plain(term), (plain(sentence),))], [])
    assert [line for line in after.split("\n") if line.startswith("#")] == [
        "# Scope",
        "## Reader",
        "### ece-me",
        "## Covers",
    ]
    assert reader_text(after) == "An engineer."
    assert without_word(after, "ece-me", term) == SCOPE


@pytest.fixture
def draft(isolated_config):
    path = config.DRAFTS_DIR / "dt" / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_text("# Survey\n", encoding="utf-8")
    dossier_dir(path).mkdir(parents=True)
    return path


def scope_of(draft, text=SCOPE):
    path = dossier_dir(draft) / "scope.md"
    path.write_bytes(text.encode("utf-8"))
    return path


def test_a_term_is_never_taken_for_a_field_of_the_header(draft):
    scope_of(draft, "# Scope\n\n## Reader\n\nx\n")
    for term in HOSTILE:
        mark_known(draft, "ece-me", term, "s", False)
    folder = dossier_dir(draft)
    assert recorded_genre(folder) is None and recorded_style(folder) is None
    assert recorded_corpus(folder) is None and recorded_draft_digest(folder) is None
    assert argument_fields(draft).key_terms == ()


def test_the_same_word_adds_nothing_and_another_sense_adds_its_sentence():
    once = with_word(SCOPE, "ece-me", "Message  Broker", SAID, False)
    assert with_word(once, "ece-me", "message broker", "Another.", False) == once
    twice = with_word(once, "ece-me", "message broker", "A broker of shares.", True)
    assert words_in(twice, "ece-me").words == [
        Word("Message Broker", (SAID, "A broker of shares."))
    ]
    assert with_word(twice, "ece-me", "message broker", "A broker of shares.", True) == twice
    assert without_word(twice, "ece-me", "message broker", "A broker of shares.") == once
    assert without_word(once, "ece-me", "message broker", SAID) == SCOPE
    assert without_word(twice, "ece-me", "message broker", "Never said.") == twice
    assert words_in("# Scope\n\n### ece-me\n- broker\n", "ece-me") == ([], [])
    assert words_in(once, "ece").words == [] and without_word(once, "ece", "broker") == once


def test_a_word_added_by_hand_needs_no_sentence_and_may_be_listed_twice():
    text = SCOPE.replace(
        "\n## Covers",
        "\n### ece-me\n* load\n\n- broker\n> One.\n### ece-me\n- broker\n  > Two.\n\n## Covers",
    )
    assert words_in(text, "ece-me") == (
        [Word("load", ()), Word("broker", ("One.", "Two."))],
        [],
    )
    beside = with_word(text, "ece-me", "load", "A load.", True)
    assert "* load\n\n  > A load.\n" in beside
    assert without_word(text, "ece-me", "broker") == SCOPE.replace(
        "\n## Covers", "\n### ece-me\n* load\n\n## Covers"
    )


def test_a_word_with_no_sentence_stays_when_another_senses_sentence_is_taken_back():
    for text in (
        SCOPE.replace("\n## Covers", "\n### ece-me\n- broker\n- load\n\n## Covers"),
        "## Reader\r\n### ece-me\r\n- broker",
    ):
        assert without_word(text, "ece-me", "broker", "Of shares.") == text
        after = with_word(text, "ece-me", "broker", "Of shares.", True)
        assert words_in(after, "ece-me").words[0] == Word("broker", ("Of shares.",))
        assert without_word(after, "ece-me", "broker", "Of shares.") == text
        assert "broker" not in without_word(after, "ece-me", "broker")


def test_lines_that_cannot_be_read_are_named_and_kept():
    text = "## Reader\n\n### ece-me\n  > early\nprose\n- \n#### deep\n- broker\n  > s\n\n- draft digest: `0123456789ab`\n"
    found = words_in(text, "ece-me")
    assert found.unread == [4, 5, 6, 7]
    assert found.words == [Word("broker", ("s",))]
    assert without_word(text, "ece-me", "broker") == text.replace("- broker\n  > s\n", "")


def test_a_comment_in_the_part_keeps_it():
    text = "## Reader\n### ece-me\n<!-- mine -->\n- broker\n"
    assert without_word(text, "ece-me", "broker") == "## Reader\n### ece-me\n<!-- mine -->\n"


def test_the_description_is_what_stands_above_the_first_part(draft):
    after = with_word(SCOPE, "ece-me", "broker", SAID, False)
    assert reader_text(after) == reader_text(SCOPE) == "An engineer."
    empty = with_word(SCOPE.replace("An engineer.\n", ""), "ece-me", "broker", SAID, False)
    assert reader_text(empty) == ""
    assert "reader" not in filled_fields(empty, draft)
    assert "reader" in filled_fields(after, draft)


def test_a_word_is_written_to_the_drafts_own_file_and_taken_off(draft):
    path = scope_of(draft)
    assert mark_known(draft, "ece-me", "broker", SAID, False) is True
    assert mark_known(draft, "ece-me", "broker", SAID, False) is False
    assert known_words(draft, "ece-me").words == [Word("broker", (SAID,))]
    assert forget_known(draft, "ece-me", "load") is False
    assert forget_known(draft, "ece-me", "broker") is True
    assert path.read_text(encoding="utf-8") == SCOPE


def test_a_stamp_after_a_word_leaves_the_word(draft):
    scope_of(draft, "# Scope\n\n## Reader\n\nAn engineer.\n")
    mark_known(draft, "ece-me", "broker", SAID, False)
    stamp(draft)
    assert known_words(draft, "ece-me") == ([Word("broker", (SAID,))], [])


def test_what_cannot_be_written_is_refused(draft, monkeypatch):
    assert known_words(draft, "ece-me") == ([], [])
    with pytest.raises(NotFound, match="dossier init"):
        mark_known(draft, "ece-me", "broker", SAID, False)
    path = scope_of(draft, "# Scope\n")
    with pytest.raises(DossierError, match="## Reader"):
        mark_known(draft, "ece-me", "broker", SAID, False)
    scope_of(draft)
    before = path.read_bytes()

    def meanwhile(text, *_):
        path.write_text("mine\n", encoding="utf-8")
        return text + "x"

    monkeypatch.setattr("chitragupta.core.draft.dossier.known_words.with_word", meanwhile)
    with pytest.raises(Conflict):
        mark_known(draft, "ece-me", "broker", SAID, False)
    assert path.read_text(encoding="utf-8") == "mine\n" != before


def test_a_linked_scope_is_not_written_through(draft, tmp_path):
    real = tmp_path / "real.md"
    real.write_text(SCOPE, encoding="utf-8")
    try:
        os.symlink(real, dossier_dir(draft) / "scope.md")
    except OSError:
        pytest.skip("no symlinks here")
    with pytest.raises(DossierError, match="symlink"):
        mark_known(draft, "ece-me", "broker", SAID, False)
    assert real.read_text(encoding="utf-8") == SCOPE
