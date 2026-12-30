import shutil

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError, _stage, _stage_command
from chitragupta.core.draft.dossier.archive import export, restore
from chitragupta.core.draft.dossier._draft_fingerprint import build_dossier_stamp
from chitragupta.core.draft.dossier._points_command import build_dossier_points
from chitragupta.core.draft.dossier._retrieval import mark_revision
from chitragupta.core.draft.dossier._runs import mark_run
from chitragupta.core.draft.dossier.session import run_session
from chitragupta.core.draft.dossier._rollback import build_dossier_rollback
from chitragupta.core.draft.dossier._stage_command import (
    build_dossier_stage,
    dossier_stage_verdict,
)
from chitragupta.core.draft.dossier._steps import steps_entry
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL, VersionError, list_versions
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from chitragupta.core.tokens import _log
from chitragupta.core.draft.tokens_mark import build_tokens_mark
from tests.core.draft.authorship.helpers import journal, shares_of
from tests.core.tokens.test_mark import _in_claude
from tests.skeleton_kit import (
    INTEROP,
    OVERVIEW,
    SURVEY,
    SYNC,
    baselined,
    dossier_with,
    edit,
    set_line,
    skeleton,
)

pytestmark = pytest.mark.usefixtures("isolated_config")

SHADOW = "A shadow is not a twin."
SHADOW_POINT = f"**Point:** {SHADOW}\nThe taxonomy separates the two [@{OVERVIEW}].\n\n"
PROSE = "# Twin standards\n\n## Why Twins Need Standards\n\nLevels fail.\n"


def held(draft, name):
    return dossier.dossier_dir(draft) / name


def stage_of(draft):
    return _stage.stage_of(dossier.dossier_dir(draft))


def labels(draft):
    return [snap.label for snap in list_versions(draft)]


def snapshot_of_files(draft):
    folder = dossier.dossier_dir(draft)
    files = (path for path in folder.rglob("*") if path.is_file())
    return {path: path.read_bytes() for path in files if "authorship" not in path.parts}


def expanded(text=SURVEY, **where):
    draft = skeleton(text, **where)
    build_dossier_stage(str(draft), "skeleton")
    build_dossier_stage(str(draft), "expanding")
    return draft


class TestToSkeletonUndone:
    @staticmethod
    def _failed(draft, monkeypatch, meanwhile):
        def fail(*_):
            meanwhile(held(draft, "scope.md"))
            raise VersionError("no room for the snapshot")

        monkeypatch.setattr(_stage_command, "take_skeleton", fail)
        with pytest.raises(VersionError, match="no room for the snapshot"):
            build_dossier_stage(str(draft), "skeleton")

    def test_the_line_is_taken_back(self, monkeypatch):
        draft = skeleton()
        before = held(draft, "scope.md").read_bytes()
        self._failed(draft, monkeypatch, lambda path: None)
        assert held(draft, "scope.md").read_bytes() == before

    def test_what_a_person_saved_meanwhile_is_kept(self, monkeypatch):
        draft = skeleton()
        self._failed(draft, monkeypatch, lambda path: path.write_text("by hand\n", "utf-8"))
        assert held(draft, "scope.md").read_text(encoding="utf-8") == "by hand\n"

    def test_a_file_that_is_gone_does_not_hide_the_error(self, monkeypatch):
        draft = skeleton()
        self._failed(draft, monkeypatch, lambda path: path.unlink())
        assert not held(draft, "scope.md").exists()


