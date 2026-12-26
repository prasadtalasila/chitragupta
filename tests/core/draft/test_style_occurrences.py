import shutil

import pytest

from chitragupta.core.draft import style_check
from chitragupta.core.draft.style_occurrences import (
    group,
    group_id,
    occurrence_id,
    sentence_at,
)


def vale(match, line, start, check="chitragupta.DefectMarkers", action=None):
    return {
        "Check": check,
        "Match": match,
        "Line": line,
        "Span": [start, start + len(match) - 1],
        "Message": f"'{match}' flagged.",
        "Severity": "warning",
        "Action": action or {"Name": "", "Params": None},
    }


def python(match, line, rule="chitragupta.TableNoCaption"):
    return {
        "rule": rule,
        "match": match,
        "line": line,
        "message": "no caption",
        "severity": "warning",
        "count": 1,
        "repair": "edit",
    }


def ids(findings):
    return [o["id"] for f in findings for o in f["occurrences"]]


TEXT = "First sentence here. This is obviously true.\n\nSecond paragraph.\n"


class TestIds:
    def test_a_group_id_is_seven_hex_and_depends_on_rule_and_match(self):
        one = group_id("chitragupta.DefectMarkers", "simply")
        assert len(one) == 7
        assert int(one, 16) >= 0
        assert one != group_id("chitragupta.DefectMarkers", "clearly")
        assert one != group_id("chitragupta.Just", "simply")

    def test_an_occurrence_id_is_the_group_id_and_four_hex(self):
        found = occurrence_id("abcdef0", "this is obviously true.", 0)
        head, tail = found.split(".")
        assert head == "abcdef0"
        assert len(tail) == 4
        assert found != occurrence_id("abcdef0", "this is obviously true.", 1)

    def test_ids_are_stable_when_a_line_is_inserted_above(self):
        before = group([vale("obviously", 1, 30)], TEXT)
        after = group([vale("obviously", 3, 30)], "New line.\n\n" + TEXT)
        assert ids(before) == ids(after)
        assert after[0]["occurrences"][0]["line"] == 3

    def test_ids_differ_when_the_sentence_changes(self):
        edited = TEXT.replace("is obviously true", "is obviously false")
        assert ids(group([vale("obviously", 1, 30)], TEXT)) != ids(
            group([vale("obviously", 1, 30)], edited)
        )

    def test_an_edit_to_another_sentence_keeps_the_id(self):
        edited = TEXT.replace("First sentence here.", "An entirely new opener.")
        start = edited.index("obviously") + 1
        assert ids(group([vale("obviously", 1, 30)], TEXT)) == ids(
            group([vale("obviously", 1, start)], edited)
        )

    def test_the_ids_dismissals_are_kept_by_do_not_depend_on_the_sentences_capitals(self):
        text = "It is Obviously so. IT IS Obviously SO.\n\nStraße is Obviously Long.\n"
        places = [vale("Obviously", 1, 7), vale("Obviously", 1, 27), vale("Obviously", 3, 11)]
        assert ids(group(places, text)) == ["cd45ec9.f9ae", "cd45ec9.7dcc", "cd45ec9.b2bb"]

    def test_two_matches_in_one_sentence_get_distinct_ids(self):
        text = "It is simply wrong and simply bad.\n"
        found = group([vale("simply", 1, 7), vale("simply", 1, 24)], text)
        assert len(found) == 1
        assert len(set(ids(found))) == 2


class TestSentence:
    def test_the_sentence_runs_between_sentence_ends(self):
        assert sentence_at(TEXT, 1, 30) == "This is obviously true."

    def test_whitespace_collapses_and_the_case_stays(self):
        text = "Intro.  The   Claim\nis  OBVIOUSLY made.\n"
        assert sentence_at(text, 2, 5) == "The Claim is OBVIOUSLY made."

    def test_a_blank_line_ends_a_sentence(self):
        text = "A heading\n\nobviously this\nruns on\n\nNext.\n"
        assert sentence_at(text, 3, 1) == "obviously this runs on"

    def test_no_column_is_the_whole_line(self):
        assert sentence_at(TEXT, 1, None) == "First sentence here. This is obviously true."

    def test_line_zero_is_empty(self):
        assert sentence_at(TEXT, 0, None) == ""
        assert sentence_at(TEXT, 0, 4) == ""


