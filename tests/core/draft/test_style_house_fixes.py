import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.draft import style_rules
from chitragupta.core.draft.style_language import rule_filter

HOUSE = "chitragupta"


def repair(text: str, alert: dict) -> str:
    start, end = alert["Span"][0] - 1, alert["Span"][1]
    left, right = text[:start], text[end:]
    if alert["Action"]["Name"] == "replace":
        return left + alert["Action"]["Params"][0] + right
    if left.endswith(" ") and right.startswith(" "):
        right = right[1:]
    elif left.endswith(" ") and right[:1] in {",", ".", ";", ":", ")"}:
        left = left[:-1]
    elif not left.strip():
        right = right.lstrip(" ")
    if not left.strip() or re.search(r"[.!?]\s+$", left):
        right = right[:1].upper() + right[1:]
    return left + right


def run_vale(paths: list) -> dict:
    result = subprocess.run(
        [
            "vale",
            f"--config={config.VALE_CONFIG_PATH}",
            "--output=JSON",
            "--no-exit",
            f"--filter={rule_filter(None)}",
            *map(str, paths),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout or "{}")


@pytest.fixture(scope="module")
def checked(tmp_path_factory):
    texts = sorted({t for _, b, a in CASES for t in (b, a)} | {t for _, t in EXCLUDED})
    folder = tmp_path_factory.mktemp("fixes")
    paths = {}
    for number, text in enumerate(texts):
        paths[text] = folder / f"{number}.md"
        paths[text].write_text(text + "\n", encoding="utf-8")
    found = {Path(name).name: alerts for name, alerts in run_vale(list(paths.values())).items()}
    return {text: found.get(path.name, []) for text, path in paths.items()}


def vale(checked, tmp_path, text: str, rule: str) -> list[dict]:
    if text in checked:
        alerts = checked[text]
    else:
        path = tmp_path / "t.md"
        path.write_text(text + "\n", encoding="utf-8")
        alerts = [a for found in run_vale([path]).values() for a in found]
    return [a for a in alerts if a["Check"] == f"{HOUSE}.{rule}"]


CASES = [
    ("DefectMarkers", "The bound undoubtedly holds.", "The bound holds."),
    ("DefectMarkers", "There is no question that the bound holds.", "The bound holds."),
    ("DefectMarkers", "Thus there is no question that it holds.", "Thus it holds."),
    ("EmptyAmplifiers", "The bound really holds.", "The bound holds."),
    ("EmptyAmplifiers", "It is really slow.", "It is slow."),
    ("Metadiscourse", "It is important to note that the bound holds.", "The bound holds."),
    (
        "Metadiscourse",
        "It fails. It is worth noting that the bound holds.",
        "It fails. The bound holds.",
    ),
    ("Metadiscourse", "Thus it should be noted that the bound holds.", "Thus the bound holds."),
    ("Metadiscourse", "It is interesting to note that the rate grows.", "The rate grows."),
    ("Metadiscourse", "And it should be pointed out that the rate grows.", "And the rate grows."),
    ("Metadiscourse", "The run is, I might add, slow.", "The run is slow."),
    ("EvaluativeOpener", "Interestingly, the bound holds.", "The bound holds."),
    ("EvaluativeOpener", "It fails. Notably, the bound holds.", "It fails. The bound holds."),
    ("EvaluativeOpener", "Importantly, the rate grows.", "The rate grows."),
    ("Redundancy", "We test each and every case.", "We test each case."),
    ("Redundancy", "Each and every case passed.", "Each case passed."),
    ("Redundancy", "It ran for a period of time.", "It ran for a period."),
    ("Redundancy", "The past history matters.", "The history matters."),
    ("Redundancy", "The end result is a tree.", "The result is a tree."),
    ("Redundancy", "The final outcome is a tree.", "The outcome is a tree."),
    ("Redundancy", "The nodes sit in close proximity.", "The nodes sit in proximity."),
    ("Redundancy", "The flag will revert back to off.", "The flag will revert to off."),
    ("Redundancy", "We combine together two runs.", "We combine two runs."),
    ("WordyPhrases", "We wrote it for the purpose of testing.", "We wrote it for testing."),
    ("WordyPhrases", "All passed with the exception of one.", "All passed except for one."),
    ("WordyPhrases", "With the exception of one, all passed.", "Except for one, all passed."),
    ("WordyPhrases", "Stop in the event that it fails.", "Stop if it fails."),
    ("WordyPhrases", "We tested it subsequent to training.", "We tested it after training."),
    ("LightVerbs", "The team will make a decision today.", "The team will decide today."),
    ("LightVerbs", "The team made a decision today.", "The team decided today."),
    ("LightVerbs", "They reached a conclusion quickly.", "They concluded quickly."),
    ("LightVerbs", "We gave consideration to cost.", "We considered cost."),
    ("LightVerbs", "We provide assistance to users.", "We help users."),
    ("LightVerbs", "Heat has an effect on yield.", "Heat affects yield."),
    ("LightVerbs", "Heat had an effect on yield.", "Heat affected yield."),
    ("RangeWords", "Latency fell from 45–50 ms.", "Latency fell from 45 to 50 ms."),
    ("RangeWords", "Latency was between 45-50 ms.", "Latency was between 45 and 50 ms."),
    ("RangeWords", "From 1.5-2.5 s it idles.", "From 1.5 to 2.5 s it idles."),
    (
        "EtcAfterExample",
        "Tools such as grep, sed, etc. are fast.",
        "Tools such as grep, sed are fast.",
    ),
    ("EtcAfterExample", "We use tools such as grep, sed, etc.", "We use tools such as grep, sed."),
    (
        "EtcAfterExample",
        "Tools (e.g., grep, sed, etc.) are fast.",
        "Tools (e.g., grep, sed) are fast.",
    ),
    ("AdverbHyphen", "A highly-cited paper.", "A highly cited paper."),
    ("AdverbHyphen", "A fully-connected layer.", "A fully connected layer."),
    ("DecadeApostrophe", "It began in the 1990's.", "It began in the 1990s."),
    ("DecadeApostrophe", "It began in the early 1980's.", "It began in the early 1980s."),
    ("DecadeApostrophe", "It began in the 90's.", "It began in the 90s."),
    ("ComprisedOf", "The set is comprised of two parts.", "The set comprises two parts."),
    ("ComprisedOf", "The sets are comprised of two parts.", "The sets comprise two parts."),
    ("ComprisedOf", "The set was comprised of two parts.", "The set comprised two parts."),
    ("ComprisedOf", "The sets were comprised of two parts.", "The sets comprised two parts."),
    ("InlineListColon", "The parts are: a head and a tail.", "The parts are a head and a tail."),
    (
        "InlineListColon",
        "The kit includes: a head and a tail.",
        "The kit includes a head and a tail.",
    ),
    ("InlineListColon", "It consists of: a head and a tail.", "It consists of a head and a tail."),
    ("InlineListColon", "The answer is: 42.", "The answer is 42."),
]

EXCLUDED = [
    ("Metadiscourse", "Note that x is even."),
    ("Metadiscourse", "We note that x is even."),
    ("EvaluativeOpener", "Surprisingly, the bound holds."),
    ("EvaluativeOpener", "The bound notably holds."),
    ("EmptyAmplifiers", "It is not really a cache."),
    ("EmptyAmplifiers", "It almost certainly holds."),
    ("Redundancy", "We set up the run."),
    ("Redundancy", "We separate out the runs."),
    ("AdverbHyphen", "It forks an only-child process."),
    ("AdverbHyphen", "A family-run firm."),
    ("AdverbHyphen", "An early-stage model."),
    ("AdverbHyphen", "A user-friendly-looking tool."),
    ("AdverbHyphen", "An assembly-level routine."),
    ("AdverbHyphen", "A supply-chain model."),
    ("RangeWords", "Latency was 45-50 ms."),
    ("RangeWords", "It was between 45-50 and 60-70 ms."),
    ("InlineListColon", "The parts are:\n\n- a head\n- a tail"),
    ("InlineListColon", "The question is: does it scale?"),
    ("WordyPhrases", "The remainder is zero."),
    ("DecadeApostrophe", "The 2021's results stand."),
    ("EtcAfterExample", "We ran grep, sed, etc. on it."),
    ("EtcAfterExample", "Tools such as grep (and sed, awk, etc.) are fast."),
    ("LightVerbs", "Heat has a large effect on yield."),
    ("LightVerbs", "We make a decision tree per class."),
    ("LightVerbs", "They made a decision-making error."),
    ("Redundancy", "The period of time-varying signals."),
    ("Redundancy", "The loop's end results in a crash."),
    ("WordyPhrases", "We log it in the event that triggered the alarm."),
    ("InlineListColon", "What it is: a cache."),
    ("InlineListColon", "The rule is: never mix."),
    ("EmptyAmplifiers", "A really-fast path."),
    ("EmptyAmplifiers", "It is really, really slow."),
    ("DecadeApostrophe", "The 1990 budget."),
    ("LightVerbs", "Heat has an effect on the order of 5%."),
    ("LightVerbs", "Heat had an effect on the order of 5%."),
    ("Redundancy", "Each period of time series is split."),
    ("Redundancy", "A period of time steps."),
    ("Redundancy", "The period of time windows."),
    ("WordyPhrases", "We cleaned it prior to training."),
    ("WordyPhrases", "We place a horseshoe prior to the weights."),
    ("EtcAfterExample", "Tools including grep, sed, etc., are fast."),
    ("Metadiscourse", "It is worth noting that, unlike SGD, it converges."),
]

RULES = sorted({rule for rule, _, _ in CASES})


@pytest.mark.skipif(shutil.which("vale") is None, reason="vale not installed")
class TestTheRepairs:
    @pytest.mark.parametrize(("rule", "before", "after"), CASES)
    def test_the_repair_gives_the_documented_text(self, checked, tmp_path, rule, before, after):
        (found,) = vale(checked, tmp_path, before, rule)
        assert repair(before, found) == after

    @pytest.mark.parametrize(("rule", "before", "after"), CASES)
    def test_the_repaired_text_no_longer_matches(self, checked, tmp_path, rule, before, after):
        assert vale(checked, tmp_path, before, rule)
        assert vale(checked, tmp_path, after, rule) == []

    @pytest.mark.parametrize(("rule", "before", "after"), CASES)
    def test_a_second_repair_changes_nothing(self, checked, tmp_path, rule, before, after):
        (found,) = vale(checked, tmp_path, before, rule)
        once = repair(before, found)
        twice = once
        for again in vale(checked, tmp_path, once, rule):
            twice = repair(twice, again)
        assert twice == once == after

    @pytest.mark.parametrize(("rule", "text"), EXCLUDED)
    def test_excluded_forms_do_not_match(self, checked, tmp_path, rule, text):
        assert vale(checked, tmp_path, text, rule) == []


@pytest.mark.skipif(shutil.which("vale") is None, reason="vale not installed")
class TestTheRuleFiles:
    @pytest.mark.parametrize("rule", RULES)
    def test_each_rule_names_its_section_and_its_action(self, checked, tmp_path, rule):
        before = next(b for r, b, _ in CASES if r == rule)
        (found,) = vale(checked, tmp_path, before, rule)
        assert re.search(r"WRITING-STANDARDS\.md §[24]", found["Message"])
        assert found["Action"]["Name"] in {"replace", "remove"}
        assert found["Severity"] == "warning"

    @pytest.mark.parametrize("rule", RULES)
    def test_each_rule_is_repaired_unattended(self, rule):
        found = {"rule": f"{HOUSE}.{rule}", "match": "x", "line": 1, "count": 1}
        assert style_rules.with_repair([found], "scope.md")[0]["repair"] == "edit"
