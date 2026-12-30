import hashlib

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core import events, figure
from chitragupta.core.draft import dossier, retrieve
from chitragupta.core.draft.style import (
    _saved_rows,
    actions as style_actions,
    fix as style_fix,
    fixed as style_fixed,
)
from chitragupta.core.draft import revision_log
from chitragupta.core.draft.dossier import (
    _draft_fingerprint,
    _figure_conventions,
    _language,
    _outline_drop,
    _picks,
    _points_settled,
    _prune,
    _retrieval,
    _sections,
    _skeleton,
    _stage,
    _stage_command,
    _stage_cuts,
    _versions_commands,
    dossier_dir,
)
from chitragupta.core.draft.style import learnt, style_line
from chitragupta.core.draft.dossier._outline import Pick
from chitragupta.core.draft.query import _send
from chitragupta.core.draft.spec import _edit, _seed, spec_path
from chitragupta.core.figure import _new, _sync
from chitragupta.core.refusals import Conflict
from tests.core.draft.test_revision_log import drafted, one
from tests.journal_named import refused, unfinished
from tests.kits.book import SPEC_TWO_CHAPTERS, write_spec
from tests.kits.draft import prune_fixture, versioned_draft

KEY = "sample_dt_overview_2024"
SPAN = "a span to pick"
KIND = next(iter(_stage_cuts.LABELS.values()))


@pytest.fixture
def draft(isolated_config):
    path = versioned_draft()
    dossier.init(path, "survey", outline=True)
    return path


def _scope(draft):
    return dossier_dir(draft) / "scope.md"


def _refused(what, target, call):
    before = target.read_bytes() if target.exists() else None
    unfinished(target)
    with pytest.raises(Conflict) as raised:
        call()
    assert str(raised.value) == refused(what)
    assert (target.read_bytes() if target.exists() else None) == before


def test_a_stamp_is_refused(draft):
    _refused("The stamp", _scope(draft), lambda: _draft_fingerprint.stamp(draft))


@pytest.mark.parametrize(
    "call",
    [
        lambda draft: _language.set_language(draft, "en-GB"),
        lambda draft: style_line.record_style(draft, "- style: plain"),
        lambda draft: _figure_conventions.switch_on(draft, "survey"),
    ],
)
def test_a_change_to_scope_md_is_refused(draft, call):
    _refused("The change to scope.md", _scope(draft), lambda: call(draft))
    assert not (dossier_dir(draft) / "figure-conventions.md").exists()


def test_figure_conventions_are_not_created_while_their_file_is_named(draft):
    target = dossier_dir(draft) / "figure-conventions.md"
    _refused(
        "The change to scope.md", target, lambda: _figure_conventions.switch_on(draft, "survey")
    )


def test_a_stage_line_is_refused(draft):
    _refused("The stage", _scope(draft), lambda: _stage.set_stage(dossier_dir(draft), "skeleton"))


def test_the_stage_command_is_refused_before_its_snapshot(draft):
    count = len(snapshots.list_versions(draft))
    steering = dossier_dir(draft) / "steering.md"
    _refused(
        "The stage", steering, lambda: _stage_command.build_dossier_stage(str(draft), "skeleton")
    )
    assert len(snapshots.list_versions(draft)) == count


def test_a_recorded_cut_is_refused(draft):
    cut = {"kind": KIND, "text": "a point the author cut", "citekeys": [], "section": None}
    report = {"entries": [], "kept": [], "moved": [], "cut": [cut]}
    steering = dossier_dir(draft) / "steering.md"
    _refused("The stage", steering, lambda: _stage_cuts.record_cuts(dossier_dir(draft), report, {}))


def test_a_prune_is_refused(draft):
    target = prune_fixture(draft) / "evidence.md"
    _refused("The prune", target, lambda: _prune.prune_evidence(draft, None, apply=True))


def test_a_sections_table_is_refused(draft):
    target = dossier_dir(draft) / "sections.md"
    text = draft.read_text(encoding="utf-8")
    _refused("The sections table", target, lambda: _sections._sections_citekeys(draft, text, True))


def test_a_style_profile_is_refused_before_the_ledger_is_read(draft):
    target = dossier_dir(draft) / "style.md"
    _refused("The style profile", target, lambda: learnt.remeasure(draft, KEY))


@pytest.mark.parametrize(
    ("what", "call"),
    [
        ("The pick", lambda draft: _picks.add_pick(draft, "1. First", Pick(KEY, 3, SPAN))),
        ("The outline", lambda draft: _seed._append(dossier_dir(draft) / "outline.md", ["More"])),
    ],
)
def test_a_write_of_outline_md_is_refused(draft, what, call):
    _refused(what, dossier_dir(draft) / "outline.md", lambda: call(draft))


def test_a_skeleton_outline_is_refused(draft):
    outline = dossier_dir(draft) / "outline.md"
    outline.unlink()
    _refused("The outline", outline, lambda: _skeleton.write_skeleton(draft))


def test_a_query_sent_to_the_outline_is_refused(draft):
    _picks.add_pick(draft, "1. First", Pick(KEY, 3, SPAN))
    _refused(
        "The pick",
        dossier_dir(draft) / "outline.md",
        lambda: _send.send(draft, "1. First", "drift", [Pick(KEY, 4, SPAN)], apply=True),
    )


