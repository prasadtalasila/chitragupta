import pytest

from chitragupta.core.journal import _steps
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style import (
    actions as style_actions,
    check as style_check,
    fix as style_fix,
    fixed as style_fixed,
)
from chitragupta.core.policy import scope
from chitragupta.core.refusals import Conflict, UsageRefused
from tests.kits.draft import with_dossier


TEXT = "It is obviously true.\n\nThe set is comprised of parts. Utilize it \\citep{sample_dt_overview_2024}.\n"


def vale_found(text, rules):
    found = []
    for number, line in enumerate(text.split("\n"), 1):
        for match, check, action in rules:
            start = line.find(match)
            while start >= 0:
                found.append(
                    {
                        "Check": check,
                        "Match": match,
                        "Line": number,
                        "Span": [start + 1, start + len(match)],
                        "Message": f"'{match}' flagged.",
                        "Severity": "warning",
                        "Action": action,
                    }
                )
                start = line.find(match, start + 1)
    return found


RULES = [
    ("obviously", "chitragupta.DefectMarkers", {"Name": "remove", "Params": None}),
    ("is comprised of", "chitragupta.Wordy", {"Name": "replace", "Params": ["comprises"]}),
    ("Utilize", "chitragupta.Just", {"Name": "replace", "Params": ["use"]}),
    ("parts", "chitragupta.Choice", {"Name": "replace", "Params": ["pieces", "bits"]}),
    ("citep", "chitragupta.Cite", {"Name": "remove", "Params": None}),
    ("true", "chitragupta.NoFix", {"Name": "edit", "Params": ["x"]}),
    ("very", "chitragupta.Very", {"Name": "remove", "Params": None}),
]


@pytest.fixture
def draft(survey_draft):
    return with_dossier(survey_draft, TEXT)


@pytest.fixture(autouse=True)
def fake_check(monkeypatch):
    monkeypatch.setattr(
        style_check,
        "run_vale",
        lambda path, language: vale_found(path.read_text(encoding="utf-8"), RULES),
    )
    monkeypatch.setattr(style_check, "PYTHON_CHECKS", ())
    monkeypatch.setattr(style_check._profile_check, "profile_findings", lambda _d: ([], []))


def group_of(draft, match):
    report = style_check.check(draft, "en-GB", propose=False)
    return next(f for f in report["findings"] if f["match"] == match)


