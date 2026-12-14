#!/usr/bin/env python3
"""SessionStart hook: report what is not yet ready, and nothing else.

Advisory class (docs/HOOKS.md): it never blocks, exits 0 whatever it
finds, and stays silent when the project is ready to draft. Three checks,
and only the first two are faults:

1. **Can each registered hook's launcher start, and can it import
   `chitragupta` once it has?** A hook that fails to spawn cannot report
   that it failed to spawn -- the settings file still lists it, the tests
   still pass, and the citation gate silently stops enforcing CLAUDE.md's
   one invariant. Noticing that is the whole reason this hook exists
   (#197). Since the package can now live in a venv the harness may not
   be using, a launcher that resolves on `PATH` is no longer enough on
   its own -- an `init`-ed project can have a `python` that starts and
   then cannot `import chitragupta`, which fails exactly as silently. It
   is not, on its own, enough either way: **this hook is launched by the
   same interpreter name it vets**, so the one host where the gate's
   launcher is missing or broken is a host where this report never
   arrives either. `chitragupta/core/hook_launchers.py` holds both checks for
   that reason, and `python -m chitragupta.draft gate` makes them too.
2. **Does `python -m chitragupta.draft gate` still refuse a fabricated citekey?**
   Refused, accepted, or could not run: three answers (#1066).
3. **Has the corpus been synced?** -- reported as a *stage*, not a fault,
   unless the ledger is there and cannot be read.

That third distinction is the design. The normal sequence is clone ->
config.toml -> `python -m chitragupta.corpus sync` -> drafting, and a user who has
not reached step three has done nothing wrong. A preflight that called an
empty ledger a failure would fire on every first session, and would teach
people to ignore the one channel meant for real faults. So an empty ledger
is reported as a position in that sequence, with the command that advances
it.

What makes the gate probe runnable that early: **a fabricated citekey is
absent from an empty ledger and a full one alike**, so the probe needs no
corpus. Measured before this was relied on -- with no ledger.sqlite present
at all, the gate exits 0 on a citation-free draft and non-zero on a
fabricated key, exactly as it does against a populated one.

Tier 1, like the checks it calls: standard library only, no third-party
import, and nothing here needs the venv.
"""

import importlib
import importlib.metadata
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import safe_path

REPO = Path(__file__).resolve().parent.parent.parent

# Not at the top, because the path this import needs is the line above it:
# the hook is run as a script by the harness, from a directory that is not
# the repository, so `chitragupta` is only importable once the root it derived from
# its own location is on the path. Module level rather than inside a
# function, so a genuine breakage is never silently swallowed as "no
# faults" -- the narrow `except ModuleNotFoundError` below catches only
# the one case `launcher_faults` can turn into a *named* report
# (#891 gap 2), the same thing it already does for every *other*
# interpreter it probes. `scripts/release.py` ships every git-tracked
# path bar tests/, .github/ and bench/, so `chitragupta/` and
# `.claude/hooks/` always travel together in a release bundle.
#
# Appended rather than prepended, and that is a security property now
# (#822), not only a tidiness one: an installed `chitragupta` is found in
# site-packages first, so a stray `chitragupta/` at a scaffolded project's
# root never reaches this process. Only in a checkout -- nothing installed,
# the root's own package the one available -- does this line supply it.
# The hook's *children* are the other half, and `safe_path` decides those.
sys.path.append(str(REPO))
try:
    from chitragupta import launcher_configs
except ModuleNotFoundError as exc:
    # Narrowed to the one case #891 gap 2 names: `chitragupta` itself --
    # not `launcher_configs` or one of its own dependencies --
    # could not be found at all, the unactivated-venv shape #563 names.
    # `exc.name` is which module the failed import was actually looking
    # for; re-raising anything else is what keeps a genuine breakage (a
    # broken `hook_launchers.py`, a real missing dependency inside an
    # otherwise-installed package) crashing loudly instead of being
    # misreported as "nothing installed". `None` rather than swallowing,
    # so the two checks below it still run; `launcher_faults` is the one
    # that turns this into a report.
    if exc.name != "chitragupta":
        raise
    launcher_configs = None  # pylint: disable=invalid-name  # a module binding, not a constant

