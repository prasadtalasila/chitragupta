# #1471 backup gaps and #1472 docs audit

Status: **built in PR #1473, 9.15.0.** Two issues, one branch, one PR
(owner's call, 2026-12-13). The #1471 commits come first, then the #1472 audit.

**Written for** the builder of both issues. **Assumed:** the code at
9.14.0 on `main`. **Not covered here:** the carry feature (#1470), which
builds on the webapp's snapshots and is planned in
`plans/carry-between-drafts.md` on the `carry-plan` branch.

## Why

A backup that silently leaves things out is worse than none, and a
snapshot nobody can roll back to is only half a snapshot. #1471 closes
four gaps in what the backup commands keep and adds the missing way back.
Issue #1472 makes sure every shipped feature has a page, since the last
audit stopped at 6.155.0.

## Goals, non-goals, anti-goals

Goals

- `export <draft>` produces a bundle that restores the draft whole.
- `snapshot --label` and `mark-revision` keep what the webapp's
  snapshots keep, and a person can roll back to any version that does.
- An export never produces an archive that `restore` refuses.
- Every user-facing change since 6.155.0 has a documented home.

Non-goals

- No change to what `restore` accepts, to `ARCHIVE_ROOTS`, or to the
  rule that `versions/` is not copied into a snapshot.
- No change to the six `WRITE-A-*` guides, nor to pages outside the
  mkdocs site.
- No release is cut by the PR.

Anti-goals

- A rollback an agent can write. An agent may run the dry run; only a
  person runs `--force`, in the terminal or by a confirmed click.
- A rollback that exists in one surface and not the other.
- Widening `review.AIDS` to make `accepted` match: it drives the aid
  builders and is guarded by a drift check in `core/review/_aids.py`.

## Decisions the owner made

- Command-line snapshots and `mark-revision` keep the dossier's
  top-level files (2026-12-13).
- A person can roll back to any version that holds a dossier copy.
- The CLI and the webapp have feature parity, and both call common code
  in core. Rollback is a CLI verb and a webapp step over one core
  function.
- Both issues go in a single PR that closes #1471 and #1472.

## Approaches considered for rollback

- **A.** Keep the files, add no trigger. Cheapest; rollback stays
  unreachable for a person. Rejected by the owner.
- **B, webapp only.** A Roll back button outside the Backup forms.
  Rejected: breaks CLI/webapp parity, and every Backup form must name a
  CLI verb (`tests/webapp/test_write_views.py`).
- **B, chosen: a verb in both surfaces, shaped like `restore`.**
  `draft dossier rollback <draft> <version>` is a dry run;
  `--force` writes and is human-only in the terminal policy, as
  `draft dossier restore --force` is (`core/policy/rows.py:92`). The
  webapp shows the dry run as the confirmation and posts the `--force`
  route. The rule in `_rollback.py` changes from "never by a CLI verb"
  to "never by an agent".

## #1471 design

One branch, one PR, slice commits. Failing test first for each.

1. **Export keeps a draft's figures.** With a draft name, also include
   the files its `figures/` markers name, resolved as `_versions.py`
   resolves them (`figure_names`, `_FIGURE_FORMS`, `_resolve_sibling`),
   for a topic-folder draft and for a flat draft's shared
   `content/drafts/figures/`. Not the whole directory: a name keeps its
   narrow meaning. Naming a topic or nothing is unchanged.
2. **Export keeps `<stem>.accepted.json`.** Teach `_strip_aid_suffix`
   the acceptance record's suffix, taking the constant from
   `review/agenda/_accept.py` and not spelling it a second time. Do not
   touch `review.AIDS`.
3. **Export refuses a symlink.** Before writing the archive, if any
   member is a symlink, raise `DossierError` naming the path and saying
   to replace it with the file. No partial archive is left behind.
   Refuse, not follow: the owner-visible rule is that a bundle holds
   only files, and `restore` already enforces the same on the way in.
4. **Snapshots keep the dossier.** Pass `with_dossier=True` from
   `_versions_commands.py` (snapshot, mark-revision) and
   `_retrieval.py`. Update `take()`'s docstring. Versions taken before
   this change hold no dossier and are unchanged.
5. **Roll back, in core, the CLI and the webapp.** Copy every part of
   how `draft dossier restore` / `restore --force` is wired.
   - *Core.* Split `_rollback.rollback(draft, ref)` into a plan (the
     files it would write and the files it would leave, without
     writing) and the write. It already refuses a version holding no
     dossier, snapshots the present state first, deletes nothing and
     lists files created since. Add `build_dossier_rollback(...)`
     returning a payload, as `build_dossier_restore` does, used by both
     surfaces. The safety snapshot's label stops saying `webapp-`
     when the CLI takes it; how it is named is the builder's call,
     but the label must tell a person it was taken before a rollback.
   - *CLI.* `draft dossier rollback <draft> <version>`, a dry run;
     `--force` writes; `--json`. A params schema under
     `assets/schemas/draft/dossier/`, a FEATURES.md entry
     (`tests/test_features_doc.py`), the CLI.md verb table and the
     "What it writes" table row.
   - *Policy.* Two rows in `core/policy/rows.py`: the dry run at tier 1
     and `--force` at tier 4 with `_HUMAN`, as rows 31 and 32 are.
   - *Webapp.* A read view for the dry run and an authored route
     `POST /api/draft/dossier/rollback/force` with a confirm step,
     modelled on `/api/draft/dossier/restore/force` in
     `authored_views.py` and `project_authored.py`. Its `snapshot`
     hook stays `_none`, since core already takes the safety snapshot.
     Field `version` suggested from `GET /api/draft/dossier/versions`,
     as `against` is since #1463. A guided step "Roll back" in the
     Backup group (`catalogue.ts`) after Versions. The result names the
     safety snapshot, so the rollback can itself be rolled back.
   - *Agent panel.* Its existing bind-snapshot rollback calls the same
     core function and keeps working unchanged.
   - *Parity tests.* Whatever `tests/feature-parity/` requires of a new
     verb.
6. **What a snapshot keeps, and what it does not.** `_copy_dossier`
   copies only the dossier directory's top-level regular files.
   `<stem>.accepted.json` lives in `review/` and the evidence sidecars
   in `rendered/`, so neither is in a snapshot and a rollback does not
   restore them. Say so in the comparison table: they are export-only.
7. **Docs.** Cherry-pick `c9430e2c` from `carry-plan` (the comparison
   table in `docs/DRAFT-ITERATION.md`, plus `docs/web/BACKUP.md` and
   `docs/MIGRATION.md`), then update the table to the new behaviour.
   Update `docs/CLI.md` (what `export` and `snapshot` keep),
   `docs/web/BACKUP.md` (the Roll back step), `docs/REVIEWER-COPY.md`
   and `docs/MIGRATION.md` where they say a snapshot is not a restore,
   and delete the FEATURE-ROADMAP row that lists this change.

**Symlinks (builder-check answer, my call).** Refuse any member that is
a symlink to a file, including a figure file that slice 1 adds. A
symlinked directory is not descended into by `rglob` on Python 3.13
(checked); on 3.12 the builder confirms, and either way its files would
be stored as regular files, which `restore` accepts. This turns a
latent failure (an archive that `restore` rejects) into an early,
named one.

**Versioning.** The single PR is a MINOR (9.14.0 to 9.15.0) because
slice 5 is a feature; the #1472 commits add no bump of their own. It is
not released unless the owner says so.

**Constraints.** 100% line and branch coverage. No citekey is generated
or rewritten, in code, tests or docs. Comments only for critical
constraints.

**Left to the builder.** Whether rolling back while the agent is bound
to the same draft is safe (read `draft_binding.py`; if not, refuse
while bound and say so); the safety snapshot's label; the exact
wording of the symlink refusal; test fixtures.

## #1472 design

Commits after the #1471 ones on the same branch, so the audit sees the
final backup docs. Documentation only; it adds no version bump.

1. Write `plans/docs-refresh-2026-12.md` in the shape of
   `plans/docs-refresh-2026-10.md`: a `Status:` line, Written for /
   Assumed / Not covered here, then findings.
2. Audit `git log --first-parent v6.155.0..HEAD` (194 commits at the
   time of writing, plus the #1471 commits). For each user-facing change
   record the
   page that documents it (CLI.md, FEATURES.md, the `docs/web/` task
   pages and their terminal twins, ARCHITECTURE.md, INDEX.md) and mark
   it missing, stale or fine. Release notes are a cross-check, not the
   source. At most two subagents, one per half of the range, read-only;
   the builder merges the findings.
3. Write the missing pages and fix the stale ones, in present tense for
   the current release, following the October plan's ground rules.
4. Mkdocs-site pages only. Leave the six `WRITE-A-*` guides alone. A
   new `docs/web/` page needs its terminal twin, an INDEX.md row and a
   nav entry.

**Done when** the plan file lists every user-facing change and its
home, every missing or stale item is fixed, `tests/test_features_doc.py`,
`tests/test_docs_web_twins.py`, `tests/test_docs_pins.py` and
markdownlint pass, and no `WRITE-A-*` guide changed.

**Left to the builder.** What counts as user-facing; how many new pages
the audit justifies versus a section in an existing one.