class TestToSkeleton:
    @pytest.mark.parametrize("before", [None, "skeleton-planned"])
    def test_it_snapshots_the_points_and_writes_the_line(self, before):
        draft = skeleton()
        if before:
            set_line(draft, before)
        found = build_dossier_stage(str(draft), "skeleton")
        assert (found["was"], found["stage"], found["snapshot"]) == (
            before,
            "skeleton",
            "001-skeleton",
        )
        assert (stage_of(draft), labels(draft)) == ("skeleton", ["skeleton"])
        assert dossier_stage_verdict(found) == 0
        assert (
            "not recorded" in held(draft, "scope.md").read_text("utf-8").split("draft digest:")[1]
        )

    @pytest.mark.parametrize("at", ["skeleton", "expanding", "draft", "revised"])
    def test_a_draft_that_had_one_is_refused(self, at):
        draft = skeleton()
        set_line(draft, at)
        with pytest.raises(Conflict, match=f"already at {at}.*rollback"):
            build_dossier_stage(str(draft), "skeleton")
        assert labels(draft) == []

    @pytest.mark.parametrize(
        "text, problem",
        [
            ("# T\n\n## A\n", "no point"),
            ("## A\n\n**Gap:** g\n", "no point"),
            (f"{SURVEY}\nStray prose.\n", "line 18 is neither a point"),
            (SURVEY.replace(f" [@{SYNC}]", ""), "line 15 has no source"),
            (SURVEY.replace(f" [@{SYNC}]", " (uncited)"), "line 15 has no source"),
            (f"{SURVEY}\n**Point:** b [@nobody_here_2020]\n", "nobody_here_2020, which has no evi"),
        ],
    )
    def test_a_draft_that_is_no_valid_skeleton_is_refused(self, text, problem):
        draft = skeleton(text)
        before = snapshot_of_files(draft)
        with pytest.raises(DossierError, match=problem):
            build_dossier_stage(str(draft), "skeleton")
        assert snapshot_of_files(draft) == before

    def test_a_gate_failure_is_refused_with_the_key_and_its_line(self):
        draft = skeleton(f"{SURVEY}\n**Point:** b [@nobody_here_2020]\n")
        evidence = held(draft, "evidence.md")
        evidence.write_text(evidence.read_text("utf-8") + "## `nobody_here_2020`\n", "utf-8")
        with pytest.raises(DossierError, match=r"gate refuses .*nobody_here_2020 \(line 18\)\."):
            build_dossier_stage(str(draft), "skeleton")
        assert stage_of(draft) is None

    def test_with_no_ledger_the_refusal_says_why(self, monkeypatch):
        draft = skeleton()
        monkeypatch.setattr(
            _stage_command.citation_gate, "citable", lambda: (set(), {}, "no ledger here.")
        )
        with pytest.raises(DossierError, match="no ledger here"):
            build_dossier_stage(str(draft), "skeleton")

    def test_another_genre_is_refused(self):
        with pytest.raises(DossierError, match="survey, thesis-chapter or textbook-chapter.*tutor"):
            build_dossier_stage(str(skeleton(genre="tutorial")), "skeleton")

    def test_a_failed_snapshot_leaves_no_line(self, monkeypatch):
        draft = skeleton()

        def fails(*args, **kwargs):
            raise VersionError("no room")

        monkeypatch.setattr(_stage, "take", fails)
        with pytest.raises(VersionError):
            build_dossier_stage(str(draft), "skeleton")
        assert stage_of(draft) is None

    def test_a_second_skeleton_gets_a_number(self):
        draft = skeleton()
        take(draft, trigger=MANUAL, label="blank", with_dossier=True)
        build_dossier_stage(str(draft), "skeleton")
        build_dossier_rollback(str(draft), "blank", force=True)
        assert build_dossier_stage(str(draft), "skeleton")["snapshot"].endswith("-skeleton-2")