class TestBuildStyleFix:
    def test_a_group_fix_removes_every_occurrence_and_names_the_lines(self, draft):
        payload = style_actions.build_style_fix(str(draft), group_of(draft, "obviously")["id"])
        assert draft.read_text(encoding="utf-8").startswith("It is true.\n")
        assert payload["changed"][0]["before"] == "It is obviously true."
        assert payload["changed"][0]["after"] == "It is true."
        assert payload["skipped"] == []

    @pytest.mark.parametrize("module, name", [(style_check, "check"), (style_actions, "_snapshot")])
    def test_an_edit_made_while_it_runs_refuses_the_fix_and_nothing_records_it(
        self, draft, monkeypatch, module, name
    ):
        ident, real = group_of(draft, "obviously")["id"], getattr(module, name)
        theirs = b"Their own line.\r\n" + TEXT.encode("utf-8")

        def then_edit(*args, **named):
            found = real(*args, **named)
            draft.write_bytes(theirs)
            return found

        monkeypatch.setattr(module, name, then_edit)
        with pytest.raises(Conflict, match="changed while this command ran"):
            style_actions.build_style_fix(str(draft), ident)
        assert draft.read_bytes() == theirs
        assert not (dossier.dossier_dir(draft) / dossier.STYLE_FIXED_MD).exists()

    def test_a_replacement_is_made_in_place(self, draft):
        style_actions.build_style_fix(str(draft), group_of(draft, "is comprised of")["id"])
        assert "The set comprises parts." in draft.read_text(encoding="utf-8")

    def test_a_group_fix_on_a_review_group_is_refused_naming_its_occurrences(self, draft):
        found = group_of(draft, "Utilize")
        with pytest.raises(UsageRefused, match=found["occurrences"][0]["id"].replace(".", r"\.")):
            style_actions.build_style_fix(str(draft), found["id"])
        assert draft.read_text(encoding="utf-8") == TEXT

    def test_one_occurrence_of_a_review_group_may_be_fixed(self, draft):
        occurrence = group_of(draft, "Utilize")["occurrences"][0]["id"]
        style_actions.build_style_fix(str(draft), occurrence)
        assert "Use it" in draft.read_text(encoding="utf-8")

    def test_several_replacements_without_with_are_skipped_and_named(self, draft):
        found = group_of(draft, "parts")
        with pytest.raises(UsageRefused, match="pick one with --with"):
            style_actions.build_style_fix(str(draft), found["id"])

    def test_with_picks_one_of_the_offered_replacements(self, draft):
        style_actions.build_style_fix(str(draft), group_of(draft, "parts")["id"], "bits")
        assert "comprised of bits." in draft.read_text(encoding="utf-8")

    def test_with_text_not_offered_for_an_occurrence_is_refused(self, draft):
        occurrence = group_of(draft, "parts")["occurrences"][0]["id"]
        with pytest.raises(UsageRefused, match="does not offer"):
            style_actions.build_style_fix(str(draft), occurrence, "whatever")

    def test_with_text_no_occurrence_offers_refuses_the_group(self, draft):
        found = group_of(draft, "is comprised of")
        with pytest.raises(UsageRefused, match="does not offer 'employ'"):
            style_actions.build_style_fix(str(draft), found["id"], "employ")
        assert draft.read_text(encoding="utf-8") == TEXT

    def test_a_review_group_refusal_leaves_out_a_dismissed_occurrence(self, draft):
        found = group_of(draft, "Utilize")
        occurrence = found["occurrences"][0]["id"]
        style_actions.build_style_dismiss(str(draft), occurrence)
        with pytest.raises(UsageRefused, match="none has a fix"):
            style_actions.build_style_fix(str(draft), found["id"])

    @pytest.mark.parametrize("raised", [ValueError("malformed"), FileNotFoundError("gone")])
    def test_a_check_that_cannot_run_is_a_refusal(self, draft, monkeypatch, raised):
        def broken(*_args, **_kwargs):
            raise raised

        monkeypatch.setattr(style_check, "check", broken)
        with pytest.raises(UsageRefused, match=str(raised)):
            style_actions.build_style_fix(str(draft), "abc123")
        with pytest.raises(UsageRefused, match=str(raised)):
            style_actions.build_style_dismiss(str(draft), "abc123.0000")

    def test_an_unknown_group_id_is_refused(self, draft):
        with pytest.raises(UsageRefused, match="No style finding has the id abcdef"):
            style_actions.build_style_fix(str(draft), "abcdef")

    def test_an_id_naming_two_groups_is_refused(self):
        twice = [{"id": "abcdef", "occurrences": []}] * 2
        with pytest.raises(UsageRefused, match="names 2 groups"):
            style_fix.plan(twice, "abcdef")

    def test_a_group_fix_leaves_a_dismissed_occurrence_alone(self, draft):
        draft.write_text("It is very so.\nAnd very so.\n", encoding="utf-8", newline="\n")
        found = group_of(draft, "very")
        style_actions.build_style_dismiss(str(draft), found["occurrences"][0]["id"])
        style_actions.build_style_fix(str(draft), found["id"])
        assert draft.read_text(encoding="utf-8") == "It is very so.\nAnd so.\n"

    def test_an_unknown_id_without_vale_names_the_vale_error(self, draft, monkeypatch):
        report = {"findings": [], "vale_error": "Vale is not installed"}
        monkeypatch.setattr(style_check, "check", lambda *_a, **_k: report)
        with pytest.raises(UsageRefused, match="Vale is not installed"):
            style_actions.build_style_fix(str(draft), "abcdef")

    def test_an_edit_overlapping_a_citation_has_no_fix_to_apply(self, draft):
        occurrence = group_of(draft, "citep")["occurrences"][0]["id"]
        with pytest.raises(UsageRefused, match="no fix"):
            style_actions.build_style_fix(str(draft), occurrence)
        assert draft.read_text(encoding="utf-8") == TEXT

    def test_a_group_fix_skips_an_edit_meeting_the_one_before_it_and_names_it(self, draft):
        draft.write_text("It is very very.\ngood very very\n", encoding="utf-8", newline="\n")
        found = group_of(draft, "very")
        payload = style_actions.build_style_fix(str(draft), found["id"])
        assert draft.read_text(encoding="utf-8") == "It is very.\ngood very\n"
        second = [found["occurrences"][1]["id"], found["occurrences"][3]["id"]]
        assert [skip["id"] for skip in payload["skipped"]] == second
        assert all("meets" in skip["reason"] for skip in payload["skipped"])

    def test_an_occurrence_with_no_fix_is_refused(self, draft):
        occurrence = group_of(draft, "true")["occurrences"][0]["id"]
        with pytest.raises(UsageRefused, match="no fix"):
            style_actions.build_style_fix(str(draft), occurrence)

    def test_a_stale_id_is_refused_as_not_found(self, draft):
        occurrence = group_of(draft, "obviously")["occurrences"][0]["id"]
        draft.write_text(
            TEXT.replace("It is obviously", "It was obviously"), encoding="utf-8", newline="\n"
        )
        with pytest.raises(UsageRefused, match="No style finding"):
            style_actions.build_style_fix(str(draft), occurrence)

    def test_a_snapshot_with_the_dossier_is_taken_first(self, draft):
        payload = style_actions.build_style_fix(str(draft), group_of(draft, "obviously")["id"])
        assert payload["snapshot"].startswith("cli-style-fix-")
        held = list(dossier.dossier_dir(draft).glob(f"versions/*{payload['snapshot']}*/*.md"))
        assert any(path.read_text(encoding="utf-8") == TEXT for path in held)

    def test_no_snapshot_is_taken_without_a_dossier(self, draft):
        for path in dossier.dossier_dir(draft).iterdir():
            path.unlink()
        payload = style_actions.build_style_fix(str(draft), group_of(draft, "obviously")["id"])
        assert payload["snapshot"] is None

    def test_the_gate_runs_on_the_fixed_draft(self, draft):
        payload = style_actions.build_style_fix(str(draft), group_of(draft, "obviously")["id"])
        assert [file["path"] for file in payload["gate"]["files"]] == [str(draft)]

    def test_the_write_is_atomic(self, draft, monkeypatch):
        written = []
        monkeypatch.setattr(
            _steps, "write_atomically", lambda path, data: written.append((path, data))
        )
        style_actions.build_style_fix(str(draft), group_of(draft, "obviously")["id"])
        assert written[0] == (draft, TEXT.replace("obviously ", "").encode("utf-8"))


