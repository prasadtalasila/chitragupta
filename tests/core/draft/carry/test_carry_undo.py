import hashlib
import json
import os
import re
from datetime import datetime

import pytest

from chitragupta.core import _journal, _journal_steps, config
from chitragupta.core._journal import NotWritten, recover
from chitragupta.core.draft.carry import CarryRefused, undo
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.listing import carry_records
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.draft.carry.undo import undo_carry, undo_drafts
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._rollback import snapshot_files
from chitragupta.core.draft.dossier._versions import list_versions
from chitragupta.core.refusals import Conflict, NotFound, Refusal
from tests.core.draft.carry.conftest import cited_only_in, extend

TWO = "2. Keeping the twin true"
FOUR = "4. Integrating with everything else"
FIVE = "5. Gaps"


def _tree():
    return {
        path: path.read_bytes()
        for path in sorted(config.CONTENT_DIR.rglob("*"))
        if path.is_file()
        and path.suffix != ".sqlite"
        and not {"versions", "authorship"} & set(path.parts)
        and ".journal" not in path.parts
        and path.name != "revisions.md"
    }


def _carried(source, target, section, move=False):
    return apply_carry(plan_carry(source, target, Request(section=section, move=move)))


def _record(target, applied):
    return json.loads((config.PROJECT_ROOT / applied["record"]).read_text(encoding="utf-8"))


def _rewrite(applied, **changed):
    path = config.PROJECT_ROOT / applied["record"]
    path.write_text(
        json.dumps({**_record(None, applied), **changed}), encoding="utf-8", newline="\n"
    )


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


def test_undo_of_a_move_restores_the_source_side_first_and_deletes_created_files_last(
    sample, elsewhere, monkeypatch
):
    cited_only_in(sample.survey, "## 2.", "sample_dt_sync_2023")
    applied = _carried(sample.survey, elsewhere, TWO, move=True)
    record = _record(elsewhere, applied)
    ran = []
    real = undo.run
    monkeypatch.setattr(undo, "run", lambda *args, **kw: (ran.append(args), real(*args, **kw))[1])
    undo_carry(elsewhere, applied["carry"])
    [(txid, what, every)] = ran
    steps = [step for step in every if "authorship" not in step.path.parts]
    assert every[: len(steps)] == steps
    assert re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{4}", txid) and what == "The Undo"
    kinds = [type(step).__name__ for step in steps]
    restores, deletes = kinds.count("Write") - 2, kinds.count("Delete")
    assert kinds == ["Write"] * restores + ["Delete"] * deletes + ["Write"] * 2
    restored = [step.path for step in steps[:restores]]
    source_side = [
        p for p in restored if p == sample.survey or p.parent == sample.dossier(sample.survey)
    ]
    assert restored[: len(source_side)] == source_side
    assert restored.index(sample.dossier(sample.survey) / "evidence.md") < restored.index(
        sample.survey
    )
    assert restored.index(elsewhere) < restored.index(sample.dossier(elsewhere) / "sections.md")
    deleted = [step.path for step in steps[restores : restores + deletes]]
    assert deleted[-1] == config.PROJECT_ROOT / applied["record"]
    assert len(deleted) == len(record["created"]) + 1
    assert [step.path for step in steps[-2:]] == [
        sample.dossier(elsewhere) / "revisions.md",
        sample.dossier(sample.survey) / "revisions.md",
    ]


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


