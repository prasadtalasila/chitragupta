import json
import shutil
import subprocess
from pathlib import Path

import pytest

from chitragupta.core import programs
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style import (
    check as style_check,
    notes as style_notes,
    profile as style_profile,
)
from chitragupta.core.draft.dossier._init_styled import init_styled
from chitragupta.core.draft.dossier import (
    _style,
    _style_doc,
    _style_scope,
    _style_sources,
    recorded_style,
)
from chitragupta.core.draft.dossier._style import (
    Row,
    StyleDoc,
    StyleError,
    aggregate,
    parse,
    render,
    resolve_papers,
    table_conflicts,
)
from chitragupta.core.draft.dossier._init_style import build_dossier_init
from chitragupta.core.draft.dossier._style_observed import conflicts_of, observed_patterns
from chitragupta.core.draft.dossier._style_scope import source_line
from chitragupta.core.draft.style.profile import FEATURES, Block, Measures, ProfileValeMissing
from chitragupta.core.refusals import UsageRefused
from tests._ledger_items import add_item

vale_only = pytest.mark.skipif(shutil.which("vale") is None, reason="vale not installed")

KEYS = [
    "sample_dt_overview_2024",
    "sample_dt_sync_2023",
    "sample_dt_factory_2022",
    "sample_ml_anomaly_2023",
    "sample_std_interop_2021",
]
SPEC = ", ".join(KEYS)
MEASURES = {
    KEYS[0]: Measures(18.7, 0.08, 38, 2, "sentence", {}, {}),
    KEYS[1]: Measures(19.2, 0.11, 41, 3, "sentence", {}, {}),
    KEYS[2]: Measures(21.0, 0.12, 44, 3, "sentence", {}, {}),
    KEYS[3]: Measures(22.8, 0.17, 47, 4, "title", {}, {}),
    KEYS[4]: Measures(24.1, 0.21, 52, 4, None, {}, {}),
}


def scoped(draft):
    scope = dossier.dossier_dir(draft) / "scope.md"
    scope.parent.mkdir(parents=True, exist_ok=True)
    if not scope.exists():
        scope.write_text(
            "# Scope\n\n- genre: survey\n- language: not settled\n- created: 2026-08-14\n",
            encoding="utf-8",
        )


def remeasure(draft, spec):
    scoped(draft)
    return _style.remeasure(draft, spec)


def build_dossier_style(draft, **kwargs):
    scoped(Path(draft))
    return _style.build_dossier_style(draft, **kwargs)


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(style_profile, "paper_blocks", lambda con, key: key)
    monkeypatch.setattr(style_profile, "measure", lambda key: MEASURES[key])
    monkeypatch.setattr(programs, "resolve_program", lambda name: "/bin/vale")
    monkeypatch.setattr(
        _style,
        "_run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "vale version 3.26.0\n", ""),
    )


@pytest.fixture
def draft(dossier_draft):
    for key in KEYS:
        add_item(key)
    return dossier_draft


def row(rows, feature):
    return next(r for r in rows if r.feature == feature)


def written(draft):
    return (dossier.dossier_dir(draft) / "style.md").read_text(encoding="utf-8")


def test_the_same_papers_give_byte_identical_style_md(draft, fake):
    first = remeasure(draft, SPEC)[0].read_bytes()
    second = remeasure(draft, SPEC)[0].read_bytes()
    assert first == second


def test_style_md_has_the_layout_of_the_spec(draft, fake):
    remeasure(draft, SPEC)
    text = written(draft)
    assert text.startswith(
        "# Style learnt from example papers\n\n"
        "- source: citekeys (5 papers)\n"
        f"- papers: {', '.join(sorted(KEYS))}\n"
        "- measured-with: Vale 3.26.0, vendored detectors\n\n## Measured\n\n"
        "Written by `dossier style --from`. Edit `low`/`high` to move a range;\n"
        "`values` keeps what was measured.\n\n"
        "| feature | low | high | papers | values | repair |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
        "| avg-sentence-words | 18.7 | 24.1 | 5 | 18.7, 19.2, 21.0, 22.8, 24.1 | guidance |\n"
        "| passive-share | 0.08 | 0.21 | 5 | 0.08, 0.11, 0.12, 0.17, 0.21 | guidance |\n"
        "| longest-sentence-words | 38 | 52 | 5 | 38, 41, 44, 47, 52 | guidance |\n"
        "| we-per-paragraph-max | 2 | 4 | 5 | 2, 3, 3, 4, 4 | review |\n"
        "| heading-case | - | - | 4 | sentence x3, title x1 | edit |\n\n## Observed\n\n"
    )
    assert "intro-ends-in-contributions" not in text
    assert text.count("found-by: table") == 3


def test_fewer_than_three_papers_leave_the_range_open():
    rows = aggregate({k: MEASURES[k] for k in KEYS[:2]})
    assert row(rows, "avg-sentence-words").low == "-"
    assert row(rows, "avg-sentence-words").high == "-"
    assert row(rows, "avg-sentence-words").values == "18.7, 19.2"
    assert row(rows, "heading-case").low == "-"


def test_aggregate_orders_values_and_takes_the_extremes():
    rows = aggregate({k: MEASURES[k] for k in reversed(KEYS)})
    assert [r.feature for r in rows] == list(FEATURES)
    assert [r.repair for r in rows] == ["guidance", "guidance", "guidance", "review", "edit"]
    assert row(rows, "avg-sentence-words") == Row(
        "avg-sentence-words", "18.7", "24.1", 5, "18.7, 19.2, 21.0, 22.8, 24.1", "guidance"
    )
    assert row(rows, "passive-share").values == "0.08, 0.11, 0.12, 0.17, 0.21"
    assert row(rows, "longest-sentence-words").high == "52"
    assert row(rows, "heading-case").papers == 4


