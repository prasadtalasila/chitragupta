import importlib
import re

import pytest

from tests.conftest import REPO_ROOT, run_python
from tests.test_import_direction_scan import SHIMS, module_name

ROOTS = ("docs", ".claude", ".agents", ".opencode", ".codex", "bench", "scripts")
SKIPPED = (".claude/worktrees/", "bench/results/")

PROSE = re.compile(r"-m\s+(chitragupta(?:\.\w+)*)")
LISTED = re.compile(r"""["']-m["'],\s*["'](chitragupta(?:\.\w+)*)["']""")

NOT_COMMANDS = {
    "chitragupta.core.draft.citation_gate": (
        "docs/CLI.md: documented as importing and doing nothing"
    ),
    "chitragupta.core.corpus.enrich.docling_parse": (
        "docs/ARCHITECTURE.md: documented as doing nothing"
    ),
    "chitragupta.dossier": "bench/RESULTS.md: a removed command, quoted as history",
}

PUBLIC = {
    f"chitragupta.{layer}"
    for layer in (
        "corpus",
        "draft",
        "review",
        "enrich",
        "figure",
        "sync",
        "doctor",
        "init",
        "install",
    )
}

EXIT_CODES = {"chitragupta.sync": 64}


def _files():
    found = sorted(REPO_ROOT.glob("*.md"))
    for root in ROOTS:
        found += sorted(p for p in (REPO_ROOT / root).rglob("*") if p.is_file())
    return [p for p in found if not p.relative_to(REPO_ROOT).as_posix().startswith(SKIPPED)]


def targets_in(text):
    return {match.group(1) for pattern in (PROSE, LISTED) for match in pattern.finditer(text)}


def collected():
    found = {}
    for path in _files():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for target in targets_in(text):
            found.setdefault(target, path.relative_to(REPO_ROOT).as_posix())
    return found


TARGETS = collected()


def test_the_collector_reads_the_prose_and_the_list_form():
    text = 'run `python -m chitragupta.draft gate x`\n[sys.executable, "-m", "chitragupta.init"]\n'
    assert targets_in(text) == {"chitragupta.draft", "chitragupta.init"}
    assert targets_in('python -m chitragupta.<layer> and f"chitragupta.{m}"') == {"chitragupta"}


def test_the_scan_reaches_docs_skills_hooks_and_bench():
    assert {"chitragupta", "chitragupta.corpus", "chitragupta.draft", "chitragupta.review"} <= set(
        TARGETS
    )
    assert TARGETS["chitragupta.init"].startswith("bench/")
    assert TARGETS["chitragupta.doctor"] == "docs/WINDOWS.md"


def test_every_named_exception_is_still_invoked_somewhere():
    assert set(NOT_COMMANDS) <= set(TARGETS)


@pytest.mark.parametrize("target", sorted((set(TARGETS) | PUBLIC) - set(NOT_COMMANDS)))
def test_every_invoked_python_m_target_still_runs(target):
    result = run_python("-m", target, "--help")
    assert result.returncode == EXIT_CODES.get(target, 0), (
        f"`python -m {target} --help` (in {TARGETS.get(target, 'PUBLIC')}) exited "
        f"{result.returncode}:\n{result.stderr}"
    )
    if target not in EXIT_CODES:
        assert "Usage:" in result.stdout


def test_every_shim_imports_in_process():
    for path in sorted(SHIMS):
        assert importlib.import_module(module_name(path)).__name__ == module_name(path)
