# #1476: rollback follow-ups, two docs leftovers, a new demo

Status: **approved design.** Written 2026-12-14, for
[issue 1476](https://github.com/prasadtalasila/chitragupta/issues/1476).

**Written for** whoever builds #1476. **It assumes** the issue text and
[docs-refresh-2026-12.md](docs-refresh-2026-12.md)'s "Left for later".

## Why

`draft dossier rollback` shipped in 9.15.0 (#1473) with four minor gaps
the branch review found. The 2026-12 docs audit left three docs items;
the owner kept two. The demo predates the draft workspace and rollback.

## Goals

1. **Confirmation lists everything.** `_rollback_said`
   (`webapp/_routes/draft_authored.py`) says "It creates X." for a path
   in `plan.restore` that does not exist now, "It overwrites X." for
   one that does, and "It leaves X." for each path in `plan.left`.
2. **Only usable versions are suggested.** Each `dossier versions` entry
   gains `has_dossier: bool` (the snapshot holds a `dossier/` copy): a
   PATCH schema addition. The CLI text marks a version without one
   "(no dossier)". `CommandForm.vue` filters the `version` suggestions
   on it; `against` keeps every version, since comparing needs no dossier.
3. **Printed commands paste.** The `--force` commands in `export_lines`,
   `restore_lines` and `rollback_lines` (`cli/draft/_dossier_archive.py`)
   quote each path through the existing `quoted()` in
   `core/terminal_profile.py`: `shlex.quote` on POSIX, double quotes on
   Windows. (The issue said `shlex.quote`; `quoted()` is the same on
   POSIX and also pastes on Windows.)
4. **`REFUSALS["rollback"]`** drops its redundant `NotFound` key.
5. **Docs.** `docs/CLI.md` gains a `chitragupta webapp` entry under
   "Every command and flag", flags taken from `docs/web/QUICKSTART.md`.
   `docs/FEATURES.md` names `--json` and its schemas, learning a style
   from example papers (`dossier style --from`) and `review activity`,
   each linking its page.
6. **Demo.** Re-record with the demo-recorder skill after the code
   lands, tour unchanged. The narrow combined demo replaces
   `docs/images/demo.gif` (committed); every other output goes to
   `content/20261214_demo_9.16.1/` (gitignored).

## Non-goals

- No `nav:` entries for `APPROVAL-MODEL.md`, `TOKENS.md`, `INDEX.md`
  (owner: do not add them).
- No new tour steps in the demo.
- No release: one PATCH bump to 9.16.1, merge only.

## Constraints

- Line and branch coverage stays at 100%, Python and frontend.
- CLI/webapp parity: `has_dossier` shows in both surfaces.
- Generated payload types and schema files regenerate with the field.

## Approaches

Each code item has one sensible build given the existing code. The one
real choice was quoting: bare `shlex.quote` (as the issue says) versus
the existing Windows-aware `quoted()`. `quoted()` was picked so a
Windows user gets a command that pastes, and no new helper is added.

## Left to the builder

Exact wording of the "(no dossier)" marker and of the FEATURES.md
lines; where in FEATURES.md each goes.
