import json
import shutil

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core.draft.new_draft._styled import init_styled
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.scope_md import recorded_card
from chitragupta.core.draft.new_draft import _create, _styled
from chitragupta.core.draft.style import learnt
from chitragupta.core.draft.dossier._argument import ArgumentFields, Objection, argument_fields
from chitragupta.core.draft.new_draft.command import build_dossier_init
from chitragupta.core.draft.dossier._outline import parse
from chitragupta.core.draft.style.learnt import StyleError
from chitragupta.core.refusals import Conflict, Refusal, UsageRefused
from tests.core.draft import test_dossier_style as styles
from tests.fixed_day import fix_every_day
from tests.kits.cards import CARD

KEYS = styles.KEYS
SPEC = styles.SPEC
draft = styles.draft
fake = styles.fake
init_fake = styles.init_fake


@pytest.fixture
def target(isolated_config):
    return config.DRAFTS_DIR / "x" / "survey.md"


def tree(root):
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*"))


def scope_text(path):
    return (dossier.dossier_dir(path) / "scope.md").read_text(encoding="utf-8")


def section(heading, brief="", claims=(), queries=()):
    return {"heading": heading, "brief": brief, "claims": list(claims), "queries": list(queries)}


def test_create_writes_title_dossier_and_topic(target):
    out = build_dossier_init(str(target), "survey", title="Twins", topic="battery health")
    assert target.read_text(encoding="utf-8") == "# Twins\n"
    steering = dossier.dossier_dir(target) / "steering.md"
    assert "- Topic: battery health" in steering.read_text(encoding="utf-8")
    assert out["draft_created"] == str(target)
    assert out["figure_conventions"] is False
    assert out["created"][0] == "survey.md"


def test_no_topic_leaves_steering_alone(target):
    build_dossier_init(str(target), "survey", title="Twins")
    steering = dossier.dossier_dir(target) / "steering.md"
    assert "Topic" not in steering.read_text(encoding="utf-8")


def test_create_tex_title_line(isolated_config):
    path = config.DRAFTS_DIR / "x" / "ch.tex"
    build_dossier_init(str(path), "thesis-chapter", title="Twins")
    assert path.read_text(encoding="utf-8") == "\\section{Twins}\n"


def test_an_empty_title_is_refused(target):
    with pytest.raises(UsageRefused, match="title"):
        build_dossier_init(str(target), "survey", title="  ")
    assert not target.exists()


def test_create_fills_scope_verbatim(target):
    scope = {
        "reader": "An engineer new to twins.",
        "covers": "Battery twins.",
        "does_not_cover": "Wind turbines.",
        "condition": "c",
        "consequence": "q2",
        "question": "q",
        "key_terms": ["a", "b"],
        "objections": [("o", "Model types")],
    }
    build_dossier_init(str(target), "survey", title="T", scope=scope)
    text = scope_text(target)
    assert "## Reader\n\n<!--" in text
    assert "-->\n\nAn engineer new to twins.\n\n## Covers\n\nBattery twins.\n\n" in text
    assert "## Does not cover\n\n<!--" in text
    assert "-->\n\nWind turbines.\n\n## Glossary" in text
    assert argument_fields(target) == ArgumentFields(
        "c", "q2", "q", ("a", "b"), (Objection("o", "Model types"),)
    )


def test_an_objection_with_an_arrow_is_refused_and_nothing_remains(target):
    scope = {"objections": [("a -> b", "S")]}
    with pytest.raises(DossierError, match="objection"):
        build_dossier_init(str(target), "survey", title="T", scope=scope)
    assert not target.exists()
    assert not dossier.dossier_dir(target).exists()


def test_blank_scope_values_change_nothing(target, monkeypatch):
    fix_every_day(monkeypatch)
    build_dossier_init(str(target), "survey", title="T")
    plain = scope_text(target)
    scope = {"condition": " ", "key_terms": [" "], "reader": " "}
    shutil.rmtree(dossier.dossier_dir(target))
    target.unlink()
    build_dossier_init(str(target), "survey", title="T", scope=scope)
    assert scope_text(target) == plain


def test_create_writes_outline_that_parses(target):
    sections = [
        section(
            "Model types", "Keep it short.", ["Twins differ.", "Models vary."], ["twin models"]
        ),
        section("Gaps", claims=["Few studies."]),
    ]
    build_dossier_init(str(target), "survey", title="T", sections=sections)
    outline = parse((dossier.dossier_dir(target) / "outline.md").read_text(encoding="utf-8"))
    assert outline.problems == []
    first = outline.sections["Model types"]
    assert (first.brief, first.claims, first.queries) == (
        "Keep it short.",
        ["Twins differ.", "Models vary."],
        ["twin models"],
    )
    assert outline.sections["Gaps"].claims == ["Few studies."]


