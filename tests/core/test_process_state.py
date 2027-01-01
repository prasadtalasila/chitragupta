import ast

from tests.conftest import REPO_ROOT

CORE = REPO_ROOT / "chitragupta" / "core"
MUTATORS = frozenset(
    {
        "update",
        "add",
        "append",
        "extend",
        "insert",
        "setdefault",
        "pop",
        "popitem",
        "clear",
        "remove",
        "discard",
    }
)
CACHES = frozenset({"cache", "lru_cache"})

MEMO_ONE_VALUE = "kept: keyed on the rows' fingerprints, one tuple rebound whole (#1269 C3)"
MEMO_BY_INDEX = "kept: keyed on the index object, one tuple rebound whole (#1269 C3)"
MEMO_BY_STAMP = "kept: keyed on path, size and st_mtime_ns, so a changed file is read again"
MEMO_BY_FINGERPRINT = "kept: keyed on the PDF's hash and the parsed text's fingerprint"
CONSTANT = (
    "constant: shipped files or the code's own version, which a running process cannot change"
)
PURE = "kept: a pure function's last answers, keyed on the whole text it was given"
REGISTRY = "a registry, filled at import and only read afterwards"
PIPELINE = "pipeline only: parse and enrich run in a subprocess, never on a webapp read (#1271)"
NOT_A_READ = (
    "kept: reached only by enrich and discover, which no read route runs; revisit with #1277"
)
SEARCH_CHILD = (
    "kept: reached by enrich, discover and the search helper's own process, which drops the client "
    "before each search"
)

REGISTER = {
    (
        "config_load.py",
        "_toml",
    ): "guarded: read at import; the executor refuses once config.toml changes",
    ("corpus/bib_latex.py", "_tables"): CONSTANT,
    ("corpus/citations/_gexf.py", "_CACHE"): MEMO_BY_STAMP,
    ("corpus/discover/_resolve.py", "_FAILED"): NOT_A_READ,
    ("corpus/enrich/_docling_pool.py", "_WORKER_CONVERTER"): PIPELINE,
    ("corpus/enrich/_docling_pool.py", "_WORKER_CONVERTER_KEY"): PIPELINE,
    ("corpus/enrich/_index_reader.py", "_client"): SEARCH_CHILD,
    ("corpus/enrich/_index_reader.py", "_model"): SEARCH_CHILD,
    ("corpus/enrich/_index_reader.py", "_OPENED"): SEARCH_CHILD,
    ("corpus/pdf_text/_converter.py", "_DOCLING_CONVERTER"): PIPELINE,
    ("corpus/pdf_text/_converter.py", "_DOCLING_CONVERTER_KEY"): PIPELINE,
    ("corpus/pdf_text/_worker.py", "_WORKER_DEVICE"): PIPELINE,
    ("corpus/reranker.py", "load_reranker"): NOT_A_READ,
    ("draft/query/_changed.py", "_READ"): MEMO_BY_STAMP,
    ("draft/render_output/_unicode.py", "font_header_path"): CONSTANT,
    ("draft/style/spelling/suggest.py", "_speller"): CONSTANT,
    ("draft/style/spelling/words.py", "_glossary_words"): MEMO_BY_STAMP,
    ("draft/style/spelling/words.py", "_ledger_words"): MEMO_BY_STAMP,
    ("corpus/retrieval/cache.py", "_CACHE"): MEMO_BY_STAMP,
    ("corpus/retrieval/cache.py", "_READ_ONLY_MEMO"): MEMO_ONE_VALUE,
    ("corpus/retrieval/passages_cache.py", "_CACHE"): MEMO_BY_STAMP,
    ("corpus/retrieval/spelling.py", "_MEMO"): MEMO_BY_INDEX,
    ("markup/_shown.py", "markdown_views"): PURE,
    ("markup/_shown.py", "tex_shown"): PURE,
    ("markup/structure.py", "_read"): PURE,
    ("overlap/doc_index.py", "_patterns"): CONSTANT,
    ("policy/line_reader.py", "read"): PURE,
    ("results.py", "EVENTS"): REGISTRY,
    ("results.py", "INVOCATIONS"): REGISTRY,
    ("results.py", "_OUTSIDE"): "outside a builder call only; every route call is inside one",
    ("results.py", "REGISTRY"): REGISTRY,
    ("tikz/_tips.py", "house_styles"): CONSTANT,
    ("review/verbatim_check/_source_text.py", "_PAGES"): MEMO_BY_FINGERPRINT,
    ("tex_engine.py", "_RUNNING"): (
        "live children only: a run adds and removes its own under a lock, for stop_running"
    ),
    ("version.py", "version"): CONSTANT,
}


def _module_names(tree: ast.Module) -> set[str]:
    names = set()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            names |= {target.id for target in node.targets if isinstance(target, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def _locals(function: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    arguments = function.args
    found = {arg.arg for arg in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]}
    return found | {
        node.id
        for node in ast.walk(function)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    }


def _cached(function: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for decorator in function.decorator_list:
        named = decorator.func if isinstance(decorator, ast.Call) else decorator
        if (
            named.attr if isinstance(named, ast.Attribute) else getattr(named, "id", None)
        ) in CACHES:
            return True
    return False


def _mutated(node: ast.AST) -> str | None:
    if isinstance(node, ast.Subscript) and isinstance(node.ctx, (ast.Store, ast.Del)):
        target = node.value
    elif (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in MUTATORS
    ):
        target = node.func.value
    else:
        return None
    return target.id if isinstance(target, ast.Name) else None


def _in_function(function, shared: set[str]) -> set[str]:
    found = {function.name} if _cached(function) else set()
    own = _locals(function)
    for node in ast.walk(function):
        if isinstance(node, ast.Global):
            found |= set(node.names)
        name = _mutated(node)
        if name in shared and name not in own:
            found.add(name)
    return found


def _memoised_json(tree: ast.Module) -> set[str]:
    found = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            called = node.value.func
            if getattr(called, "attr", getattr(called, "id", None)) == "MemoisedJson":
                found |= {target.id for target in node.targets if isinstance(target, ast.Name)}
    return found


def process_state(source: str) -> set[str]:
    tree = ast.parse(source)
    shared = _module_names(tree)
    found = _memoised_json(tree)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found |= _in_function(node, shared)
    return found


def census() -> set[tuple[str, str]]:
    return {
        (path.relative_to(CORE).as_posix(), name)
        for path in sorted(CORE.rglob("*.py"))
        for name in process_state(path.read_text(encoding="utf-8"))
    }


def test_every_piece_of_process_state_in_the_core_is_registered_with_its_reason():
    assert census() - set(REGISTER) == set()


def test_every_register_entry_is_still_process_state():
    assert set(REGISTER) - census() == set()


def test_the_census_finds_a_planted_memo_of_each_kind():
    source = """
import functools
from chitragupta.core.corpus.retrieval._json_cache import MemoisedJson

_SEEN = {}
_KEYS: set = set()
_LAST = None
_FILE = MemoisedJson("x")
_RULES = ("a",)


def remember(key, value):
    _SEEN[key] = value
    _KEYS.add(key)


def rebind(value):
    global _LAST
    _LAST = value


@functools.lru_cache(maxsize=None)
def loaded(path):
    return path


def local_only(_RULES):
    _RULES.append(1)
    rules = []
    rules.append(_RULES)
    return rules
"""
    assert process_state(source) == {"_SEEN", "_KEYS", "_LAST", "_FILE", "loaded"}
