import ast
import json
import sys

import pytest

from tests.conftest import run_python
from tests.test_code_standards_scan import REPO_ROOT, _python_files, _relative

WEB_DEPENDENCIES = ("fastapi", "starlette", "uvicorn")

SHIMS = frozenset(
    {
        "chitragupta/__main__.py",
        "chitragupta/corpus.py",
        "chitragupta/doctor.py",
        "chitragupta/draft.py",
        "chitragupta/enrich.py",
        "chitragupta/figure.py",
        "chitragupta/init.py",
        "chitragupta/install.py",
        "chitragupta/review.py",
        "chitragupta/sync.py",
    }
)

SHIM_TARGETS = {
    "chitragupta/doctor.py": "chitragupta.core.doctor",
    "chitragupta/init.py": "chitragupta.core.init",
    "chitragupta/install.py": "chitragupta.core.install",
}

TEST_LAYERS = {
    "core": ("cli", "webapp"),
    "cli": ("webapp",),
    "webapp": ("cli",),
    "feature-parity": (),
}

SCAN_ROOTS = ("chitragupta", *(f"tests/{layer}" for layer in TEST_LAYERS))

ALLOWLIST = {
    "core calls print": frozenset(
        {
            "chitragupta/core/draft/acronyms.py",
            "chitragupta/core/corpus/bib_integrity.py",
            "chitragupta/core/corpus/bib_tables.py",
            "chitragupta/core/draft/citation_gate.py",
            "chitragupta/core/draft/citation_gate_report.py",
            "chitragupta/core/collection_filter.py",
            "chitragupta/core/config_path.py",
            "chitragupta/core/corpus/discover/__init__.py",
            "chitragupta/core/corpus/discover/_export.py",
            "chitragupta/core/corpus/discover/_views.py",
            "chitragupta/core/doctor.py",
            "chitragupta/core/draft/dossier/__init__.py",
            "chitragupta/core/draft/dossier/_acronyms.py",
            "chitragupta/core/draft/dossier/_archive.py",
            "chitragupta/core/draft/dossier/_brief.py",
            "chitragupta/core/draft/dossier/_create.py",
            "chitragupta/core/draft/dossier/_draft_fingerprint.py",
            "chitragupta/core/draft/dossier/_drift_report.py",
            "chitragupta/core/draft/dossier/_evidence_check.py",
            "chitragupta/core/draft/dossier/_language.py",
            "chitragupta/core/draft/dossier/_outline.py",
            "chitragupta/core/draft/dossier/_prune.py",
            "chitragupta/core/draft/dossier/_renames.py",
            "chitragupta/core/draft/dossier/_retrieval.py",
            "chitragupta/core/draft/dossier/_sections.py",
            "chitragupta/core/draft/dossier/_status.py",
            "chitragupta/core/draft/dossier/_versions.py",
            "chitragupta/core/draft/draft_figures.py",
            "chitragupta/core/corpus/enrich/_scope.py",
            "chitragupta/core/corpus/enrich/embed_index.py",
            "chitragupta/core/evidence_appendix.py",
            "chitragupta/core/draft/gate_liveness.py",
            "chitragupta/core/init.py",
            "chitragupta/core/install.py",
            "chitragupta/core/corpus/logging_setup.py",
            "chitragupta/core/corpus/pdf_text/_interrupt.py",
            "chitragupta/core/corpus/pdf_text/_worker.py",
            "chitragupta/core/draft/references.py",
            "chitragupta/core/draft/render_output/__init__.py",
            "chitragupta/core/draft/render_output/_floats.py",
            "chitragupta/core/draft/render_output/_pandoc.py",
            "chitragupta/core/draft/render_output/_substitution.py",
            "chitragupta/core/draft/render_output/_tex_preview.py",
            "chitragupta/core/draft/render_output/_tikz_libraries.py",
            "chitragupta/core/draft/render_output/_unicode.py",
            "chitragupta/core/draft/retrieval_added.py",
            "chitragupta/core/draft/retrieval_cache.py",
            "chitragupta/core/review/__init__.py",
            "chitragupta/core/review/_emit.py",
            "chitragupta/core/review/agenda/__init__.py",
            "chitragupta/core/review/agenda/_accept.py",
            "chitragupta/core/review/agenda/_refresh.py",
            "chitragupta/core/review/citation_coverage.py",
            "chitragupta/core/review/citation_provenance.py",
            "chitragupta/core/review/citekey_union.py",
            "chitragupta/core/review/claim_support.py",
            "chitragupta/core/review/figure_layout/__init__.py",
            "chitragupta/core/review/quotation.py",
            "chitragupta/core/review/synthesis.py",
            "chitragupta/core/review/uncited_prose.py",
            "chitragupta/core/review/verbatim_check/__init__.py",
            "chitragupta/core/review/verbatim_check/_overlap.py",
            "chitragupta/core/review/verbatim_check/_recheck.py",
            "chitragupta/core/review/verbatim_check/_scan_cmd.py",
            "chitragupta/core/review/verbatim_digest.py",
            "chitragupta/core/corpus/seed_topics.py",
            "chitragupta/core/draft/spec/_align.py",
            "chitragupta/core/draft/spec/_read.py",
            "chitragupta/core/draft/spec/_seed.py",
            "chitragupta/core/draft/style_check.py",
            "chitragupta/core/corpus/sync_decide.py",
            "chitragupta/core/corpus/sync_report.py",
            "chitragupta/core/corpus/sync_residue.py",
            "chitragupta/core/draft/tldr.py",
        }
    ),
    "core imports argparse": frozenset(
        {
            "chitragupta/core/corpus/discover/__init__.py",
            "chitragupta/core/doctor.py",
            "chitragupta/core/draft/dossier/__init__.py",
            "chitragupta/core/draft/dossier/_archive.py",
            "chitragupta/core/draft/dossier/_brief.py",
            "chitragupta/core/draft/dossier/_create.py",
            "chitragupta/core/draft/dossier/_draft_fingerprint.py",
            "chitragupta/core/draft/dossier/_evidence_check.py",
            "chitragupta/core/draft/dossier/_outline.py",
            "chitragupta/core/draft/dossier/_prune.py",
            "chitragupta/core/draft/dossier/_retrieval.py",
            "chitragupta/core/draft/dossier/_sections.py",
            "chitragupta/core/draft/dossier/_status.py",
            "chitragupta/core/draft/dossier/_versions.py",
            "chitragupta/core/init.py",
            "chitragupta/core/install.py",
            "chitragupta/core/review/_emit.py",
            "chitragupta/core/review/agenda/__init__.py",
            "chitragupta/core/review/citation_coverage.py",
            "chitragupta/core/review/citation_provenance.py",
            "chitragupta/core/review/citekey_union.py",
            "chitragupta/core/review/claim_support.py",
            "chitragupta/core/review/figure_layout/__init__.py",
            "chitragupta/core/review/quotation.py",
            "chitragupta/core/review/synthesis.py",
            "chitragupta/core/review/uncited_prose.py",
            "chitragupta/core/review/verbatim_check/__init__.py",
            "chitragupta/core/review/verbatim_digest.py",
            "chitragupta/core/corpus/seed_topics.py",
        }
    ),
    "core imports the cli layer": frozenset(
        {
            "chitragupta/core/corpus/discover/__init__.py",
            "chitragupta/core/doctor.py",
            "chitragupta/core/draft/dossier/__init__.py",
            "chitragupta/core/draft/draft_figures.py",
            "chitragupta/core/evidence_appendix.py",
            "chitragupta/core/init.py",
            "chitragupta/core/install.py",
            "chitragupta/core/draft/references.py",
            "chitragupta/core/draft/registry/__init__.py",
            "chitragupta/core/draft/render_output/__init__.py",
            "chitragupta/core/draft/retrieval.py",
            "chitragupta/core/review/_registry.py",
            "chitragupta/core/review/agenda/__init__.py",
            "chitragupta/core/review/citation_coverage.py",
            "chitragupta/core/review/citation_provenance.py",
            "chitragupta/core/review/citekey_union.py",
            "chitragupta/core/review/claim_support.py",
            "chitragupta/core/review/figure_layout/__init__.py",
            "chitragupta/core/review/quotation.py",
            "chitragupta/core/review/synthesis.py",
            "chitragupta/core/review/uncited_prose.py",
            "chitragupta/core/review/verbatim_check/__init__.py",
            "chitragupta/core/review/verbatim_digest.py",
            "chitragupta/core/corpus/seed_topics.py",
            "chitragupta/core/draft/spec/__init__.py",
            "chitragupta/core/draft/style_check.py",
            "chitragupta/core/draft/tldr.py",
            "chitragupta/core/draft/unit/__init__.py",
        }
    ),
    "core writes to a standard stream": frozenset(
        {
            "chitragupta/core/corpus/logging_setup.py",
            "chitragupta/core/corpus/pdf_text/_annotate.py",
            "chitragupta/core/draft/render_output/_gate.py",
            "chitragupta/core/review/_emit.py",
            "chitragupta/core/review/agenda/__init__.py",
            "chitragupta/core/review/agenda/_accept.py",
            "chitragupta/core/review/agenda/_refresh.py",
            "chitragupta/core/review/verbatim_check/_scan_cmd.py",
        }
    ),
    "tests/core imports cli": frozenset(
        {
            "tests/core/corpus/test_bib_collections.py",
            "tests/core/corpus/test_discover.py",
            "tests/core/corpus/test_ledger_readers.py",
            "tests/core/corpus/test_ledger_relocation.py",
            "tests/core/corpus/test_seed_topics.py",
            "tests/core/corpus/test_sync_renames.py",
            "tests/core/draft/test_dossier_renames.py",
            "tests/core/draft/test_draft_diff_slow.py",
            "tests/core/draft/test_draft_figures.py",
            "tests/core/draft/test_reference_cut.py",
            "tests/core/draft/test_registry.py",
            "tests/core/draft/test_render_output_index_terms.py",
            "tests/core/draft/test_retrieval.py",
            "tests/core/draft/test_retrieval_expansion.py",
            "tests/core/draft/test_spec.py",
            "tests/core/draft/test_unit.py",
            "tests/core/figure/test_figure_check.py",
            "tests/core/figure/test_figure_look.py",
            "tests/core/figure/test_figure_look_draft.py",
            "tests/core/figure/test_figure_new.py",
            "tests/core/figure/test_figure_sync.py",
            "tests/core/review/test_feature_workflows.py",
            "tests/core/review/test_review_claim_support.py",
            "tests/core/review/test_review_digest.py",
            "tests/core/review/test_review_quotation.py",
            "tests/core/review/test_review_synthesis.py",
            "tests/core/review/test_review_uncited.py",
            "tests/core/test_ledger_tables.py",
            "tests/core/test_page.py",
        }
    ),
}