class TestToExpanding:
    def test_the_cuts_are_recorded_and_the_authors_version_is_kept(self):
        draft = baselined()
        edit(draft, SHADOW_POINT, "")
        found = build_dossier_stage(str(draft), "expanding")
        assert (found["was"], found["stage"], found["snapshot"]) == (
            "skeleton",
            "expanding",
            "002-skeleton-edited",
        )
        line = f"- Point under Why Twins Need Standards: {SHADOW} (cited {OVERVIEW})"
        assert found["recorded"] == [line]
        steering = held(draft, "steering.md").read_text("utf-8")
        heading, _, body = steering.partition("\n## Cut from the skeleton (")[2].partition(")\n\n")
        assert (len(heading), body) == (10, f"{line}\n")
        assert "`" not in body and "@" not in body
        assert OVERVIEW not in held(draft, "rejected.md").read_text("utf-8")
        saved = list_versions(draft)[1]
        assert saved.source.read_bytes() == draft.read_bytes()
        assert found["points"]["prunable"] == [OVERVIEW]

    def test_a_cut_with_a_key_or_code_in_its_words_is_recorded_without_either_mark(self):
        text = f"**Point:** Run `gate` as [@{SYNC}] says.\n\n**Point:** b [@{INTEROP}]\n"
        draft = baselined(text)
        edit(draft, f"**Point:** Run `gate` as [@{SYNC}] says.\n", "")
        (line,) = build_dossier_stage(str(draft), "expanding")["recorded"]
        assert line == f"- Point: Run gate as [{SYNC}] says. (cited {SYNC})"

    def test_nothing_cut_leaves_steering_alone(self):
        draft = baselined()
        before = held(draft, "steering.md").read_bytes()
        assert build_dossier_stage(str(draft), "expanding")["recorded"] == []
        assert held(draft, "steering.md").read_bytes() == before

    @pytest.mark.parametrize(
        "old, new",
        [(SHADOW, "A shadow is no twin."), ("## Keeping State\n", "## Keeping State\n\nStray.\n")],
        ids=["uncertain", "unparsed"],
    )
    def test_an_open_question_saves_the_authors_version_alone_and_fails(self, old, new):
        draft = baselined()
        edit(draft, old, new)
        before = snapshot_of_files(draft)
        found = build_dossier_stage(str(draft), "expanding")
        after = snapshot_of_files(draft)
        assert {path: after[path] for path in before} == before
        saved = list_versions(draft)[-1]
        assert saved.source.read_bytes() == draft.read_bytes()
        assert all(path.is_relative_to(saved.path) for path in set(after) - set(before))
        assert (found["stage"], found["snapshot"], dossier_stage_verdict(found)) == (
            "skeleton",
            "002-skeleton-edited",
            1,
        )
        build_dossier_stage(str(draft), "expanding")
        assert snapshot_of_files(draft) == after
        assert found["points"]["uncertain"] or found["points"]["unparsed"]

    @pytest.mark.parametrize("answer, recorded", [("same", 0), ("cut", 1)])
    def test_a_settled_question_is_not_asked_again(self, answer, recorded):
        draft = baselined()
        edit(draft, SHADOW, "A shadow is no twin.")
        (asked,) = build_dossier_points(str(draft))["uncertain"]
        build_dossier_points(str(draft), [asked["id"], answer])
        found = build_dossier_stage(str(draft), "expanding")
        assert (found["stage"], len(found["recorded"])) == ("expanding", recorded)

    def test_run_again_it_prints_the_recorded_comparison_and_writes_nothing(self):
        draft = baselined()
        edit(draft, SHADOW_POINT, "")
        first = build_dossier_stage(str(draft), "expanding")
        draft.write_text(PROSE, encoding="utf-8")
        before = snapshot_of_files(draft)
        again = build_dossier_stage(str(draft), "expanding")
        assert snapshot_of_files(draft) == before
        assert (again["points"], again["snapshot"], again["recorded"]) == (
            first["points"],
            first["snapshot"],
            [],
        )
        assert dossier_stage_verdict(again) == 0

    def test_expanding_again_in_a_later_session_starts_a_run(self, tmp_path, monkeypatch):
        draft = baselined()
        first = build_dossier_stage(str(draft), "expanding")
        _in_claude(tmp_path, monkeypatch)
        again = build_dossier_stage(str(draft), "expanding")
        (row,) = _log.rows()
        assert (row["kind"], row["session"]) == ("start", "cc1")
        assert draft.as_posix().endswith(row["draft"])
        assert again["snapshot"] == first["snapshot"]

    def test_expanding_again_in_the_same_session_keeps_the_agents_prose_its_own(
        self, tmp_path, monkeypatch
    ):
        draft = baselined()
        _in_claude(tmp_path, monkeypatch)
        build_dossier_stage(str(draft), "expanding")
        draft.write_text("Ladders climb slowly upward.\n", encoding="utf-8")
        build_dossier_stage(str(draft), "expanding")
        draft.write_text("Ladders climb slowly upward.\n\nRivers bend.\n", encoding="utf-8")
        mark_run(draft, "end", "skeleton-expander", run_session())
        assert shares_of(draft) == (0, 6)
        assert [row["kind"] for row in _log.rows()] == ["start"]

    def test_expanding_again_after_the_run_ended_starts_another(self, tmp_path, monkeypatch):
        draft = baselined()
        _in_claude(tmp_path, monkeypatch)
        build_dossier_stage(str(draft), "expanding")
        build_tokens_mark(str(draft), "skeleton-expander")
        build_dossier_stage(str(draft), "expanding")
        assert [row["kind"] for row in _log.rows()] == ["start", "mark", "start"]

    def test_a_deleted_skeleton_snapshot_is_refused_by_name(self):
        draft = skeleton()
        set_line(draft, "skeleton")
        before = snapshot_of_files(draft)
        with pytest.raises(NotFound, match="no `skeleton` snapshot"):
            build_dossier_stage(str(draft), "expanding")
        assert snapshot_of_files(draft) == before

    def test_a_skeleton_snapshot_whose_draft_is_gone_is_refused_too(self):
        draft = baselined()
        list_versions(draft)[0].source.unlink()
        with pytest.raises(NotFound, match="no `skeleton` snapshot"):
            build_dossier_stage(str(draft), "expanding")

    def test_a_deleted_edited_snapshot_is_refused_and_the_prose_is_not_taken_for_it(self):
        draft = baselined()
        set_edited = held(draft, "scope.md")
        edit(set_edited, "- stage: skeleton", "- stage: expanding")
        with pytest.raises(NotFound, match="no `skeleton-edited` snapshot"):
            build_dossier_stage(str(draft), "expanding")
        assert labels(draft) == ["skeleton"]

    @pytest.mark.parametrize("at", [None, "skeleton-planned", "draft", "revised"])
    def test_only_a_skeleton_can_be_expanded(self, at):
        draft = skeleton()
        if at:
            set_line(draft, at)
        with pytest.raises(Conflict, match="is not a skeleton"):
            build_dossier_stage(str(draft), "expanding")

    def test_a_skeleton_with_every_entry_gone_is_refused(self):
        draft = baselined()
        draft.write_text("# T\n", encoding="utf-8")
        with pytest.raises(DossierError, match="holds no point"):
            build_dossier_stage(str(draft), "expanding")

    def test_an_expansion_that_was_rolled_back_records_its_cuts_once(self):
        draft = baselined()
        edit(draft, SHADOW_POINT, "")
        build_dossier_stage(str(draft), "expanding")
        draft.write_text(PROSE, encoding="utf-8")
        build_dossier_rollback(str(draft), "skeleton-edited", force=True)
        assert stage_of(draft) == "skeleton"
        assert SHADOW not in held(draft, "steering.md").read_text("utf-8")
        edit(draft, "**Figure idea:** The levels as a ladder.\n", "")
        found = build_dossier_stage(str(draft), "expanding")
        assert [line.partition(":")[2][:9] for line in found["recorded"]] == [
            " A shadow",
            " The leve",
        ]
        assert found["snapshot"].endswith("-skeleton-edited-2")
        assert held(draft, "steering.md").read_text("utf-8").count(SHADOW) == 1

    def test_a_rollback_to_the_skeleton_is_a_skeleton_again(self):
        draft = expanded()
        draft.write_text(PROSE, encoding="utf-8")
        build_dossier_stamp(str(draft))
        assert stage_of(draft) == "draft"
        build_dossier_rollback(str(draft), "skeleton", force=True)
        assert (stage_of(draft), draft.read_text("utf-8")) == ("skeleton", SURVEY)

    def test_a_steering_file_that_is_gone_is_written_anew(self):
        draft = baselined()
        held(draft, "steering.md").unlink()
        edit(draft, SHADOW_POINT, "")
        build_dossier_stage(str(draft), "expanding")
        assert held(draft, "steering.md").read_text("utf-8").startswith("# Steering\n")

    def test_crlf_files_keep_their_line_endings(self):
        draft = baselined()
        edit(draft, SHADOW_POINT, "")
        for path in (draft, held(draft, "scope.md"), held(draft, "steering.md")):
            raw = path.read_bytes().replace(b"\r\n", b"\n")
            path.write_bytes(raw.replace(b"\n", b"\r\n"))
        found = build_dossier_stage(str(draft), "expanding")
        assert (found["stage"], len(found["recorded"])) == ("expanding", 1)
        draft.write_bytes(PROSE.replace("\n", "\r\n").encode())
        build_dossier_stamp(str(draft))
        for name in ("scope.md", "steering.md"):
            raw = held(draft, name).read_bytes()
            assert raw.count(b"\n") == raw.count(b"\r\n") > 0

    @pytest.mark.parametrize("mangled", ["    {}", "2. {}", "> {}", "text {}"])
    def test_a_point_still_in_the_file_is_never_recorded_as_cut(self, mangled):
        draft = baselined()
        edit(draft, f"**Point:** {SHADOW}", mangled.format(f"**Point:** {SHADOW}"))
        found = build_dossier_stage(str(draft), "expanding")
        assert (found["stage"], found["recorded"], found["points"]["cut"]) == ("skeleton", [], [])
        assert SHADOW not in held(draft, "steering.md").read_text("utf-8")

    @pytest.mark.parametrize("label", ["skeleton 3", "skeleton", "skeleton-edited"])
    def test_a_persons_snapshot_named_like_ours_is_not_the_baseline(self, label):
        draft = skeleton()
        if label == "skeleton 3":
            build_dossier_stage(str(draft), "skeleton")
            edit(draft, SHADOW_POINT, "")
        build_dossier_snapshot(str(draft), label)
        if stage_of(draft) is None:
            build_dossier_stage(str(draft), "skeleton")
            edit(draft, SHADOW_POINT, "")
        found = build_dossier_stage(str(draft), "expanding")
        assert (len(found["recorded"]), found["stage"]) == (1, "expanding")
        assert list_versions(draft)[-1].trigger == "skeleton-edited"
        assert build_dossier_points(str(draft))["read_from"] == found["snapshot"]

    def test_a_restored_point_is_no_longer_listed_as_cut(self):
        draft = baselined()
        edit(draft, SHADOW_POINT, "")
        (line,) = build_dossier_stage(str(draft), "expanding")["recorded"]
        steering = held(draft, "steering.md").read_text("utf-8")
        build_dossier_rollback(str(draft), "skeleton-edited", force=True)
        mine = f"\n## Mine\n\n{line}\n"
        held(draft, "steering.md").write_text(f"{steering}- my own line\n{mine}", "utf-8")
        edit(draft, "**Figure idea:**", f"{SHADOW_POINT}**Figure idea:**")
        found = build_dossier_stage(str(draft), "expanding")
        assert (found["recorded"], found["withdrawn"]) == ([], [line])
        after = held(draft, "steering.md").read_text("utf-8")
        assert after == f"{steering}- my own line\n{mine}".replace(f"{line}\n", "", 1)

    def test_a_heading_left_with_no_cut_goes_with_its_last_line(self):
        draft = baselined()
        before = held(draft, "steering.md").read_text("utf-8")
        edit(draft, SHADOW_POINT, "")
        (line,) = build_dossier_stage(str(draft), "expanding")["recorded"]
        steering = held(draft, "steering.md").read_text("utf-8")
        build_dossier_rollback(str(draft), "skeleton", force=True)
        edit(draft, "**Figure idea:** The levels as a ladder.\n\n", "")
        held(draft, "steering.md").write_text(f"{steering}\n## After\n", "utf-8")
        found = build_dossier_stage(str(draft), "expanding")
        assert found["withdrawn"] == [line]
        after = held(draft, "steering.md").read_text("utf-8")
        assert after.startswith(f"{before.rstrip()}\n\n## After\n\n## Cut from the skeleton (")
        assert SHADOW not in after

    def test_a_cut_duplicate_is_not_forbidden_while_the_other_is_kept(self):
        draft = baselined(f"{SURVEY}\n{SHADOW_POINT}")
        edit(draft, SHADOW_POINT, "")
        found = build_dossier_stage(str(draft), "expanding")
        assert (len(found["points"]["cut"]), found["recorded"]) == (1, [])