def test_a_dropped_pick_is_refused(draft):
    _picks.add_pick(draft, "1. First", Pick(KEY, 3, SPAN))
    digest = hashlib.sha256(SPAN.encode("utf-8")).hexdigest()[:12]
    _refused(
        "The pick",
        dossier_dir(draft) / "outline.md",
        lambda: _outline_drop.build_dossier_drop_pick(
            str(draft), "1. First", KEY, digest, apply=True
        ),
    )


def test_a_book_outline_write_is_refused(book_dir):
    write_spec(book_dir)
    reworded = SPEC_TWO_CHAPTERS.replace("Composable Digital Twins", "Composable Twins")
    target = spec_path(book_dir)
    _refused(
        "The book outline", target, lambda: _edit.build_spec_write(str(book_dir), text=reworded)
    )


def test_an_accepted_rewrite_is_not_logged(isolated_config):
    from tests.core.draft.test_revision_log import BEFORE, LONG

    path = drafted()
    after = BEFORE.replace(LONG, "Shorter.")
    target = dossier_dir(path) / "revisions.md"
    accepted = [one(LONG, "Shorter.")]
    _refused(
        "The revision log",
        target,
        lambda: revision_log.log_accepted(path, BEFORE, after, accepted),
    )


def test_a_style_record_is_refused(draft):
    target = dossier_dir(draft) / "style-dismissed.md"
    _refused(
        "The record in style-dismissed.md",
        target,
        lambda: _saved_rows.write_rows(target, "Dismissed style findings", ("id",), []),
    )


def test_a_style_fix_record_refused_is_a_warning(draft, monkeypatch):
    unfinished(dossier_dir(draft) / "style-fixed.md")
    notes = []
    monkeypatch.setattr(style_fixed._saved_rows, "made_by", lambda: "person")
    row = style_fixed._row(
        style_fixed.SavedFix(id="x1", rule="r", match="m", replacement="n"), "s", "person"
    )
    with events.sink(lambda event: notes.append(event["text"])):
        assert style_fixed._add(draft, [row]) is False
    assert notes == [
        f"[warning] the style fixes in {draft.name} were not recorded: "
        + refused("The record in style-fixed.md")
    ]


def test_a_settled_rewording_is_refused(draft):
    target = dossier_dir(draft) / "skeleton-settled.json"
    _refused(
        "The settled rewording", target, lambda: _points_settled.record(dossier_dir(draft), {}, [])
    )


def test_a_retrieval_log_line_is_refused_and_search_reports_it(draft):
    target = dossier_dir(draft) / "retrieval.md"
    _refused(
        "The retrieval log",
        target,
        lambda: _retrieval.log_retrieval(draft, "bm25", "drift", 5, 1, 500),
    )
    entry = {"mode": "bm25", "query": "drift", "k": 5, "results": 1, "chars": 500}
    assert retrieve._logged(str(draft), entry) == (None, refused("The retrieval log"))


def test_a_revision_marker_is_refused_before_its_snapshot(draft):
    count = len(snapshots.list_versions(draft))
    target = dossier_dir(draft) / "retrieval.md"
    _refused("The revision marker", target, lambda: _retrieval.mark_revision(draft, "sent"))
    assert len(snapshots.list_versions(draft)) == count


def test_a_dossier_init_does_not_recreate_a_file_a_journal_names(draft):
    steering = dossier_dir(draft) / "steering.md"
    steering.unlink()
    _refused("The dossier init", steering, lambda: dossier.init(draft, "survey"))


def test_a_new_figure_is_refused_where_a_journal_will_place_one(draft):
    folder = draft.parent / "figures"
    target = folder / "loop.tex"
    house = figure.load_house()
    _refused("The new figure", target, lambda: _new.new_figure(folder, "loop", "pipeline", house))


def test_a_figure_sync_refused_is_skipped_with_the_reason(draft):
    target = draft.parent / "figures" / "loop.tex"
    target.parent.mkdir()
    body = "\\begin{tikzpicture}\n\\end{tikzpicture}\n"
    target.write_text(body, encoding="utf-8")
    unfinished(target)
    found = _sync.sync_file(target, figure.load_house(), check=False)
    assert (found.action, found.detail) == ("skipped", refused("The figure sync"))
    assert target.read_text(encoding="utf-8") == body


def test_a_style_fix_is_refused_before_its_snapshot(draft, monkeypatch):
    monkeypatch.setattr(style_actions, "_findings", lambda path, ident: [])
    monkeypatch.setattr(style_fix, "plan", lambda findings, ident, with_: ([], []))
    monkeypatch.setattr(style_fix, "applied", lambda text, edits: text + "fixed\n")
    count = len(snapshots.list_versions(draft))
    _refused("The style fix", draft, lambda: style_actions.build_style_fix(str(draft), "x1"))
    assert len(snapshots.list_versions(draft)) == count


def test_a_snapshot_with_a_new_revision_is_refused_before_the_version(draft):
    target = dossier_dir(draft) / "retrieval.md"
    _refused(
        "The snapshot",
        target,
        lambda: _versions_commands.build_dossier_snapshot(str(draft), "sent", new_revision=True),
    )
    assert snapshots.list_versions(draft) == []
    _versions_commands.build_dossier_snapshot(str(draft), "sent")
    assert len(snapshots.list_versions(draft)) == 1
