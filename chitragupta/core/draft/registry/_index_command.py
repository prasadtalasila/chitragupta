"""`registry build --index` and `registry index`: the book index's two
commands (#1168)."""

import subprocess
from pathlib import Path
from typing import TypedDict

from chitragupta.core import events, results
from chitragupta.core.draft import spec
from chitragupta.core.draft.registry import (
    RegistryProblems,
    _index_finish,
    _index_report,
    _index_terms,
    _index_toml,
    _pages,
)
from chitragupta.core.draft.registry import build, registry_dir
from chitragupta.core.draft.render_output._errors import ConversionError
from chitragupta.core.draft.render_output._markdown_to_latex import markdown_to_latex
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional

# `index.toml`'s warnings leave before the report is written.
WARNINGS = "registry_index_warnings"


class IndexTerms(TypedDict):
    target: str
    name: str
    problems: list[str]


class RegistryIndexPayload(Envelope, results.Noted):
    entries: int
    findings: int
    report: str
    warnings: list[str]


def write_index(book, built: dict, target: Path) -> IndexTerms:
    """`index-terms.json`, or problems and nothing written (#1168): a
    nonexistent term in `index.toml` would index something unintended."""
    doc, problems = _index_toml.read(spec.spec_dir(book))
    data: dict = {}
    if not problems:
        # The Glossary page's `_linked`, so index and page cannot disagree.
        data, problems = _index_terms.table(
            built["terms"], _pages._linked(built), built["accepted"], doc
        )
    if not problems:
        _pages.write(target, _index_terms.dumps(data))
    return IndexTerms(target=str(target), name=target.name, problems=problems)


INDEX = Invocation(
    "draft registry index", Positional("book", kind="path"), Option("idx", "--idx", kind="path")
)


@results.command(INDEX)
def build_registry_index(book: str, idx: str) -> RegistryIndexPayload:
    """The book's index from its typeset `.idx` (#1168): `book.ind`, or a
    refusal that writes neither it nor the report. Front and back matter
    are not indexed."""
    built = build(book)
    units = [unit for unit in built["accepted"] if unit not in built["unnumbered"]]
    try:
        result = _index_finish.finish(Path(idx), units, markdown_to_latex)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ConversionError(str(exc)) from exc
    if result.problems:
        raise RegistryProblems(
            [("index", problem) for problem in result.problems],
            f"{len(result.problems)} problem(s); no index written.",
        )
    doc, warnings = _index_toml.read(spec.spec_dir(book))
    events.emit({"kind": WARNINGS, "warnings": warnings})
    found = _index_report.findings(result.data, result.sidecars, doc, units, result.dangling)
    report, _ = _index_report.write(
        registry_dir(book), result.data, result.sidecars, found, result.entries
    )
    return RegistryIndexPayload(
        entries=result.entries, findings=len(found), report=str(report), warnings=warnings
    )