class TestSaveEdited:
    def test_a_second_click_takes_no_second_snapshot(self):
        draft = baselined()
        edit(draft, SHADOW_POINT, "")
        first = _stage.save_edited(draft, in_session=False)
        assert _stage.save_edited(draft, in_session=False) == first
        found = build_dossier_stage(str(draft), "expanding")
        assert (found["snapshot"], labels(draft)) == (
            "002-skeleton-edited",
            ["skeleton", "skeleton-edited"],
        )
        draft.write_text(PROSE, encoding="utf-8")
        assert _stage.save_edited(draft, in_session=False) == first

    def test_an_edit_after_it_is_saved_again(self):
        draft = baselined()
        _stage.save_edited(draft)
        edit(draft, SHADOW_POINT, "")
        assert _stage.save_edited(draft).label == "skeleton-edited-2"


def test_the_steps_say_whether_an_approved_skeleton_is_kept():
    draft = baselined()
    assert steps_entry(draft)["skeleton"] is False
    build_dossier_stage(str(draft), "expanding")
    assert steps_entry(draft)["skeleton"] is True
    draft.unlink()
    assert steps_entry(draft)["skeleton"] is False


def test_the_steps_show_though_a_snapshot_cannot_be_read():
    draft = expanded()
    folder = held(draft, "versions")
    next(folder.glob("*/snapshot.json")).write_text("{", encoding="utf-8")
    with pytest.raises(VersionError):
        list_versions(draft)
    assert steps_entry(draft)["skeleton"] is False


