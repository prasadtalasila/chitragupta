import json
import shutil

import pytest

from chitragupta.core import config
from chitragupta.core.draft import spec, unit
from chitragupta.core.draft.carry import CarryRefused, book, book_checks, record_checks
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.command import build_carry
from chitragupta.core.draft.carry.fingerprints import plan_digest
from chitragupta.core.draft.carry.plan import Request, plan_carry, why_not
from chitragupta.core.draft.carry.targets import carry_targets
from chitragupta.core.draft.carry.listing import carry_records
from chitragupta.core.draft.carry.undo import undo_carry
from chitragupta.core.refusals import Conflict

FOUR = "4. Integrating with everything else"
LOOPS = "7. Loops"
LOOP_SECTION = "\n## 7. Loops\n\nThe loop {#fig:loop} is read in [its text](#fig:loop).\n"
GHOST = "\n## 8. Ghosts\n\nSee [nothing](#fig:ghost).\n"
STALE = "stale: draft changed since accepted"


@pytest.fixture
def folder():
    return config.DRAFTS_DIR / "twin-basics"


@pytest.fixture
def chapter(sample, folder):
    draft = folder / "ch-staleness.md"
    shutil.copytree(sample.dossier(sample.chapter), sample.dossier(draft))
    return draft


@pytest.fixture
def vocabulary(sample, folder):
    draft = folder / "ch-vocabulary.md"
    draft.write_text("# Vocabulary\n\nA figure {#fig:loop}\n", encoding="utf-8", newline="\n")
    shutil.copytree(sample.dossier(sample.chapter), sample.dossier(draft))
    return draft


def _append(path, text):
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _unaccept(folder, name="ch-staleness"):
    (spec.spec_dir(folder) / "units" / f"{name}.json").unlink()


def test_a_chapter_of_a_book_is_a_target_and_its_state_change_is_shown(sample, chapter):
    plan = plan_carry(sample.survey, chapter, Request(section=FOUR))
    (panel,) = plan.books
    assert panel["book"] == "content/drafts/twin-basics"
    assert panel["chapters"] == [
        {
            "draft": "content/drafts/twin-basics/ch-staleness.md",
            "book": "content/drafts/twin-basics",
            "unit": "ch-staleness",
            "role": "target",
            "state": "accepted",
            "state_after": STALE,
        }
    ]
    assert [(found["stage"], found["unit"]) for found in panel["left"]] == [
        ("chapters", "ch-staleness"),
        ("assemble", None),
    ]
    assert panel["registry"] == []
    assert panel["spec_added"] is False


def test_the_registries_are_listed_to_build_again_only_when_they_exist(sample, chapter, folder):
    registries = spec.spec_dir(folder) / "registries"
    registries.mkdir()
    plan = plan_carry(sample.survey, chapter, Request(section=FOUR))
    assert [found["text"] for found in plan.books[0]["left"]][1].startswith("Build the registries")


def test_a_chapter_that_was_never_accepted_has_nothing_left_for_the_author(sample, chapter, folder):
    _unaccept(folder)
    plan = plan_carry(sample.survey, chapter, Request(section=FOUR))
    (found,) = plan.books[0]["chapters"]
    assert (found["state"], found["state_after"]) == ("drafted", "drafted")
    assert plan.books[0]["left"] == []


def test_a_draft_outside_every_book_has_no_book_panel(sample):
    assert plan_carry(sample.survey, sample.chapter, Request(section=FOUR)).books == []


def test_a_draft_beside_a_book_s_chapters_that_is_no_unit_has_no_panel(sample, folder):
    notes = folder / "notes.md"
    notes.write_text("# Notes\n", encoding="utf-8", newline="\n")
    shutil.copytree(sample.dossier(sample.chapter), sample.dossier(notes))
    assert why_not(notes) is None
    assert book.standing(notes) == (folder, None, None)
    assert plan_carry(sample.survey, notes, Request(section=FOUR)).books == []


def test_a_book_whose_outline_does_not_parse_refuses_its_drafts(sample, chapter, folder):
    spec.spec_path(folder).write_text("no title here\n", encoding="utf-8")
    assert "outline does not parse" in why_not(chapter)
    with pytest.raises(CarryRefused, match="outline does not parse"):
        plan_carry(sample.survey, chapter, Request(section=FOUR))


