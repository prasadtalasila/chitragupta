import hashlib

import pytest

from chitragupta.core import config
from chitragupta.core.journal import _steps
from chitragupta.core.draft import revision_log
from chitragupta.core.draft.dossier import (
    _draft_fingerprint,
    _figure_conventions,
    _language,
    _outline_drop,
    _outline_rename,
    _picks,
    _prune,
    _renames,
    _stage,
    _stage_command,
    _stage_cuts,
    dossier_dir,
)
from chitragupta.core.draft.style import style_line
from chitragupta.core.draft.dossier._outline import Pick
from chitragupta.core.draft.query import _send
from chitragupta.core.draft.spec import _seed
from chitragupta.core.refusals import Conflict
from tests.core.draft import test_dossier_outline_rename as renaming
from tests.core.draft.test_revision_log import BEFORE, LONG, drafted, one
from tests.core.draft.test_writes_refused_in_flight import draft  # noqa: F401
from tests.kits.draft import prune_fixture, seed_renames
from tests.skeleton_kit import OVERVIEW, baselined, edit

KEY = "sample_dt_overview_2024"
SPAN = "a span to pick"
HAND = "<!-- saved by hand -->\n"
SHADOW_POINT = (
    f"**Point:** A shadow is not a twin.\nThe taxonomy separates the two [@{OVERVIEW}].\n\n"
)


def _append_by_hand(path):
    with path.open("a", encoding="utf-8", newline="") as handle:
        handle.write(HAND)


def _edit_after(monkeypatch, module, name, path, edit=_append_by_hand):
    real = getattr(module, name)

    def then_edit(*args, **kwargs):
        found = real(*args, **kwargs)
        edit(path)
        return found

    monkeypatch.setattr(module, name, then_edit)


def _refused_and_kept(path, call, kept=None):
    with pytest.raises(Conflict) as refused:
        call()
    said = str(refused.value)
    assert path.name in said
    assert "changed while this command ran, so nothing was written" in said
    assert "Run the command again." in said
    assert path.read_bytes() == kept if kept is not None else path.read_text("utf-8").endswith(HAND)


def _outline(path):
    return dossier_dir(path) / "outline.md"


def _scope(path):
    return dossier_dir(path) / "scope.md"


def _picked(path):
    _picks.add_pick(path, "1. First", Pick(KEY, 3, SPAN))
    return _outline(path)


def _no_journal_left(project):
    folder = _steps.journal_dir()
    assert not folder.is_dir() or not [p for p in folder.iterdir() if p.suffix == ".json"]
    assert not [p for p in project.rglob(f"*{_steps.TEMP_SUFFIX}")]


class TestPrune:
    def test_a_line_inserted_above_keeps_every_block(self, draft, monkeypatch):  # noqa: F811
        path = prune_fixture(draft) / "evidence.md"
        moved = "<!-- one -->\n<!-- two -->\n" + path.read_text("utf-8")
        _edit_after(
            monkeypatch,
            _prune,
            "evidence_block_spans",
            path,
            lambda p: p.write_bytes(moved.encode("utf-8")),
        )
        _refused_and_kept(
            path, lambda: _prune.prune_evidence(draft, None, apply=True), moved.encode("utf-8")
        )
        text = path.read_text("utf-8")
        assert "## `kept_2024`\n\n- relevance: still cited\n" in text
        assert "## `cut_2023`\n\n- relevance: the sentence citing this was deleted\n" in text

    def test_an_appended_line_survives(self, draft, monkeypatch):  # noqa: F811
        path = prune_fixture(draft) / "evidence.md"
        _edit_after(monkeypatch, _prune, "evidence_block_spans", path)
        _refused_and_kept(path, lambda: _prune.prune_evidence(draft, None, apply=True))

    def test_unchanged_it_prunes(self, draft):  # noqa: F811
        path = prune_fixture(draft) / "evidence.md"
        _prune.prune_evidence(draft, None, apply=True)
        assert "cut_2023" not in path.read_text("utf-8")


