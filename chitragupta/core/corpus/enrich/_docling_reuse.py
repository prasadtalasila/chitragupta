"""Adopting the corpus layer's own Docling parse instead of repeating it, and checking that every
output this stage should write is present.
"""

import json
import os
import re
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.corpus import passages
from chitragupta.core.citekey_safety import citekey_path
from chitragupta.core.corpus.enrich.corpus import CorpusDoc


def _outputs_present(stem: str) -> bool:
    """The fingerprint watches only the PDF, so a missing sidecar would otherwise stay missing
    forever. The passage sidecar is asked whether it *reads*, not whether it exists (#967).
    """
    expected = [citekey_path(config.DOCLING_DIR, stem, ".md")]
    if config.DOCLING_IMAGES:
        expected.append(citekey_path(config.DOCLING_DIR, stem, ".figures.json"))
    sidecar = citekey_path(config.DOCLING_DIR, stem, ".passages.json")
    return all(path.exists() for path in expected) and passages.sidecar_state(sidecar) == "ok"


def _corpus_parse_available(doc: CorpusDoc) -> bool:
    """Signalled by its passage sidecar, which only a Docling parse writes. Refused with
    `config.DOCLING_IMAGES` (the corpus layer writes no figures), with formulas wanted here and off
    there, or when artefacts are older than the PDF. Cannot tell which `[parser].ocr` produced it;
    `sync --reparse` fixes that.
    """
    if config.DOCLING_IMAGES or not doc.text_path:
        return False
    if config.DOCLING_FORMULAS and not config.PARSER_FORMULAS:
        return False
    parsed = Path(doc.text_path)
    sidecar = passages.sidecar_path(doc.citekey)
    try:
        pdf_mtime = os.stat(doc.pdf_path).st_mtime_ns
        return min(parsed.stat().st_mtime_ns, sidecar.stat().st_mtime_ns) >= pdf_mtime
    except OSError:
        return False


def _corpus_reparsed_since(doc: CorpusDoc) -> bool:
    """An adoptable corpus parse written after this stage's copy, as by `sync --reparse`: the
    fingerprint sees only the PDF. In `mtime_ns` like `_corpus_parse_available`, with no slack.
    """
    if not _corpus_parse_available(doc):
        return False
    copied = citekey_path(config.DOCLING_DIR, doc.citekey, ".md").stat().st_mtime_ns
    written = (Path(doc.text_path), passages.sidecar_path(doc.citekey))
    return max(path.stat().st_mtime_ns for path in written) > copied


def _reuse_corpus_parse(doc: CorpusDoc, out_path: Path, stem: str) -> bool:
    """Enrichment reads corpus artefacts, never the reverse. A usable parse has the settings this
    stage wants, so the sidecar is the same records and the Markdown differs only by form feeds,
    removed here.
    """
    if not _corpus_parse_available(doc):
        return False
    # Both reads before either write; a damaged one declines rather than raises (#967): a torn
    # sidecar would be stamped with a fingerprint no later sync moves.
    try:
        markdown = Path(doc.text_path).read_text(encoding="utf-8", errors="replace")
        records = passages.read_records(passages.sidecar_path(doc.citekey))
    except (OSError, passages.SidecarUnreadable):
        return False
    if records is None:
        # Cleared since `_corpus_parse_available` looked.
        return False
    # A form feed becomes the paragraph break it sits in, or a flush one would fuse two pages'
    # words. Explicit encoding on write: the platform default fails on non-ASCII under a C locale.
    out_path.write_text(re.sub(r"\n{3,}", "\n\n", markdown.replace("\f", "\n\n")), encoding="utf-8")
    citekey_path(config.DOCLING_DIR, stem, ".passages.json").write_text(
        json.dumps(records, indent=2), encoding="utf-8"
    )
    return True
