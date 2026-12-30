import os

import pytest

from chitragupta.core import config, events
from chitragupta.core.profile.cards import (
    DRAFT_READER,
    MAX_NAME,
    build_card_check,
    build_card_copy,
    build_card_delete,
    build_card_list,
    build_card_show,
    held,
    labels,
    reader_named,
    save,
    usable,
)
from chitragupta.core.refusals import Conflict, NotFound, OutsideProject, UsageRefused
from chitragupta.core.text_digest import file_digest
from tests.kits.cards import CARD

BROKEN = "# Mine\n\n## Use freely\n- calculus\n"
SAMPLES = ["cs", "ece", "ece-cs", "ece-me", "ece-me-cs", "me"]


def _own(cards, name="mine", text=CARD):
    path = cards / f"{name}.md"
    path.write_bytes(text.encode("utf-8"))
    return path


def test_a_copy_needs_a_new_name(cards):
    for taken in ("ece-me", "ece"):
        with pytest.raises(Conflict, match="is already the name of a card"):
            build_card_copy("ece-me", taken)
    written = build_card_copy("ece-me", "my-ece-me")
    assert written["name"] == "my-ece-me"
    assert held("my-ece-me").text == held("ece-me").text
    assert not held("my-ece-me").sample


@pytest.mark.parametrize("bad", ["", "Mine", "a b", "../x", "a--b", "x" * (MAX_NAME + 1)])
def test_a_name_is_letters_digits_and_hyphens(cards, bad):
    with pytest.raises(UsageRefused, match="cannot name a card"):
        held(bad)
    with pytest.raises(UsageRefused, match="cannot name a card"):
        build_card_copy("ece", bad)


def test_a_card_that_is_not_there_is_not_found(cards):
    with pytest.raises(NotFound, match="no card named `nope`"):
        held("nope")


def test_a_sample_is_never_written(cards):
    for write in (
        lambda: build_card_delete("ece"),
        lambda: save("ece", CARD, None),
    ):
        with pytest.raises(UsageRefused, match="copy it first"):
            write()


def test_the_authors_card_hides_a_sample_of_its_name(cards):
    _own(cards, "ece")
    rows = {row["name"]: row for row in build_card_list()["cards"]}
    assert rows["ece"]["hides_sample"] is True
    assert rows["ece"]["sample"] is False
    assert rows["me"]["hides_sample"] is False
    assert held("ece").text == CARD
    build_card_delete("ece")
    assert held("ece").sample


def test_no_cards_folder_lists_the_six_samples(isolated_config):
    rows = build_card_list()["cards"]
    assert [row["name"] for row in rows] == SAMPLES
    assert all(row["sample"] and row["problems"] == 0 for row in rows)


def test_a_file_with_a_name_a_card_cannot_have_is_named_in_the_notes_and_not_listed(cards):
    _own(cards, "Civil_Engineers")
    _own(cards, "x" * (MAX_NAME + 1))
    found = build_card_list()
    assert [row["name"] for row in found["cards"]] == SAMPLES
    assert [note.split(":")[0] for note in found["notes"]] == [
        "Civil_Engineers.md is not listed",
        f"{'x' * (MAX_NAME + 1)}.md is not listed",
    ]
    assert all(f"at most {MAX_NAME} characters" in note for note in found["notes"])
    assert "lower-case letters, digits and single hyphens" in found["notes"][0]


def test_the_list_says_nothing_of_what_is_no_card(cards):
    _own(cards, ".#mine")
    (cards / "Some_Folder.md").mkdir()
    (cards / "Notes.txt").write_text("x", encoding="utf-8")
    _own(cards, "Civil_Engineers")
    assert len(build_card_list()["notes"]) == 1
    assert labels()["ece"] == "ECE"


def test_only_the_list_of_cards_names_a_file_that_cannot_be_one(cards):
    _own(cards, "Civil_Engineers")
    with events.sink(lambda event: pytest.fail(str(event))):
        assert "ece" in labels()


