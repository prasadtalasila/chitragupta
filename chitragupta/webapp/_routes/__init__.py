"""The read views of #1269, one module per layer, each a tuple of `ReadRoute`s."""

from fastapi import FastAPI

from chitragupta.webapp._routes import _reads, draft_reads, project_reads, review_reads


def add(app: FastAPI) -> None:
    # Read at registration, not at import: the parity recorder swaps each tuple.
    for module in (draft_reads, review_reads, project_reads):
        _reads.add(app, module.ROUTES)