class TestAuthorship:
    def in_session(self, monkeypatch):
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "s1")

    def test_the_agent_wrote_the_skeleton_and_the_author_the_edits(self, monkeypatch):
        self.in_session(monkeypatch)
        draft = dossier_with("topic/survey.md", "survey")
        draft.write_text("# T\n", encoding="utf-8")
        mark_revision(draft)
        draft.write_text(SURVEY, encoding="utf-8")
        build_dossier_stage(str(draft), "skeleton")
        edit(draft, SHADOW, "My own words entirely here.")
        (asked,) = build_dossier_points(str(draft))["uncertain"]
        build_dossier_points(str(draft), [asked["id"], "same"])
        build_dossier_stage(str(draft), "expanding")
        by = [entry["by"] for entry in journal(draft)]
        assert ["agent" in who for who in by][-2:] == [True, False]


class TestStamp:
    def test_an_expanded_skeleton_becomes_a_draft_even_after_a_marker(self):
        draft = expanded()
        draft.write_text(PROSE, encoding="utf-8")
        mark_revision(draft)
        stamped = build_dossier_stamp(str(draft))
        assert stamped["stage"] == "draft"
        assert stamped["said"] == ("Stamped. The agent's next revision starts from this text.")

    @pytest.mark.parametrize("revised, stage", [(False, "draft"), (True, "revised")])
    def test_a_draft_with_no_line_gets_one(self, revised, stage):
        draft = skeleton(PROSE)
        if revised:
            mark_revision(draft)
        before = held(draft, "scope.md").read_text("utf-8")
        found = build_dossier_stamp(str(draft))
        after = held(draft, "scope.md").read_text("utf-8")
        assert (found["stage"], found["results_left"], stage_of(draft)) == (stage, [], stage)
        added = [line for line in after.splitlines() if line not in before.splitlines()]
        assert added == [f"- stage: {stage}", f"- draft digest: `{found['digest']}`"]

    def test_a_revision_moves_a_draft_to_revised(self):
        draft = skeleton(PROSE)
        assert build_dossier_stamp(str(draft))["stage"] == "draft"
        assert build_dossier_stamp(str(draft))["stage"] == "draft"
        mark_revision(draft)
        assert build_dossier_stamp(str(draft))["stage"] == "revised"

    @pytest.mark.parametrize("at", ["skeleton-planned", "skeleton", "expanding"])
    @pytest.mark.parametrize(
        "text, problem",
        [
            (SURVEY, "markers on lines 5, 8, 11, 15"),
            (f"{PROSE}\n**Point**: left\n", "markers on line 7"),
            (f"{PROSE}\n- **Point:** left\n", "markers on line 7"),
            ("# T\n\n## A\n", "only a title and headings"),
        ],
    )
    def test_a_draft_that_is_not_written_is_refused(self, at, text, problem):
        draft = skeleton(text)
        set_line(draft, at)
        before = held(draft, "scope.md").read_bytes()
        with pytest.raises(Conflict, match=f"is at {at} and .*{problem}") as refused:
            build_dossier_stamp(str(draft))
        assert ("dossier stage" in str(refused.value)) is (at != "expanding")
        assert held(draft, "scope.md").read_bytes() == before

    def test_a_marker_after_a_tex_heading_is_refused(self):
        draft = skeleton("\\paragraph{X} \\textbf{Point:} left\n", name="topic/c.tex")
        set_line(draft, "expanding")
        with pytest.raises(Conflict, match="line 1"):
            build_dossier_stamp(str(draft))

    @pytest.mark.parametrize("at", ["skeleton-planned", "skeleton", "expanding"])
    def test_prose_written_instead_of_the_points_is_a_draft(self, at):
        draft = skeleton() if at == "skeleton-planned" else baselined()
        if at != "skeleton":
            set_line(draft, at)
        draft.write_text(PROSE, encoding="utf-8")
        if at == "skeleton":
            with pytest.raises(DossierError, match="holds no point.*dossier stamp"):
                build_dossier_stage(str(draft), "expanding")
        assert build_dossier_stamp(str(draft))["stage"] == stage_of(draft) == "draft"
        found = build_dossier_points(str(draft))
        assert (found["baseline"], found["cut"]) == (None, [])

    def test_a_marker_left_is_refused_with_its_line_and_your_result_is_allowed(self):
        draft = expanded()
        draft.write_text(f"{PROSE}\n**Point:** a\n\n**Gap:** b\n\n**Your result:** r\n", "utf-8")
        with pytest.raises(Conflict, match="lines 7, 9"):
            build_dossier_stamp(str(draft))
        draft.write_text(f"{PROSE}\n**Point:** a\n", "utf-8")
        with pytest.raises(Conflict, match=r"line 7\."):
            build_dossier_stamp(str(draft))
        draft.write_text(f"{PROSE}\n**Your result:** r\n", "utf-8")
        found = build_dossier_stamp(str(draft))
        assert (found["stage"], found["results_left"]) == ("draft", [7])


