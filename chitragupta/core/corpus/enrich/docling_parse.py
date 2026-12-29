"""Docling PDF parsing into per-doc Markdown plus the `<doc>.passages.json` sidecar. Figure bitmaps
are a reading aid, never draft content, since citing a paper grants no right to reproduce its
figures (DEVELOPER.md's "Figures and copyright"). Dependency runs enrichment -> corpus only.

Incremental on a (size, mtime_ns) fingerprint with no sha256 fallback, so a same-size,
mtime-preserving edit stays stale: an accepted gap.
"""

import importlib.util
import json
import logging
import os
from pathlib import Path
from typing import Any

from chitragupta.core import config
from chitragupta.core.corpus import logging_setup, pdf_split, pdf_text
from chitragupta.core.corpus import passages
from chitragupta.core.citekey_safety import citekey_path
from chitragupta.core.corpus.enrich._docling_cache import _load_cache, _save_cache
from chitragupta.core.corpus.enrich._docling_figures import write_figure_outputs
from chitragupta.core.corpus.enrich._docling_pool import (
    _LazyConverter,
    _parse_with_pool,
    progress,
)
from chitragupta.core.corpus.enrich._docling_reuse import (
    _corpus_parse_available,
    _corpus_reparsed_since,
    _outputs_present,
    _reuse_corpus_parse,
)
from chitragupta.core.corpus.enrich.corpus import CorpusDoc

# Fixed name, not __name__, to stay inside the "chitragupta" logger tree logging_setup.configure()
# pins.
logger = logging.getLogger("chitragupta.enrich.docling_parse")

# A bib entry with no PDF is not a parse failure (#586): `error:` would make the stage `partial`
# forever and hide real failures.
NO_PDF_SKIP = "skipped: no PDF to parse -- a URL-only bibliography entry"

# A document abandoned by a pool that kept dying; `stages.stage_docling` escalates it to `error`
# (#584).
POOL_DEATH_ERROR = "error: parse worker died before this document was parsed"

# How the status of a document abandoned by a silent pool starts; escalated the same way.
STALL_ERROR = "error: abandoned: "


def _failure_status(doc: CorpusDoc, exc: Exception) -> str:
    # Decided from the document, not by matching `exc`'s message, so it cannot drift from
    # parse_doc's own test.
    return NO_PDF_SKIP if not doc.pdf_path else f"error: {exc}"


def _build_converter(threads: int | None = None) -> Any:
    """`do_ocr` is set explicitly because Docling defaults to True and this project to False. Build
    one per *corpus* (see _docling_pool._LazyConverter).
    """
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    opts = PdfPipelineOptions()
    opts.do_ocr = config.PARSER_OCR
    # Explicit, so a docling default change can't flip it.
    opts.do_formula_enrichment = config.DOCLING_FORMULAS
    opts.document_timeout = config.PARSER_DOCUMENT_TIMEOUT
    # Under the worker pool each process has its own GPU and CPU share; left alone single-worker,
    # so docling's own settings apply.
    device = pdf_text.worker_device()
    if threads is not None or device is not None:
        from docling.datamodel.accelerator_options import AcceleratorOptions

        kwargs = {}
        if threads is not None:
            kwargs["num_threads"] = threads
        if device is not None:
            kwargs["device"] = device
        opts.accelerator_options = AcceleratorOptions(**kwargs)
    # Never set `generate_picture_images`: docling would hold every crop until save_as_markdown
    # (#600), and the boxes it still reports are all _docling_crops needs.
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
    )


def _fingerprint(doc: CorpusDoc) -> list:
    st = os.stat(doc.pdf_path)
    return [st.st_size, st.st_mtime_ns]


def _is_cached(doc: CorpusDoc, cache: dict) -> bool:
    """Needed *before* dispatch: a cached document sent to a worker pays a process and a model load
    for nothing.
    """
    try:
        return (
            cache.get(doc.citekey) == _fingerprint(doc)
            and _outputs_present(doc.citekey)
            and not _corpus_reparsed_since(doc)
        )
    except OSError:
        return False


def _convert(doc: CorpusDoc, converter) -> "object":
    if converter is None:
        converter = _LazyConverter()
    # A GPU with no memory left moves this process to the CPU for good, as `sync` does.
    try:
        result = converter.convert(doc.pdf_path)
    except Exception as exc:
        if not pdf_text.is_cuda_oom(exc) or pdf_text.worker_device() == "cpu":
            raise
        pdf_text._demote_to_cpu()
        result = converter.convert(doc.pdf_path)
    # A PARTIAL_SUCCESS written as complete would let a claim silently pass against a truncated
    # source. Raised before writing, so it is retried.
    pdf_text.check_docling_status(result)
    return result.document


def _write_parse_outputs(doc: CorpusDoc, dl_doc, out_path: Path, stem: str) -> None:
    out_path.write_text(dl_doc.export_to_markdown(), encoding="utf-8")
    if config.DOCLING_IMAGES:
        # The .md is already whole, placeholders included; figures are purely additive.
        write_figure_outputs(
            doc, dl_doc, out_path, citekey_path(config.DOCLING_DIR, stem, ".figures.json")
        )

    # In this layer's own directory: this parse uses its own OCR and figure settings and must not
    # overwrite the corpus layer's copy.
    passages_path = citekey_path(config.DOCLING_DIR, stem, ".passages.json")
    passages_path.write_text(
        json.dumps(passages.passage_records(dl_doc), indent=2), encoding="utf-8"
    )


def parse_doc(doc: CorpusDoc, cache: dict | None = None, converter=None) -> Path:
    """An explicit `cache` is mutated but NOT persisted (the caller owns save timing); cache=None
    persists immediately. Pass `converter` in a loop: without it every call reloads every model.
    """
    if not doc.pdf_path:
        raise ValueError(f"{doc.citekey}: no PDF to parse")

    owns_cache = cache is None
    if owns_cache:
        cache = _load_cache()

    config.DOCLING_DIR.mkdir(parents=True, exist_ok=True)
    stem = doc.citekey
    out_path = citekey_path(config.DOCLING_DIR, stem, ".md")

    fingerprint = _fingerprint(doc)
    if _is_cached(doc, cache):
        return out_path

    # Before the converter: an already-parsed document costs a file copy.
    if _reuse_corpus_parse(doc, out_path, stem):
        cache[doc.citekey] = fingerprint
        if owns_cache:
            _save_cache(cache)
        return out_path

    dl_doc = _convert(doc, converter)
    _write_parse_outputs(doc, dl_doc, out_path, stem)

    cache[doc.citekey] = fingerprint
    if owns_cache:
        _save_cache(cache)
    return out_path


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