def test_heading_case_is_targeted_only_when_every_paper_agrees():
    same = {k: Measures(1.0, 0.1, 3, 1, "sentence", {}, {}) for k in KEYS[:3]}
    assert row(aggregate(same), "heading-case") == Row(
        "heading-case", "sentence", "sentence", 3, "sentence x3", "edit"
    )
    none = {k: Measures(1.0, 0.1, 3, 1, None, {}, {}) for k in KEYS[:3]}
    assert row(aggregate(none), "heading-case") == Row("heading-case", "-", "-", 0, "-", "edit")
    empty = {k: Measures(None, None, None, None, None, {}, {}) for k in KEYS[:3]}
    assert row(aggregate(empty), "avg-sentence-words") == Row(
        "avg-sentence-words", "-", "-", 0, "-", "guidance"
    )


def test_remeasure_keeps_observed_and_skill_conflicts_and_reports_hand_edits(draft, fake):
    remeasure(draft, SPEC)
    path = dossier.dossier_dir(draft) / "style.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "| avg-sentence-words | 18.7 | 24.1 |", "| avg-sentence-words | 15.0 | 30.0 |"
    )
    text = text.replace("| heading-case | - | - |", "| heading-case | sentence | sentence |")
    text = text.replace(
        "<!-- Written by the drafting skill",
        "- Opens on a problem. seen-in: a, b\n<!-- Written by the drafting skill",
    )
    text += (
        "- pattern: related work in date order\n"
        "  standard: §11, synthesis by theme\n"
        "  found-by: skill\n"
    )
    lines = [ln for ln in text.splitlines() if not ln.startswith("| we-per-paragraph-max")]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    _, notices = remeasure(draft, SPEC)
    assert len(notices) == 2
    assert notices[0].startswith("avg-sentence-words: kept your low 15.0 and high 30.0")
    assert "this run measured 18.7 to 24.1" in notices[0]
    assert notices[1].startswith("heading-case: kept your low sentence and high sentence")
    after = parse(written(draft))
    assert row(after.rows, "avg-sentence-words").low == "15.0"
    assert row(after.rows, "avg-sentence-words").values == "18.7, 19.2, 21.0, 22.8, 24.1"
    assert row(after.rows, "we-per-paragraph-max").low == "2"
    assert "- Opens on a problem. seen-in: a, b" in after.observed
    assert after.conflicts[-1] == {
        "pattern": "related work in date order",
        "standard": "§11, synthesis by theme",
        "found-by": "skill",
    }
    assert [c["found-by"] for c in after.conflicts].count("table") == 3


def test_an_untouched_style_md_reports_nothing(draft, fake):
    remeasure(draft, SPEC)
    assert remeasure(draft, SPEC)[1] == []


def test_a_collection_spec_resolves_through_the_ledger(draft, fake):
    con = ledger.connect()
    con.execute("INSERT INTO collection_names VALUES ('my-se-papers', 'My SE papers')")
    con.execute(
        "UPDATE items SET collections = '[\"my-se-papers\"]' WHERE citekey IN (?, ?, ?)", KEYS[:3]
    )
    con.commit()
    con.close()
    for spec in ('collection "My SE papers"', "collection My SE papers"):
        remeasure(draft, spec)
        doc = parse(written(draft))
        assert doc.source == 'collection "My SE papers"'
        assert doc.papers == sorted(KEYS[:3])
    assert '- source: collection "My SE papers" (3 papers)' in written(draft)


def test_an_unknown_collection_exits_2_and_an_empty_one_refuses(draft, fake):
    con = ledger.connect()
    con.execute("INSERT INTO collection_names VALUES ('empty', 'Empty')")
    con.commit()
    con.close()
    with pytest.raises(UsageRefused, match="no collection 'Nope'"):
        remeasure(draft, 'collection "Nope"')
    with pytest.raises(StyleError, match="names no papers"):
        remeasure(draft, 'collection "Empty"')


def test_an_unknown_key_refuses_and_names_it(draft, fake):
    with pytest.raises(StyleError, match="not_a_paper_2020 is not in the ledger"):
        remeasure(draft, f"{KEYS[0]}, not_a_paper_2020")
    assert not (dossier.dossier_dir(draft) / "style.md").exists()


def test_an_unsafe_key_refuses_and_names_it(draft, fake):
    with pytest.raises(StyleError, match=r"'bad/key'.*cannot be an example paper"):
        remeasure(draft, f"{KEYS[0]}, bad/key")


def test_an_unparsed_key_refuses_and_names_it(draft, fake):
    con = ledger.connect()
    con.execute("UPDATE items SET status = 'pending' WHERE citekey = ?", (KEYS[1],))
    con.commit()
    con.close()
    with pytest.raises(StyleError, match=f"{KEYS[1]} has no parsed text"):
        remeasure(draft, SPEC)


def test_an_empty_list_refuses(draft, fake):
    with pytest.raises(StyleError, match="names no papers"):
        remeasure(draft, " , ,")


def test_duplicate_and_spaced_keys_are_normalised(draft, fake):
    with ledger.reading() as con:
        label, keys = resolve_papers(con, f" {KEYS[2]} ,{KEYS[0]},  {KEYS[2]} ,")
    assert (label, keys) == ("citekeys", [KEYS[2], KEYS[0]])


def test_vale_missing_refuses_rather_than_writing_a_partial_table(draft, fake, monkeypatch):
    def missing(blocks):
        raise ProfileValeMissing("vale is not on PATH")

    monkeypatch.setattr(style_profile, "measure", missing)
    with pytest.raises(StyleError, match="vale is not on PATH"):
        remeasure(draft, SPEC)
    assert not (dossier.dossier_dir(draft) / "style.md").exists()


def test_vale_vanishing_before_the_version_is_read_refuses(draft, fake, monkeypatch):
    monkeypatch.setattr(programs, "resolve_program", lambda name: None)
    with pytest.raises(StyleError, match="vale is not on PATH"):
        remeasure(draft, SPEC)


def test_an_unreadable_version_is_written_as_unknown(draft, fake, monkeypatch):
    monkeypatch.setattr(
        _style, "_run", lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "garbled", "")
    )
    remeasure(draft, SPEC)
    assert "- measured-with: Vale unknown, vendored detectors" in written(draft)


