import json
import shlex

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core.draft import dossier
from chitragupta.core.draft.authorship import _files, _store
from chitragupta.core.draft.carry import apply, undo
from chitragupta.core.draft.dossier import _retrieval, _rollback, _versions, dossier_dir
from chitragupta.core.draft.snapshots import VersionError
from chitragupta.core.draft.dossier._versions_commands import (
    build_dossier_snapshot,
    compared_files,
    unchanged_since,
)
from chitragupta.core.refusals import EnvironmentRefused
from tests.old_snapshots import old_agent_run
from tests.kits.draft import VERSIONED_DRAFT, versioned_draft

LOOP = "figures/estimator-loop"
NONE_TAKEN = "No text, TikZ figure or dossier note has changed since 001, sent to supervisor. No new version was taken."


@pytest.fixture
def draft(isolated_config):
    path = versioned_draft()
    dossier.init(path, "survey")
    (path.parent / "figures").mkdir()
    for form in (".tex", ".txt"):
        (path.parent / f"{LOOP}{form}").write_text(f"{form} body\n", encoding="utf-8")
    return path


def _taken(draft):
    return [snap.label for snap in snapshots.list_versions(draft)]


def _boundaries(draft):
    lines = (dossier_dir(draft) / "retrieval.md").read_text(encoding="utf-8").splitlines()
    return [line.split(" | ")[2] for line in lines if "| revision |" in line]


def test_a_snapshot_with_nothing_changed_answers_with_the_version_that_holds_the_text(draft):
    first = build_dossier_snapshot(str(draft), "sent to supervisor")
    assert first["taken"] is True
    assert first["said"] == f"Snapshot 001-sent-to-supervisor of {dossier.draft_relpath(draft)}"

    again = build_dossier_snapshot(str(draft), "before my edit")

    assert _taken(draft) == ["sent to supervisor"]
    assert (again["taken"], again["said"]) == (False, NONE_TAKEN)
    held = {key: again[key] for key in ("draft", "snapshot", "number", "label")}
    assert held == {key: first[key] for key in held}
    assert _boundaries(draft) == []


def test_a_skipped_snapshot_still_starts_the_pass_under_the_label_typed(draft):
    build_dossier_snapshot(str(draft), "sent to supervisor")

    again = build_dossier_snapshot(str(draft), "round two", new_revision=True)

    assert _taken(draft) == ["sent to supervisor"]
    assert again["said"] == f"{NONE_TAKEN} A new revision pass was started: round two."
    assert _boundaries(draft) == ["round two"]


def test_a_taken_snapshot_that_starts_a_pass_says_both(draft):
    payload = build_dossier_snapshot(str(draft), "a", new_revision=True)

    named = dossier.draft_relpath(draft)
    assert payload["said"] == f"Snapshot 001-a of {named}. A new revision pass was started: a."


def _relabelled(trigger):
    def take(draft):
        build_dossier_snapshot(str(draft), "one")
        _json(snapshots.latest(draft), trigger=trigger)

    return take


OTHERS = {
    "mark-revision": lambda draft: _retrieval.mark_revision(draft),
    "mark-revision, labelled": lambda draft: _retrieval.mark_revision(draft, "shorten"),
    "a finished skill": lambda draft: _rollback.take_skill_snapshot(draft, "survey-writer"),
    "a skill with no name": lambda draft: _rollback.take_skill_snapshot(draft, None),
    "the webapp's hand-over": _rollback.take_bind_snapshot,
    "a webapp write": lambda draft: _rollback.take_webapp_snapshot(draft, "15"),
    "the terminal's style fix": lambda draft: _rollback.take_cli_snapshot(draft, "style-fix"),
    "a carry": lambda draft: apply.snapshot(draft, "20261227-101500"),
    "an Undo": lambda draft: apply.snapshot(draft, "20261227-101500", undo.UNDO_PREFIX),
    "a rollback": lambda draft: (
        build_dossier_snapshot(str(draft), "one"),
        _rollback.build_dossier_rollback(str(draft), "one", force=True),
    ),
    "a skeleton": _relabelled("skeleton"),
    "an edited skeleton": _relabelled("skeleton-edited"),
    "an unknown trigger": _relabelled("another"),
}


@pytest.mark.parametrize("take", OTHERS.values(), ids=OTHERS)
def test_a_snapshot_is_taken_after_a_version_no_person_named(draft, take):
    take(draft)
    before = _taken(draft)
    assert before and unchanged_since(draft) is None

    payload = build_dossier_snapshot(str(draft), "sent to Ana")

    assert payload["taken"] is True and _taken(draft) == [*before, "sent to Ana"]
    assert snapshots.resolve(draft, "sent to Ana").number == payload["number"]


