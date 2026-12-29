import ast
import re
from pathlib import Path

import pytest

from tests.test_import_direction_scan import imports

REPO_ROOT = Path(__file__).resolve().parent.parent
PACKAGE = REPO_ROOT / "chitragupta"
CORPUS = PACKAGE / "core" / "corpus"
ENRICH = "chitragupta.core.corpus.enrich."
ENRICH_FRONT_END = PACKAGE / "cli" / "enrich.py"
UPPER_LAYERS = ("chitragupta.core.draft.", "chitragupta.core.review.")
LOWER_PACKAGES = ("corpus", "journal", "markup", "overlap", "profile")
VERDICTS = "chitragupta/core/verdicts.py"
MODULE_NAME = re.compile(r"(chitragupta(?:\.\w+)+)(?::\w+)?")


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


@pytest.mark.parametrize(
    "package",
    [
        "draft.dossier.archive",
        "draft.dossier.discover",
        "draft.style",
        "journal",
        "overlap",
        "profile",
        "review.citation_coverage",
        "review.feedback",
        "review.reader",
        "review.results_view",
        "review.verbatim_digest",
    ],
)
def test_no_module_outside_a_core_package_imports_its_private_modules(package):
    root = PACKAGE.joinpath("core", *package.split("."))
    private = {
        f"chitragupta.core.{package}.{path.stem}"
        for path in root.glob("_*.py")
        if path.stem != "__init__"
    }
    assert private
    offenders = sorted(
        f"{path.relative_to(REPO_ROOT)}: {name}"
        for path in _modules(PACKAGE)
        if root not in path.parents
        for name in _imported_modules(path) & private
    )
    assert not offenders, (
        f"a module outside chitragupta.core.{package} imports one of its private modules; export "
        f"the name from the package's __init__.py instead: {offenders}"
    )


def _string_names(tree: ast.Module) -> set[str]:
    return {
        match.group(1)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        if (match := MODULE_NAME.fullmatch(node.value))
    }


def _upward(source: str, path: str) -> set[str]:
    tree = ast.parse(source)
    named = {name for name, _in_function in imports(tree, path)}
    if path != VERDICTS:
        named |= _string_names(tree)
    return {name for name in named if f"{name}.".startswith(UPPER_LAYERS)}


def test_nothing_below_the_drafting_and_review_layers_names_one_of_them():
    core = PACKAGE / "core"
    paths = [path for name in LOWER_PACKAGES for path in _modules(core / name)]
    paths += sorted(core.glob("*.py"))
    sources = {
        path.relative_to(REPO_ROOT).as_posix(): path.read_text(encoding="utf-8") for path in paths
    }
    assert VERDICTS in sources
    offenders = {
        path: sorted(found) for path, source in sources.items() if (found := _upward(source, path))
    }
    assert not offenders, (
        "a module below the drafting and review layers names one of them; move the part it needs "
        f"down instead: {offenders}"
    )


def _beyond_leaves(source: str, path: str) -> set[str]:
    core = PACKAGE / "core"
    named = {name for name, _in_function in imports(ast.parse(source), path)}
    return {
        name
        for name in named
        if name.startswith("chitragupta.core.")
        and not name.startswith("chitragupta.core.profile")
        and not (core / f"{name.split('.')[2]}.py").is_file()
    }


def test_profile_imports_only_core_leaf_modules():
    offenders = {
        path.relative_to(REPO_ROOT).as_posix(): sorted(found)
        for path in _modules(PACKAGE / "core" / "profile")
        if (found := _beyond_leaves(path.read_text(encoding="utf-8"), path.as_posix()))
    }
    assert not offenders, (
        "core/profile imports only the leaf modules of core/, never a package beside it: "
        f"{offenders}"
    )


@pytest.mark.parametrize(
    "line",
    [
        "from chitragupta.core.corpus import ledger",
        "from chitragupta.core import journal",
        "import chitragupta.core.draft.unit",
        "from ..review import quotation",
    ],
)
def test_a_package_beside_profile_is_seen_however_it_is_written(line):
    assert _beyond_leaves(line, "chitragupta/core/profile/planted.py")


@pytest.mark.parametrize(
    "line",
    [
        "from chitragupta.core import config, wording",
        "from chitragupta.core.wording import fold",
        "from chitragupta.core.profile._card import parse",
        "import re",
    ],
)
def test_a_leaf_module_or_its_own_package_is_not_beside_profile(line):
    assert not _beyond_leaves(line, "chitragupta/core/profile/planted.py")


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


@pytest.mark.parametrize(
    "line",
    [
        "from chitragupta.core.draft import dossier",
        "from chitragupta.core.draft.dossier._sections import Section",
        "import chitragupta.core.draft.references as references",
        "from chitragupta.core import draft",
        "from ..draft import dossier",
        "from chitragupta.core import (\n    config,\n    review,\n)",
        "from chitragupta.core.review.quotation import build",
        "def late():\n    from chitragupta.core.draft import retrieve",
        'import_module("chitragupta.core.draft.retrieve")',
        'NAME = "chitragupta.core.draft.unit:accept"',
    ],
)
def test_a_crossing_is_seen_however_it_is_written(line):
    assert _upward(line, "chitragupta/core/corpus/planted.py")


@pytest.mark.parametrize(
    "line",
    [
        "from chitragupta.core import config, drafting",
        "from chitragupta.core.corpus import retrieval",
        "from chitragupta.core.reviewers import x",
        '"""Below `chitragupta.core.draft.retrieve`, which logs."""',
    ],
)
def test_a_lower_name_or_a_mention_in_prose_is_not_a_crossing(line):
    assert not _upward(line, "chitragupta/core/corpus/planted.py")
