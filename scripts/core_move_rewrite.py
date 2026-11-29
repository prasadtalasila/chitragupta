"""The text and `ast` rewrites behind `scripts/core_move.py`.

Every rewrite is a splice into the original text, so a line nothing maps
keeps its bytes. Only names in the slice's mapping are touched.
"""

import ast
import re
from dataclasses import dataclass, field

DOTTED = re.compile(r"(?<![\w.])(?:chitragupta|tests)(?:\.\w+)+")
AFTER_DASH_M = re.compile(r"-m['\"]?\s*,?\s*['\"]?$")
_REPO_ROOT_EXPR = "Path(__file__).resolve().parent.parent"
_REPO_ROOT_IMPORT = "from tests.conftest import REPO_ROOT"


@dataclass
class Plan:
    modules: dict
    paths: list
    entry_points: frozenset = frozenset()
    decisions: dict = field(default_factory=dict)


@dataclass
class Result:
    text: str
    edits: dict = field(default_factory=dict)
    refused: list = field(default_factory=list)


def module_of(path):
    parts = path.removesuffix(".py").split("/")
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def module_pairs(moves):
    return {
        module_of(old): module_of(new)
        for old, new in moves
        if old.endswith(".py") or "." not in old.rsplit("/", 1)[-1]
    }


def renamed(name, modules):
    for old in sorted(modules, key=len, reverse=True):
        if name == old or name.startswith(old + "."):
            return modules[old] + name[len(old) :]
    return None


class _Source:
    def __init__(self, text):
        self.text = text
        self.starts = [0, *(m.end() for m in re.finditer("\n", text))]

    def offset(self, line, col):
        begin = self.starts[line - 1]
        end = self.text.find("\n", begin)
        row = self.text[begin : None if end < 0 else end]
        return begin + len(row.encode("utf-8")[:col].decode("utf-8"))

    def span(self, node):
        return (
            self.offset(node.lineno, node.col_offset),
            self.offset(node.end_lineno, node.end_col_offset),
        )


class _PythonPass:
    def __init__(self, text, path, plan):
        self.source, self.path, self.plan = _Source(text), path, plan
        self.text = text
        self.edits, self.protected, self.refused = [], [], []

    def splice(self, start, end, new, kind):
        self.edits.append((start, end, new, kind))
        self.protected.append((start, end))

    def run(self):
        tree = ast.parse(self.text)
        quiet = quiet_strings(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self.plain_import(node)
            elif isinstance(node, ast.ImportFrom) and not node.level:
                self.from_import(node)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                self.string(node, id(node) in quiet)

    def plain_import(self, node):
        for alias in node.names:
            new = renamed(alias.name, self.plan.modules)
            if new:
                start, _ = self.source.span(alias)
                self.splice(start, start + len(alias.name), new, "import")
        self.protected.append(self.source.span(node))

    def from_import(self, node):
        start, end = self.source.span(node)
        self.protected.append((start, end))
        new = renamed(node.module, self.plan.modules)
        if new:
            at = start + re.match(r"from\s+", self.text[start:end]).end()
            self.splice(at, at + len(node.module), new, "import")
            return
        groups = _split_from(node, self.plan.modules)
        if list(groups) != [node.module]:
            end, suffix = self.comments(start, end)
            indent = "\n" + " " * node.col_offset
            lines = [line + suffix for line in _from_lines(groups)]
            self.splice(start, end, indent.join(lines), "import")

    def comments(self, start, end):
        found = re.findall(r"#[^\n]*", self.text[start:end])
        trailing = re.match(r"[ \t]*(#[^\n]*)", self.text[end:])
        if trailing:
            found.append(trailing.group(1))
            end += trailing.end()
        unique = dict.fromkeys(comment.rstrip() for comment in found)
        return end, "".join(f"  {comment}" for comment in unique)

    def string(self, node, quiet):
        start, end = self.source.span(node)
        new = None if quiet else renamed(node.value, self.plan.modules)
        if new and node.value in self.plan.entry_points:
            new = self.decide(node)
            quiet = new is None
        if quiet:
            self.protected.append((start, end))
        else:
            self.protect_after_dash_m(node.value, start, end)
        if not new:
            return
        segment = self.text[start:end]
        if node.value not in segment:
            self.refused.append(f"{self.path}:{node.lineno}: {node.value!r} is not one literal")
            self.protected.append((start, end))
            return
        self.splice(start, end, segment.replace(node.value, new, 1), "string")

    def protect_after_dash_m(self, value, start, end):
        segment = self.text[start:end]
        for match in DOTTED.finditer(value):
            if not AFTER_DASH_M.search(value[max(0, match.start() - 8) : match.start()]):
                continue
            if segment.count(match.group(0)) != value.count(match.group(0)):
                self.protected.append((start, end))
                return
            at = -1
            for _ in range(value[: match.start()].count(match.group(0)) + 1):
                at = segment.find(match.group(0), at + 1)
            self.protected.append((start + at, start + at + len(match.group(0))))

    def decide(self, node):
        site = f"{self.path}:{node.lineno}"
        decision = self.plan.decisions.get(site)
        if decision is None:
            self.refused.append(f"{site}: {node.value!r} is a public entry point")
        return None if decision in (None, "keep") else decision


def quiet_strings(tree):
    quiet = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.List, ast.Tuple, ast.Call)):
            items = node.args if isinstance(node, ast.Call) else node.elts
            for before, item in zip(items, items[1:]):
                if isinstance(before, ast.Constant) and before.value == "-m":
                    quiet.update(id(n) for n in ast.walk(item))
        if isinstance(node, ast.Call) and _is_get_logger(node.func):
            quiet.update(id(n) for arg in node.args for n in ast.walk(arg))
        if isinstance(node, ast.keyword) and node.arg == "logger":
            quiet.update(id(n) for n in ast.walk(node.value))
    return quiet