def test_the_targets_name_a_chapter_s_book_unit_and_state(sample, chapter, folder):
    found = carry_targets(sample.survey)
    (listed,) = [
        t for t in found["targets"] if t["draft"] == "content/drafts/twin-basics/ch-staleness.md"
    ]
    assert (listed["book"], listed["unit"], listed["state"]) == (
        "content/drafts/twin-basics",
        "ch-staleness",
        "accepted",
    )
    plain = next(t for t in found["targets"] if t["draft"].endswith("staleness-chapter.md"))
    assert (plain["book"], plain["unit"], plain["state"]) == (None, None, None)


def test_a_section_the_outline_lacks_is_offered_and_not_added_unless_asked(sample, chapter, folder):
    plan = plan_carry(sample.survey, chapter, Request(section=FOUR))
    panel = plan.books[0]
    assert panel["spec"] == [FOUR]
    assert [(found["unit"], found["finding"]) for found in panel["align"]] == [
        ("ch-staleness", f"`{FOUR}` is written and not declared in the outline")
    ]
    assert plan.spec_edit is None


def test_adding_to_the_spec_declares_the_section_and_clears_the_finding(sample, chapter, folder):
    plan = plan_carry(sample.survey, chapter, Request(section=FOUR, add_to_spec=True))
    panel = plan.books[0]
    assert (panel["spec_added"], panel["align"]) == (True, [])
    assert panel["left"][-1]["stage"] == "outline"
    path, old, new = plan.spec_edit
    assert path == spec.spec_path(folder)
    assert "#### Integrating with everything else {#sec-integrating-with-everything-else}" in new
    assert new.startswith(old.rstrip("\n"))
    assert plan_digest(plan) != plan_digest(
        plan_carry(sample.survey, chapter, Request(section=FOUR))
    )


def test_a_chapter_the_outline_does_not_describe_offers_nothing(sample, chapter, folder):
    text = spec.spec_path(folder).read_text(encoding="utf-8")
    cut = text.index("#### Synchronisation strategies")
    spec.spec_path(folder).write_text(text[:cut].rstrip() + "\n", encoding="utf-8")
    plan = plan_carry(sample.survey, chapter, Request(section=FOUR, add_to_spec=True))
    assert plan.books[0]["spec"] == []
    assert plan.books[0]["align"] == []
    assert plan.spec_edit is None


def test_a_carry_applies_with_the_spec_and_undo_puts_it_back(sample, chapter, folder):
    before = spec.spec_path(folder).read_text(encoding="utf-8")
    plan = plan_carry(sample.survey, chapter, Request(section=FOUR, add_to_spec=True))
    done = apply_carry(plan)
    assert unit.state(folder, "ch-staleness") == STALE
    assert spec.spec_path(folder).read_text(encoding="utf-8") == plan.spec_edit[2]
    record = json.loads((config.PROJECT_ROOT / done["record"]).read_text(encoding="utf-8"))
    assert record["spec"]["before"] == before
    (listed,) = carry_records(chapter)
    assert listed["undoable"] is True
    undone = undo_carry(chapter, done["carry"])
    assert "content/specs/twin-basics/spec.md" in undone["restored"]
    assert spec.spec_path(folder).read_text(encoding="utf-8") == before
    assert unit.state(folder, "ch-staleness") == "accepted"


def test_undo_refuses_when_the_outline_changed_after_the_carry(sample, chapter, folder):
    plan = plan_carry(sample.survey, chapter, Request(section=FOUR, add_to_spec=True))
    done = apply_carry(plan)
    _append(spec.spec_path(folder), "\nedited by hand\n")
    with pytest.raises(Conflict, match="spec.md changed after the carry"):
        undo_carry(chapter, done["carry"])


def test_undo_refuses_a_record_naming_another_file_as_the_outline(sample, chapter):
    plan = plan_carry(sample.survey, chapter, Request(section=FOUR, add_to_spec=True))
    done = apply_carry(plan)
    path = config.PROJECT_ROOT / done["record"]
    record = json.loads(path.read_text(encoding="utf-8"))
    record["spec"]["path"] = "content/drafts/twin-basics/ch-staleness.md"
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(CarryRefused, match="not the outline of the book"):
        undo_carry(chapter, done["carry"])


def test_a_record_names_an_outline_only_for_a_target_in_a_book(sample):
    held = {"spec": {"path": "content/specs/twin-basics/spec.md", "sha256": "", "before": ""}}
    with pytest.raises(CarryRefused, match="not the outline of the book"):
        record_checks.outline(sample.chapter, held)
    assert record_checks.outline(sample.chapter, {"spec": None}) is None


