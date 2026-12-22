import hashlib
import json
import os
import shutil

import pytest

from chitragupta.core import _journal, _journal_steps, config
from chitragupta.core._journal import NotWritten, recover
from chitragupta.core.draft.carry import CarryRefused, apply
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._versions import list_versions
from chitragupta.core.refusals import Conflict
from tests.core.draft.carry.conftest import REJECTED_ROW, cited_only_in, extend

TWO = "2. Keeping the twin true"
FOUR = "4. Integrating with everything else"


def _record(draft, sample, applied):
    return json.loads((sample.dossier(draft) / "carries" / f"{applied['carry']}.json").read_text())


def test_a_copy_writes_the_planned_bytes_after_snapshotting_the_target(sample):
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    before = sample.chapter.read_bytes()
    applied = apply_carry(plan)
    for path, raw in plan.writes.items():
        assert path.read_bytes() == raw
    [snapshot] = list_versions(sample.chapter)
    assert snapshot.label.startswith("carry-before-")
    assert snapshot.source.read_bytes() == before
    assert (
        (snapshot.path / "dossier" / "rejected.md")
        .read_text(encoding="utf-8")
        .endswith(REJECTED_ROW)
    )
    assert applied["snapshots"] == [snapshot.path.name]
    assert list_versions(sample.survey) == []


def test_the_record_names_every_file_with_its_digest_and_the_removed_row(sample, elsewhere):
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    applied = apply_carry(plan)
    record = _record(elsewhere, sample, applied)
    assert record["kind"] == "copy"
    assert record["source"] == "content/drafts/dt-overview/survey.md"
    assert record["selection"]["value"] == TWO
    assert {entry["path"] for entry in record["created"]} == {
        "content/drafts/other-topic/figures/sync-loop.tex",
        "content/drafts/other-topic/figures/sync-loop.txt",
        "content/drafts/other-topic/figures/cell.png",
    }
    for entry in record["written"] + record["created"]:
        found = sample.survey.parents[3] / entry["path"]
        assert hashlib.sha256(found.read_bytes()).hexdigest() == entry["sha256"]
    assert record["figures"] == ["figures/sync-loop", "figures/cell.png"]
    assert record["glossary"] == []
    assert applied["record"].startswith("content/dossiers/other-topic/notes/carries/")


def test_a_reopening_move_snapshots_both_logs_both_and_records_the_row(sample):
    applied = apply_carry(
        plan_carry(sample.survey, sample.chapter, Request(section=FOUR, move=True))
    )
    record = _record(sample.chapter, sample, applied)
    assert record["kind"] == "move"
    assert record["removed_rejected_rows"] == [REJECTED_ROW.rstrip("\n")]
    assert record["citekeys"] == ["sample_std_interop_2021"]
    assert len(applied["snapshots"]) == 2
    assert FOUR not in sample.survey.read_text(encoding="utf-8")
    target_log = (sample.dossier(sample.chapter) / "revisions.md").read_text(encoding="utf-8")
    assert "\n\n## " in target_log
    assert "carried in (move) from content/drafts/dt-overview/survey.md" in target_log
    source_log = (sample.dossier(sample.survey) / "revisions.md").read_text(encoding="utf-8")
    assert source_log.endswith("Evidence blocks pruned: none.\n\n")


def test_anything_changed_since_the_plan_refuses_and_writes_nothing(sample):
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    rejected.write_text(rejected.read_text(encoding="utf-8") + "\n", encoding="utf-8", newline="\n")
    before = sample.chapter.read_bytes()
    with pytest.raises(Conflict, match="rejected.md changed since"):
        apply_carry(plan)
    assert sample.chapter.read_bytes() == before
    assert list_versions(sample.chapter) == []