def test_table_conflicts_list_the_three_section_nine_features(draft):
    rows = aggregate(MEASURES)
    assert table_conflicts(rows) == [
        {
            "feature": "avg-sentence-words",
            "standard": "§9, sentence length is not checked mechanically",
            "found-by": "table",
        },
        {
            "feature": "passive-share",
            "standard": "§9, whether a passive is justified is a judgement",
            "found-by": "table",
        },
        {
            "feature": "longest-sentence-words",
            "standard": "§9, sentence length is not checked mechanically",
            "found-by": "table",
        },
    ]


def test_parse_round_trips_render():
    doc = StyleDoc(
        'collection "X"',
        ["a_1", "b_2"],
        aggregate(MEASURES),
        "- one. seen-in: a_1, b_2",
        [
            {"feature": "passive-share", "standard": "s", "found-by": "table"},
            {"pattern": "p", "standard": "t", "found-by": "skill"},
        ],
        "Vale 3.26.0, vendored detectors",
    )
    assert parse(render(doc)) == doc
    assert render(parse(render(doc))) == render(doc)


def test_a_source_without_a_count_is_kept_as_written():
    text = render(StyleDoc("x", ["a"], [], "o", [], "m")).replace(" (1 papers)", "")
    assert parse(text).source == "x"


@pytest.mark.parametrize(
    "edit, message",
    [
        (lambda t: t.replace("## Observed", "## Seen"), "no `## Observed` section"),
        (lambda t: t.replace("- papers: ", "- papers "), "line 4: expected `- key: value`"),
        (lambda t: t.replace("- papers: ", "- members: "), "no `- papers:` line"),
        (lambda t: t.replace("| feature | low", "| name | low"), "no `feature | low"),
        (lambda t: t.replace("| 5 |", "| five |", 1), "line 14: not a Measured table row"),
        (lambda t: t.replace("| 5 |", "|", 1), "line 14: not a Measured table row"),
        (lambda t: t + "stray\n", "line 37: expected a conflict field"),
        (lambda t: t + "- other: x\n", "expected a conflict field"),
        (lambda t: t.replace("- feature: avg", "  standard: avg", 1), "expected a conflict field"),
        (lambda t: t.replace("- feature: avg", "- feature avg", 1), "expected a conflict field"),
    ],
)
def test_parse_refuses_a_style_md_it_cannot_read_and_names_the_line(edit, message):
    text = render(
        StyleDoc("x", ["a"], aggregate(MEASURES), "o", table_conflicts(aggregate(MEASURES)), "m")
    )
    with pytest.raises(StyleError, match=message):
        parse(edit(text))


def test_a_style_md_that_no_longer_parses_stops_a_remeasure(draft, fake):
    remeasure(draft, SPEC)
    path = dossier.dossier_dir(draft) / "style.md"
    path.write_text("broken\n", encoding="utf-8")
    with pytest.raises(StyleError, match="no `## Measured` section"):
        remeasure(draft, SPEC)
    assert path.read_text(encoding="utf-8") == "broken\n"


def test_an_unreadable_old_value_is_ignored_when_judging_a_hand_edit():
    row_ = Row("avg-sentence-words", "-", "-", 3, "18.7, abc, 19.2", "guidance")
    assert _style_doc.derived_bounds(row_) == ("-", "-")
    many = Row("heading-case", "-", "-", 4, "sentence x2, title x2", "edit")
    assert _style_doc.derived_bounds(many) == ("-", "-")


def test_build_dossier_style_reports_what_it_wrote(draft, fake):
    payload = build_dossier_style(str(draft), from_spec=SPEC)
    assert payload["verb"] == "draft dossier style"
    assert payload["source"] == "citekeys (5 papers)"
    assert payload["papers"] == sorted(KEYS)
    assert payload["edited"] == []
    assert payload["path"].endswith("style.md")
    assert payload["rows"][0]["feature"] == "avg-sentence-words"


def test_build_dossier_style_needs_a_spec(draft):
    with pytest.raises(StyleError, match="Pass --from"):
        build_dossier_style(str(draft))


@vale_only
def test_the_real_chain_measures_a_parsed_paper(draft):
    add_item(KEYS[0], parsed_text="We build a twin. The model is trained by us.\n\nIt works.\n")
    doc = parse(remeasure(draft, KEYS[0])[0].read_text(encoding="utf-8"))
    assert doc.papers == [KEYS[0]]
    assert doc.measured_with.startswith("Vale 3.")
    assert row(doc.rows, "longest-sentence-words").values != "-"


@pytest.fixture
def init_fake(draft, fake, monkeypatch):
    seen = []

    def blocks(con, key):
        return [Block("heading", "H", 1), Block("paragraph", f"text of {key}", 2)]

    def counts(text):
        seen.append(text)
        return {"en-GB": 1, "en-US": 5}

    monkeypatch.setattr(style_profile, "paper_blocks", blocks)
    monkeypatch.setattr(style_profile, "measure", lambda blocks_: MEASURES[KEYS[0]])
    monkeypatch.setattr(style_check, "dialect_counts", counts)
    return seen


def scope_of(draft):
    return (dossier.dossier_dir(draft) / "scope.md").read_text(encoding="utf-8")


def test_a_digest_with_style_from_refuses_before_writing_anything(draft, init_fake):
    with pytest.raises(dossier.DossierError, match="digest"):
        init_styled(draft, "digest", False, SPEC)
    assert not dossier.dossier_dir(draft).exists()


def test_init_style_from_writes_style_md_the_scope_line_and_the_dialect(draft, init_fake):
    written_files = init_styled(draft, "survey", False, SPEC)[0]
    assert "style.md" in [path.name for path in written_files]
    assert parse(written(draft)).papers == sorted(KEYS)
    scope = scope_of(draft)
    assert "- style: citekeys (5 papers)\n- draft:" in scope
    assert scope.index("- language: en-GB") < scope.index("- style:")
    assert init_fake == [
        "\n\n".join(f"text of {key}" for key in sorted(KEYS)),
    ]