def module_name(path):
    parts = path.removesuffix(".py").split("/")
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


_CLI_MODULES = ("chitragupta.cli", *sorted(module_name(p) for p in SHIMS))


def _within(name, package):
    return name == package or name.startswith(package + ".")


def target_layer(name):
    top = name.split(".")[0]
    if top in WEB_DEPENDENCIES:
        return "web"
    if top != "chitragupta":
        return top
    if _within(name, "chitragupta.webapp"):
        return "webapp"
    if any(_within(name, module) for module in _CLI_MODULES):
        return "cli"
    return "core"


def misplaced_shim_targets(targets):
    return sorted(shim for shim, target in targets.items() if target_layer(target) != "core")


def file_layer(path):
    if path in SHIMS:
        return "shim"
    if path.startswith("chitragupta/cli/"):
        return "cli"
    if path.startswith("chitragupta/webapp/"):
        return "webapp"
    if path.startswith("chitragupta/"):
        return "core"
    for layer in TEST_LAYERS:
        if path.startswith(f"tests/{layer}/"):
            return f"tests/{layer}"
    return None


def _absolute(node, path):
    if not node.level:
        return node.module
    package = module_name(path).split(".")
    if not path.endswith("__init__.py"):
        package.pop()
    base = package[: len(package) - node.level + 1]
    return ".".join(base + ([node.module] if node.module else []))


