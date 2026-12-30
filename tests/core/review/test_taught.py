import shutil

from chitragupta.core.draft import dossier, spec, unit
from chitragupta.core.review._taught import fingerprints, moved, taught
from tests.kits.book import write_unit_glossary

BOOK_SPEC = """# Composable Twins

- solutions: none

## Part I {#part-i}

### What a twin is {#ch-one}

Chapter one.

### What a twin costs {#ch-two}

Chapter two.

### What a twin does {#ch-three}

Chapter three.

## Appendices {#appendices}

### Installing the toolchain {#app-install}

## Back matter {#back}

### Glossary {#glossary}
"""


def write_chapter(book, name, glossary=None):
    path = book / f"{name}.md"
    path.write_text(f"# {name}\n\ntext\n", encoding="utf-8")
    if glossary is not None:
        write_unit_glossary(path, glossary)
    return path


def full_book(book):
    write_chapter(book, "ch-one", "- **REST API** -- an interface over HTTP")
    write_chapter(book, "ch-two", "- **schema** -- twin as schema\n- **dose** -- an amount")
    write_chapter(book, "ch-three", "- **broker** -- a message relay")
    write_chapter(book, "app-install", "- **toolchain** -- the tools")
    return book


def test_chapter_three_is_taught_what_one_and_two_define(book):
    full_book(book)
    found = taught(book / "ch-three.md")
    assert [(t["term"], t["unit"], t["title"]) for t in found["terms"]] == [
        ("REST API", "ch-one", "What a twin is"),
        ("schema", "ch-two", "What a twin costs"),
        ("dose", "ch-two", "What a twin costs"),
    ]
    assert found["terms"][0]["definition"] == "an interface over HTTP"
    assert found["drafts"] == [str(book / "ch-one.md"), str(book / "ch-two.md")]
    assert found["book"] == str(book) and found["no_glossary"] == []


def test_the_first_chapter_and_a_draft_in_no_book_are_taught_nothing(book, isolated_config):
    full_book(book)
    first = taught(book / "ch-one.md")
    assert first["terms"] == [] and first["drafts"] == [] and first["book"] == str(book)
    alone = isolated_config.DRAFTS_DIR / "loose" / "survey.md"
    alone.parent.mkdir(parents=True)
    alone.write_text("# s\n", encoding="utf-8")
    assert taught(alone) == {
        "terms": [],
        "no_glossary": [],
        "drafts": [],
        "book": None,
        "notes": [],
    }
    outside = isolated_config.DRAFTS_DIR.parent / "elsewhere" / "a.md"
    outside.parent.mkdir(parents=True)
    outside.write_text("# a\n", encoding="utf-8")
    assert taught(outside)["book"] is None


def test_a_later_chapter_and_the_appendix_teach_nothing(book):
    full_book(book)
    assert {t["unit"] for t in taught(book / "ch-two.md")["terms"]} == {"ch-one"}
    assert {t["unit"] for t in taught(book / "ch-three.md")["terms"]} == {"ch-one", "ch-two"}
    assert "app-install" not in taught(book / "ch-three.md")["drafts"]


def test_the_appendix_is_taught_every_chapter(book):
    full_book(book)
    assert len(taught(book / "app-install.md")["terms"]) == 4


def test_an_unaccepted_chapter_teaches(book):
    full_book(book)
    assert not (spec.spec_dir(book) / "units").exists()
    assert taught(book / "ch-three.md")["terms"]


def test_a_chapter_with_no_glossary_is_named(book):
    write_chapter(book, "ch-one")
    write_chapter(book, "ch-two", "- **dose** -- an amount")
    write_chapter(book, "ch-three")
    found = taught(book / "ch-three.md")
    assert found["no_glossary"] == ["What a twin is"]
    assert [t["term"] for t in found["terms"]] == ["dose"]


def test_a_chapter_with_no_file_is_passed_over(book):
    write_chapter(book, "ch-two", "- **dose** -- an amount")
    write_chapter(book, "ch-three")
    found = taught(book / "ch-three.md")
    assert found["no_glossary"] == [] and found["drafts"] == [str(book / "ch-two.md")]


def test_a_draft_the_outline_does_not_list_is_in_no_book(book):
    write_chapter(book, "ch-extra", "- **dose** -- an amount")
    assert taught(book / "ch-extra.md")["book"] is None