def test_init_style_from_a_collection_names_it_in_the_scope_line(draft, init_fake):
    con = ledger.connect()
    con.execute("INSERT INTO collection_names VALUES ('my-se-papers', 'My SE papers')")
    con.execute(
        "UPDATE items SET collections = '[\"my-se-papers\"]' WHERE citekey IN (?, ?, ?)", KEYS[:3]
    )
    con.commit()
    con.close()
    init_styled(draft, "survey", False, 'collection "My SE papers"')
    assert '- style: collection "My SE papers" (3 papers)\n' in scope_of(draft)


def test_a_declared_language_is_left_alone(draft, init_fake):
    dossier.init(draft, "survey")
    dossier.set_language(draft, "en-IN")
    payload = build_dossier_init(str(draft), "survey", style_from=SPEC)
    assert "- language: en-IN\n- style:" in scope_of(draft)
    assert payload["language_set"] is None
    assert payload["style"] == "citekeys (5 papers)"


def test_a_dialect_tie_leaves_the_language_unset(draft, init_fake, monkeypatch):
    monkeypatch.setattr(style_check, "dialect_counts", lambda text: {"en-GB": 2, "en-US": 2})
    payload = build_dossier_init(str(draft), "survey", style_from=SPEC)
    assert payload["language_set"] is None
    assert "- language: not settled" in scope_of(draft)
    assert "- style: citekeys (5 papers)" in scope_of(draft)


def test_init_twice_keeps_style_md_and_the_single_scope_line(draft, init_fake, monkeypatch):
    init_styled(draft, "survey", False, SPEC)
    path = dossier.dossier_dir(draft) / "style.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace("## Observed\n", "## Observed\n\nhand note\n", 1),
        encoding="utf-8",
    )
    monkeypatch.setattr(_style, "remeasure", pytest.fail)
    payload = build_dossier_init(str(draft), "survey", style_from=SPEC)
    assert payload["created"] == []
    assert payload["style"] == "citekeys (5 papers)"
    assert "hand note" in path.read_text(encoding="utf-8")
    assert scope_of(draft).count("- style:") == 1


def test_init_style_from_other_papers_records_the_kept_files_source(draft, init_fake):
    init_styled(draft, "survey", False, SPEC)
    payload = build_dossier_init(str(draft), "survey", style_from=KEYS[0])
    assert payload["style"] == "citekeys (5 papers)"
    assert "- style: citekeys (5 papers)" in scope_of(draft)
    assert KEYS[0] not in scope_of(draft).split("- style:")[1].splitlines()[0]


def test_init_style_from_over_an_unparsable_style_md_refuses_before_writing(draft, init_fake):
    folder = dossier.dossier_dir(draft)
    folder.mkdir(parents=True)
    (folder / "style.md").write_text("broken\n", encoding="utf-8")
    with pytest.raises(StyleError, match="delete style.md and re-run"):
        build_dossier_init(str(draft), "survey", style_from=SPEC)
    assert not (folder / "scope.md").exists()


def test_init_without_style_from_changes_nothing_new(draft, init_fake):
    payload = build_dossier_init(str(draft), "survey")
    assert (payload["style"], payload["language_set"]) == (None, None)
    assert not (dossier.dossier_dir(draft) / "style.md").exists()
    assert "- style:" not in scope_of(draft)


def test_init_style_from_with_vale_missing_at_the_dialect_step_refuses(
    draft, init_fake, monkeypatch
):
    def missing(text):
        raise style_check.MissingBinary("vale is not on PATH")

    monkeypatch.setattr(style_check, "dialect_counts", missing)
    with pytest.raises(StyleError, match="vale is not on PATH"):
        init_styled(draft, "survey", False, SPEC)
    assert not dossier.dossier_dir(draft).exists()


def test_init_style_from_an_unknown_key_refuses(draft, init_fake):
    with pytest.raises(StyleError, match="not_a_paper_2020 is not in the ledger"):
        init_styled(draft, "survey", False, "not_a_paper_2020")
    assert not dossier.dossier_dir(draft).exists()


def test_init_style_from_an_unsafe_key_refuses_before_writing(draft, init_fake):
    with pytest.raises(StyleError, match="bad/key"):
        init_styled(draft, "survey", False, f"{KEYS[0]}, bad/key")
    assert not dossier.dossier_dir(draft).exists()


@vale_only
def test_the_real_dialect_count_reads_stdin():
    counts = style_check.dialect_counts("The colour of the organisation is grey.\n")
    assert counts["en-US"] > counts["en-GB"]
    assert style_check.dialect_of(counts) == ("en-GB", counts)
    assert style_check.dialect_of({"en-GB": 1, "en-US": 1}) is None


PAPER_TEXT = (
    "Clock drift between the physical asset and its twin grows slowly until the "
    "synchronisation loop corrects it with a fresh sensor reading."
)


@pytest.fixture
def checked(draft, fake):
    from chitragupta.core import config

    add_item(KEYS[0], PAPER_TEXT)
    add_item(KEYS[1], "Second paper text, entirely different words here.")
    con = ledger.connect()
    con.execute("UPDATE items SET pdf_hash = 'h' WHERE parsed_path IS NOT NULL")
    con.commit()
    con.close()
    remeasure(draft, SPEC)
    return draft, config


def test_check_reports_a_planted_run_and_each_note_state(checked):
    draft, config = checked
    target = dossier.dossier_dir(draft) / "style.md"
    planted = "the physical asset and its twin grows slowly until the synchronisation"
    target.write_text(
        target.read_text(encoding="utf-8").replace(
            "## Observed\n", f"## Observed\n\nSentences like {planted} loop.\n", 1
        ),
        encoding="utf-8",
    )
    with ledger.reading() as con:
        style_notes.write(con, KEYS[0], "Plain declaratives.")
        style_notes.write(con, KEYS[1], "Hedged claims.")
    config.PARSED_DIR.joinpath(f"{KEYS[1]}.txt").write_text("changed", encoding="utf-8")
    before = target.read_bytes()
    result = _style.check(draft)
    assert result["notes"][KEYS[0]] == "fresh"
    assert result["notes"][KEYS[1]] == "stale"
    assert {result["notes"][key] for key in KEYS[2:]} == {"missing"}
    assert list(result["copied"]) == [KEYS[0]]
    assert result["copied"][KEYS[0]][0].startswith("the physical asset and its twin")
    assert target.read_bytes() == before


