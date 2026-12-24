import json
import subprocess

import pytest

from chitragupta.cli.draft import style
from chitragupta.core import config
from chitragupta.core.draft import dossier, style_actions, style_check
from chitragupta.core.draft._preference_rules import PROTECTED
from chitragupta.core.draft._preference_store import Unreadable
from chitragupta.core.draft.preferences import build_preferences_accept, build_preferences_list
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import agenda
from chitragupta.core.review.verbatim_check import _lexical
from tests.core.draft._chosen import chose
from tests.core.draft.test_style_occurrences import python

VERY = "proselint.Very"
UNCOMPARABLES = "proselint.Uncomparables"
JUST = "chitragupta.Just"
DEFECT = "chitragupta.DefectMarkers"
HIDING = "Your preferences may be hiding it; see `python -m chitragupta.draft preferences list`."
NOT_SHOWN = "not shown: your preferences."
TEXT = (
    "Very good results came.\n\nThe method is very good, and just as fast.\n\nIt works obviously.\n"
)
RULES = (("Very", VERY), ("very", VERY), ("just", JUST), ("obviously", DEFECT))


def alerts(text, rules):
    return [
        {
            "Check": check,
            "Match": match,
            "Line": text[:at].count("\n") + 1,
            "Span": [column := at - text.rfind("\n", 0, at), column + len(match) - 1],
            "Message": f"'{match}' flagged.",
            "Severity": "warning",
            "Action": {"Name": "remove", "Params": None},
        }
        for match, check in rules
        for at in range(len(text))
        if text.startswith(match, at)
    ]


@pytest.fixture
def found_by_vale(monkeypatch):
    rules = list(RULES)

    def _run(argv, **_kwargs):
        with open(argv[-1], encoding="utf-8") as draft:
            found = json.dumps({"draft": alerts(draft.read(), rules)})
        return subprocess.CompletedProcess(argv, 0, stdout=found, stderr="")

    monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: "/usr/bin/vale")
    monkeypatch.setattr(style_check, "_run", _run)
    monkeypatch.setattr(style_check, "PYTHON_CHECKS", ())
    return rules


@pytest.fixture
def draft(survey_draft, found_by_vale):
    survey_draft.write_text(TEXT, encoding="utf-8", newline="\n")
    dossier.init(survey_draft, "survey")
    return survey_draft


def silenced(*choices):
    kept = [
        {
            "id": f"p{number}",
            "kind": "silence",
            "rule": rule,
            "date": "2026-12-23",
            "count": 7,
            "drafts": 3,
            **({} if match is None else {"match": match}),
        }
        for number, (rule, match) in enumerate(choices)
    ]
    held(*kept)


def held(*entries):
    wrote(json.dumps({"v": 1, "preferences": entries, "declined": []}))


def wrote(text):
    config.PREFERENCES_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.PREFERENCES_PATH.write_text(text, encoding="utf-8")


def checked(draft):
    return style_check.check(draft, "en-GB", propose=False)


def shown(draft):
    return sorted((f["rule"], f["match"]) for f in checked(draft)["findings"])


def occurrence(draft, match):
    [found] = [f for f in checked(draft)["findings"] if f["match"] == match]
    return found["occurrences"][0]["id"]


def prose(draft):
    items = agenda.build_agenda(draft, formats=["md"])["items"]
    return sorted(i["summary"].split(" (")[0] for i in items if i["class"] == "prose")


def text_report(draft, capsys, *flags):
    assert style.main([str(draft), "--language", "en-GB", *flags]) == 0
    return capsys.readouterr().out.splitlines()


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

    def test_it_is_listed_as_dismissed_and_not_reported(self, draft, capsys):
        ident = occurrence(draft, "very")
        style_actions.build_style_dismiss(str(draft), ident)
        silenced((VERY, "very"))
        listed = text_report(draft, capsys, "--dismissed")
        assert any(line.startswith(f"           line 3  {ident}  dismissed ") for line in listed)
        assert listed[-1].startswith("  1 dismissed.")
        live = text_report(draft, capsys)
        assert ident not in "\n".join(live)
        assert live[-2].startswith("  2 finding(s).")
        assert live[-1] == "  1 finding not shown: your preferences."

    def test_the_agenda_has_no_item_for_it(self, draft):
        style_actions.build_style_dismiss(str(draft), occurrence(draft, "very"))
        silenced((VERY, "very"))
        assert prose(draft) == [f"{DEFECT}: `obviously`", f"{JUST}: `just`"]


class TestTheReport:
    def test_it_ends_with_how_many(self, draft, capsys):
        silenced((VERY, "very"))
        lines = text_report(draft, capsys)
        assert lines[-2].startswith("  2 finding(s).")
        assert lines[-1] == "  2 findings not shown: your preferences."

    def test_one_is_singular(self, draft, capsys):
        silenced((JUST, "just"))
        assert text_report(draft, capsys)[-1] == "  1 finding not shown: your preferences."

    def test_it_follows_no_findings(self, draft, found_by_vale, capsys):
        del found_by_vale[2:]
        silenced((VERY, "very"))
        assert text_report(draft, capsys)[-2:] == [
            "  no findings.",
            "  2 findings not shown: your preferences.",
        ]

    def test_nothing_is_said_when_nothing_was_left_out(self, draft, capsys):
        assert NOT_SHOWN not in "\n".join(text_report(draft, capsys))

    def test_the_dismissed_view_does_not_say_it(self, draft, capsys):
        silenced((VERY, "very"))
        assert NOT_SHOWN not in "\n".join(text_report(draft, capsys, "--dismissed"))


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
        wrote("{")
        said = self.refusal(style_actions.build_style_restore, draft, "abc.1234")
        assert said == "abc.1234 is not dismissed."


class TestADamagedFile:
    def test_the_check_refuses_it_with_or_without_findings(self, draft, found_by_vale):
        wrote("{")
        found_by_vale.clear()
        with pytest.raises(Unreadable, match="damaged"):
            checked(draft)

    def test_draft_style_exits_two_and_says_why(self, draft, capsys):
        wrote("{")
        assert style.main([str(draft)]) == 2
        assert "preferences.json is damaged" in capsys.readouterr().err

    def test_the_agenda_lists_the_check_as_not_run_with_the_reason(self, draft):
        wrote("{")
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
        config.STYLE_EXCEPTIONS_PATH.write_text('terms = ["digital twin"]\n', encoding="utf-8")
        before = _lexical.scan(draft, None, 0).allowlist
        silenced((VERY, "very"), (VERY, None))
        assert before == _lexical.scan(draft, None, 0).allowlist
        assert ("digital", "twin") in before
