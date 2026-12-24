import json
import re

import pytest

from chitragupta.cli.draft import spec as spec_cli
from chitragupta.core.draft import spec
from tests.conftest import SPEC_OUTLINE as GOOD
from tests.conftest import SPEC_TWO_CHAPTERS as TWO_CHAPTERS
from tests.conftest import edit_one_chapter, write_spec

COLON_ID = TWO_CHAPTERS.replace("{#ch-what}", "{#ch:what}")


@pytest.fixture
def book(book_dir):
    return book_dir


def test_init_writes_a_template_that_parses_and_reports_its_own_problems(book, capsys):
    assert spec_cli.main(["init", str(book)]) == 0
    parsed = spec.parse(spec.spec_path(book).read_text(encoding="utf-8"))
    assert parsed["problems"] == []
    assert parsed["title"] == "twins"
    assert "spec.md" in capsys.readouterr().out


def test_init_writes_no_title_that_repeats_the_number_latex_prints(book):
    spec_cli.main(["init", str(book)])
    units = spec.parse(spec.spec_path(book).read_text(encoding="utf-8"))["units"]
    assert {"part-i", "ch-1"} <= {entry["id"] for entry in units}
    assert not [e["title"] for e in units if re.match(r"(Part|Chapter) ([IVX]+|\d+)\b", e["title"])]


def test_init_takes_the_title_when_one_is_given(book):
    spec_cli.main(["init", str(book), "--title", "Composable Digital Twins"])
    assert spec.parse(spec.spec_path(book).read_text(encoding="utf-8"))["title"] == (
        "Composable Digital Twins"
    )


def test_init_refuses_to_overwrite_an_existing_spec(book, capsys):
    write_spec(book)
    assert spec_cli.main(["init", str(book)]) == 1
    assert "already" in capsys.readouterr().err
    assert spec.spec_path(book).read_text(encoding="utf-8") == GOOD


def test_a_book_outside_content_drafts_is_refused_by_the_cli(tmp_path, isolated_config, capsys):
    assert spec_cli.main(["init", str(tmp_path / "elsewhere")]) == 1
    assert "not under" in capsys.readouterr().err


def test_show_prints_the_outline_as_a_tree(book, capsys):
    write_spec(book)
    assert spec_cli.main(["show", str(book)]) == 0
    out = capsys.readouterr().out
    assert "Composable Digital Twins" in out
    assert "    [sec-model] The model half" in out


def test_show_of_one_unit_prints_the_slice_a_genre_skill_generates_from(book, capsys):
    write_spec(book)
    assert spec_cli.main(["show", str(book), "--unit", "sec-model"]) == 0
    out = capsys.readouterr().out
    assert "The model half" in out
    assert "Part I: Foundations > Chapter 1: What a twin is" in out
    assert "a model plus a live data link" in out
    assert "signed off: no" in out


def test_a_slice_says_so_once_the_outline_is_signed_off(book, capsys):
    write_spec(book)
    spec_cli.main(["sign", str(book)])
    capsys.readouterr()
    spec_cli.main(["show", str(book), "--unit", "sec-model"])
    assert "signed off: yes" in capsys.readouterr().out


def test_show_of_an_unknown_unit_is_refused_and_names_what_is_there(book, capsys):
    write_spec(book)
    assert spec_cli.main(["show", str(book), "--unit", "sec-nope"]) == 1
    err = capsys.readouterr().err
    assert "sec-nope" in err and "sec-model" in err


def test_show_refuses_a_spec_that_does_not_parse(book, capsys):
    write_spec(book, "# Book\n\n## Part I\n")
    assert spec_cli.main(["show", str(book)]) == 1
    assert "{#id}" in capsys.readouterr().err


def test_a_missing_spec_is_refused_by_name(book, capsys):
    assert spec_cli.main(["show", str(book)]) == 1
    err = capsys.readouterr().err
    assert "spec init" in err


