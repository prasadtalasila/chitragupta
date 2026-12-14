import hashlib
import json
import os

import pytest

from chitragupta.core import config
from chitragupta.core.draft.carry import CarryRefused
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.draft.carry.undo import carry_records, undo_carry, undo_drafts
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._rollback import snapshot_files
from chitragupta.core.refusals import Conflict, NotFound, Refusal
from tests.core.draft.carry.conftest import extend

TWO = "2. Keeping the twin true"
FOUR = "4. Integrating with everything else"
FIVE = "5. Gaps"


def _tree():
    return {
        path: path.read_bytes()
        for path in sorted(config.CONTENT_DIR.rglob("*"))
        if path.is_file()
        and path.suffix != ".sqlite"
        and "versions" not in path.parts
        and path.name != "revisions.md"
    }


def _carried(source, target, section, move=False):
    return apply_carry(plan_carry(source, target, Request(section=section, move=move)))


def _record(target, applied):
    return json.loads((config.PROJECT_ROOT / applied["record"]).read_text(encoding="utf-8"))


def _rewrite(target, applied, **changed):
    path = config.PROJECT_ROOT / applied["record"]
    path.write_text(json.dumps({**_record(target, applied), **changed}), encoding="utf-8")


@pytest.mark.parametrize("section", [TWO, FIVE])
def test_a_move_then_undo_puts_both_drafts_and_dossiers_back_byte_for_byte(
    sample, elsewhere, section
):
    extend(sample)
    before = _tree()
    logs = [sample.dossier(d) / "revisions.md" for d in (sample.survey, elsewhere)]
    applied = _carried(sample.survey, elsewhere, section, move=True)
    carried_logs = [log.read_text(encoding="utf-8") for log in logs]
    record = _record(elsewhere, applied)
    assert record["created"]
    assert undo_drafts(elsewhere, applied["carry"]) == [
        draft_relpath(elsewhere),
        draft_relpath(sample.survey),
    ]
    undone = undo_carry(elsewhere, applied["carry"])
    assert _tree() == before
    assert undone["deleted"] == [e["path"] for e in record["created"]] + [applied["record"]]
    assert sorted(undone["restored"]) == sorted(e["path"] for e in record["written"])
    for log, carried, side in zip(logs, carried_logs, ("to", "from")):
        text = log.read_text(encoding="utf-8")
        assert text.startswith(carried)
        assert f"undid carry {applied['carry']} (move) {side} " in text[len(carried) :]


def test_a_copy_then_undo_touches_the_source_not_at_all_and_logs_only_the_target(sample):
    before = _tree()
    source_log = sample.dossier(sample.survey) / "revisions.md"
    held = source_log.read_bytes() if source_log.exists() else None
    applied = _carried(sample.survey, sample.chapter, FOUR)
    undone = undo_carry(sample.chapter, applied["carry"])
    assert _tree() == before
    assert undone["kind"] == "copy" and undone["deleted"] == [applied["record"]]
    assert (source_log.read_bytes() if source_log.exists() else None) == held
    log = (sample.dossier(sample.chapter) / "revisions.md").read_text(encoding="utf-8")
    assert "Restored: content/" in log and "Deleted: content/dossiers/" in log


@pytest.mark.parametrize("edited", ["draft", "sections.md"])
def test_undo_refuses_after_a_later_edit_to_a_file_the_carry_wrote_and_names_it(sample, edited):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    path = sample.chapter if edited == "draft" else sample.dossier(sample.chapter) / edited
    path.write_bytes(path.read_bytes() + b"\nEdited later.\n")
    after = _tree()
    with pytest.raises(Conflict, match=f"{draft_relpath(path)} changed after the carry"):
        undo_carry(sample.chapter, applied["carry"])
    assert _tree() == after
    [listed] = carry_records(sample.chapter)
    assert (listed["undoable"], listed["changed"]) == (False, draft_relpath(path))
    assert "changed after the carry" in listed["reason"]


def test_undo_keeps_a_later_edit_to_a_file_the_carry_never_wrote(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    steering = sample.dossier(sample.chapter) / "steering.md"
    steering.write_text("Keep the tone plain.\n", encoding="utf-8")
    undo_carry(sample.chapter, applied["carry"])
    assert steering.read_text(encoding="utf-8") == "Keep the tone plain.\n"


def test_a_move_in_one_directory_never_deletes_the_shared_figure_files(sample):
    figures = sample.survey.parent / "figures"
    held = {path: path.read_bytes() for path in figures.iterdir()}
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO, move=True))
    assert {f["action"] for f in plan.files} == {"shared"}
    applied = apply_carry(plan)
    assert {path: path.read_bytes() for path in figures.iterdir()} == held
    undo_carry(sample.chapter, applied["carry"])
    assert {path: path.read_bytes() for path in figures.iterdir()} == held


