"""Markdown/LaTeX heading parsing and the `Section` shape everything else in this package attributes
citekeys against.
"""

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TypedDict

from chitragupta.core import events, failures, results
from chitragupta.core.journal import write_draft_file
from chitragupta.core.markup import _pandoc_cites
from chitragupta.core.markup.structure import read
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier_files import (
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


def sections(text: str, *, latex: bool = False) -> list[Section]:
    """`latex` as `citation_gate.is_latex` says, or a quotation between LaTeX's backticks reads as
    code and hides a heading.
    """
    found = [
        Section(each.title, each.level, each.line, each.line) for each in read(text, latex=latex)
    ]
    for current, following in zip(found, found[1:]):
        current.end = following.start - 1
    if found:
        found[-1].end = len(text.splitlines())
    return found


def attribute_citekeys(
    text: str, *, latex: bool = False
) -> tuple[list[tuple[Section, list[str]]], list[str]]:
    """Also returns the keys cited before the first heading: attributing one to a section that does
    not contain it would mislead a reviser.
    """
    outline = sections(text, latex=latex)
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
    return _sections_payload(path, sections(text, latex=citation_gate.is_latex(path)))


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
