"""Builds a "## References" section for a draft's Markdown source, from the ledger only, never
`bibliography.bib`.

Lists only citekeys the draft already cites, found with `citation_gate`'s own extraction, so it can
never introduce one. Numbered by first appearance, as citeproc does, so the list and the PDF agree
on [1]. Each entry ends in its citekey in a code span, which the gate blanks, so listing a key never
looks like citing it.
"""

import re
import unicodedata
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.draft import citation_gate
from chitragupta.core import config, results
from chitragupta.core.journal import write_unchanged
from chitragupta.core.config_path import require_files
from chitragupta.core.envelope import Envelope
from chitragupta.core.failures import decoded
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.corpus import ledger
from chitragupta.core.reference_entries import entries
from chitragupta.core.draft.references_renumber import renumber
from chitragupta.core.draft.references_section import (
    heading_rows,
    heading_text,
    section_end,
    section_start,
)
from chitragupta.core.markup.structure import is_reference_title, plain_title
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
    lines = text.splitlines(keepends=True)
    index = section_start(lines)
    end = len(lines) if index is None else section_end(lines, index)
    # A key only the old section cites goes with it.
    keys = used_citekeys("".join(lines[:index]) + "\n" + "".join(lines[end:]))
    # A draft with no citations comes back unchanged, so a hand-written "References" of URLs is not
    # silently deleted.
    if not keys:
        return text

    tail = ""
    if index is not None:
        if heading is None:
            heading = heading_text(lines[index])
        # Only the References section is dropped, not an appendix after it.
        tail = "".join(lines[end:])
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
    held: bytes
    citekeys: list[str]  # none: nothing is written
    heading: str
    data: bytes
    replaces: str | None  # the present section's heading line, as the draft writes it
    namesake: bool  # an ordinary section of this name stays beside the one written
    more: int  # reference sections after the first, which stay
    cites: str  # what it cites when `citekeys` is empty

    @property
    def text(self) -> str:
        return self.data.decode("utf-8")


def check_heading(heading: str) -> str:
    if any(unicodedata.category(char) in ("Cc", "Zl", "Zp") for char in heading):
        raise UsageRefused(
            "The heading must be one line, with no line break or other control character."
        )
    if not heading.strip():
        raise UsageRefused("The heading is blank: give it a word, such as References.")
    return heading.strip()


def plan_references(draft: str, heading: str) -> Plan:
    """Raises `NotFound` with exit code 2 when `draft` names no file, `UsageRefused` for a `.tex`
    draft or a heading that is not one line of words, and `MissingCitekey` for a cited key the
    ledger lacks.
    """
    require_files("references", [draft])
    path = config.require_inside_content(Path(draft))
    if citation_gate.is_latex(path):
        raise UsageRefused(
            f"{path} is a LaTeX draft: `draft references` writes a Markdown section, and the "
            "document that inputs a LaTeX draft owns its bibliography."
        )
    heading = check_heading(heading)
    held = path.read_bytes()
    # Split with its own line endings, and read without them: the lines are the same ones.
    raw = decoded(held, path).splitlines(keepends=True)
    lines = [re.sub(r"\r\n?$", "\n", line) for line in raw]
    start = section_start(lines)
    first = len(raw) if start is None else start
    end = len(raw) if start is None else section_end(lines, start)
    # A key only the replaced section cites goes with it.
    keys = used_citekeys("".join(lines[:first]) + "\n" + "".join(lines[end:]))
    rest = [heading_text(lines[row]) for row in heading_rows(lines) if not first <= row < end]
    more = sum(map(is_reference_title, rest))
    listed = not keys and bool(used_citekeys("".join(lines)))
    names = [plain_title(title) for title in rest if not is_reference_title(title)]
    data = _written(raw, (first, end), keys, heading) if keys else held
    replaces = None if start is None else lines[start].strip()
    namesake = plain_title(heading) in names
    cites = LISTED_ONLY if listed else "no paper"
    return Plan(path, held, keys, heading, data, replaces, namesake, more, cites)


def _written(raw: list[str], replaced: tuple[int, int], keys: list[str], heading: str) -> bytes:
    with ledger.reading() as con:
        section = build_section(keys, con, heading)
    ending = "\r\n" if any(line.endswith("\r\n") for line in raw) else "\n"
    section = section.rstrip().replace("\n", ending)
    before, after = raw[: replaced[0]], _after(raw[replaced[1] :], ending)
    head = "".join(before).rstrip()
    above = [head, ending * 2] if head else []
    return "".join([*above, section, ending, *after]).encode("utf-8")


def _after(raw: list[str], ending: str) -> list[str]:
    """Only the References section is replaced: an appendix after it must survive."""
    tail = "".join(raw).lstrip("\r\n")
    return [ending, tail] if tail.strip() else []


def papers_cited(citekeys: list[str]) -> str:
    return "the one paper" if len(citekeys) == 1 else f"the {len(citekeys)} papers"


LISTED_ONLY = "no paper outside its reference section"


@results.command(INVOCATION)
def build_references(draft: str, heading: str = "References") -> ReferencesPayload:
    try:
        plan = plan_references(draft, heading)
    except KeyError as exc:
        raise NotFound(exc.args[0]) from exc
    path, keys = str(plan.path), plan.citekeys
    if not keys:
        said = f"The draft cites {plan.cites}, so no references were written."
        return ReferencesPayload(path=path, citekeys=[], said=said)
    write_unchanged("The references section", plan.path, plan.held, plan.data)
    said = f"Wrote the section {plan.heading}. It lists {papers_cited(keys)} the draft cites."
    return ReferencesPayload(path=path, citekeys=keys, said=said)
