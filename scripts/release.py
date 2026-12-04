#!/usr/bin/env python3
"""Builds a distributable release/chitragupta-<version>.zip.

Version comes from pyproject.toml's [project].version -- the single
source of truth for it, the same value `uv build` stamps on the wheel.

Builds the webapp first (`npm --prefix frontend ci --ignore-scripts`, then
`npm --prefix frontend run build`) and bundles its gitignored output,
assets/webapp/app/ less Vite's `.vite/` manifest, alongside every
git-tracked file (`git ls-files`, so .gitignore's exclusions --
content/parsed/, papers/bibliography.bib, .venv-full/, etc. -- are
already handled) except:

- this repo's own machinery, which does something only in a git checkout
  of it: tests/, bench/ (parser wall-clock measurement against *this*
  host's own bib corpus, which a release consumer doesn't have), and
  .github/ + .gitignore (CI config, git config and issue/PR templates).

  **Every prose document ships** -- README.md, docs/, SOUL.md, AGENTS.md,
  DEVELOPER-AGENTS.md and DEVELOPER.md -- as does `.claude/` and its genre
  skills, but not a skill marked developer-only (#1188): `demo-recorder`
  and `skill-bench` are this repository's own machinery, like `tests/`,
  and `chitragupta/core/developer_skills.py` finds them in every harness folder.
  Those genre skills cite AGENTS.md by name for the citekey invariant,
  and the docs cross-reference each other freely, so excluding any one of
  them leaves dangling references in the rest. Someone who unzips a
  release to work on the pipeline needs the developer docs as much as
  someone who cloned it.
- content/ and papers/, which do have a handful of git-tracked files
  despite mostly being gitignored (e.g. content/drafts/*.md example
  drafts) -- per-host example/personal data that shouldn't ship as
  someone else's example in a fresh release. Shipped as empty placeholder
  directories instead of omitted outright, so config.toml's default paths
  (content.dir, bib.path's parent) still resolve to something that exists
  before a first `sync` run populates them.

Also builds release/chitragupta-docker-<version>.zip: just `docker/` and
`DOCKER.md`, git-tracked only, for someone who wants the Dockerfiles
without the whole checkout -- both already ship inside the main zip
above too, since neither is in EXCLUDE_TOP_LEVEL. Not
`DOCKER-DEVELOPER.md`: that file is this repo's own build/CI
verification record, not something a Docker user needs.

Also generates README.pypi.md -- README.md with every relative link and
image rewritten to an absolute GitHub URL, pinned to this release's tag.
README.md itself stays relative-link-friendly on purpose: GitHub and the
mkdocs site (mkdocs.yml's `docs_dir: .`) are built specifically so the
same relative paths resolve identically on both, and rewriting them
there is "a thing that can be wrong" that file's own comment already
rejects for that exact reason. PyPI's renderer has no knowledge of the
GitHub repo at all, so a relative `docs/GENRE.md` link or an
`<img src="docs/logo.svg">` that works on both of those just 404s there
-- confirmed against the real, already-published chitragupta-cli
6.7.0/6.8.0/6.8.1. README.pypi.md is `pyproject.toml`'s `readme`, is
never git-tracked (.gitignore), and this is the one place it is written.

Stdlib only (tomllib, zipfile, shutil, re) -- runs with bare `python3`,
no venv, same as citation_gate.py/references.py. The terminal policy it
merges into the staged harness configs comes from this checkout's own
`chitragupta.core.terminal_profile`, which is stdlib-only too. Needs
`git` on PATH to list tracked files, and Node with `npm` to build the
webapp; nothing else.

Usage:
    python3 scripts/release.py
"""

import importlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Loaded by path, not imported: this file runs both as
# `python3 scripts/release.py` and as `scripts.release`, which put
# different directories on `sys.path` (scripts/merge_pr.py loads its
# sibling the same way). The module is stdlib-only, so this stays a
# bare-`python3` script.
_DEV_SPEC = importlib.util.spec_from_file_location(
    "developer_skills", REPO_ROOT / "chitragupta" / "core" / "developer_skills.py"
)
developer_skills = importlib.util.module_from_spec(_DEV_SPEC)
_DEV_SPEC.loader.exec_module(developer_skills)
CHECKOUT = REPO_ROOT

