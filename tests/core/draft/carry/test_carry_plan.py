import os

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.carry import CarryRefused
from chitragupta.core.draft.carry.dossier_edits import _dropped, appended
from chitragupta.core.draft.carry.plan import Request, plan_carry
from tests.core.draft.carry.conftest import REJECTED_ROW, cited_only_in

TWO = "2. Keeping the twin true"
FOUR = "4. Integrating with everything else"


def _tree():
    return {
        path: path.read_bytes()
        for path in sorted(config.CONTENT_DIR.rglob("*"))
        if path.is_file() and path.suffix != ".sqlite"
    }


def _written(plan, path):
    return plan.writes[path].decode("utf-8")


def test_a_copy_within_one_directory_shares_the_figure_and_reads_only(sample):
    before = _tree()
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert _tree() == before
    assert [(f["kind"], f["action"]) for f in plan.files] == [
        ("figure", "shared"),
        ("image", "shared"),
    ]
    assert [k["citekey"] for k in plan.keys] == ["sample_dt_sync_2023", "sample_dt_factory_2022"]
    assert {k["evidence"] for k in plan.keys} == {"target's"}
    target = _written(plan, sample.chapter)
    assert target.endswith("![Cell layout](figures/cell.png)\n")
    assert sample.chapter.read_text(encoding="utf-8") in target
    assert sample.survey not in plan.writes
    assert plan.position == {"kind": "end", "heading": None, "line": 90}
    assert plan.citations == 9


def test_a_paper_the_target_rejected_is_reopened_with_the_source_evidence(sample):
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR, before="Exercises"))
    dossier = sample.dossier(sample.chapter)
    rejected = (dossier / "rejected.md").read_text(encoding="utf-8")
    assert _written(plan, dossier / "rejected.md") == rejected.replace(REJECTED_ROW, "")
    evidence = _written(plan, dossier / "evidence.md")
    assert evidence.startswith((dossier / "evidence.md").read_text(encoding="utf-8"))
    assert evidence.endswith(
        "## `sample_std_interop_2021`\n\nrelevance: the integration theme; why pilots die\n"
        + evidence.split("relevance: the integration theme; why pilots die\n")[1]
    )
    assert plan.reopened == [
        {
            "citekey": "sample_std_interop_2021",
            "rows": [REJECTED_ROW.rstrip("\n")],
            "reasons": ["about integration, not staleness"],
            "still_rejected": [],
        }
    ]
    log = plan.appends[dossier / "revisions.md"]
    assert "rejected earlier because: about integration, not staleness" in log
    assert "## 4. Integrating" in _written(plan, sample.chapter).split("## Exercises")[0]


