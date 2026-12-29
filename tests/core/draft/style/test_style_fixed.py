import pytest

from chitragupta.core import events
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style import fix as style_fix, fixed as style_fixed
from chitragupta.core.draft.style.fixed import SavedFix
from chitragupta.core.draft.style.occurrences import group, group_id, occurrence_id
from tests.core.draft.style.test_style_occurrences import vale
from tests.fixed_day import DAY, fix_day

VERY = "chitragupta.Very"
WORDY = "chitragupta.Wordy"
REMOVE = {"Name": "remove", "Params": None}


@pytest.fixture
def draft(survey_draft):
    dossier.init(survey_draft, "survey")
    return survey_draft


def replace(*words):
    return {"Name": "replace", "Params": list(words)}


def found(text, match, rule=VERY, action=REMOVE):
    findings = []
    for number, line in enumerate(text.split("\n"), 1):
        start = line.find(match)
        while start >= 0:
            findings.append(vale(match, number, start + 1, rule, action))
            start = line.find(match, start + 1)
    return group(findings, text)


def record(draft, text, match, rule=VERY, action=REMOVE, with_=None):
    findings = found(text, match, rule, action)
    edits, _ = style_fix.plan(findings, findings[0]["id"], with_)
    style_fixed.record(draft, text, edits)
    return [edit.occurrence["id"] for edit in edits]


def ids(text, match, rule=VERY):
    return [o["id"] for o in found(text, match, rule)[0]["occurrences"]]


def saved(text, match, replacement="", rule=VERY):
    return [SavedFix(ident, rule, match, replacement) for ident in ids(text, match, rule)]


class TestRecord:
    def test_a_fix_writes_the_seven_columns_with_the_sentence_before_it(self, draft, monkeypatch):
        fix_day(monkeypatch, style_fixed)
        text = "One here. We Utilize it now. Two here.\n"
        [ident] = record(draft, text, "Utilize", WORDY, replace("use"))
        assert style_fixed.read(draft) == {
            ident: {
                "id": ident,
                "rule": WORDY,
                "match": "Utilize",
                "replacement": "use",
                "sentence": "We Utilize it now.",
                "date": DAY,
                "by": "person",
            }
        }
        table = (dossier.dossier_dir(draft) / "style-fixed.md").read_text(encoding="utf-8")
        header = "| id | rule | match | replacement | sentence | date | by |"
        assert table.startswith(f"# Applied style fixes\n\n{header}\n")

    def test_the_replacement_chosen_among_several_is_the_one_recorded(self, draft):
        action = replace("pieces", "bits")
        [ident] = record(draft, "Its parts.\n", "parts", WORDY, action, with_="bits")
        assert style_fixed.read(draft)[ident]["replacement"] == "bits"

    def test_a_removal_has_an_empty_replacement(self, draft):
        [ident] = record(draft, "It is very so.\n", "very")
        assert style_fixed.read(draft)[ident]["replacement"] == ""

    def test_a_long_sentence_is_cut_at_80(self, draft):
        [ident] = record(draft, "It is very " + "long " * 30 + "\n", "very")
        assert style_fixed.read(draft)[ident]["sentence"] == ("It is very " + "long " * 14)[:80]

    def test_a_second_fix_of_the_same_id_keeps_one_row(self, draft):
        text = "It is very so.\n"
        first, second = record(draft, text, "very"), record(draft, text, "very")
        assert first == second == list(style_fixed.read(draft))

    def test_a_later_fix_keeps_the_rows_before_it(self, draft):
        [first] = record(draft, "It is very so.\n", "very")
        [second] = record(draft, "And very good.\n", "very")
        assert list(style_fixed.read(draft)) == [first, second]

    @pytest.mark.parametrize("first, second", [("person", "agent"), ("agent", "person")])
    def test_a_persons_row_is_never_an_agents_and_an_agents_gives_way(
        self, draft, monkeypatch, first, second
    ):
        text, kept = "Its parts.\n", {"person": "bits", "agent": "pieces"}
        for by in (first, second):
            monkeypatch.setattr(style_fixed._saved_rows, "made_by", lambda by=by: by)
            action = replace("pieces", "bits")
            [ident] = record(draft, text, "parts", WORDY, action, with_=kept[by])
        row = style_fixed.read(draft)[ident]
        assert (row["by"], row["replacement"]) == ("person", "bits")

    def test_it_answers_who_made_what_it_recorded(self, draft, monkeypatch):
        text = "It is very so.\n"
        findings = found(text, "very")
        edits, _ = style_fix.plan(findings, findings[0]["id"], None)
        monkeypatch.setenv("CLAUDECODE", "1")
        assert style_fixed.record(draft, text, edits) == "agent"
        monkeypatch.delenv("CLAUDECODE")
        assert style_fixed.record(draft, text, edits) == "person"
        monkeypatch.setenv("CLAUDECODE", "1")
        assert style_fixed.record(draft, text, edits) is None

    def test_a_pipe_and_a_backslash_in_a_match_survive(self, draft):
        match = r"a | \b\\"
        [ident] = record(draft, rf"So {match} it.", match, WORDY, replace(r"c\|d"))
        row = style_fixed.read(draft)[ident]
        assert (row["match"], row["replacement"]) == (match, r"c\|d")

    def test_a_row_whose_maker_cannot_be_read_is_not_the_persons(self, draft):
        [ident] = record(draft, "It is very so.\n", "very")
        path = dossier.dossier_dir(draft) / dossier.STYLE_FIXED_MD
        path.write_text(path.read_text().replace("| person |", "| me |"), encoding="utf-8")
        assert style_fixed.read(draft)[ident]["by"] == "agent"

    def test_a_draft_with_no_dossier_writes_nothing(self, survey_draft):
        record(survey_draft, "It is very so.\n", "very")
        assert not dossier.dossier_dir(survey_draft).exists()
        assert style_fixed.read(survey_draft) == {}

    def test_a_draft_outside_the_drafts_directory_writes_nothing(self, tmp_path):
        loose = tmp_path / "loose.md"
        record(loose, "It is very so.\n", "very")
        assert style_fixed.read(loose) == {}
        assert not (tmp_path / dossier.STYLE_FIXED_MD).exists()


