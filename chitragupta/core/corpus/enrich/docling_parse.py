"""Docling PDF parsing into per-doc Markdown plus the `<doc>.passages.json` sidecar. Figure bitmaps
are a reading aid, never draft content, since citing a paper grants no right to reproduce its
figures (DEVELOPER.md's "Figures and copyright"). Dependency runs enrichment -> corpus only.

Incremental on a (size, mtime_ns) fingerprint with no sha256 fallback, so a same-size,
mtime-preserving edit stays stale: an accepted gap.
"""

import importlib.util
import logging

from chitragupta.core.corpus import logging_setup, pdf_split, pdf_text
from chitragupta.core.corpus.enrich._docling_cache import _load_cache, _save_cache
from chitragupta.core.corpus.enrich._docling_document import (
    NO_PDF_SKIP,
    POOL_DEATH_ERROR,
    STALL_ERROR,
    _LazyConverter,
    _failure_status,
    _is_cached,
    parse_doc,
)
from chitragupta.core.corpus.enrich._docling_pool import (
    _parse_with_pool,
    progress,
)
from chitragupta.core.corpus.enrich._docling_reuse import _corpus_parse_available
from chitragupta.core.corpus.enrich.corpus import CorpusDoc

__all__ = ["NO_PDF_SKIP", "POOL_DEATH_ERROR", "STALL_ERROR", "parse_corpus", "parse_doc"]

# Fixed name, not __name__, to stay inside the "chitragupta" logger tree logging_setup.configure()
# pins.
logger = logging.getLogger("chitragupta.enrich.docling_parse")


def _workers_for(pending: list[CorpusDoc]) -> tuple[int, dict[str, pdf_split.LongPdf]]:
    long = pdf_split.long_pdfs((d.citekey, d.pdf_path) for d in pending)
    workers, complaint = pdf_text.resolve_workers(
        pdf_split.job_count(len(pending), long), docling=True
    )
    if complaint:
        logging_setup.say(logger, complaint, level=logging.WARNING)
    return workers, long


def parse_corpus(docs: list[CorpusDoc]) -> dict[str, str]:
    """Returns {citekey: 'ok' | 'error: ...'}; never raises for a single doc failure. A calling
    script must guard its top level with `if __name__ == "__main__":` or the pool dies with
    BrokenProcessPool, since each worker re-imports it.
    """
    # Probed once: otherwise every document fails "No module named 'docling'" and the stage says
    # `partial` (#509).
    if importlib.util.find_spec("docling") is None:
        # By name, not `pdf_text.is_available()`, which answers for `config.PARSER`; this stage
        # always uses docling.
        reason = (
            "skipped: docling is not installed, so this stage cannot run "
            "-- pip install 'chitragupta-cli[enrich]'"
        )
        logging_setup.say(logger, f"  {reason}", level=logging.WARNING)
        return {doc.citekey: reason for doc in docs if doc.pdf_path}

    cache = _load_cache()
    status = {}

    # A citekey set, not a list of docs, to avoid a quadratic dataclass comparison.
    reusable = {
        d.citekey
        for d in docs
        if d.pdf_path and not _is_cached(d, cache) and _corpus_parse_available(d)
    }
    if reusable:
        logging_setup.say(
            logger,
            f"  reusing the corpus layer's docling parse for "
            f"{len(reusable)} document(s) -- no second parse needed",
        )

    pending = [
        d for d in docs if d.pdf_path and not _is_cached(d, cache) and d.citekey not in reusable
    ]
    workers, long = _workers_for(pending)

    if workers > 1:
        _parse_with_pool(docs, pending, cache, status, workers, long)
    else:
        _parse_serially(docs, cache, status)
    _save_cache(cache)
    return status


def _parse_serially(docs: list[CorpusDoc], cache: dict, status: dict) -> None:
    """Saved after each document that changed the cache, as the pool does: an interrupt keeps
    what was parsed.
    """
    converter = _LazyConverter()
    for i, doc in enumerate(docs, 1):
        # Opened before the slow call, or a serial run looks hung (#50).
        progress(i, len(docs), doc.citekey)
        before = cache.get(doc.citekey)
        try:
            out_path = parse_doc(doc, cache=cache, converter=converter)
            status[doc.citekey] = f"ok: {out_path}"
        except Exception as exc:  # noqa: BLE001  # report per-doc, don't abort the batch
            status[doc.citekey] = _failure_status(doc, exc)
        if cache.get(doc.citekey) != before:
            _save_cache(cache)
