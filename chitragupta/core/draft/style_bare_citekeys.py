"""The `draft style` finding for a citekey printed raw: without its `@` or in a code span it is not
a citation, so the gate passes it and the PDF prints the key.

Advisory, with no silencer. Every ledger row counts, parsed or not, but only keys with a digit, `_`
or `:`, so a pure-letter key never matches an ordinary word.
"""

import re
import sqlite3
from pathlib import Path

from chitragupta.core.markup import _latex_cites, _markdown_inert, _pandoc_cites
from chitragupta.core.draft import citation_gate
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import references_section
from chitragupta.core.draft import style_elements, style_quotes
from chitragupta.core.ledger_citable import unparsed_citekeys
from chitragupta.core.draft.render_output import _paths
from chitragupta.core.draft.render_output._tables import line_of

RULES = {"bare-citekey": "chitragupta.BareCitekey"}

# A whole key-shaped token, never found inside a longer one. In `.tex` an underscore is `\_`, which
# the lookup strips.
_BEFORE = r"(?<![\w@\-:.#$%&+?<>~/\\])"
_MD_TOKEN_RE = re.compile(_BEFORE + _pandoc_cites.PANDOC_KEY)
_TEX_TOKEN_RE = re.compile(_BEFORE + r"[A-Za-z0-9](?:\w|\\_|-+(?=\w)|[:.](?=\w))*")
_LOOKED_FOR_RE = re.compile(r"[\d_:]")

# A code span whose whole content is one token.
_CODE_SPAN_RE = re.compile(r"(`+)\s*([^`\s]+)\s*\1")
_TEXTTT_RE = re.compile(r"\\texttt\{([^{}\s]+)\}")


def _blank(text: str, start: int, end: int) -> str:
    """Newlines are kept."""
    return text[:start] + re.sub(r"[^\n]", " ", text[start:end]) + text[end:]


def _ledger_keys() -> "tuple[set[str], dict[str, str]] | None":
    """(every ledger key worth looking for, the unparsed ones' statuses), or None when there is no
    ledger.
    """
    try:
        with ledger.reading() as con:
            known, unparsed = ledger.known_citekeys(con), unparsed_citekeys(con)
    except (ledger.NoLedger, ledger.StaleLedger, ledger.UnreadableLedger, sqlite3.Error):
        return None
    return {key for key in known if _LOOKED_FOR_RE.search(key)}, unparsed


def _without_references(text: str) -> str:
    lines = text.splitlines(keepends=True)
    start = references_section.section_start(lines)
    if start is None:
        return text
    end = references_section.section_end(lines, start)
    offset = sum(len(line) for line in lines[:start])
    return _blank(text, offset, offset + sum(len(line) for line in lines[start:end]))


def _without_citations(prose: str, labels: set, source: str, latex: bool) -> str:
    spans = [
        (start, end)
        for start, end, _ in _pandoc_cites.citations(prose, labels, latex=latex, source=source)
    ]
    spans += _latex_cites.command_spans(prose)
    for start, end in spans:
        prose = _blank(prose, start, end)
    return prose


def _finding(key: str, line: int, where: str, unparsed: dict, latex: bool) -> dict:
    cite = f"\\citep{{{key}}}" if latex else f"[@{key}]"
    if where == "code":
        message = (
            f"`{key}` is a ledger citekey set as code, so the reader sees a key "
            "they cannot resolve. If this is a note about the corpus, move it to "
            f"the dossier's revisions.md; if it means to cite the paper, write {cite} "
            "(WRITING-STANDARDS.md §16)."
        )
        return style_elements.finding(RULES, "bare-citekey", key, line, message, "review")
    if where == "quoted" and key not in unparsed:
        message = (
            f"`{key}` is a ledger citekey printed raw inside a quotation. Leave it if the "
            f"source prints it; otherwise write {cite} outside the quoted words "
            "(WRITING-STANDARDS.md §16)."
        )
        return style_elements.finding(RULES, "bare-citekey", key, line, message, "review")
    if key not in unparsed:
        message = (
            f"`{key}` is a ledger citekey written as plain text, so it prints raw. "
            f"Write {cite} instead, IEEE's numbered citation used as a noun "
            f'("In {cite}, the authors ...") (WRITING-STANDARDS.md §16).'
        )
        return style_elements.finding(RULES, "bare-citekey", key, line, message)
    message = (
        f"`{key}` is a ledger citekey written as plain text, but it has no parsed "
        f"PDF (status {unparsed[key]}), so it cannot be cited either. Reword the "
        "sentence without it, or cite a parsed source (WRITING-STANDARDS.md §16)."
    )
    return style_elements.finding(RULES, "bare-citekey", key, line, message, "review")


