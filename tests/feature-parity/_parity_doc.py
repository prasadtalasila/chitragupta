import textwrap
from collections.abc import Iterable, Mapping

from _parity_cases import JobCase, NoRoute
from _parity_census import label

from chitragupta.core.policy.rows import Row

HEADING = "## 🌐 Where each command lives in the webapp"
WRITES = {
    1: "nothing",
    2: "a regenerable output",
    3: "the corpus, as a job",
    4: "authored content, after a confirmation",
    "X": "--",
}
AT_ONCE = (
    "draft actions save",
    "draft actions delete",
    "draft preferences accept",
    "draft preferences decline",
    "draft preferences remove",
)


def _where(
    row: Row, routes: Mapping[int, list[str]], no_route: Mapping[int, NoRoute], found
) -> str:
    if row.number in routes:
        return ", ".join(f"`{route}`" for route in routes[row.number])
    entry = no_route[row.number]
    if entry.kind == "CLI_ONLY":
        return f"CLI only: {entry.reason}"
    if entry.kind == "SETUP_MODE":
        return f"setup mode only: {entry.reason}"
    if entry.kind == "AGENT":
        return f"agent only: {entry.reason}"
    if entry.kind == "POSTPONED":
        return f"not yet: {entry.reason} ({entry.issue})"
    if entry.kind == "FIELD":
        return f"sent as `{entry.reason}` in the route of `{label(found[entry.shows])}`"
    return f"shown as the confirmation of `{label(found[entry.shows])}`"


def render(table: Iterable[Row], cases: Iterable, jobs: Iterable[JobCase], no_route) -> str:
    found = {row.number: row for row in table}
    routes: dict[int, list[str]] = {}
    for case in [*cases, *jobs]:
        route = f"{case.method} {case.path}"
        if route not in routes.setdefault(case.row, []):
            routes[case.row].append(route)
    opening = (
        f"{len(routes)} of the {len(found)} commands and modes have a route in the webapp; "
        f"{len(found) - len(routes)} do not, and each line says why. A test renders this table "
        "from the parity census in `tests/feature-parity/`, and fails when the two differ. The "
        "page's buttons and the routes they post are listed in `frontend/src/workspace/catalogue.ts` "
        "(a draft's steps), `frontend/src/corpus/views.ts` (the Corpus screen), "
        "`frontend/src/book/rows.ts` and `frontend/src/actions/actions.ts` (the Book screen)."
    )
    lines = [
        HEADING,
        "",
        textwrap.fill(opening, 72, break_on_hyphens=False, break_long_words=False),
        "",
        "| Command | What it writes | In the webapp |",
        "| --- | --- | --- |",
    ]
    for number in sorted(found):
        row = found[number]
        where = _where(row, routes, no_route, found)
        writes = "authored content, at once" if label(row) in AT_ONCE else WRITES[row.tier]
        lines.append(f"| `{label(row)}` | {writes} | {where} |")
    return "\n".join(lines) + "\n"
