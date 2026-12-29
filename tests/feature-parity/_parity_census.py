import ast
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

from _parity_cases import NO_ROUTE_KINDS, ONLY_KINDS, JobCase, NoRoute, Only
from fastapi.routing import APIRoute

from chitragupta.cli.param_spec import _parser
from chitragupta.core.policy import rows
from chitragupta.core.policy.rows import Row
from chitragupta.webapp import _jobs
from chitragupta.webapp._routes.jobs import (
    AssembleBody,
    EnrichBody,
    SyncBody,
    assemble_options,
    enrich_options,
    sync_options,
)

ISSUES = {1: "#1269", 2: "#1270", 3: "#1271", 4: "#1272"}
CASE_MODULES = "tests/feature-parity/_parity_cases_*.py"
EXCLUSIONS = "tests/feature-parity/_parity_exclusions.py"
JOBS = {
    "/api/corpus/sync": ("corpus sync", SyncBody, sync_options),
    "/api/enrich": ("enrich", EnrichBody, enrich_options),
    "/api/draft/book/assemble": ("draft book assemble", AssembleBody, assemble_options),
}
Route = tuple[str, str]


def _flag(name: str) -> str:
    return f"--{name.replace('_', '-')}"


def label(row: Row, table: Iterable[Row] = rows.ROWS) -> str:
    if row.flags:
        words = list(row.flags)
    elif row.base:
        words = [
            _flag(name)
            for other in table
            if other.verb == row.verb
            for name, state in other.when.items()
            if state is False
        ]
    else:
        words = [_flag(name) for name, state in row.when.items() if state is not False]
    return " ".join([row.verb, *words])


def app_routes(app) -> set[Route]:
    return {
        (method, route.path)
        for route in app.app.routes
        if isinstance(route, APIRoute) and route.path.startswith("/api/")
        for method in route.methods
    }


def unrowed_leaves(leaves: Iterable[str], table: Iterable[Row]) -> list[str]:
    verbs = {row.verb for row in table if row.base}
    return [
        f"`{leaf}` is a leaf of `chitragupta --help` with no row in chitragupta/core/policy/rows.py"
        for leaf in leaves
        if leaf not in verbs
    ]


def _unrouted(row: Row) -> str:
    return (
        f"row {row.number} `{label(row)}` (tier {row.tier}, {ISSUES.get(row.tier, 'no')}'s tier) "
        f"has no webapp route and no exclusion. Either add a route and a Case in "
        f"{CASE_MODULES}, or add the row to NO_ROUTE in {EXCLUSIONS} with its reason."
    )


def unaccounted_rows(
    table: Iterable[Row], routed: set[int], no_route: Mapping[int, NoRoute]
) -> list[str]:
    problems = []
    for row in table:
        if row.number in routed and row.number in no_route:
            problems.append(f"row {row.number} has a route now: remove it from NO_ROUTE")
        elif row.number not in routed and row.number not in no_route:
            problems.append(_unrouted(row))
    return problems


WRITE_VIEWS = (
    Path(__file__).resolve().parents[2] / "assets" / "schemas" / "webapp" / "write-views.json"
)


def _route_fields(verb: str) -> set[str]:
    views = json.loads(WRITE_VIEWS.read_text("utf-8"))
    return {name for view in views if view["leaf"] == verb for name in view["fields"]}


def _routed_tier_4(row: Row | None, routed) -> bool:
    return row is not None and row.tier == 4 and row.number in routed


def _entry_problems(number: int, entry: NoRoute, found: Mapping[int, Row], routed) -> list[str]:
    row = found.get(number)
    if row is None:
        return [f"row {number} is not in rows.py"]
    problems = [] if entry.reason.strip() else [f"row {number} gives no reason"]
    if entry.kind not in NO_ROUTE_KINDS:
        problems.append(f"row {number} has the unknown kind {entry.kind}")
    if entry.kind == "CLI_ONLY" and row.tier != "X":
        problems.append(f"row {number} is CLI_ONLY but is tier {row.tier}, not X")
    if entry.kind == "SETUP_MODE" and not row.read:
        problems.append(f"row {number} is SETUP_MODE but is not a read")
    if entry.kind == "AGENT" and (row.tier != 4 or entry.proof is None):
        problems.append(f"row {number} is AGENT but is tier {row.tier} or names no proof")
    if entry.kind == "POSTPONED" and not re.fullmatch(r"#\d+", entry.issue or ""):
        problems.append(f"row {number} is POSTPONED with no issue (`#N`)")
    if entry.kind == "FIELD" and not _routed_tier_4(found.get(entry.shows or 0), routed):
        problems.append(f"row {number} is a field of row {entry.shows}, not a routed tier-4 row")
    target = found.get(entry.shows or 0)
    if entry.kind == "FIELD" and target and entry.reason not in _route_fields(target.verb):
        problems.append(f"row {number} names {entry.reason}, which row {entry.shows}'s route lacks")
    if entry.kind == "PREVIEW":
        shown = found.get(entry.shows or 0)
        if row.tier != 1 or shown is None or shown.tier != 4 or shown.number not in routed:
            problems.append(f"row {number} shows row {entry.shows}, not a routed tier-4 row")
    return problems