def test_a_row_naming_two_papers_loses_only_the_carried_key(sample):
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    row = "| `sample_std_interop_2021`, `sample_ml_anomaly_2023` | q | off topic |\n"
    rejected.write_text(
        rejected.read_text(encoding="utf-8").replace(REJECTED_ROW, row), "utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert "| `sample_ml_anomaly_2023` | q | off topic |\n" in _written(plan, rejected)
    assert plan.reopened[0]["still_rejected"] == ["sample_ml_anomaly_2023"]
    assert "Still rejected in an edited row: sample_ml_anomaly_2023" in "".join(
        plan.appends.values()
    )


def test_a_row_naming_a_separator_free_token_keeps_that_token_rejected(sample):
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    row = "| `sample_std_interop_2021`, `smith2020digital` | budgets | both off topic |\n"
    rejected.write_text(
        rejected.read_text(encoding="utf-8").replace(REJECTED_ROW, row), "utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert "| `smith2020digital` | budgets | both off topic |\n" in _written(plan, rejected)
    assert plan.reopened[0]["still_rejected"] == ["smith2020digital"]


def test_a_row_naming_the_carried_key_twice_is_refused(sample):
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    row = "| `sample_std_interop_2021`, `sample_std_interop_2021` | q | twice |\n"
    rejected.write_text(
        rejected.read_text(encoding="utf-8").replace(REJECTED_ROW, row), "utf-8", newline="\n"
    )
    with pytest.raises(CarryRefused, match="would not keep"):
        plan_carry(sample.survey, sample.chapter, Request(section=FOUR))


def _without_block(dossier, key):
    path = dossier / "evidence.md"
    text = path.read_text(encoding="utf-8")
    head, _, tail = text.partition(f"## `{key}`")
    path.write_text(head + tail.partition("\n## ")[2], encoding="utf-8", newline="\n")


def test_a_rejected_paper_without_source_evidence_refuses_the_carry(sample):
    _without_block(sample.dossier(sample.survey), "sample_std_interop_2021")
    with pytest.raises(CarryRefused, match="nothing to reopen it with"):
        plan_carry(sample.survey, sample.chapter, Request(section=FOUR))


def test_an_unrejected_key_without_source_evidence_is_a_warning(sample):
    _without_block(sample.dossier(sample.survey), "sample_ml_anomaly_2023")
    plan = plan_carry(sample.survey, sample.chapter, Request(section="3. Using the state stream"))
    assert plan.keys[0]["evidence"] == "none"
    assert any("no evidence block for sample_ml_anomaly_2023" in w for w in plan.warnings)


def test_a_target_block_stays_and_only_the_row_goes_when_both_exist(sample):
    dossier = sample.dossier(sample.chapter)
    with (dossier / "evidence.md").open("a", encoding="utf-8", newline="\n") as handle:
        handle.write("\n## `sample_std_interop_2021`\n\nclaim: semantics need an owner\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert plan.keys[0] == {
        "citekey": "sample_std_interop_2021",
        "evidence": "target's",
        "reopened": True,
    }
    assert dossier / "evidence.md" not in plan.writes
    assert any("its claim differs" in w for w in plan.warnings)


def test_a_move_takes_the_text_and_prunes_evidence_no_longer_cited(sample):
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR, move=True))
    source = _written(plan, sample.survey)
    assert FOUR not in source
    assert "sample_std_interop_2021" in source
    survey = sample.dossier(sample.survey)
    assert survey / "evidence.md" not in plan.writes
    assert "Evidence blocks pruned: none." in plan.appends[survey / "revisions.md"]


def test_a_move_prunes_the_block_of_a_key_the_source_stops_citing(sample):
    cited_only_in(sample.survey, "## 3.", "sample_ml_anomaly_2023")
    evidence = sample.dossier(sample.survey) / "evidence.md"
    head, rest = evidence.read_text(encoding="utf-8").split("## `sample_ml_anomaly_2023`")
    plan = plan_carry(
        sample.survey, sample.chapter, Request(section="3. Using the state stream", move=True)
    )
    assert _written(plan, evidence) == head + rest[rest.index("## ") :]
    assert "Evidence blocks pruned: `sample_ml_anomaly_2023`." in "".join(plan.appends.values())


