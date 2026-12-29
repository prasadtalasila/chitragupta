import re
import shutil
from pathlib import Path

import pytest

from chitragupta.core.draft import style_rules
from tests.kits.draft import vale_json

HOUSE = "chitragupta"

SECTIONS = {
    "Amplifiers": 4,
    "Qualifiers": 4,
    "AttributedMetadiscourse": 4,
    "GenericOpening": 4,
    "OpinionMarkers": 4,
    "EffectSize": 7,
    "DashOveruse": 4,
    "BlockListColon": 4,
    "VagueGap": 7,
    "LightVerbsGeneric": 4,
    "LongWord": 4,
    "Agentless": 4,
    "TrailingHedge": 4,
    "DoubleNegative": 4,
    "ObservedAtEnd": 4,
    "ChainedWhich": 4,
    "SentenceNumeral": 4,
    "PositionalRef": 4,
    "Exclamation": 4,
    "EmptyAmplifiers": 4,
    "InlineListColon": 4,
}

REPORTS = [
    ("Amplifiers", "Accuracy rose substantially."),
    ("Amplifiers", "The model is highly accurate."),
    ("Amplifiers", "Latency fell dramatically."),
    ("Qualifiers", "It is somewhat faster."),
    ("Qualifiers", "It is kind of slow."),
    ("Qualifiers", "It sort of works."),
    ("Qualifiers", "Surprisingly, the bound holds."),
    ("Qualifiers", "It is, in a sense, a cache."),
    ("AttributedMetadiscourse", "It has been shown that the bound holds."),
    ("AttributedMetadiscourse", "It fails. It has been argued that the bound holds."),
    ("AttributedMetadiscourse", "There is evidence that the bound holds."),
    ("GenericOpening", "In recent years, twins have spread."),
    ("GenericOpening", "The topic has received considerable attention."),
    ("GenericOpening", "Twins have become increasingly common."),
    ("GenericOpening", "This chapter discusses twins."),
    ("GenericOpening", "Nowadays twins are common."),
    ("OpinionMarkers", "In my opinion, the bound holds."),
    ("OpinionMarkers", "It fails. I think that the bound holds."),
    ("EffectSize", "The effect was significant (p < 0.01)."),
    ("EffectSize", "There was no significant difference."),
    ("DashOveruse", "The run—slow as ever—failed—again—today."),
    ("DashOveruse", "The run---slow as ever---failed---again."),
    ("BlockListColon", "The parts are:\n\n- a head\n- a tail"),
    ("BlockListColon", "The kit includes:\n\n- a head\n- a tail"),
    ("VagueGap", "Little is known about drift."),
    ("VagueGap", "Drift remains poorly understood."),
    ("VagueGap", "Drift has not been well studied."),
    ("VagueGap", "Few studies have measured drift."),
    ("LightVerbsGeneric", "We conducted an analysis of the logs."),
    ("LightVerbsGeneric", "They carried out an investigation into the crash."),
    ("LightVerbsGeneric", "The tool is capable of parsing PDFs."),
    ("LongWord", "We facilitate the merge."),
    ("LongWord", "We ran numerous tests."),
    ("LongWord", "The utilization was low."),
    ("Agentless", "A decision was made to stop."),
    ("Agentless", "It was decided to stop."),
    ("Agentless", "Mistakes were made."),
    ("TrailingHedge", "The bound holds, however."),
    ("TrailingHedge", "It holds, it would seem."),
    ("TrailingHedge", "It holds, at least."),
    ("DoubleNegative", "The result is not unlike the last."),
    ("DoubleNegative", "The cost is not insignificant."),
    ("DoubleNegative", "It is not without cost."),
    ("DoubleNegative", "It does not fail to converge."),
    ("DoubleNegative", "The kiln note is not informal."),
    ("ObservedAtEnd", "A sharp peak at 5 K was observed."),
    ("ObservedAtEnd", "Two faults were detected."),
    ("ChainedWhich", "The cache, which grows, holds a map, which leaks."),
    ("ChainedWhich", "The kiln, which heats and cools, holds a tray, which cracks."),
    ("SentenceNumeral", "It ran. 2024 saw the release."),
    ("SentenceNumeral", "5 ms passed."),
    ("PositionalRef", "The table below lists the runs."),
    ("PositionalRef", "The setup is shown above."),
    ("PositionalRef", "For the setup, see above."),
    ("Exclamation", "The run works!"),
    ("EmptyAmplifiers", "The bound really holds."),
    ("EmptyAmplifiers", "It is really slow."),
    ("InlineListColon", "The parts are: a head and a tail."),
    ("InlineListColon", "The kit includes: a head and a tail."),
    ("InlineListColon", "It consists of: a head and a tail."),
    ("InlineListColon", "The answer is: 42."),
    ("SentenceNumeral", "It ran.\n1970 was the epoch."),
]