FABRICATED = "preflight_probe_not_a_real_citekey"

# Every name a hook in this directory imports from the package, pinned to
# them by a test. Read through `getattr`, since an older package may have
# no `__getattr__` to resolve a moved module.
HOOK_IMPORTS = ("launcher_configs", "tokens")

# `corpus ledger`'s exit for a ledger that is there but cannot be read
# (#1066), `EXIT_UNREADABLE` in `chitragupta/core/corpus/ledger_refusals.py`.
# Spelled here because `chitragupta` may not be importable at all (above),
# and pinned to it by a test.
LEDGER_UNREADABLE = 3


def launcher_faults() -> list[str]:
    """Registered hook commands that cannot start, from every harness's config.

    The check itself is `chitragupta/core/hook_launchers.py`, shared with
    `python -m chitragupta.draft gate` -- see this module's docstring for why one
    reporter is not enough -- run over each config `launcher_configs` knows
    (Claude Code's settings.json, Codex's hooks.json; #812). The root is
    passed rather than looked up there so that this hook keeps deriving the
    repository root from its own on-disk location, which is what lets a
    test point it at a throwaway tree.

    When `launcher_configs` itself failed to import (#891 gap 2), none of
    that can run -- so this says so by name instead of silently reporting
    a clean launcher set it was never able to check.
    """
    if launcher_configs is None:
        return [
            f"no installed chitragupta visible to {sys.executable} -- this preflight "
            "could not import its own checks, so nothing below could run either. "
            "Activate the virtualenv chitragupta is installed into before starting "
            "this session."
        ]
    return launcher_configs.faults(REPO)


def missing_parts() -> list[str]:
    """What the hooks import that this interpreter's `chitragupta` lacks,
    as one fault; none when it has all of it or imports no package."""
    if launcher_configs is None:
        return []
    missing = [f"`{name}`" for name in HOOK_IMPORTS if not _importable(name)]
    if not missing:
        return []
    try:
        version = importlib.metadata.version("chitragupta-cli")
    except importlib.metadata.PackageNotFoundError:
        version = "unknown"
    return [
        f"`{sys.executable}` imports chitragupta {version}, which has no "
        f"{', '.join(missing)}: the hooks that need them do nothing. Put the virtualenv "
        "this project's chitragupta is installed into first on PATH."
    ]


# Only a missing name counts: a module that is there but fails to load,
# such as on a missing config.toml, is a fault the other checks name.
def _importable(name: str) -> bool:
    """Would `from chitragupta import <name>` find it: the attribute, else
    the submodule."""
    try:
        getattr(importlib.import_module("chitragupta"), name)
    except AttributeError:
        try:
            importlib.import_module(f"chitragupta.{name}")
        except ImportError:
            return False
        except Exception:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            return True
    except ImportError:
        return False
    except Exception:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        return True
    return True