def test_sign_records_the_digest_of_the_spec_it_signed(book, capsys):
    text = write_spec(book).read_text(encoding="utf-8")
    assert spec_cli.main(["sign", str(book)]) == 0
    recorded = spec.signoff_path(book).read_text(encoding="utf-8")
    assert spec.digest(text) in recorded
    assert "units: 4" in recorded
    assert "Signed off" in capsys.readouterr().out


def test_sign_counts_what_status_counts_not_units(book, capsys):
    write_spec(book)
    spec_cli.main(["sign", str(book)])
    signed = capsys.readouterr().out
    spec_cli.main(["status", str(book)])
    breakdown = capsys.readouterr().out.splitlines()[1].strip()
    assert f"Signed off {breakdown} at digest" in signed
    assert "unit(s)" not in signed


def test_sign_records_who_signed_when_told(book):
    write_spec(book)
    spec_cli.main(["sign", str(book), "--by", "Prasad Talasila"])
    assert "Prasad Talasila" in spec.signoff_path(book).read_text(encoding="utf-8")


def test_signing_the_same_spec_twice_writes_the_same_bytes(book):
    write_spec(book)
    spec_cli.main(["sign", str(book)])
    first = spec.signoff_path(book).read_text(encoding="utf-8")
    spec_cli.main(["sign", str(book)])
    assert spec.signoff_path(book).read_text(encoding="utf-8") == first


def test_sign_refuses_a_spec_that_does_not_parse(book, capsys):
    write_spec(book, "# Book\n\n## Part I\n")
    assert spec_cli.main(["sign", str(book)]) == 1
    assert not spec.signoff_path(book).exists()
    assert "{#id}" in capsys.readouterr().err


def test_status_refuses_an_outline_nobody_has_signed_off(book, capsys):
    write_spec(book)
    assert spec_cli.main(["status", str(book)]) == 1
    out = capsys.readouterr().out
    assert "not signed off" in out
    assert "1 part" in out and "1 chapter" in out and "2 sections" in out


def test_status_accepts_a_signed_outline(book, capsys):
    write_spec(book)
    spec_cli.main(["sign", str(book)])
    capsys.readouterr()
    assert spec_cli.main(["status", str(book)]) == 0
    assert "signed off" in capsys.readouterr().out


def test_status_refuses_an_outline_that_changed_after_it_was_signed(book, capsys):
    write_spec(book)
    spec_cli.main(["sign", str(book)])
    write_spec(book, GOOD + "\n#### Late addition {#sec-late}\n\nAdded after sign-off.\n")
    capsys.readouterr()
    assert spec_cli.main(["status", str(book)]) == 1
    out = capsys.readouterr().out
    assert "changed since" in out


def test_status_refuses_a_spec_that_does_not_parse(book, capsys):
    write_spec(book, "# Book\n\n## Part I\n")
    assert spec_cli.main(["status", str(book)]) == 1
    assert "{#id}" in capsys.readouterr().err


def test_a_signoff_file_nothing_wrote_a_digest_into_reads_as_unsigned(book, capsys):
    write_spec(book)
    spec.signoff_path(book).write_text("# Sign-off\n\nnothing machine-readable\n", encoding="utf-8")
    assert spec_cli.main(["status", str(book)]) == 1
    assert "not signed off" in capsys.readouterr().out


def test_sign_records_a_digest_for_every_chapter(book):
    write_spec(book, TWO_CHAPTERS)
    spec_cli.main(["sign", str(book)])
    assert spec.recorded_chapter_digests(book) == spec.chapter_digests(TWO_CHAPTERS)


def test_status_says_which_chapter_left_the_outline(book, capsys):
    write_spec(book, TWO_CHAPTERS)
    spec_cli.main(["sign", str(book)])
    write_spec(book, TWO_CHAPTERS[: TWO_CHAPTERS.index("### Chapter 2")])
    capsys.readouterr()
    assert spec_cli.main(["status", str(book)]) == 1
    assert "no longer in the outline: ch-cost" in capsys.readouterr().out


