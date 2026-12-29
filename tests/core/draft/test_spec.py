import pytest

from chitragupta.core.draft import spec
from tests.kits.book import (
    edit_one_chapter,
    SPEC_OUTLINE as GOOD,
    SPEC_TWO_CHAPTERS as TWO_CHAPTERS,
    write_spec,
)


@pytest.fixture
def book(book_dir):
    return book_dir


def test_a_spec_mirrors_its_book_directory_under_content_specs(book, isolated_config):
    assert spec.spec_path(book) == isolated_config.SPECS_DIR / "twins" / "spec.md"
    assert spec.signoff_path(book) == isolated_config.SPECS_DIR / "twins" / "signoff.md"


def test_a_book_outside_content_drafts_is_refused(isolated_config, tmp_path):
    with pytest.raises(spec.SpecError, match="not under"):
        spec.spec_dir(tmp_path / "elsewhere")


def test_a_symlinked_topic_directory_that_leaves_content_specs_is_refused(
    book, isolated_config, tmp_path
):
    outside = tmp_path / "outside"
    outside.mkdir()
    isolated_config.SPECS_DIR.mkdir(parents=True)
    (isolated_config.SPECS_DIR / "twins").symlink_to(outside)
    with pytest.raises(spec.SpecError, match="outside"):
        spec.spec_dir(book)


def test_parsing_reads_the_title_and_every_unit_in_order():
    parsed = spec.parse(GOOD)
    assert parsed["title"] == "Composable Digital Twins"
    assert parsed["problems"] == []
    assert [(u["id"], u["kind"]) for u in parsed["units"]] == [
        ("part-foundations", "part"),
        ("ch-what", "chapter"),
        ("sec-model", "section"),
        ("sec-data", "section"),
    ]


def test_a_unit_carries_its_brief_and_its_ancestors():
    section = spec.parse(GOOD)["units"][2]
    assert section["title"] == "The model half"
    assert section["brief"] == "Establish that a twin is a model plus a live data link."
    assert section["ancestors"] == ["part-foundations", "ch-what"]


def test_a_heading_inside_latex_verbatim_opens_no_chapter():
    shown = "\n\\begin{verbatim}\n### Shown {#ch-shown}\n\\end{verbatim}\n\n### Next {#ch-next}\n"
    ids = [entry["id"] for entry in spec.parse(GOOD + shown)["units"]]
    assert "ch-next" in ids and "ch-shown" not in ids


def test_a_hash_inside_a_fenced_block_is_not_a_heading():
    fenced = GOOD + "\n```python\n# not a heading\n```\n"
    parsed = spec.parse(fenced)
    assert parsed["problems"] == []
    assert len(parsed["units"]) == 4


def test_prose_before_the_first_heading_belongs_to_no_unit():
    parsed = spec.parse("A note to the reader.\n\n" + GOOD)
    assert parsed["problems"] == []
    assert all("note to the reader" not in unit["brief"] for unit in parsed["units"])


def test_a_heading_without_an_id_is_a_problem():
    problems = spec.parse("# Book\n\n## Part I\n")["problems"]
    assert any("{#id}" in problem and "Part I" in problem for problem in problems)


def test_a_repeated_id_is_a_problem():
    text = "# B\n\n## P {#same}\n\n## Q {#same}\n"
    assert any("same" in problem for problem in spec.parse(text)["problems"])


def test_a_level_skipped_on_the_way_down_is_a_problem():
    text = "# B\n\n## P {#p}\n\n#### S {#s}\n"
    problems = spec.parse(text)["problems"]
    assert any("chapter" in problem for problem in problems)


def test_a_heading_deeper_than_a_section_is_a_problem():
    text = "# B\n\n## P {#p}\n\n### C {#c}\n\n#### S {#s}\n\n##### T {#t}\n"
    assert any("deeper" in problem for problem in spec.parse(text)["problems"])


def test_a_second_book_title_is_a_problem():
    assert any("title" in p for p in spec.parse("# One\n\n# Two\n")["problems"])


