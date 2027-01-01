import itertools

import pytest

from chitragupta.core.draft import dossier, scope_md, scope_sections
from chitragupta.core.draft.dossier import (
    _card,
    _draft_fingerprint,
    _figure_conventions,
    _language,
    _stage,
    scope_fill,
)
from chitragupta.core.draft.style import style_line
from chitragupta.core.draft.dossier._argument import argument_fields
from chitragupta.core.draft.dossier._scope_read import filled_fields
from chitragupta.core.refusals import Conflict
from chitragupta.core.text_digest import digest

SECTIONS = "## Reader\n\nA student.\n\n## Covers\n\n"

READERS = {
    "genre": (scope_md.recorded_genre, "survey", "survey"),
    "style": (scope_md.recorded_style, "x (3 papers)", "x (3 papers)"),
    "stage": (_stage.stage_of, "skeleton", "skeleton"),
    "collection": (scope_md.recorded_collection, "robotics", "robotics"),
    "corpus": (scope_md.recorded_corpus, "5 citekeys, digest `ab12`", (5, "ab12")),
}

VALUES = {
    "genre": ("survey", "digest"),
    "language": ("fr-FR", "not settled -- a tag (`en-GB`)"),
    "style": ("x (3 papers)", "y (2 papers)"),
    "stage": ("revised", "soon"),
    "draft digest": ("`0123456789ab`", "not recorded"),
    "figure-conventions": ("off", "maybe"),
    "card": ("cs", ""),
}
SHAPES = {
    "absent": "",
    "at the margin": "- {k}: {v}\n",
    "indented": "  - {k}: {v}\n",
    "no space": "-{k}:{v}\n",
    "wide": "-  {k}:  {v}  \n",
    "empty": "- {k}:\n",
    "placeholder": "- {k}: {w}\n",
    "twice": "- {k}: {w}\n- {k}: {v}\n",
    "indented first": "  - {k}: {w}\n- {k}: {v}\n",
    "in a comment": "<!--\n- {k}: {v}\n-->\n",
    "a heading in a comment": "<!--\n## Old\n-->\n- {k}: {v}\n",
}
SETTERS = {
    "language": (
        lambda draft: _language.set_language(draft, "en-US"),
        lambda draft: scope_md.language_of(draft) == "en-US",
    ),
    "style": (
        lambda draft: style_line.record_style(draft, "- style: NEW"),
        lambda draft: scope_md.recorded_style(dossier.dossier_dir(draft)) == "NEW",
    ),
    "figure-conventions": (
        lambda draft: _figure_conventions.switch_on(draft, "survey"),
        lambda draft: scope_md.recorded(dossier.dossier_dir(draft), "figure-conventions") == "on",
    ),
    "stage": (
        lambda draft: _stage.set_stage(dossier.dossier_dir(draft), "draft"),
        lambda draft: _stage.stage_of(dossier.dossier_dir(draft)) == "draft",
    ),
    "card": (
        lambda draft: _card.set_card(draft, "ece-me"),
        lambda draft: scope_md.recorded_card(dossier.dossier_dir(draft)) == "ece-me",
    ),
    "draft digest": (
        _draft_fingerprint.stamp,
        lambda draft: (
            scope_md.recorded_draft_digest(dossier.dossier_dir(draft))
            == digest(draft.read_text("utf-8"))
        ),
    ),
}


@pytest.fixture
def draft(drafts_survey):
    dossier.init(drafts_survey, "survey")
    return drafts_survey


def path_of(draft):
    return dossier.dossier_dir(draft) / "scope.md"


def put(draft, text):
    path_of(draft).write_bytes(text.encode("utf-8"))


