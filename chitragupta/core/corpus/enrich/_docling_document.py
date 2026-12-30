"""One document through docling: the converter, the parse and its files, and how a failure is named.
Below `docling_parse.py` and `_docling_pool.py`, which both parse with it.
"""

import json
import os
from pathlib import Path
from typing import Any

from chitragupta.core import config
from chitragupta.core.citekey_safety import citekey_path
from chitragupta.core.corpus import passages, pdf_text
from chitragupta.core.corpus.enrich._docling_cache import _load_cache, _save_cache
from chitragupta.core.corpus.enrich._docling_figures import write_figure_outputs
from chitragupta.core.corpus.enrich._docling_reuse import (
    _corpus_reparsed_since,
    _outputs_present,
    _reuse_corpus_parse,
)
from chitragupta.core.corpus.enrich.corpus import CorpusDoc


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
    one per *corpus* (see `_LazyConverter`).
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


class _LazyConverter:
    """One converter for the whole corpus, built on first actual use, so a fully-cached re-run never
    loads the models. Keep the reuse even where a build looks cheap: that cost belongs to the
    installed docling. Rebuilt when the process falls back to the CPU: the device is fixed at build.
    """

    def __init__(self) -> None:
        self._converter = None
        self._device = None

    def convert(self, pdf_path) -> Any:
        device = pdf_text.worker_device()
        if self._converter is None or self._device != device:
            self._converter = _build_converter()
            self._device = device
        return self._converter.convert(pdf_path)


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
