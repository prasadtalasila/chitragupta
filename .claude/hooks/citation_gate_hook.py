#!/usr/bin/env python3
"""PostToolUse hook: enforce the citekey gate on genre-skill drafts.

AGENTS.md calls python -m chitragupta.draft gate "a gate, not a lint
suggestion" and every genre skill's prose instructs the agent to run it
before presenting a draft -- but until this hook existed, nothing
mechanically enforced that instruction; an agent could just skip the
step. This makes it enforced by the harness: every Write/Edit under
content/drafts/ (.md from survey-writer/textbook-chapter-writer/
tutorial-writer/deep-research,
.tex from thesis-chapter-writer -- see each SKILL.md's "Save the
draft/fragment as content/drafts/<slug>.{md,tex}" step) is gated
automatically, and a failure is surfaced back to Claude as blocking
feedback (not a silent/advisory warning).

**The gate class, and the only member of it.** This is the one hook in
this repository permitted to block, because it is the only one measured
against ground truth: a citekey is in the ledger or it is not, and no
state of the world makes an absent one legitimately present.
docs/HOOKS.md has the axis that decides which checks may block, and
SOUL.md has why there is exactly one.

Deciding whether a write was a draft at all now lives in
`draft_target.py`, shared with the advisory hook beside it. The
subtleties it holds -- a relative `file_path`, the repo root taken from
the hook's own location, `is_relative_to` containment rather than a
substring match, the two suffixes this pipeline writes -- are recorded
there, each learned from a real near-miss. What is left in this file is
the gate and nothing else.

**A non-zero gate exit means four different things, and only one of them
is a citekey problem.** The gate's own exit 3, a ledger it could not
read (#1066), and exit 2, a path that names no file (#1302), are told
apart by their codes. #563 is the other: in an `init`-ed project whose harness
started from a shell that never activated the venv, `sys.executable` is
some `python` that resolves on `PATH` but cannot `import chitragupta` --
`python -m chitragupta.draft gate` then exits non-zero with a
`ModuleNotFoundError`, and the block reason used to say "Fix the
offending citekey(s)" over that traceback. The gate still has to fail
closed -- nothing should land ungated just because the environment is
broken -- but blaming a citekey that was never checked wastes the one
message this hook gets. `_environment_is_broken` probes the same
interpreter directly (`-c "import chitragupta"`) rather than matching
`ModuleNotFoundError` in the gate's stderr, per DEVELOPER-AGENTS.md's
"classify a failure by cause, not by message" convention. It does not
reuse `chitragupta/core/hook_launchers.py`'s own `_import_fault`: that would
mean importing `chitragupta` from *this* process to reach the probe,
which is exactly the operation being tested for -- the same trap
`session_start_hook.py`'s docstring names, and worse here, since this is
the one hook required to fail closed rather than merely go silent.

**The harness's 30 s kill is a silent pass, so the hook stops first
(#824).** `.claude/settings.json` gives every hook 30 s, and a hook the
harness kills prints no block -- the draft lands ungated, the one outcome
this file exists to prevent. Two bounds keep it inside that: a draft over
`MAX_GATED_LINES` is blocked as too large to gate before any gate starts,
and a gate still running at `GATE_TIMEOUT` is stopped and blocked. Both
say what happened, since neither checked a citekey.
"""

import json
import subprocess
import sys

import draft_target
import safe_path

IMPORT_PROBE_TIMEOUT = 5.0

# Read by chitragupta/core/draft/gate_liveness.py, which holds the same literal: this
# adapter must not import layer 1 at load time (docs/HOOKS.md), and a test
# pins that the two agree.
GATE_CALLER_ENV = "CHITRAGUPTA_GATE_CALLER"

# The gate's "could not read the ledger or a draft, so checked nothing" exit (#1066),
# `EXIT_UNREADABLE` in `chitragupta/core/corpus/ledger_refusals.py`;
# spelled here for the same no-import reason, and pinned to it by a test.
GATE_COULD_NOT_RUN = 3
GATE_REFUSED_ITS_ARGUMENTS = 2

# Chosen from the gate's measured runtime, not guessed (#824). The whole
# `python -m chitragupta.draft gate` subprocess, on this project's real
# ledger, is linear in draft length since the code-region scans stopped
# being quadratic: 0.10 s at 1k lines, 0.24-0.27 s at 100k, 0.48-0.61 s at
# 300k, for real chapters repeated and for pathological unclosed-fence
# drafts alike. So 100k lines is ~36x the largest real draft here (2,749
# lines) -- nothing real is blocked -- and still ~100x inside the
# harness's 30 s on the host it was measured on.
MAX_GATED_LINES = 100_000

# Leaves the import probe's 5 s, and interpreter start-up, inside the
# harness's 30 s. The gate takes under 4 s at MAX_GATED_LINES of real
# drafts, comments read twice included, so reaching this means something
# is wrong rather than slow.
GATE_TIMEOUT = 20.0


def _line_count(path) -> "int | None":
    """Newlines in `path`, counted as bytes so no encoding can raise, or
    None when it cannot be read -- left to the gate, whose own failure to
    read it blocks."""
    try:
        return path.read_bytes().count(b"\n")
    except OSError:
        return None


def _block(reason: str) -> None:
    print(json.dumps({"decision": "block", "reason": reason}))