class TestFix:
    def test_a_replace_action_becomes_a_replace_fix(self):
        action = {"Name": "replace", "Params": ["use"]}
        found = group(
            [vale("utilize", 1, 9, "Microsoft.Wordiness", action)], "We will utilize it.\n"
        )
        edit = {
            "label": "Replace with “use”",
            "line": 1,
            "column": 9,
            "end_column": 15,
            "text": "use",
        }
        assert found[0]["occurrences"][0]["fix"] == {
            "kind": "replace",
            "replacements": ["use"],
            "edits": [edit],
        }

    def test_a_remove_action_becomes_a_remove_fix_eating_a_space(self):
        found = group([vale("obviously", 1, 30, action={"Name": "remove", "Params": None})], TEXT)
        edit = {
            "label": "Delete “obviously”",
            "line": 1,
            "column": 30,
            "end_column": 39,
            "text": "",
        }
        assert found[0]["occurrences"][0]["fix"] == {"kind": "remove", "edits": [edit]}

    def test_an_edit_touching_a_citation_withholds_the_fix(self):
        text = "Plainly true [@sample_dt_overview_2024]. Plainly [@sample_dt_sync_2023] too.\n"
        remove = {"Name": "remove", "Params": None}
        cite = "[@sample_dt_overview_2024]"
        found = group(
            [vale(cite, 1, 14, action=remove), vale("Plainly", 1, 42, action=remove)], text
        )
        assert {f["match"]: "fix" in f["occurrences"][0] for f in found} == {
            cite: False,
            "Plainly": True,
        }

    def test_a_span_that_does_not_read_as_its_match_withholds_the_fix(self):
        remove = {"Name": "remove", "Params": None}
        assert (
            "fix" not in group([vale("obviously", 1, 3, action=remove)], TEXT)[0]["occurrences"][0]
        )
        assert (
            "fix" not in group([vale("obviously", 9, 3, action=remove)], TEXT)[0]["occurrences"][0]
        )

    @pytest.mark.parametrize("name", ["edit", "suggest", ""])
    def test_other_actions_give_no_fix(self, name):
        action = {"Name": name, "Params": ["x"]}
        found = group([vale("obviously", 1, 30, action=action)], TEXT)
        assert "fix" not in found[0]["occurrences"][0]

    def test_a_replace_with_nothing_to_put_in_gives_no_fix(self):
        action = {"Name": "replace", "Params": None}
        found = group([vale("obviously", 1, 30, action=action)], TEXT)
        assert "fix" not in found[0]["occurrences"][0]

    def test_a_finding_without_an_action_gives_no_fix(self):
        bare = {k: v for k, v in vale("obviously", 1, 30).items() if k != "Action"}
        assert "fix" not in group([bare], TEXT)[0]["occurrences"][0]