def _imported(node, path):
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    base = _absolute(node, path)
    return [base, *(f"{base}.{alias.name}" for alias in node.names)]


def imports(tree, path):
    found = []

    def visit(node, in_function):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.Import, ast.ImportFrom)):
                found.extend((name, in_function) for name in _imported(child, path))
            nested = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
            visit(child, in_function or nested)

    visit(tree, False)
    return found


def _called(tree):
    return [node.func for node in ast.walk(tree) if isinstance(node, ast.Call)]


def _calls_print(tree):
    return any(isinstance(f, ast.Name) and f.id == "print" for f in _called(tree))


def _calls_sys_exit(tree, names):
    return "sys.exit" in names or any(
        isinstance(f, ast.Attribute)
        and f.attr == "exit"
        and isinstance(f.value, ast.Name)
        and f.value.id == "sys"
        for f in _called(tree)
    )


_STREAMS = {"sys": ("stdout", "stderr", "__stdout__", "__stderr__")}
_REDIRECTS = {"contextlib": ("redirect_stdout", "redirect_stderr")}


def _print_file_nodes(tree):
    return {
        id(node)
        for call in _called_print(tree)
        for keyword in call.keywords
        if keyword.arg == "file"
        for node in ast.walk(keyword.value)
    }


def _called_print(tree):
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "print"
    ]


def _bound(tree, attributes):
    return {
        alias.asname or alias.name: attributes[alias.name]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name in attributes
    }