def test_create_accepts_queries_only_section(target):
    build_dossier_init(str(target), "survey", title="T", sections=[section("S", queries=["q one"])])
    outline = parse((dossier.dossier_dir(target) / "outline.md").read_text(encoding="utf-8"))
    assert outline.problems == []
    assert outline.sections["S"].queries == ["q one"]


def test_outline_flag_alone_writes_the_template(target):
    build_dossier_init(str(target), "survey", title="T", outline=True)
    assert (
        (dossier.dossier_dir(target) / "outline.md")
        .read_text(encoding="utf-8")
        .startswith("<!-- Outline.")
    )


def test_create_refuses_empty_section(target):
    with pytest.raises(DossierError, match="nothing declared"):
        build_dossier_init(str(target), "survey", title="T", sections=[section("S")])
    assert not target.parent.exists()
    assert not dossier.dossier_dir(target).exists()


def test_create_refuses_duplicate_headings(target):
    sections = [section("S", "a"), section("S", "b")]
    with pytest.raises(DossierError, match="distinct"):
        build_dossier_init(str(target), "survey", title="T", sections=sections)


def test_create_refuses_existing_draft(target):
    target.parent.mkdir(parents=True)
    target.write_text("mine\n", encoding="utf-8")
    with pytest.raises(Conflict, match="survey.md"):
        build_dossier_init(str(target), "survey", title="T")
    assert target.read_text(encoding="utf-8") == "mine\n"


def test_create_refuses_existing_dossier(target):
    dossier.dossier_dir(target).mkdir(parents=True)
    with pytest.raises(Conflict, match="dossiers"):
        build_dossier_init(str(target), "survey", title="T")
    assert not target.exists()


def test_create_refuses_a_style_key_not_in_the_ledger_and_writes_nothing(target, init_fake):
    with pytest.raises(StyleError, match="not in the ledger"):
        build_dossier_init(str(target), "survey", title="T", style_from="not_a_paper_2020")
    assert not target.parent.exists()
    assert not dossier.dossier_dir(target).exists()


def test_create_refuses_figure_conventions_for_tutorial(isolated_config):
    path = config.DRAFTS_DIR / "x" / "tut.md"
    with pytest.raises(DossierError, match="figure conventions"):
        build_dossier_init(str(path), "tutorial", title="T", figure_conventions=True)
    assert not path.exists()


def test_create_switches_figure_conventions_on(target):
    out = build_dossier_init(str(target), "survey", title="T", figure_conventions=True)
    assert out["figure_conventions"] is True
    assert "figure-conventions.md" in out["created"]
    assert "- figure-conventions: on" in scope_text(target)


def test_create_refuses_style_for_digest(target, init_fake):
    with pytest.raises(DossierError, match="digest"):
        build_dossier_init(str(target), "digest", title="T", style_from=SPEC)
    assert not target.exists()
    assert not dossier.dossier_dir(target).exists()


def test_create_takes_several_style_sources_as_one_choice(target, init_fake):
    out = build_dossier_init(str(target), "survey", title="T", style_from=[KEYS[1], KEYS[0]])
    assert out["style"] == "citekeys (2 papers)"


def test_create_with_a_bad_source_among_several_leaves_nothing(target, init_fake):
    with pytest.raises(DossierError, match="sample_missing_2020 is not in the ledger"):
        build_dossier_init(
            str(target), "survey", title="T", style_from=[KEYS[0], "sample_missing_2020"]
        )
    assert not target.exists() and not dossier.dossier_dir(target).exists()


def test_create_refuses_both_style_from_and_style_like(target):
    with pytest.raises(UsageRefused, match="one"):
        build_dossier_init(str(target), "survey", title="T", style_from=SPEC, style_like="a/b.md")
    assert not target.exists()


def test_create_with_style_from_records_it(target, init_fake):
    out = build_dossier_init(str(target), "survey", title="T", style_from=SPEC)
    assert out["style"] == "citekeys (5 papers)"
    assert out["language_set"] == "en-GB"
    assert (dossier.dossier_dir(target) / "style.md").is_file()
    assert out["created"][0] == "survey.md"


def test_style_like_copies_another_drafts_papers(draft, target, init_fake):
    init_styled(draft, "survey", False, SPEC)
    out = build_dossier_init(str(target), "survey", title="T", style_like=str(draft))
    assert out["style"] == "citekeys (5 papers)"
    assert _create.style_spec_of(str(draft)) == ", ".join(sorted(KEYS))