def test_the_record_names_the_glossary_terms_and_the_created_math_md(sample, elsewhere):
    extend(sample)
    applied = apply_carry(plan_carry(sample.survey, elsewhere, Request(section="5. Gaps")))
    record = _record(elsewhere, sample, applied)
    assert record["glossary"] == ["Read time (RT)"]
    assert "content/dossiers/other-topic/notes/math.md" in {e["path"] for e in record["created"]}
    assert (sample.dossier(elsewhere) / "math.md").read_text(encoding="utf-8").startswith("| ASCII")


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlink_where_math_md_will_be_created_is_refused_at_apply(sample, elsewhere, tmp_path):
    extend(sample)
    plan = plan_carry(sample.survey, elsewhere, Request(section="5. Gaps"))
    outside = tmp_path / "math.md"
    (sample.dossier(elsewhere) / "math.md").symlink_to(outside)
    before = elsewhere.read_bytes()
    with pytest.raises(CarryRefused, match="symlink"):
        apply_carry(plan)
    assert not outside.exists()
    assert elsewhere.read_bytes() == before


def test_a_rejected_row_added_for_a_carried_key_after_the_plan_refuses(sample):
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    with rejected.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write("| `sample_dt_sync_2023` | sync | off topic after all |\n")
    before = sample.chapter.read_bytes()
    with pytest.raises(Conflict, match="rejected.md changed since"):
        apply_carry(plan)
    assert sample.chapter.read_bytes() == before


def test_a_reused_figure_changed_beside_the_target_after_the_plan_refuses(sample, elsewhere):
    made = elsewhere.parent / "figures"
    made.mkdir()
    for name in ("sync-loop.tex", "sync-loop.txt", "cell.png"):
        (made / name).write_bytes((sample.survey.parent / "figures" / name).read_bytes())
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    assert [f["action"] for f in plan.files] == ["reused", "reused"]
    (made / "sync-loop.tex").write_text("changed\n", encoding="utf-8", newline="\n")
    with pytest.raises(Conflict, match="sync-loop.tex changed since"):
        apply_carry(plan)


def _content():
    return {
        path: path.read_bytes()
        for path in sorted(config.CONTENT_DIR.rglob("*"))
        if path.is_file()
        and path.suffix != ".sqlite"
        and not {"versions", "authorship"} & set(path.parts)
        and ".journal" not in path.parts
    }


def _left_by_the_journal():
    folder = config.CONTENT_DIR / ".journal"
    journals = sorted(path.name for path in folder.glob("*.json")) if folder.is_dir() else []
    return journals + sorted(path.name for path in config.CONTENT_DIR.rglob("*.jtmp"))


def _dirs():
    return {
        path
        for path in config.CONTENT_DIR.rglob("*")
        if path.is_dir() and path != config.CONTENT_DIR / ".journal"
    }


def _move(sample, elsewhere):
    cited_only_in(sample.survey, "## 2.", "sample_dt_sync_2023")
    return plan_carry(sample.survey, elsewhere, Request(section=TWO, move=True))


def _staging(monkeypatch, fails, error):
    real = _journal._write_file

    def failing(path, data):
        if path.name.startswith(f".{fails.name}.") and path.parent == fails.parent:
            raise error
        real(path, data)

    monkeypatch.setattr(_journal, "_write_file", failing)


def test_a_write_failing_mid_move_writes_nothing_and_leaves_no_record(
    sample, elsewhere, monkeypatch
):
    plan = _move(sample, elsewhere)
    pruned = sample.dossier(sample.survey) / "evidence.md"
    assert pruned in plan.writes and plan.created
    before = _content()
    _staging(monkeypatch, pruned, OSError("disk full"))
    with pytest.raises(NotWritten, match="disk full"):
        apply_carry(plan)
    assert _content() == before
    assert _left_by_the_journal() == []
    assert not (sample.dossier(elsewhere) / "carries").exists()


def test_an_interrupt_while_staging_writes_nothing(sample, elsewhere, monkeypatch):
    plan = _move(sample, elsewhere)
    before, folders = _content(), _dirs()
    record = sample.dossier(elsewhere) / "carries" / "x.json"
    monkeypatch.setattr(
        _journal, "_write_file", _only_in(_journal._write_file, record.parent, KeyboardInterrupt)
    )
    with pytest.raises(KeyboardInterrupt):
        apply_carry(plan)
    assert _content() == before
    assert _left_by_the_journal() == []
    assert not (elsewhere.parent / "figures").exists()
    assert {
        path for path in _dirs() - folders if not {"versions", "authorship"} & set(path.parts)
    } == set()


