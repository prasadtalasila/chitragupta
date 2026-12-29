"""The project's read views. `figure sync` runs only as `--check`, which writes nothing."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from chitragupta.core import config
from chitragupta.core.corpus.seed_topics import build_topics
from chitragupta.core.doctor import build_doctor
from chitragupta.core.figure._commands import build_figure_check, build_figure_sync
from chitragupta.core.figure._layout import layout_names
from chitragupta.core.figure._list import build_figure_list
from chitragupta.core.page import PAGES
from chitragupta.core.profile.cards import build_card_check, build_card_list, build_card_show
from chitragupta.webapp._paths import confined
from chitragupta.webapp._routes._reads import Draft, Many, Query, ReadRoute, Text, draft, given
from chitragupta.webapp._routes.profile_cards import CardName

MAX_WIDTH = 10_000.0

Page = Literal[tuple(PAGES)]  # type: ignore[valid-type]
Layout = Literal[tuple(layout_names())]  # type: ignore[valid-type]


class Topics(Query):
    topic: Text | None = None


class Card(Query):
    name: CardName


class Figures(Query):
    paths: Many = ()


class Figure(Query):
    figure: Text
    page: Page | None = None
    width: Annotated[float, Field(gt=0, le=MAX_WIDTH)] | None = None
    layout: Layout | None = None


ROUTES = (
    ReadRoute("/api/profile/card/list", Query, build_card_list, lambda _: {}),
    ReadRoute("/api/profile/card/show", Card, build_card_show, lambda q: {"name": q.name}),
    ReadRoute("/api/profile/card/check", Card, build_card_check, lambda q: {"name": q.name}),
    ReadRoute("/api/corpus/topics", Topics, build_topics, lambda q: {"topic": q.topic}),
    # The CLI passes its working directory, which is the root only when run there.
    ReadRoute("/api/doctor", Query, build_doctor, lambda _: {"root": config.PROJECT_ROOT}),
    ReadRoute("/api/figure/list", Draft, build_figure_list, lambda q: {"draft": Path(draft(q))}),
    ReadRoute(
        "/api/figure/sync/check",
        Figures,
        build_figure_sync,
        lambda q: {"paths": [Path(confined(p, "paths")) for p in q.paths], "check": True},
    ),
    ReadRoute(
        "/api/figure/check",
        Figure,
        build_figure_check,
        lambda q: {
            "figure": Path(confined(q.figure, "figure")),
            **given(page=q.page, width=q.width, layout=q.layout),
        },
    ),
)
