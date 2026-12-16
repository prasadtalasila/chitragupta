import os

import pytest

from chitragupta.core import config
from chitragupta.core._journal import journal_dir
from chitragupta.core.draft.carry.command import build_carry
from chitragupta.core.draft.carry.undo import carry_records, undo_carry
from chitragupta.core.draft.dossier._status import (
    NOT_YET_PRINTED,
    build_dossier_status,
    unfinished_carries,
)
from tests.core.draft.carry.conftest import abandoned
from tests.document_schemas import assert_matches_schema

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