def _writes_a_standard_stream(tree, names):
    attributes = {**_STREAMS, **_REDIRECTS}
    if any(f"{module}.{attr}" in names for module, attrs in attributes.items() for attr in attrs):
        return True
    bound, exempt = _bound(tree, attributes), _print_file_nodes(tree)
    return any(
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.attr in bound.get(node.value.id, ())
        and id(node) not in exempt
        for node in ast.walk(tree)
    )


def _delegating_call(stmt):
    value = stmt.value if isinstance(stmt, ast.Expr) else None
    if isinstance(stmt, ast.Raise):
        exc = stmt.exc
        if isinstance(exc, ast.Call) and getattr(exc.func, "id", None) == "SystemExit":
            value = exc.args[0] if len(exc.args) == 1 else None
    return (
        isinstance(value, ast.Call)
        and not value.args
        and all(kw.arg and isinstance(kw.value, ast.Constant) for kw in value.keywords)
    )


def _main_guard(stmt):
    return (
        isinstance(stmt, ast.If)
        and ast.unparse(stmt.test) == "__name__ == '__main__'"
        and not stmt.orelse
        and len(stmt.body) == 1
        and _delegating_call(stmt.body[0])
    )


def _delegates_only(tree):
    body = tree.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    rest = [stmt for stmt in body if not isinstance(stmt, (ast.Import, ast.ImportFrom))]
    return not rest or (len(rest) == 1 and (_delegating_call(rest[0]) or _main_guard(rest[0])))


def _core_violations(tree, layers, names):
    found = set()
    if "argparse" in layers:
        found.add("core imports argparse")
    if "cli" in layers:
        found.add("core imports the cli layer")
    if layers & {"web", "webapp"}:
        found.add("core imports a web dependency")
    if _calls_print(tree):
        found.add("core calls print")
    if _calls_sys_exit(tree, names):
        found.add("core calls sys.exit")
    if _writes_a_standard_stream(tree, names):
        found.add("core writes to a standard stream")
    return found


def violations(source, path):
    layer = file_layer(path)
    if layer is None:
        return set()
    tree = ast.parse(source)
    found = imports(tree, path)
    names = {name for name, _ in found}
    layers = {target_layer(name) for name in names}
    if layer == "core":
        return _core_violations(tree, layers, names)
    if layer == "cli":
        rules = {
            "cli imports a web dependency": "web" in layers,
            "cli imports chitragupta.webapp at module level": any(
                target_layer(name) == "webapp" and not in_function for name, in_function in found
            ),
        }
    elif layer == "webapp":
        rules = {"webapp imports the cli layer": "cli" in layers}
    elif layer == "shim":
        target = SHIM_TARGETS.get(path)
        outside = {
            name
            for name in names
            if target_layer(name) != "cli" and not (target and _within(name, target))
        }
        rules = {
            "shim imports outside the cli layer": bool(outside),
            "shim does more than delegate": not _delegates_only(tree),
        }
    else:
        rules = {
            f"{layer} imports {forbidden}": forbidden in layers
            for forbidden in TEST_LAYERS[layer.removeprefix("tests/")]
        }
    return {rule for rule, broken in rules.items() if broken}


def tree_violations():
    found = {}
    for path in _python_files(SCAN_ROOTS):
        relative = _relative(path)
        for rule in violations(path.read_text(encoding="utf-8"), relative):
            found.setdefault(rule, set()).add(relative)
    return found


def _new_offenders(found, allowlist):
    return {
        rule: sorted(paths - allowlist.get(rule, frozenset()))
        for rule, paths in found.items()
        if paths - allowlist.get(rule, frozenset())
    }


def _fixed_offenders(found, allowlist):
    return {
        rule: sorted(paths - found.get(rule, set()))
        for rule, paths in allowlist.items()
        if paths - found.get(rule, set())
    }


def _report(offenders):
    return "".join(
        f"\n  {rule}:" + "".join(f"\n    {path}" for path in paths)
        for rule, paths in sorted(offenders.items())
    )


def test_no_module_imports_across_a_layer_boundary_the_allowlist_does_not_hold():
    new = _new_offenders(tree_violations(), ALLOWLIST)
    assert not new, (
        "Modules breaking an import-direction rule that ALLOWLIST does not hold:"
        + _report(new)
        + "\n\ncore/ imports neither argparse, the CLI nor the webapp and does not "
        "print, exit or write a standard stream; cli/ reaches chitragupta.webapp only "
        "inside a function; "
        "webapp/ imports nothing from the CLI. Move the code to the layer that "
        "owns it. The allowlist only shrinks: do not add to it. See "
        "docs/CODE-STANDARDS.md."
    )


