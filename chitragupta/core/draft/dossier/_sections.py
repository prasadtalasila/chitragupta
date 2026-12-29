"""Markdown/LaTeX heading parsing and the `Section` shape everything else in this package attributes
citekeys against.
"""

import re
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TypedDict

from chitragupta.core import events, failures, results
from chitragupta.core._journal_steps import write_draft_file
from chitragupta.core.draft.references_section import setext_rows
from chitragupta.core.markup import _pandoc_cites
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier import (
    SECTIONS_MD,
    _SECTIONS_TEMPLATE,
    DossierError,
    dossier_dir,
    draft_relpath,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Positional
from chitragupta.core.refusals import NotFound, UsageRefused

# Backticked or `@`-prefixed, starting with a letter, with at least one run of `_`/`:`/`-`
# separators. The run is `+` because BibTeX can collapse a hyphenated word into a doubled hyphen.
# No trailing year is required.
# This set is also differenced to find keys that *left* the ledger, where an invented key becomes a
# false broken citation; the separator requirement is the only thing holding that line.
_KEY = r"[A-Za-z][A-Za-z0-9]*(?:[_:-]+[A-Za-z0-9]+)+"


_CITEKEY_TOKEN = re.compile(rf"`({_KEY})`|@({_KEY})")


# Without the separator requirement, for reference-manager keys `_KEY` cannot see. Safe only
# because it is read alongside a *known* set of ledger citekeys, and only as an addition to the
# strict scan.
_LOOSE_KEY = _pandoc_cites.PANDOC_KEY

_LOOSE_CITEKEY_TOKEN = re.compile(rf"`({_LOOSE_KEY})`|@({_LOOSE_KEY})")


def _citekeys(text: str, known: "set[str] | None" = None) -> list[str]:
    """In order. Pass `known` (the ledger's citekeys) on any path that differences against that
    ledger. A union of both scans, never a filtered loose scan: the loose grammar reads a key
    followed by `.v2` as one token, which would lose the strict match inside it.
    """
    strict = [backticked or at_form for backticked, at_form in _CITEKEY_TOKEN.findall(text)]
    if known is None:
        return strict
    seen = set(strict)
    found = list(strict)
    for backticked, at_form in _LOOSE_CITEKEY_TOKEN.findall(text):
        token = backticked or at_form
        if token in known and token not in seen:
            seen.add(token)
            found.append(token)
    return found


@dataclass
class Section:
    title: str
    level: int
    start: int  # 1-indexed line of the heading itself
    end: int  # 1-indexed last line before the next heading

    @property
    def lines(self) -> int:
        return self.end - self.start + 1


# Not shared with citation_provenance.py's block regexes. The ATX closing `##` is stripped in
# `sections()`, not by a regex tail, which backtracks super-linearly.
_MD_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


_TEX_HEADING = re.compile(r"^\s*\\(chapter|(?:sub){0,2}section|paragraph)\*?\{(.*)$")


_TEX_LEVELS = {
    "chapter": 1,
    "section": 2,
    "subsection": 3,
    "subsubsection": 4,
    "paragraph": 5,
}


_VERBATIM_BEGIN = re.compile(r"\\begin\{(verbatim|lstlisting|minted|Verbatim)\*?\}")


_VERBATIM_END = re.compile(r"\\end\{(verbatim|lstlisting|minted|Verbatim)\*?\}")


def _braced(text: str) -> str:
    """Given everything after the `{`. Brace-balanced, not a regex: lazy matching truncates at a
    nested `}`, greedy runs into a trailing label. Escapes are consumed as a pair so an escaped
    brace doesn't open a group.
    """
    depth, out, index = 1, [], 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            out.append(text[index : index + 2])
            index += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                break
        out.append(char)
        index += 1
    return "".join(out)


def fence(mark: str | None, line: str) -> str | None:
    """The open fence's run of backticks or tildes after `line`, or None outside one. A fence closes
    only on a bare run of its own character at least as long, so a shorter fence inside it is code.
    """
    # Deferred: `core.draft.authorship` imports this package.
    from chitragupta.core.draft.authorship._units import _FENCE, _closes

    row = line.strip()
    if mark is not None:
        return None if _closes(row, mark) else mark
    opener = _FENCE.fullmatch(row)
    return opener.group(1) if opener else None


def _prose_lines(lines: list[str]) -> Iterator[tuple[int, str]]:
    """(line number, line), outside fenced code blocks and LaTeX verbatim environments."""
    mark = None
    in_verbatim = False
    for number, line in enumerate(lines, 1):
        was, mark = mark, fence(mark, line)
        if was is not None or mark is not None:
            continue
        if _VERBATIM_BEGIN.search(line):
            in_verbatim = True
        if _VERBATIM_END.search(line):
            in_verbatim = False
            continue
        if not in_verbatim:
            yield number, line


def sections(text: str) -> list[Section]:
    """Code is skipped first: a `# Step 1` comment inside a fenced block would otherwise be a
    heading.
    """
    lines = text.splitlines()
    setext = setext_rows(text)
    found: list[Section] = []

    for number, line in _prose_lines(lines):
        md = _MD_HEADING.match(line)
        if md:
            # `## Title ##` and `## Title` both yield "Title"; an interior `#` survives.
            title = md.group(2).strip().rstrip("#").rstrip()
            found.append(Section(title, len(md.group(1)), number, number))
            continue
        tex = _TEX_HEADING.match(line)
        if tex:
            found.append(
                Section(
                    _braced(tex.group(2)).strip(),
                    _TEX_LEVELS.get(tex.group(1), 2),
                    number,
                    number,
                )
            )
            continue
        if number - 1 in setext:
            found.append(Section(line.strip(), setext[number - 1], number, number))

    for current, following in zip(found, found[1:]):
        current.end = following.start - 1
    if found:
        found[-1].end = len(lines)
    return found


def attribute_citekeys(
    text: str, *, latex: bool = False
) -> tuple[list[tuple[Section, list[str]]], list[str]]:
    """Also returns the keys cited before the first heading: attributing one to a section that does
    not contain it would mislead a reviser.
    """
    outline = sections(text)
    per_section: list[tuple[Section, list[str]]] = [(section, []) for section in outline]
    unattributed: list[str] = []
    # LaTeX-aware blanking, or a citation between LaTeX quotes silently vanishes.
    for line, citekey in citation_gate.extract_citekeys(text, latex=latex):
        for section, keys in per_section:
            if section.start <= line <= section.end:
                if citekey not in keys:
                    keys.append(citekey)
                break
        else:
            if citekey not in unattributed:
                unattributed.append(citekey)
    return per_section, unattributed


def sections_markdown(text: str, *, latex: bool = False) -> str:
    """Deterministic, so it is regenerated rather than maintained. A pipe in a heading is escaped so
    the round trip returns the heading as written.
    """
    per_section, _ = attribute_citekeys(text, latex=latex)
    rows = "".join(
        f"| {section.title.replace('|', r'\|')} | {', '.join(f'`{key}`' for key in keys)} |\n"
        for section, keys in per_section
    )
    return _SECTIONS_TEMPLATE + rows


class SectionEntry(TypedDict):
    title: str
    level: int
    start: int
    end: int
    lines: int


class RecordedSection(TypedDict):
    title: str
    # What `brief --section` cannot give of it; null when it gives all.
    note: str | None


class DossierSectionsPayload(Envelope, results.Noted):
    draft: str
    citekeys: bool
    sections: list[SectionEntry]
    table: str | None
    written: str | None
    unattributed: list[str]
    # What sections.md holds, whose names are the ones `brief --section` finds: the draft's headings
    # may have changed since.
    recorded: list[RecordedSection]


SECTIONS = Invocation(
    "draft dossier sections",
    Positional("draft", kind="path"),
    Flag("citekeys", "--citekeys"),
    Flag("write", "--write"),
)


@results.command(SECTIONS)
def build_dossier_sections(
    draft: str, *, citekeys: bool = False, write: bool = False
) -> DossierSectionsPayload:
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No such draft: {path}")
    if write and not citekeys:
        # Writing the bare outline into sections.md would replace the citekey relation with a
        # heading list.
        raise UsageRefused("--write needs --citekeys.", exit_code=1)
    text = path.read_text(encoding="utf-8")
    if citekeys:
        return _sections_citekeys(path, text, write)
    return _sections_payload(path, sections(text))


def _recorded(draft: Path) -> list[RecordedSection]:
    # Deferred: `_brief` imports this module's names.
    from chitragupta.core.draft.dossier._brief import recorded_sections

    try:
        return recorded_sections(dossier_dir(draft))
    except DossierError:
        return []
    except (OSError, UnicodeDecodeError) as exc:
        events.note(str(failures.explained(exc) or exc))
        return []


def _sections_payload(
    draft: Path,
    outline: list[Section],
    table: str | None = None,
    written: str | None = None,
    unattributed: list[str] | None = None,
) -> DossierSectionsPayload:
    return DossierSectionsPayload(
        draft=draft_relpath(draft),
        citekeys=table is not None,
        sections=[SectionEntry(**asdict(section), lines=section.lines) for section in outline],
        table=table,
        written=written,
        unattributed=unattributed or [],
        recorded=_recorded(draft),
    )


def _sections_citekeys(draft: Path, text: str, write: bool) -> DossierSectionsPayload:
    """Refuses with no headings, so a piping caller hears about it rather than writing an empty
    file.
    """
    latex = citation_gate.is_latex(draft)
    per_section, unattributed = attribute_citekeys(text, latex=latex)
    if not per_section:
        raise NotFound(f"No headings in {draft_relpath(draft)}.")

    table = sections_markdown(text, latex=latex)
    written = None
    if write:
        target = dossier_dir(draft) / SECTIONS_MD
        if not target.parent.is_dir():
            raise NotFound(f"No dossier for {draft_relpath(draft)} -- run `init` first.")
        write_draft_file("The sections table", target, table)
        written = str(target)
    outline = [section for section, _ in per_section]
    return _sections_payload(draft, outline, table, written, unattributed)
