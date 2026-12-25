from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft._dossier_status import render_status
from chitragupta.cli.draft.carry import render_text
from chitragupta.core.draft.carry.command import build_carry
from chitragupta.core.draft.dossier._archive import export
from chitragupta.core.draft.dossier._status import build_dossier_status
from tests.core.draft.carry.conftest import abandoned, sample  # noqa: F401
from tests.core.draft.conftest import project  # noqa: F401

FOUR = "4. Integrating with everything else"


def test_dossier_status_prints_one_line_per_unfinished_carry(sample, monkeypatch):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    assert (
        f"Unfinished carry, Undo or rollback {carry}: the next carry, Undo or rollback on this "
        "draft, or the next webapp "
        "start, finishes it.\n"
    ) in render_status(build_dossier_status(str(sample.chapter)))


def test_dossier_status_of_a_finished_draft_prints_no_unfinished_line(sample):
    assert "Unfinished carry" not in render_status(build_dossier_status(str(sample.chapter)))


def test_a_dry_run_prints_one_line_per_unfinished_carry(sample, monkeypatch):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    assert (
        f"Unfinished carry, Undo or rollback {carry}: the next carry, Undo or rollback on these "
        "drafts, or the next webapp "
        "start, finishes it.\n"
    ) in render_text(build_carry(str(sample.survey), str(sample.chapter), FOUR))


def test_a_dry_run_with_nothing_unfinished_prints_no_unfinished_line(sample):
    assert "Unfinished" not in render_text(
        build_carry(str(sample.survey), str(sample.chapter), FOUR)
    )


def test_a_restore_while_a_carry_is_unfinished_prints_the_refusal_and_exits_1(
    sample, monkeypatch, tmp_path, capsys
):
    bundle, _ = export([], tmp_path / "bundle.tar.gz")
    carry = abandoned(sample, monkeypatch, sample.chapter)
    assert dossier_cli.main(["restore", str(bundle), "--force"]) == 1
    assert capsys.readouterr().err == (
        "[error] The restore was refused: an unfinished carry, Undo or rollback "
        f"(content/.journal/{carry}.committed.json) still has files to place here. The next "
        "carry, Undo or rollback on the draft, or the next webapp start, finishes it. Nothing "
        "was written.\n"
    )