def test_the_allowlist_holds_no_entry_that_is_already_fixed():
    fixed = _fixed_offenders(tree_violations(), ALLOWLIST)
    assert not fixed, (
        "These no longer break the rule they are listed under -- delete them from "
        "ALLOWLIST:" + _report(fixed)
    )


def test_the_scan_reaches_the_source_tree():
    scanned = {_relative(path) for path in _python_files(SCAN_ROOTS)}
    assert "chitragupta/core/config.py" in scanned
    assert "chitragupta/webapp/serve.py" in scanned
    assert "chitragupta/cli/webapp.py" in scanned
    assert "chitragupta/core/review/citation_provenance.py" in scanned
    assert "tests/webapp/test_webapp_app.py" in scanned
    assert "tests/core/test_package_paths.py" in scanned
    assert "chitragupta/figure.py" in scanned
    assert "chitragupta/review.py" in scanned
    assert "chitragupta/enrich.py" in scanned
    assert "chitragupta/doctor.py" in scanned
    assert "chitragupta/core/init.py" in scanned
    assert "chitragupta/cli/corpus/ledger.py" in scanned
    assert "chitragupta/corpus.py" in scanned
    assert "tests/core/corpus/test_ledger.py" in scanned
    assert "tests/cli/corpus/test_sync.py" in scanned
    assert "tests/core/review/test_review.py" in scanned
    assert "tests/cli/review/test_review_entrypoint.py" in scanned
    assert "tests/core/figure/test_figure_check.py" in scanned
    assert "tests/cli/test_python_m_targets.py" in scanned
    assert not any(name.startswith("tests/test_") for name in scanned)


def test_every_shim_path_exists():
    missing = sorted(path for path in SHIMS if not (REPO_ROOT / path).is_file())
    assert not missing, f"SHIMS names files that do not exist: {missing}"


def test_no_cli_or_main_module_exists_but_the_package_entry_point():
    on_disk = {_relative(path) for path in _python_files(("chitragupta",))}
    assert "chitragupta/cli/main.py" in on_disk
    found = {
        path
        for path in on_disk
        if path.endswith("_cli.py") or path.rsplit("/", 1)[-1] == "__main__.py"
    }
    assert found == {"chitragupta/__main__.py"}


def test_no_module_under_cli_has_a_main_block():
    scanned = _python_files(("chitragupta/cli",))
    assert "chitragupta/cli/enrich.py" in {_relative(path) for path in scanned}
    found = sorted(
        _relative(path)
        for path in scanned
        for stmt in ast.parse(path.read_text(encoding="utf-8")).body
        if isinstance(stmt, ast.If) and ast.unparse(stmt.test) == "__name__ == '__main__'"
    )
    assert found == []


def test_a_file_is_classified_by_its_path():
    assert file_layer("chitragupta/webapp/app.py") == "webapp"
    assert file_layer("chitragupta/cli/draft.py") == "cli"
    assert file_layer("chitragupta/cli/corpus/__init__.py") == "cli"
    assert file_layer("chitragupta/cli/draft/dossier.py") == "cli"
    assert file_layer("chitragupta/core/ledger.py") == "core"
    assert file_layer("chitragupta/core/corpus/ledger.py") == "core"
    assert file_layer("chitragupta/figure.py") == "shim"
    assert file_layer("chitragupta/cli/figure/__init__.py") == "cli"
    assert file_layer("chitragupta/core/figure/_check.py") == "core"
    assert file_layer("chitragupta/review.py") == "shim"
    assert file_layer("chitragupta/enrich.py") == "shim"
    assert file_layer("chitragupta/cli/enrich.py") == "cli"
    assert file_layer("chitragupta/core/corpus/enrich/stages.py") == "core"
    assert file_layer("chitragupta/cli/review/__init__.py") == "cli"
    assert file_layer("chitragupta/core/review/_emit.py") == "core"
    assert file_layer("tests/core/test_ledger.py") == "tests/core"
    assert file_layer("tests/feature-parity/test_census.py") == "tests/feature-parity"
    assert file_layer("tests/test_ledger.py") is None
    assert file_layer("scripts/release.py") is None


def test_a_relative_import_is_resolved_before_it_is_classified():
    tree = ast.parse("from . import _cli\nfrom ..webapp import app\nfrom .x import y\n")
    names = [name for name, _ in imports(tree, "chitragupta/dossier/model.py")]
    assert names == [
        "chitragupta.dossier",
        "chitragupta.dossier._cli",
        "chitragupta.webapp",
        "chitragupta.webapp.app",
        "chitragupta.dossier.x",
        "chitragupta.dossier.x.y",
    ]


