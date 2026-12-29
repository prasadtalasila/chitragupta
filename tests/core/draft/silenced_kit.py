import json
import subprocess

import pytest

from chitragupta.core.draft.style import check as style_check
from tests.conftest import write_preferences
from tests.kits.draft import with_dossier
from tests.substitutes import vale_run

VERY = "proselint.Very"
JUST = "chitragupta.Just"
DEFECT = "chitragupta.DefectMarkers"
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
    vale_run(monkeypatch, _run)
    monkeypatch.setattr(style_check, "PYTHON_CHECKS", ())
    return rules


@pytest.fixture
def draft(survey_draft, found_by_vale):
    return with_dossier(survey_draft, TEXT)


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
    write_preferences(json.dumps({"v": 1, "preferences": entries, "declined": []}))


def checked(draft):
    return style_check.check(draft, "en-GB", propose=False)


def occurrence(draft, match):
    [found] = [f for f in checked(draft)["findings"] if f["match"] == match]
    return found["occurrences"][0]["id"]