def _is_get_logger(func):
    return getattr(func, "attr", getattr(func, "id", None)) == "getLogger"


def _split_from(node, modules):
    groups = {}
    for alias in node.names:
        new = renamed(f"{node.module}.{alias.name}", modules)
        parent, name = new.rsplit(".", 1) if new else (node.module, alias.name)
        asname = alias.asname or (alias.name if name != alias.name else None)
        groups.setdefault(parent, []).append((name, asname))
    return groups


def _from_lines(groups):
    return [
        f"from {parent} import "
        + ", ".join(f"{name} as {asname}" if asname else name for name, asname in names)
        for parent, names in groups.items()
    ]


def _overlaps(start, end, spans):
    return any(start < b and a < end for a, b in spans)


def _path_patterns(paths):
    for old, new in paths:
        yield rf"(?<![\w/.-]){re.escape(old)}(?=/|\.(?!\w)|[^\w./-]|$)", new
        if "*" not in old:
            chain = r"\s*/\s*".join(f'"{re.escape(part)}"' for part in old.split("/"))
            yield chain, " / ".join(f'"{part}"' for part in new.split("/"))


def _text_edits(text, plan, protected):
    edits = []
    for pattern, new in _path_patterns(plan.paths):
        for match in re.finditer(pattern, text):
            if not _overlaps(match.start(), match.end(), protected):
                edits.append((match.start(), match.end(), new, "path"))
    for match in DOTTED.finditer(text):
        new = renamed(match.group(0), plan.modules)
        after_dash_m = AFTER_DASH_M.search(text[max(0, match.start() - 8) : match.start()])
        if not new or after_dash_m or match.group(0) in plan.entry_points:
            continue
        if not _overlaps(match.start(), match.end(), protected):
            edits.append((match.start(), match.end(), new, "dotted"))
    return edits


def _apply(text, edits):
    result = Result(text)
    last_start = len(text) + 1
    for start, end, new, kind in sorted(edits, key=lambda e: (e[0], e[1]), reverse=True):
        if end > last_start or text[start:end] == new:
            continue
        result.text = result.text[:start] + new + result.text[end:]
        result.edits[kind] = result.edits.get(kind, 0) + 1
        last_start = start
    return result


def rewrite_python(text, path, plan):
    pass_ = _PythonPass(text, path, plan)
    pass_.run()
    result = _apply(text, pass_.edits + _text_edits(text, plan, pass_.protected))
    result.refused = pass_.refused
    return result


def rewrite_text(text, plan):
    return _apply(text, _text_edits(text, plan, []))


def _imports_repo_root(tree):
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module == "tests.conftest"
        and any(alias.name == "REPO_ROOT" for alias in node.names)
        for node in tree.body
    )


def anchor_repo_root(text):
    if _REPO_ROOT_EXPR not in text:
        return text
    assignment = re.compile(rf"^REPO_ROOT\s*=\s*{re.escape(_REPO_ROOT_EXPR)}\n", re.MULTILINE)
    text = assignment.sub("", text).replace(_REPO_ROOT_EXPR, "REPO_ROOT")
    tree = ast.parse(text)
    if _imports_repo_root(tree):
        return text
    imports = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    lines = text.split("\n")
    at = imports[-1].end_lineno if imports else 0
    return "\n".join([*lines[:at], _REPO_ROOT_IMPORT, *lines[at:]])
