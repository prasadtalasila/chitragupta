import hashlib
import json
import os

import pytest

from chitragupta.core import config
from chitragupta.core.draft.carry import CarryRefused, apply, put_back
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.plan import Request, plan_carry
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
        if path.is_file() and path.suffix != ".sqlite" and "versions" not in path.parts
    }


def test_a_write_failing_mid_move_puts_back_every_file_written_and_leaves_no_record(
    sample, elsewhere, monkeypatch
):
    cited_only_in(sample.survey, "## 2.", "sample_dt_sync_2023")
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO, move=True))
    pruned = sample.dossier(sample.survey) / "evidence.md"
    assert pruned in plan.writes and plan.created
    before = _content()
    written = []
    real = apply.write_atomically

    def failing(path, raw):
        if path == pruned:
            raise OSError("disk full")
        written.append(path)
        real(path, raw)

    monkeypatch.setattr(apply, "write_atomically", failing)
    with pytest.raises(OSError, match="disk full"):
        apply_carry(plan)
    assert sample.survey in written
    assert written.index(elsewhere) < written.index(sample.survey)
    assert _content() == before
    assert not (sample.dossier(elsewhere) / "carries").exists()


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


def _dirs():
    return {path for path in config.CONTENT_DIR.rglob("*") if path.is_dir()}


def _move(sample, elsewhere):
    cited_only_in(sample.survey, "## 2.", "sample_dt_sync_2023")
    return plan_carry(sample.survey, elsewhere, Request(section=TWO, move=True))


def test_a_failing_record_write_puts_back_every_file_and_removes_the_folders_it_made(
    sample, elsewhere, monkeypatch
):
    plan = _move(sample, elsewhere)
    before, folders = _content(), _dirs()
    real = apply.write_atomically

    def failing(path, raw):
        if path.parent.name == "carries":
            raise OSError("disk full")
        real(path, raw)

    monkeypatch.setattr(apply, "write_atomically", failing)
    with pytest.raises(OSError, match="disk full"):
        apply_carry(plan)
    assert _content() == before
    assert not (elsewhere.parent / "figures").exists()
    assert not (sample.dossier(elsewhere) / "carries").exists()
    assert _dirs() - folders == {path for path in _dirs() - folders if "versions" in path.parts}


def test_a_failing_append_undoes_the_whole_carry_and_the_entries_already_appended(
    sample, elsewhere, monkeypatch
):
    plan = _move(sample, elsewhere)
    assert len(plan.appends) == 2
    before = _content()
    real = apply.append
    calls = []

    def failing(path, text):
        calls.append(path)
        if len(calls) == 2:
            raise OSError("disk full")
        real(path, text)

    monkeypatch.setattr(apply, "append", failing)
    with pytest.raises(OSError, match="disk full"):
        apply_carry(plan)
    assert _content() == before
    assert not (sample.dossier(elsewhere) / "carries").exists()


def test_a_failing_put_back_tries_every_file_and_names_those_left_and_the_snapshots(
    sample, elsewhere, monkeypatch
):
    plan = _move(sample, elsewhere)
    pruned = sample.dossier(sample.survey) / "evidence.md"
    before = _content()
    real = apply.write_atomically
    seen = []

    def failing(path, raw):
        seen.append(path)
        if (path, seen.count(path)) in {(pruned, 1), (sample.survey, 2)}:
            raise OSError("disk full")
        real(path, raw)

    monkeypatch.setattr(apply, "write_atomically", failing)
    monkeypatch.setattr(put_back, "write_atomically", failing)
    with pytest.raises(put_back.PutBackFailed) as raised:
        apply_carry(plan)
    message = str(raised.value)
    assert "content/drafts/dt-overview/survey.md" in message
    assert message.count("carry-before-") == 2
    assert isinstance(raised.value.__cause__, OSError)
    after = _content()
    assert after[sample.survey] != before[sample.survey]
    assert {path: raw for path, raw in after.items() if path != sample.survey} == {
        path: raw for path, raw in before.items() if path != sample.survey
    }


def test_an_interrupt_after_a_write_lands_still_puts_that_file_back(sample, elsewhere, monkeypatch):
    plan = _move(sample, elsewhere)
    before = _content()
    real = apply.write_atomically

    def interrupted(path, raw):
        real(path, raw)
        if path == sample.survey:
            raise KeyboardInterrupt

    monkeypatch.setattr(apply, "write_atomically", interrupted)
    with pytest.raises(KeyboardInterrupt):
        apply_carry(plan)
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
        made.parent.mkdir()
        made.write_bytes(b"someone else's")
        return held

    monkeypatch.setattr(apply, "_stale", stale)
    before = _content()
    with pytest.raises(Conflict, match="figures/cell.png was created since"):
        apply_carry(plan)
    assert _content() == {**before, made: b"someone else's"}


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_folder_turned_symlink_before_the_put_back_is_left_alone_and_named(
    sample, elsewhere, monkeypatch, tmp_path
):
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    figures = elsewhere.parent / "figures"
    outside = tmp_path / "outside"
    before = elsewhere.read_bytes()
    real = apply.write_atomically

    def swapping(path, raw):
        if path.parent.name == "carries":
            figures.rename(outside)
            figures.symlink_to(outside, target_is_directory=True)
            raise OSError("disk full")
        real(path, raw)

    monkeypatch.setattr(apply, "write_atomically", swapping)
    with pytest.raises(put_back.PutBackFailed) as raised:
        apply_carry(plan)
    assert sorted(path.name for path in outside.iterdir()) == [
        "cell.png",
        "sync-loop.tex",
        "sync-loop.txt",
    ]
    assert "content/drafts/other-topic/figures/cell.png" in str(raised.value)
    assert "carry-before-" in str(raised.value)
    assert figures.is_symlink()
    assert elsewhere.read_bytes() == before
