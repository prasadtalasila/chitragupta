"""Run one slice of plans/1281-core-move.md: `python scripts/core_move.py <slice>`.

Moves each entry with `git mv`, rewrites what names it, formats the Python
it touched and prints every edit and refusal. Deterministic, and a second
run on its own output changes nothing. Exits 1 if any site was refused.

`--verify <base>` moves nothing: it lists the changed Python files whose
syntax trees differ from `<base>` once the slice's renames are applied.
"""

import argparse
import ast
import importlib.util
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MAPPING = Path(__file__).with_name("core_move.toml")
TEXT_SUFFIXES = frozenset(
    {".py", ".md", ".toml", ".yml", ".yaml", ".sh", ".js", ".mjs", ".json", ".txt", ".mmd"}
)


def _load_rewrite():
    spec = importlib.util.spec_from_file_location(
        "core_move_rewrite", Path(__file__).with_name("core_move_rewrite.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rewrite = _load_rewrite()


@dataclass
class Report:
    moved: list = field(default_factory=list)
    packages: list = field(default_factory=list)
    files: dict = field(default_factory=dict)
    refused: list = field(default_factory=list)

    def render(self, name):
        lines = [f"core_move {name}: {len(self.moved)} moved, {len(self.files)} files rewritten"]
        lines += [f"  moved {old} -> {new}" for old, new in self.moved]
        lines += [f"  created {path}" for path in self.packages]
        for path, edits in sorted(self.files.items()):
            counts = ", ".join(f"{kind} {count}" for kind, count in sorted(edits.items()))
            lines.append(f"  rewrote {path}: {counts}")
        lines += [f"  refused {site}" for site in self.refused]
        return "\n".join(lines)


def load_slice(name, mapping=MAPPING):
    data = tomllib.loads(mapping.read_text(encoding="utf-8"))
    if name not in data["slices"]:
        raise SystemExit(f"core_move: {mapping.name} has no slice {name!r}")
    chosen = data["slices"][name]
    moves = [tuple(pair) for pair in chosen.get("moves", [])]
    shims = frozenset(chosen.get("shims", []))
    plan = rewrite.Plan(
        modules=rewrite.module_pairs(moves),
        paths=sorted({*moves, *(tuple(pair) for pair in chosen.get("paths", []))}),
        entry_points=frozenset(data.get("entry_points", [])),
        decisions=dict(chosen.get("decisions", {})),
    )
    return moves, plan, tuple(data.get("skip", [])), shims


def _git(root, *args):
    done = subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, encoding="utf-8"
    )
    return done.stdout


def _is_python(path):
    return path.endswith(".py") or "." not in path.rsplit("/", 1)[-1]


def move(root, moves, report, shims=frozenset()):
    for old, new in moves:
        source, target = root / old, root / new
        if target.exists() and (old in shims or not source.exists()):
            continue
        if target.exists() or not source.exists():
            raise SystemExit(f"core_move: cannot move {old} -> {new}")
        target.parent.mkdir(parents=True, exist_ok=True)
        _git(root, "mv", old, new)
        report.moved.append((old, new))


def add_packages(root, moves, report):
    parents = {tuple(new.split("/")[:-1]) for _, new in moves if _is_python(new)}
    for parts in sorted(parents):
        for depth in range(2, len(parts) + 1):
            init = "/".join((*parts[:depth], "__init__.py"))
            if not (root / init).exists():
                (root / init).write_bytes(b"")
                _git(root, "add", init)
                report.packages.append(init)


def _tracked(root, skip):
    names = _git(root, "ls-files", "-z").split("\0")
    return [
        name
        for name in sorted(names)
        if Path(name).suffix in TEXT_SUFFIXES and not name.startswith(skip)
    ]


def _rewritten(name, text, plan, anchored, report):
    if name.endswith(".py"):
        result = rewrite.rewrite_python(text, name, plan)
        report.refused.extend(result.refused)
    else:
        result = rewrite.rewrite_text(text, plan)
    if name in anchored and rewrite.anchor_repo_root(result.text) != result.text:
        result.text = rewrite.anchor_repo_root(result.text)
        result.edits["repo_root"] = 1
    if result.edits:
        report.files[name] = result.edits
    return result.text


def rewrite_tree(root, moves, plan, skip, report):
    anchored = {new for _, new in moves if new.startswith("tests/") and new.endswith(".py")}
    for name in _tracked(root, skip):
        path = root / name
        text = path.read_bytes().decode("utf-8")
        new = _rewritten(name, text, plan, anchored, report)
        if new != text:
            path.write_bytes(new.encode("utf-8"))


def format_python(root, names):
    files = sorted(name for name in names if name.endswith(".py"))
    if files:
        subprocess.run(
            [sys.executable, "-m", "ruff", "format", "--quiet", *files], cwd=root, check=True
        )


def _module(name, plan):
    return (plan and rewrite.renamed(name, plan.modules)) or name


def _string(value, plan):
    whole = rewrite.renamed(value, plan.modules)
    if whole and value not in plan.entry_points:
        return whole
    for old, new in plan.paths:
        value = re.sub(rf"(?<![\w/.-]){re.escape(old)}(?=/|\.(?!\w)|[^\w./-]|$)", new, value)

    def dotted(match):
        before = value[max(0, match.start() - 8) : match.start()]
        if match.group(0) in plan.entry_points or rewrite.AFTER_DASH_M.search(before):
            return match.group(0)
        return _module(match.group(0), plan)

    return rewrite.DOTTED.sub(dotted, value)


def _flat_import(node, plan):
    if isinstance(node, ast.Import):
        pairs = [(alias.name, alias.asname) for alias in node.names]
    elif isinstance(node, ast.ImportFrom) and not node.level:
        pairs = [
            (f"{node.module}.{alias.name}", alias.asname or alias.name) for alias in node.names
        ]
    else:
        return [node]
    return [ast.Import(names=[ast.alias(_module(name, plan), asname)]) for name, asname in pairs]


def _canonicalise(tree, plan):
    quiet = rewrite.quiet_strings(tree)
    for node in ast.walk(tree):
        if plan and isinstance(node, ast.Constant) and isinstance(node.value, str):
            node.value = node.value if id(node) in quiet else _string(node.value, plan)
    for node in ast.walk(tree):
        for name, value in ast.iter_fields(node):
            if isinstance(value, list) and any(isinstance(v, ast.stmt) for v in value):
                setattr(node, name, _sorted_runs([f for v in value for f in _flat_import(v, plan)]))
    return tree


def _sorted_runs(statements):
    result, run = [], []
    for stmt in [*statements, None]:
        if isinstance(stmt, ast.Import):
            run.append(stmt)
            continue
        result += sorted(run, key=ast.dump) + ([stmt] if stmt else [])
        run = []
    return result


def _chains(text, paths):
    for old, new in paths:
        chain = r"\s*/\s*".join(f'"{re.escape(part)}"' for part in old.split("/"))
        text = re.sub(chain, " / ".join(f'"{part}"' for part in new.split("/")), text)
    return text


def canonical(text, plan=None, anchored=False):
    if plan:
        text = _chains(rewrite.anchor_repo_root(text) if anchored else text, plan.paths)
    return ast.dump(_canonicalise(ast.parse(text), plan))


def _old_path(path, moves):
    for old, new in sorted(moves, key=lambda move: len(move[1]), reverse=True):
        if path == new or path.startswith(new + "/"):
            return old + path[len(new) :]
    return path


def _listed(root, *args):
    return _git(root, *args, "-z", "--", "*.py").split("\0")[:-1]


def _changed(root, base):
    fields = _listed(root, "diff", "--name-status", "--no-renames", base)
    changed = dict(zip(fields[1::2], fields[::2]))
    changed.update(dict.fromkeys(_listed(root, "ls-files", "--others", "--exclude-standard"), "A"))
    return changed


def _base_text(root, base, path):
    try:
        return _git(root, "show", f"{base}:{path}")
    except subprocess.CalledProcessError:
        return None


def verify(root, moves, plan, base):
    changed = _changed(root, base)
    sources = {_old_path(path, moves) for path, status in changed.items() if status != "D"}
    anchored = {new for _, new in moves if new.startswith("tests/") and new.endswith(".py")}
    found = {"equal": [], "differ": [], "added": [], "deleted": []}
    for path, status in sorted(changed.items()):
        if status == "D":
            if path not in sources:
                found["deleted"].append(path)
            continue
        old = _base_text(root, base, _old_path(path, moves))
        if old is None:
            found["added"].append(path)
            continue
        new = (root / path).read_bytes().decode("utf-8")
        same = canonical(old, plan, path in anchored) == canonical(new)
        found["equal" if same else "differ"].append(path)
    return found


def render_verify(name, base, found):
    counts = ", ".join(f"{len(paths)} {kind}" for kind, paths in found.items())
    lines = [f"core_move {name} --verify {base}: {counts}"]
    lines += [f"  {kind} {path}" for kind in ("differ", "added", "deleted") for path in found[kind]]
    return "\n".join(lines)


def main(argv=None, root=REPO_ROOT, mapping=MAPPING):
    parser = argparse.ArgumentParser(
        prog="core_move.py", description="Run one slice of plans/1281-core-move.md."
    )
    parser.add_argument("slice", help="a [slices.<name>] table in scripts/core_move.toml")
    parser.add_argument(
        "--verify",
        metavar="BASE",
        help="move nothing; list the Python files whose syntax trees differ from BASE",
    )
    args = parser.parse_args(argv)
    moves, plan, skip, shims = load_slice(args.slice, mapping)
    if args.verify:
        print(render_verify(args.slice, args.verify, verify(root, moves, plan, args.verify)))
        return 0
    report = Report()
    move(root, moves, report, shims)
    add_packages(root, moves, report)
    rewrite_tree(root, moves, plan, skip, report)
    format_python(root, report.files)
    print(report.render(args.slice))
    return 1 if report.refused else 0


if __name__ == "__main__":
    sys.exit(main())