def test_style_like_rechecks_every_paper(draft, target, init_fake):
    init_styled(draft, "survey", False, SPEC)
    con = ledger.connect()
    try:
        con.execute("DELETE FROM items WHERE citekey = ?", (KEYS[0],))
        con.commit()
    finally:
        con.close()
    with pytest.raises(StyleError, match="not in the ledger"):
        build_dossier_init(str(target), "survey", title="T", style_like=str(draft))
    assert not target.exists()
    assert not dossier.dossier_dir(target).exists()


def test_style_like_without_style_md_refused(draft, target, init_fake):
    dossier.init(draft, "survey")
    with pytest.raises(DossierError, match="no style.md"):
        build_dossier_init(str(target), "survey", title="T", style_like=str(draft))
    assert not target.exists()


@pytest.mark.parametrize(
    "extra",
    [
        {"topic": "t"},
        {"scope": {"reader": "r"}},
        {"sections": [section("S", "b")]},
        {"style_like": "x"},
    ],
)
def test_create_options_without_title_refused(target, extra):
    with pytest.raises(UsageRefused, match="need --title"):
        build_dossier_init(str(target), "survey", **extra)
    assert not target.exists()


def test_create_rolls_back_when_a_write_fails(target, monkeypatch):
    def boom(*_):
        raise OSError("disk full")

    monkeypatch.setattr(_create, "fill_scope", boom)
    with pytest.raises(OSError, match="disk full"):
        build_dossier_init(str(target), "survey", title="T", scope={"reader": "r"})
    assert not target.exists()
    assert not target.parent.exists()
    assert not dossier.dossier_dir(target).exists()
    assert not dossier.dossier_dir(target).parent.exists()


