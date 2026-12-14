import pytest

from chitragupta.core.draft import dossier, style_actions, style_check, style_fix
from chitragupta.core.refusals import UsageRefused


def occurrence(text, match, line=1, nth=0, fix=None):
    row = text.split("\n")[line - 1]
    start = -1
    for _ in range(nth + 1):
        start = row.find(match, start + 1)
    found = {"id": f"g.{nth:04d}", "line": line, "column": start + 1}
    found["end_column"] = start + len(match)
    if fix:
        found["fix"] = fix
    return found


REMOVE = {"kind": "remove"}


def replace(*words):
    return {"kind": "replace", "replacements": list(words)}


class TestApplyFix:
    def test_a_replacement_takes_the_matched_words_place(self):
        text = "The set is comprised of parts.\n"
        occ = occurrence(text, "is comprised of", fix=replace("comprises"))
        assert style_fix.apply_fix(text, occ, "is comprised of", "comprises") == (
            "The set comprises parts.\n"
        )

    def test_a_replacement_keeps_the_matchs_initial_capital(self):
        text = "Utilize X here."
        occ = occurrence(text, "Utilize", fix=replace("use"))
        assert style_fix.apply_fix(text, occ, "Utilize", "use") == "Use X here."

    def test_a_removal_eats_one_adjacent_space(self):
        text = "This is obviously true."
        occ = occurrence(text, "obviously", fix=REMOVE)
        assert style_fix.apply_fix(text, occ, "obviously", None) == "This is true."

    def test_a_removal_that_began_a_sentence_capitalises_the_next_word(self):
        text = "Obviously the sky."
        occ = occurrence(text, "Obviously", fix=REMOVE)
        assert style_fix.apply_fix(text, occ, "Obviously", None) == "The sky."

    def test_a_removal_after_a_full_stop_capitalises_the_next_word(self):
        text = "It rains. Obviously the sky is grey."
        occ = occurrence(text, "Obviously", fix=REMOVE)
        assert style_fix.apply_fix(text, occ, "Obviously", None) == "It rains. The sky is grey."

    def test_a_removal_at_the_end_of_a_line_eats_the_space_before_it(self):
        text = "It is true obviously\nnext"
        occ = occurrence(text, "obviously", fix=REMOVE)
        assert style_fix.apply_fix(text, occ, "obviously", None) == "It is true\nnext"

    def test_it_works_on_a_later_line(self):
        text = "First.\n\nThis is obviously true.\n"
        occ = occurrence(text, "obviously", line=3, fix=REMOVE)
        assert style_fix.apply_fix(text, occ, "obviously", None) == "First.\n\nThis is true.\n"

    def test_text_that_no_longer_reads_as_the_match_is_refused(self):
        text = "This is obviously true."
        occ = occurrence(text, "obviously", fix=REMOVE)
        with pytest.raises(UsageRefused, match="no longer reads"):
            style_fix.apply_fix(text.replace("obviously", "plainly!!"), occ, "obviously", None)

    def test_an_occurrence_without_columns_is_refused(self):
        with pytest.raises(UsageRefused, match="no columns"):
            style_fix.apply_fix("x", {"id": "g.0000", "line": 1}, "x", None)


class TestCitationOverlap:
    @pytest.mark.parametrize(
        "text, match",
        [
            ("As shown \\citep{a} here.", "citep"),
            ("As shown [@a] here.", "@a"),
            ("As shown [see @a, p. 3] here.", "see"),
            ("As shown @a here.", "@a"),
        ],
    )
    def test_an_edit_inside_a_citation_overlaps_it(self, text, match):
        occ = occurrence(text, match)
        assert style_fix.overlaps_citation(text, occ)

    def test_an_edit_beside_a_citation_does_not(self):
        text = "Plainly \\citep{a} here."
        assert not style_fix.overlaps_citation(text, occurrence(text, "Plainly"))


TEXT = "It is obviously true.\n\nThe set is comprised of parts. Utilize it \\citep{a}.\n"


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
]


@pytest.fixture
def draft(survey_draft):
    survey_draft.write_text(TEXT, encoding="utf-8")
    dossier.init(survey_draft, "survey")
    return survey_draft


@pytest.fixture(autouse=True)
def fake_check(monkeypatch):
    monkeypatch.setattr(
        style_check,
        "run_vale",
        lambda path, language: vale_found(path.read_text(encoding="utf-8"), RULES),
    )
    monkeypatch.setattr(style_check, "PYTHON_CHECKS", ())
    monkeypatch.setattr(style_check.style_profile_check, "profile_findings", lambda _d: ([], []))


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

    def test_an_edit_overlapping_a_citation_is_refused(self, draft):
        occurrence = group_of(draft, "citep")["occurrences"][0]["id"]
        with pytest.raises(UsageRefused, match="overlaps a citation"):
            style_actions.build_style_fix(str(draft), occurrence)
        assert draft.read_text(encoding="utf-8") == TEXT

    def test_an_occurrence_with_no_fix_is_refused(self, draft):
        occurrence = group_of(draft, "true")["occurrences"][0]["id"]
        with pytest.raises(UsageRefused, match="no fix"):
            style_actions.build_style_fix(str(draft), occurrence)

    def test_a_stale_id_is_refused_as_not_found(self, draft):
        occurrence = group_of(draft, "obviously")["occurrences"][0]["id"]
        draft.write_text(TEXT.replace("It is obviously", "It was obviously"), encoding="utf-8")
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
            style_actions, "write_atomically", lambda path, data: written.append((path, data))
        )
        style_actions.build_style_fix(str(draft), group_of(draft, "obviously")["id"])
        assert written == [(draft, TEXT.replace("obviously ", "").encode("utf-8"))]


class TestBuildStyleDismissAndRestore:
    def test_a_dismissal_is_recorded_with_its_sentence_and_reason(self, draft):
        occurrence = group_of(draft, "obviously")["occurrences"][0]["id"]
        payload = style_actions.build_style_dismiss(str(draft), occurrence, "on purpose")
        assert payload["dismissed"]["sentence"] == "it is obviously true."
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