def test_undo_refuses_after_a_later_card_rejection_in_rejected_md(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    with rejected.open("a", encoding="utf-8", newline="") as handle:
        handle.write(
            "| `sample_ml_anomaly_2023` | q | rejected from coverage card, no reason given "
            "<!-- coverage-card 2026-12-16 --> |\n"
        )
    with pytest.raises(Conflict, match="rejected.md changed after the carry"):
        undo_carry(sample.chapter, applied["carry"])


def test_undo_keeps_a_later_edit_to_a_file_the_carry_never_wrote(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    steering = sample.dossier(sample.chapter) / "steering.md"
    steering.write_text("Keep the tone plain.\n", encoding="utf-8", newline="\n")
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
    record = _record(sample.chapter, second)
    assert newest["written"] == [entry["path"] for entry in record["written"]]
    assert newest["created"] == [entry["path"] for entry in record["created"]]
    assert (newest["position"], newest["choices"]) == (record["position"], record["choices"])
    assert newest["removed_rejected_rows"] == record["removed_rejected_rows"]
    undo_carry(sample.chapter, second["carry"])
    [left] = carry_records(sample.chapter)
    assert (left["id"], left["undoable"]) == (first["carry"], True)


def test_a_record_that_is_not_json_is_listed_unreadable_and_refused_by_undo(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    path = config.PROJECT_ROOT / applied["record"]
    path.write_text("[1, 2]", encoding="utf-8", newline="\n")
    (path.parent / "notes.json").write_text("{}", encoding="utf-8", newline="\n")
    [listed] = carry_records(sample.chapter)
    assert (listed["id"], listed["readable"], listed["undoable"]) == (
        applied["carry"],
        False,
        False,
    )
    assert "is not a carry record" in listed["reason"]
    with pytest.raises(CarryRefused, match="is not a carry record"):
        undo_carry(sample.chapter, applied["carry"])
    path.write_text("{", encoding="utf-8", newline="\n")
    with pytest.raises(CarryRefused, match="is not a carry record"):
        undo_carry(sample.chapter, applied["carry"])


@pytest.mark.parametrize(
    "changed",
    [
        {"written": None},
        {"written": [{"path": 3, "sha256": "x"}]},
        {"created": [{"path": "x"}]},
        {"snapshots": "one"},
        {"selection": {"kind": "section"}},
        {"position": None},
        {"choices": [{"flag": 1}]},
        {"citekeys": [1]},
        {"at": None},
    ],
)
def test_a_malformed_record_is_listed_not_undoable_with_a_reason_and_refused(sample, changed):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    _rewrite(applied, **changed)
    [listed] = carry_records(sample.chapter)
    [name] = changed
    assert (listed["readable"], listed["undoable"], listed["changed"]) == (False, False, None)
    assert f"its {name} is missing or malformed" in listed["reason"]
    assert listed["at"] == datetime.strptime(applied["carry"][:15], "%Y%m%d-%H%M%S").isoformat()
    _refused(sample.chapter, applied["carry"], f"its {name} is missing or malformed")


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


def _refused(target, carry, match):
    before = (_tree(), len(list_versions(target)))
    with pytest.raises(CarryRefused, match=match):
        undo_carry(target, carry)
    assert (_tree(), len(list_versions(target))) == before


@pytest.mark.parametrize(
    "source", ["content/../elsewhere.md", "content/drafts/dt-overview/staleness-chapter.md"]
)
def test_a_move_whose_source_is_not_another_draft_is_refused(sample, source):
    applied = _carried(sample.survey, sample.chapter, FOUR, move=True)
    _rewrite(applied, source=source)
    _refused(sample.chapter, applied["carry"], "as the source of a move, which is not another")


@pytest.mark.parametrize(
    "changed",
    [
        {"target": "content/drafts/dt-overview/staleness-tutorial.md"},
        {"id": "20261214-000000-abcd"},
        {"kind": "swap"},
    ],
)
def test_a_record_naming_another_target_or_id_or_kind_is_refused(sample, changed):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    _rewrite(applied, **changed)
    _refused(sample.chapter, applied["carry"], "is not the record of a carry")


def _named(applied, key, path):
    record = _record(None, applied)
    found = config.PROJECT_ROOT / path
    return {key: [*record[key], {"path": path, "sha256": _digest(found)}]}


@pytest.mark.parametrize(
    "key, path",
    [
        ("created", "stray.txt"),
        ("created", "content/drafts/dt-overview/survey.md"),
        ("created", "content/drafts/dt-overview/staleness-chapter.md"),
        ("written", "content/drafts/dt-overview/figures/sync-loop.tex"),
        ("written", "content/dossiers/dt-overview/survey/evidence.md"),
        ("written", "content/dossiers/dt-overview/staleness-chapter/steering.md"),
        ("created", "content/dossiers/dt-overview/staleness-chapter/steering.md"),
        ("written", "content/dossiers/dt-overview/staleness-chapter/revisions.md"),
    ],
)
def test_a_path_no_carry_of_that_kind_writes_refuses_the_whole_undo(sample, key, path):
    (config.PROJECT_ROOT / "stray.txt").write_text(
        "not the carry's\n", encoding="utf-8", newline="\n"
    )
    steering = sample.dossier(sample.chapter) / "steering.md"
    steering.write_text("steer\n", encoding="utf-8", newline="\n")
    applied = _carried(sample.survey, sample.chapter, FOUR)
    _rewrite(applied, **_named(applied, key, path))
    _refused(sample.chapter, applied["carry"], f"names {path}, which no copy writes")


def test_undo_snapshots_each_draft_it_writes_first(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR, move=True)
    carried = sample.chapter.read_bytes()
    undone = undo_carry(sample.chapter, applied["carry"])
    for draft, name in zip((sample.chapter, sample.survey), undone["snapshots"]):
        [snap] = [v for v in list_versions(draft) if v.path.name == name]
        assert snap.label.startswith("undo-carry-before-")
    [snap] = [v for v in list_versions(sample.chapter) if v.path.name == undone["snapshots"][0]]
    assert snap.source.read_bytes() == carried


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


def test_undo_warns_when_a_figure_it_deletes_is_used_by_a_sibling_draft(sample, elsewhere):
    applied = _carried(sample.survey, elsewhere, TWO)
    sibling = elsewhere.parent / "sibling.md"
    sibling.write_text(
        "# Sibling\n\n<!-- figure: figures/sync-loop -->\n\n![Cell](figures/cell%2Epng)\n",
        encoding="utf-8",
        newline="\n",
    )
    (elsewhere.parent / "plain.md").write_text("# Plain\n", encoding="utf-8", newline="\n")
    undone = undo_carry(elsewhere, applied["carry"])
    assert undone["warnings"] == [
        "content/drafts/other-topic/figures/sync-loop.tex was deleted, and sibling.md uses it.",
        "content/drafts/other-topic/figures/sync-loop.txt was deleted, and sibling.md uses it.",
        "content/drafts/other-topic/figures/cell.png was deleted, and sibling.md uses it.",
    ]
    assert not (elsewhere.parent / "figures" / "cell.png").exists()


def test_undo_of_a_copy_with_no_figure_warns_of_nothing(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    assert undo_carry(sample.chapter, applied["carry"])["warnings"] == []


def _everything():
    return {
        path: path.read_bytes()
        for path in sorted(config.CONTENT_DIR.rglob("*"))
        if path.is_file()
        and path.suffix != ".sqlite"
        and not {"versions", "authorship"} & set(path.parts)
    }


def _moved(sample, elsewhere):
    cited_only_in(sample.survey, "## 2.", "sample_dt_sync_2023")
    return _carried(sample.survey, elsewhere, TWO, move=True)


def _left_by_the_journal():
    folder = config.CONTENT_DIR / ".journal"
    journals = sorted(path.name for path in folder.glob("*.json")) if folder.is_dir() else []
    temps = config.CONTENT_DIR.rglob("*.jtmp")
    return journals + sorted(path.name for path in temps if "versions" not in path.parts)


def test_a_failing_delete_before_commit_undoes_nothing_and_the_carry_stays_undoable(
    sample, elsewhere, monkeypatch
):
    applied = _moved(sample, elsewhere)
    record = config.PROJECT_ROOT / applied["record"]
    carried = _everything()
    real = undo.inside

    def failing(path, roots):
        if path == record:
            raise OSError("disk full")
        return real(path, roots)

    monkeypatch.setattr(undo, "inside", failing)
    with pytest.raises(NotWritten, match="disk full"):
        undo_carry(elsewhere, applied["carry"])
    monkeypatch.setattr(undo, "inside", real)
    assert _everything() == carried
    assert _left_by_the_journal() == []
    assert carry_records(elsewhere)[0]["undoable"]
    undo_carry(elsewhere, applied["carry"])
    assert not record.exists()


@pytest.mark.parametrize("log", ["kept", "absent"])
def test_a_failing_log_write_undoes_nothing(sample, elsewhere, monkeypatch, log):
    applied = _moved(sample, elsewhere)
    if log == "absent":
        (sample.dossier(elsewhere) / "revisions.md").unlink()
    carried = _everything()
    real = _journal._write_file

    def failing(path, data):
        if path.name.startswith(".revisions.md.") and path.parent == sample.dossier(sample.survey):
            raise OSError("disk full")
        real(path, data)

    monkeypatch.setattr(_journal, "_write_file", failing)
    with pytest.raises(NotWritten, match="disk full"):
        undo_carry(elsewhere, applied["carry"])
    assert _everything() == carried
    assert _left_by_the_journal() == []


def test_an_undo_placement_failing_twice_names_the_unplaced_file(sample, elsewhere, monkeypatch):
    cited_only_in(sample.survey, "## 2.", "sample_dt_sync_2023")
    before = _tree()
    applied = _carried(sample.survey, elsewhere, TWO, move=True)
    real = _journal_steps._place_one

    def failing(entry, guard, overwritten):
        if entry["path"] == draft_relpath(sample.survey):
            raise OSError("disk full")
        real(entry, guard, overwritten)

    monkeypatch.setattr(_journal_steps, "_place_one", failing)
    undone = undo_carry(elsewhere, applied["carry"])
    assert undone["unplaced"] == [
        {"path": "content/drafts/dt-overview/survey.md", "reason": "disk full"}
    ]
    assert undone["overwritten"] == []
    assert not (config.PROJECT_ROOT / applied["record"]).exists()
    monkeypatch.setattr(_journal_steps, "_place_one", real)
    recover()
    assert _tree() == before
    assert _left_by_the_journal() == []


def test_an_undo_records_no_overwrite_or_unplaced_file(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    undone = undo_carry(sample.chapter, applied["carry"])
    assert (undone["overwritten"], undone["unplaced"]) == ([], [])
    assert _left_by_the_journal() == []


@pytest.mark.parametrize("edited", ["sections.md", "revisions.md"])
def test_an_edit_after_the_check_and_before_the_journal_is_refused(sample, monkeypatch, edited):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    path = sample.dossier(sample.chapter) / edited
    real = undo.run

    def edit_first(*args, **kwargs):
        path.write_bytes(path.read_bytes() + b"\nEdited.\n")
        return real(*args, **kwargs)

    monkeypatch.setattr(undo, "run", edit_first)
    with pytest.raises(Conflict, match=f"{draft_relpath(path)} changed"):
        undo_carry(sample.chapter, applied["carry"])
    assert (config.PROJECT_ROOT / applied["record"]).exists()
    assert _left_by_the_journal() == []


def test_an_append_to_the_log_after_it_is_read_is_refused(sample, monkeypatch):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    before = _tree()
    log = sample.dossier(sample.chapter) / "revisions.md"
    real = undo.dossier_edits.appended

    def append_after_read(text, block):
        log.write_bytes(log.read_bytes() + b"\nAppended meanwhile.\n")
        return real(text, block)

    monkeypatch.setattr(undo.dossier_edits, "appended", append_after_read)
    with pytest.raises(Conflict, match=f"{draft_relpath(log)} changed during the Undo"):
        undo_carry(sample.chapter, applied["carry"])
    assert log.read_bytes().endswith(b"Appended meanwhile.\n")
    assert (config.PROJECT_ROOT / applied["record"]).exists()
    assert {p: b for p, b in _tree().items() if p != log and "versions" not in p.parts} == {
        p: b for p, b in before.items() if p != log and "versions" not in p.parts
    }
    assert _left_by_the_journal() == []


def _crashing_after_one_placement(monkeypatch):
    real = _journal_steps._place_one
    placed = []

    def crashing(entry, guard, overwritten):
        if placed:
            raise KeyboardInterrupt
        placed.append(entry["path"])
        real(entry, guard, overwritten)

    monkeypatch.setattr(_journal_steps, "_place_one", crashing)
    return real


@pytest.mark.parametrize("next_", ["undo", "carry"])
def test_a_crash_mid_undo_is_finished_by_the_next_undo_or_carry_on_those_drafts(
    sample, monkeypatch, next_
):
    before = _tree()
    first = _carried(sample.survey, sample.chapter, FOUR)
    after_first = _tree()
    second = _carried(sample.survey, sample.chapter, FIVE)
    real = _crashing_after_one_placement(monkeypatch)
    with pytest.raises(KeyboardInterrupt):
        undo_carry(sample.chapter, second["carry"])
    monkeypatch.setattr(_journal_steps, "_place_one", real)
    journals = (config.CONTENT_DIR / ".journal").glob("*.json")
    assert [path.name.split(".")[1] for path in journals] == ["committed"]
    if next_ == "undo":
        undo_carry(sample.chapter, first["carry"])
        assert _tree() == before
    else:
        with pytest.raises(Conflict, match="changed since the carry was planned"):
            _carried(sample.survey, sample.chapter, FOUR)
        assert _tree() == after_first
    assert _left_by_the_journal() == []
    log = (sample.dossier(sample.chapter) / "revisions.md").read_text(encoding="utf-8")
    assert log.count(f"undid carry {second['carry']} ") == 1


def test_an_undo_that_cannot_recover_first_is_not_written(sample, monkeypatch):
    applied = _carried(sample.survey, sample.chapter, FOUR)

    def refused(_paths):
        raise PermissionError("read-only file system")

    monkeypatch.setattr(undo, "recover", refused)
    with pytest.raises(NotWritten) as raised:
        undo_carry(sample.chapter, applied["carry"])
    assert str(raised.value) == (
        "The Undo failed before anything was written: read-only file system. Nothing was changed."
    )
    assert (config.PROJECT_ROOT / applied["record"]).exists()


def test_a_file_undo_deleted_and_a_person_recreated_is_left_by_recovery(
    sample, elsewhere, monkeypatch
):
    applied = _carried(sample.survey, elsewhere, TWO)
    figure = elsewhere.parent / "figures" / "sync-loop.tex"
    log = sample.dossier(elsewhere) / "revisions.md"
    real = _journal_steps._place_one

    def failing(entry, guard, placing):
        if entry["path"] == draft_relpath(log):
            raise OSError("disk full")
        real(entry, guard, placing)

    monkeypatch.setattr(_journal_steps, "_place_one", failing)
    undone = undo_carry(elsewhere, applied["carry"])
    assert undone["unplaced"] == [{"path": draft_relpath(log), "reason": "disk full"}]
    assert not figure.exists()
    monkeypatch.setattr(_journal_steps, "_place_one", real)
    figure.write_bytes(b"mine")
    [(_txid, outcome)] = recover()
    assert outcome.unplaced == [
        {"path": draft_relpath(figure), "reason": "changed after it was placed"}
    ]
    assert figure.read_bytes() == b"mine"
    assert f"undid carry {applied['carry']} " in log.read_text(encoding="utf-8")
    assert _left_by_the_journal() == []


def _left_half_undone(sample, elsewhere, monkeypatch):
    first = _carried(sample.survey, elsewhere, TWO)
    second = _carried(sample.survey, elsewhere, FOUR)
    log = sample.dossier(elsewhere) / "revisions.md"
    real = _journal_steps._place_one

    def failing(entry, guard, placing):
        if entry["path"] == draft_relpath(log):
            raise OSError("disk full")
        real(entry, guard, placing)

    monkeypatch.setattr(_journal_steps, "_place_one", failing)
    undo_carry(elsewhere, second["carry"])
    monkeypatch.setattr(_journal_steps, "_place_one", real)
    log.write_text("mine\n", encoding="utf-8")
    return first["carry"], draft_relpath(log)


def test_an_undo_names_what_recovery_found_first(sample, elsewhere, monkeypatch):
    first, log = _left_half_undone(sample, elsewhere, monkeypatch)
    [note] = undo_carry(elsewhere, first)["notes"]
    assert note.startswith("[warning] Carry, Undo or rollback ")
    assert note.endswith(f" was finished over an edit made since to {log}.")


def test_a_refused_undo_names_what_recovery_found_first(sample, elsewhere, monkeypatch):
    first, log = _left_half_undone(sample, elsewhere, monkeypatch)
    (sample.dossier(elsewhere) / "sections.md").write_text("mine\n", encoding="utf-8")
    with pytest.raises(Conflict) as raised:
        undo_carry(elsewhere, first)
    assert "so nothing was undone. Carry, Undo or rollback " in str(raised.value)
    assert f" was finished over an edit made since to {log}." in str(raised.value)
    assert "sections.md: changed after it was placed." in str(raised.value)


def test_an_undo_with_nothing_to_recover_has_no_notes(sample):
    applied = _carried(sample.survey, sample.chapter, FOUR)
    assert undo_carry(sample.chapter, applied["carry"])["notes"] == []