class TestTheLine:
    def test_it_goes_after_the_genre_and_is_changed_in_place(self):
        text = _stage.with_stage("# Scope\n\n- genre: survey\n- draft: x\n", "skeleton")
        assert text == "# Scope\n\n- genre: survey\n- stage: skeleton\n- draft: x\n"
        assert "- stage: draft\n- draft: x" in _stage.with_stage(text, "draft")
        assert _stage.with_stage(text, "draft").count("stage:") == 1

    @pytest.mark.parametrize(
        "text, expected",
        [
            ("", "- stage: draft\n"),
            ("# Scope\n", "# Scope\n\n- stage: draft\n"),
            ("# Scope\n\n## Reader\n", "# Scope\n\n- stage: draft\n\n## Reader\n"),
        ],
    )
    def test_a_scope_with_no_genre_gets_it_at_the_end_of_its_header(self, text, expected):
        assert _stage.with_stage(text, "draft") == expected


class TestRefusals:
    def test_a_stage_that_is_not_set_this_way(self):
        with pytest.raises(UsageRefused):
            build_dossier_stage(str(skeleton()), "draft")

    def test_a_missing_draft(self):
        with pytest.raises(NotFound, match="No such draft"):
            build_dossier_stage("content/drafts/none.md", "skeleton")

    def test_a_missing_dossier(self):
        draft = skeleton()
        held(draft, "scope.md").unlink()
        with pytest.raises(NotFound, match="--skeleton"):
            build_dossier_stage(str(draft), "skeleton")


