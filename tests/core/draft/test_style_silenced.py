import json

import pytest

from chitragupta.core import config
from chitragupta.core.draft import style_actions, style_check
from chitragupta.core.draft._preference_rules import PROTECTED
from chitragupta.core.draft._preference_store import Unreadable
from chitragupta.core.draft.preferences import build_preferences_accept, build_preferences_list
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import agenda
from chitragupta.core.review.verbatim_check import _lexical
from tests.conftest import write_preferences
from tests.core.draft._chosen import chose
from tests.core.draft.silenced_kit import (  # noqa: F401
    DEFECT,
    JUST,
    RULES,
    TEXT,
    VERY,
    checked,
    draft,
    found_by_vale,
    held,
    occurrence,
    silenced,
)
from tests.core.draft.test_style_occurrences import python

UNCOMPARABLES = "proselint.Uncomparables"
HIDING = "Your preferences may be hiding it; see `python -m chitragupta.draft preferences list`."


def shown(draft):
    return sorted((f["rule"], f["match"]) for f in checked(draft)["findings"])


def prose(draft):
    items = agenda.build_agenda(draft, formats=["md"])["items"]
    return sorted(i["summary"].split(" (")[0] for i in items if i["class"] == "prose")


class TestWhatIsLeftOut:
    def test_nothing_without_a_preference(self, draft):
        assert shown(draft) == sorted((rule, match) for match, rule in RULES)
        assert checked(draft)["silenced"] == 0

    def test_a_silenced_word_goes_in_any_case(self, draft):
        silenced((VERY, "vErY"))
        assert shown(draft) == [(DEFECT, "obviously"), (JUST, "just")]
        assert checked(draft)["silenced"] == 2

    def test_the_same_word_under_another_rule_stays(self, draft):
        silenced((JUST, "very"))
        assert (VERY, "very") in shown(draft)
        assert checked(draft)["silenced"] == 0

    def test_a_silenced_rule_takes_all_its_matches(self, draft, found_by_vale):
        found_by_vale.append(("good", VERY))
        silenced((VERY, None))
        assert shown(draft) == [(DEFECT, "obviously"), (JUST, "just")]
        assert checked(draft)["silenced"] == 4

    def test_a_word_and_its_whole_rule_count_each_finding_once(self, draft):
        silenced((VERY, "very"), (VERY, None))
        assert checked(draft)["silenced"] == 2

    def test_a_match_with_two_spaces_is_the_one_its_dossier_row_holds(self, draft, found_by_vale):
        draft.write_text("It is very  good.\n", encoding="utf-8")
        found_by_vale[:] = [("very  good", VERY)]
        for name in ("one", "two"):
            chose(name, VERY, "very good", 3)
        assert shown(draft) == [(VERY, "very  good")]
        build_preferences_accept(build_preferences_list()["proposals"][0]["id"])
        assert shown(draft) == []

    def test_a_write_preference_leaves_nothing_out(self, draft):
        silenced((VERY, "very"))
        [entry] = json.loads(config.PREFERENCES_PATH.read_text("utf-8"))["preferences"]
        held({**entry, "kind": "write", "replacement": "quite"})
        assert checked(draft)["silenced"] == 0

    def test_it_does_not_bring_back_the_rule_it_beat(self, draft, found_by_vale):
        draft.write_text("It is very unique.\n", encoding="utf-8")
        found_by_vale[:] = [("very", VERY), ("very unique", UNCOMPARABLES)]
        assert shown(draft) == [(UNCOMPARABLES, "very unique")]
        silenced((UNCOMPARABLES, None))
        assert shown(draft) == []
        assert checked(draft)["silenced"] == 1

    @pytest.mark.parametrize("rule", [DEFECT, *sorted(PROTECTED)])
    @pytest.mark.parametrize("match", ["obviously", None])
    def test_a_rule_that_may_not_be_silenced_stays(self, draft, found_by_vale, rule, match):
        found_by_vale[:] = [("obviously", rule)]
        silenced((rule, match))
        assert shown(draft) == [(rule, "obviously")]
        assert checked(draft)["silenced"] == 0

    def test_without_vale_nothing_was_left_out(self, draft, monkeypatch):
        silenced((VERY, "very"))
        monkeypatch.setattr(style_check, "PYTHON_CHECKS", (lambda _draft: [python("T1", 1)],))
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: None)
        report = checked(draft)
        assert report["vale_error"]
        assert ([f["match"] for f in report["findings"]], report["silenced"]) == (["T1"], 0)


class TestDismissals:
    def test_one_of_a_silenced_finding_is_neither_lapsed_nor_counted(self, draft):
        style_actions.build_style_dismiss(str(draft), occurrence(draft, "very"))
        silenced((VERY, "very"))
        report = checked(draft)
        assert (report["lapsed"], report["silenced"]) == ([], 1)

    def test_one_whose_sentence_changed_still_lapses(self, draft):
        ident = occurrence(draft, "very")
        style_actions.build_style_dismiss(str(draft), ident)
        silenced((VERY, "very"))
        draft.write_text(TEXT.replace("method", "approach"), encoding="utf-8")
        assert [row["id"] for row in checked(draft)["lapsed"]] == [ident]

    def test_it_stays_in_its_group_without_the_live_ones(self, draft):
        draft.write_text("It is very good.\n\nThis is very bad.\n", encoding="utf-8")
        ident = checked(draft)["findings"][0]["occurrences"][1]["id"]
        style_actions.build_style_dismiss(str(draft), ident)
        silenced((VERY, "very"))
        report = checked(draft)
        [found] = report["findings"]
        assert (found["count"], found["dismissed"], found["line"]) == (0, 1, 3)
        assert [o["id"] for o in found["occurrences"]] == [ident]
        assert (report["lapsed"], report["silenced"]) == ([], 1)

    def test_the_agenda_has_no_item_for_it(self, draft):
        style_actions.build_style_dismiss(str(draft), occurrence(draft, "very"))
        silenced((VERY, "very"))
        assert prose(draft) == [f"{DEFECT}: `obviously`", f"{JUST}: `just`"]


