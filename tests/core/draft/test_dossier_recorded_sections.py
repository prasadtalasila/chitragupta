from pathlib import Path

import pytest

from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier._brief import build_dossier_brief
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.refusals import NotFound
from tests.kits.draft import fill_dossier, TWO_BLOCKS

FERKO, TALASILA = "ferko_architecting_2022", "talasila_composable_2025"
TWICE = (
    "sections.md has 2 rows for this section, and the papers of only one of them are read. "
    "Merge them."
)


def recorded(draft, **options):
    found = build_dossier_sections(str(draft), **options)["recorded"]
    return [(each["title"], each["note"]) for each in found]


def test_it_is_what_sections_md_holds_and_not_the_drafts_headings(dossier_draft):
    rows = f"| 1. Old name | `{FERKO}` |\n| a \\| b | |\n"
    fill_dossier(dossier_draft, evidence=TWO_BLOCKS, sections_rows=rows)
    assert recorded(dossier_draft) == [("1. Old name", None), ("a | b", None)]
    for title, _ in recorded(dossier_draft):
        assert build_dossier_brief(str(dossier_draft), section=title)["section"] == title


def test_a_repeated_section_comes_once_with_what_is_read_of_it(dossier_draft):
    rows = f"| Results | `{FERKO}` |\n| Method | |\n| Results | `{TALASILA}` |\n"
    fill_dossier(dossier_draft, evidence=TWO_BLOCKS, sections_rows=rows)
    assert recorded(dossier_draft) == [("Results", TWICE), ("Method", None)]
    blocks = build_dossier_brief(str(dossier_draft), section="Results")["blocks"]
    assert [block["citekey"] for block in blocks] == [TALASILA]


def test_names_that_differ_in_case_alone_are_one_section(dossier_draft):
    rows = f"| Results | `{FERKO}` |\n| results | `{TALASILA}` |\n| | `{FERKO}` |\n"
    fill_dossier(dossier_draft, evidence=TWO_BLOCKS, sections_rows=rows)
    assert recorded(dossier_draft) == [("Results", TWICE)]


def test_an_empty_or_absent_file_holds_none(dossier_draft):
    assert recorded(dossier_draft) == []
    fill_dossier(dossier_draft)
    assert recorded(dossier_draft) == []


def test_a_file_that_is_not_utf8_leaves_the_headings_and_a_note(dossier_draft):
    fill_dossier(dossier_draft)
    held = dossier.dossier_dir(dossier_draft) / "sections.md"
    held.write_bytes(b"| Caf\xe9 | |\n")
    found = build_dossier_sections(str(dossier_draft))
    assert [each["title"] for each in found["sections"]] == ["A survey", "1. First", "2. Second"]
    assert found["recorded"] == []
    assert len(found["notes"]) == 1
    assert "sections.md is not UTF-8 text" in found["notes"][0]


def test_a_file_that_cannot_be_read_leaves_the_headings_and_a_note(dossier_draft, monkeypatch):
    def refuse(_dossier):
        raise OSError("the disk is gone")

    monkeypatch.setattr("chitragupta.core.draft.dossier._sections.recorded_sections", refuse)
    found = build_dossier_sections(str(dossier_draft))
    assert (len(found["sections"]), found["notes"]) == (3, ["the disk is gone"])


def test_a_write_replaces_a_file_that_is_not_utf8(dossier_draft):
    fill_dossier(dossier_draft)
    (dossier.dossier_dir(dossier_draft) / "sections.md").write_bytes(b"| Caf\xe9 | |\n")
    found = build_dossier_sections(str(dossier_draft), citekeys=True, write=True)
    assert (len(found["recorded"]), found["notes"]) == (3, [])


def test_after_a_write_it_is_what_was_written(dossier_draft):
    dossier.init(dossier_draft, "survey")
    titles = [title for title, _ in recorded(dossier_draft, citekeys=True, write=True)]
    assert titles == ["A survey", "1. First", "2. Second"]


def test_a_file_with_no_dossier_of_its_own_place_holds_none(isolated_config, tmp_path):
    path = Path(tmp_path / "loose.md")
    path.write_text("# A\n", encoding="utf-8")
    assert recorded(path) == []


@pytest.mark.parametrize("title", ["1. First", "2. Second"])
def test_a_heading_sections_md_lacks_is_refused(dossier_draft, title):
    fill_dossier(dossier_draft, sections_rows="| Other | |\n")
    with pytest.raises(NotFound, match="No section matching"):
        build_dossier_brief(str(dossier_draft), section=title)
