"""Builds a "## References" section for a draft's Markdown source, from the ledger only, never
`bibliography.bib`.

Lists only citekeys the draft already cites, found with `citation_gate`'s own extraction, so it can
never introduce one. Numbered by first appearance, as citeproc does, so the list and the PDF agree
on [1]. Each entry ends in its citekey in a code span, which the gate blanks, so listing a key never
looks like citing it.
"""

from pathlib import Path
from typing import NamedTuple

from chitragupta.core.draft import citation_gate
from chitragupta.core import config, results
from chitragupta.core._journal_steps import write_draft_file
from chitragupta.core.config_path import require_files
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.corpus import ledger
from chitragupta.core.reference_entries import entries
from chitragupta.core.draft.references_renumber import renumber
from chitragupta.core.references_section import heading_text, section_end, section_start
from chitragupta.core.refusals import NotFound, UsageRefused


def used_citekeys(text: str, *, latex: bool = False) -> list[str]:
    """Deduped, in order of first appearance, the order citeproc numbers by."""
    seen: dict[str, None] = {}
    for _, key in citation_gate.extract_citekeys(text, latex=latex):
        seen.setdefault(key, None)
    return list(seen)


def build_section(
    citekeys: list[str], con, heading: str = "References", label_citekeys: bool = True
) -> str:
    """`label_citekeys` appends each key in a code span; the numbered copy turns it off."""
    built = entries(citekeys, con)
    lines = [f"## {heading}", ""]
    for number, key in enumerate(citekeys, start=1):
        entry = built[key]
        lines.append(f"[{number}] {entry} `{key}`" if label_citekeys else f"[{number}] {entry}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def numbered_markdown(text: str, con, heading: str | None = None) -> str:
    """A derived copy, never the draft, which the gate could then no longer check. An existing
    References section is rebuilt from the ledger under the draft's own heading text.
    """
    keys = used_citekeys(text)
    # A draft with no citations comes back unchanged, so a hand-written "References" of URLs is not
    # silently deleted.
    if not keys:
        return text

    lines = text.splitlines(keepends=True)
    index = section_start(lines)
    tail = ""
    if index is not None:
        if heading is None:
            heading = heading_text(lines[index])
        # Only the References section is dropped, not an appendix after it.
        tail = "".join(lines[section_end(lines, index) :])
        text = "".join(lines[:index]).rstrip() + "\n"

    numbering = {key: number for number, key in enumerate(keys, start=1)}
    body = renumber(text, numbering)
    section = build_section(keys, con, heading or "References", label_citekeys=False)
    result = body.rstrip() + "\n\n" + section
    if tail.strip():
        result = result.rstrip() + "\n\n" + renumber(tail, numbering).lstrip("\n")
    return result


def write_numbered(path: Path, out_dir: Path, text: str | None = None) -> Path:
    """`text` lets a caller pass a figure-substituted copy instead of the draft on disk."""
    if text is None:
        text = path.read_text(encoding="utf-8")
    # A draft citing nothing never opens the ledger, so it renders unsynced.
    rendered = text
    if used_citekeys(text):
        with ledger.reading() as con:
            rendered = numbered_markdown(text, con)

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{path.stem}.md"
    out_path.write_text(rendered, encoding="utf-8")
    return out_path


class ReferencesPayload(Envelope, results.Noted):
    path: str
    citekeys: list[str]  # in citeproc's order; none means nothing was written
    said: str


INVOCATION = Invocation(
    "draft references",
    Positional("draft", kind="path"),
    Option("heading", "--heading", default="References"),
)


class Plan(NamedTuple):
    path: Path
    citekeys: list[str]  # none: `text` is the draft unchanged
    text: str
    replaces: str | None  # the present section's heading line, as the draft writes it


def plan_references(draft: str, heading: str) -> Plan:
    """Raises `NotFound` with exit code 2 when `draft` names no file, `UsageRefused` for a `.tex`
    draft, and `MissingCitekey` for a cited key the ledger lacks.
    """
    require_files("references", [draft])
    path = config.require_inside_content(Path(draft))
    if citation_gate.is_latex(path):
        raise UsageRefused(
            f"{path} is a LaTeX draft: `draft references` writes a Markdown section, and the "
            "document that inputs a LaTeX draft owns its bibliography."
        )
    text = path.read_text(encoding="utf-8")
    keys = used_citekeys(text)
    if not keys:
        return Plan(path, [], text, None)

    with ledger.reading() as con:
        section = build_section(keys, con, heading)

    lines = text.splitlines(keepends=True)
    idx = section_start(lines)
    if idx is None:
        head, tail = text, ""
    else:
        # Only the old References section is replaced; an appendix after it must survive.
        head = "".join(lines[:idx])
        tail = "".join(lines[section_end(lines, idx) :])
    new_text = head.rstrip() + "\n\n" + section.rstrip() + "\n"
    if tail.strip():
        new_text = new_text.rstrip() + "\n\n" + tail.lstrip("\n")
    return Plan(path, keys, new_text, None if idx is None else lines[idx].strip())


def papers_cited(citekeys: list[str]) -> str:
    return "the one paper" if len(citekeys) == 1 else f"the {len(citekeys)} papers"


NOTHING_CITED = "The draft cites no paper, so no references were written."


@results.command(INVOCATION)
def build_references(draft: str, heading: str = "References") -> ReferencesPayload:
    try:
        path, keys, text, _ = plan_references(draft, heading)
    except KeyError as exc:
        raise NotFound(str(exc)) from exc
    if not keys:
        return ReferencesPayload(path=str(path), citekeys=[], said=NOTHING_CITED)
    write_draft_file("The references section", path, text)
    said = f"Wrote the section {heading}. It lists {papers_cited(keys)} the draft cites."
    return ReferencesPayload(path=str(path), citekeys=keys, said=said)