def test_a_relative_import_in_a_package_init_resolves_against_the_package_itself():
    tree = ast.parse("from ._cli import main\n")
    assert imports(tree, "chitragupta/core/draft/dossier/__init__.py")[0] == (
        "chitragupta.core.draft.dossier._cli",
        False,
    )


def test_an_import_inside_a_function_is_marked_as_not_at_module_level():
    tree = ast.parse("import a\ndef f():\n    import b\nclass C:\n    import c\n")
    assert imports(tree, "chitragupta/x.py") == [("a", False), ("b", True), ("c", False)]


def test_an_import_target_is_classified_into_its_layer():
    assert target_layer("chitragupta.webapp._launch") == "webapp"
    assert target_layer("chitragupta.cli.draft") == "cli"
    assert target_layer("chitragupta.draft") == "cli"
    assert target_layer("chitragupta.draft_diff") == "core"
    assert target_layer("chitragupta.cli.review") == "cli"
    assert target_layer("chitragupta.core.review") == "core"
    assert target_layer("chitragupta.review") == "cli"
    assert target_layer("chitragupta.figure") == "cli"
    assert target_layer("chitragupta.enrich") == "cli"
    assert target_layer("chitragupta.cli.enrich") == "cli"
    assert target_layer("chitragupta.core.corpus.enrich") == "core"
    assert target_layer("chitragupta.cli.figure") == "cli"
    assert target_layer("chitragupta.core.figure._check") == "core"
    assert target_layer("chitragupta") == "core"
    assert target_layer("starlette.responses") == "web"
    assert target_layer("argparse") == "argparse"


CORE = "chitragupta/core/corpus/ledger.py"


def test_core_importing_argparse_is_a_violation():
    assert "core imports argparse" in violations("import argparse\n", CORE)
    assert "core imports argparse" in violations("from argparse import Namespace\n", CORE)


def test_core_importing_the_cli_layer_is_a_violation():
    for source in (
        "from chitragupta.cli import draft\n",
        "from chitragupta import draft\n",
        "from chitragupta.corpus import main\n",
        "from ....cli.draft import dossier\n",
    ):
        assert violations(source, "chitragupta/core/draft/dossier/model.py") == {
            "core imports the cli layer"
        }, source


def test_core_importing_a_web_dependency_is_a_violation():
    for source in (
        "import fastapi\n",
        "from starlette.responses import Response\n",
        "def f():\n    import uvicorn\n",
        "from chitragupta.webapp import app\n",
    ):
        assert violations(source, CORE) == {"core imports a web dependency"}, source


def test_core_calling_print_is_a_violation():
    assert violations("def f():\n    print('x')\n", CORE) == {"core calls print"}


def test_core_calling_sys_exit_is_a_violation():
    assert violations("import sys\nsys.exit(1)\n", CORE) == {"core calls sys.exit"}
    assert violations("from sys import exit\n", CORE) == {"core calls sys.exit"}


def test_clean_core_is_not_a_violation():
    source = "import sys\nfrom chitragupta import config\nfrom . import ledger\nsys.argv[0]\n"
    assert violations(source, CORE) == set()


@pytest.mark.parametrize(
    "source",
    [
        "import sys\nsys.stdout.write('x')\n",
        "import sys\nsys.stderr.flush()\n",
        "import sys\ndef f(stream=sys.stderr):\n    return stream\n",
        "import sys\nreport(stream=sys.stderr if as_json else sys.stdout)\n",
        "import sys\nsys.stdout = wrapped\n",
        "import sys\nsys.stdout, sys.stderr = a, b\n",
        "import sys as _sys\n_sys.__stderr__.write('x')\n",
        "from sys import stderr\n",
        "import contextlib\nwith contextlib.redirect_stdout(buffer):\n    pass\n",
        "from contextlib import redirect_stderr\n",
        "import logging, sys\nlogging.StreamHandler(sys.stderr)\n",
    ],
    ids=[
        "write",
        "flush",
        "default-argument",
        "passed-as-a-stream",
        "assigned",
        "both-assigned",
        "aliased-dunder",
        "imported-by-name",
        "redirected",
        "redirect-imported",
        "handed-to-logging",
    ],
)
def test_core_writing_a_standard_stream_is_a_violation(source):
    assert violations(source, CORE) == {"core writes to a standard stream"}


def test_printing_to_a_standard_stream_is_the_print_rule_alone():
    source = "import sys\nprint('x', file=sys.stderr)\nprint('y', file=stream or sys.stdout)\n"
    assert violations(source, CORE) == {"core calls print"}


def test_reading_stdin_or_another_objects_stdout_is_not_a_stream_write():
    source = "import sys\nsys.stdin.read()\nproc.stdout.read()\nexc.stderr\n"
    assert violations(source, CORE) == set()


