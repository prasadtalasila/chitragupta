# #1468: the token log's loose ends

Status: **design, awaiting approval.** Written 2026-12-14, for
[issue 1468](https://github.com/prasadtalasila/chitragupta/issues/1468).

**Written for** whoever builds #1468. **It assumes** the issue text,
[docs/HOOKS.md](../docs/HOOKS.md)'s launcher contract and
[1460-token-log.md](1460-token-log.md).
**Not covered here:** the webapp's own agent runs (#1465), and
newline-joined command lines (owner kept them out).

## Why

The token log shipped in 9.14.0 (#1460, PR #1466) with three loose ends.
A hook running under an older `chitragupta` records nothing and says
nothing. A model that joins `dossier stamp` and `tokens mark` on one
line is refused although each passes alone, while `gate; mark` passes.
The plan file never recorded its outcome.

## Goals

1. **A stale hook interpreter is reported, two ways (owner: A + C).**
   - **A, exact: version check from the launcher check.**
     `hook_launchers.faults` already probes each bare Python launcher
     with `-c "import chitragupta"`. It also asks that launcher which
     `chitragupta-cli` version it imports, and compares it with
     `core/version.installed_version()` of the process doing the check.
     On POSIX it probes twice: as spawned directly, and through
     `$SHELL -lc`, the way Codex runs hooks (the A40 case: `zshenv`
     puts `/opt/venv` with 6.172 first). A mismatch is a fault naming
     both versions and the interpreter path, e.g. "`python` run through
     `zsh -lc` imports chitragupta 6.172.0 (/opt/venv/bin/python); this
     project runs 9.16.0." It reaches every existing reporter of
     `faults`: `draft gate`'s WARNING (`gate_liveness`), `doctor`, and
     the session preflight.
   - **C, early: capability check in the preflight.**
     `.claude/hooks/session_start_hook.py` runs under the hook
     interpreter, so A cannot fire there when that interpreter is the
     stale one. The hook script is a project file and therefore current:
     it checks that the imported package provides every name the
     project's hooks import from it (today `launcher_configs` and
     `tokens`), and reports each missing one as `BROKEN:`, naming
     `sys.executable` and the version it imported.
2. **`gate; mark` and `stamp; mark` get the same answer: allow
   (owner: A).** `several._judged` judges a `;`/`&&` line per command
   only when no part before the last writes. That condition relaxes
   for a chitragupta command whose writes cannot change what the
   policy reads when judging the commands after it: it writes ordinary
   files under `content/` only, changes no draft binding or scope, and
   no later part holds a glob. `gate; mark`, `stamp; mark` and
   `stamp && mark` are allowed on all three harnesses; `rm x; cat x`
   and every non-chitragupta writer stay as today.
3. **Plan outcome.** `plans/1460-token-log.md` gains the outcome line
   `plans/README.md` asks for: PR #1466, v9.14.0, the owner's screens
   decisions, the two Fable fix rounds (mark fused with the stamp, then
   one command per line), and the Windows `O_APPEND` lock.

## Non-goals and anti-goals

- No new check becomes a gate: both version faults are warnings, and
  the gate's verdict does not change.
- No change to the skills' "run each line as its own command" wording
  or to `test_skill_token_mark.py`'s per-line pins.
- No version stamp written into projects by `init` (option B, not taken).
- Never a fault from a comparison it could not make: either side
  "unknown", a timeout, or no `$SHELL` means no version fault (the
  import probe still reports what it reports today).

## Approaches considered

- **Item 1.** A (gate-side version probe), B (`init` writes the
  expected version, preflight compares), C (preflight checks for the
  parts the hooks need). Owner picked **A + C**: A is exact but only
  fires when `gate`/`doctor` runs; C fires at session start but cannot
  see an old package that has the needed parts. B needs every existing
  project re-initialised and a stamp rewritten on each upgrade.
- **Item 2.** Allow both (relax the "earlier parts write nothing" rule
  for chitragupta writers that cannot change a policy input) or refuse
  both (never split a line holding `tokens mark`). Owner picked
  **allow**: refusing takes away a working line for no safety gain.

## Constraints

- `hook_launchers` and `import_probe` stay importable without a
  `config.toml` and import no `chitragupta` module beyond today's
  (`programs`, `import_probe`, `version` is stdlib-only).
- The version probe runs only on bare Python launchers, like the import
  probe (#509, #637), with the same safe-path environment (#822) and
  timeout.
- `session_start_hook.py` must keep working under an old package: the
  capability check uses `hasattr`/`getattr` on the lazily resolved
  names, never a new import that an old package would fail first.
- Line and branch coverage stays at 100%. Windows has no login-shell
  probe (`# pragma: no cover-windows` where the repo already uses it).
- One PR, one version bump: this issue is a single PR, so it carries
  the MINOR bump (new faults reported) and conflicts only on
  `pyproject.toml`/`uv.lock` with #1475 and #1476.

## Calls left to the builder (marked as mine)

- The probe prints `importlib.metadata.version("chitragupta-cli")` from
  the launcher; the login-shell probe passes the launcher's bare name to
  `$SHELL -lc` quoted with `shlex.quote`.
- The list of names in C is a constant in the hook file, pinned by a
  test that scans `.claude/hooks/*.py` for `from chitragupta import X`.
- The "cannot change a policy input" test in item 2 reads from the
  command's existing policy rows; the builder picks how a row says it
  touches scope or bindings, preferring an existing row field.
- Docs: `docs/HOOKS.md` names the new fault; `docs/CLI.md` only if the
  gate's documented warnings list it.
