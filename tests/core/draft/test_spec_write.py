import pytest

from chitragupta.core.draft import spec
from chitragupta.core.draft.spec import _commands as spec_commands
from chitragupta.core.draft.spec import _edit
from chitragupta.core.draft.spec._read import SpecProblems
from chitragupta.core.refusals import Conflict, UsageRefused
from tests.kits.book import SPEC_TWO_CHAPTERS, write_spec

REWORDED = SPEC_TWO_CHAPTERS.replace("Composable Digital Twins", "Composable Twins")


def signed(book_dir, text=SPEC_TWO_CHAPTERS):
    write_spec(book_dir, text)
    spec_commands.build_spec_sign(str(book_dir))


def test_a_write_replaces_the_text_and_never_signs(book_dir):
    write_spec(book_dir)
    payload = _edit.build_spec_write(str(book_dir), text=SPEC_TWO_CHAPTERS)
    assert spec.spec_path(book_dir).read_text(encoding="utf-8") == SPEC_TWO_CHAPTERS
    assert payload["state"] == "unsigned" and payload["digest"] == spec.digest(SPEC_TWO_CHAPTERS)
    assert not spec.signoff_path(book_dir).exists()


def test_a_write_over_a_signed_outline_leaves_the_sign_off_and_says_it_changed(book_dir):
    signed(book_dir)
    before = spec.signoff_path(book_dir).read_text(encoding="utf-8")
    payload = _edit.build_spec_write(str(book_dir), text=REWORDED)
    assert payload["state"] == "changed"
    assert spec.signoff_path(book_dir).read_text(encoding="utf-8") == before


def test_writing_the_signed_text_back_is_signed_again(book_dir):
    signed(book_dir)
    _edit.build_spec_write(str(book_dir), text=REWORDED)
    assert _edit.build_spec_write(str(book_dir), text=SPEC_TWO_CHAPTERS)["state"] == "signed"


def test_an_outline_that_does_not_parse_is_refused_and_nothing_is_written(book_dir):
    write_spec(book_dir)
    before = spec.spec_path(book_dir).read_text(encoding="utf-8")
    with pytest.raises(SpecProblems):
        _edit.build_spec_write(str(book_dir), text="# Book\n\n## Part I\n")
    assert spec.spec_path(book_dir).read_text(encoding="utf-8") == before


def test_a_book_with_no_outline_is_refused(book_dir):
    with pytest.raises(spec.SpecError):
        _edit.build_spec_write(str(book_dir), text=SPEC_TWO_CHAPTERS)


def test_a_base_that_is_not_the_texts_digest_is_a_conflict(book_dir):
    write_spec(book_dir)
    with pytest.raises(Conflict, match="changed since it was read"):
        _edit.build_spec_write(str(book_dir), text=SPEC_TWO_CHAPTERS, base="0" * 12)
    _edit.build_spec_write(
        str(book_dir),
        text=SPEC_TWO_CHAPTERS,
        base=spec.digest(spec.spec_path(book_dir).read_text("utf-8")),
    )


def test_sign_keeps_the_text_it_signed_and_a_diff_reads_it(book_dir):
    signed(book_dir)
    _edit.build_spec_write(str(book_dir), text=REWORDED)
    shown = spec_commands.build_spec_show(str(book_dir), text=True)
    assert shown["text"] == REWORDED and shown["signed"] == SPEC_TWO_CHAPTERS
    assert shown["digest"] == spec.digest(REWORDED)
    assert "-# Composable Digital Twins" in shown["diff"] and "+# Composable Twins" in shown["diff"]


def test_a_signed_outline_with_no_kept_copy_gets_one_before_its_first_edit(book_dir):
    signed(book_dir)
    _edit.signed_path(book_dir).unlink()
    _edit.build_spec_write(str(book_dir), text=REWORDED)
    assert _edit.signed_path(book_dir).read_text(encoding="utf-8") == SPEC_TWO_CHAPTERS


def test_an_edit_of_an_unsigned_outline_keeps_no_copy(book_dir):
    write_spec(book_dir)
    _edit.build_spec_write(str(book_dir), text=REWORDED)
    assert not _edit.signed_path(book_dir).exists()


def test_a_copy_that_is_not_the_recorded_digests_is_not_the_signed_text(book_dir):
    signed(book_dir)
    _edit.signed_path(book_dir).write_text("# Other\n", encoding="utf-8")
    shown = spec_commands.build_spec_show(str(book_dir), text=True)
    assert shown["signed"] is None and shown["diff"] is None


def test_show_without_text_carries_none_of_it(book_dir):
    write_spec(book_dir)
    shown = spec_commands.build_spec_show(str(book_dir))
    assert (shown["text"], shown["digest"], shown["signed"], shown["diff"]) == (None,) * 4
    assert shown["problems"] == []


def test_text_and_a_unit_together_are_refused(book_dir):
    write_spec(book_dir)
    with pytest.raises(UsageRefused):
        spec_commands.build_spec_show(str(book_dir), unit="ch-what", text=True)


def test_text_of_an_outline_that_does_not_parse_is_shown_with_its_problems(book_dir):
    write_spec(book_dir, "# Book\n\n## Part I\n")
    shown = spec_commands.build_spec_show(str(book_dir), text=True)
    assert shown["text"] == "# Book\n\n## Part I\n"
    assert shown["problems"] == spec.parse(shown["text"])["problems"]
    with pytest.raises(SpecProblems):
        spec_commands.build_spec_show(str(book_dir))


def test_an_outline_that_does_not_parse_can_be_replaced_by_one_that_does(book_dir):
    write_spec(book_dir, "# Book\n\n## Part I\n")
    assert _edit.build_spec_write(str(book_dir), text=SPEC_TWO_CHAPTERS)["state"] == "unsigned"