def test_a_card_with_problems_is_listed_shown_and_checked_but_not_usable(cards):
    _own(cards, "broken", BROKEN)
    row = next(r for r in build_card_list()["cards"] if r["name"] == "broken")
    assert row["problems"] == 1
    assert build_card_show("broken")["text"] == BROKEN
    assert build_card_check("broken")["problems"] == [{"line": 1, "text": "the card has no Reader"}]
    with pytest.raises(UsageRefused, match="the card has no Reader"):
        usable("broken")


def test_a_good_card_is_usable_and_a_check_finds_nothing(cards):
    _own(cards)
    found, card = usable("mine")
    assert found.name == "mine" and card.reader == "A reader."
    assert build_card_check("mine")["problems"] == []


def test_show_gives_the_path_and_the_digest_a_save_expects(cards):
    path = _own(cards)
    shown = build_card_show("mine")
    assert shown["path"] == str(path)
    assert shown["expect"] == file_digest(path)
    assert shown["row"]["title"] == "Mine"


def test_no_card_takes_the_name_that_stands_for_a_drafts_own_reader(cards):
    path = _own(cards, DRAFT_READER)
    for act in (
        lambda: build_card_copy("ece", DRAFT_READER),
        lambda: save(DRAFT_READER, CARD, None),
        lambda: build_card_check(DRAFT_READER),
        lambda: held(DRAFT_READER),
    ):
        with pytest.raises(UsageRefused, match="stands for the reader"):
            act()
    notes = build_card_list()["notes"]
    assert [note for note in notes if "draft-reader.md is not listed" in note]
    assert (reader_named(DRAFT_READER), reader_named("ece")) == (DRAFT_READER, "ece")
    assert path.read_text(encoding="utf-8") == CARD


def test_a_save_creates_then_updates_with_the_digest(cards):
    first = save("mine", CARD, None)
    assert first["expect"] == file_digest(cards / "mine.md")
    second = save("mine", CARD + "\n## Start from\n- x\n", first["expect"])
    assert second["expect"] != first["expect"]
    assert "## Start from" in held("mine").text


def test_a_save_keeps_crlf_and_a_bom(cards):
    raw = "﻿" + CARD.replace("\n", "\r\n")
    save("mine", raw, None)
    assert (cards / "mine.md").read_bytes() == raw.encode("utf-8")


def test_a_save_over_a_changed_file_is_refused(cards):
    path = _own(cards)
    stale = file_digest(path)
    path.write_bytes(path.read_bytes() + b"\n")
    before = path.read_bytes()
    with pytest.raises(Conflict, match="changed since"):
        save("mine", CARD, stale)
    assert path.read_bytes() == before


def test_a_save_that_expects_a_card_that_is_gone_is_refused(cards):
    with pytest.raises(Conflict, match="no card `mine`"):
        save("mine", CARD, "abc")


def test_a_save_without_expect_over_a_card_is_refused(cards):
    _own(cards)
    with pytest.raises(Conflict, match="already the name of a card"):
        save("mine", CARD, None)


def test_a_save_with_problems_is_refused_and_names_them(cards):
    with pytest.raises(UsageRefused, match="line 1: the card has no Reader"):
        save("mine", BROKEN, None)
    assert not (cards / "mine.md").exists()


def test_delete_removes_the_file(cards):
    path = _own(cards)
    written = build_card_delete("mine")
    assert not path.exists()
    assert written["expect"] == file_digest(_own(cards))