def test_a_broken_outline_is_a_note(book):
    full_book(book)
    spec.spec_path(book).write_text(BOOK_SPEC + "\n#### Twice {#ch-one}\n", encoding="utf-8")
    found = taught(book / "ch-three.md")
    assert found["book"] is None and found["terms"] == []
    assert len(found["notes"]) == 1 and "does not parse" in found["notes"][0]


def test_a_term_two_units_define_is_kept_twice(book):
    write_chapter(book, "ch-one", "- **dose** -- an amount")
    write_chapter(book, "ch-two", "- **Dose** -- a measured amount")
    write_chapter(book, "ch-three")
    found = taught(book / "ch-three.md")
    assert [t["unit"] for t in found["terms"]] == ["ch-one", "ch-two"]
    assert list(fingerprints(found)) == ["dose"]


def test_a_fingerprint_follows_unit_and_definition_in_book_order(book):
    write_chapter(book, "ch-one", "- **dose** -- an amount")
    write_chapter(book, "ch-two", "- **cap** -- a limit")
    write_chapter(book, "ch-three")
    before = fingerprints(taught(book / "ch-three.md"))
    assert set(before) == {"dose", "cap"} and before["dose"] != before["cap"]
    write_chapter(book, "ch-one", "- **dose** -- a different amount")
    after = fingerprints(taught(book / "ch-three.md"))
    assert after["dose"] != before["dose"] and after["cap"] == before["cap"]


def test_only_a_lost_or_changed_term_counts_as_moved():
    was = {"rest api": "a", "dose": "b"}
    assert not moved(was, {**was, "cap": "c"})
    assert moved(was, {"dose": "b"}) and moved(was, {**was, "dose": "x"})


def test_a_scope_that_is_not_utf8_is_a_note_and_the_others_still_teach(book):
    full_book(book)
    scope = dossier.dossier_dir(book / "ch-one.md") / "scope.md"
    scope.write_bytes(b"## Glossary\n\n- **x** -- \xff\xfe\n")
    found = taught(book / "ch-three.md")
    assert [t["unit"] for t in found["terms"]] == ["ch-two", "ch-two"]
    assert found["drafts"] == [str(book / "ch-one.md"), str(book / "ch-two.md")]
    assert found["no_glossary"] == []
    assert len(found["notes"]) == 1 and "What a twin is" in found["notes"][0]


def test_a_dossier_that_is_a_symlink_out_is_a_note(book, tmp_path):
    full_book(book)
    folder = dossier.dossier_dir(book / "ch-one.md")
    elsewhere = tmp_path / "elsewhere"
    shutil.move(str(folder), str(elsewhere))
    folder.symlink_to(elsewhere, target_is_directory=True)
    found = taught(book / "ch-three.md")
    assert {t["unit"] for t in found["terms"]} == {"ch-two"}
    assert found["drafts"] == [str(book / "ch-one.md"), str(book / "ch-two.md")]
    assert found["no_glossary"] == []
    assert len(found["notes"]) == 1 and "What a twin is" in found["notes"][0]


def test_a_chapter_file_that_is_a_symlink_out_is_a_note_and_not_a_draft(book, tmp_path):
    full_book(book)
    target = tmp_path / "outside.md"
    target.write_text("# outside\n", encoding="utf-8")
    (book / "ch-one.md").unlink()
    (book / "ch-one.md").symlink_to(target)
    found = taught(book / "ch-three.md")
    assert {t["unit"] for t in found["terms"]} == {"ch-two"}
    assert found["drafts"] == [str(book / "ch-two.md")] and found["no_glossary"] == []
    assert len(found["notes"]) == 1 and "What a twin is" in found["notes"][0]


def test_a_spec_that_is_not_utf8_is_a_note(book):
    full_book(book)
    spec.spec_path(book).write_bytes(b"# Twins\n\n## Part \xff\xfe\n")
    found = taught(book / "ch-three.md")
    assert found["book"] is None and found["terms"] == []
    assert len(found["notes"]) == 1 and "outline" in found["notes"][0]


def test_a_spec_that_cannot_be_read_is_a_note(book, monkeypatch):
    full_book(book)

    def refuse(*_):
        raise PermissionError("denied")

    monkeypatch.setattr(unit, "acceptance_units", refuse)
    found = taught(book / "ch-three.md")
    assert found["book"] is None and "denied" in found["notes"][0]
