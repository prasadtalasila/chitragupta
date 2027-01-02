"""Every route, one module per layer, each a tuple of `ReadRoute`s, `WriteRoute`s or tier-4
routes.
"""

from fastapi import FastAPI

from chitragupta.core.draft.authorship import drain
from chitragupta.webapp import _runs, _spare
from chitragupta.webapp._routes import (
    actions,
    _authored,
    _reads,
    _writes,
    backup_upload,
    book_authored,
    carry,
    citation_reads,
    declare_authored,
    draft_authored,
    draft_reads,
    dossier_file,
    draft_figure,
    draft_text,
    feedback,
    draft_writes,
    jobs,
    init_draft_authored,
    legacy_reads,
    output_files,
    paper_pdf_reads,
    picks,
    preferences,
    profile_cards,
    project_authored,
    project_reads,
    project_writes,
    query,
    reader_known,
    render_files,
    review_files,
    review_reads,
    review_stop,
    retrieve_authored,
    review_writes,
    rewrite,
    skeleton_authored,
    skeleton_keep,
    style_authored,
    style_live,
    topic_graph,
    topic_reads,
)


READS = (
    draft_reads,
    review_reads,
    project_reads,
    topic_reads,
    citation_reads,
    paper_pdf_reads,
    legacy_reads,
)
WRITES = (draft_writes, review_writes, project_writes)
AUTHORED = (
    draft_authored,
    book_authored,
    retrieve_authored,
    project_authored,
    style_authored,
    init_draft_authored,
    declare_authored,
    skeleton_authored,
    profile_cards,
    reader_known,
)


PLAIN = (
    picks,
    skeleton_keep,
    query,
    rewrite,
    actions,
    preferences,
    carry,
    topic_graph,
    profile_cards,
    draft_text,
    style_live,
    feedback,
    dossier_file,
    review_files,
    review_stop,
    render_files,
    draft_figure,
    backup_upload,
    output_files,
    jobs,
)


def spare_modules() -> tuple[str, ...]:
    """What a spare imports ahead: each pooled builder's module, and each module whose slow tier-4
    route a child finds by name.
    """
    builders = [r.builder for module in READS + WRITES for r in module.ROUTES if r.pooled]
    homes = {module.__name__ for module in AUTHORED if any(r.pooled for r in module.ROUTES)}
    return tuple(
        sorted({*_spare.modules_of([*builders, drain, style_live.build_style_live]), *homes})
    )


def add(app: FastAPI) -> None:
    # Read at registration, not at import: the parity recorder swaps each tuple.
    for module in READS:
        _reads.add(app, module.ROUTES)
    app.state.writing = _runs.InFlight()
    for module in WRITES:
        _writes.add(app, module.ROUTES)
    _authored.add_confirm(app)
    for module in AUTHORED:
        _authored.add(app, module.ROUTES, module.__name__)
    for module in PLAIN:
        module.add(app)