@pytest.mark.parametrize(
    "held", ['{"id": "r1", "harness": "codex", "session": "s", "turn": 1}', "{"]
)
def test_a_snapshot_is_taken_while_a_run_is_open_or_may_be(draft, held):
    build_dossier_snapshot(str(draft), "one")
    path = _store.open_path(draft)
    path.parent.mkdir(exist_ok=True)
    _edit(path, held)
    assert unchanged_since(draft) is None
    assert build_dossier_snapshot(str(draft), "two")["taken"] is True


@pytest.mark.parametrize("label", ["Sent to supervisor", "123"])
def test_a_label_is_refused_as_before_though_nothing_changed(draft, label):
    build_dossier_snapshot(str(draft), "sent to supervisor")
    with pytest.raises(VersionError):
        build_dossier_snapshot(str(draft), label, new_revision=True)
    assert _boundaries(draft) == []


def test_a_pass_that_cannot_be_logged_after_a_skip_claims_no_version(draft):
    build_dossier_snapshot(str(draft), "sent to supervisor")
    log = dossier_dir(draft) / "retrieval.md"
    log.unlink()
    log.mkdir()

    with pytest.raises(EnvironmentRefused, match=r"retrieval\.md") as refused:
        build_dossier_snapshot(str(draft), "round two", new_revision=True)

    words = ["draft", "dossier", "mark-revision", str(draft), "--label", "round two"]
    assert str(refused.value).splitlines()[1:] == [
        f"{NONE_TAKEN} The new revision pass was not started. Once this is fixed, "
        f"`{shlex.join(words)}` starts it."
    ]


def _edit(path, text="changed\n"):
    path.write_text(text, encoding="utf-8")


def _swap_line_ends(path):
    held = path.read_bytes()
    lines = held.replace(b"\r\n", b"\n")
    path.write_bytes(lines if held != lines else lines.replace(b"\n", b"\r\n"))


def _json(snap, **fields):
    held = json.loads(snap.manifest.read_text(encoding="utf-8"))
    _edit(snap.manifest, json.dumps(held | fields))


def _copy_is_a_folder(draft, snap):
    snap.source.unlink()
    snap.source.mkdir()


def test_the_version_of_another_file_with_the_same_text_never_counts(draft):
    _edit(draft, "text\n")
    build_dossier_snapshot(str(draft), "one")
    snap = snapshots.latest(draft)
    snap.source.rename(snap.path / "survey.tex")
    _json(snap, draft_name="survey.tex")
    assert build_dossier_snapshot(str(draft), "two")["taken"] is True


CHANGES = {
    "the draft": lambda draft, snap: _edit(draft, VERSIONED_DRAFT + "more\n"),
    "its line ends": lambda draft, snap: _swap_line_ends(draft),
    "a dossier file": lambda draft, snap: _edit(dossier_dir(draft) / "steering.md"),
    "a new dossier file": lambda draft, snap: _edit(dossier_dir(draft) / "mine.md"),
    "a figure edited": lambda draft, snap: _edit(draft.parent / f"{LOOP}.txt"),
    "a figure gone": lambda draft, snap: (draft.parent / f"{LOOP}.tex").unlink(),
    "a figure the version lacks": lambda draft, snap: (snap.path / f"{LOOP}.tex").unlink(),
    "a marker removed": lambda draft, snap: _edit(draft, "# T\n"),
    "the version's draft damaged": lambda draft, snap: _edit(snap.source, "# T"),
    "the version's draft gone": lambda draft, snap: snap.source.unlink(),
    "the version's draft unreadable": _copy_is_a_folder,
    "the version's figure damaged": lambda draft, snap: _edit(snap.path / f"{LOOP}.tex", ""),
    "the version's dossier damaged": lambda draft, snap: _edit(
        snap.path / _versions.DOSSIER_COPY / "scope.md", ""
    ),
    "another text's fingerprint": lambda draft, snap: _json(snap, fingerprint="0" * 12),
}


@pytest.mark.parametrize("change", CHANGES.values(), ids=CHANGES)
def test_a_snapshot_is_taken_when_anything_changed_or_is_in_doubt(draft, change):
    build_dossier_snapshot(str(draft), "one")
    change(draft, snapshots.latest(draft))

    assert unchanged_since(draft) is None
    assert build_dossier_snapshot(str(draft), "two")["taken"] is True
    assert _taken(draft) == ["one", "two"]