def test_rollback_keeps_a_parent_folder_that_already_had_other_files(isolated_config, monkeypatch):
    other = config.DRAFTS_DIR / "x" / "other.md"
    other.parent.mkdir(parents=True)
    other.write_text("# o\n", encoding="utf-8")
    path = config.DRAFTS_DIR / "x" / "survey.md"
    monkeypatch.setattr(_create, "fill_scope", lambda *_: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        build_dossier_init(str(path), "survey", title="T")
    assert tree(other.parent) == ["other.md"]


def test_language_given_wins_over_style_dialect(target, init_fake):
    out = build_dossier_init(
        str(target), "survey", title="T", style_from=SPEC, scope={"language": "en-GB"}
    )
    assert "- language: en-GB" in scope_text(target)
    assert out["language_set"] == "en-GB"


def test_language_alone_is_recorded(target):
    build_dossier_init(str(target), "survey", title="T", scope={"language": "en-IN"})
    assert "- language: en-IN" in scope_text(target)


@pytest.fixture
def new(target):
    config.READER_CARDS_DIR.mkdir(parents=True)
    (config.READER_CARDS_DIR / "ece-me.md").write_text(CARD, encoding="utf-8")
    (config.READER_CARDS_DIR / "broken.md").write_text("# Broken\n", encoding="utf-8")

    def start(**given):
        build_dossier_init(str(target), "survey", title="T", **given)
        return target

    return start


@pytest.fixture
def prepare_file(tmp_path):
    def write(scope):
        path = tmp_path / "prepare.json"
        path.write_text(json.dumps({"scope": scope}), encoding="utf-8")
        return str(path)

    return write


def test_a_new_draft_records_the_card_it_was_given(new):
    path = new(scope={"language": "en-GB", "card": "ece-me", "reader": "An engineer."})
    assert "- language: en-GB\n- card: ece-me\n" in scope_text(path)
    assert recorded_card(dossier.dossier_dir(path)) == "ece-me"
    assert "\n\nAn engineer.\n\n## Covers" in scope_text(path)


@pytest.mark.parametrize("scope", [{}, {"card": ""}, {"card": "  "}])
def test_a_new_draft_with_an_empty_card_has_no_card_line(new, scope):
    assert "- card:" not in scope_text(new(scope=scope))


@pytest.mark.parametrize("name", ["gone", "broken", "Not A Name"])
def test_a_card_that_cannot_be_used_leaves_no_draft_and_no_dossier(new, target, name):
    with pytest.raises(DossierError, match=name):
        new(scope={"card": name})
    assert not target.parent.exists()
    assert not dossier.dossier_dir(target).exists()


def test_prepare_takes_the_card_from_its_scope(new, prepare_file):
    path = new(prepare=prepare_file({"card": "ece-me"}))
    assert recorded_card(dossier.dossier_dir(path)) == "ece-me"


def test_prepare_refuses_a_card_that_cannot_be_used(new, target, prepare_file):
    with pytest.raises(UsageRefused, match="--prepare: There is no card named `gone`"):
        new(prepare=prepare_file({"card": "gone"}))
    assert not target.parent.exists()


def test_plain_init_after_create_changes_nothing(target, init_fake):
    build_dossier_init(
        str(target),
        "survey",
        title="T",
        topic="x",
        scope={"reader": "r", "key_terms": ["a"]},
        sections=[section("S", "b")],
        style_from=SPEC,
    )
    folder = dossier.dossier_dir(target)
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    out = build_dossier_init(str(target), "survey", outline=True)
    assert out["created"] == []
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before


def test_dossier_list_reports_style_source(target, init_fake):
    build_dossier_init(str(target), "survey", title="T", style_from=KEYS[0] + ", " + KEYS[1])
    other = config.DRAFTS_DIR / "y" / "survey.md"
    build_dossier_init(str(other), "survey", title="U")
    styles = {e["name"]: e["style"] for e in dossier.build_dossier_list()["dossiers"]}
    assert styles == {"x/survey": "citekeys (2 papers)", "y/survey": None}


def test_a_scope_without_a_style_line_or_file_reads_none(target):
    build_dossier_init(str(target), "survey", title="T")
    assert dossier.recorded_style(dossier.dossier_dir(target)) is None
    assert dossier.recorded_style(dossier.dossier_dir(target) / "nope") is None


def test_create_refuses_a_malformed_language_before_writing(target):
    with pytest.raises(Refusal, match="not a BCP-47 language tag"):
        build_dossier_init(str(target), "survey", title="T", scope={"language": "British English"})
    assert not target.parent.exists()
    assert not dossier.dossier_dir(target).exists()


def test_create_tex_title_escapes_latex_specials(isolated_config):
    path = config.DRAFTS_DIR / "x" / "ch.tex"
    build_dossier_init(str(path), "thesis-chapter", title="50% faster & cheaper_x")
    assert path.read_text(encoding="utf-8") == "\\section{50\\% faster \\& cheaper\\_x}\n"


def test_create_md_title_stays_verbatim(target):
    build_dossier_init(str(target), "survey", title="50% faster & cheaper_x")
    assert target.read_text(encoding="utf-8") == "# 50% faster & cheaper_x\n"


@pytest.mark.parametrize(
    ("pair", "expected"),
    [
        (("obj", ""), Objection("obj", "")),
        (("obj", "Sec"), Objection("obj", "Sec")),
    ],
)
def test_objection_round_trips_with_and_without_a_section(target, pair, expected):
    build_dossier_init(str(target), "survey", title="T", scope={"objections": [pair]})
    assert argument_fields(target).objections == (expected,)


@pytest.mark.parametrize("pair", [("", "Sec"), ("  ", ""), ("a\t->\tb", "S"), ("a  ->  b", "")])
def test_a_bad_objection_is_refused_and_nothing_remains(target, pair):
    with pytest.raises(DossierError):
        build_dossier_init(str(target), "survey", title="T", scope={"objections": [pair]})
    assert not target.parent.exists()
    assert not dossier.dossier_dir(target).exists()


def test_create_refuses_an_unparsed_style_paper_and_writes_nothing(target, init_fake):
    con = ledger.connect()
    con.execute("UPDATE items SET status = 'pending' WHERE citekey = ?", (KEYS[1],))
    con.commit()
    con.close()
    with pytest.raises(StyleError, match=f"{KEYS[1]} has no parsed text"):
        build_dossier_init(str(target), "survey", title="T", style_from=SPEC)
    assert not target.parent.exists()
    assert not dossier.dossier_dir(target).exists()


def test_a_draft_appearing_after_validation_is_a_conflict_and_left_alone(target, monkeypatch):
    real = _create._validated

    def validated(*args):
        found = real(*args)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("someone else's\n", encoding="utf-8")
        return found

    monkeypatch.setattr(_create, "_validated", validated)
    with pytest.raises(Conflict, match="already exists"):
        build_dossier_init(str(target), "survey", title="T")
    assert target.read_text(encoding="utf-8") == "someone else's\n"
    assert not dossier.dossier_dir(target).exists()


def test_a_dossier_appearing_after_validation_is_kept_and_our_draft_removed(target, monkeypatch):
    real = _create._validated

    def validated(*args):
        found = real(*args)
        theirs = dossier.dossier_dir(target)
        theirs.mkdir(parents=True)
        (theirs / "scope.md").write_text("theirs\n", encoding="utf-8")
        return found

    monkeypatch.setattr(_create, "_validated", validated)
    with pytest.raises(Conflict, match="already exists"):
        build_dossier_init(str(target), "survey", title="T")
    assert not target.exists()
    assert (dossier.dossier_dir(target) / "scope.md").read_text(encoding="utf-8") == "theirs\n"


@pytest.mark.parametrize("field", ["reader", "covers", "does_not_cover"])
@pytest.mark.parametrize(
    "value", ["fine\n## Extra", "  # H", "a <!-- b", "a --> b", "x\n###### deep"]
)
def test_a_scope_text_that_breaks_scope_md_is_refused_naming_the_field(target, field, value):
    with pytest.raises(DossierError, match=field):
        build_dossier_init(str(target), "survey", title="T", scope={field: value})
    assert not target.parent.exists()


def test_a_scope_text_with_hash_inside_a_line_is_fine(target):
    build_dossier_init(str(target), "survey", title="T", scope={"reader": "C# and #1 fans"})
    assert "C# and #1 fans" in scope_text(target)


def test_create_learns_the_style_once(target, init_fake, monkeypatch):
    calls = []
    real = learnt.learnt_from

    def counted(spec):
        calls.append(spec)
        return real(spec)

    monkeypatch.setattr(_create, "learnt_from", counted)
    monkeypatch.setattr(_styled, "learnt_from", counted)
    build_dossier_init(str(target), "survey", title="T", style_from=SPEC)
    assert calls == [SPEC]


def test_a_bad_genre_is_refused_before_a_bad_outline(target):
    empty = {"heading": "", "brief": "", "claims": [], "queries": []}
    with pytest.raises(DossierError, match="figure conventions are for survey"):
        build_dossier_init(
            str(target), "tutorial", title="T", figure_conventions=True, sections=[empty]
        )
    assert not target.exists()
    assert not dossier.dossier_dir(target).exists()


class TestTheOtherDraftOfAStem:
    @pytest.fixture
    def twins(self, isolated_config):
        markdown = config.DRAFTS_DIR / "x" / "survey.md"
        markdown.parent.mkdir(parents=True)
        markdown.write_text("# Survey\n", encoding="utf-8")
        latex = markdown.with_suffix(".tex")
        latex.write_text("\\section{Survey}\n", encoding="utf-8")
        return markdown, latex

    def test_init_on_the_second_file_is_refused_and_writes_nothing(self, twins):
        markdown, latex = twins
        build_dossier_init(str(markdown), "survey")
        scope = dossier.dossier_dir(markdown) / "scope.md"
        before = scope.read_bytes()
        (dossier.dossier_dir(markdown) / "steering.md").unlink()
        with pytest.raises(Conflict) as refused:
            build_dossier_init(str(latex), "thesis-chapter")
        assert not (dossier.dossier_dir(markdown) / "steering.md").exists()
        assert scope.read_bytes() == before
        assert "survey.md" in str(refused.value)
        assert "nothing was written" in str(refused.value).lower()

    def test_init_again_on_the_dossiers_own_draft_fills_what_is_missing(self, twins):
        markdown, latex = twins
        build_dossier_init(str(markdown), "survey")
        (dossier.dossier_dir(markdown) / "steering.md").unlink()
        assert build_dossier_init(str(markdown), "survey")["created"] == ["steering.md"]

    def test_a_thesis_chapter_inits_beside_its_rendered_preview(self, isolated_config):
        chapter = config.DRAFTS_DIR / "t" / "methods.tex"
        chapter.parent.mkdir(parents=True)
        chapter.write_text("\\section{Methods}\n", encoding="utf-8")
        preview = config.RENDERED_DIR / "t" / "methods.md"
        preview.parent.mkdir(parents=True)
        preview.write_text("# Methods\n", encoding="utf-8")
        build_dossier_init(str(chapter), "thesis-chapter")
        assert build_dossier_init(str(chapter), "thesis-chapter")["created"] == []

    @pytest.mark.parametrize("scope", [None, "# Scope\n\n- genre: survey\n"])
    def test_a_dossier_naming_no_draft_is_filled_as_before(self, twins, scope):
        markdown, latex = twins
        target = dossier.dossier_dir(latex)
        target.mkdir(parents=True)
        if scope is not None:
            (target / "scope.md").write_text(scope, encoding="utf-8")
        assert "README.md" in build_dossier_init(str(latex), "thesis-chapter")["created"]