class TestOutline:
    def test_a_pick(self, draft, monkeypatch):  # noqa: F811
        path = _outline(draft)
        _edit_after(monkeypatch, _picks, "add_lines", path)
        _refused_and_kept(path, lambda: _picks.add_pick(draft, "1. First", Pick(KEY, 3, SPAN)))

    def test_an_outline_made_after_the_read_is_kept(self, draft, monkeypatch):  # noqa: F811
        path = _outline(draft)
        path.unlink()
        _edit_after(
            monkeypatch, _picks, "skeleton_text", path, lambda p: p.write_bytes(HAND.encode())
        )
        _refused_and_kept(
            path, lambda: _picks.add_pick(draft, "1. First", Pick(KEY, 3, SPAN)), HAND.encode()
        )

    def test_a_query_sent(self, draft, monkeypatch):  # noqa: F811
        path = _picked(draft)
        _edit_after(monkeypatch, _send, "add_lines", path)
        _refused_and_kept(
            path, lambda: _send.send(draft, "1. First", "drift", [Pick(KEY, 4, SPAN)], apply=True)
        )

    def test_a_dropped_pick(self, draft, monkeypatch):  # noqa: F811
        path = _picked(draft)
        digest = hashlib.sha256(SPAN.encode("utf-8")).hexdigest()[:12]
        _edit_after(monkeypatch, _outline_drop, "plan_drop", path)
        _refused_and_kept(
            path,
            lambda: _outline_drop.build_dossier_drop_pick(
                str(draft), "1. First", KEY, digest, apply=True
            ),
        )

    def test_a_seeded_heading(self, draft, monkeypatch):  # noqa: F811
        path = _outline(draft)
        _edit_after(monkeypatch, _seed, "read_held", path)
        _refused_and_kept(path, lambda: _seed._append(path, ["More"]))

    def test_a_crlf_outline_untouched_meanwhile_takes_the_pick(self, draft):  # noqa: F811
        path = _outline(draft)
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        _picks.add_pick(draft, "1. First", Pick(KEY, 3, SPAN))
        written = path.read_bytes()
        assert b"\r\n" in written and b"\n" not in written.replace(b"\r\n", b"")
        assert f"`{KEY}`, p. 3".encode() in written


class TestRenameHeading:
    @pytest.mark.parametrize("name", ["outline.md", "evidence.md"])
    def test_neither_file_is_written_and_nothing_is_left(self, isolated_config, monkeypatch, name):
        made = renaming.drafted()
        path = dossier_dir(made) / name
        _edit_after(monkeypatch, _outline_rename, "plan_rename", path)
        with pytest.raises(Conflict, match=name):
            renaming.rename(made, apply=True)
        after = renaming.held(made)
        assert after[path].endswith(HAND.encode())
        expected = {
            "outline.md": renaming.OUTLINE.encode(),
            "evidence.md": renaming.EVIDENCE.encode(),
        }
        expected[name] += HAND.encode()
        assert {p.name: after[p] for p in after if p.name in expected} == expected
        assert not (dossier_dir(made) / "authorship").exists()
        _no_journal_left(config.PROJECT_ROOT)


