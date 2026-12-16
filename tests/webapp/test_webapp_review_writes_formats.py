from pathlib import Path

import pytest

from chitragupta.core import review
from chitragupta.webapp._routes import review_writes
from chitragupta.webapp._routes.review_writes import Filed

SUPPORT = "/api/review/support/write"
SURVEY = "content/drafts/dt-overview/survey.md"


def _formats(**fields):
    route = next(route for route in review_writes.ROUTES if route.path == SUPPORT)
    return route.arguments(Filed(draft=SURVEY, **fields))["formats"]


def test_the_support_route_files_what_every_aid_files_unless_told(project):
    assert _formats() == list(review.FORMATS)
    assert _formats(formats=("md", "tex")) == ["md", "tex"]


@pytest.mark.parametrize("renders", [(), ("pdf",)])
def test_filed_formats_names_md_and_each_render_beside_it(project, renders):
    for fmt in renders:
        review.report_path(Path(SURVEY), "support", fmt).write_text("x", encoding="utf-8")
    assert review.filed_formats(Path(SURVEY), "support") == ["md", *renders]