LEAVES = [
    ("Amplifiers", "The proteins are highly conserved."),
    ("Amplifiers", "The loop is highly parallel."),
    ("Qualifiers", "We use the cache rather than the disk."),
    ("Qualifiers", "What kind of cache is it?"),
    ("Qualifiers", "It is a kind of cache."),
    ("Qualifiers", "This sort of cache leaks."),
    ("AttributedMetadiscourse", "We know it has been shown that x holds."),
    ("AttributedMetadiscourse", "There is evidence that it holds [@smith_simply_2020]."),
    ("GenericOpening", "This section proves the bound."),
    ("GenericOpening", "Recent work measured drift."),
    ("OpinionMarkers", "They said I think that is fine."),
    ("OpinionMarkers", "We believe the bound holds."),
    ("EffectSize", "The effect was significant (d = 0.8, p < 0.01)."),
    ("DashOveruse", "The run—slow as ever—failed."),
    ("BlockListColon", "The parts are: a head and a tail."),
    ("BlockListColon", "What it is:\n\n- a cache"),
    ("VagueGap", "A few studies have measured drift."),
    ("LightVerbsGeneric", "We conducted the run twice."),
    ("LongWord", "We set `facilitate` to true."),
    ("Agentless", "The team made a decision."),
    ("TrailingHedge", "However, the bound holds."),
    ("TrailingHedge", "It holds at least twice."),
    ("DoubleNegative", "The flag is `not unset`."),
    ("DoubleNegative", "It is not in the cache."),
    ("DoubleNegative", "It is not included."),
    ("DoubleNegative", "The rule is not universal."),
    ("DoubleNegative", "The state is not internal."),
    ("ObservedAtEnd", "The peak was observed at 5 K."),
    ("ChainedWhich", "The cache, which grows, holds a map."),
    ("SentenceNumeral", "## 3 Results\n\nThe run took 5 ms."),
    ("SentenceNumeral", "| ms | n |\n|---|---|\n| 5 | 6 |"),
    ("SentenceNumeral", "In 2024 the run passed."),
    ("PositionalRef", "Table 2 lists the runs."),
    ("PositionalRef", "The figure shows the runs."),
    ("Exclamation", "We compute `x != y` here."),
    ("Exclamation", "![A plot](plot.png)"),
    ("Exclamation", "The count $n!$ grows."),
    ("EmptyAmplifiers", "It is not really a cache."),
    ("EmptyAmplifiers", "It almost certainly holds."),
    ("EmptyAmplifiers", "A really-fast path."),
    ("EmptyAmplifiers", "It is really, really slow."),
    ("InlineListColon", "The parts are:\n\n- a head\n- a tail"),
    ("InlineListColon", "The question is: does it scale?"),
    ("InlineListColon", "What it is: a cache."),
    ("InlineListColon", "The rule is: never mix."),
    ("SentenceNumeral", "As Fig. 4 shows, the kiln cools."),
    ("SentenceNumeral", "The kiln log is vol. 37 of the set."),
    ("SentenceNumeral", "The kiln from Chapter\n2 holds a tray."),
    ("SentenceNumeral", "- 2 weak runs\n- 3 strong runs"),
    ("SentenceNumeral", "**3. Kilns.** A potter fired one."),
    ("EffectSize", "The glaze loss in the kiln is significant."),
    ("LongWord", "It ships kiln-assistance tools."),
    ("LongWord", "Bandwidth utilization of the kiln stayed flat."),
    ("DoubleNegative", "The kiln log is not understandable."),
    ("DoubleNegative", "The kiln map is not invertible."),
    ("DoubleNegative", "The kilns are not individual."),
    ("DoubleNegative", "Potters need not invent glazes."),
    ("ChainedWhich", "It has kilns, which heat, and racks, which cool."),
    ("ObservedAtEnd", "The kiln stopped where the crack was found."),
    ("ObservedAtEnd", "The kiln stopped when two cracks were detected."),
]


@pytest.fixture(scope="module")
def checked(tmp_path_factory):
    texts = sorted({t for _, t in REPORTS} | {t for _, t in LEAVES})
    folder = tmp_path_factory.mktemp("review")
    paths = {}
    for number, text in enumerate(texts):
        paths[text] = folder / f"{number}.md"
        paths[text].write_text(text + "\n", encoding="utf-8")
    found = {Path(name).name: alerts for name, alerts in vale_json(list(paths.values())).items()}
    return {text: found.get(path.name, []) for text, path in paths.items()}


def hits(checked, text: str, rule: str) -> list[dict]:
    return [a for a in checked[text] if a["Check"] == f"{HOUSE}.{rule}"]


def test_every_rule_has_a_report_and_a_leave_case():
    assert {r for r, _ in REPORTS} == set(SECTIONS)
    assert {r for r, _ in LEAVES} == set(SECTIONS)


@pytest.mark.skipif(shutil.which("vale") is None, reason="vale not installed")
class TestTheRules:
    @pytest.mark.parametrize(("rule", "text"), REPORTS)
    def test_rule_reports(self, checked, rule, text):
        assert hits(checked, text, rule)

    @pytest.mark.parametrize(("rule", "text"), LEAVES)
    def test_rule_leaves(self, checked, rule, text):
        assert hits(checked, text, rule) == []

    @pytest.mark.parametrize(("rule", "text"), REPORTS)
    def test_each_rule_is_a_suggestion_naming_its_section(self, checked, rule, text):
        for found in hits(checked, text, rule):
            assert found["Severity"] == "suggestion"
            assert re.search(rf"WRITING-STANDARDS\.md §{SECTIONS[rule]}\b", found["Message"])
            assert found["Action"]["Name"] == ""


@pytest.mark.parametrize("rule", sorted(SECTIONS))
def test_every_new_review_rule_is_always_review(rule):
    name = f"{HOUSE}.{rule}"
    assert name in style_rules._ALWAYS_REVIEW
    found = [{"rule": name, "match": "x", "line": 1, "count": 1}]
    assert style_rules.with_repair(found, "scope.md")[0]["repair"] == "review"
