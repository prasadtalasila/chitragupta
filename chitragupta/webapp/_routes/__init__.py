"""The read views of #1269 and the write routes of #1270, one module per
layer, each a tuple of `ReadRoute`s or `WriteRoute`s, and the job routes
of #1271."""

from fastapi import FastAPI

from chitragupta.webapp._routes import (
    _reads,
    _writes,
    draft_reads,
    draft_writes,
    jobs,
    output_files,
    project_reads,
    project_writes,
    review_reads,
    review_writes,
)


def add(app: FastAPI) -> None:
    # Read at registration, not at import: the parity recorder swaps each tuple.
    for module in (draft_reads, review_reads, project_reads):
        _reads.add(app, module.ROUTES)
    app.state.writing = set()
    for module in (draft_writes, review_writes, project_writes):
        _writes.add(app, module.ROUTES)
    output_files.add(app)
    jobs.add(app)