class TestScope:
    @pytest.mark.parametrize(
        ("module", "name", "call"),
        [
            (_language, "with_line", lambda d: _language.set_language(d, "en-GB")),
            (style_line, "with_line", lambda d: style_line.record_style(d, "- style: plain")),
            (
                _figure_conventions,
                "with_line",
                lambda d: _figure_conventions.switch_on(d, "survey"),
            ),
            (_stage, "with_stage", lambda d: _stage.set_stage(dossier_dir(d), "skeleton")),
            (_draft_fingerprint, "with_stage", _draft_fingerprint.stamp),
        ],
        ids=["language", "style", "figure-conventions", "stage", "stamp"],
    )
    def test_a_scope_line(self, draft, monkeypatch, module, name, call):  # noqa: F811
        path = _scope(draft)
        _edit_after(monkeypatch, module, name, path)
        _refused_and_kept(path, lambda: call(draft))

    def test_a_crlf_scope_untouched_meanwhile_takes_the_language(self, draft):  # noqa: F811
        path = _scope(draft)
        path.write_bytes(path.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
        _language.set_language(draft, "en-GB")
        written = path.read_bytes()
        assert b"- language: en-GB\r\n" in written
        assert b"\n" not in written.replace(b"\r\n", b"")


class TestStageExpanding:
    @pytest.mark.parametrize("name", ["steering.md", "scope.md"])
    def test_neither_file_is_written(self, isolated_config, monkeypatch, name):
        made = baselined()
        edit(made, SHADOW_POINT, "")
        folder = dossier_dir(made)
        other = "scope.md" if name == "steering.md" else "steering.md"
        before = (folder / other).read_bytes()
        _edit_after(monkeypatch, _stage_cuts, "_without", folder / name)
        with pytest.raises(Conflict, match=name):
            _stage_command.build_dossier_stage(str(made), "expanding")
        assert (folder / name).read_text("utf-8").endswith(HAND)
        assert (folder / other).read_bytes() == before
        assert _stage.stage_of(folder) == "skeleton"

    def test_unchanged_it_records_the_cut_and_the_stage(self, isolated_config):
        made = baselined()
        edit(made, SHADOW_POINT, "")
        found = _stage_command.build_dossier_stage(str(made), "expanding")
        assert found["stage"] == "expanding" and len(found["recorded"]) == 1
        assert found["recorded"][0] in (dossier_dir(made) / "steering.md").read_text("utf-8")


def test_the_revision_log(isolated_config, monkeypatch):
    path = drafted()
    log = dossier_dir(path) / "revisions.md"
    before = log.read_text("utf-8")
    _edit_after(monkeypatch, revision_log, "_entry", log)
    after = BEFORE.replace(LONG, "Shorter.")
    revision_log.log_accepted(path, BEFORE, after, [one(LONG, "Shorter.")])
    text = log.read_text("utf-8")
    assert text.startswith(before + HAND) and "1 rewrite accepted" in text[len(before + HAND) :]


class TestApplyRenames:
    @pytest.mark.parametrize("name", ["draft", "evidence.md", "sections.md"])
    def test_no_file_is_written(self, renames_draft, monkeypatch, name):
        seed_renames(["new_2023"], [("old_2023", "new_2023", True)])
        folder = dossier_dir(renames_draft)
        path = renames_draft if name == "draft" else folder / name
        files = [
            renames_draft,
            *(folder / n for n in ("evidence.md", "sections.md", "rejected.md")),
        ]
        log = folder / "revisions.md"
        before = {p: p.read_bytes() for p in [*files, log]}
        _edit_after(monkeypatch, _renames, "_plan", path)
        with pytest.raises(Conflict, match=path.name):
            _renames.apply_renames(renames_draft)
        assert path.read_bytes() == before[path] + HAND.encode()
        assert {p: p.read_bytes() for p in before if p != path} == {
            p: b for p, b in before.items() if p != path
        }
        assert not [p for p in renames_draft.parent.parent.rglob("*.tmp-*")]
        assert not [p for p in folder.rglob("*.tmp-*")]

    def test_a_file_it_does_not_write_keeps_its_edit_and_the_rest_are_swapped(
        self, renames_draft, monkeypatch
    ):
        seed_renames(["new_2023"], [("old_2023", "new_2023", True)])
        rejected = dossier_dir(renames_draft) / "rejected.md"
        before = rejected.read_bytes()
        _edit_after(monkeypatch, _renames, "_plan", rejected)
        _renames.apply_renames(renames_draft)
        assert rejected.read_bytes() == before + HAND.encode()
        assert "new_2023" in renames_draft.read_text("utf-8")

    def test_a_crlf_file_untouched_meanwhile_is_swapped(self, renames_draft):
        seed_renames(["new_2023"], [("old_2023", "new_2023", True)])
        evidence = dossier_dir(renames_draft) / "evidence.md"
        evidence.write_bytes(evidence.read_bytes().replace(b"\n", b"\r\n"))
        _renames.apply_renames(renames_draft)
        assert b"new_2023" in evidence.read_bytes()