class TestTheIdOfASilencedFinding:
    def refusal(self, act, draft, ident):
        with pytest.raises(UsageRefused) as refused:
            act(str(draft), ident)
        return str(refused.value)

    @pytest.mark.parametrize(
        "act", [style_actions.build_style_fix, style_actions.build_style_dismiss]
    )
    def test_fix_and_dismiss_say_a_preference_may_hide_it(self, draft, act):
        ident = occurrence(draft, "very")
        silenced((VERY, "very"))
        assert self.refusal(act, draft, ident) == f"No style finding has the id {ident}. {HIDING}"
        assert draft.read_text(encoding="utf-8") == TEXT

    def test_so_does_a_fix_of_the_whole_group(self, draft):
        ident = occurrence(draft, "very").split(".")[0]
        silenced((VERY, "very"))
        assert HIDING in self.refusal(style_actions.build_style_fix, draft, ident)

    def test_restore_says_so_too(self, draft):
        ident = occurrence(draft, "very")
        silenced((VERY, "very"))
        said = self.refusal(style_actions.build_style_restore, draft, ident)
        assert said == f"{ident} is not dismissed. {HIDING}"

    def test_a_dismissal_of_one_can_still_be_restored(self, draft):
        ident = occurrence(draft, "very")
        style_actions.build_style_dismiss(str(draft), ident)
        silenced((VERY, "very"))
        assert style_actions.build_style_restore(str(draft), ident)["restored"]["id"] == ident

    @pytest.mark.parametrize(
        "act, said",
        [
            (style_actions.build_style_fix, "No style finding has the id abc.1234."),
            (style_actions.build_style_dismiss, "No style finding has the id abc.1234."),
            (style_actions.build_style_restore, "abc.1234 is not dismissed."),
        ],
    )
    def test_nothing_is_added_when_nothing_was_silenced(self, draft, act, said):
        assert self.refusal(act, draft, "abc.1234") == said

    @pytest.mark.parametrize(
        "act", [style_actions.build_style_fix, style_actions.build_style_dismiss]
    )
    def test_the_id_of_a_finding_still_shown_works(self, draft, act):
        silenced((VERY, "very"))
        act(str(draft), occurrence(draft, "obviously"))
        assert "obviously" not in [
            f["match"] for f in checked(draft)["findings"] if not f["dismissed"]
        ]

    def test_a_restore_in_a_draft_that_cannot_be_checked_keeps_its_own_refusal(self, draft):
        write_preferences("{")
        said = self.refusal(style_actions.build_style_restore, draft, "abc.1234")
        assert said == "abc.1234 is not dismissed."


class TestADamagedFile:
    def test_the_check_refuses_it_with_or_without_findings(self, draft, found_by_vale):
        write_preferences("{")
        found_by_vale.clear()
        with pytest.raises(Unreadable, match="damaged"):
            checked(draft)

    def test_the_agenda_lists_the_check_as_not_run_with_the_reason(self, draft):
        write_preferences("{")
        payload = agenda.build_agenda(draft, formats=["md"])
        assert [item for item in payload["items"] if item["class"] == "prose"] == []
        [report] = config.REVIEW_DIR.rglob("*.agenda.md")
        assert "Prose (style_check): not run -- " in (said := report.read_text(encoding="utf-8"))
        assert "preferences.json is damaged" in said


class TestTheOtherReaders:
    def test_the_agenda_has_no_item_for_it(self, draft):
        assert f"{VERY}: `very`" in prose(draft)
        silenced((VERY, "very"))
        assert prose(draft) == [f"{DEFECT}: `obviously`", f"{JUST}: `just`"]

    def test_the_agenda_says_how_many_it_left_out(self, draft):
        silenced((VERY, "very"))
        payload = agenda.build_agenda(draft, formats=["md"])
        assert payload["sources"]["style"] == {"available": True, "partial": False, "silenced": 2}
        [report] = config.REVIEW_DIR.rglob("*.agenda.md")
        said = report.read_text(encoding="utf-8").splitlines()
        assert "- Prose (style_check): read, 2 findings not shown: your preferences" in said

    def test_the_verbatim_scan_allows_the_same_phrases(self, draft):
        config.STYLE_DIR.mkdir()
        config.STYLE_EXCEPTIONS_PATH.write_text('terms = ["digital twin"]\n', encoding="utf-8")
        before = _lexical.scan(draft, None, 0).allowlist
        silenced((VERY, "very"), (VERY, None))
        assert before == _lexical.scan(draft, None, 0).allowlist
        assert ("digital", "twin") in before