class TestTheFixesAreRecorded:
    def test_a_group_fix_records_each_changed_place_and_not_one_it_skipped(self, draft):
        draft.write_text("It is very very.\ngood very very\n", encoding="utf-8", newline="\n")
        payload = style_actions.build_style_fix(str(draft), group_of(draft, "very")["id"])
        assert len(payload["skipped"]) == 2
        rows = style_fixed.read(draft)
        assert list(rows) == [change["id"] for change in payload["changed"]]
        assert {row["match"] for row in rows.values()} == {"very"}

    def test_a_refused_fix_records_nothing(self, draft):
        with pytest.raises(UsageRefused):
            style_actions.build_style_fix(str(draft), group_of(draft, "parts")["id"])
        assert style_fixed.read(draft) == {}

    @pytest.mark.parametrize("raised", [OSError("disk full"), ValueError("not UTF-8")])
    def test_a_failed_record_leaves_the_fix_made_and_says_so(self, draft, monkeypatch, raised):
        def broken(*_args):
            raise raised

        monkeypatch.setattr(style_fixed._saved_rows, "write_rows", broken)
        payload = style_actions.build_style_fix(str(draft), group_of(draft, "obviously")["id"])
        assert draft.read_text(encoding="utf-8").startswith("It is true.\n")
        assert any("not recorded" in note and str(raised) in note for note in payload["notes"])

    def test_a_click_is_the_persons_and_an_agents_run_the_agents(self, draft, monkeypatch):
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc1")
        clicked = group_of(draft, "obviously")["occurrences"][0]["id"]
        style_actions.build_style_fix(str(draft), clicked, write_scope=scope.UNRESTRICTED)
        ran = group_of(draft, "Utilize")["occurrences"][0]["id"]
        style_actions.build_style_fix(str(draft), ran)
        rows = style_fixed.read(draft)
        assert (rows[clicked]["by"], rows[ran]["by"]) == ("person", "agent")


class TestBuildStyleDismissAndRestore:
    def test_a_dismissal_is_recorded_with_its_sentence_and_reason(self, draft):
        occurrence = group_of(draft, "obviously")["occurrences"][0]["id"]
        payload = style_actions.build_style_dismiss(str(draft), occurrence, "on purpose")
        assert payload["dismissed"]["sentence"] == "It is obviously true."
        assert payload["dismissed"]["reason"] == "on purpose"
        assert group_of(draft, "obviously")["dismissed"] == 1

    def test_a_group_id_is_refused(self, draft):
        with pytest.raises(UsageRefused, match="occurrence id"):
            style_actions.build_style_dismiss(str(draft), group_of(draft, "obviously")["id"])

    def test_restore_brings_it_back(self, draft):
        occurrence = group_of(draft, "obviously")["occurrences"][0]["id"]
        style_actions.build_style_dismiss(str(draft), occurrence)
        payload = style_actions.build_style_restore(str(draft), occurrence)
        assert payload["restored"]["id"] == occurrence
        assert group_of(draft, "obviously")["dismissed"] == 0
