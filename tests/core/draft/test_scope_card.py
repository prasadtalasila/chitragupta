import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier, scope_md
from chitragupta.core.draft.dossier import _card
from chitragupta.core.draft.dossier._card import build_dossier_set_card, set_card, with_card
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.scope_sections import section_text
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from tests.kits.cards import CARD

HEADER = "# Scope\n\n- genre: survey\n- language: en-GB\n- draft: survey.md\n"
SECTIONS = "\n## Reader\n\nAn engineer.\n\n## Covers\n"


@pytest.fixture
def scope():
    return HEADER + SECTIONS


@pytest.fixture
def draft(drafts_survey):
    dossier.init(drafts_survey, "survey")
    config.READER_CARDS_DIR.mkdir(parents=True)
    for name in ("ece-me", "cs"):
        (config.READER_CARDS_DIR / f"{name}.md").write_text(CARD, encoding="utf-8")
    return drafts_survey


@pytest.fixture
def scope_file(draft):
    return dossier.dossier_dir(draft) / "scope.md"


def test_the_card_line_goes_under_the_language(scope):
    assert "- language: en-GB\n- card: ece-me\n" in with_card(scope, "ece-me")


@pytest.mark.parametrize("more", ["  as the journal asks\n", "  as the\n\t- journal asks\n"])
def test_the_card_line_goes_below_the_lines_that_continue_the_language(scope, more):
    text = scope.replace("en-GB\n", f"en-GB\n{more}")
    assert with_card(text, "ece-me") == text.replace(more, f"{more}- card: ece-me\n")


def test_a_second_card_replaces_the_first(scope):
    assert with_card(with_card(scope, "cs"), "ece-me").count("- card:") == 1


def test_with_no_language_line_the_card_ends_the_header(scope):
    text = scope.replace("- language: en-GB\n", "")
    assert "- draft: survey.md\n- card: ece-me\n\n## Reader" in with_card(text, "ece-me")


@pytest.mark.parametrize("bom", ["", "﻿"])
@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize(
    "text",
    [
        HEADER + SECTIONS,
        HEADER.replace("- language: en-GB\n", "") + "\n\n  \n" + SECTIONS,
        "# Scope\n\n- key_terms:\n  - twin  \n\n## Reader\n",
        "# Scope\n",
        "# Scope",
        "- genre: survey\n- language: en-GB",
        HEADER.replace("en-GB\n", "en-GB\n  as the journal asks\n\t- and its house rules\n")
        + SECTIONS,
        "- language: en-GB\n  as the journal asks",
        "- language: en-GB\n  \n- draft: survey.md\n",
        "- language: en-GB\n\n## Reader\n",
        "\n## Reader\n\nAn engineer.\n",
        "\n",
    ],
)
def test_setting_and_taking_off_a_card_gives_back_the_bytes(draft, scope_file, text, ending, bom):
    before = (bom + text.replace("\n", ending)).encode("utf-8")
    scope_file.write_bytes(before)
    set_card(draft, "ece-me")
    assert scope_md.recorded_card(scope_file.parent) == "ece-me"
    set_card(draft, "cs")
    assert scope_md.recorded_card(scope_file.parent) == "cs"
    set_card(draft, None)
    assert scope_file.read_bytes() == before


@pytest.mark.parametrize("text", ["", "## Reader\n\nAn engineer.\n"])
def test_a_scope_with_no_header_gives_back_its_bytes(draft, scope_file, text):
    scope_file.write_bytes(text.encode("utf-8"))
    set_card(draft, "ece-me")
    assert scope_file.read_text(encoding="utf-8") == f"- card: ece-me\n{text}"
    set_card(draft, None)
    assert scope_file.read_bytes() == text.encode("utf-8")


def test_a_file_of_mixed_line_ends_changes_by_the_card_line_alone(draft, scope_file):
    before = b"# Scope\n\n- language: en-GB\r\n- draft: survey.md\n\r\n## Reader\n\nx\r\n"
    scope_file.write_bytes(before)
    set_card(draft, "ece-me")
    after = before.replace(b"en-GB\r\n", b"en-GB\r\n- card: ece-me\r\n")
    assert scope_file.read_bytes() == after
    set_card(draft, None)
    assert scope_file.read_bytes() == before


def test_taking_off_a_card_takes_off_every_card_line(draft, scope_file, scope):
    twice = scope.replace("- draft:", "- card: cs\n- card: ece-me\n- draft:")
    scope_file.write_bytes(twice.encode("utf-8"))
    set_card(draft, None)
    assert scope_md.recorded_card(scope_file.parent) is None
    assert scope_file.read_bytes() == scope.encode("utf-8")


