"""`dossier sections`, `outline` and `brief`'s text: a draft's headings,
its outline.md, and the kept evidence for one section."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_lines import Line, err, out, stdout_of
from chitragupta.core.draft.dossier._brief import DossierBriefPayload
from chitragupta.core.draft.dossier._outline import DossierOutlinePayload
from chitragupta.core.draft.dossier._sections import DossierSectionsPayload


def sections_lines(payload: DossierSectionsPayload) -> Iterator[Line]:
    if payload["citekeys"]:
        yield from _citekeys(payload)
        return
    if not payload["sections"]:
        yield out(f"No headings in {payload['draft']}.\n")
        return
    yield out(f"{payload['draft']}\n")
    for section in payload["sections"]:
        indent = "  " * (section["level"] - 1)
        span = f"{section['start']}-{section['end']}"
        yield out(f"  {span:>12}  ({section['lines']:>4} lines)  {indent}{section['title']}\n")
    yield out("\n  Read one section with offset=<start>, limit=<lines>; edit inside that\n")
    yield out("  range rather than rewriting the file.\n")


def _citekeys(payload: DossierSectionsPayload) -> Iterator[Line]:
    if payload["written"] is not None:
        count = len(payload["sections"])
        yield out(f"{payload['written']}: {count} section(s) from {payload['draft']}\n")
    else:
        yield out(payload["table"])
    if payload["unattributed"]:
        # Said out loud: a reviser reading only the table would never learn
        # of a citekey cited above the first heading.
        keys = ", ".join(f"`{key}`" for key in payload["unattributed"])
        yield err(f"Cited before the first heading, so in no section: {keys}\n")


def render_sections(payload: DossierSectionsPayload) -> str:
    return stdout_of(sections_lines(payload))


def outline_lines(payload: DossierOutlinePayload) -> Iterator[Line]:
    if payload["problems"]:
        for problem in payload["problems"]:
            yield err(f"[error] {problem['heading']!r}: {problem['problem']}\n")
        return
    if not payload["check"]:
        for section in payload["sections"]:
            yield out(f"## {section['heading']}\n")
            if section["brief"]:
                yield out(f"  brief: {section['brief']}\n")
            for claim in section["claims"]:
                yield out(f"  claim: {claim}\n")
            for query in section["queries"]:
                yield out(f"  query: {query}\n")
    count = len(payload["sections"])
    yield err(f"{count} section(s), 0 problem(s), {payload['outline']}.\n")


def render_outline(payload: DossierOutlinePayload) -> str:
    return stdout_of(outline_lines(payload))


def brief_lines(payload: DossierBriefPayload) -> Iterator[Line]:
    """Diagnostics on stderr, so stdout is only evidence."""
    label = payload["dossier"]
    if payload["section"]:
        label += f" -- section {payload['section']!r}"
    blocks, missing = payload["blocks"], payload["missing"]
    asked = len(blocks) + len(missing)
    yield err(f"# Kept evidence: {label}\n")
    yield err(f"#   {len(blocks)} of {asked} citekey(s) from {payload['evidence']}\n")
    if not payload["check"]:
        for entry in blocks:
            yield out(f"\n{entry['block']}")
    if missing:
        yield err(
            f"\n[warn] {len(missing)} citekey(s) have no block in "
            "evidence.md, so nothing here grounds them:\n"
        )
        for citekey in missing:
            yield err(f"    {citekey}\n")
        yield err(
            "  Either the run that found them never transcribed them -- in "
            "which case they are gone and have to be re-retrieved -- or they "
            "are misspelled here.\n"
        )
    elif not asked:
        # A row that assigns nothing: a plan gap, not a mistyped name.
        yield err(
            "\n[warn] That section is planned but has no citekeys assigned "
            "to it, so there is nothing to write from. Assign its evidence "
            "in sections.md, or don't dispatch a writer for it.\n"
        )


def render_brief(payload: DossierBriefPayload) -> str:
    return stdout_of(brief_lines(payload))
