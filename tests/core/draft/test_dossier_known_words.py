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
    "a block left open below": "## Reader\n\nx\n\n## Covers\n```\ny\n",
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


def test_the_same_word_adds_nothing_and_another_sense_has_a_bullet_of_its_own():
    once = with_word(SCOPE, "ece-me", "Message  Broker", SAID, False)
    assert with_word(once, "ece-me", "message broker", "Another.", False) == once
    two = with_word(once, "ece-me", "message broker", "Of shares.", True)
    assert f"- Message Broker\n  > {SAID}\n- message broker (in another sense)\n" in two
    three = with_word(two, "ece-me", "Message broker", "Of peace.", True)
    assert words_in(three, "ece-me").words == [
        Word("Message Broker", (SAID,)),
        Word("message broker", ("Of shares.", "Of peace."), True),
    ]
    assert with_word(three, "ece-me", "message broker", "Of peace.", True) == three
    assert without_word(three, "ece-me", "message broker", True, "Of peace.") == two
    assert without_word(two, "ece-me", "message broker", True, "Of shares.") == once
    assert without_word(two, "ece-me", "message broker", True, "Never said.") == two
    assert without_word(once, "ece-me", "message broker") == SCOPE
    usual_gone = without_word(two, "ece-me", "message broker")
    assert words_in(usual_gone, "ece-me").words == [Word("message broker", ("Of shares.",), True)]
    assert words_in("# Scope\n\n### ece-me\n- broker\n", "ece-me") == ([], [])
    assert words_in(once, "ece").words == [] and without_word(once, "ece", "broker") == once


@pytest.mark.parametrize("other", [False, True])
def test_a_term_that_ends_as_another_senses_bullet_does_is_still_itself(other):
    term = "broker (in another sense)"
    after = with_word(SCOPE, "ece-me", term, SAID, other)
    assert words_in(after, "ece-me").words == [Word(term, (SAID,), other)]
    assert without_word(after, "ece-me", term, other) == SCOPE
    assert without_word(after, "ece-me", "broker", True) == after


def test_a_word_added_by_hand_needs_no_sentence_and_may_be_listed_twice():
    text = SCOPE.replace(
        "\n## Covers",
        "\n### ece-me\n* load\n\n- broker\n> One.\n### ece-me\n- broker\n  > Two.\n\n## Covers",
    )
    assert words_in(text, "ece-me") == (
        [Word("load", ()), Word("broker", ("One.", "Two."))],
        [],
    )
    assert without_word(text, "ece-me", "broker") == SCOPE.replace(
        "\n## Covers", "\n### ece-me\n* load\n\n## Covers"
    )


def test_lines_that_cannot_be_read_are_named_and_kept():
    text = "## Reader\n\n### ece-me\n  > early\nprose\n- \n#### deep\n- broker\n  > s\n\n- draft digest: `0123456789ab`\n"
    found = words_in(text, "ece-me")
    assert found.unread == [4, 5, 6, 7]
    assert found.words == [Word("broker", ("s",))]
    assert without_word(text, "ece-me", "broker") == text.replace("- broker\n  > s\n", "")


def test_a_comment_in_the_part_keeps_it():
    text = "## Reader\n### ece-me\n<!-- mine -->\n- broker\n"
    assert without_word(text, "ece-me", "broker") == "## Reader\n### ece-me\n<!-- mine -->\n"


def test_the_description_is_the_section_without_the_parts_that_hold_only_words(draft):
    after = with_word(SCOPE, "ece-me", "broker", SAID, False)
    assert reader_text(after) == reader_text(SCOPE) == "An engineer."
    empty = with_word(SCOPE.replace("An engineer.\n", ""), "ece-me", "broker", SAID, False)
    assert reader_text(empty) == "" and "reader" not in filled_fields(empty, draft)
    only = SCOPE.replace("An engineer.", "### Background\n\nHe welds.")
    assert reader_text(only) == "### Background\n\nHe welds."
    assert "reader" in filled_fields(only, draft)


