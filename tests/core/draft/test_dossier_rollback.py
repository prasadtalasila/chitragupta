import re
import shlex
import shutil
from datetime import datetime

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core import envelope
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _rollback, _versions, dossier_dir
from chitragupta.core.draft.snapshots import VersionError
from chitragupta.core.refusals import NotFound, OutsideProject
from tests.kits.draft import VERSIONED_DRAFT, versioned_draft as _draft

NEW_FIGURE = "\n<!-- figure: figures/fresh-loop -->\n"


def _figure(draft, base, body):
    for suffix in (".tex", ".txt"):
        path = draft.parent / f"{base}{suffix}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{body}{suffix}\n", encoding="utf-8")


def _bound(draft):
    _figure(draft, "figures/estimator-loop", "bound")
    dossier.init(draft, "survey")
    return _rollback.take_bind_snapshot(draft)


def _tree(draft):
    held = {path: path.read_bytes() for path in draft.parent.rglob("*") if path.is_file()}
    folder = dossier_dir(draft)
    held.update({path: path.read_bytes() for path in folder.iterdir() if path.is_file()})
    return held


def _edit(draft):
    folder = dossier_dir(draft)
    draft.write_text(VERSIONED_DRAFT + "\nagent text\n" + NEW_FIGURE, encoding="utf-8")
    _figure(draft, "figures/estimator-loop", "agent")
    _figure(draft, "figures/fresh-loop", "agent")
    (folder / "steering.md").write_text("agent steering\n", encoding="utf-8")
    (folder / "math.md").write_text("| x | y |\n", encoding="utf-8")


def test_a_bind_label_is_dated_with_four_hex_digits():
    label = _rollback.bind_label(datetime(2026, 12, 2, 21, 30, 5))
    assert re.fullmatch(r"webapp-bind-20261202-213005-[0-9a-f]{4}", label)


def test_two_bind_labels_in_one_second_differ():
    moment = datetime(2026, 12, 2, 21, 30, 5)
    assert len({_rollback.bind_label(moment) for _ in range(20)}) > 1