def test_taking_off_a_card_that_is_not_there_changes_nothing(draft, scope_file):
    before = scope_file.read_bytes()
    set_card(draft, None)
    assert scope_file.read_bytes() == before


def test_a_card_that_does_not_exist_is_refused_and_nothing_written(draft, scope_file):
    before = scope_file.read_bytes()
    with pytest.raises(NotFound, match="There is no card named `gone`"):
        set_card(draft, "gone")
    assert scope_file.read_bytes() == before


def test_a_card_with_problems_is_refused(draft, scope_file):
    before = scope_file.read_bytes()
    (config.READER_CARDS_DIR / "broken.md").write_text("# Broken\n", encoding="utf-8")
    with pytest.raises(UsageRefused, match="`broken` has 2 problem"):
        set_card(draft, "broken")
    assert scope_file.read_bytes() == before


def test_a_card_that_is_gone_can_be_taken_off(draft, scope_file):
    before = scope_file.read_bytes()
    set_card(draft, "ece-me")
    (config.READER_CARDS_DIR / "ece-me.md").unlink()
    (config.READER_CARDS_DIR / "cs.md").write_text("# Broken\n", encoding="utf-8")
    assert scope_md.recorded_card(scope_file.parent) == "ece-me"
    set_card(draft, None)
    assert scope_file.read_bytes() == before


def test_a_card_line_under_a_section_is_not_the_drafts_card(draft, scope_file, scope):
    authored = f"{scope}\n- card: cs\n"
    scope_file.write_bytes(authored.encode("utf-8"))
    assert scope_md.recorded_card(scope_file.parent) is None
    set_card(draft, None)
    assert scope_file.read_bytes() == authored.encode("utf-8")
    set_card(draft, "ece-me")
    assert scope_md.recorded_card(scope_file.parent) == "ece-me"
    assert scope_file.read_text(encoding="utf-8").endswith("\n- card: cs\n")


@pytest.mark.parametrize("line", ["", "- card:\n"])
def test_no_line_or_an_empty_one_names_no_card(draft, scope_file, scope, line):
    scope_file.write_text(scope.replace("- draft:", f"{line}- draft:"), encoding="utf-8")
    assert scope_md.recorded_card(scope_file.parent) is None


def test_the_card_changes_no_reader_description(draft, scope_file, scope):
    scope_file.write_bytes(scope.encode("utf-8"))
    set_card(draft, "ece-me")
    text = scope_file.read_text(encoding="utf-8")
    assert section_text(text, "Reader") == "An engineer."
    assert text.endswith(SECTIONS)


def test_a_language_chosen_after_the_card_leaves_it(draft, scope_file):
    set_card(draft, "ece-me")
    set_language(draft, "en-GB")
    text = scope_file.read_text(encoding="utf-8")
    assert "- language: en-GB\n- card: ece-me\n" in text


@pytest.mark.parametrize("name", ["ece-me", None])
def test_an_edit_made_meanwhile_is_kept(draft, scope_file, monkeypatch, name):
    set_card(draft, "cs")

    def edited(path):
        held = scope_md.hold(path)
        scope_file.write_bytes(b"# Scope\n\nby hand\n")
        return held

    monkeypatch.setattr(_card, "hold", edited)
    with pytest.raises(Conflict, match="changed while this command ran"):
        set_card(draft, name)
    assert scope_file.read_bytes() == b"# Scope\n\nby hand\n"


def test_a_draft_with_no_scope_is_told_to_start_one(draft, scope_file):
    scope_file.unlink()
    with pytest.raises(NotFound, match="No scope.md for .* dossier init"):
        set_card(draft, "ece-me")
    assert not scope_file.exists()


def test_the_payload_names_the_card_and_the_file(draft, scope_file):
    found = build_dossier_set_card(str(draft), "ece-me")
    assert (found["card"], found["scope"]) == ("ece-me", str(scope_file))
    assert build_dossier_set_card(str(draft), none=True)["card"] is None


@pytest.mark.parametrize("given", [{}, {"card": "ece-me", "none": True}])
def test_a_card_or_none_but_exactly_one_is_asked_for(draft, scope_file, given):
    before = scope_file.read_bytes()
    with pytest.raises(UsageRefused, match="a card's name or --none"):
        build_dossier_set_card(str(draft), **given)
    assert scope_file.read_bytes() == before
