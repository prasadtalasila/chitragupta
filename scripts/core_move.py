"""Run one slice of plans/1281-core-move.md: `python scripts/core_move.py <slice>`.

Moves each entry with `git mv`, rewrites what names it, formats the Python
it touched and prints every edit and refusal. Deterministic, and a second
run on its own output changes nothing. Exits 1 if any site was refused.
"""

import argparse
import importlib.util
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
    plan = rewrite.Plan(
        modules=rewrite.module_pairs(moves),
        paths=sorted({*moves, *(tuple(pair) for pair in chosen.get("paths", []))}),
        entry_points=frozenset(data.get("entry_points", [])),
        decisions=dict(chosen.get("decisions", {})),
    )
    return moves, plan, tuple(data.get("skip", []))


def _git(root, *args):
    done = subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, encoding="utf-8"
    )
    return done.stdout


def _is_python(path):
    return path.endswith(".py") or "." not in path.rsplit("/", 1)[-1]


def move(root, moves, report):
    for old, new in moves:
        source, target = root / old, root / new
        if target.exists() and not source.exists():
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


def main(argv=None, root=REPO_ROOT, mapping=MAPPING):
    parser = argparse.ArgumentParser(
        prog="core_move.py", description="Run one slice of plans/1281-core-move.md."
    )
    parser.add_argument("slice", help="a [slices.<name>] table in scripts/core_move.toml")
    args = parser.parse_args(argv)
    moves, plan, skip = load_slice(args.slice, mapping)
    report = Report()
    move(root, moves, report)
    add_packages(root, moves, report)
    rewrite_tree(root, moves, plan, skip, report)
    format_python(root, report.files)
    print(report.render(args.slice))
    return 1 if report.refused else 0


if __name__ == "__main__":
    sys.exit(main())
