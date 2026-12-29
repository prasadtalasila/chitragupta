"""Masking and tokenizing a draft into the flat word stream every detection tier scans."""

import re
from dataclasses import dataclass

from chitragupta.core.markup import _latex_cites, quote_spans
from chitragupta.core.draft import citation_gate
from chitragupta.core import overlap_index_doc
from chitragupta.core.draft import references_section
from chitragupta.core.review.verbatim_check._corpus import WORD

# Double-quoted spans come from `chitragupta/core/markup/quote_spans.py`, shared with the prose
# check so both agree on what a quotation is.


_LATEX_QUOTED = re.compile(r"``(?:(?!\n[ \t]*\n).)*?''", re.DOTALL)
# A prime in it, `f''(x)`, is no closing quotation mark.
# `(?:\\\\)*`: a line break, `\\\\`, escapes nothing that follows it.
_LATEX_MATHS = re.compile(
    r"(?<!\\)(?:\\\\)*(?:(\$\$?)(?:\\.|[^$\\])+\1|\\\(.*?\\\)|\\\[.*?\\\]"
    r"|\\begin\{((?:equation|align|alignat|flalign|gather|multline|eqnarray|displaymath|math)\*?)\}"
    r".*?\\end\{\2\})",
    re.DOTALL,
)


def _veiled(m: re.Match) -> str:
    # Never spaces: an equation on its own line would read as the blank line no quotation crosses.
    return re.sub(r"[^\n]", "x", m.group(0))


def _quote_char_spans(text: str, *, latex: bool = False) -> list[tuple[int, int]]:
    spans = quote_spans.double_quoted(text, latex=latex)
    if latex:
        prose = _LATEX_MATHS.sub(_veiled, text)
        spans += [(m.start(), m.end()) for m in _LATEX_QUOTED.finditer(prose)]
    pos = 0
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith(">"):
            spans.append((pos, pos + len(line)))
        pos += len(line)
    return spans


def _char_in_spans(pos: int, spans: list[tuple[int, int]]) -> bool:
    return any(start <= pos < end for start, end in spans)


def _mask_for_scan(text: str, *, latex: bool = False) -> str:
    """Blanks code and the References section, which is bib metadata and would match every source's
    own title page. `references_section` gets the original lines, so `_blank_code` must keep the
    line count. Only the section is blanked: an appendix after it must stay scannable.
    """
    original_lines = text.splitlines(keepends=True)
    idx = references_section.section_start(original_lines)
    lines = citation_gate._blank_code(text, latex=latex).splitlines(keepends=True)
    if idx is not None:
        end = references_section.section_end(original_lines, idx)
        lines = lines[:idx] + [re.sub(r"[^\n]", " ", line) for line in lines[idx:end]] + lines[end:]
    return "".join(lines)


@dataclass
class _DraftWord:
    text: str
    paragraph: int
    quoted: bool
    # Offsets in the *original* text, so `original[char:char_end]` is the word as written for a
    # remediation edit; see `_lower_offsets`.
    char: int
    char_end: int


_PARA_SPLIT_RE = re.compile(r"\n\s*\n")
_CITE_MARKER_RE = re.compile(r"\[@[^\]]+\]")


def _alternation(keys: list[str]) -> str:
    return "|".join(re.escape(k) for k in sorted(keys, key=lambda k: (-len(k), k)))


def _citekey_re(citekeys: frozenset[str]) -> re.Pattern | None:
    """Longest first so a prefix key cannot shadow another, bounded so only a whole token
    matches. A key that is a plain word (`theta`) is a key only after `@`: anywhere else it is the
    word, and blanking it would cut a copied run short.
    """
    if not citekeys:
        return None
    words = [k for k in citekeys if k.isascii() and k.isalpha()]
    shaped = [k for k in citekeys if k not in words]
    forms = [f"(?<![\\w:.-])(?:{_alternation(shaped)})"] if shaped else []
    forms += [f"(?<=@)(?:{_alternation(words)})"] if words else []
    return re.compile(f"(?:{'|'.join(forms)})(?![\\w:-])")


def _paragraphs(text: str) -> list[tuple[int, str]]:
    """Keeps the offset an editing caller needs."""
    out = []
    pos = 0
    for m in _PARA_SPLIT_RE.finditer(text):
        out.append((pos, text[pos : m.start()]))
        pos = m.end()
    out.append((pos, text[pos:]))
    return out


def _lower_offsets(text: str) -> tuple[str, list[int] | None]:
    """`overlap_index_doc.fold`, which is not length-preserving (a ligature becomes two letters, an
    accent and its letter one), and offsets mapping the result back to `text`; `None` when nothing
    moved. The folding must stay the overlap index's own, or a draft and its sources read apart.
    """
    return overlap_index_doc.fold_offsets(text)


def _original_index(offsets: list[int] | None, i: int) -> int:
    return i if offsets is None else offsets[i]


def _blank_span(m: re.Match) -> str:
    return re.sub(r"[^\n]", " ", m.group(0))


def _blank_spans(text: str, spans: list[tuple[int, int]]) -> str:
    chars = list(text)
    for start, end in spans:
        chars[start:end] = [" " if char != "\n" else char for char in text[start:end]]
    return "".join(chars)


def _tokenize_draft(
    text: str, *, latex: bool = False, citekeys: frozenset[str] = frozenset()
) -> tuple[list[_DraftWord], list[set[str]]]:
    r"""A flat list across the whole draft: an n-gram may cross a paragraph seam, deliberately.
    Markers are **blanked, not stripped**, so offsets hold and `twins[@key]matter` does not weld
    into one token. `latex` and `citekeys` also blank `\cite...{key}` and bare known keys (#1187).
    """
    masked = _mask_for_scan(text, latex=latex)
    bare_re = _citekey_re(citekeys)
    words = []
    paragraph_citekeys = []
    for p_idx, (para_start, para) in enumerate(_paragraphs(masked)):
        paragraph_citekeys.append(set(citation_gate.extract_citekeys_from_line(para, latex=latex)))
        clean = _CITE_MARKER_RE.sub(_blank_span, para)
        if latex:
            # The command and its keys are not prose, and no rewording of the sentence removes
            # them: read as the gate reads them.
            clean = _blank_spans(clean, _latex_cites.command_spans(clean))
        if bare_re is not None:
            clean = bare_re.sub(_blank_span, clean)
        quote_spans = _quote_char_spans(clean, latex=latex)
        lowered, offsets = _lower_offsets(clean)
        for m in WORD.finditer(lowered):
            start = _original_index(offsets, m.start())
            end = overlap_index_doc.cluster_end(clean, _original_index(offsets, m.end() - 1))
            words.append(
                _DraftWord(
                    m.group(0),
                    p_idx,
                    _char_in_spans(start, quote_spans),
                    para_start + start,
                    para_start + end,
                )
            )
    return words, paragraph_citekeys