def bad_exclusions(
    table: Iterable[Row], no_route: Mapping[int, NoRoute], routed: set[int]
) -> list[str]:
    found = {row.number: row for row in table}
    problems = [
        problem
        for number, entry in no_route.items()
        for problem in _entry_problems(number, entry, found, routed)
    ]
    problems += [
        f"row {row.number} is tier X and must be CLI_ONLY"
        for row in found.values()
        if row.tier == "X" and getattr(no_route.get(row.number), "kind", None) != "CLI_ONLY"
    ]
    return problems


def missing_routes(cases: Iterable, app: set[Route], table: Iterable[Row]) -> list[str]:
    numbers = {row.number for row in table}
    problems = []
    for case in cases:
        if (case.method, case.path) not in app:
            route = f"{case.method} {case.path}"
            problems.append(f"{case.row}: {route}, which a case names, is not a route of the app")
        if case.row not in numbers:
            problems.append(f"{case.row}: names row {case.row}, which rows.py does not hold")
    return problems


def unaccounted_routes(
    app: set[Route], served: set[Route], only: Mapping[Route, Only]
) -> list[str]:
    problems = [
        f"{method} {path} serves no row and is not in WEBAPP_ONLY. Either give it a Case in "
        f"{CASE_MODULES}, or name it in WEBAPP_ONLY in {EXCLUSIONS} with its kind and reason."
        for method, path in sorted(app - served - set(only))
    ]
    for (method, path), entry in only.items():
        if (method, path) not in app:
            problems.append(f"{method} {path} is in WEBAPP_ONLY but is not a route of the app")
        if (method, path) in served:
            problems.append(f"{method} {path} serves a row: remove it from WEBAPP_ONLY")
        if entry.kind not in ONLY_KINDS:
            problems.append(
                f"{method} {path} has the kind {entry.kind}, not SESSION, SUPPORT or EDITOR"
            )
        if not entry.reason.strip():
            problems.append(f"{method} {path} gives no reason")
    return problems


def _defines(path: Path, name: str) -> bool:
    if not path.is_file():
        return False
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return any(isinstance(node, ast.FunctionDef) and node.name == name for node in tree.body)


def bad_proofs(only: Mapping[Route, Only], root: Path) -> list[str]:
    problems = []
    for (method, path), entry in only.items():
        if entry.proof is None:
            continue
        file, _, name = entry.proof.partition("::")
        if not _defines(root / file, name):
            problems.append(f"{method} {path}: its proof {entry.proof} does not exist")
    return problems


def bad_agent_proofs(no_route: Mapping[int, NoRoute], root: Path) -> list[str]:
    problems = []
    for number, entry in no_route.items():
        if entry.kind != "AGENT" or entry.proof is None:
            continue
        file, _, name = entry.proof.partition("::")
        if not _defines(root / file, name):
            problems.append(f"row {number}: its proof {entry.proof} does not exist")
    return problems


def _selected(case: JobCase) -> tuple[int, ...]:
    verb, body, options = JOBS[case.path]
    argv = _jobs.command_for(verb, options(body.model_validate(case.body)))
    words = argv[3 + len(_jobs.ENTRIES[verb]) :]
    parsed = _parser(verb.split()).parse_args(words)
    return tuple(row.number for row in rows.matching(verb, vars(parsed)))


def job_problems(cases: Iterable[JobCase]) -> list[str]:
    problems = []
    for case in cases:
        selected = _selected(case)
        if case.row not in selected or any(
            rows.BY_NUMBER[n].flags for n in selected if n != case.row
        ):
            problems.append(
                f"{case.row}: {case.method} {case.path}'s command selects rows "
                f"{list(selected)}, not row {case.row} alone"
            )
    return problems
