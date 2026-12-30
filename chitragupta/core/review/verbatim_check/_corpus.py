"""The citekey -> ledger row -> PDF/parsed-text path chain. Every location is read off `config` at
call time (#854): a module-level binding would freeze the first project imported.
"""

import re

# This module's one patch point for external launches (#854): patching the global `subprocess.run`
# reaches every launch in the process.
from subprocess import CalledProcessError, TimeoutExpired
from subprocess import run as _run
from pathlib import Path

from chitragupta.core.draft import citation_gate
from chitragupta.core import config
from chitragupta.core import ledger_paths, programs
from chitragupta.core.overlap import doc_index
from chitragupta.core.corpus import ledger
from chitragupta.core.citekey_safety import citekey_path, citekey_problem


def pdf_path(citekey: str) -> Path | None:
    """The PDF `sync` resolved, read off the ledger row, since this runs on bare python without
    bibtexparser. Confined to the bib directory (#821), since the path goes to `pdftotext`. No
    ledger or row: None.
    """
    try:
        with ledger.reading() as con:
            row = con.execute("SELECT pdf_path FROM items WHERE citekey = ?", (citekey,)).fetchone()
    except ledger.NoLedger:
        return None
    confined = ledger_paths.pdf_file(row[0]) if row else None
    return confined if confined is not None and confined.is_file() else None


def _parsed_pages(citekey: str) -> list[str]:
    r"""A key from `\cite{...}` can be nearly anything, so it is validated before becoming a path,
    or `\citep{../secret}` reads outside (#638).
    """
    if citekey_problem(citekey):
        return []
    parsed = citekey_path(config.PARSED_DIR, citekey, ".txt")
    if not parsed.exists():
        return []
    # Stray NUL/control bytes make grep see binary and report a false "no match".
    raw = parsed.read_text(encoding="utf-8", errors="replace")
    return re.sub(r"[\x00-\x08\x0e-\x1f]", " ", raw).split("\f")


def pages(citekey: str) -> list[str]:
    """The PDF first; `content/parsed/` for a citekey with no PDF or an unreadable one (#516)."""
    p = pdf_path(citekey)
    if p is None:
        return _parsed_pages(citekey)
    try:  # pragma: no cover-windows
        out = _run(
            [programs.require_program("pdftotext"), "-layout", str(p), "-"],
            capture_output=True,
            text=True,
            check=True,
            # A PDF that hangs poppler must not wedge `locate` (#824).
            timeout=config.PARSER_DOCUMENT_TIMEOUT,
        )
    except (  # pragma: no cover-windows
        OSError,
        CalledProcessError,
        TimeoutExpired,
    ):
        return _parsed_pages(citekey)
    return out.stdout.split("\f")  # pragma: no cover-windows


# The overlap index's own words: a draft and its sources must be read alike.
WORD = doc_index.WORD
norm = doc_index.words


def sentences_citing(draft: str | Path, citekey: str) -> list[str]:
    """Whole paragraphs: borrowed wording hides in uncited sentences beside a citation. A real
    citekey match via `citation_gate`, not a substring, or a paragraph citing only the suffixed
    sibling `{key}a` would match.
    """
    text = Path(draft).read_text(encoding="utf-8")
    latex = citation_gate.is_latex(draft)
    paras = re.split(r"\n\s*\n", text)
    return [
        re.sub(r"\s+", " ", p)
        for p in paras
        if citekey in citation_gate.extract_citekeys_from_line(p, latex=latex)
    ]
