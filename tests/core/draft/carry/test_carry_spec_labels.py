import pytest

from chitragupta.core import config
from chitragupta.core.draft.carry import labels, spec_edit
from chitragupta.core.draft.spec import parse
from tests.core.draft.test_registry import REFERENCES

SPEC = """# A Book

## Part I {#part-one}

### First {#ch-first}

Brief.

#### Alpha {#sec-alpha}

Alpha brief.

### Second {#ch-second}

Brief.

#### Beta {#sec-beta}

Beta brief.
"""


def _ids(text):
    return [entry["id"] for entry in parse(text)["units"]]


def test_a_section_is_declared_after_the_last_section_of_its_chapter():
    text = spec_edit.declared(SPEC, "ch-first", ["3. Gamma"], "content/drafts/x/s.md")
    assert _ids(text) == [
        "part-one",
        "ch-first",
        "sec-alpha",
        "sec-gamma",
        "ch-second",
        "sec-beta",
    ]
    assert "#### Gamma {#sec-gamma}\n\nCarried in from content/drafts/x/s.md.\n" in text
    assert text.index("sec-gamma") < text.index("ch-second")


def test_a_section_is_declared_at_the_end_of_the_last_chapter():
    text = spec_edit.declared(SPEC, "ch-second", ["Gamma"], "s.md")
    assert _ids(text)[-1] == "sec-gamma"
    assert text.endswith("Carried in from s.md.\n")


def test_an_unknown_chapter_or_no_titles_changes_nothing():
    assert spec_edit.declared(SPEC, "ch-missing", ["Gamma"], "s.md") == SPEC
    assert spec_edit.declared(SPEC, "ch-first", [], "s.md") == SPEC


def test_a_section_id_is_the_first_free_slug():
    assert spec_edit.slug("Alpha", {"sec-alpha"}) == "sec-alpha-2"
    assert spec_edit.slug("Alpha", {"sec-alpha", "sec-alpha-2"}) == "sec-alpha-3"
    assert spec_edit.slug("!!!", set()) == "sec-section"


def test_two_sections_of_one_title_get_two_ids():
    text = spec_edit.declared(SPEC, "ch-first", ["Gamma", "Gamma"], "s.md")
    assert "sec-gamma" in _ids(text) and "sec-gamma-2" in _ids(text)


def test_a_label_clash_renames_the_definition_and_every_reference_kind():
    text = "A {#fig:a}, \\label{tab:b}\n\nSee [x](#fig:a), \\ref{fig:a}, \\cref{other, fig:a}.\n"
    renamed, notes = labels.unique(text, {"fig:a", "tab:b"})
    assert renamed == (
        "A {#fig:a-2}, \\label{tab:b-2}\n\nSee [x](#fig:a-2), \\ref{fig:a-2}, "
        "\\cref{other,fig:a-2}.\n"
    )
    assert len(notes) == 2


@pytest.mark.parametrize("star", ["", "*"])
@pytest.mark.parametrize("command", REFERENCES)
def test_a_rename_follows_every_latex_reference_command(command, star):
    text = f"\\label{{eq:a}} \\{command}{star}{{eq:a}} \\{command}{star}{{eq:ab}}\n"
    renamed, _ = labels.unique(text, {"eq:a"}, latex=True)
    assert renamed == (
        f"\\label{{eq:a-2}} \\{command}{star}{{eq:a-2}} \\{command}{star}{{eq:ab}}\n"
    )


def test_a_rename_skips_suffixes_the_book_or_the_text_already_has():
    text = "A {#fig:a} and {#fig:a-2}\n"
    renamed, _ = labels.unique(text, {"fig:a", "fig:a-3"})
    assert "{#fig:a-4}" in renamed and "{#fig:a-2}" in renamed


def test_a_label_nobody_holds_is_left_alone():
    assert labels.unique("A {#fig:a}\n", {"fig:z"}) == ("A {#fig:a}\n", [])


def test_the_labels_a_target_holds_outside_a_book_are_its_own(tmp_path):
    target = config.DRAFTS_DIR / "loose.md"
    assert labels.taken(target, "x {#fig:a} \\label{tab:b}") == {"fig:a", "tab:b"}


def test_a_label_shown_in_fenced_code_is_neither_defined_nor_renamed():
    text = "## One {#sec-one}\n\n```markdown\nSee {#sec-one} and [x](#sec-one), {#sec-two}\n```\n"
    renamed, notes = labels.unique(text, {"sec-one", "sec-two"})
    assert renamed == (
        "## One {#sec-one-2}\n\n```markdown\nSee {#sec-one} and [x](#sec-one), {#sec-two}\n```\n"
    )
    assert notes == ["The carried label `sec-one` is `sec-one-2`: `sec-one` is defined already."]


def test_a_label_the_target_shows_only_in_code_is_not_taken(tmp_path):
    target = config.DRAFTS_DIR / "loose.md"
    assert labels.taken(target, "x {#fig:a}\n\n```\n{#fig:b}\n```\n") == {"fig:a"}