def test_a_figure_that_comes_after_the_version_is_a_change(draft):
    loop = draft.parent / f"{LOOP}.txt"
    loop.unlink()
    build_dossier_snapshot(str(draft), "one")
    _edit(loop)
    assert build_dossier_snapshot(str(draft), "two")["taken"] is True


def test_a_version_with_no_dossier_never_counts_as_the_same(draft):
    _versions.take(draft, trigger="manual", label="old")
    assert build_dossier_snapshot(str(draft), "two")["taken"] is True


def test_a_picture_which_no_version_keeps_is_no_change_and_the_words_claim_none(draft):
    _edit(draft, VERSIONED_DRAFT + "![A plot](figures/plot.png)\n")
    plot = draft.parent / "figures" / "plot.png"
    plot.write_bytes(b"one")
    kept = _versions.take(draft, trigger="manual", label="one", with_dossier=True)
    assert not (kept.path / "figures" / "plot.png").exists()
    plot.write_bytes(b"two")
    said = build_dossier_snapshot(str(draft), "two")["said"]
    assert said.startswith("No text, TikZ figure or dossier note has changed since 001, one.")


def test_only_the_latest_version_counts(draft):
    text = draft.read_text(encoding="utf-8")
    build_dossier_snapshot(str(draft), "one")
    _edit(draft)
    build_dossier_snapshot(str(draft), "two")
    _edit(draft, text)
    assert build_dossier_snapshot(str(draft), "three")["taken"] is True


def test_an_agent_run_snapshot_which_is_deleted_later_never_counts(draft):
    old_agent_run(draft, "start")
    assert build_dossier_snapshot(str(draft), "one")["taken"] is True


def test_nothing_is_the_same_as_a_draft_that_is_not_there(draft):
    build_dossier_snapshot(str(draft), "one")
    draft.unlink()
    assert unchanged_since(draft) is None
    assert compared_files(draft) == [_store.open_path(draft), snapshots.latest(draft).manifest]


def test_what_is_compared_is_the_figures_and_the_latest_version(draft):
    figures = [draft.parent / f"{LOOP}{form}" for form in (".tex", ".txt")]
    ran = _store.open_path(draft)
    assert compared_files(draft) == [*figures, ran]
    snap = _versions.take(draft, trigger="mark-revision")
    assert compared_files(draft) == [*figures, ran, snap.manifest]


def test_mark_revision_and_a_finished_skill_skip_after_any_version(draft):
    _rollback.take_bind_snapshot(draft)
    _retrieval.mark_revision(draft)
    assert _rollback.take_skill_snapshot(draft, "survey-writer") is None
    assert len(_taken(draft)) == 1


def test_mark_revision_keeps_a_version_when_only_a_figure_changed(draft):
    _retrieval.mark_revision(draft, "one")
    _retrieval.mark_revision(draft, "two")
    assert len(_taken(draft)) == 1
    _edit(draft.parent / f"{LOOP}.tex")
    _retrieval.mark_revision(draft, "three")
    assert len(_taken(draft)) == 2


def test_a_finished_skill_keeps_a_version_when_only_a_figure_changed(draft):
    assert _rollback.take_skill_snapshot(draft, "survey-writer") is not None
    assert _rollback.take_skill_snapshot(draft, "survey-writer") is None
    _edit(draft.parent / f"{LOOP}.tex")
    assert _rollback.take_skill_snapshot(draft, "survey-writer") is not None


@pytest.mark.parametrize(
    "take",
    [
        _rollback.take_bind_snapshot,
        lambda draft: _rollback.take_webapp_snapshot(draft, "edit"),
        lambda draft: _rollback.take_cli_snapshot(draft, "style-fix"),
        lambda draft: _rollback.build_dossier_rollback(str(draft), "one", force=True),
    ],
    ids=["bind", "webapp", "cli", "rollback"],
)
def test_a_safety_snapshot_is_taken_though_nothing_changed(draft, take):
    build_dossier_snapshot(str(draft), "one")
    take(draft)
    assert len(_taken(draft)) == 2


def test_a_skipped_snapshot_still_records_who_wrote_the_text(draft):
    _versions.take(draft, trigger="manual", label="held", with_dossier=True, records=False)
    assert not _files.journal_path(draft).exists()
    assert build_dossier_snapshot(str(draft), "mine")["taken"] is False
    assert _files.journal_path(draft).is_file()