def test_a_record_with_a_malformed_outline_is_refused(sample, chapter):
    plan = plan_carry(sample.survey, chapter, Request(section=FOUR, add_to_spec=True))
    done = apply_carry(plan)
    path = config.PROJECT_ROOT / done["record"]
    record = json.loads(path.read_text(encoding="utf-8"))
    record["spec"] = {"path": "x"}
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(CarryRefused, match="spec is missing or malformed"):
        undo_carry(chapter, done["carry"])


def test_a_new_dangling_reference_is_a_registry_finding_of_the_carry(sample, chapter, folder):
    _append(sample.survey, GHOST)
    _unaccept(folder)
    plan = plan_carry(sample.survey, chapter, Request(section="8. Ghosts"))
    assert plan.books[0]["registry"] == [
        ["xref", "ch-staleness points at `fig:ghost`, which no unit or outline entry defines"]
    ]


def test_a_finding_the_chapter_already_had_is_not_new(sample, chapter, folder):
    _append(chapter, GHOST)
    _append(sample.survey, GHOST.replace("8. Ghosts", "9. More ghosts"))
    _unaccept(folder)
    plan = plan_carry(sample.survey, chapter, Request(section="9. More ghosts"))
    assert plan.books[0]["registry"] == []


def test_a_label_the_book_defines_already_is_renamed_in_the_carried_text(
    sample, chapter, vocabulary
):
    _append(sample.survey, LOOP_SECTION)
    plan = plan_carry(sample.survey, chapter, Request(section=LOOPS))
    assert "{#fig:loop-2}" in plan.text
    assert "](#fig:loop-2)" in plan.text
    assert "The carried label `fig:loop` is `fig:loop-2`: `fig:loop` is defined already." in (
        plan.warnings
    )
    assert plan.books[0]["registry"] == []
    assert "{#fig:loop}" in sample.survey.read_text(encoding="utf-8")


def test_a_label_the_target_defines_in_a_plain_draft_is_renamed_too(sample):
    _append(sample.survey, LOOP_SECTION)
    _append(sample.chapter, "\nOwn figure {#fig:loop}\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=LOOPS))
    assert "{#fig:loop-2}" in plan.text
    assert plan.books == []


def test_a_label_no_one_defines_is_carried_unchanged(sample, chapter):
    _append(sample.survey, LOOP_SECTION)
    plan = plan_carry(sample.survey, chapter, Request(section=LOOPS))
    assert "{#fig:loop}" in plan.text
    assert not any("carried label" in warning for warning in plan.warnings)


def test_both_ends_in_one_book_make_one_panel_and_a_move_checks_the_source(
    sample, chapter, vocabulary, folder
):
    _append(chapter, "\n## Loops\n\nThe loop {#fig:own} and [it](#fig:own).\n")
    _append(vocabulary, "\nSee [loop](#fig:own).\n")
    plan = plan_carry(chapter, vocabulary, Request(section="Loops", move=True))
    (panel,) = plan.books
    assert [(c["unit"], c["role"], c["state"]) for c in panel["chapters"]] == [
        ("ch-vocabulary", "target", "drafted"),
        ("ch-staleness", "source", STALE),
    ]


def test_a_move_out_of_a_chapter_shows_the_sections_the_outline_still_declares(
    sample, chapter, folder
):
    plan = plan_carry(chapter, sample.survey, Request(section="Marked reads", move=True))
    panel = plan.books[0]
    assert [c["role"] for c in panel["chapters"]] == ["source"]
    assert panel["align"] == [
        {
            "unit": "ch-staleness",
            "finding": "`Marked reads` is declared in the outline and not written",
        }
    ]
    assert panel["spec"] == []


def test_the_command_carries_the_book_panel_and_the_flag(sample, chapter):
    payload = build_carry(str(sample.survey), str(chapter), FOUR, add_to_spec=True)
    assert payload["books"][0]["spec_added"] is True
    assert "--add-to-spec" in payload["command"]


def test_align_findings_read_each_kind_of_difference():
    report = {
        "written": True,
        "not_authored": ["A"],
        "not_declared": ["B"],
        "renamed": [["C", "D"]],
        "out_of_order": True,
    }
    assert book_checks._lines(report) == [
        "`A` is declared in the outline and not written",
        "`B` is written and not declared in the outline",
        "`C` is written as `D`",
        "the sections are not in the outline's order",
    ]
    assert book_checks._lines({"written": False}) == []


def test_a_state_only_changes_when_it_was_accepted():
    assert book.after("accepted") == STALE
    assert book.after("drafted") == "drafted"
    assert book.after(None) is None