def test_check_reports_a_note_in_the_old_folder_as_fresh(checked):
    draft, config = checked
    with ledger.reading() as con:
        path = style_notes.write(con, KEYS[0], "Plain declaratives.")
    old = config.CONTENT_DIR / "style-notes" / path.name
    old.parent.mkdir()
    path.rename(old)
    states = _style.check(draft)["notes"]
    assert states[KEYS[0]] == "fresh"
    assert {states[key] for key in KEYS[1:]} == {"missing"}


def test_a_new_style_md_names_the_notes_folder_and_an_old_comment_still_parses(draft, fake):
    remeasure(draft, SPEC)
    path = dossier.dossier_dir(draft) / "style.md"
    text = path.read_text(encoding="utf-8")
    assert "from `content/style/citekeys/`. " in text
    older = text.replace("content/style/citekeys/", "content/style-notes/")
    path.write_text(older, encoding="utf-8")
    assert _style_doc.read_doc(path)[1].papers == parse(text).papers == sorted(KEYS)
    remeasure(draft, SPEC)
    assert "content/style-notes/" in path.read_text(encoding="utf-8")


def test_check_with_nothing_copied_finds_no_runs(checked):
    draft, _ = checked
    assert _style.check(draft)["copied"] == {}


def test_check_without_a_style_md_refuses(draft):
    with pytest.raises(StyleError, match="does not exist"):
        _style.check(draft)


def test_the_builder_in_check_mode_reports_and_writes_nothing(checked):
    draft, _ = checked
    target = dossier.dossier_dir(draft) / "style.md"
    before = target.read_bytes()
    payload = build_dossier_style(str(draft), check=True)
    assert payload["check"] is True
    assert payload["edited"] == []
    assert payload["papers"] == sorted(KEYS)
    assert set(payload["note_states"]) == set(KEYS)
    assert target.read_bytes() == before


def test_the_builder_in_measure_mode_reports_empty_findings(draft, fake):
    payload = build_dossier_style(str(draft), from_spec=SPEC)
    assert (payload["check"], payload["copied"], payload["note_states"]) == (False, {}, {})


def test_from_and_check_together_refuse(draft):
    with pytest.raises(StyleError, match="not both"):
        build_dossier_style(str(draft), from_spec=SPEC, check=True)


def test_dossier_style_from_replaces_the_scope_style_line(draft, init_fake):
    init_styled(draft, "survey", False, KEYS[0])
    assert "- style: citekeys (1 papers)" in scope_of(draft)
    build_dossier_style(str(draft), from_spec=SPEC)
    scope = scope_of(draft)
    assert scope.count("- style:") == 1
    assert "- style: citekeys (5 papers)" in scope


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (
            "- genre: s\n- language: en-GB\n- draft: x\n",
            "- genre: s\n- language: en-GB\n- style: L\n- draft: x\n",
        ),
        (
            "- genre: s\n- draft: x\n\n## Reader\n",
            "- genre: s\n- draft: x\n- style: L\n\n## Reader\n",
        ),
        ("- genre: s", "- genre: s\n- style: L\n"),
        ("no bullets here\n", "no bullets here\n- style: L\n"),
        ("", "- style: L\n"),
        ("- style: old\n- draft: x\n", "- style: L\n- draft: x\n"),
    ],
)
def test_record_style_replaces_inserts_or_appends(draft, before, after):
    folder = dossier.dossier_dir(draft)
    folder.mkdir(parents=True)
    (folder / "scope.md").write_text(f"# Scope\n\n{before}", encoding="utf-8")
    _style_scope.record_style(draft, "- style: L")
    assert (folder / "scope.md").read_text(encoding="utf-8") == f"# Scope\n\n{after}"


def test_remeasure_without_a_scope_md_refuses_and_writes_nothing(draft, fake):
    with pytest.raises(StyleError, match="dossier init"):
        _style.remeasure(draft, SPEC)
    assert not dossier.dossier_dir(draft).exists()


def test_a_style_md_that_no_longer_parses_says_how_to_recover(draft, fake):
    remeasure(draft, SPEC)
    path = dossier.dossier_dir(draft) / "style.md"
    path.write_text("broken\n", encoding="utf-8")
    with pytest.raises(StyleError, match="delete style.md and re-run `dossier style --from`"):
        remeasure(draft, SPEC)
    with pytest.raises(StyleError, match="delete style.md"):
        _style.check(draft)


def test_a_style_md_that_is_not_utf8_says_so_and_how_to_recover(draft, fake):
    remeasure(draft, SPEC)
    path = dossier.dossier_dir(draft) / "style.md"
    path.write_bytes(b"\xff\xfe")
    with pytest.raises(StyleError, match="not valid UTF-8.*delete style.md"):
        remeasure(draft, SPEC)


def test_an_empty_from_is_no_from(draft):
    with pytest.raises(StyleError, match="Pass --from"):
        build_dossier_style(str(draft), from_spec="")


def test_an_empty_from_with_check_is_a_check(checked):
    draft, _ = checked
    assert build_dossier_style(str(draft), from_spec="", check=True)["check"] is True


TWINS = 'collection "Digital twins"'
FIELD = 'collection "Field studies"'
TWIN_KEYS = KEYS[:3]
FIELD_KEYS = [KEYS[0], KEYS[3]]
PAPER = KEYS[4]
ODD = 'Trust, "care" and cost'


def shelve(slug, name, keys):
    con = ledger.connect()
    con.execute("INSERT INTO collection_names VALUES (?, ?)", (slug, name))
    for key in keys:
        (held,) = con.execute("SELECT collections FROM items WHERE citekey = ?", (key,)).fetchone()
        slugs = [*(json.loads(held) if held else []), slug]
        con.execute("UPDATE items SET collections = ? WHERE citekey = ?", (json.dumps(slugs), key))
    con.commit()
    con.close()


