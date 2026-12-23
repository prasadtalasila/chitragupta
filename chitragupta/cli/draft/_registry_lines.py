"""`draft registry`'s text: each mode's lines, from its payload alone."""

from collections.abc import Iterator, Mapping
from typing import Any

from chitragupta.cli.draft._dossier_lines import Line, err, out, stdout_of
from chitragupta.core.draft.registry._commands import (
    RegistryBuildPayload,
    RegistryCheckPayload,
    RegistryExcerptPayload,
)
from chitragupta.core.draft.registry._index_command import RegistryIndexPayload
from chitragupta.core.draft.registry._index_report import summary
from chitragupta.core.draft.registry._markdown import coverage, meaning_cell


def written_lines(written: Mapping[str, Any]) -> Iterator[Line]:
    for path in written["written"]:
        yield out(f"Wrote {path}.\n")
    yield out(f"  {coverage(written['accepted'], written['skipped'])}\n")


def index_terms_lines(event: Mapping[str, Any]) -> Iterator[Line]:
    index = event["index"]
    if not index["problems"]:
        yield out(f"Wrote {index['target']}.\n")
        return
    for problem in index["problems"]:
        yield err(f"  [index] {problem}\n")
    count = len(index["problems"])
    yield err(f"\n  {count} problem(s) in index.toml; no {index['name']} written.\n")


def page_lines(event: Mapping[str, Any]) -> Iterator[Line]:
    page = event["page"]
    if page["written"]:
        yield out(f"Wrote {page['target']}.\n")
    else:
        yield out(
            f"  No {page['what']} entries in the accepted units; {page['target']} not written, "
            "and any earlier copy removed.\n"
        )


def build_lines(payload: RegistryBuildPayload) -> Iterator[Line]:
    yield from written_lines(payload)
    if payload["index"] is not None:
        yield from index_terms_lines(payload)
    for page in payload["pages"]:
        yield from page_lines({"page": page})


def render_build(payload: RegistryBuildPayload) -> str:
    return stdout_of(build_lines(payload))


def warning_lines(event: Mapping[str, Any]) -> Iterator[Line]:
    for warning in event["warnings"]:
        yield err(f"  [index] warning: {warning}\n")


def summary_lines(payload: RegistryIndexPayload) -> Iterator[Line]:
    yield out(f"{summary(payload['entries'], payload['findings'], payload['report'])}\n")


def render_index(payload: RegistryIndexPayload) -> str:
    return stdout_of([*warning_lines(payload), *summary_lines(payload)])


def check_lines(payload: RegistryCheckPayload) -> Iterator[Line]:
    yield out("Consistency check -- evidence for a judgement, not a verdict.\n")
    yield out(f"  {coverage(payload['accepted'], payload['skipped'])}\n")
    if not payload["findings"]:
        yield out("  no findings.\n")
        return
    for kind, message in payload["findings"]:
        yield out(f"  [{kind}] {message}\n")
    yield out(f"\n  {len(payload['findings'])} finding(s). Nothing here blocks anything.\n")


def render_check(payload: RegistryCheckPayload) -> str:
    return stdout_of(check_lines(payload))


def excerpt_lines(payload: RegistryExcerptPayload) -> Iterator[Line]:
    yield out(f"# What the rest of {payload['book']} already settled\n")
    yield out("\n## Terminology already defined elsewhere\n\n")
    for row in payload["terms"]:
        yield out(f"- **{row['term']}** (in {row['unit']}) -- {row['definition']}\n")
    if not payload["terms"]:
        yield out("- nothing yet.\n")
    yield out("\n## Symbols already settled elsewhere\n\n")
    for row in payload["symbols"]:
        yield out(f"- `{row['symbol']}` (in {row['unit']}) -- {meaning_cell(row)}\n")
    if not payload["symbols"]:
        yield out("- nothing yet.\n")
    yield out("\n## Ids this unit may point at\n\n")
    yield out("\n".join(f"- {anchor}" for anchor in payload["anchors"]) + "\n")


def render_excerpt(payload: RegistryExcerptPayload) -> str:
    return stdout_of(excerpt_lines(payload))