# Developer-only / this-repo-only material a release doesn't need to ship
# -- everything else git-tracks is fair game (see module docstring).
EXCLUDE_TOP_LEVEL = {
    "tests",
    ".github",
    ".gitignore",
    "bench",
    # Implementation plans for this repository's own PRs
    # (docs/FEATURE-ROADMAP.md is the shipped roadmap; these are the
    # working documents behind individual items). Developer-only
    # material in the same sense as `tests/` and `bench/`: a release
    # consumer working on the pipeline needs DEVELOPER-AGENTS.md and the
    # roadmap, not the half-finished plan for chitragupta PR #291. They
    # are also the one prose directory that is deliberately allowed to go
    # stale, which is the opposite of the contract every shipped document
    # here is held to.
    "plans",
    # CI config that happens to live at the root rather than under
    # .github/: it names *this* repository's SonarQube project key and
    # organisation, so in an unzipped release it is either inert or
    # actively wrong -- a scan run from there would report someone else's
    # code against prasadtalasila_chitragupta.
    "sonar-project.properties",
    # Same category, and the one root-level CI file that is worse than
    # inert in an unzipped release. It holds `after_n_builds: 2`, which is
    # a fact about *this* repository's two-leg test matrix; carried into a
    # repository whose CI makes one upload, it leaves every Codecov status
    # waiting for a second that never comes. The file's own comment names
    # that failure mode as the accepted cost here -- exporting it to
    # someone who never chose it is a different thing.
    "codecov.yml",
    # Same category again: the coverage config CI's Windows leg uses to
    # exclude the pandoc/pdflatex/pdftotext call sites its ~30
    # self-skipping tests would otherwise leave uncovered
    # (#291). Meaningful only alongside this
    # repository's own test suite, which a release doesn't ship either.
    "coveragerc-windows.toml",
    # `git blame`'s own ignore list (#362) -- meaningful only against
    # this repository's own commit history, which an unzipped release
    # doesn't carry either.
    ".git-blame-ignore-revs",
    # The npm manifest/lockfile behind assets/webapp/'s own C1/C2 ratchet
    # (scripts/webapp_code_standards.js, DEVELOPER-AGENTS.md) -- developer
    # tooling in the same sense as `tests/`, needed to run a check this
    # repository holds itself to, not to run the pipeline a release ships.
    "package.json",
    "package-lock.json",
    # Only the compiled front end ships (assets/webapp/app/), never its source.
    "frontend",
    # Lint config taken from DTaaS, which is GPL-3.0 or ICAPL 1.0: developer
    # tooling the MIT release has no need to redistribute.
    ".pylintrc",
}

# Ships as an empty placeholder directory instead of its tracked contents
# -- see module docstring.
EMPTY_TOP_LEVEL = {"content", "papers"}

APP_DIR = "assets/webapp/app"
# Vite's chunk manifest, which only the build's budget check reads. Removed here,
# before the zip and before release.yml's `uv build` packs the wheel and sdist.
BUILD_MANIFEST = f"{APP_DIR}/.vite"


def _project_table() -> dict:
    with open(REPO_ROOT / "pyproject.toml", "rb") as f:
        return tomllib.load(f)["project"]


def get_version() -> str:
    return _project_table()["version"]


def get_repository() -> str:
    return _project_table()["urls"]["Repository"]


def tracked_files() -> list[str]:
    """Every git-tracked path relative to REPO_ROOT, minus EXCLUDE_TOP_LEVEL,
    EMPTY_TOP_LEVEL (the latter ships as an empty directory instead --
    see build_release) and the developer-only skills (#1188)."""
    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z"],
        capture_output=True,
        check=True,
    )
    paths = [p for p in result.stdout.decode().split("\0") if p]
    skip = EXCLUDE_TOP_LEVEL | EMPTY_TOP_LEVEL
    dev = developer_skills.developer_skills(REPO_ROOT)
    return [
        p
        for p in paths
        if p.split("/", 1)[0] not in skip and not developer_skills.is_developer_only(p, dev)
    ]


def build_frontend() -> None:
    for args in (["ci", "--ignore-scripts"], ["run", "build"]):
        subprocess.run(["npm", "--prefix", "frontend", *args], cwd=REPO_ROOT, check=True)
    if not (REPO_ROOT / APP_DIR / "index.html").is_file():
        raise SystemExit(
            f"`npm --prefix frontend run build` wrote no {APP_DIR}/index.html; "
            "the release would ship without the webapp."
        )
    shutil.rmtree(REPO_ROOT / BUILD_MANIFEST, ignore_errors=True)