@pytest.fixture
def shelves(draft):
    shelve("digital-twins", "Digital twins", TWIN_KEYS)
    shelve("field-studies", "Field studies", FIELD_KEYS)
    return draft


def resolved(specs):
    with ledger.reading() as con:
        return resolve_papers(con, specs)


def from_specs(draft, specs):
    scoped(Path(draft))
    return _style.build_dossier_style(str(draft), from_spec=specs)


def test_two_collections_and_a_paper_are_measured_once_each(shelves):
    label, keys = resolved([TWINS, FIELD, PAPER])
    assert label == 'collection "Digital twins", collection "Field studies" and 1 paper'
    assert keys == sorted(KEYS)


@pytest.mark.parametrize(
    ("specs", "label"),
    [
        ([TWINS, FIELD], 'collection "Digital twins" and collection "Field studies"'),
        ([TWINS, PAPER], 'collection "Digital twins" and 1 paper'),
        ([f"{KEYS[3]},{PAPER}", TWINS, PAPER], 'collection "Digital twins" and 2 papers'),
        ([KEYS[0], KEYS[1]], "citekeys"),
        ([TWINS, 'collection "digital-twins"'], 'collection "Digital twins"'),
    ],
)
def test_a_mix_names_its_collections_and_counts_its_papers(shelves, specs, label):
    assert resolved(specs)[0] == label


def test_three_collections_are_joined_with_commas_and_and(shelves):
    shelve("odd", ODD, [PAPER])
    label = resolved([TWINS, FIELD, f'collection "{ODD}"'])[0]
    assert label.startswith(f"{TWINS}, {FIELD} and collection ")


@pytest.mark.parametrize("wrap", [str, lambda spec: [spec]])
def test_one_spec_reads_as_it_did(shelves, wrap):
    assert resolved(wrap(TWINS)) == (TWINS, sorted(TWIN_KEYS))
    assert resolved(wrap(SPEC)) == ("citekeys", sorted(KEYS))
    with pytest.raises(StyleError, match=r"^' , ,' names no papers to measure\.$"):
        resolved(wrap(" , ,"))


def test_one_spec_writes_the_same_bytes_as_a_list_of_it(shelves, fake):
    from_specs(shelves, SPEC)
    alone = written(shelves)
    from_specs(shelves, [SPEC])
    assert written(shelves) == alone
    assert "- source: citekeys (5 papers)\n- papers:" in alone
    assert "chosen-singly" not in alone


def test_an_unknown_collection_among_several_is_named(shelves, fake):
    with pytest.raises(UsageRefused) as refused:
        from_specs(
            shelves, [TWINS, 'collection "Nope"', 'collection "Nor this"', "sample_missing_2020"]
        )
    said = str(refused.value)
    assert "no collection 'Nope'" in said and "no collection 'Nor this'" in said
    assert "sample_missing_2020 is not in the ledger" in said
    assert not (dossier.dossier_dir(shelves) / "style.md").exists()


def test_every_bad_paper_among_several_is_named(shelves):
    con = ledger.connect()
    con.execute("UPDATE items SET status = 'pending' WHERE citekey IN (?, ?)", KEYS[:2])
    con.commit()
    con.close()
    with pytest.raises(StyleError) as refused:
        resolved([TWINS, "sample_missing_2021, sample_missing_2020", "bad/key", ","])
    lines = str(refused.value).splitlines()
    assert lines[0] == "',' names no papers to measure."
    assert lines[1].startswith("'bad/key' cannot be an example paper")
    assert lines[2].startswith(
        "sample_missing_2020, sample_missing_2021 are not in the ledger -- run `"
    )
    assert lines[3].startswith(f"{KEYS[0]}, {KEYS[1]} have no parsed text yet -- run `")


def test_an_ambiguous_collection_among_several_is_named(shelves):
    shelve("digital-twins-1", "Digital twins", [PAPER])
    with pytest.raises(UsageRefused, match="'Digital twins' names 2 collections"):
        resolved([FIELD, TWINS])


def test_no_spec_at_all_names_no_papers(shelves):
    with pytest.raises(StyleError, match="names no papers"):
        resolved([])


NAMES = [
    "Digital twins",
    ODD,
    'A", collection "B',
    'A" and 1 paper',
    "back\\slash",
    'two\\\\ and \\"',
    'ends in "',
    "x (5 papers)",
    "Standards # 2",
]


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("others", [[], ["Field studies"]])
@pytest.mark.parametrize("count", [0, 1, 4])
def test_the_source_line_is_read_back(shelves, name, others, count):
    label = _style_sources.label_of([name, *others], count)
    doc = StyleDoc(label, ["a", "b"], [], "o", [], "m")
    scoped(shelves)
    _style.record_style(shelves, f"- style: {source_line(doc)}")
    assert parse(render(doc)).source == label
    assert recorded_style(dossier.dossier_dir(shelves)) == f"{label} (2 papers)"
    assert _style_sources.read_back(label) == ([name, *others], count)


def test_one_collection_is_escaped_only_when_its_label_would_read_as_a_mix():
    assert _style_sources.label_of([ODD], 0) == f'collection "{ODD}"'
    assert _style_sources.label_of(['A", collection "B'], 0) == r'collection "A\", collection \"B"'


def test_a_line_break_in_a_collection_name_never_breaks_style_md():
    assert _style_sources.label_of(["a b"], 0) == 'collection "a b"'


def test_the_payload_says_what_was_chosen(shelves, fake):
    payload = from_specs(shelves, [TWINS, FIELD, f"{KEYS[0]},{PAPER}"])
    assert payload["source"] == f"{TWINS}, {FIELD} and 2 papers (5 papers)"
    assert payload["chosen"] == {
        "collections": [
            {"name": "Digital twins", "slug": "digital-twins"},
            {"name": "Field studies", "slug": "field-studies"},
        ],
        "papers": [KEYS[0], PAPER],
    }
    assert f"- chosen-singly: {KEYS[0]}, {PAPER}\n" in written(shelves)
    assert _style.build_dossier_style(str(shelves), check=True)["chosen"] == payload["chosen"]