def test_the_bind_snapshot_holds_draft_figures_and_dossier(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    assert snap.label.startswith("webapp-bind-")
    assert snap.trigger == "manual"
    assert (snap.path / "figures" / "estimator-loop.tex").read_text() == "bound.tex\n"
    copied = snap.path / _versions.DOSSIER_COPY
    assert (copied / "scope.md").read_bytes() == (dossier_dir(draft) / "scope.md").read_bytes()


def test_rollback_restores_draft_figures_and_dossier_byte_for_byte(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    bound = _tree(draft)
    _edit(draft)

    result = _rollback.rollback(draft, snap.label)

    now = _tree(draft)
    assert {path: now[path] for path in bound} == bound
    assert result["restored"] == sorted(dossier.draft_relpath(path) for path in bound)


def test_rollback_keeps_the_prior_state_as_a_snapshot(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    _edit(draft)
    edited = draft.read_bytes()
    steering = (dossier_dir(draft) / "steering.md").read_bytes()

    result = _rollback.rollback(draft, snap.label)

    before = snapshots.list_versions(draft)[-1]
    assert result["snapshot"] == before.path.name
    assert re.fullmatch(r"\d{3}-before-rollback-\d{8}-\d{6}-[0-9a-f]{4}", before.path.name)
    assert before.source.read_bytes() == edited
    assert (before.path / "figures" / "fresh-loop.tex").read_text() == "agent.tex\n"
    assert (before.path / _versions.DOSSIER_COPY / "steering.md").read_bytes() == steering


def test_rollback_lists_and_leaves_what_was_created_since_the_bind(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    _edit(draft)
    figures = draft.parent / "figures"

    result = _rollback.rollback(draft, snap.label)

    created = [
        dossier_dir(draft) / "math.md",
        figures / "fresh-loop.tex",
        figures / "fresh-loop.txt",
    ]
    assert result["left"] == sorted(dossier.draft_relpath(path) for path in created)
    assert all(path.read_text().startswith(("agent", "| x")) for path in created)


def test_rollback_writes_back_a_deleted_figures_directory(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    shutil.rmtree(draft.parent / "figures")

    _rollback.rollback(draft, snap.label)

    assert (draft.parent / "figures" / "estimator-loop.txt").read_text() == "bound.txt\n"


def test_rollback_refuses_a_target_outside_the_draft_s_directory(isolated_config, tmp_path):
    draft = _draft()
    snap = _bound(draft)
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    shutil.rmtree(draft.parent / "figures")
    (draft.parent / "figures").symlink_to(outside, target_is_directory=True)
    held = draft.read_bytes()
    count = len(snapshots.list_versions(draft))

    with pytest.raises(OutsideProject, match="estimator-loop"):
        _rollback.rollback(draft, snap.label)

    assert list(outside.iterdir()) == []
    assert draft.read_bytes() == held
    assert len(snapshots.list_versions(draft)) == count


def test_rollback_refuses_a_symlink_inside_the_snapshot(isolated_config, tmp_path):
    draft = _draft()
    snap = _bound(draft)
    secret = tmp_path / "secret"
    secret.write_text("not yours\n", encoding="utf-8")
    planted = snap.path / "figures" / "estimator-loop.tex"
    planted.unlink()
    planted.symlink_to(secret)

    with pytest.raises(VersionError, match="symlink"):
        _rollback.rollback(draft, snap.label)

    assert (draft.parent / "figures" / "estimator-loop.tex").read_text() == "bound.tex\n"


def test_rollback_refuses_a_snapshot_with_no_dossier(isolated_config):
    draft = _draft()
    dossier.init(draft, "survey")
    plain = _versions.take(draft, trigger="manual", label="plain")

    with pytest.raises(VersionError, match="holds no dossier"):
        _rollback.rollback(draft, plain.label)


def test_rollback_refuses_a_missing_draft(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    draft.unlink()

    with pytest.raises(NotFound, match="No such draft"):
        _rollback.rollback(draft, snap.label)

    assert not draft.exists()


def test_rollback_refuses_a_snapshot_of_another_file_and_writes_nothing(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    draft.unlink()
    tex = _draft("survey.tex", "\\section{One}\ntex text\n")
    before = _tree(tex)

    with pytest.raises(VersionError, match=r"survey\.md.*survey\.tex.*carry"):
        _rollback.rollback(tex, snap.label)

    assert not draft.exists() and _tree(tex) == before
    assert len(snapshots.list_versions(tex)) == 1


def test_a_webapp_snapshot_names_its_kind_and_keeps_the_dossier(isolated_config):
    draft = _draft()
    dossier.init(draft, "survey")
    snap = _rollback.take_webapp_snapshot(draft, "edit")
    assert re.fullmatch(r"webapp-edit-\d{8}-\d{6}-[0-9a-f]{4}", snap.label)
    assert (snap.path / _versions.DOSSIER_COPY / "scope.md").is_file()


def test_a_dry_run_lists_what_it_would_write_and_leave_and_writes_nothing(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    bound = _tree(draft)
    _edit(draft)
    edited = _tree(draft)
    count = len(snapshots.list_versions(draft))

    plan = _rollback.plan_rollback(draft, snap.label)

    assert plan.version == snap.path.name
    assert plan.restore == sorted(bound)
    assert plan.left == sorted(
        [
            dossier_dir(draft) / "math.md",
            draft.parent / "figures" / "fresh-loop.tex",
            draft.parent / "figures" / "fresh-loop.txt",
        ]
    )
    assert _tree(draft) == edited
    assert len(snapshots.list_versions(draft)) == count


def test_the_builder_s_dry_run_names_the_version_and_writes_nothing(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    _edit(draft)
    count = len(snapshots.list_versions(draft))

    payload = _rollback.build_dossier_rollback(str(draft), snap.label)

    command = (
        f"python -m chitragupta.draft dossier rollback {shlex.quote(str(draft))} "
        f"{shlex.quote(snap.label)} --json"
    )
    assert payload == {
        **envelope.envelope("draft dossier rollback", command),
        "draft": dossier.draft_relpath(draft),
        "snapshot": snap.path.name,
        "performed": False,
        "restore": sorted(
            dossier.draft_relpath(path)
            for path in _rollback.plan_rollback(draft, snap.label).restore
        ),
        "left": [
            dossier.draft_relpath(dossier_dir(draft) / "math.md"),
            dossier.draft_relpath(draft.parent / "figures" / "fresh-loop.tex"),
            dossier.draft_relpath(draft.parent / "figures" / "fresh-loop.txt"),
        ],
        "saved_as": "",
        "notes": [],
    }
    assert len(snapshots.list_versions(draft)) == count


def test_the_builder_with_force_rolls_back_and_names_the_safety_snapshot(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    held = draft.read_bytes()
    _edit(draft)

    payload = _rollback.build_dossier_rollback(str(draft), snap.path.name, force=True)

    assert payload["performed"] is True
    assert draft.read_bytes() == held
    assert payload["saved_as"] == snapshots.list_versions(draft)[-1].path.name
    assert re.fullmatch(r"\d{3}-before-rollback-\d{8}-\d{6}-[0-9a-f]{4}", payload["saved_as"])


def test_the_builder_refuses_a_version_with_no_dossier_and_takes_no_snapshot(isolated_config):
    draft = _draft()
    dossier.init(draft, "survey")
    plain = _versions.take(draft, trigger="manual", label="plain")

    for force in (False, True):
        with pytest.raises(VersionError, match="holds no dossier"):
            _rollback.build_dossier_rollback(str(draft), plain.label, force=force)

    assert len(snapshots.list_versions(draft)) == 1


def test_the_builder_refuses_a_missing_draft(isolated_config):
    draft = _draft()
    snap = _bound(draft)
    draft.unlink()

    for force in (False, True):
        with pytest.raises(NotFound, match="No such draft"):
            _rollback.build_dossier_rollback(str(draft), snap.label, force=force)