def test_the_carries_are_listed_newest_first_each_undoable_until_undone(sample, elsewhere):
    assert carry_records(sample.chapter) == []
    first = _carried(sample.survey, sample.chapter, FOUR)
    second = _carried(sample.survey, sample.chapter, FIVE)
    listed = carry_records(sample.chapter)
    assert [entry["id"] for entry in listed] == sorted(
        [first["carry"], second["carry"]], reverse=True
    )
    newest, older = listed if listed[0]["id"] == second["carry"] else listed[::-1]
    assert (newest["undoable"], newest["reason"], newest["changed"]) == (True, None, None)
    written = [entry["path"] for entry in _record(sample.chapter, first)["written"]]
    assert older["undoable"] is False and older["changed"] in written
    assert newest["source"] == draft_relpath(sample.survey)
    undo_carry(sample.chapter, second["carry"])
    [left] = carry_records(sample.chapter)
    assert (left["id"], left["undoable"]) == (first["carry"], True)


def test_a_record_that_is_not_json_is_skipped_in_the_list_and_refused_by_undo(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    path = config.PROJECT_ROOT / applied["record"]
    path.write_text("[1, 2]", encoding="utf-8")
    (path.parent / "notes.json").write_text("{}", encoding="utf-8")
    assert carry_records(sample.chapter) == []
    with pytest.raises(CarryRefused, match="is not a carry record"):
        undo_carry(sample.chapter, applied["carry"])
    path.write_text("{", encoding="utf-8")
    with pytest.raises(CarryRefused, match="is not a carry record"):
        undo_carry(sample.chapter, applied["carry"])


@pytest.mark.parametrize("carry", ["20261214-000000-abcd", "../../x", "nope"])
def test_an_unknown_carry_is_not_found(sample, carry):
    with pytest.raises(NotFound, match="has no carry"):
        undo_carry(sample.chapter, carry)


def test_a_snapshot_missing_a_file_the_carry_wrote_refuses_and_lists_why(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    [name] = applied["snapshots"]
    snapshot_files(sample.chapter, name)[sample.chapter].unlink()
    after = _tree()
    with pytest.raises(CarryRefused, match="holds no copy of content/drafts/dt-overview/staleness"):
        undo_carry(sample.chapter, applied["carry"])
    assert _tree() == after
    [listed] = carry_records(sample.chapter)
    assert listed["undoable"] is False and listed["changed"] is None


def test_a_record_naming_a_source_that_is_not_a_draft_is_refused(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR, move=True)
    _rewrite(sample.chapter, applied, source="content/../elsewhere.md")
    with pytest.raises(CarryRefused, match="as its source, not a draft"):
        undo_carry(sample.chapter, applied["carry"])


def test_a_record_naming_a_file_outside_both_drafts_is_refused(sample, tmp_path):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    record = _record(sample.chapter, applied)
    stray = config.PROJECT_ROOT / "stray.txt"
    stray.write_text("not the carry's\n", encoding="utf-8")
    created = [*record["created"], {"path": "stray.txt", "sha256": _digest(stray)}]
    _rewrite(sample.chapter, applied, created=created)
    with pytest.raises(CarryRefused, match="outside both drafts' directories"):
        undo_carry(sample.chapter, applied["carry"])
    assert stray.is_file()


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
@pytest.mark.parametrize("swapped", ["written", "created"])
def test_a_symlink_put_where_the_carry_wrote_is_refused_even_with_the_same_bytes(
    sample, elsewhere, tmp_path, swapped
):
    applied = _carried(sample.survey, elsewhere, TWO)
    if swapped == "written":
        path = sample.dossier(elsewhere) / "sections.md"
    else:
        path = elsewhere.parent / "figures" / "cell.png"
    outside = tmp_path / path.name
    outside.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(outside)
    with pytest.raises(Refusal, match="symlink|resolves outside"):
        undo_carry(elsewhere, applied["carry"])
    assert outside.is_file() and path.is_symlink()