@pytest.mark.parametrize("at", ["skeleton", "draft"])
def test_a_restored_archive_can_be_compared_and_rolled_back(at, tmp_path):
    draft = baselined()
    edit(draft, SHADOW_POINT, "")
    build_dossier_stage(str(draft), "expanding")
    if at == "draft":
        draft.write_text(PROSE, encoding="utf-8")
        build_dossier_stamp(str(draft))
    else:
        build_dossier_rollback(str(draft), "skeleton-edited", force=True)
    before = build_dossier_points(str(draft))
    archive, _ = export(["topic/survey"], out=tmp_path / "a.tar.gz")
    shutil.rmtree(config.DOSSIERS_DIR)
    restore(archive, force=True)
    after = build_dossier_points(str(draft))
    assert (stage_of(draft), after) == (at, before)
    assert [entry["text"] for entry in after["cut"]] == [SHADOW]
    build_dossier_rollback(str(draft), "skeleton-edited", force=True)
    assert (stage_of(draft), draft.read_text("utf-8")) == (
        "skeleton",
        SURVEY.replace(SHADOW_POINT, ""),
    )
    build_dossier_rollback(str(draft), "skeleton", force=True)
    assert (stage_of(draft), draft.read_text("utf-8")) == ("skeleton", SURVEY)


def test_an_export_carries_the_stage_the_answers_and_the_snapshots(tmp_path):
    draft = baselined()
    edit(draft, SHADOW, "A shadow is no twin.")
    (asked,) = build_dossier_points(str(draft))["uncertain"]
    build_dossier_points(str(draft), [asked["id"], "cut"])
    build_dossier_stage(str(draft), "expanding")
    before = build_dossier_stage(str(draft), "expanding")["points"]
    archive, _ = export(["topic/survey"], out=tmp_path / "a.tar.gz")
    shutil.rmtree(config.DOSSIERS_DIR)
    restore(archive, force=True)
    assert build_dossier_points(str(draft))["cut"] == before["cut"]
    assert stage_of(draft) == "expanding"
