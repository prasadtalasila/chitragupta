# #1471 + #1472 Implementation Plan

Status: **done in PR #1473, 9.15.0.** Changed on the way: issue item 2
was not a bug; the rollback payload names the version `snapshot`; row
112 is human-only without `_DD`; the review added a dossier-aware
`mark-revision` skip and a non-UTF-8 export fix.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close #1471's four backup gaps, add `draft dossier rollback` in
the CLI and the webapp over one core function, then audit and fix the
docs since 6.155.0 (#1472), in one PR.

**Architecture:** Export fixes live in `core/draft/dossier/_archive.py`;
snapshot fixes in `_versions_commands.py` and `_retrieval.py`. Rollback is
split in `core/draft/dossier/_rollback.py` into a plan and a write, with a
`build_dossier_rollback` builder that the CLI dispatcher
(`cli/draft/_dossier_writes.py`) and a tier-4 webapp route
(`webapp/_routes/project_authored.py`) both call, copying how `restore`
is wired.

**Tech Stack:** Python 3.12+, argparse, FastAPI/pydantic, Vue 3, pytest,
vitest.

**Spec:** `plans/1471-1472-backup-gaps-and-docs-audit.md`

## Global Constraints

- 100% line and branch coverage, Python and frontend.
- Failing test first for every behaviour; confirm it is red.
- No citekey generated, guessed or rewritten anywhere, tests included.
- Comments and docstrings only for critical constraints; none in tests.
- Version 9.14.0 → 9.15.0 in `pyproject.toml`, once.
- No `WRITE-A-*` guide changes; docs changes only in mkdocs-site pages
  (plus `plans/`).
- No AI co-author trailer on any commit.

## Review Focus

1. Rollback to a version taken before this change (no `dossier/`
   copy): refused with the existing "holds no dossier" message, in both
   surfaces, writing nothing. Test in Task 4.
2. Rollback dry run writes nothing at all, not even a safety snapshot.
   Test in Task 4 (versions count unchanged).
3. `export <draft>` of a draft whose figure marker names a figure not yet
   drawn: exported without it, no error. Test in Task 1.
4. A symlinked dossier file at export: refused before any archive file
   exists on disk. Test in Task 2 (`out` does not exist afterwards).
5. `mark-revision` on a draft with no dossier directory yet: still
   snapshots (the versions root `mkdir` creates the dossier dir first).
   Test in Task 3.

---

### Task 1: Export keeps a named draft's figures and acceptance record

**Files:**

- Modify: `chitragupta/core/draft/dossier/_archive.py`
- Test: `tests/core/draft/test_dossier_archive_members.py` (create)

**Interfaces:**

- Consumes: `figure_names(text, suffix)`, `_FIGURE_FORMS`,
  `_resolve_sibling(dir, ref)` from `_versions.py`; `SUFFIX` from
  `core/review/agenda/_accept.py`.
- Produces: `bundle_members(names, with_rendered)` unchanged signature.

- [ ] Test `test_naming_a_draft_bundles_the_figures_it_names`: topic draft
  `dt/survey.md` naming `figures/flow`; `figures/flow.tex` and `.txt`
  present; `bundle_members(["dt/survey"], False)` holds
  `drafts/dt/figures/flow.tex` and `.txt`, and not an unnamed
  `drafts/dt/figures/other.tex`.
- [ ] Test `test_a_flat_draft_bundles_its_figures_from_the_shared_folder`.
- [ ] Test `test_a_figure_not_yet_drawn_is_left_out`.
- [ ] Test `test_naming_a_draft_bundles_its_acceptance_record`:
  `review/dt/survey.accepted.json` is a member.
- [ ] Run, confirm red. Implement: in `_root_members` for `drafts`,
  after matching, add figure files of each matched draft file
  (deduplicated); in `_strip_aid_suffix`, also strip `.<SUFFIX>`.
- [ ] Run green; commit.

### Task 2: Export refuses a symlink

**Files:** Modify `_archive.py`; Test: same file as Task 1.

- [ ] Test `test_export_refuses_a_symlinked_file_and_writes_nothing`:
  dossier file is a symlink; `export([...], out)` raises `DossierError`
  whose message names the path; `out` does not exist.
- [ ] Red; implement the check in `export` before `tarfile.open`; green;
  commit.

### Task 3: Command-line snapshots keep the dossier

**Files:** Modify `_versions_commands.py`, `_retrieval.py`, `_versions.py`
(docstring); Test: `tests/core/draft/test_dossier_versions.py`.

- [ ] Tests: `build_dossier_snapshot` and `mark_revision` each produce a
  version whose `dossier/evidence.md` equals the live file; mark-revision
  on a draft with no dossier dir still snapshots.
- [ ] Red; pass `with_dossier=True` at both call sites; green; commit.

### Task 4: Core rollback plan and builder

**Files:** Modify `chitragupta/core/draft/dossier/_rollback.py`;
regenerate `assets/schemas/draft/dossier/rollback.{params,schema}.json`
with `python -m scripts.gen_schemas`; Test:
`tests/core/draft/test_dossier_rollback.py` (extend the existing one).

**Interfaces — Produces:**

- `plan_rollback(draft: Path, ref: str) -> RollbackPlan` where
  `RollbackPlan` is a dataclass `(snapshot: str, restore: list[Path],
  left: list[Path])`; writes nothing.
- `rollback(draft: Path, ref: str) -> RolledBack` unchanged shape; now
  computes `left` from the live files, not from the safety snapshot.
- `ROLLBACK = Invocation("draft dossier rollback", Positional("draft",
  kind="path"), Positional("version"), Flag("force", "--force"))`.
- `DossierRollbackPayload(Envelope, results.Noted)`: `draft: str`,
  `version: str`, `performed: bool`, `restore: list[str]`,
  `left: list[str]`, `saved_as: str` (empty on a dry run).
- `build_dossier_rollback(draft: str, version: str, *, force: bool =
  False) -> DossierRollbackPayload`; `NotFound` for a missing draft,
  `VersionError` (a `DossierError`) passed through.
- Safety label becomes `before-rollback-<stamp>-<hex>` (no `webapp-`),
  since the CLI takes it too; bind/edit labels keep `webapp-`.

- [ ] Tests: dry run lists restore/left and leaves `list_versions`
  count unchanged; `force=True` writes back draft + dossier, returns
  `saved_as` starting `NNN-before-rollback-`; pre-change version refused
  ("holds no dossier"); missing draft → `NotFound`; envelope command
  string is `python -m chitragupta.draft dossier rollback <draft>
  <version> --json`.
- [ ] Red; implement; regenerate schemas; green; commit.

### Task 5: CLI verb and policy rows

**Files:** `chitragupta/cli/draft/dossier.py` (`_add_rollback_parser`,
help "Roll a draft and its dossier back to a version (dry run unless
--force)"), `_dossier_writes.py` (BUILDS/RENDERS/LINES/ARGS/REFUSALS),
`_dossier_archive.py` (`rollback_lines`, `render_rollback`, shaped like
`restore_lines`, ending with the `--force` command on a dry run),
`chitragupta/core/policy/rows.py` (`Row(111, "draft dossier rollback",
1, **_RD)`, `Row(112, "draft dossier rollback", 4, _when(force=True),
flags=("--force",), **_DD, **_HUMAN)`); tests under `tests/cli/draft/`
and `tests/core/policy/`, plus whatever census/parity/command-order
tests the full suite names.

- [ ] Tests: text and `--json` output for dry run and `--force`;
  refusal JSON for missing draft and pre-change version; policy: the
  dry run allowed, `--force` asks every time.
- [ ] Red; implement; run full suite to find census tests; fix each;
  commit.

### Task 6: Webapp route, Backup step, version suggestions

**Files:** `webapp/_routes/project_authored.py` (`Rollback(Body)`:
`draft: DraftPath`, `version: Text`; `AuthoredRoute(
"/api/draft/dossier/rollback/force", 112, Rollback,
build_dossier_rollback, lambda b: {"draft": confined draft, "version":
b.version, "force": True}, _rollback_said, _rollback_watch, _none,
gate=lambda a: (a["draft"],))`), `authored_views.py`
(`_asks("/api/draft/dossier/rollback/force", "draft dossier rollback",
"Roll back", "draft", "version")`), regenerate
`assets/schemas/webapp/write-views.json`, `frontend/src/workspace/catalogue.ts`
(`step("rollback", "backup", "Roll back", "runs", ["POST
/api/draft/dossier/rollback/force"], GUIDED)` after `versions`),
`frontend/src/runs/CommandForm.vue` (suggest versions for `version` as for
`against`); tests in `tests/webapp/test_webapp_tier4_rest.py` and the
frontend catalogue/runs tests.

- [ ] Confirmation title "Roll back the draft?", text naming the version
  and counts, details listing each overwritten file and "A
  before-rollback snapshot is taken first, so this can be undone."
- [ ] Rolling back while the agent is bound is allowed, as for every
  other tier-4 write (none checks the binding); the gate hook reports.
- [ ] Red; implement; green (pytest webapp + vitest); commit.

### Task 7: Docs for #1471

- [ ] Cherry-pick `c9430e2c`; update the comparison table and its
  takeaways for Tasks 1–6; `docs/CLI.md` (verb table, "What it writes"
  rows, examples, export/snapshot keep-lists, symlink sentence),
  `docs/web/BACKUP.md` (Roll back step), `docs/REVIEWER-COPY.md`,
  `docs/MIGRATION.md`, `docs/FEATURES.md` (`draft dossier rollback`),
  `docs/DOSSIER.md`/`docs/APPROVAL-MODEL.md` where they list rows or
  labels, `docs/FEATURE-ROADMAP.md` (delete row). Sweep for
  `webapp-before-rollback` and "snapshot is not a restore".
- [ ] Docs tests + markdownlint green; commit.

### Task 8: Docs audit (#1472)

- [ ] Write `plans/docs-refresh-2026-12.md` from `git log --first-parent
  v6.155.0..HEAD` (two read-only subagents, one per half of the range).
- [ ] Fix every missing/stale item it records; docs tests + markdownlint
  green; commit.

### Task 9: Ship

- [ ] Bump to 9.15.0; full suite with coverage; `check_local.sh`;
  `uv lock --check`; real CLI smoke of export/snapshot/rollback in a temp
  copy of `docs/examples/sample-project`; OCR review.
- [ ] Fable review of the branch; act on findings.
- [ ] Push, open PR (closes #1471, #1472), CI green, `merge_pr.py`, tag
  `v9.15.0`, confirm release assets and PyPI, write release notes.