OWN = """## Reader

An engineer.

### ece-me

- broker
  > It reads from a broker.

### Background

He welds.

- and solders

### draft-reader
- load

### gone-card
<!-- mine -->
- old

### ece

They know this:
- volt

### notes

## Covers
"""


def test_a_heading_of_the_authors_own_stays_in_the_description():
    assert reader_text(OWN).split("\n") == [
        *("An engineer.", "", "### Background", "", "He welds.", "", "- and solders", ""),
        *("### gone-card", "", "- old", "", "### ece", "", "They know this:"),
    ]
    found = words_in(OWN, "ece")
    assert found.words == [Word("volt", ())]
    assert [OWN.split("\n")[line - 1] for line in found.unread] == ["They know this:"]
    after = with_word(OWN, "ece", "ohm", "An ohm.", False)
    assert words_in(after, "ece").words[-1] == Word("ohm", ("An ohm.",))
    assert without_word(after, "ece", "ohm") == OWN


def test_bullets_under_a_heading_no_card_has_are_the_authors(draft):
    own = "### background\n\n- runs a plant\n- knows PLCs\n\n### goals\n\n- judge vendors"
    text = SCOPE.replace("An engineer.", own)
    assert reader_text(text) == own
    assert "reader" in filled_fields(text, draft)
    pressed = with_word(text, "goals", "broker", SAID, False)
    assert reader_text(pressed) == own
    config.READER_CARDS_DIR.mkdir(parents=True)
    (config.READER_CARDS_DIR / "goals.md").write_text("# Goals\n", encoding="utf-8")
    assert reader_text(text) == own.partition("\n\n### goals")[0]


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_a_part_right_under_text_leaves_the_files_last_line_end(ending):
    text = "## Reader\nfoo\n### ece-me\n- broker\n".replace("\n", ending)
    assert without_word(text, "ece-me", "broker") == f"## Reader{ending}foo{ending}"


def test_code_and_comments_hide_what_stands_in_them():
    fenced = "```\n## Covers\n### ece-me\n- hidden\n```"
    text = (
        f"## Reader\n\n{fenced}\n\n<!--\n## Glossary\n- gone\n-->\nAn engineer.\n\n## Covers\nx\n"
    )
    assert reader_text(text) == f"{fenced}\n\n\nAn engineer."
    after = with_word(text, "ece-me", "broker", SAID, False)
    assert words_in(after, "ece-me") == ([Word("broker", (SAID,))], [])
    assert after.index("An engineer.") < after.index("- broker") < after.index("\n## Covers\nx")
    assert without_word(after, "ece-me", "broker") == text


@pytest.mark.parametrize("heading", ["## Reader ", "## Reader\t", "\ufeff## Reader"])
def test_the_press_and_the_description_find_the_same_section(heading):
    text = f"{heading}\n\nAn engineer.\n# One\nMore.\n\n## Covers\n"
    after = with_word(text, "ece-me", "broker", SAID, False)
    assert reader_text(text) == reader_text(after) == "An engineer.\n# One\nMore."
    assert after.index("More.") < after.index("- broker") < after.index("## Covers")
    assert without_word(after, "ece-me", "broker") == text


def test_a_part_at_the_end_of_a_file_cut_short_has_a_blank_line_before_it():
    assert with_word(SHAPES["last, no line end"], "ece-me", "broker", SAID, False) == (
        f"# Scope\n\n## Reader\n\nAn engineer.\n\n### ece-me\n\n- broker\n  > {SAID}"
    )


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


def test_a_word_that_would_be_hidden_is_refused(draft):
    path = scope_of(draft, "## Reader\n\n```\nAn engineer.\n")
    with pytest.raises(DossierError, match="not closed"):
        mark_known(draft, "ece-me", "broker", SAID)
    assert path.read_text(encoding="utf-8") == "## Reader\n\n```\nAn engineer.\n"


