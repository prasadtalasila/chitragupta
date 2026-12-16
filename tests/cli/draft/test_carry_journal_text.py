from chitragupta.cli.draft._dossier_status import render_status
from chitragupta.cli.draft.carry import render_text
from chitragupta.core.draft.carry.command import build_carry
from chitragupta.core.draft.dossier._status import build_dossier_status
from tests.core.draft.carry.conftest import abandoned, sample  # noqa: F401
from tests.core.draft.conftest import project  # noqa: F401

FOUR = "4. Integrating with everything else"


def test_dossier_status_prints_one_line_per_unfinished_carry(sample, monkeypatch):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    assert (
        f"Unfinished carry {carry}: the next carry or Undo on this draft, or the next webapp "
        "start, finishes it.\n"
    ) in render_status(build_dossier_status(str(sample.chapter)))


def test_dossier_status_of_a_finished_draft_prints_no_unfinished_line(sample):
    assert "Unfinished carry" not in render_status(build_dossier_status(str(sample.chapter)))


def test_a_dry_run_prints_one_line_per_unfinished_carry(sample, monkeypatch):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    assert (
        f"Unfinished carry {carry}: the next carry or Undo on these drafts, or the next webapp "
        "start, finishes it.\n"
    ) in render_text(build_carry(str(sample.survey), str(sample.chapter), FOUR))


def test_a_dry_run_with_nothing_unfinished_prints_no_unfinished_line(sample):
    assert "Unfinished" not in render_text(
        build_carry(str(sample.survey), str(sample.chapter), FOUR)
    )