def test_cli_importing_a_web_dependency_is_a_violation():
    assert violations("def f():\n    import uvicorn\n", "chitragupta/cli/webapp.py") == {
        "cli imports a web dependency"
    }


def test_cli_importing_the_webapp_at_module_level_is_a_violation():
    assert violations("from chitragupta.webapp import app\n", "chitragupta/cli/webapp.py") == {
        "cli imports chitragupta.webapp at module level"
    }


def test_clean_cli_is_not_a_violation():
    source = (
        "import argparse\nfrom chitragupta import ledger\n"
        "def main():\n    from chitragupta.webapp import _launch\n    print('x')\n"
    )
    assert violations(source, "chitragupta/cli/webapp.py") == set()


def test_webapp_importing_the_cli_layer_is_a_violation():
    for source in (
        "from chitragupta.cli import draft\n",
        "from chitragupta.cli.help_format import ClickParser\n",
        "from chitragupta import __main__\n",
    ):
        assert violations(source, "chitragupta/webapp/app.py") == {
            "webapp imports the cli layer"
        }, source


def test_clean_webapp_is_not_a_violation():
    source = "import argparse\nimport fastapi\nfrom chitragupta import ledger\nprint('x')\n"
    assert violations(source, "chitragupta/webapp/app.py") == set()


SHIM = "chitragupta/corpus.py"


@pytest.fixture
def as_shim(monkeypatch):
    module = sys.modules[__name__]
    monkeypatch.setattr(module, "SHIMS", frozenset({SHIM}))
    monkeypatch.setattr(module, "_CLI_MODULES", (*_CLI_MODULES, module_name(SHIM)))
    return lambda source: violations(source, SHIM)


def test_a_shim_importing_outside_the_cli_layer_is_a_violation(as_shim):
    source = '"""Shim."""\nfrom chitragupta import ledger\n'
    assert as_shim(source) == {"shim imports outside the cli layer"}
    assert as_shim('"""Shim."""\nimport sys\n') == {"shim imports outside the cli layer"}


def test_a_shim_doing_more_than_delegating_is_a_violation(as_shim):
    for body in (
        "X = 1\n",
        "def main():\n    pass\n",
        "main()\nmain()\n",
        "main(1)\n",
        "raise SystemExit\n",
        "if __name__ == '__main__':\n    main()\nelse:\n    main()\n",
        "if __name__ == '__main__':\n    main()\n    main()\n",
        "if DEBUG:\n    main()\n",
        "'''Second string.'''\n",
    ):
        source = '"""Shim."""\nfrom chitragupta.cli.corpus import main\n' + body
        assert as_shim(source) == {"shim does more than delegate"}, body


@pytest.mark.parametrize(
    "call",
    ["main(True)", "main(configure_logging=flag)", "main(**options)"],
    ids=["positional", "non-constant-keyword", "double-star"],
)
def test_a_shim_forwarding_more_than_a_constant_keyword_is_a_violation(as_shim, call):
    for body in (f"{call}\n", f"if __name__ == '__main__':\n    raise SystemExit({call})\n"):
        source = '"""Shim."""\nfrom chitragupta.cli.corpus import main\n' + body
        assert as_shim(source) == {"shim does more than delegate"}, body


def test_a_shim_forwarding_a_constant_keyword_only_delegates(as_shim):
    for body in (
        "main(configure_logging=True)\n",
        "if __name__ == '__main__':\n    raise SystemExit(main(configure_logging=True))\n",
    ):
        source = '"""Shim."""\nfrom chitragupta.cli.corpus import main\n' + body
        assert as_shim(source) == set(), body


@pytest.fixture
def with_target(monkeypatch, as_shim):
    monkeypatch.setattr(sys.modules[__name__], "SHIM_TARGETS", {SHIM: "chitragupta.core.doctor"})
    return as_shim


def test_a_shim_importing_its_listed_core_target_only_delegates(with_target):
    for source in (
        "from chitragupta.core.doctor import main\n",
        "from chitragupta.core.doctor import main\n"
        "if __name__ == '__main__':\n    raise SystemExit(main())\n",
        "import chitragupta.core.doctor\n",
    ):
        assert with_target('"""Shim."""\n' + source) == set(), source


def test_a_shim_importing_a_core_module_that_is_not_its_target_is_a_violation(with_target):
    for source in (
        "from chitragupta.core.install import main\n",
        "from chitragupta.core.doctor import main\nfrom chitragupta import ledger\n",
        "from chitragupta.core.doctor_extra import main\n",
        "from chitragupta.core import doctor\n",
    ):
        assert with_target('"""Shim."""\n' + source) == {"shim imports outside the cli layer"}, (
            source
        )