class TestGroup:
    def test_vale_columns_pass_through_unchanged_after_non_ascii(self):
        text = "café — the obviously true claim.\n"
        found = group([vale("obviously", 1, 12)], text)
        occurrence = found[0]["occurrences"][0]
        assert (occurrence["column"], occurrence["end_column"]) == (12, 20)
        assert sentence_at(text, 1, 12) == "café — the obviously true claim."

    def test_python_findings_with_one_rule_and_match_merge(self):
        text = "\n".join(f"line {n}" for n in range(1, 12)) + "\n"
        found = group([python("Table 1", 9), python("Table 1", 3)], text)
        assert len(found) == 1
        assert found[0]["count"] == 2
        assert found[0]["line"] == 3
        assert found[0]["repair"] == "edit"
        assert [o["line"] for o in found[0]["occurrences"]] == [3, 9]
        assert all("column" not in o and "fix" not in o for o in found[0]["occurrences"])

    def test_a_python_finding_on_line_zero_hashes_the_empty_sentence(self):
        found = group([python("DT", 0, "chitragupta.AcronymDrift")], TEXT)
        gid = group_id("chitragupta.AcronymDrift", "DT")
        assert found[0]["id"] == gid
        assert ids(found) == [occurrence_id(gid, "", 0)]

    def test_count_is_the_number_of_occurrences_and_none_are_dismissed(self):
        text = "simply a. simply b. simply c.\n"
        found = group([vale("simply", 1, n) for n in (1, 11, 21)], text)
        assert found[0]["count"] == 3
        assert found[0]["dismissed"] == 0

    def test_the_most_repeated_group_sorts_first_then_by_line(self):
        text = "a\nb\nc\nd\ne\n"
        found = group([vale("x", 1, 1), vale("y", 2, 1), vale("y", 4, 1), vale("z", 3, 1)], text)
        assert [f["match"] for f in found] == ["y", "x", "z"]

    def test_a_finding_missing_every_optional_key_does_not_crash(self):
        found = group([{}], TEXT)
        assert found[0]["count"] == 1
        assert found[0]["line"] == 0


@pytest.mark.skipif(shutil.which("vale") is None, reason="vale not installed")
class TestAgainstRealVale:
    def test_real_vale_spans_and_actions_reach_the_occurrences(self, tmp_path):
        draft = tmp_path / "loose.md"
        text = "café — the obviously true claim. We utilize it.\n"
        draft.write_text(text, encoding="utf-8")
        found = {f["rule"]: f for f in style_check.check(draft, override="en-GB")["findings"]}
        marker = found["chitragupta.DefectMarkers"]["occurrences"][0]
        assert marker["column"] == text.index("obviously") + 1
        assert marker["fix"]["kind"] == "remove"
        assert marker["fix"]["edits"][0]["column"] == marker["column"]
        wordy = found["Microsoft.Wordiness"]["occurrences"][0]
        assert wordy["fix"]["replacements"] == ["use"]
        assert wordy["fix"]["edits"][0]["text"] == "use"


def _span_words(text, span):
    lines = text.split("\n")[span["from_line"] - 1 : span["to_line"]]
    lines[-1] = lines[-1][: span["to_col"]]
    lines[0] = lines[0][span["from_col"] :]
    return "\n".join(lines)


class TestSentenceSpan:
    def test_a_sentence_over_two_lines_is_spanned_without_the_space_round_it(self):
        text = "Before it. \U0001f600 One\nobviously wrapped. After.\n"
        (found,) = group([vale("obviously", 2, 1)], text)
        (occurrence,) = found["occurrences"]
        assert occurrence["sentence"] == {
            "from_line": 1,
            "from_col": 11,
            "to_line": 2,
            "to_col": 18,
        }
        words = _span_words(text, occurrence["sentence"])
        assert words == "\U0001f600 One\nobviously wrapped."
        assert " ".join(words.split()) == sentence_at(text, 2, 1)

    def test_the_last_sentence_ends_with_its_paragraph(self):
        (found,) = group([vale("obviously", 1, 30)], TEXT)
        words = _span_words(TEXT, found["occurrences"][0]["sentence"])
        assert words == "This is obviously true."

    def test_a_finding_with_no_column_spans_its_line(self):
        text = "A.\n  | a | b |  \n"
        (found,) = group([python("table", 2)], text)
        assert _span_words(text, found["occurrences"][0]["sentence"]) == "| a | b |"

    def test_a_finding_about_the_whole_draft_or_an_empty_line_has_none(self):
        findings = group([python("draft", 0), python("line", 2)], "A.\n\nB.\n")
        assert all("sentence" not in f["occurrences"][0] for f in findings)
