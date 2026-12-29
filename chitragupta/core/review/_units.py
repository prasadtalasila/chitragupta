"""What a "unit" is, per genre: the scale the multi-source rule (docs/WRITING-STANDARDS.md §11)
binds at. A section has two scales: spread alone cannot tell a fused section from one citing two
papers in turn, so `Unit.longest_run` counts consecutive paragraphs on one citekey.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.markup import code_regions, structure
from chitragupta.core.draft import dossier
from chitragupta.core.draft import citation_gate

# The whole per-genre policy, keyed by `dossier init --genre`'s scope.md value. Tests pin it to
# `dossier.GENRES` so a new genre cannot silently fall back.
UNITS = {
    "survey": "paragraph",
    "thesis-chapter": "paragraph",
    "deep-research": "paragraph",
    "textbook-chapter": "section",
    "tutorial": "document",
    # A digest braids one-source runs into paragraphs, as a survey.
    "digest": "paragraph",
    "research-paper": "paragraph",
}

KINDS = ("paragraph", "section", "document")

# Whether uncited prose is exceptional in a genre (a finding every time) or ordinary. Keyed and
# pinned like UNITS.
UNCITED_PROSE = {
    "survey": "exceptional",
    "thesis-chapter": "exceptional",
    "deep-research": "exceptional",
    "textbook-chapter": "ordinary",
    "tutorial": "ordinary",
    # The `digest` aid judges a digest's own sentences.
    "digest": "ordinary",
    # Design and evaluation describe the author's own software, uncited by design.
    "research-paper": "ordinary",
}

STANDINGS = ("exceptional", "ordinary")

# Unknown genre gets the strict reading, deliberately unlike FALLBACK_KIND: no findings reads as an
# answer, so the fallback that speaks is the safer.
FALLBACK_STANDING = "exceptional"

# Unknown genre is measured at the paragraph rather than refused; `resolve_unit` names the source.
FALLBACK_KIND = "paragraph"

# No `@` and no `\cite` in the marker, so a reason naming the citekey cannot be read as a citation
# and inflate the count it explains.
_MARKER_RE = re.compile(r"(?:<!--|%)\s*single-source:\s*(.*?)\s*(?:-->|$)")


@dataclass(frozen=True)
class Unit:
    """`text` is marker-stripped (see `_prose`); `longest_run` is 0 for every kind but `section`."""

    kind: str
    line: int
    text: str
    citekeys: tuple[str, ...]
    declared: str | None
    longest_run: int


def genre_of(draft: Path) -> str | None:
    """None for no dossier, no `- genre:` line or an empty value. Mirrors
    `style_language.language_of`.
    """
    try:
        found = dossier.dossier_dir(Path(draft))
    except dossier.DossierError:
        return None  # a draft outside content/drafts/ has no dossier path
    return dossier.recorded_genre(found)


def resolve_unit(draft: Path, override: str | None = None) -> tuple[str, str]:
    """Most specific source first, and which source won, so the report can name a fallback."""
    if override:
        return override, "--unit"
    genre = genre_of(draft)
    if genre in UNITS:
        return UNITS[genre], "scope.md"
    return FALLBACK_KIND, "nothing"


def resolve_standing(draft: Path, override: str | None = None) -> tuple[str, str | None, str]:
    """In `resolve_unit`'s order. The genre travels even when an override won: strict reading of a
    recorded tutorial is worth naming.
    """
    if override:
        return UNCITED_PROSE[override], override, "--genre"
    genre = genre_of(draft)
    if genre in UNCITED_PROSE:
        return UNCITED_PROSE[genre], genre, "scope.md"
    return FALLBACK_STANDING, genre, "nothing"


_IMAGE = re.compile(r"^\s*!\[.*\]\([^)]*\)\s*$")


def _declaration(lines: list[str]) -> str | None:
    for line in lines:
        found = _MARKER_RE.search(line)
        if found:
            return found.group(1) or None
    return None


def _prose(lines: list[str]) -> str:
    """Markers removed: `synthesis` keys finding identity on this text, so declaring a unit
    single-source must not rename its finding.
    """
    stripped = (_MARKER_RE.sub("", line).strip() for line in lines)
    return " ".join(part for part in stripped if part)


def _citekeys(lines: list[str], prose: str, latex: bool) -> tuple[str, ...]:
    # LaTeX reads the unjoined lines: a `%` comment ends at its newline, and in `prose` it would
    # run on through every line joined after it.
    text = "\n".join(lines) if latex else prose
    return tuple(sorted({key for _, key in citation_gate.extract_citekeys(text, latex=latex)}))


def blocks(lines: list[str], offset: int = 1) -> list[tuple[int, list[str]]]:
    """Raw lines, since `synthesis` finds a declaration marker before joining."""
    blocks: list[tuple[int, list[str]]] = []
    start, buffer = None, []
    for index, line in enumerate(lines, offset):
        if line.strip():
            start = index if start is None else start
            buffer.append(line)
        elif start is not None:
            blocks.append((start, buffer))
            start, buffer = None, []
    if start is not None:
        blocks.append((start, buffer))
    return blocks


def _paragraph(start: int, lines: list[str], latex: bool) -> Unit | None:
    """None for a block that is only a marker or an image: neither is uncited prose."""
    prose = _prose(lines)
    if not prose or all(_IMAGE.match(line) for line in lines if line.strip()):
        return None
    return Unit("paragraph", start, prose, _citekeys(lines, prose, latex), _declaration(lines), 0)


def _longest_run(paragraphs: list[Unit]) -> int:
    """Uncited and multi-source paragraphs both break a run."""
    longest = current = 0
    previous = None
    for unit in paragraphs:
        key = unit.citekeys[0] if len(unit.citekeys) == 1 else None
        if key is None:
            current = 0
        else:
            current = current + 1 if key == previous else 1
        previous = key
        longest = max(longest, current)
    return longest


def _sections(lines: list[str], headings: set[int]) -> list[tuple[int, list[str]]]:
    """Prose before the first heading is its own section, so every line sits in exactly one unit."""
    sections: list[tuple[int, list[str]]] = []
    start, buffer = 1, []
    for index, line in enumerate(lines, 1):
        if index in headings and buffer:
            sections.append((start, buffer))
            start, buffer = index, [line]
        elif buffer:
            buffer.append(line)
        elif line.strip():
            # Leading blank lines open no extra, uncited section.
            start, buffer = index, [line]
    if buffer:
        sections.append((start, buffer))
    return sections


def _section(start: int, lines: list[str], latex: bool) -> Unit:
    found = (_paragraph(at, block, latex) for at, block in blocks(lines, start))
    paragraphs = [p for p in found if p is not None]
    prose = _prose(lines)
    citekeys = _citekeys(lines, prose, latex)
    return Unit("section", start, prose, citekeys, _declaration(lines), _longest_run(paragraphs))


def units(text: str, kind: str, *, latex: bool = False) -> list[Unit]:
    """Code and LaTeX verbatim are blanked first, so a fenced example of the single-source marker
    declares nothing.
    """
    if kind not in KINDS:
        raise ValueError(f"Unknown unit kind {kind!r}; expected one of {sorted(KINDS)}.")
    # LaTeX pre-blanks verbatim only: Markdown's rules would read a backtick quote as code, and `%`
    # stays for `_declaration`'s markers.
    blanked = code_regions.blank_latex_verbatim(text) if latex else citation_gate._blank_code(text)
    lines = blanked.splitlines()
    if kind == "document":
        prose = _prose(lines)
        return [Unit("document", 1, prose, _citekeys(lines, prose, latex), _declaration(lines), 0)]
    if kind == "paragraph":
        found = (_paragraph(at, block, latex) for at, block in blocks(lines))
        return [unit for unit in found if unit is not None]
    # An underlined heading opens no unit.
    headings = {
        each.line for each in structure.read(blanked, latex=latex) if each.kind != "underlined"
    }
    return [_section(at, block, latex) for at, block in _sections(lines, headings)]