def test_the_payload_of_one_choice(shelves, fake):
    assert from_specs(shelves, SPEC)["chosen"] == {"collections": [], "papers": sorted(KEYS)}
    assert from_specs(shelves, TWINS)["chosen"] == {
        "collections": [{"name": "Digital twins", "slug": "digital-twins"}],
        "papers": [],
    }


def edited(draft, old, new):
    path = dossier.dossier_dir(draft) / "style.md"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


@pytest.mark.parametrize("line", ["", "- chosen-singly: sample_missing_2020\n"])
def test_a_file_that_does_not_say_which_papers_were_single_says_so(shelves, fake, line):
    from_specs(shelves, [TWINS, PAPER])
    edited(shelves, f"- chosen-singly: {PAPER}\n", line)
    chosen = _style.build_dossier_style(str(shelves), check=True)["chosen"]
    assert chosen["papers"] is None
    assert [c["name"] for c in chosen["collections"]] == ["Digital twins"]


def test_a_source_of_another_shape_and_a_collection_that_went_are_not_guessed(
    shelves,
    fake,
):
    from_specs(shelves, TWINS)
    edited(shelves, "Digital twins", "Gone")
    chosen = _style.build_dossier_style(str(shelves), check=True)["chosen"]
    assert chosen == {"collections": [{"name": "Gone", "slug": None}], "papers": []}
    edited(shelves, 'collection "Gone"', "my favourites")
    chosen = _style.build_dossier_style(str(shelves), check=True)["chosen"]
    assert chosen == {"collections": [], "papers": None}


def test_check_reads_the_agents_patterns_and_the_conflicts(shelves, fake):
    from_specs(shelves, SPEC)
    assert _style.build_dossier_style(str(shelves), check=True)["observed"] == []
    edited(
        shelves,
        "## Observed\n",
        "## Observed\n\n"
        f"- pattern: Opens each section with the problem\n  seen-in: {KEYS[0]}, {KEYS[1]}\n"
        f"- Defines a term where it is first used\n  seen-in: `{KEYS[2]}`, {KEYS[1]}\n",
    )
    path = dossier.dossier_dir(shelves) / "style.md"
    with path.open("a", encoding="utf-8") as handle:
        handle.write("- pattern: Dates first\n  standard: §11, by theme\n  found-by: skill\n")
    payload = _style.build_dossier_style(str(shelves), check=True)
    assert payload["observed"] == [
        {"pattern": "Opens each section with the problem", "seen_in": KEYS[:2]},
        {"pattern": "Defines a term where it is first used", "seen_in": [KEYS[2], KEYS[1]]},
    ]
    assert payload["conflicts"][0] == {
        "what": "avg-sentence-words",
        "standard": "§9, sentence length is not checked mechanically",
        "found_by": "table",
    }
    assert payload["conflicts"][-1] == {
        "what": "Dates first",
        "standard": "§11, by theme",
        "found_by": "skill",
    }


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("- one. seen-in: a_1, b_2", ["one. seen-in: a_1, b_2"]),
        ("Plain prose\nover two lines.", ["Plain prose\nover two lines."]),
        ("- pattern: x\n  seen-in: most of the papers", ["x\nseen-in: most of the papers"]),
        ("- pattern: x\n  seen-in:", ["x\nseen-in:"]),
        (
            "- pattern: x\n  seen-in: a, b\n  seen-in: c, d",
            ["x\nseen-in: a, b\nseen-in: c, d"],
        ),
        ("one\nseen-in: a, b\ntwo\nseen-in: c, d", ["one\nseen-in: a, b\ntwo\nseen-in: c, d"]),
        (
            "- one. seen-in: a, b\n  two\n  seen-in: c, d",
            ["one. seen-in: a, b\ntwo\nseen-in: c, d"],
        ),
        ("- x\n  - part\n  seen-in: a, b", ["x\n- part\nseen-in: a, b"]),
        ("seen-in: a, b\nseen-in: c, d", ["seen-in: a, b\nseen-in: c, d"]),
        ("- pattern: x\n  seen-in: a,\n  b", ["x\nseen-in: a,\nb"]),
        ("- pattern:\n  seen-in: a, b", ["- pattern:\n  seen-in: a, b"]),
        ("### Openings\n\n* bold\n\n-\n", ["### Openings", "bold", "-"]),
        ("  indented first", ["indented first"]),
        ("a <!-- never closed", ["a <!-- never closed"]),
    ],
)
def test_a_pattern_the_agent_wrote_oddly_is_shown_as_written(text, shown):
    assert observed_patterns(text) == [{"pattern": line, "seen_in": []} for line in shown]


@pytest.mark.parametrize(
    "text",
    [
        "- pattern: x y\n  seen-in: a, b",
        "- pattern: x y\n- seen-in: a, b",
        "pattern: x y\nSeen-in: a, b,",
        "- pattern: x\n  y\n\n  seen-in: a, b\n<!-- a\ncomment -->",
    ],
)
def test_a_pattern_and_its_papers_are_read_in_near_spellings(text):
    assert observed_patterns(text) == [{"pattern": "x y", "seen_in": ["a", "b"]}]


@pytest.mark.parametrize(
    "text",
    [
        "1. x\n   seen-in: a, b\n2. y\n   seen-in: c, d",
        "1) pattern: x\nseen-in: a, b\n2) pattern: y\nseen-in: c, d",
        "  - pattern: x\n    seen-in: a, b\n  - pattern: y\n    seen-in: c, d",
        "  - x\n    - seen-in: a, b\n  - y\n    - seen-in: c, d",
        "pattern: x\nseen-in: a, b\npattern: y\nseen-in: c, d",
        "+ x\n  seen-in: a, b\n+ y\n  seen-in: c, d",
    ],
)
def test_each_pattern_of_a_list_keeps_its_own_papers(text):
    assert observed_patterns(text) == [
        {"pattern": "x", "seen_in": ["a", "b"]},
        {"pattern": "y", "seen_in": ["c", "d"]},
    ]