def built_app_files() -> list[str]:
    """The webapp build: gitignored, so `tracked_files()` cannot see it."""
    app = REPO_ROOT / APP_DIR
    return sorted(p.relative_to(REPO_ROOT).as_posix() for p in app.rglob("*") if p.is_file())


def checkout_module(name: str):
    if str(CHECKOUT) not in sys.path:
        sys.path.insert(0, str(CHECKOUT))
    return importlib.import_module(f"chitragupta.core.{name}")


def finish_staging(staging: Path) -> None:
    for empty_dir in EMPTY_TOP_LEVEL:
        (staging / empty_dir).mkdir(parents=True, exist_ok=True)
    profile = checkout_module("terminal_profile")
    write = checkout_module("_atomic_write").write_atomically
    for rel in profile.PROFILED:
        path = staging / rel
        if path.is_file():
            want = profile.merged(rel, json.loads(path.read_text(encoding="utf-8")), None, None)
            write(path, json.dumps(want, indent=2, ensure_ascii=False) + "\n")
    for rel, data in profile.extra_files(None, None).items():
        (staging / rel).parent.mkdir(parents=True, exist_ok=True)
        write(staging / rel, data)


def build_release() -> tuple[Path, int]:
    version = get_version()
    name = f"chitragupta-{version}"
    release_dir = REPO_ROOT / "release"
    staging = release_dir / name

    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    paths = tracked_files() + built_app_files()
    for rel_path in paths:
        src = REPO_ROOT / rel_path
        dst = staging / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    finish_staging(staging)

    zip_path = release_dir / f"{name}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(staging.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(release_dir))
            elif f.is_dir() and not any(f.iterdir()):
                # zipfile.write() only carries a directory into the archive
                # via a file inside it -- EMPTY_TOP_LEVEL's placeholders
                # have none, so they need an explicit directory entry.
                zf.writestr(zipfile.ZipInfo(f"{f.relative_to(release_dir)}/"), "")

    shutil.rmtree(staging)
    return zip_path, len(paths)


def build_docker_release() -> tuple[Path, int]:
    """Builds release/chitragupta-docker-<version>.zip: just docker/ and
    DOCKER.md, git-tracked only. The full archive above already contains
    both (neither is in EXCLUDE_TOP_LEVEL), but that means downloading
    the whole checkout just to run the toolchain or agent image -- this
    is the standalone asset for that. Not DOCKER-DEVELOPER.md: that file
    is this repo's own build/CI verification record, not something a
    Docker user needs (see its own header)."""
    version = get_version()
    name = f"chitragupta-docker-{version}"
    release_dir = REPO_ROOT / "release"
    release_dir.mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "docker", "DOCKER.md"],
        capture_output=True,
        check=True,
    )
    paths = [p for p in result.stdout.decode().split("\0") if p]

    zip_path = release_dir / f"{name}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel_path in sorted(paths):
            zf.write(REPO_ROOT / rel_path, f"{name}/{rel_path}")

    return zip_path, len(paths)


def render_pypi_readme(version: str) -> str:
    """README.md, with every relative link and image rewritten to an
    absolute GitHub URL pinned to `v<version>` -- see the module
    docstring for why README.md itself is not the thing to change.
    """
    text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    repository = get_repository()
    tag = f"v{version}"
    blob = f"{repository}/blob/{tag}/"
    raw = repository.replace("github.com", "raw.githubusercontent.com") + f"/{tag}/"

    # <img src="..."> / <source srcset="..."> in the centred logo block,
    # the only raw-HTML asset references in the file.
    text = re.sub(
        r'(src|srcset)="(?!https?://)([^"]+)"', lambda m: f'{m.group(1)}="{raw}{m.group(2)}"', text
    )

    # Markdown [text](target) links -- skip ones already absolute and
    # the in-page #anchor ones (the table of contents).
    def _rewrite_link(match: "re.Match") -> str:
        label, target = match.group(1), match.group(2)
        if target.startswith(("http://", "https://", "#")):
            return match.group(0)
        return f"[{label}]({blob}{target})"

    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _rewrite_link, text)


def main() -> int:
    version = get_version()
    build_frontend()
    zip_path, n_files = build_release()
    print(f"Release archive: {zip_path} ({n_files} files)")
    docker_zip_path, n_docker_files = build_docker_release()
    print(f"Docker archive: {docker_zip_path} ({n_docker_files} files)")
    pypi_readme = REPO_ROOT / "README.pypi.md"
    pypi_readme.write_text(render_pypi_readme(version), encoding="utf-8")
    print(f"PyPI readme: {pypi_readme}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