def test_a_word_a_comment_would_hide_is_refused(draft):
    text = "## Reader\n\nAn engineer.\n\n<!-- Who?\n"
    path = scope_of(draft, text)
    with pytest.raises(DossierError, match="comment in scope.md is not closed"):
        mark_known(draft, "ece-me", "broker", "It goes A --> B.")
    assert path.read_text(encoding="utf-8") == text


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
        return with_word(text, "ece-me", "broker", SAID, False)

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


MIXED = {
    "prose under the draft's own reader": "### draft-reader\n\nShe runs a plant.\n",
    "an empty heading": "### draft-reader\n",
    "an empty heading, then more": "### draft-reader\n\n### Background\n\nHe welds.\n",
    "prose under another card": "### ece\n\nThey know this:\n- volt\n  > A volt.\n\nAnd more.\n",
    "a code block": "### draft-reader\n\n```\nx = 1\n```\n",
    "a comment that starts at a word": "### ece\n\nProse.\n\n- volt <!-- why\n\nlater -->\n",
}


@pytest.mark.parametrize("card", ["draft-reader", "ece"])
@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("shape", MIXED)
def test_a_press_and_its_undo_leave_the_description_as_it_was(shape, other, card):
    before = SCOPE.replace("## Covers", f"{MIXED[shape]}\n## Covers")
    told = reader_text(before)
    after = with_word(before, card, "broker", SAID, other)
    assert Word("broker", (SAID,), other) in words_in(after, card).words
    assert reader_text(after) == told
    assert reader_text(without_word(after, card, "broker", other, SAID)) == told


@pytest.mark.parametrize(
    ("shape", "told"),
    [
        ("prose under the draft's own reader", "### draft-reader\n\nShe runs a plant."),
        ("an empty heading", ""),
        ("prose under another card", "### ece\n\nThey know this:\n\nAnd more."),
        ("a code block", "### draft-reader\n\n```\nx = 1\n```"),
        ("a comment that starts at a word", "### ece\n\nProse."),
    ],
)
def test_prose_beside_known_words_stays_in_the_description(shape, told):
    assert reader_text(f"## Reader\n\n{MIXED[shape]}") == told


def test_undo_keeps_a_bullet_a_person_wrote_without_a_sentence():
    before = SCOPE.replace(
        "\n## Covers", "\n### ece-me\n\n- broker (in another sense)\n\n## Covers"
    )
    once = with_word(before, "ece-me", "broker", SAID, True)
    twice = with_word(once, "ece-me", "broker", "Of peace.", True)
    assert words_in(twice, "ece-me").words == [Word("broker", (SAID, "Of peace."), True)]
    assert with_word(twice, "ece-me", "broker", "Of peace.", True) == twice
    assert without_word(twice, "ece-me", "broker", True, "Of peace.") == once
    assert without_word(once, "ece-me", "broker", True, SAID) == before
    assert "- broker" not in without_word(once, "ece-me", "broker", True)


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("# Scope\n\n```\nx\n\n## Reader\n\nAn engineer.\n", 3),
        ("```\nx\n```\n~~~\n\n## Reader\n", 4),
        ("## Reader\n\nAn engineer.\n```\n", 4),
    ],
)
def test_a_code_block_that_is_not_closed_is_named_with_its_line(draft, text, line):
    path = scope_of(draft, text)
    with pytest.raises(
        DossierError, match=f"code block that opens on line {line} of scope.md is not closed"
    ):
        mark_known(draft, "ece-me", "broker", SAID)
    assert path.read_text(encoding="utf-8") == text


def test_a_code_block_that_is_not_closed_does_not_hide_that_there_is_no_heading(draft):
    scope_of(draft, "# Scope\n\n```\nx\n")
    with pytest.raises(DossierError, match="has no `## Reader` heading"):
        mark_known(draft, "ece-me", "broker", SAID)