def test_a_move_keeps_a_duplicated_block_and_lists_a_figure_the_source_stops_using(sample):
    cited_only_in(sample.survey, "## 2.", "sample_dt_sync_2023")
    evidence = sample.dossier(sample.survey) / "evidence.md"
    with evidence.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write("\n## `sample_dt_sync_2023`\n\nclaim: twice\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO, move=True))
    assert evidence not in plan.writes
    assert "survey.md's evidence.md has 2 blocks for sample_dt_sync_2023; none was pruned." in (
        plan.warnings
    )
    assert "figures/sync-loop is no longer used by the source; its files are kept." in (
        plan.checklist
    )


def test_footnotes_provenance_language_and_a_snapped_range_are_reported(sample, elsewhere):
    text = sample.survey.read_text(encoding="utf-8")
    sample.survey.write_text(
        text.replace("## 5. Gaps", "## 5. Gaps\n\nSee[^1] and [x][y]."),
        "utf-8",
        newline="\n",
    )
    dossier = sample.dossier(elsewhere)
    (dossier / "provenance.json").write_text("{}\n", encoding="utf-8", newline="\n")
    scope = dossier / "scope.md"
    scope.write_text(
        scope.read_text(encoding="utf-8").replace("en-GB", "en-US"), "utf-8", newline="\n"
    )
    line = text.splitlines().index("## 5. Gaps") + 3
    plan = plan_carry(sample.survey, elsewhere, Request(blocks=f"{line}-{line + 1}"))
    assert plan.selection["snapped"]
    assert any("different languages" in w for w in plan.warnings)
    assert any("inside a block" in w for w in plan.warnings)
    assert "The target's provenance.json is out of date: regenerate it." in plan.checklist
    assert any(item.startswith("[^1]") for item in plan.checklist)
    assert any(item.startswith("[x][y]") for item in plan.checklist)


def test_a_hand_edited_sections_file_is_regenerated_with_a_warning_and_a_missing_one_created(
    sample,
):
    dossier = sample.dossier(sample.chapter)
    (dossier / "sections.md").write_text("by hand\n", encoding="utf-8", newline="\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert any("out of date, or edited by hand" in w for w in plan.warnings)
    (dossier / "sections.md").unlink()
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert dossier / "sections.md" in plan.created


def _ledger(statement, *values):
    con = ledger.connect()
    try:
        con.execute(statement, values)
        con.commit()
    finally:
        con.close()


def test_a_carry_that_would_fail_the_gate_is_refused(sample):
    _ledger("UPDATE items SET status = 'no_pdf' WHERE citekey = ?", "sample_std_interop_2021")
    with pytest.raises(CarryRefused, match="fail the gate after the carry: sample_std_interop"):
        plan_carry(sample.survey, sample.chapter, Request(section=FOUR))


def test_an_empty_ledger_says_why_every_key_fails(sample):
    _ledger("DELETE FROM items")
    with pytest.raises(CarryRefused, match="ledger"):
        plan_carry(sample.survey, sample.chapter, Request(section=FOUR))


@pytest.mark.parametrize(
    "target, match",
    [
        ("dt-overview/trust-chapter.tex", "not a Markdown draft"),
        ("twin-basics/ch-staleness.md", "has no dossier"),
        ("dt-overview/missing.md", "No such draft"),
        ("dt-overview/survey.md", "same draft"),
    ],
)
def test_a_target_the_carry_cannot_write_is_refused(sample, target, match):
    with pytest.raises(Exception, match=match):
        plan_carry(sample.survey, config.DRAFTS_DIR / target, Request(section=FOUR))


def test_a_draft_without_a_dossier_names_dossier_init(sample):
    draft = config.DRAFTS_DIR / "loose.md"
    draft.write_text("# Loose\n", encoding="utf-8", newline="\n")
    with pytest.raises(CarryRefused, match="dossier init content/drafts/loose.md"):
        plan_carry(sample.survey, draft, Request(section=FOUR))


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlinked_dossier_file_the_carry_would_write_is_refused(sample, tmp_path):
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    outside = tmp_path / "elsewhere.md"
    outside.write_bytes(rejected.read_bytes())
    rejected.unlink()
    rejected.symlink_to(outside)
    with pytest.raises(CarryRefused, match="symlink"):
        plan_carry(sample.survey, sample.chapter, Request(section=FOUR))


def test_the_plan_fingerprints_what_it_read_and_will_write(sample):
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert "content/drafts/dt-overview/survey.md" in plan.expect
    assert "content/dossiers/dt-overview/survey/evidence.md" in plan.expect
    assert plan.expect["content/dossiers/dt-overview/survey/math.md"] == ""
    assert all(len(held) in (0, 64) for held in plan.expect.values())


def test_a_target_block_with_the_same_claim_raises_no_warning(sample):
    source = (sample.dossier(sample.survey) / "evidence.md").read_text(encoding="utf-8")
    block = "## `sample_std_interop_2021`" + source.split("## `sample_std_interop_2021`")[1]
    with (sample.dossier(sample.chapter) / "evidence.md").open(
        "a", encoding="utf-8", newline="\n"
    ) as handle:
        handle.write("\n" + block)
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert not any("claim differs" in w for w in plan.warnings)


@pytest.mark.parametrize(
    "held, expected",
    [("", "B\n"), ("a", "a\n\nB\n"), ("a\n", "a\n\nB\n"), ("a\n\n", "a\n\nB\n")],
)
def test_a_block_is_appended_after_one_blank_line(held, expected):
    assert appended(held, "B") == expected


def test_a_row_naming_the_other_paper_in_the_at_form_keeps_it_rejected(sample):
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    row = "| `sample_std_interop_2021`, @sample_ml_anomaly_2023 | q | off topic |\n"
    rejected.write_text(
        rejected.read_text(encoding="utf-8").replace(REJECTED_ROW, row), "utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert "| @sample_ml_anomaly_2023 | q | off topic |\n" in _written(plan, rejected)
    assert plan.reopened[0]["still_rejected"] == ["sample_ml_anomaly_2023"]


def test_a_paper_rejected_only_in_the_at_form_is_reopened(sample):
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    row = "| @sample_std_interop_2021 | q | off topic |\n"
    rejected.write_text(
        rejected.read_text(encoding="utf-8").replace(REJECTED_ROW, row), "utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert row not in _written(plan, rejected)
    assert plan.reopened == [
        {
            "citekey": "sample_std_interop_2021",
            "rows": [row.rstrip("\n")],
            "reasons": ["off topic"],
            "still_rejected": [],
        }
    ]


def test_an_at_form_key_that_runs_on_is_not_taken_for_the_carried_one(sample):
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    row = "| `sample_std_interop_2021`, @sample_std_interop_2021x | q | off topic |\n"
    rejected.write_text(
        rejected.read_text(encoding="utf-8").replace(REJECTED_ROW, row), "utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert "| @sample_std_interop_2021x | q | off topic |\n" in _written(plan, rejected)


def test_a_row_of_separator_free_at_form_keys_is_kept_whole():
    row = "| @smith2020digital, @jones2021twins | budgets | both off topic |\n"
    assert _dropped(row, "smith2020digital") == row


def test_a_bare_multi_key_row_loses_only_the_carried_key(sample):
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    row = (
        "| sample_std_interop_2021, sample_ml_anomaly_2023, sample_dt_overview_2024 (dup) "
        "| q | off topic |\n"
    )
    rejected.write_text(
        rejected.read_text(encoding="utf-8").replace(REJECTED_ROW, row), "utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert "| sample_ml_anomaly_2023, sample_dt_overview_2024 (dup) | q | off topic |\n" in (
        _written(plan, rejected)
    )
    assert plan.reopened[0]["still_rejected"] == [
        "sample_dt_overview_2024",
        "sample_ml_anomaly_2023",
    ]


def test_a_paper_rejected_only_bare_is_reopened(sample):
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    row = "| sample_std_interop_2021 (Builder round) | q | off topic |\n"
    rejected.write_text(
        rejected.read_text(encoding="utf-8").replace(REJECTED_ROW, row), "utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert row not in _written(plan, rejected)
    assert plan.reopened[0]["citekey"] == "sample_std_interop_2021"
    assert plan.reopened[0]["still_rejected"] == []


def test_a_bare_suffixed_key_is_not_taken_for_the_carried_one(sample, monkeypatch):
    from chitragupta.core.draft.carry import dossier_edits

    known = dossier_edits.known_citekeys() | {"sample_std_interop_2021-1"}
    monkeypatch.setattr(dossier_edits, "known_citekeys", lambda: known)
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    kept_row = "| sample_std_interop_2021-1 (dup) | q | duplicate |\n"
    rejected.write_text(
        rejected.read_text(encoding="utf-8").replace(REJECTED_ROW, REJECTED_ROW + kept_row),
        "utf-8",
        newline="\n",
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert kept_row in _written(plan, rejected)


NESTED = "````markdown\n```bash\n# Setup\n```\n````\n"


def test_a_move_takes_a_nested_fence_whole(sample):
    text = sample.survey.read_text(encoding="utf-8")
    sample.survey.write_text(
        text.replace(f"## {FOUR}\n", f"## {FOUR}\n\n{NESTED}"), "utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR, move=True))
    assert NESTED in plan.text
    source = _written(plan, sample.survey)
    assert "```" not in source and "# Setup" not in source and FOUR not in source


def test_a_move_lists_each_link_to_a_label_it_took(sample):
    text = sample.survey.read_text(encoding="utf-8")
    text = text.replace(f"## {FOUR}\n", f"## {FOUR} {{#sec-four}}\n")
    text = text.replace(
        "## 5. Gaps\n", "## 5. Gaps\n\nSee [four](#sec-four).\n\n```\n[x](#sec-four)\n```\n"
    )
    sample.survey.write_text(text, "utf-8", newline="\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR, move=True))
    left = [item for item in plan.checklist if "#sec-four" in item]
    assert left == [
        "[four](#sec-four) in the source links to `sec-four`, which the move took with it."
    ]
    copied = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert not any("#sec-four" in item for item in copied.checklist)


def test_a_footnote_carried_with_its_definition_is_not_listed(sample):
    text = sample.survey.read_text(encoding="utf-8")
    sample.survey.write_text(
        text.replace(
            f"## {FOUR}\n",
            f"## {FOUR}\n\nNote[^n] and [x][y].\n\n[^n]: the note\n\n[y]: https://example.org\n",
        ),
        "utf-8",
        newline="\n",
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    assert not any(item.startswith(("[^n]", "[x][y]")) for item in plan.checklist)