@pytest.mark.skipif(os.name == "nt", reason="symlinks need a privilege on Windows")
def test_a_symlinked_card_or_folder_is_never_written(cards, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text(CARD, encoding="utf-8", newline="\n")
    (cards / "linked.md").symlink_to(outside)
    with pytest.raises(OutsideProject):
        save("linked", CARD, file_digest(outside))
    assert outside.read_text(encoding="utf-8") == CARD
    with pytest.raises(OutsideProject):
        build_card_delete("linked")
    assert outside.exists()


@pytest.mark.skipif(os.name == "nt", reason="symlinks need a privilege on Windows")
def test_a_cards_folder_that_leaves_content_is_never_written(isolated_config, tmp_path):
    away = tmp_path / "away"
    away.mkdir()
    config.READER_CARDS_DIR.parent.mkdir(parents=True)
    config.READER_CARDS_DIR.symlink_to(away, target_is_directory=True)
    with pytest.raises(OutsideProject):
        save("mine", CARD, None)
    with pytest.raises(OutsideProject):
        build_card_copy("ece", "mine")
    assert not list(away.iterdir())


BAD = b"# Bad\n\n## Reader\nCaf\xe9 reader\n\n## Use freely\n- calculus\n"


def _bad(cards):
    path = cards / "bad.md"
    path.write_bytes(BAD)
    return path


def test_a_card_that_is_not_utf8_is_listed_and_shown_with_a_problem(cards):
    _bad(cards)
    rows = {row["name"]: row for row in build_card_list()["cards"]}
    assert rows["bad"]["problems"] >= 1
    assert "Caf� reader" in build_card_show("bad")["text"]


def test_check_says_the_file_is_not_utf8(cards):
    _bad(cards)
    problems = build_card_check("bad")["problems"]
    assert any(
        "not UTF-8" in each["text"] and "save it as UTF-8" in each["text"] for each in problems
    )


def test_a_card_that_is_not_utf8_can_be_deleted_and_its_name_is_taken(cards):
    path = _bad(cards)
    with pytest.raises(Conflict, match="already the name of a card"):
        build_card_copy("ece", "bad")
    build_card_delete("bad")
    assert not path.exists()


def test_a_card_that_is_not_utf8_is_never_copied_used_or_changed(cards):
    path = _bad(cards)
    for act in (
        lambda: build_card_copy("bad", "other"),
        lambda: usable("bad"),
    ):
        with pytest.raises(UsageRefused, match="not UTF-8"):
            act()
    assert path.read_bytes() == BAD
    assert not (cards / "other.md").exists()


def test_a_save_repairs_a_card_that_is_not_utf8(cards):
    path = _bad(cards)
    fixed = BAD.decode("latin-1")
    written = save("bad", fixed, file_digest(path))
    assert written["expect"] == file_digest(path)
    assert path.read_bytes() == fixed.encode("utf-8")
    assert build_card_check("bad")["problems"] == []


def test_a_save_of_the_lossy_text_is_refused_and_keeps_the_bytes(cards):
    path = _bad(cards)
    shown = build_card_show("bad")
    with pytest.raises(UsageRefused, match="replacement characters"):
        save("bad", shown["text"], shown["expect"])
    assert path.read_bytes() == BAD


SECRET = CARD.replace("A reader.", "TOPSECRET reader.")


@pytest.fixture(params=["file", "folder"])
def linked(request, cards, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "ece.md").write_text(SECRET, encoding="utf-8", newline="\n")
    if request.param == "file":
        (cards / "ece.md").symlink_to(outside / "ece.md")
    else:
        cards.rmdir()
        cards.symlink_to(outside, target_is_directory=True)
    return outside


@pytest.mark.skipif(os.name == "nt", reason="symlinks need a privilege on Windows")
def test_a_card_is_never_read_through_a_symlink(linked):
    for read in (
        lambda: build_card_show("ece"),
        lambda: build_card_check("ece"),
        lambda: build_card_copy("ece", "mine"),
        lambda: held("ece"),
    ):
        with pytest.raises(OutsideProject) as refused:
            read()
        assert "TOPSECRET" not in str(refused.value)


@pytest.mark.skipif(os.name == "nt", reason="symlinks need a privilege on Windows")
def test_a_list_skips_a_symlinked_card_and_says_so(linked):
    payload = build_card_list()
    assert "ece" not in [row["name"] for row in payload["cards"]]
    assert any(note.startswith("ece: ") for note in payload["notes"])
    assert "TOPSECRET" not in str(payload)


@pytest.mark.skipif(os.name == "nt", reason="symlinks need a privilege on Windows")
def test_a_dangling_symlinked_card_does_not_fall_through_to_its_sample(cards, tmp_path):
    (cards / "ece.md").symlink_to(tmp_path / "nowhere.md")
    with pytest.raises(OutsideProject):
        held("ece")
    assert "ece" not in [row["name"] for row in build_card_list()["cards"]]
