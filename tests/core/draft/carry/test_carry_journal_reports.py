import os

import pytest

from chitragupta.core import config
from chitragupta.core._journal import journal_dir
from chitragupta.core.draft.carry.command import build_carry
from chitragupta.core.draft.carry.listing import carry_records
from chitragupta.core.draft.carry.undo import undo_carry
from chitragupta.core.draft.dossier import _archive
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._rollback import (
    build_dossier_rollback,
    rollback,
    take_cli_snapshot,
)
from chitragupta.core.draft.dossier._status import (
    NOT_YET_PRINTED,
    build_dossier_status,
    unfinished_carries,
)
from chitragupta.core.draft.dossier._versions import list_versions
from chitragupta.core.refusals import Conflict
from tests.core.draft.carry.conftest import abandoned
from tests.document_schemas import assert_matches_schema
from tests.substitutes import before_placing_a_file

FOUR = "4. Integrating with everything else"


def _content():
    return {
        path: path.read_bytes() for path in sorted(config.CONTENT_DIR.rglob("*")) if path.is_file()
    }


@pytest.mark.parametrize("where", ["draft", "dossier"])
def test_a_journal_on_the_draft_or_its_dossier_is_unfinished_and_nothing_is_written(
    sample, monkeypatch, where
):
    failing = sample.chapter if where == "draft" else sample.dossier(sample.chapter) / "evidence.md"
    carry = abandoned(sample, monkeypatch, failing)
    before = _content()
    assert unfinished_carries(sample.chapter) == [carry]
    assert unfinished_carries(sample.tutorial) == []
    assert _content() == before


def test_no_journal_folder_reports_nothing(sample):
    assert unfinished_carries(sample.chapter) == []
    assert not journal_dir().exists()


def test_dossier_status_reports_an_unfinished_carry_and_writes_nothing(sample, monkeypatch):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    before = _content()
    as_json = build_dossier_status(str(sample.chapter), as_json=True)
    assert as_json["dossiers"][0]["unfinished_carries"] == [carry]
    assert_matches_schema({k: v for k, v in as_json.items() if k not in NOT_YET_PRINTED})
    assert _content() == before


def test_dossier_status_of_a_finished_draft_names_no_carry(sample):
    payload = build_dossier_status(str(sample.chapter))
    assert payload["dossiers"][0]["unfinished_carries"] == []


def test_dossier_status_of_a_dossier_whose_draft_is_gone_reports_its_journal(sample, monkeypatch):
    carry = abandoned(sample, monkeypatch, sample.dossier(sample.chapter) / "evidence.md")
    sample.chapter.unlink()
    payload = build_dossier_status(str(sample.dossier(sample.chapter)))
    assert payload["dossiers"][0]["unfinished_carries"] == [carry]


def test_a_dry_run_reports_and_does_not_recover(sample, monkeypatch):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    before = _content()
    dry = build_carry(str(sample.survey), str(sample.chapter), FOUR)
    assert dry["unfinished"] == [carry]
    assert_matches_schema(dry)
    assert _content() == before


def test_a_dry_run_from_the_draft_an_unfinished_journal_names_reports_it(sample, monkeypatch):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    dry = build_carry(str(sample.chapter), str(sample.tutorial), "3.1 Motivation")
    assert dry["unfinished"] == [carry]


def test_a_dry_run_with_nothing_unfinished_names_no_journal(sample):
    dry = build_carry(str(sample.survey), str(sample.chapter), FOUR)
    assert dry["unfinished"] == []


def test_an_apply_reports_no_unfinished_journal(sample, monkeypatch):
    abandoned(sample, monkeypatch, sample.chapter)
    found = build_carry(str(sample.survey), str(sample.tutorial), FOUR, apply=True)
    assert found["unfinished"] == []


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_move_spelled_through_a_symlink_to_the_project_carries_whole(sample, elsewhere, tmp_path):
    link = tmp_path / "project-link"
    link.symlink_to(config.PROJECT_ROOT, target_is_directory=True)

    def spelled(draft):
        return str(link / draft.relative_to(config.PROJECT_ROOT))

    found = build_carry(spelled(sample.survey), spelled(elsewhere), FOUR, move=True, apply=True)
    assert (found["unplaced"], found["overwritten"]) == ([], [])
    assert FOUR in elsewhere.read_text(encoding="utf-8")
    assert FOUR not in sample.survey.read_text(encoding="utf-8")
    assert sorted(path.name for path in journal_dir().iterdir()) == [".lock"]
    [listed] = carry_records(elsewhere)
    assert (listed["id"], listed["undoable"]) == (found["carry"], True)
    undo_carry(elsewhere, found["carry"])
    assert FOUR in sample.survey.read_text(encoding="utf-8")


def _in_flight_refusal(what, carry):
    return (
        f"{what} was refused: an unfinished carry, Undo or rollback "
        f"(content/.journal/{carry}.committed.json) still has files to place here. The next "
        "carry, Undo or rollback on the draft, or the next webapp start, finishes it. Nothing "
        "was written."
    )


def test_a_rollback_finishes_an_unfinished_carry_on_its_draft_then_rolls_back(sample, monkeypatch):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    version = list_versions(sample.chapter)[-1]
    held = version.source.read_bytes()
    rolled = build_dossier_rollback(str(sample.chapter), version.path.name, force=True)
    assert rolled["performed"] is True
    assert sample.chapter.read_bytes() == held
    assert not list(journal_dir().glob(f"{carry}.*.json"))


def test_a_rollback_is_refused_while_an_unfinished_carry_cannot_be_finished(sample, monkeypatch):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    before_placing_a_file(monkeypatch, _disk_full)
    version = list_versions(sample.chapter)[-1].path.name
    count = len(list_versions(sample.chapter))
    before = _content()
    with pytest.raises(Conflict) as raised:
        rollback(sample.chapter, version)
    assert str(raised.value) == _in_flight_refusal("The rollback", carry)
    assert raised.value.http_status == 409
    with pytest.raises(Conflict):
        build_dossier_rollback(str(sample.chapter), version, force=True)
    assert _content() == before
    assert len(list_versions(sample.chapter)) == count
    assert build_dossier_rollback(str(sample.chapter), version)["performed"] is False


def _disk_full(_entry):
    raise OSError("disk full")


def test_a_restore_while_a_carry_is_unfinished_is_refused_and_writes_nothing(
    sample, monkeypatch, tmp_path
):
    bundle, _ = _archive.export([], tmp_path / "bundle.tar.gz")
    carry = abandoned(sample, monkeypatch, sample.chapter)
    before = _content()
    with pytest.raises(Conflict) as raised:
        _archive.restore(bundle, force=True)
    assert str(raised.value) == _in_flight_refusal("The restore", carry)
    assert _content() == before
    assert not _archive.restore(bundle).performed


def test_a_rollback_of_a_draft_no_unfinished_carry_names_goes_ahead(sample, monkeypatch):
    abandoned(sample, monkeypatch, sample.chapter)
    version = take_cli_snapshot(sample.tutorial, "test").path.name
    sample.tutorial.write_text("# Edited\n", encoding="utf-8")
    assert draft_relpath(sample.tutorial) in rollback(sample.tutorial, version)["restored"]
    assert sample.tutorial.read_text(encoding="utf-8") != "# Edited\n"