def _tokens(scan: str, pattern: "re.Pattern", keys: set) -> "list[tuple[int, str]]":
    found = []
    for match in pattern.finditer(scan):
        # PANDOC_KEY may open with `*`, so emphasis matches too; the key itself starts after the
        # asterisks.
        token = match.group(0)
        key = token.lstrip("*").replace("\\_", "_")
        if key in keys:
            found.append((match.start() + len(token) - len(token.lstrip("*")), key))
    return found


def _prose_hits(prose: str, keys: set, latex: bool) -> "list[tuple[int, str, str]]":
    quotes = style_quotes.spans(prose, latex=latex)
    return [
        (at, key, "quoted" if style_quotes.inside(at, quotes) else "prose")
        for at, key in _tokens(prose, _TEX_TOKEN_RE if latex else _MD_TOKEN_RE, keys)
    ]


def _tex_hits(text: str, keys: set) -> "list[tuple[int, str, str]]":
    """(offset, key, "prose" | "quoted" | "code"): comments, verbatim and every citation command are
    blanked.
    """
    prose = citation_gate._blank_code(text, latex=True, prose_only=True)
    prose = _without_citations(prose, set(), text, latex=True)
    hits = []
    for match in _TEXTTT_RE.finditer(prose):
        key = match.group(1).replace("\\_", "_")
        if key in keys:
            hits.append((match.start(), key, "code"))
        prose = _blank(prose, *match.span())
    return hits + _prose_hits(prose, keys, latex=True)


def _markdown_hits(text: str, keys: set) -> "list[tuple[int, str, str]]":
    """`text` has its References blanked."""
    prose, labels = citation_gate.markdown_prose(text)
    prose = _without_citations(prose, labels, text, latex=False)
    hits = _prose_hits(prose, keys, latex=False)
    for start, end in _markdown_inert.non_prose_spans(text, code_only=True):
        match = _CODE_SPAN_RE.fullmatch(text[start:end])
        if match and match.group(2) in keys:
            hits.append((start, match.group(2), "code"))
    return hits


def _marker_lines(draft: Path, text: str) -> set[int]:
    """The lines that open a skeleton's entries. In finished prose `**Exercise:**` opens ordinary
    text, so only a draft whose prose is not written has any.
    """
    # Deferred: the dossier package imports the style rules.
    from chitragupta.core.draft.dossier._points import marker_lines
    from chitragupta.core.draft.dossier._stage import UNWRITTEN, stage_of_draft

    if stage_of_draft(draft) not in UNWRITTEN:
        return set()
    return {line for line, _ in marker_lines(draft, text)}


def findings(draft: Path) -> "list[dict]":
    ledger_keys = _ledger_keys()
    if ledger_keys is None:
        return []
    keys, unparsed = ledger_keys
    text = draft.read_text(encoding="utf-8")
    latex = draft.suffix.lower() not in _paths._MARKDOWN_SUFFIXES
    if not latex:
        text = _without_references(text)
    hits = sorted(_tex_hits(text, keys) if latex else _markdown_hits(text, keys))
    placed = [(line_of(text, at), key, where) for at, key, where in hits]
    markers = _marker_lines(draft, text) if placed else set()
    return [
        _finding(key, line, where, unparsed, latex)
        for line, key, where in placed
        if line not in markers
    ]