def test_a_listed_target_does_not_reach_another_shim(as_shim, monkeypatch):
    monkeypatch.setattr(
        sys.modules[__name__],
        "SHIM_TARGETS",
        {"chitragupta/core/init.py": "chitragupta.core.doctor"},
    )
    assert as_shim('"""Shim."""\nfrom chitragupta.core.doctor import main\n') == {
        "shim imports outside the cli layer"
    }


def test_no_shim_target_is_outside_core():
    assert misplaced_shim_targets(SHIM_TARGETS) == []
    assert set(SHIM_TARGETS) <= SHIMS


def test_a_shim_target_in_the_cli_layer_is_reported():
    planted = {
        "chitragupta/core/doctor.py": "chitragupta.cli.review",
        "chitragupta/core/init.py": "chitragupta.cli.init",
        "chitragupta/core/install.py": "chitragupta.draft",
        "chitragupta/x.py": "chitragupta.webapp.x",
        "chitragupta/y.py": "chitragupta.core.y",
    }
    assert misplaced_shim_targets(planted) == [
        "chitragupta/core/doctor.py",
        "chitragupta/core/init.py",
        "chitragupta/core/install.py",
        "chitragupta/x.py",
    ]


def test_a_shim_that_only_delegates_is_not_a_violation(as_shim):
    for body in (
        "",
        "main()\n",
        "raise SystemExit(main())\n",
        "if __name__ == '__main__':\n    raise SystemExit(main())\n",
    ):
        source = '"""Shim."""\nfrom chitragupta.cli.corpus import main\n' + body
        assert as_shim(source) == set(), body
    assert as_shim("from chitragupta.cli.corpus import *\n") == set()


def test_a_test_importing_a_layer_its_directory_forbids_is_a_violation():
    assert violations("from chitragupta.cli import draft\n", "tests/core/test_x.py") == {
        "tests/core imports cli"
    }
    assert violations("from chitragupta import webapp\n", "tests/core/test_x.py") == {
        "tests/core imports webapp"
    }
    assert violations("from chitragupta.webapp import app\n", "tests/cli/test_x.py") == {
        "tests/cli imports webapp"
    }
    assert violations("from chitragupta.corpus import main\n", "tests/webapp/test_x.py") == {
        "tests/webapp imports cli"
    }


def test_a_test_importing_what_its_directory_allows_is_not_a_violation():
    everything = (
        "import pytest\nfrom chitragupta import ledger\nfrom chitragupta.cli import draft\n"
        "from chitragupta.webapp import app\nprint('x')\n"
    )
    assert violations("import pytest\nfrom chitragupta import ledger\n", "tests/core/t.py") == set()
    assert violations("from chitragupta.cli import draft\n", "tests/cli/t.py") == set()
    assert violations("from chitragupta.webapp import app\n", "tests/webapp/t.py") == set()
    assert violations(everything, "tests/feature-parity/t.py") == set()


def test_an_unclassified_file_is_not_checked():
    assert violations("import argparse\nprint('x')\n", "tests/test_x.py") == set()


def test_the_ratchet_reports_new_and_fixed_offenders_per_rule():
    found = {"core calls print": {"a.py", "b.py"}}
    allowlist = {"core calls print": frozenset({"b.py", "c.py"})}
    assert _new_offenders(found, allowlist) == {"core calls print": ["a.py"]}
    assert _fixed_offenders(found, allowlist) == {"core calls print": ["c.py"]}
    assert _new_offenders(found, {}) == {"core calls print": ["a.py", "b.py"]}
    assert _fixed_offenders({}, allowlist) == {"core calls print": ["b.py", "c.py"]}


_PROBE = (
    "import contextlib, io, json, sys\n"
    "{prelude}"
    "from chitragupta.__main__ import main\n"
    "with contextlib.redirect_stdout(io.StringIO()), contextlib.suppress(SystemExit):\n"
    "    main(['--help'])\n"
    "sys.stdout.write(json.dumps(sorted(sys.modules)))\n"
)


def _web_modules_loaded_by_help(prelude=""):
    result = run_python("-c", _PROBE.format(prelude=prelude), check=True)
    loaded = json.loads(result.stdout)
    assert "chitragupta.__main__" in loaded
    return sorted(name for name in loaded if target_layer(name) in ("web", "webapp"))


def test_chitragupta_help_loads_no_web_dependency():
    assert _web_modules_loaded_by_help() == []


def test_the_help_probe_sees_a_web_module_when_one_is_loaded():
    assert "chitragupta.webapp" in _web_modules_loaded_by_help("import chitragupta.webapp\n")
