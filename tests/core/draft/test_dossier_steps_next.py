from typing import get_args

import pytest

from chitragupta.core.draft.dossier._status_entries import NextRule
from chitragupta.core.draft.dossier._steps_next import NextFacts, next_entry

DONE = ("done", "e")
PENDING = ("pending", "why not")


def gate(*keys):
    return {
        "path": "a.md",
        "ok": not keys,
        "citations": 4,
        "unknown": [{"line": at, "citekey": key, "status": None} for at, key in enumerate(keys, 1)],
        "outside": None,
        "said": "the gate's own words",
    }


def agenda(count, older=False):
    return {
        "path": "a.agenda.json",
        "filed_at": "2026-12-01T10:00:00",
        "older_than_draft": older,
        "items": [{"id": str(each)} for each in range(count)],
    }


READY = NextFacts(
    stage="draft",
    reader=DONE,
    drafted=DONE,
    rendered=DONE,
    gate=gate(),
    gate_problem=None,
    agenda=agenda(0),
    drifted=False,
)


@pytest.mark.parametrize(
    ("changes", "rule", "said"),
    [
        ({"reader": PENDING}, "scope", "describe what this draft is about."),
        ({"stage": "skeleton-planned"}, "skeleton-planned", "the skeleton is not written."),
        ({"stage": "skeleton"}, "skeleton", "read the skeleton before it is expanded."),
        ({"stage": "expanding"}, "expanding", "the draft is not written."),
        ({"drafted": PENDING}, "unwritten", "the draft is not written."),
        ({"gate": gate("a", "b", "a")}, "gate", "2 citations are not in your library."),
        ({"gate": gate("a")}, "gate", "1 citation is not in your library."),
        (
            {"gate": None, "gate_problem": "No ledger"},
            "unchecked",
            "the citations cannot be checked; sync your library.",
        ),
        ({"agenda": None}, "unreviewed", "the draft has not been reviewed."),
        ({"agenda": agenda(3, older=True)}, "review-stale", "the draft changed since its review."),
        ({"agenda": agenda(3)}, "findings", "3 findings to look at."),
        ({"agenda": agenda(1)}, "findings", "1 finding to look at."),
        ({"rendered": PENDING}, "render", "ready to render."),
        (
            {"drifted": True},
            "library-changed",
            "nothing is waiting; the library has changed since this draft was started.",
        ),
        ({"stage": None}, "done", "nothing is waiting."),
        ({}, "done", "nothing is waiting."),
    ],
)
def test_the_rule_and_its_sentence(changes, rule, said):
    found = next_entry(READY._replace(**changes))
    assert (found["rule"], found["said"]) == (rule, said)


@pytest.mark.parametrize(
    ("changes", "evidence"),
    [
        ({"reader": PENDING}, "why not"),
        ({"drafted": PENDING}, "why not"),
        ({"rendered": PENDING}, "why not"),
        ({"gate": gate("a")}, "the gate's own words"),
        ({"gate": None, "gate_problem": "No ledger"}, "No ledger"),
        ({"agenda": agenda(1)}, "Filed 2026-12-01T10:00:00."),
        ({"agenda": agenda(1, older=True)}, "Filed 2026-12-01T10:00:00."),
        ({}, ""),
    ],
)
def test_the_fact_a_rule_rests_on(changes, evidence):
    assert next_entry(READY._replace(**changes))["evidence"] == evidence


def test_the_first_match_wins():
    bad = READY._replace(
        reader=PENDING,
        drafted=PENDING,
        gate=gate("a"),
        agenda=None,
        rendered=PENDING,
        drifted=True,
    )
    order = []
    for name in ("reader", "drafted", "gate", "agenda", "rendered", "drifted"):
        order.append(next_entry(bad)["rule"])
        bad = bad._replace(**{name: getattr(READY, name)})
    assert order == ["scope", "unwritten", "gate", "unreviewed", "render", "library-changed"]


def test_no_rule_names_stamp():
    assert not [rule for rule in get_args(NextRule) if "stamp" in rule]