def test_status_says_so_when_the_edit_is_outside_every_chapter(book, capsys):
    write_spec(book, TWO_CHAPTERS)
    spec_cli.main(["sign", str(book)])
    write_spec(book, TWO_CHAPTERS.replace("# Composable Digital Twins", "# Composable Twins"))
    capsys.readouterr()
    assert spec_cli.main(["status", str(book)]) == 1
    assert "no chapter changed" in capsys.readouterr().out


def test_status_names_the_chapters_whose_part_changed(book, capsys):
    write_spec(book, TWO_CHAPTERS)
    spec_cli.main(["sign", str(book)])
    rebriefed = TWO_CHAPTERS.replace(
        "{#part-foundations}\n", "{#part-foundations}\n\nThe part's new brief.\n"
    )
    write_spec(book, rebriefed)
    capsys.readouterr()
    assert spec_cli.main(["status", str(book), "--json"]) == 1
    chapters = json.loads(capsys.readouterr().out)["chapters"]
    assert chapters == {"moved": [], "gone": [], "part_changed": ["ch-cost", "ch-what"]}
    assert spec_cli.main(["status", str(book)]) == 1
    out = capsys.readouterr().out
    assert "chapters whose part changed: ch-cost, ch-what\n" in out
    assert "no chapter changed" not in out


def test_status_names_no_part_change_without_a_signed_copy(book, capsys):
    write_spec(book, TWO_CHAPTERS)
    spec_cli.main(["sign", str(book)])
    (spec.spec_dir(book) / "spec.signed.md").unlink()
    write_spec(book, TWO_CHAPTERS.replace("{#part-foundations}\n", "{#part-foundations}\n\nB.\n"))
    capsys.readouterr()
    assert spec_cli.main(["status", str(book)]) == 1
    out = capsys.readouterr().out
    assert "part changed" not in out
    assert "no chapter changed" in out


def test_status_names_no_chapters_for_a_signoff_written_before_they_existed(book, capsys):
    write_spec(book, TWO_CHAPTERS)
    spec.signoff_path(book).parent.mkdir(parents=True, exist_ok=True)
    spec.signoff_path(book).write_text(
        f"# Sign-off\n\n- spec digest: `{spec.digest(TWO_CHAPTERS)}`\n", encoding="utf-8"
    )
    write_spec(book, edit_one_chapter(TWO_CHAPTERS))
    capsys.readouterr()
    assert spec_cli.main(["status", str(book)]) == 1
    out = capsys.readouterr().out
    assert "changed since sign-off" in out
    assert "chapters changed:" not in out
    assert "no chapter changed" not in out


def test_status_names_only_the_chapter_that_moved(book, capsys):
    write_spec(book, TWO_CHAPTERS)
    spec_cli.main(["sign", str(book)])
    write_spec(book, edit_one_chapter(TWO_CHAPTERS))
    capsys.readouterr()
    assert spec_cli.main(["status", str(book)]) == 1
    out = capsys.readouterr().out
    assert "ch-cost" in out
    assert "ch-what" not in out


def test_a_chapter_id_with_a_colon_is_refused_as_a_filename(book):
    write_spec(book, COLON_ID)
    assert any("ch:what" in problem for problem in spec.parse(COLON_ID)["problems"])
    assert spec_cli.main(["sign", str(book)]) == 1


def test_the_verb_is_reachable_through_the_drafting_layers_front_door(book, capsys):
    from chitragupta.cli import draft

    write_spec(book)
    assert draft.main(["spec", "show", str(book)]) == 0
    assert "Composable Digital Twins" in capsys.readouterr().out


def test_no_subcommand_is_a_malformed_invocation():
    with pytest.raises(SystemExit) as exit_info:
        spec_cli.main([])
    assert exit_info.value.code == 2
