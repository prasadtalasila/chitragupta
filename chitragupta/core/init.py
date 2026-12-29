"""`chitragupta init`: scaffold a project directory from an installed wheel, the same one the
release zip ships.

A harness config the person already had gets the shipped hooks and the terminal policy only after
`confirm` says yes, in one write, and keeps their own entries where they were.
`TOP_LEVEL` is an allowlist and `scripts/release.py`'s `EXCLUDE_TOP_LEVEL` a denylist;
`tests/core/test_init.py` checks both against `DELIBERATE_DIFFERENCES`.
"""

import json
import re
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

import chitragupta
from chitragupta.core import terminal_profile
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.developer_skills import developer_skills, is_developer_only
from chitragupta.core.policy import guard
from chitragupta.core.refusals import Refusal

# Not imported from config: it raises without a `config.toml`, which is exactly the state `init`
# fixes.
PACKAGE_ROOT = Path(chitragupta.__file__).resolve().parent
SOURCE_ROOT = PACKAGE_ROOT.parent

# The copied assets/ are for the user to edit; the pipeline keeps reading the installed ones.
COPY_VERBATIM = (
    ".claude",
    "docs",
    "assets",
    "AGENTS.md",
    "CLAUDE.md",
    "SOUL.md",
    "README.md",
    "DOCKER.md",
)


# `.claude/` holds the hook scripts all three harnesses launch.
HARNESS_TREES = (".codex", ".agents", ".opencode")
POLICY_FILE = ".opencode/chitragupta/policy.json"
LEFT_OUT = "run chitragupta init again to add it"
MERGED_IN = "the hooks and terminal policy"


class ScaffoldSourceMissing(Refusal):
    pass


class ScaffoldTargetUnsafe(Refusal):
    pass


# A hook's child runs from the project root, first on `sys.path`, so either name would shadow the
# installed package. .claude/hooks/safe_path.py refuses it too.
SHADOWING_NAMES = ("chitragupta", "chitragupta.py")


# Scaffolded prose says `python -P`, so a `chitragupta/` planted in the project is never imported
# in place of the install. These three document `-m` itself and stay as they are.
KEEPS_PLAIN_M = ("docs/CLI.md", "docs/HOOKS.md", "docs/PACKAGING.md")
MODULE_FORM = re.compile(r"\b(python3?)(\s+)(-m\s+chitragupta\b|-c\s)")


# config.toml is gitignored per-user data, so init writes it from the tracked template.
CONFIG_EXAMPLE = "config.toml.example"
CONFIG_DEST = "config.toml"

# `[style].acronyms` points here with acronym expansion on, so without the file a live setting
# reads nothing. The vendored floor stays in the package.
ACRONYMS_EXAMPLE = "assets/style/acronyms.toml.example"
ACRONYMS_DEST = "content/acronyms.toml"

# So config.toml's default paths exist before a first `corpus sync`.
EMPTY_DIRS = (
    "papers",
    "content/drafts",
    "content/dossiers",
    "content/specs",
    "content/review",
    "content/rendered",
)

TOP_LEVEL = frozenset(
    {CONFIG_DEST, CONFIG_EXAMPLE, *COPY_VERBATIM, *HARNESS_TREES, "papers", "content"}
)

# What release.py's zip ships that `init` deliberately does not scaffold.
DELIBERATE_DIFFERENCES = frozenset(
    {
        # Checkout-only machinery, or version facts pip resolves itself.
        "uv.lock",
        "pyproject.toml",
        "scripts",
        "docker",
        "mkdocs.yml",
        ".gitattributes",
        ".markdownlint.yaml",
        ".opencodereview",
        "code-standards-register.toml",
        # Setting a drafting user's `core.hooksPath` would be a surprise.
        "git-hooks",
        "DEVELOPER-AGENTS.md",
        "DEVELOPER.md",
        "DOCKER-DEVELOPER.md",
        "LICENSE",
        "THIRD-PARTY-NOTICES.md",
        "licenses",
        "CITATION.cff",
        "chitragupta",
    }
)


