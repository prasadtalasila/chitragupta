"""How a document's raw text is fetched, cleaned, and split for an embedder. Independent of Chroma
or any model.
"""

import hashlib
import logging
import os
import re
import subprocess
import tempfile
from pathlib import Path

from chitragupta.core import config
from chitragupta.core import programs
from chitragupta.core.citekey_safety import citekey_path
from chitragupta.core.corpus.enrich.corpus import CorpusDoc

logger = logging.getLogger("chitragupta.enrich")


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def strip_image_refs(markdown: str) -> str:
    """Both a `<!-- image -->` placeholder and a real `![Image](...png)` reference: a path left in
    the text would displace real text in a chunk. Captions are separate text items, so they survive.
    """
    without_refs = re.sub(r"^[ \t]*!\[[^\]]*\]\([^)]*\)[ \t]*$", "", markdown, flags=re.MULTILINE)
    without_placeholders = re.sub(
        r"^[ \t]*<!--\s*image\s*-->[ \t]*$", "", without_refs, flags=re.MULTILINE
    )
    return re.sub(r"\n{3,}", "\n\n", without_placeholders)


def get_text(doc: CorpusDoc) -> str | None:
    """Docling output > existing parsed text > on-the-fly pdftotext. Doesn't require the Docling
    stage to have run.
    """
    docling_path = citekey_path(config.DOCLING_DIR, doc.citekey, ".md")
    if docling_path.exists():
        return strip_image_refs(docling_path.read_text(encoding="utf-8"))
    if doc.text_path and Path(doc.text_path).exists():
        return Path(doc.text_path).read_text(encoding="utf-8")
    if doc.pdf_path:
        # mkstemp with the descriptor closed at once: on Windows an open handle locks the file, so
        # pdftotext writing to it fails with PermissionError.
        fd, tmp_name = tempfile.mkstemp(suffix=".txt")
        os.close(fd)
        try:
            subprocess.run(
                [programs.require_program("pdftotext"), "-layout", doc.pdf_path, tmp_name],
                check=True,
                capture_output=True,
                # One hanging PDF must not wedge the whole embed run (#824).
                timeout=config.PARSER_DOCUMENT_TIMEOUT,
            )
            return Path(tmp_name).read_text(encoding="utf-8", errors="ignore")
        except subprocess.TimeoutExpired:
            return None
        except (subprocess.CalledProcessError, OSError) as exc:
            # Not raised (#978): that would fail every topic stage together.
            logger.warning("no text for %s: pdftotext failed (%s)", doc.citekey, exc)
            return None
        finally:
            os.unlink(tmp_name)
    return None


def chunk_text(text: str, chunk_words: int = 200, overlap_words: int = 40) -> list[str]:
    words = text.split()
    if not words:
        return []
    step = chunk_words - overlap_words
    return [" ".join(words[i : i + chunk_words]) for i in range(0, len(words), step)]
