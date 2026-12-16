from pathlib import Path

import pytest

from chitragupta.core import review
from chitragupta.core.review import claim_support, entailment
from chitragupta.webapp._routes import review_writes
from chitragupta.webapp._routes.review_writes import Filed

SUPPORT = "/api/review/support/write"
SURVEY = "content/drafts/dt-overview/survey.md"


class Entailer:
    def score(self, pairs):
        return [0.5 for _ in pairs]


def _arguments(**fields):
    route = next(route for route in review_writes.ROUTES if route.path == SUPPORT)
    return route.arguments(Filed(draft=SURVEY, **fields))


def test_a_support_run_with_no_formats_files_again_only_the_renders_already_filed(
    project, monkeypatch
):
    assert _arguments()["formats"] is None
    assert _arguments(formats=("pdf",))["formats"] == ["pdf"]
    monkeypatch.setattr(entailment, "open_entailer", lambda: (Entailer(), None))
    tex = review.report_path(Path(SURVEY), "support", "tex")
    tex.write_text("old", encoding="utf-8")
    asked = []

    def filed(draft, aid, body, formats):
        asked.append(list(formats))
        return {}

    monkeypatch.setattr(review, "write", filed)
    claim_support.build_support(**{**_arguments(), "draft": Path(SURVEY)})
    assert asked == [["md", "tex"]]


@pytest.mark.parametrize("renders", [(), ("pdf",)])
def test_filed_formats_names_md_and_each_render_beside_it(project, renders):
    for fmt in renders:
        review.report_path(Path(SURVEY), "support", fmt).write_text("x", encoding="utf-8")
    assert review.filed_formats(Path(SURVEY), "support") == ["md", *renders]
