import inspect

from chitragupta.core import page
from chitragupta.cli.draft import render as _cli
from chitragupta.core.draft.render_output import render


def test_the_render_defaults_are_the_article_page():
    defaults = inspect.signature(render).parameters
    parsed = _cli._build_parser().parse_args(["draft.md"])
    for field in ("documentclass", "fontsize", "papersize", "margin"):
        assert defaults[field].default == getattr(page.ARTICLE, field)
        assert getattr(parsed, field) == getattr(page.ARTICLE, field)