def _only_in(real, folder, error):
    def failing(path, data):
        if path.parent == folder:
            raise error
        real(path, data)

    return failing


def _unplaceable(monkeypatch, path):
    real = _journal_steps._place_one

    def failing(entry, guard, overwritten):
        if entry["path"] == draft_relpath(path):
            raise OSError("disk full")
        real(entry, guard, overwritten)

    monkeypatch.setattr(_journal_steps, "_place_one", failing)
    return real


def test_a_placement_failing_twice_still_carries_and_names_the_unplaced_file(
    sample, elsewhere, monkeypatch
):
    plan = _move(sample, elsewhere)
    real = _unplaceable(monkeypatch, sample.survey)
    applied = apply_carry(plan)
    assert applied["unplaced"] == [
        {"path": "content/drafts/dt-overview/survey.md", "reason": "disk full"}
    ]
    assert applied["overwritten"] == []
    assert (config.PROJECT_ROOT / applied["record"]).is_file()
    assert elsewhere.read_bytes() == plan.writes[elsewhere]
    assert sample.survey.read_bytes() != plan.writes[sample.survey]
    monkeypatch.setattr(_journal_steps, "_place_one", real)
    recover()
    assert sample.survey.read_bytes() == plan.writes[sample.survey]
    assert _left_by_the_journal() == []


def test_a_carry_records_no_overwrite_or_unplaced_file(sample):
    applied = apply_carry(plan_carry(sample.survey, sample.chapter, Request(section=FOUR)))
    assert (applied["overwritten"], applied["unplaced"]) == ([], [])
    assert _left_by_the_journal() == []


def test_a_write_outside_both_drafts_directories_is_refused_and_nothing_is_written(
    sample, tmp_path
):
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    stray = tmp_path / "stray.md"
    plan.writes[stray] = b"x"
    before = _content()
    with pytest.raises(CarryRefused, match="outside the directories"):
        apply_carry(plan)
    assert not stray.exists()
    assert _content() == before


def test_a_planned_new_file_made_by_someone_else_since_is_refused_and_kept(
    sample, elsewhere, monkeypatch
):
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    made = elsewhere.parent / "figures" / "cell.png"
    assert made in plan.created
    real = apply._stale

    def stale(found):
        held = real(found)
        if not made.exists():
            made.parent.mkdir()
            made.write_bytes(b"someone else's")
        return held

    monkeypatch.setattr(apply, "_stale", stale)
    before = _content()
    with pytest.raises(Conflict, match="figures/cell.png was created since"):
        apply_carry(plan)
    assert _content() == {**before, made: b"someone else's"}
    assert _left_by_the_journal() == []


def test_an_edit_after_the_check_and_before_the_journal_is_refused(sample, monkeypatch):
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FOUR))
    rejected = sample.dossier(sample.chapter) / "rejected.md"
    real = apply.run

    def edited(*args, **kwargs):
        rejected.write_bytes(rejected.read_bytes() + b"\n")
        return real(*args, **kwargs)

    monkeypatch.setattr(apply, "run", edited)
    before = sample.chapter.read_bytes()
    with pytest.raises(Conflict, match="rejected.md changed since"):
        apply_carry(plan)
    assert sample.chapter.read_bytes() == before
    assert _left_by_the_journal() == []
    assert not (sample.dossier(sample.chapter) / "carries").exists()


def _symlinked(folder, real):
    real.parent.mkdir(parents=True, exist_ok=True)
    folder.rename(real)
    folder.symlink_to(real, target_is_directory=True)


def _beside(folder):
    return folder.with_name(f"{folder.name}-real")