def test_a_spec_with_no_title_is_a_problem():
    assert any("title" in p for p in spec.parse("## P {#p}\n")["problems"])


def test_a_spec_with_no_units_is_a_problem():
    assert any("no units" in p for p in spec.parse("# Book\n")["problems"])


def test_the_digest_is_twelve_hex_characters_over_the_spec_text():
    first = spec.digest(GOOD)
    assert len(first) == 12 and first == spec.digest(GOOD)
    assert first != spec.digest(GOOD + "\n")


def test_a_chapter_digest_is_taken_over_that_chapter_alone():
    digests = spec.chapter_digests(TWO_CHAPTERS)
    assert sorted(digests) == ["ch-cost", "ch-what"]
    after = spec.chapter_digests(edit_one_chapter(TWO_CHAPTERS))
    assert after["ch-cost"] != digests["ch-cost"]
    assert after["ch-what"] == digests["ch-what"]


def test_a_signoff_without_chapter_lines_records_nothing_per_chapter(book):
    write_spec(book, TWO_CHAPTERS)
    spec.signoff_path(book).write_text(
        f"# Sign-off\n\n- spec digest: `{spec.digest(TWO_CHAPTERS)}`\n", encoding="utf-8"
    )
    assert spec.recorded_chapter_digests(book) == {}


def test_a_part_after_the_last_chapter_closes_that_chapters_span():
    digests = spec.chapter_digests(TWO_CHAPTERS + "\n## Part II: Later {#part-later}\n")
    assert sorted(digests) == ["ch-cost", "ch-what"]
    assert digests["ch-what"] == spec.chapter_digests(TWO_CHAPTERS)["ch-what"]


FENCED_CHAPTER = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-foundations}

### Chapter 1: What a twin is {#ch-what}

#### The model half {#sec-model}

Establish that a twin is a model plus a live data link, in this shape:

```text
### Chapter 1: not a heading
model + live link
```
"""


def test_an_edit_inside_a_fenced_block_moves_its_chapters_digest():
    before = spec.chapter_digests(FENCED_CHAPTER)
    after = spec.chapter_digests(FENCED_CHAPTER.replace("model + live link", "model + a link"))
    assert before["ch-what"] != after["ch-what"]


def test_a_heading_inside_a_fence_still_does_not_open_a_chapter():
    assert sorted(spec.chapter_digests(FENCED_CHAPTER)) == ["ch-what"]


def test_a_hand_written_chapter_line_without_backticks_is_still_read(book):
    write_spec(book, TWO_CHAPTERS)
    digests = spec.chapter_digests(TWO_CHAPTERS)
    spec.signoff_path(book).write_text(
        "# Sign-off\n\n"
        f"- spec digest: `{spec.digest(TWO_CHAPTERS)}`\n\n"
        f"- chapter ch-what: {digests['ch-what']}\n",
        encoding="utf-8",
    )
    assert spec.recorded_chapter_digests(book) == {"ch-what": digests["ch-what"]}


HOSTILE_IDS = [
    "..",
    ".",
    "../x",
    "/abs",
    "a/b",
    "a/../../b",
    "a\\b",
    "C:\\x",
    "C:x",
    "con",
    "trailing.",
    "ctrl\x01x",
]


@pytest.mark.parametrize("hostile", HOSTILE_IDS)
def test_an_id_that_cannot_be_a_filename_is_named_as_a_problem(hostile):
    text = GOOD.replace("{#sec-model}", "{#" + hostile + "}")
    problems = spec.parse(text)["problems"]
    assert any(f"`{hostile}`" in problem for problem in problems), problems


def test_a_refused_id_contributes_no_unit_but_the_rest_of_the_spec_still_parses():
    parsed = spec.parse(GOOD.replace("{#sec-model}", "{#../x}"))
    assert [unit["id"] for unit in parsed["units"]] == [
        "part-foundations",
        "ch-what",
        "sec-data",
    ]