class TestRecordSaved:
    def test_a_fix_the_saved_text_still_has_is_recorded_as_the_persons(self, draft, monkeypatch):
        fix_day(monkeypatch, style_fixed)
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc1")
        before = "One. We utilize it.\n"
        [fix] = saved(before, "utilize", "use", WORDY)
        style_fixed.record_saved(draft, before, "One. We use it.\n", [fix])
        assert style_fixed.read(draft) == {
            fix.id: {
                "id": fix.id,
                "rule": WORDY,
                "match": "utilize",
                "replacement": "use",
                "sentence": "We utilize it.",
                "date": DAY,
                "by": "person",
            }
        }

    def test_a_fix_undone_before_the_save_is_not_recorded(self, draft):
        before = "It is very so.\n"
        style_fixed.record_saved(draft, before, before + "\nMore.\n", saved(before, "very"))
        assert style_fixed.read(draft) == {}
        assert not (dossier.dossier_dir(draft) / dossier.STYLE_FIXED_MD).exists()

    @pytest.mark.parametrize(
        "after, kept",
        [("It is so.\n\nAnd very good.\n", 0), ("It is very so.\n\nAnd good.\n", 1)],
    )
    def test_of_two_fixes_of_one_word_the_one_undone_is_not_recorded(self, draft, after, kept):
        before = "It is very so.\n\nAnd very good.\n"
        fixes = saved(before, "very")
        style_fixed.record_saved(draft, before, after, fixes)
        assert list(style_fixed.read(draft)) == [fixes[kept].id]

    def test_an_undone_fix_is_not_recorded_when_the_word_went_elsewhere(self, draft):
        before = "It is very so.\n\nAnd very good.\n"
        undone = saved(before, "very")[0]
        style_fixed.record_saved(draft, before, "It is very so.\n\nAnd good.\n", [undone])
        assert style_fixed.read(draft) == {}

    def test_an_undone_fix_in_a_sentence_with_the_word_twice_is_not_recorded(self, draft):
        before = "It is very good and very bad.\n\nAnd very so.\n"
        undone = saved(before, "very")[:1]
        after = "It is very good and very bad.\n\nAnd so.\n"
        style_fixed.record_saved(draft, before, after, undone)
        assert style_fixed.read(draft) == {}

    @pytest.mark.parametrize("named", [0, 1])
    def test_a_fix_in_one_of_two_equal_sentences_is_recorded(self, draft, named):
        before = "It is very so.\n\nIt is very so.\n"
        fix = saved(before, "very")[named]
        style_fixed.record_saved(draft, before, "It is so.\n\nIt is very so.\n", [fix])
        assert list(style_fixed.read(draft)) == [fix.id]

    def test_only_as_many_equal_sentences_are_recorded_as_went(self, draft):
        before = "It is very so.\n\nIt is very so.\n\nAnd very good.\n"
        fixes = saved(before, "very")[:2]
        after = "It is so.\n\nIt is very so.\n\nAnd good.\n"
        style_fixed.record_saved(draft, before, after, fixes)
        assert len(style_fixed.read(draft)) == 1

    def test_equal_sentences_with_other_capitals_keep_their_ids(self, draft):
        before = "It is very so.\n\nIT IS very SO.\n"
        fixes = saved(before, "very")
        style_fixed.record_saved(draft, before, "It is so.\n\nIT IS SO.\n", fixes)
        rows = style_fixed.read(draft)
        assert [(ident, row["sentence"]) for ident, row in rows.items()] == [
            (fixes[0].id, "It is very so."),
            (fixes[1].id, "IT IS very SO."),
        ]

    def test_two_fixes_in_one_sentence_are_both_recorded(self, draft):
        before = "It is very good and very bad.\n"
        fixes = saved(before, "very")
        style_fixed.record_saved(draft, before, "It is good and bad.\n", fixes)
        assert list(style_fixed.read(draft)) == [fix.id for fix in fixes]

    def test_a_fix_named_twice_uses_one_of_the_words_that_went(self, draft):
        before = "It is very so.\n\nAnd very good.\n"
        first, second = saved(before, "very")
        style_fixed.record_saved(draft, before, "It is so.\n\nAnd good.\n", [first, first, second])
        assert list(style_fixed.read(draft)) == [first.id, second.id]

    def test_a_capital_is_the_same_word_when_the_fixes_are_counted(self, draft):
        before = "Very very good.\n"
        [fix] = saved(before, "Very")
        style_fixed.record_saved(draft, before, "Very good.\n", [fix])
        assert list(style_fixed.read(draft)) == [fix.id]

    def test_the_word_inside_a_longer_one_does_not_count(self, draft):
        before = "It is very so.\n"
        style_fixed.record_saved(draft, before, "Every one is so.\n", saved(before, "very"))
        assert len(style_fixed.read(draft)) == 1

    def test_an_emphasised_word_is_found(self, draft):
        before = "It is _very_ so.\n"
        [fix] = saved(before, "very", "quite")
        style_fixed.record_saved(draft, before, "It is _quite_ so.\n", [fix])
        assert list(style_fixed.read(draft)) == [fix.id]

    def test_an_id_named_with_two_replacements_uses_one_of_the_words_that_went(self, draft):
        before = "It is very so.\n\nAnd very good.\n"
        first, second = saved(before, "very")
        fixes = [first, first._replace(replacement="quite"), second]
        style_fixed.record_saved(draft, before, "It is quite so.\n\nAnd good.\n", fixes)
        rows = style_fixed.read(draft)
        assert {ident: row["replacement"] for ident, row in rows.items()} == {
            first.id: "quite",
            second.id: "",
        }

    def test_a_match_that_ends_in_punctuation_is_found(self, draft):
        before = "Tools such as grep, etc. are fast.\n"
        after = "Tools such as grep are fast.\n"
        style_fixed.record_saved(draft, before, after, saved(before, ", etc."))
        assert len(style_fixed.read(draft)) == 1

    @pytest.mark.parametrize(
        "ident",
        [
            "nope",
            occurrence_id(group_id(VERY, "very"), "another sentence.", 0),
            occurrence_id(group_id(VERY, "very"), "it is very so.", 1),
            occurrence_id(group_id(WORDY, "very"), "it is very so.", 0),
        ],
    )
    def test_an_id_that_names_no_place_in_the_text_before_records_nothing(self, draft, ident):
        fix = SavedFix(ident, VERY, "very", "")
        style_fixed.record_saved(draft, "It is very so.\n", "It is so.\n", [fix])
        assert style_fixed.read(draft) == {}

    @pytest.mark.parametrize("match", ["", " "])
    def test_a_blank_match_records_nothing(self, draft, match):
        fix = SavedFix(occurrence_id(group_id(VERY, match), "a b.", 0), VERY, match, "")
        style_fixed.record_saved(draft, "a b.\n", "ab\n", [fix])
        assert style_fixed.read(draft) == {}

    def test_crlf_and_an_emoji_before_the_match_do_not_matter(self, draft):
        before = "One.\n\n\U0001f600 First. It is\nvery so.\n"
        fixes = saved(before, "very")
        crlf = before.replace("\n", "\r\n")
        style_fixed.record_saved(draft, crlf, crlf.replace("very ", ""), fixes)
        [row] = style_fixed.read(draft).values()
        assert (row["id"], row["sentence"]) == (fixes[0].id, "It is very so.")

    def test_a_draft_with_no_dossier_records_nothing(self, survey_draft):
        before = "It is very so.\n"
        style_fixed.record_saved(survey_draft, before, "It is so.\n", saved(before, "very"))
        assert not dossier.dossier_dir(survey_draft).exists()

    def test_a_file_that_cannot_be_written_is_a_note(self, draft, monkeypatch):
        notes = []
        monkeypatch.setattr(events, "note", notes.append)
        (dossier.dossier_dir(draft) / dossier.STYLE_FIXED_MD).write_bytes(b"\xff\n")
        before = "It is very so.\n"
        style_fixed.record_saved(draft, before, "It is so.\n", saved(before, "very"))
        assert len(notes) == 1 and "not recorded" in notes[0]