def scopes(key):
    whole = itertools.product(
        ("# Scope\n\n", "# Scope: twins\n\n", ""),
        SHAPES.values(),
        ("absent", "at the margin", "indented"),
        ("", f"\n{SECTIONS}", f"\n{SECTIONS}- {key}: the author's own\n"),
        ("\n", "\r\n", "\r"),
        ("", "﻿"),
    )
    for title, shape, others, sections, ending, bom in whole:
        lines = "".join(
            (shape if name == key else SHAPES[others]).format(k=name, v=value, w=other)
            for name, (value, other) in VALUES.items()
        )
        yield bom + f"{title}{lines}{sections}".replace("\n", ending)


@pytest.mark.parametrize("key", SETTERS)
def test_what_a_setter_writes_is_read_back(draft, key):
    write, given_back = SETTERS[key]
    lost = []
    for text in scopes(key):
        put(draft, text)
        write(draft)
        if not given_back(draft):
            lost.append(text)
    assert not lost, (len(lost), lost[0])


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
@pytest.mark.parametrize("key", SETTERS)
def test_a_value_recorded_below_an_older_one_is_read_back(draft, key, ending):
    write, given_back = SETTERS[key]
    write(draft)
    value = scope_md.value_in(path_of(draft).read_text(encoding="utf-8"), key)
    put(draft, f"# Scope\n\n  - {key}: old\n- {key}: {value}\n".replace("\n", ending))
    write(draft)
    assert given_back(draft)


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
@pytest.mark.parametrize("key", SETTERS)
def test_a_value_already_recorded_and_read_changes_no_byte(draft, key, ending):
    write, given_back = SETTERS[key]
    put(draft, f"# Scope: twins\n\n- collection: x\n\n{SECTIONS}".replace("\n", ending))
    write(draft)
    held = path_of(draft).read_bytes()
    assert f"- {key}: ".encode() in held and given_back(draft)
    write(draft)
    assert path_of(draft).read_bytes() == held


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_a_language_with_no_genre_line_and_another_title_joins_the_header(draft, ending):
    text = "# Scope: dt-survey\n\n- collection: (whole corpus)\n\n## Reader\n"
    put(draft, text.replace("\n", ending))
    _language.build_dossier_set_language(str(draft), "en-GB")
    after = text.replace("\n\n## Reader", "\n\n- language: en-GB\n\n## Reader")
    assert path_of(draft).read_bytes() == after.replace("\n", ending).encode()
    assert scope_md.language_of(draft) == "en-GB"


@pytest.mark.parametrize("key", ["language", "style"])
def test_a_change_of_the_first_line_keeps_the_rest_of_a_file_of_lone_carriage_returns(draft, key):
    put(draft, f"- {key}: old\r- question: why?\r\r## Reader\r\rA student.\r")
    SETTERS[key][0](draft)
    assert b"\r- question: why?\r\r## Reader\r\rA student.\r" in path_of(draft).read_bytes()


@pytest.mark.parametrize("key", READERS)
def test_a_bullet_below_the_first_heading_is_not_a_setting(draft, key):
    read, written, value = READERS[key]
    folder = dossier.dossier_dir(draft)
    put(draft, f"# Scope\n\n- {key}: {written}\n\n{SECTIONS}")
    assert read(folder) == value
    put(draft, f"# Scope\n\n{SECTIONS}- {key}: {written}\n")
    assert not read(folder)


def test_a_language_below_the_first_heading_is_not_the_drafts(draft):
    put(draft, f"# Scope\n\n{SECTIONS}- language: en-GB\n")
    assert scope_md.language_of(draft) is None


def test_a_draft_named_below_the_first_heading_does_not_own_the_dossier(draft):
    put(draft, f"# Scope\n\n- draft: other.md\n\n{SECTIONS}")
    with pytest.raises(Conflict, match="is the dossier of other.md"):
        scope_md.require_own_dossier(draft)
    put(draft, f"# Scope\n\n{SECTIONS}- draft: other.md\n")
    scope_md.require_own_dossier(draft)