def gate_fault() -> str | None:
    """Why `python -m chitragupta.draft gate` cannot be trusted to refuse a
    fabricated citekey, or None when it refused one.

    Probed in a throwaway tree, so nothing is written under the user's
    content/ and no draft of theirs is read. The probe insists on the
    fabricated key appearing in the output, not merely on a non-zero exit:
    a gate that rejected the probe for its *location* would also exit
    non-zero, and counting that as a working gate is the false reassurance
    this check exists to prevent.

    Three answers, not two (#1066): refused, accepted, and could not run.
    Only an exit 0 is a gate that let the key through; a crash, or the
    gate's own exit 3 for a ledger it could not read, said nothing about
    the key either way, and is reported with what it printed.
    """
    with tempfile.TemporaryDirectory() as tmp:
        content = Path(tmp) / "content"
        (content / "drafts").mkdir(parents=True)
        draft = content / "drafts" / "preflight_probe.md"
        draft.write_text(f"A claim [@{FABRICATED}].\n")
        config = Path(tmp) / "config.toml"
        config.write_text(f'[content]\ndir = "{content.as_posix()}"\n')
        result = _run(
            "chitragupta.draft",
            "gate",
            str(draft),
            CONFIG_PATH=str(config),
            CONTENT_DIR=str(content),
        )
    said = result.stdout + result.stderr
    if result.returncode != 0 and FABRICATED in said:
        return None
    if result.returncode == 0:
        return (
            "`python -m chitragupta.draft gate` did not refuse a fabricated "
            "citekey. CLAUDE.md's one invariant is unenforced until that is "
            "fixed -- do not trust a draft written in this state."
        )
    return (
        "`python -m chitragupta.draft gate` could not run its self-test "
        f"(exit {result.returncode}), so whether it refuses a fabricated citekey "
        "is unknown -- do not trust a draft written in this state until it "
        f"runs. It said:\n\n{said.strip()[-400:]}"
    )


def corpus_stage() -> str | None:
    """Where the user is in clone -> config -> sync -> draft, or None if ready."""
    result = _run("chitragupta.corpus", "ledger")
    # A ledger that is there but cannot be read (#1066) is a fault, and
    # names its own cause; the fresh-clone advice below would be wrong.
    if result.returncode == LEDGER_UNREADABLE:
        return (
            "BROKEN: The ledger cannot be read, so no draft can be grounded or gated:\n\n"
            f"{result.stderr.strip()}"
        )
    if result.returncode != 0:
        return (
            "The corpus layer will not start, so no draft can be grounded. The\n"
            "usual cause is a fresh clone with no config file:\n"
            "    cp config.toml.example config.toml\n\n"
            f"{result.stderr.strip()[-400:]}"
        )
    # Two distinct pre-sync states -- no ledger file at all, and one with no
    # rows in it -- and the corpus layer prints a different sentence for
    # each. Matching the instruction they share, rather than either
    # sentence, is what stops this reporting one of them and missing the
    # other; it also means the corpus layer stays the one deciding when a
    # sync is needed.
    if "chitragupta.corpus sync" in result.stdout:
        return (
            "No synced corpus yet: the ledger is absent or holds nothing. That is\n"
            "the expected state before a first sync, not a fault -- but every\n"
            "genre skill needs it, so run this before asking for a draft:\n"
            "    python -m chitragupta.corpus sync"
        )
    return None


def _run(module: str, *args: str, **overrides: str):
    """`python -m <module>` from the project root, with `safe_path`'s env."""
    return subprocess.run(
        [sys.executable, "-m", module, *args],
        check=False,
        cwd=REPO,
        capture_output=True,
        text=True,
        env=safe_path.child_env(REPO, {**os.environ, **overrides}),
    )


def main() -> int:
    notes = [f"BROKEN: {fault}" for fault in [*launcher_faults(), *missing_parts()]]
    gate = gate_fault()
    if gate:
        notes.append(f"BROKEN: {gate}")
    stage = corpus_stage()
    if stage:
        notes.append(stage)
    if notes:
        body = (
            "chitragupta preflight, at session start:\n\n"
            + "\n\n".join(notes)
            + "\n\nAdvisory, and measured once at startup: it will not re-run when "
            "you fix it."
        )
        print(
            json.dumps(
                {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": body}}
            )
        )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    # Exception, not BaseException: a broken preflight is never a broken
    # session, but SystemExit and KeyboardInterrupt are not breakage.
    # Catching those too would swallow this hook's own exit status and an
    # operator's Ctrl-C alike, and would need a re-raising SystemExit
    # clause above to undo half of itself.
    except Exception as exc:
        raise SystemExit(0) from exc
