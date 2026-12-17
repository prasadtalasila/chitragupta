#!/usr/bin/env python3
"""Find what a real project's drafts can demonstrate, as discovery.json.

Copies the project's drafts, dossiers, specs, ledger and config to a
throwaway directory, reads `content/drafts/` and the matching dossiers and specs, runs the
read-only commands that decide each choice (the gate, `spec align`, a
dry-run `draft carry`), and picks: a gate-passing draft with a dossier
(`focus`), a book whose outline parses (`book`), and a section of one draft
that carries into a chapter of that book (`carry`). A choice nothing
supports is null; the tours then try it anyway and report the failure.

Needs the interpreter that runs chitragupta; stdlib otherwise.

Usage:
    discover.py PROJECT --py PYTHON --repo REPO [--out FILE] [--tries N]
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

SKIP = ("/figures/", "/code/", "/img/")
HEADING = re.compile(r"^## (.+?)\s*$")
CITATIONS = re.compile(r"(\d+) citation")
CITEKEY = re.compile(r"\[@([A-Za-z0-9_:.-]+?)[\];,]")


def run(project, py, repo, *argv):
    env = {**os.environ, "PYTHONPATH": repo, "CHITRAGUPTA_PROJECT": str(project)}
    done = subprocess.run(
        [py, "-m", *argv], cwd=project, env=env, capture_output=True, text=True, check=False
    )
    return done.returncode, done.stdout + done.stderr


def drafts(project):
    root = Path(project) / "content" / "drafts"
    found = sorted(p for p in root.rglob("*") if p.suffix in (".md", ".tex") and p.is_file())
    return [
        p.relative_to(project).as_posix()
        for p in found
        if not any(part in p.as_posix() for part in SKIP) and p.name != "README.md"
    ]


def dossier_of(rel):
    return "content/dossiers/" + rel.removeprefix("content/drafts/").rsplit(".", 1)[0]


def genre(project, rel):
    scope = Path(project) / dossier_of(rel) / "scope.md"
    if not scope.is_file():
        return None
    for line in scope.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("- genre:"):
            return line.split(":", 1)[1].strip() or None
    return None


def gated(project, py, repo, rel):
    code, text = run(project, py, repo, "chitragupta.draft", "gate", rel)
    found = CITATIONS.search(text)
    return code == 0 and text.lstrip().startswith(("OK", "WARNING")), int(found[1]) if found else 0


def books(project):
    specs = Path(project) / "content" / "specs"
    found = (
        "content/drafts/" + p.parent.relative_to(specs).as_posix() for p in specs.rglob("spec.md")
    )
    return sorted(book for book in found if (Path(project) / book).is_dir())


def parses(project, py, repo, book):
    code, text = run(project, py, repo, "chitragupta.draft", "spec", "align", book)
    return code == 0 and "does not parse" not in text and "problem(s)" not in text


def headings(project, rel, limit):
    text = (Path(project) / rel).read_text(encoding="utf-8")
    return [m[1] for line in text.splitlines() if (m := HEADING.match(line))][:limit]


def carries(project, py, repo, source, target, section):
    code, text = run(
        project, py, repo, "chitragupta.draft", "carry", source, target, "--section", section
    )
    return code == 0 and "dry run" in text


def citekey(project, rel):
    found = CITEKEY.search((Path(project) / rel).read_text(encoding="utf-8"))
    return found[1] if found else None


def figure(project):
    found = sorted((Path(project) / "content" / "drafts").rglob("figures/*.tex"))
    return found[0].relative_to(project).as_posix() if found else None


def pick_carry(project, py, repo, sources, targets, tries):
    for target in targets:
        for source in sources:
            for section in headings(project, source, 4):
                if tries <= 0:
                    return None
                tries -= 1
                if carries(project, py, repo, source, target, section):
                    return {"source": source, "section": section, "target": target}
    return None


def discover(project, py, repo, tries=120):
    rows = []
    for rel in drafts(project):
        ok, count = gated(project, py, repo, rel)
        has = (Path(project) / dossier_of(rel)).is_dir()
        rows.append(
            {
                "path": rel,
                "genre": genre(project, rel),
                "dossier": has,
                "gate": ok,
                "citations": count,
            }
        )
    found = []
    for book in books(project):
        chapters = [r["path"] for r in rows if Path(r["path"]).parent.as_posix() == book]
        found.append(
            {"path": book, "parses": parses(project, py, repo, book), "chapters": chapters}
        )
    inside = {c for b in found for c in b["chapters"]}
    ready = [r for r in rows if r["gate"] and r["dossier"] and r["path"].endswith(".md")]
    focus = max(
        (r for r in ready if r["path"] not in inside), key=lambda r: r["citations"], default=None
    )
    book = next((b for b in found if b["parses"]), found[0] if found else None)
    targets = [r["path"] for r in ready if book and r["path"] in book["chapters"]]
    sources = [r["path"] for r in ready if r["path"] not in inside]
    return {
        "citekey": citekey(project, focus["path"]) if focus else None,
        "figure": figure(project),
        "drafts": rows,
        "books": found,
        "focus": focus["path"] if focus else None,
        "book": book["path"] if book else None,
        "carry": pick_carry(project, py, repo, sources, targets, tries),
    }


def copy_of(project, target):
    """The files the tours read, in `target`, so no command runs in (or
    imports from) the real project's own directory."""
    source, target = Path(project), Path(target)
    (target / "papers").mkdir(parents=True)
    (target / "content").mkdir()
    shutil.copy(source / "config.toml", target / "config.toml")
    shutil.copy(source / "papers" / "bibliography.bib", target / "papers" / "bibliography.bib")
    shutil.copy(source / "content" / "ledger.sqlite", target / "content" / "ledger.sqlite")
    for name in ("drafts", "dossiers", "specs"):
        shutil.copytree(source / "content" / name, target / "content" / name)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project")
    parser.add_argument("--py", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--out")
    parser.add_argument("--tries", type=int, default=120)
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory() as work:
        copy_of(args.project, Path(work) / "project")
        found = discover(Path(work) / "project", args.py, args.repo, args.tries)
    text = json.dumps(found, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
