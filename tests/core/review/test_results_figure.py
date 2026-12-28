import json
import os

import pytest

from chitragupta.core import config, review
from chitragupta.core.review import figure_layout
from chitragupta.core.review.figure_layout import FigureResult
from chitragupta.core.review.results_view import build_results
from tests.conftest import FIGURE_PICTURE as PICTURE


@pytest.fixture
def draft(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    path = config.DRAFTS_DIR / "dt" / "survey.md"
    (path.parent / "figures").mkdir(parents=True)
    path.write_text("# A\n\n<!-- figure: figures/flow -->\n", encoding="utf-8")
    (path.parent / "figures" / "flow.tex").write_text(PICTURE, encoding="utf-8")
    return path


def filed(draft, monkeypatch, **fields):
    monkeypatch.setattr(figure_layout, "_require", lambda _: None)
    monkeypatch.setattr(figure_layout, "_require_tikz", lambda: None)
    monkeypatch.setattr(
        figure_layout, "check_figure", lambda path, skipped: FigureResult(path=path, **fields)
    )
    figure_layout.build_figure(draft, formats=["md"], write=True)


def figure(draft, aid="figure"):
    return next(e for e in build_results(draft, aid=aid)["checks"] if e["aid"] == "figure")


def aids(draft):
    return [check["aid"] for check in build_results(draft)["checks"]]


BOXES = {"a": (0.0, 0.0, 9.0, 9.0), "b": (3.0, 3.0, 12.0, 12.0)}


def test_it_is_a_check_of_a_draft_that_names_a_figure_alone(draft):
    assert "figure" in aids(draft)
    draft.write_text("# A\n", encoding="utf-8")
    assert "figure" not in aids(draft)


def test_it_stays_while_its_report_is_on_file(draft, monkeypatch):
    filed(draft, monkeypatch)
    draft.write_text("# A\n", encoding="utf-8")
    assert "figure" in aids(draft)
    assert build_results(draft)["others"] == []


def test_each_finding_names_its_figure_and_says_what_is_wrong(draft, monkeypatch):
    filed(draft, monkeypatch, declared=["a", "b"], boxes=BOXES, overlong=[("a", 19)])
    found = figure(draft)
    assert found["said"] == "1 figure checked: 2 findings."
    path = "content/drafts/dt/figures/flow.tex"
    assert [(e["text"], e["note"]) for e in found["findings"]] == [
        (path, "node `a` has 19 words (over 15)"),
        (path, "nodes `a` and `b` overlap"),
    ]
    assert figure(draft, None)["findings"] == []


@pytest.mark.parametrize(
    ("fields", "said"),
    [
        (
            {"declared": ["a"], "boxes": {"a": BOXES["a"]}},
            "1 figure checked: no finding. That is not a verdict on the figures.",
        ),
        (
            {"skipped": "no lualatex"},
            "1 figure checked: no finding. Its layout was not measured. That is not a verdict on "
            "the figures.",
        ),
        ({"failed": "! boom"}, "1 figure checked: 1 finding. Its layout was not measured."),
    ],
)
def test_the_sentence_says_what_was_not_looked_at(draft, monkeypatch, fields, said):
    filed(draft, monkeypatch, **fields)
    assert figure(draft)["said"] == said


def test_a_draft_whose_figures_are_gone_had_none_to_check(draft, monkeypatch):
    (draft.parent / "figures" / "flow.tex").unlink()
    filed(draft, monkeypatch)
    assert figure(draft)["said"] == "No figure to check."


def test_a_figure_changed_since_makes_the_report_old(draft, monkeypatch):
    filed(draft, monkeypatch)
    assert not figure(draft)["stale"]
    then = review.report_path(draft, "figure", "md").stat().st_mtime + 5
    os.utime(draft.parent / "figures" / "flow.tex", (then, then))
    assert figure(draft)["stale"]


def test_a_report_of_an_older_version_is_not_read(draft, monkeypatch):
    filed(draft, monkeypatch)
    path = review.report_path(draft, "figure", "json")
    report = json.loads(path.read_text(encoding="utf-8"))
    del report["figures"]
    path.write_text(json.dumps(report), encoding="utf-8")
    assert figure(draft)["said"] == "Filed by an older version. Run it again."
