"""Preparing a draft and the bibliography for `pandoc --citeproc`. Every fixup applies to temp
copies: the draft and the real `bibliography.bib` are never modified.
"""

import re
import unicodedata
from pathlib import Path

from chitragupta.core.draft import citation_gate
from chitragupta.core import config
from chitragupta.core.draft import references_section
from chitragupta.core.markup._shown import METADATA_BLOCK_RE

# C0 controls other than tab, newline and carriage return, plus DEL.
_UNSAFE_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _sanitize_for_latex(text: str) -> str:
    r"""Control characters are stripped and accents stored as one code point. NFC changes storage,
    never the letter. Not NFKC, which rewrites `m²`, `H₂O` and `µm`.
    """
    return _UNSAFE_CONTROL_RE.sub("", unicodedata.normalize("NFC", text))


def _alias_for(citekey: str) -> str:
    # pandoc's citation tokenizer truncates a citekey at "--", so each run is aliased to a single
    # hyphen plus markers. Every hyphen in a run is separated: replacing only "--" leaves a
    # 3-hyphen run still holding "--", and the source silently drops out.
    return re.sub(r"-{2,}", lambda m: "-" + "x2d-" * (len(m.group()) - 1), citekey)


def unaliased(alias: str) -> str:
    """For a message: the key as the `.bib` spells it."""
    return re.sub(r"(?<=-)x2d-", "-", alias)


def _safe_render_inputs(
    input_path: Path,
    bib_path: Path,
    tmp_dir: Path,
    text: str | None = None,
) -> tuple[Path, Path]:
    """`text` overrides the file's contents, so a caller's substitutions are not lost; the filename
    stays `input_path`'s for pandoc's errors. Returns the original paths when no fixup applies.
    """
    on_disk = input_path.read_text(encoding="utf-8")
    original = on_disk if text is None else text
    text = _sanitize_for_latex(_swap_manual_refs_for_citeproc(original))
    places = _double_hyphen_places(text, citation_gate.is_latex(input_path))
    if not places:
        # Against the disk, not `original`: a caller's figure substitutions already differ from the
        # file, and returning `input_path` would drop them.
        if text == on_disk:
            return input_path, bib_path
        safe_md = tmp_dir / input_path.name  # pragma: no cover-windows
        safe_md.write_text(text, encoding="utf-8")  # pragma: no cover-windows
        return safe_md, bib_path  # pragma: no cover-windows

    bib_text = bib_path.read_text(encoding="utf-8")
    for key in {place.citekey for place in places}:
        # Anchored on the entry header's trailing "," so aliasing a key does not also touch a
        # separate entry whose key extends it.
        bib_text = re.sub(
            r"(@\w+\{\s*)" + re.escape(key) + r"(\s*,)",
            r"\1" + _alias_for(key) + r"\2",
            bib_text,
            count=1,
        )
    for place in sorted(places, key=lambda place: place.start, reverse=True):
        key_at = place.end - len(place.citekey)
        text = text[:key_at] + _alias_for(place.citekey) + text[place.end :]

    safe_md = tmp_dir / input_path.name
    safe_bib = tmp_dir / bib_path.name
    safe_md.write_text(text, encoding="utf-8")
    safe_bib.write_text(bib_text, encoding="utf-8")
    return safe_md, safe_bib


def _double_hyphen_places(text: str, latex: bool) -> "list[citation_gate.CitationPlace]":
    """Only where the gate reads a Pandoc citation, so a key shown in code stays as written."""
    return [
        place
        for place in citation_gate.citation_places(text, latex=latex)
        if "--" in place.citekey and text[place.start : place.end].endswith("@" + place.citekey)
    ]


def drop_manual_refs(text: str) -> str:
    """For a fragment, whose citations go to the book's one bibliography. Temp copy only: editing
    the draft would mark every unit stale. `section_end` keeps a later appendix.
    """
    lines = text.splitlines(keepends=True)
    idx = references_section.section_start(lines)
    if idx is None:
        return text
    tail = "".join(lines[references_section.section_end(lines, idx) :])
    out = "".join(lines[:idx]).rstrip() + "\n"
    if tail.strip():
        out = out + "\n" + tail.lstrip("\n")
    return out


def aliased_bib_text(bib_text: str) -> str:
    """**Every** `--`-bearing citekey, not just one draft's: a book's `.bib` serves one bibtex pass
    over every separately rendered chapter.
    """
    return re.sub(
        r"(@\w+\{\s*)([^,\s]*--[^,\s]*)(\s*,)",
        lambda m: m.group(1) + _alias_for(m.group(2)) + m.group(3),
        bib_text,
    )


# Pandoc's idiom for "put the bibliography here".
_REFS_ANCHOR = "::: {#refs}\n:::\n"


def _swap_manual_refs_for_citeproc(text: str) -> str:
    """Only the entries are replaced: the heading stays because citeproc emits none. Temp copy only:
    the draft keeps its citekey-labelled entries, which the gate traces back to literal keys.
    """
    lines = text.splitlines(keepends=True)
    idx = references_section.section_start(lines)
    if idx is None:
        return text
    setext = not lines[idx].lstrip().startswith("#")
    heading = "".join(lines[idx : idx + 1 + setext]).rstrip("\n") + "\n"
    # A later appendix or acknowledgments section must reach pandoc too.
    tail = "".join(lines[references_section.section_end(lines, idx) :])
    out = "".join(lines[:idx]).rstrip() + f"\n\n{heading}\n{_REFS_ANCHOR}"
    if tail.strip():
        out = out.rstrip() + "\n\n" + tail.lstrip("\n")
    return out


_YAML_BLOCK_RE = METADATA_BLOCK_RE
_REFERENCES_KEY_RE = re.compile(r"^references[ \t]*:", re.M)
# A key with every line under it: indented, a `- ` item at the margin, or blank.
_DROPPED_KEY_RE = re.compile(
    r"^(?:references|bibliography)[ \t]*:.*\n(?:(?:[ \t]+.*|-(?:[ \t].*)?|[ \t]*)\n)*", re.M
)


def ignored_references(text: str) -> list[str]:
    """A note only: `bib_raw_tex_as_text.lua` does the dropping, and the md render reads the ledger.
    A block shown inside code is an example, not metadata.
    """
    prose = citation_gate._blank_code(text)
    if not any(_REFERENCES_KEY_RE.search(m.group(1)) for m in _YAML_BLOCK_RE.finditer(prose)):
        return []
    return [
        "the draft's `references:` block was ignored: entries come only from the project's "
        f"bibliography ({config.BIB_FILE_PATH})"
    ]


def without_references(text: str) -> str:
    """For the md render's output, which no citeproc reads: the two keys `ignored_references`
    reports leave every metadata block, the rest stays, and a block left empty goes whole.
    """
    prose = citation_gate._blank_code(text)
    for block in reversed(list(_YAML_BLOCK_RE.finditer(prose))):
        body = text[block.start(1) : block.end(1)]
        kept = _DROPPED_KEY_RE.sub("", body)
        if kept.strip():
            text = text[: block.start(1)] + kept + text[block.end(1) :]
        else:
            opening = prose.index("---", block.start())
            text = text[:opening] + text[block.end() :].lstrip("\n")
    return text