def test_a_stamp_below_the_first_heading_is_still_the_baseline(draft):
    put(draft, "# Scope\n\n## Glossary\n\n- **T** -- a thing.\n- draft digest: `0123456789ab`\n")
    assert scope_md.recorded_draft_digest(dossier.dossier_dir(draft)) == "0123456789ab"


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_a_filled_scope_is_read_back_with_its_line_ends(draft, ending):
    path = path_of(draft)
    path.write_bytes(path.read_text(encoding="utf-8").replace("\n", ending).encode("utf-8"))
    scope_fill.fill_scope(
        draft,
        {
            "reader": "An engineer.",
            "covers": "Twins.",
            "does_not_cover": "Cost.",
            "condition": "a twin drifts",
            "consequence": "nobody trusts it",
            "question": "how soon?",
            "key_terms": ["drift", "shadow"],
            "objections": [("latency", "Limits")],
        },
    )
    raw, text = path.read_bytes(), path.read_text(encoding="utf-8")
    assert raw.count(b"\r\n") == (raw.count(b"\n") if ending == "\r\n" else 0)
    given = [
        scope_sections.section_text(text, name) for name in ("Reader", "Covers", "Does not cover")
    ]
    assert given == ["An engineer.", "Twins.", "Cost."]
    found = argument_fields(draft)
    assert found[:4] == ("a twin drifts", "nobody trusts it", "how soon?", ("drift", "shadow"))
    assert [tuple(one) for one in found.objections] == [("latency", "Limits")]


def test_a_fill_is_refused_when_the_file_changed_meanwhile(draft, monkeypatch):
    real = scope_fill.section_rows

    def then_edit(*args):
        put(draft, "# Scope\n\nby hand\n")
        return real(*args)

    monkeypatch.setattr(scope_fill, "section_rows", then_edit)
    with pytest.raises(Conflict, match="changed while this command ran"):
        scope_fill.fill_scope(draft, {"reader": "An engineer."})
    assert path_of(draft).read_text(encoding="utf-8") == "# Scope\n\nby hand\n"


@pytest.mark.parametrize("space", [" ", "\t", "  "])
def test_a_space_after_a_heading_does_not_change_what_it_is(draft, space):
    text = f"## Reader{space}\n\nA student.\n\n## Covers{space}\n\nTwins.\n"
    assert scope_sections.section_text(text, "Reader") == "A student."
    assert {"reader", "covers"} <= filled_fields(text, draft)


def test_a_code_block_left_open_hides_no_later_section():
    text = "## Reader\n\nx\n```\ny\n\n## Covers\n\nAll.\n~~~\n\n## Does not cover\n\nCost.\n"
    given = [
        scope_sections.section_text(text, name) for name in ("Reader", "Covers", "Does not cover")
    ]
    assert given == ["x\n```\ny", "All.\n~~~", "Cost."]


def test_a_heading_in_a_closed_code_block_is_no_section():
    text = "```\n## Covers\n```\n\n```\n"
    assert scope_sections.section_text(text, "Covers") == ""
    assert scope_sections.left_open(text, "Covers") == 5


def test_a_longer_heading_is_another_section():
    assert scope_sections.section_text("## Reader notes\n\nA student.\n", "Reader") == ""


@pytest.mark.parametrize(
    ("read", "lines"),
    [
        (scope_md.recorded_collection, "- collection:\n- draft: survey.md\n"),
        (scope_md.recorded_collection, "- collection:  \n\nrobotics\n"),
        (scope_md.recorded_corpus, "- corpus:\n5 citekeys, digest `ab12`\n"),
        (scope_md.recorded_corpus, "- corpus: 5\ncitekeys, digest\n`ab12`\n"),
        (scope_md.recorded_corpus, "-\ncorpus: 5 citekeys, digest `ab12`\n"),
        (scope_md.recorded_draft_digest, "-\ndraft digest: `0123456789ab`\n"),
    ],
)
def test_a_value_is_never_taken_from_the_next_line(draft, read, lines):
    put(draft, f"# Scope\n\n{lines}\n{SECTIONS}")
    assert not read(dossier.dossier_dir(draft))