def _linked_topic(side, top):
    drafts, dossiers = config.DRAFTS_DIR / top, config.DOSSIERS_DIR / top
    if side == "draft":
        _symlinked(drafts, _beside(drafts))
        dossiers.rename(_beside(dossiers))
    else:
        _symlinked(dossiers, _beside(dossiers))


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
@pytest.mark.parametrize("side", ["draft", "dossier"])
def test_a_symlinked_topic_folder_is_refused_before_any_write(sample, elsewhere, side):
    _linked_topic(side, "other-topic")
    plan = plan_carry(sample.survey, elsewhere, Request(section=FOUR))
    before, folders = _content(), _dirs()
    with pytest.raises(CarryRefused, match="symlink"):
        apply_carry(plan)
    assert _content() == before
    assert _dirs() == folders
    assert _left_by_the_journal() == []


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_topic_folder_swapped_for_a_symlink_after_the_plan_is_refused_at_apply(sample, elsewhere):
    plan = plan_carry(sample.survey, elsewhere, Request(section=FOUR))
    _linked_topic("dossier", "other-topic")
    before, folders = _content(), _dirs()
    with pytest.raises(CarryRefused, match="symlink"):
        apply_carry(plan)
    assert _content() == before
    assert _dirs() == folders
    assert _left_by_the_journal() == []


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_topic_folder_swapped_for_a_symlink_after_staging_leaves_its_files_unplaced(
    sample, elsewhere, monkeypatch
):
    plan = plan_carry(sample.survey, elsewhere, Request(section=FOUR))
    folder = config.DOSSIERS_DIR / "other-topic"
    real = _beside(folder)
    stage = _journal._Transaction.stage

    def swapped(transaction):
        stage(transaction)
        _symlinked(folder, real)

    monkeypatch.setattr(_journal._Transaction, "stage", swapped)
    before = {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}
    applied = apply_carry(plan)
    unplaced = {found["path"] for found in applied["unplaced"]}
    assert unplaced and all(path.startswith("content/dossiers/other-topic/") for path in unplaced)
    assert elsewhere.read_bytes() == plan.writes[elsewhere]
    for path, raw in before.items():
        assert (real / path.relative_to(folder)).read_bytes() == raw
    assert not list((real / "notes" / "carries").glob("*.json"))


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlinked_topic_folder_is_refused_at_plan_from_relative_paths(
    sample, elsewhere, monkeypatch
):
    _linked_topic("draft", "other-topic")
    monkeypatch.chdir(config.PROJECT_ROOT)
    survey, target = (path.relative_to(config.PROJECT_ROOT) for path in (sample.survey, elsewhere))
    with pytest.raises(CarryRefused, match="symlink"):
        plan_carry(survey, target, Request(section=TWO))


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlinked_topic_folder_figures_would_be_copied_into_is_refused_at_plan(
    sample, elsewhere
):
    _linked_topic("draft", "other-topic")
    with pytest.raises(CarryRefused, match="symlink"):
        plan_carry(sample.survey, elsewhere, Request(section=TWO))


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlinked_nested_topic_folder_is_refused(sample):
    nested = config.DRAFTS_DIR / "nest" / "deep" / "notes.md"
    nested.parent.mkdir(parents=True)
    shutil.copyfile(sample.chapter, nested)
    shutil.copytree(sample.dossier(sample.chapter), config.DOSSIERS_DIR / "nest/deep/notes")
    _linked_topic("draft", "nest")
    before, folders = _content(), _dirs()
    with pytest.raises(CarryRefused, match="symlink"):
        apply_carry(plan_carry(sample.survey, nested, Request(section=FOUR)))
    assert _content() == before
    assert _dirs() == folders


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
@pytest.mark.parametrize("side", ["drafts", "dossiers"])
def test_a_symlinked_content_drafts_folder_is_allowed(sample, elsewhere, tmp_path, side):
    _symlinked(config.CONTENT_DIR / side, tmp_path / "real" / side)
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    applied = apply_carry(plan)
    assert (applied["overwritten"], applied["unplaced"]) == ([], [])
    for path, raw in plan.writes.items():
        assert path.read_bytes() == raw
    assert (config.PROJECT_ROOT / applied["record"]).is_file()
    assert _left_by_the_journal() == []


def test_a_carry_planned_from_relative_paths_places_every_file(sample, monkeypatch):
    monkeypatch.chdir(config.PROJECT_ROOT)
    survey, chapter = (
        path.relative_to(config.PROJECT_ROOT) for path in (sample.survey, sample.chapter)
    )
    plan = plan_carry(survey, chapter, Request(section=FOUR, move=True))
    applied = apply_carry(plan)
    assert (applied["overwritten"], applied["unplaced"]) == ([], [])
    assert sample.chapter.read_bytes() == plan.writes[chapter]
    assert _left_by_the_journal() == []
