"""The read views of #1269 and the write routes of #1270, one module per
layer, each a tuple of `ReadRoute`s or `WriteRoute`s, and the job routes
of #1271, and the tier-4 routes of #1272 behind `POST /api/confirm`."""

from fastapi import FastAPI

from chitragupta.webapp import _spare
from chitragupta.webapp._routes import (
    _authored,
    _reads,
    _writes,
    book_authored,
    draft_authored,
    draft_reads,
    draft_text,
    draft_writes,
    jobs,
    output_files,
    picks,
    project_authored,
    project_reads,
    project_writes,
    review_reads,
    retrieve_authored,
    review_writes,
    style_authored,
    topic_graph,
    topic_reads,
)


READS = (draft_reads, review_reads, project_reads, topic_reads)


def spare_modules() -> tuple[str, ...]:
    return _spare.modules_of(
        route.builder for module in READS for route in module.ROUTES if route.spare
    )


def add(app: FastAPI) -> None:
    # Read at registration, not at import: the parity recorder swaps each tuple.
    for module in READS:
        _reads.add(app, module.ROUTES)
    app.state.writing = set()
    for module in (draft_writes, review_writes, project_writes):
        _writes.add(app, module.ROUTES)
    _authored.add_confirm(app)
    for module in (
        draft_authored,
        book_authored,
        retrieve_authored,
        project_authored,
        style_authored,
    ):
        _authored.add(app, module.ROUTES)
    picks.add(app)
    topic_graph.add(app)
    draft_text.add(app)
    output_files.add(app)
    jobs.add(app)
