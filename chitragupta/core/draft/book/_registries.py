"""Steps 2 and 3: the registry check, which only reports, and the registries and back-matter pages
the book prints.
"""

from pathlib import Path

from chitragupta.core.draft.book._context import Context, Outcome, Stop
from chitragupta.core.draft.registry import RegistryProblems
from chitragupta.core.draft.registry._commands import build_registry_build, build_registry_check

GLOSSARY, NOTATION, INDEX_TERMS, SOLUTIONS = (
    "glossary.tex",
    "notation.tex",
    "index-terms.json",
    "solutions.tex",
)


def check(ctx: Context) -> Outcome:
    payload = build_registry_check(str(ctx.book))
    found = [f"[{kind}] {message}" for kind, message in payload["findings"]]
    coverage = (
        f"read {len(payload['accepted'])} accepted unit(s), skipped {len(payload['skipped'])}"
    )
    if not found:
        return Outcome("ok", f"no findings; {coverage}")
    return Outcome("warn", f"{len(found)} finding(s); {coverage}", found)


def _targets(ctx: Context) -> dict[str, str]:
    def where(name: str, wanted: bool = True) -> str | None:
        return str(ctx.folder / name) if wanted else None

    found = {
        "glossary": where(GLOSSARY),
        "notation": where(NOTATION),
        "index": where(INDEX_TERMS, ctx.plan.has_index),
        "solutions": where(SOLUTIONS, ctx.plan.has_solutions_page),
    }
    return {key: value for key, value in found.items() if value}


def build_pages(ctx: Context) -> Outcome:
    ctx.folder.mkdir(parents=True, exist_ok=True)
    try:
        payload = build_registry_build(str(ctx.book), **_targets(ctx))
    except RegistryProblems as exc:
        lines = [f"[{kind}] {message}" for kind, message in exc.problems]
        raise Stop(f"{len(lines)} problem(s) stop the pages.", "chapters", lines) from exc
    index = payload["index"]
    if index and index["problems"]:
        raise Stop(
            "index.toml names terms the units do not define.",
            None,
            [f"[index] {problem}" for problem in index["problems"]],
        )
    ctx.index_terms = index is not None
    written = [Path(page["target"]).name for page in payload["pages"] if page["written"]]
    if index:
        written.append(Path(index["target"]).name)
    return Outcome(
        "ok", ", ".join(written) if written else "no generated page has anything to show"
    )
