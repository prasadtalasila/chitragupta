import os
import threading

import pytest

from chitragupta.core import config, report_staging, review, text_digest
from chitragupta.core.draft.dossier import archive
from chitragupta.core.review import _run_record
from tests.conftest import content_draft
from tests.substitutes import fresh_filing_gate


@pytest.fixture(autouse=True)
def gate(monkeypatch):
    fresh_filing_gate(monkeypatch)


@pytest.fixture
def draft(isolated_config):
    path = content_draft(config, "drafts/t/survey.md")
    path.write_text("# Survey\n", encoding="utf-8")
    return path


def run(draft, body="new", seconds=1.0):
    review.write(draft, "uncited", body, ["md"])
    review.write_json(draft, "uncited", {"aid": "uncited", "draft": str(draft), "body": body})
    _run_record.record(draft, "uncited", seconds)


def held(draft):
    folder = review.report_path(draft, "uncited").parent
    return {p.name: p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_a_finished_run_moves_its_files_into_place_and_leaves_no_folder(draft):
    with report_staging.filing(draft):
        run(draft)
        assert not review.report_path(draft, "uncited").exists()
    assert sorted(held(draft)) == [
        "survey.uncited.json",
        "survey.uncited.md",
        "survey.uncited.run.json",
    ]
    assert not list(review.report_path(draft, "uncited").parent.glob(".staging-*"))


@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt])
def test_a_run_that_does_not_finish_changes_nothing(draft, error):
    run(draft, "old")
    before = held(draft)
    with pytest.raises(error), report_staging.filing(draft):
        run(draft, "new", 9.0)
        raise error()
    assert held(draft) == before


def test_the_envelope_names_the_digest_the_run_started_from(draft):
    started = text_digest.file_digest(draft)
    with report_staging.filing(draft):
        draft.write_text("# Saved during the run\n", encoding="utf-8")
        assert review.envelope(draft, "uncited", "c")["draft_digest"] == started
    assert "draft_digest" not in review.envelope(draft, "uncited", "c")


def test_the_files_move_the_report_first_and_the_run_record_last(draft, monkeypatch):
    moved = []
    real = os.replace

    def replace(source, target):
        moved.append(os.path.basename(target))
        real(source, target)

    with report_staging.filing(draft):
        run(draft)
        pdf = report_staging.staged(review.report_path(draft, "uncited", "pdf"))
        pdf.write_bytes(b"%PDF")
        monkeypatch.setattr(report_staging.os, "replace", replace)
    assert [name for name in moved if ".tmp-" not in name] == [
        "survey.uncited.md",
        "survey.uncited.json",
        "survey.uncited.pdf",
        "survey.uncited.run.json",
    ]


def test_a_closed_gate_discards_the_run_and_its_folder(draft):
    run(draft, "old")
    before = held(draft)
    with report_staging.filing(draft):
        run(draft, "new", 9.0)
        assert report_staging.close() is True
        assert report_staging.closed() is True
        report_staging.discard()
        assert held(draft) == before
    assert held(draft) == before


def test_the_gate_refuses_to_close_once_the_outermost_run_has_filed(draft):
    with report_staging.filing(draft):
        with report_staging.filing(draft):
            run(draft)
        assert report_staging.close() is True
    with report_staging.filing(draft):
        run(draft)
    assert report_staging.close() is True


def test_close_is_too_late_after_a_filing(draft):
    with report_staging.filing(draft):
        run(draft)
    assert report_staging.close() is False


def test_a_nested_run_files_on_its_own(draft):
    with pytest.raises(RuntimeError), report_staging.filing(draft):
        with report_staging.filing(draft):
            run(draft, "inner")
        assert review.report_path(draft, "uncited").read_text(encoding="utf-8") == "inner"
        raise RuntimeError


def test_an_old_folder_a_killed_run_left_is_cleared_and_a_new_one_kept(draft):
    folder = review.report_path(draft, "uncited").parent
    old, new = folder / ".staging-old", folder / ".staging-new"
    for each in (old, new):
        each.mkdir(parents=True)
    os.utime(old, (0, 0))
    with report_staging.filing(draft):
        run(draft)
    assert not old.exists()
    assert new.exists()


def test_a_run_over_a_missing_draft_has_no_digest(draft):
    with report_staging.filing(draft.with_name("gone.md")):
        assert report_staging.digest_of(draft.with_name("gone.md")) is None


def test_the_gate_waits_for_a_filing_under_way(draft, monkeypatch):
    moving, go = threading.Event(), threading.Event()
    real = os.replace

    def replace(source, target):
        moving.set()
        assert go.wait(5)
        real(source, target)

    def filing():
        with report_staging.filing(draft):
            run(draft)
            monkeypatch.setattr(report_staging.os, "replace", replace)

    worker = threading.Thread(target=filing)
    worker.start()
    assert moving.wait(5)
    answers = []
    closer = threading.Thread(target=lambda: answers.append(report_staging.close()))
    closer.start()
    closer.join(0.2)
    assert closer.is_alive()
    go.set()
    worker.join(5)
    closer.join(5)
    assert answers == [False]


def test_a_run_inside_another_draft_finds_the_outer_digest(draft):
    other = draft.with_name("other.md")
    other.write_text("# Other\n", encoding="utf-8")
    with report_staging.filing(draft), report_staging.filing(other):
        assert report_staging.digest_of(draft) == text_digest.file_digest(draft)


def test_a_backup_leaves_out_what_a_killed_run_left(draft):
    run(draft)
    left = review.report_path(draft, "uncited").parent / ".staging-old"
    left.mkdir()
    (left / "survey.uncited.md").write_text("half", encoding="utf-8")
    names = [name for _, name in archive.bundle_members(["t/survey"], with_rendered=True)]
    assert any(name.endswith("survey.uncited.md") for name in names)
    assert not any(".staging-" in name for name in names)
