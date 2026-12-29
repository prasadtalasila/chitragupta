import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PACKAGE = REPO_ROOT / "chitragupta"
CORPUS = PACKAGE / "core" / "corpus"
ENRICH = "chitragupta.core.corpus.enrich."
ENRICH_FRONT_END = PACKAGE / "cli" / "enrich.py"


def _imported_modules(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def _modules(root: Path) -> list[Path]:
    found = sorted(root.rglob("*.py"))
    assert found, f"no Python modules under {root}"
    return found


def test_no_module_outside_enrich_imports_a_private_enrich_module():
    enrich = CORPUS / "enrich"
    offenders = sorted(
        f"{path.relative_to(REPO_ROOT)}: {name}"
        for path in _modules(PACKAGE)
        if enrich not in path.parents and path != ENRICH_FRONT_END
        for name in _imported_modules(path)
        if name.startswith(ENRICH) and name.removeprefix(ENRICH).startswith("_")
    )
    assert not offenders, (
        "a module outside chitragupta/core/corpus/enrich/ imports one of its private modules; "
        f"reach it through a public name instead: {offenders}"
    )


def test_discover_does_not_import_the_drafting_layers_references():
    offenders = sorted(
        str(path.relative_to(REPO_ROOT))
        for path in _modules(CORPUS / "discover")
        if "chitragupta.core.draft.references" in _imported_modules(path)
    )
    assert not offenders, (
        "discover is a corpus-layer command; format entries through "
        f"chitragupta.core.reference_entries, not chitragupta.core.draft.references: {offenders}"
    )


def _imports_under(package: str, forbidden: str) -> list[str]:
    return sorted(
        f"{path.relative_to(REPO_ROOT)}: {name}"
        for path in _modules(PACKAGE / "core" / package)
        for name in _imported_modules(path)
        if name == forbidden or name.startswith(f"{forbidden}.")
    )


def test_figure_does_not_import_the_review_layer():
    offenders = _imports_under("figure", "chitragupta.core.review")
    assert not offenders, (
        "drawing a figure does not depend on reviewing one; what both need belongs in "
        f"chitragupta/core/tikz/: {offenders}"
    )


def test_tikz_imports_neither_figure_nor_review():
    offenders = _imports_under("tikz", "chitragupta.core.figure") + _imports_under(
        "tikz", "chitragupta.core.review"
    )
    assert not offenders, (
        f"core/tikz serves core/figure and core/review, so it imports neither: {offenders}"
    )
