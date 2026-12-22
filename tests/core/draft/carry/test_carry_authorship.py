import pytest

from chitragupta.core.draft.authorship import Run, _files, _store, finish, labelled, start
from chitragupta.core.draft.carry.undo import undo_carry
from chitragupta.core.draft.dossier import _checkpoints
from tests.core.draft.carry.test_carry_undo import TWO, _carried

SESSION = Run("codex", "s1")


def _agents(draft):
    return sum(who != "person" for who in labelled(draft, []).labels.authors)


@pytest.mark.parametrize("move", [False, True])
def test_carry_in_the_agents_shell_is_the_persons(sample, elsewhere, monkeypatch, move):
    monkeypatch.setattr(_checkpoints, "run_session", lambda environ=None: ("codex", "s1"))
    start(elsewhere, SESSION)
    before = _store.load(elsewhere)

    applied = _carried(sample.survey, elsewhere, TWO, move=move)

    assert _agents(elsewhere) == 0
    assert len(labelled(elsewhere, []).units) > len(before.units)
    with elsewhere.open("a", encoding="utf-8") as handle:
        handle.write("\nagent words\n")
    finish(elsewhere, SESSION)
    assert _agents(elsewhere) == 2
    assert _files.folder(sample.survey).exists() == move
    assert applied["unplaced"] == []


def test_undo_restores_the_labels(sample, elsewhere):
    start(elsewhere, SESSION)
    text = elsewhere.read_text(encoding="utf-8")
    elsewhere.write_text(text + "\nagent words\n", encoding="utf-8")
    finish(elsewhere, SESSION)
    before = labelled(elsewhere, []).labels.authors
    applied = _carried(sample.survey, elsewhere, TWO, move=True)

    undo_carry(elsewhere, applied["carry"])

    assert labelled(elsewhere, []).labels.authors == before
    assert _store.load(elsewhere).entries[-1]["kind"] == "restore"
    assert not labelled(sample.survey, []).unrecorded
