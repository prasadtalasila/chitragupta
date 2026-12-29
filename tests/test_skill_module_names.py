import re

import chitragupta
from tests.conftest import REPO_ROOT

ROOTS = (".claude", ".agents", ".opencode", ".codex")
SKIPPED = (".claude/worktrees/",)
ENTRY_POINTS = frozenset(
    {"corpus", "draft", "review", "enrich", "figure", "profile", "sync", "doctor", "init"}
)
EXEMPT = {
    "chitragupta.core.corpus.enrich.embed_index": (
        "embed_index.search() has no CLI verb yet; plans/1281-core-move.md Q5 rewrites "
        "these mentions in the slice that moves enrich/"
    ),
}
DOTTED = re.compile(r"(?<![\w.])chitragupta((?:\.\w+)+)")
FROM_IMPORT = re.compile(r"\bfrom\s+(chitragupta(?:\.\w+)*)\s+import\s+(\w+(?:\s*,\s*\w+)*)")


def internal_names():
    package = REPO_ROOT / "chitragupta"
    modules = {path.stem for path in package.rglob("*.py")}
    packages = {path.parent.name for path in package.rglob("__init__.py")}
    return (modules | packages | {"core"}) - ENTRY_POINTS


def _qualified(module, name):
    if module == "chitragupta" and name in chitragupta._MOVED:
        return name
    return f"{module}.{name}"


def named_modules(text, internal):
    found = []
    qualified = FROM_IMPORT.sub(
        lambda m: " ".join(_qualified(m[1], name.strip()) for name in m[2].split(",")), text
    )
    for match in DOTTED.finditer(qualified):
        parts = match.group(1)[1:].split(".")
        exempt = [name for name in EXEMPT if f"{match.group(0)}.".startswith(f"{name}.")]
        if exempt:
            found += exempt
        elif parts[0] in internal:
            found.append(f"chitragupta.{parts[0]}")
        elif parts[0] in ENTRY_POINTS and len(parts) > 1 and parts[1] in internal:
            found.append(f"chitragupta.{parts[0]}.{parts[1]}")
    return found


def scanned_files():
    files = []
    for root in ROOTS:
        for path in sorted((REPO_ROOT / root).rglob("*")):
            relative = path.relative_to(REPO_ROOT).as_posix()
            if path.is_file() and not relative.startswith(SKIPPED):
                files.append(path)
    return files


def mentions():
    internal = internal_names()
    found = {}
    for path in scanned_files():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        relative = path.relative_to(REPO_ROOT).as_posix()
        for number, line in enumerate(text.splitlines(), 1):
            for name in named_modules(line, internal):
                found.setdefault(name, []).append(f"{relative}:{number}")
    return found


def test_no_skill_agent_or_hook_file_names_an_internal_module():
    offenders = {name: sites for name, sites in mentions().items() if name not in EXEMPT}
    assert not offenders, (
        "Skill, agent and hook text names an internal chitragupta module, which moves "
        "without notice. Name the CLI command that reaches it instead "
        f"(`python -m chitragupta.draft retrieve search`, not a module path): {offenders}"
    )


def test_every_exemption_is_still_named_somewhere():
    assert set(EXEMPT) <= set(mentions())


def test_the_scan_reads_every_root_and_knows_the_moved_modules():
    scanned = {path.relative_to(REPO_ROOT).parts[0] for path in scanned_files()}
    assert scanned == set(ROOTS)
    internal = internal_names()
    assert {"core", "retrieval", "ledger_refusals", "launcher_configs", "embed_index"} <= internal
    assert not ENTRY_POINTS & internal


def test_a_planted_module_name_is_found_and_the_allowed_forms_are_not():
    internal = internal_names()
    planted = (
        "via chitragupta.retrieval.search(), chitragupta.core.corpus.retrieval, "
        "chitragupta.ledger_refusals.EXIT_UNREADABLE and chitragupta.review.figure_layout"
    )
    assert named_modules(planted, internal) == [
        "chitragupta.retrieval",
        "chitragupta.core",
        "chitragupta.ledger_refusals",
        "chitragupta.review.figure_layout",
    ]
    allowed = (
        "run `python -m chitragupta.draft gate x`, then chitragupta.corpus sync; "
        "chitragupta.DefectMarkers is a Vale rule and `chitragupta.py` a file name."
    )
    assert named_modules(allowed, internal) == []


def test_an_exempt_name_is_found_by_its_whole_path_and_its_old_path_is_not_exempt():
    internal = internal_names()
    text = (
        "chitragupta.core.corpus.enrich.embed_index.search(), "
        "from chitragupta.core.corpus.enrich import embed_index, embed_text; "
        "chitragupta.core.corpus.enrich.embed_text and chitragupta.enrich.embed_index.search(); "
        "from chitragupta.enrich import embed_index; from chitragupta import launcher_configs"
    )
    assert named_modules(text, internal) == [
        "chitragupta.core.corpus.enrich.embed_index",
        "chitragupta.core.corpus.enrich.embed_index",
        "chitragupta.core",
        "chitragupta.core",
        "chitragupta.enrich.embed_index",
        "chitragupta.enrich.embed_index",
    ]


def test_a_top_level_import_is_found_unless_the_alias_serves_it():
    internal = internal_names()
    text = (
        "from chitragupta import config; from chitragupta import config_path, launcher_configs; "
        "from chitragupta import hook_launchers"
    )
    assert named_modules(text, internal) == ["chitragupta.config", "chitragupta.config_path"]