def gets_dash_p(src: Path) -> bool:
    return src.suffix == ".md" and src.relative_to(SOURCE_ROOT).as_posix() not in KEEPS_PLAIN_M


def _copy(src: Path, dst: Path) -> None:
    """Bytes in and out, so a file's own line endings and encoding survive."""
    shutil.copy2(src, dst)
    if gets_dash_p(src):
        text = dst.read_bytes().decode("utf-8")
        dst.write_bytes(MODULE_FORM.sub(r"\1\2-P \3", text).encode("utf-8"))


def _write_one(src: Path, dst: Path, *, force: bool, dry_run: bool) -> str:
    """An existing file survives unless `force`."""
    if not dst.exists():
        verb = "would create" if dry_run else "created"
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            _copy(src, dst)
        return f"{verb}: {dst}"
    if not force:
        return f"exists, unchanged: {dst}"
    verb = "would overwrite" if dry_run else "overwrote"
    if not dry_run:
        _copy(src, dst)
    return f"{verb}: {dst}"


def _write_tree(src: Path, dst: Path, *, force: bool, dry_run: bool) -> list[str]:
    """Copied file by file, so `--force` never deletes a user's own file in a tree."""
    if src.is_file():
        return [_write_one(src, dst, force=force, dry_run=dry_run)]
    # `.claude/worktrees/` exists only where the install is an editable checkout.
    skip = developer_skills(SOURCE_ROOT) | {".claude/worktrees"}
    return [
        _write_one(f, dst / f.relative_to(src), force=force, dry_run=dry_run)
        for f in sorted(src.rglob("*"))
        if f.is_file()
        and "__pycache__" not in f.parts
        and not is_developer_only(f.relative_to(SOURCE_ROOT).as_posix(), skip)
    ]


def _write_data(data: bytes, dst: Path, *, force: bool, dry_run: bool) -> str:
    existed = dst.exists()
    if existed and not force:
        return f"exists, unchanged: {dst}"
    if dry_run:
        return f"would {'overwrite' if existed else 'create'}: {dst}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    return f"{'overwrote' if existed else 'created'}: {dst}"


def _settle(
    path: Path, data: bytes, *, fresh: bool, dry_run: bool, confirm: Callable[[Path], bool]
) -> str:
    if dry_run:
        return f"would {'add' if fresh else 'ask to add'} {MERGED_IN}: {path}"
    if not fresh and not confirm(path):
        return f"left without {MERGED_IN}: {path} ({LEFT_OUT})"
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(path, data)
    return f"added {MERGED_IN}: {path}"