def test_a_heading_the_agent_repeats_under_observed_stays_there():
    doc = StyleDoc("x", ["a"], [], "- one\n\n## Observed\n\n## Measured\n\n- two", [], "m")
    assert parse(render(doc)) == doc


def test_a_conflict_without_its_fields_reads_empty():
    assert conflicts_of([{"pattern": "p"}]) == [{"what": "p", "standard": "", "found_by": ""}]


def test_init_takes_the_same_mix(shelves, init_fake):
    payload = build_dossier_init(str(shelves), "survey", style_from=[TWINS, PAPER])
    assert payload["style"] == f"{TWINS} and 1 paper (4 papers)"
    assert f"- style: {TWINS} and 1 paper (4 papers)" in scope_of(shelves)
    assert payload["command"].count("--style-from") == 2


def append(draft, text):
    with (dossier.dossier_dir(draft) / "style.md").open("a", encoding="utf-8") as handle:
        handle.write(text)


SKILLS = "- pattern: Dates first\n  standard: §11, by theme\n  found-by: skill\n"


def test_check_gives_the_rest_and_the_conflict_lines_it_cannot_read(shelves, fake):
    from_specs(shelves, SPEC)
    append(
        shelves,
        "- pattern: Dates\n  in order\n  standard: §11\n"
        "- other: x\n  standard: not that one's\nstray\n" + SKILLS,
    )
    payload = _style.build_dossier_style(str(shelves), check=True)
    first = written(shelves).splitlines().index("  in order") + 1
    assert payload["unreadable"] == [
        f"style.md line {number}: expected a conflict field, got {line!r}."
        for number, line in (
            (first, "  in order"),
            (first + 2, "- other: x"),
            (first + 3, "  standard: not that one's"),
            (first + 4, "stray"),
        )
    ]
    assert [c["what"] for c in payload["conflicts"]][3:] == ["Dates", "Dates first"]
    assert payload["conflicts"][3]["standard"] == "§11"
    assert len(payload["rows"]) == len(FEATURES)
    assert set(payload["note_states"]) == set(KEYS)


def test_a_readable_style_md_has_nothing_unreadable(shelves, fake):
    assert from_specs(shelves, SPEC)["unreadable"] == []
    assert _style.build_dossier_style(str(shelves), check=True)["unreadable"] == []


def test_an_unreadable_conflict_line_still_stops_a_remeasure_and_a_new_dossier(shelves, init_fake):
    from_specs(shelves, SPEC)
    append(shelves, "stray\n")
    before = written(shelves)
    with pytest.raises(StyleError, match="expected a conflict field, got 'stray'"):
        from_specs(shelves, [TWINS, PAPER])
    with pytest.raises(StyleError, match="expected a conflict field, got 'stray'"):
        build_dossier_init(str(shelves), "survey", style_from=SPEC)
    assert written(shelves) == before


@pytest.mark.parametrize(
    ("old", "new"), [("| 5 |", "| five |"), ("- papers: ", "- members: "), ("## Observed", "## O")]
)
def test_check_still_refuses_a_broken_table_or_header(shelves, fake, old, new):
    from_specs(shelves, SPEC)
    edited(shelves, old, new)
    with pytest.raises(StyleError, match="cannot be read"):
        _style.build_dossier_style(str(shelves), check=True)


def test_measuring_another_mix_keeps_what_was_edited_and_seen(shelves, fake):
    from_specs(shelves, [TWINS, PAPER])
    edited(shelves, "| avg-sentence-words | 18.7 | 24.1 |", "| avg-sentence-words | 10.0 | 30.0 |")
    edited(shelves, "## Observed\n", f"## Observed\n\n- One.\n  seen-in: {KEYS[0]}, {PAPER}\n")
    append(shelves, SKILLS)
    payload = from_specs(shelves, [TWINS, FIELD, KEYS[1]])
    assert payload["source"] == f"{TWINS}, {FIELD} and 1 paper (4 papers)"
    assert payload["chosen"]["papers"] == [KEYS[1]]
    found = next(r for r in payload["rows"] if r["feature"] == "avg-sentence-words")
    assert (found["low"], found["high"], found["values"]) == (
        *("10.0", "30.0"),
        "18.7, 19.2, 21.0, 22.8",
    )
    assert payload["edited"] == [
        "avg-sentence-words: kept your low 10.0 and high 30.0; this run measured 18.7 to 22.8."
    ]
    assert payload["observed"] == [{"pattern": "One.", "seen_in": [KEYS[0], PAPER]}]
    assert [c["found_by"] for c in payload["conflicts"]] == ["table"] * 3 + ["skill"]
    assert recorded_style(dossier.dossier_dir(shelves)) == payload["source"]


def test_a_slug_in_a_mix_reads_as_the_collections_name(shelves, fake):
    payload = from_specs(shelves, ['collection "digital-twins"', PAPER])
    assert payload["source"] == f"{TWINS} and 1 paper (4 papers)"
    assert payload["chosen"]["collections"] == [{"name": "Digital twins", "slug": "digital-twins"}]


def test_a_slug_alone_reads_as_it_did_and_its_name_is_in_the_payload(shelves, fake):
    payload = from_specs(shelves, 'collection "digital-twins"')
    assert payload["source"] == 'collection "digital-twins" (3 papers)'
    assert payload["chosen"]["collections"] == [{"name": "Digital twins", "slug": "digital-twins"}]


def test_a_slug_whose_name_two_collections_share_stays_a_slug(shelves, fake):
    shelve("digital-twins-1", "Digital twins", [PAPER])
    payload = from_specs(shelves, ['collection "digital-twins"', FIELD])
    assert payload["source"].startswith('collection "digital-twins" and collection "Field')
    assert payload["chosen"]["collections"][0] == {"name": "digital-twins", "slug": "digital-twins"}


def test_a_slug_whose_name_is_another_collections_slug_stays_a_slug(shelves, fake):
    shelve("standards", "field-studies", [PAPER])
    payload = from_specs(shelves, ['collection "standards"', TWINS])
    assert payload["source"].startswith('collection "standards" and collection "Digital')
    assert payload["papers"] == sorted([*TWIN_KEYS, PAPER])