def _too_large(drafts) -> bool:
    """Block, and say so, when the drafts this write changed are over the bound.

    The bound is on the total, not per draft: one gate call checks every
    draft a patch changed, and it is that call's time that must fit.
    """
    lines = sum(n for n in map(_line_count, drafts) if n is not None)
    if lines <= MAX_GATED_LINES:
        return False
    _block(
        f"The draft(s) this write changed are too large to gate: {lines} lines, "
        f"over the {MAX_GATED_LINES} the citation gate is known to finish on "
        "inside the hook's time limit. Nothing was checked, so this is blocked "
        "rather than let through. Split them into smaller files under "
        "content/drafts/, or run `python -m chitragupta.draft gate` on them "
        "by hand."
    )
    return True


def _environment_is_broken(env: dict) -> bool:
    """Can `sys.executable` import `chitragupta` at all?

    Run only after the gate itself has already failed -- this is an extra
    subprocess, paid on the rare non-zero path, not on every draft write.

    `cwd=draft_target.REPO_ROOT` and the gate call's own `env`, so the
    probe searches exactly where the gate did. `python -c` puts an
    empty-string cwd entry on `sys.path`, which a checkout relies on to
    find `chitragupta/` with no PYTHONPATH -- a probe launched from
    wherever *this hook process* started would call that checkout broken.
    And in a scaffolded project `env` carries `safe_path`'s
    PYTHONSAFEPATH, without which this probe would import the very
    planted package the gate call was kept away from (#822).
    """
    try:
        probe = subprocess.run(
            [sys.executable, "-c", "import chitragupta"],
            check=False,
            cwd=draft_target.REPO_ROOT,
            capture_output=True,
            timeout=IMPORT_PROBE_TIMEOUT,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return True  # a hung probe never proved the interpreter works either
    return probe.returncode != 0


def main() -> int:
    try:
        drafts = draft_target.targets_from_stdin(sys.stdin)
    except draft_target.UnreadablePatch:
        _block(
            "This patch changes something under content/drafts/, but its file "
            "headers could not be read, so no draft was checked. It is blocked "
            "rather than let through. Run `python -m chitragupta.draft gate` on "
            "each draft it changed."
        )
        return 0
    if not drafts:
        return 0  # not a genre-skill draft -- nothing to gate

    # sys.executable, not a bare "python"/"python3". This hook is
    # the gate's only automatic enforcement point, and an interpreter name
    # that does not resolve raises FileNotFoundError here -- which exits
    # non-zero *without* the block, so the draft lands ungated. A hard
    # gate that degrades to advisory depending on whether a host has
    # `python` as well as `python3` is the worst of the available failure
    # modes. The interpreter already running this hook is known to exist
    # and is the one settings.json chose.
    #
    # One `env` for both launches, decided once: see safe_path.py (#822).
    if _too_large(drafts):
        return 0

    # GATE_CALLER_ENV tells the gate a hook ran it, so it records what it
    # checked; a later hand-run of the gate uses that to notice a draft no
    # hook ever saw (chitragupta/core/draft/gate_liveness.py).
    env = {**safe_path.child_env(draft_target.REPO_ROOT), GATE_CALLER_ENV: "hook"}
    try:
        result = subprocess.run(
            [sys.executable, "-m", "chitragupta.draft", "gate", *map(str, drafts)],
            check=False,
            cwd=draft_target.REPO_ROOT,
            capture_output=True,
            text=True,
            env=env,
            timeout=GATE_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        _block(
            f"The citation gate did not finish within {GATE_TIMEOUT:.0f}s, so "
            "nothing was checked and this draft is blocked rather than let "
            "through. Run `python -m chitragupta.draft gate` on it by hand to "
            "see why it is slow; your next write to it re-checks it."
        )
        return 0

    # First, because the gate ran and said so itself: the environment is
    # fine, the ledger is not. Still a block -- nothing was checked, so
    # nothing passed -- but not one that sends anyone after a citekey.
    if result.returncode == GATE_COULD_NOT_RUN:
        _block(
            "The citation gate could not read the ledger, the draft or its "
            "settings, so nothing in the draft was checked -- this is not a "
            "bad citekey. It is blocked "
            "until the gate can run; fix what the gate reports below, and "
            "this file will be re-checked automatically on your next write "
            f"to it.\n\n{result.stdout}{result.stderr}"
        )
    elif result.returncode == GATE_REFUSED_ITS_ARGUMENTS:
        _block(
            "The citation gate refused what it was given, so nothing was "
            "checked -- this is not a bad citekey. It is blocked rather than "
            "let through; fix what the gate reports below (a draft path that "
            "names no file is the usual cause), and this file will be "
            "re-checked automatically on your next write to it.\n\n"
            f"{result.stdout}{result.stderr}"
        )
    elif result.returncode != 0 and _environment_is_broken(env):
        reason = (
            "The citation gate could not run -- this is an environment fault, "
            "not a bad citekey (nothing was actually checked). "
            f"`{sys.executable}` cannot `import chitragupta`. The usual cause "
            "is a shell that never activated the project's venv -- activate "
            "it (or start this session from a shell where it is already "
            "activated) and this file will be re-checked automatically on your next write to "
            "it. Blocking until then, since a citekey cannot be verified "
            "either way.\n\n"
            f"{result.stdout}{result.stderr}"
        )
        _block(reason)
    elif result.returncode != 0:
        reason = (
            "Citation gate FAILED for this draft (AGENTS.md: a hard gate, not "
            "advisory). Fix the offending citekey(s) -- correct the key or "
            "remove the claim -- then this file will be re-checked "
            "automatically on your next write to it.\n\n"
            f"{result.stdout}{result.stderr}"
        )
        _block(reason)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