def _profiled(
    dest: Path, rel: str, *, fresh: bool, dry_run: bool, confirm: Callable[[Path], bool]
) -> list[str]:
    path = dest / rel
    try:
        shipped = json.loads((SOURCE_ROOT / rel).read_text(encoding="utf-8"))
        current = shipped if fresh else json.loads(path.read_text(encoding="utf-8"))
        hooked = terminal_profile.with_shipped_hooks(rel, current, shipped)
        want = terminal_profile.merged(rel, hooked, sys.executable, dest.resolve())
    except (OSError, terminal_profile.ProfileUnmergeable) as exc:
        return [f"left without {MERGED_IN}: {path} ({exc})"]
    except ValueError as exc:
        return [f"left without {MERGED_IN}: {path} (not valid JSON: {exc})"]
    if want == current:
        return []
    data = (json.dumps(want, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return [_settle(path, data, fresh=fresh, dry_run=dry_run, confirm=confirm)]


def _terminal_policy(
    dest: Path, existed: set[str], *, force: bool, dry_run: bool, confirm: Callable[[Path], bool]
) -> list[str]:
    report = []
    declined = False
    for rel in terminal_profile.PROFILED:
        fresh = force or rel not in existed
        lines = _profiled(dest, rel, fresh=fresh, dry_run=dry_run, confirm=confirm)
        if rel == terminal_profile.PROFILED[2]:
            declined = any(line.endswith(f"({LEFT_OUT})") for line in lines)
        report.extend(lines)
    for rel, data in terminal_profile.extra_files(sys.executable, dest.resolve()).items():
        path = dest / rel
        if declined:
            report.append(f"left without {MERGED_IN}: {path} ({LEFT_OUT})")
        elif rel != POLICY_FILE:
            report.append(_write_data(data, path, force=force, dry_run=dry_run))
        elif rel in existed and not force and path.read_bytes() == data:
            report.append(f"exists, unchanged: {path}")
        else:
            fresh = force or rel not in existed
            report.append(_settle(path, data, fresh=fresh, dry_run=dry_run, confirm=confirm))
    return report


def _write_empty_dir(dst: Path, *, dry_run: bool) -> str:
    if dst.is_dir():
        return f"exists, unchanged: {dst}/"
    if not dry_run:
        dst.mkdir(parents=True)
    return f"{'would create' if dry_run else 'created'}: {dst}/"


def _no(_path: Path) -> bool:
    return False


def scaffold(
    dest: Path,
    *,
    force: bool = False,
    dry_run: bool = False,
    confirm: Callable[[Path], bool] = _no,
) -> list[str]:
    """Returns the report in every mode, so `--dry-run` prints exactly the tree a real run
    writes.
    """
    missing = [
        name
        for name in (*COPY_VERBATIM, *HARNESS_TREES, CONFIG_EXAMPLE, ACRONYMS_EXAMPLE)
        if not (SOURCE_ROOT / name).exists()
    ]
    if missing:
        # Before anything is written: a scaffold missing the gate hook must never report success.
        raise ScaffoldSourceMissing(
            f"this installation is missing {', '.join(missing)}, so the scaffold "
            f"it would write is incomplete. Expected under {SOURCE_ROOT}. "
            "Reinstall chitragupta-cli, or run from a git checkout."
        )
    if dest.exists() and not dest.is_dir():
        raise ScaffoldTargetUnsafe(f"{dest} is a file, not a directory. Choose another directory.")
    shadowing = [name for name in SHADOWING_NAMES if (dest / name).exists()]
    if shadowing:
        # Ahead of `force` and `dry_run`: a dry run must not print a tree the real run refuses.
        raise ScaffoldTargetUnsafe(
            f"{dest} already contains {', '.join(shadowing)}, which the hooks this "
            "would install could import in place of the installed chitragupta. "
            "Move it aside, or scaffold into another directory."
        )

    existed = {rel for rel in (*terminal_profile.PROFILED, POLICY_FILE) if (dest / rel).exists()}
    report = []
    for name in (*COPY_VERBATIM, *HARNESS_TREES):
        report.extend(_write_tree(SOURCE_ROOT / name, dest / name, force=force, dry_run=dry_run))
    report.extend(_terminal_policy(dest, existed, force=force, dry_run=dry_run, confirm=confirm))
    # The example stays beside it: saving settings rewrites config.toml without its comments.
    for name in (CONFIG_DEST, CONFIG_EXAMPLE):
        report.append(
            _write_one(SOURCE_ROOT / CONFIG_EXAMPLE, dest / name, force=force, dry_run=dry_run)
        )
    report.append(
        _write_one(
            SOURCE_ROOT / ACRONYMS_EXAMPLE, dest / ACRONYMS_DEST, force=force, dry_run=dry_run
        )
    )
    for rel in EMPTY_DIRS:
        report.append(_write_empty_dir(dest / rel, dry_run=dry_run))
    return report


class InitPayload(TypedDict):
    report: list[str]


def build_init(
    dest: Path,
    *,
    force: bool = False,
    dry_run: bool = False,
    confirm: Callable[[Path], bool] = _no,
) -> InitPayload:
    guard.refuse_always("init")
    try:
        return InitPayload(report=scaffold(dest, force=force, dry_run=dry_run, confirm=confirm))
    except FileNotFoundError as exc:
        raise ScaffoldTargetUnsafe(
            f"{dest} cannot be created there ({exc.strerror}: {exc.filename}). "
            "Choose another directory."
        ) from exc
