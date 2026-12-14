# #1476 rollback follow-ups: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close #1476's four rollback gaps, add two docs entries, and re-record
the demo, as one PATCH (9.16.1).

**Architecture:** Each gap is fixed where it lives: the webapp confirmation in
`webapp/_routes/draft_authored.py`, the versions payload in core with its CLI
text and the frontend's suggestion filter, the printed commands in
`cli/draft/_dossier_archive.py`. Docs and the demo follow the code.

**Tech Stack:** Python 3 (pytest, 100% line+branch), Vue 3 + vitest,
`scripts.gen_schemas` + `frontend/scripts/gen-api.mjs`, demo-recorder skill.

**Spec:** [1476-rollback-followups.md](1476-rollback-followups.md)

## Global Constraints

- One branch (`1476-rollback-followups`), one PR, `pyproject.toml` version
  `9.16.0` → `9.16.1`. No tag, no release.
- Line and branch coverage stays at 100%, Python and frontend.
- `has_dossier` shows in both the CLI text and the webapp (CLI/webapp parity).
- Never hand-edit `assets/schemas/` or `frontend/src/api/generated/`: run
  `python -m scripts.gen_schemas`, then `node scripts/gen-api.mjs` from
  `frontend/`.
- No comments or docstrings except for critical constraints; none in tests.
- No AI co-author trailers on commits.
- In a `.claude/worktrees` checkout, copy `config.toml.example` to `config.toml`
  before running pytest.
- Never add `nav:` entries for `APPROVAL-MODEL.md`, `TOKENS.md`, `INDEX.md`.

## Review Focus

1. A draft path with a single quote or a space (`it's a draft.md`): the printed
   `--force` line pastes as-is. Pinned in Task 3.
2. Windows: `quoted()` gives double quotes there, so tests must compare against
   `quoted(...)`, never a hard-coded POSIX form. Pinned in Task 3.
3. A dossier file deleted since the version: the confirmation says "creates",
   not "overwrites". Pinned in Task 1.
4. Every version lacks a dossier: the `version` field gets an empty suggestion
   list, no error, while `against` still lists all. Pinned in Task 2.
5. `--json` consumers of `dossier versions`: the field is additive; the
   feature-parity tests still match CLI and webapp. Pinned in Task 2.

---

### Task 1: Confirmation lists what it creates, overwrites and leaves

**Files:**

- Modify: `chitragupta/webapp/_routes/draft_authored.py:106-116`
  (`_rollback_said`)
- Test: `tests/webapp/test_webapp_tier4_rest.py`

**Interfaces:**

- Consumes: `plan_rollback(draft, version)` → plan with `.restore: list[Path]`,
  `.left: list[Path]`, `.version`; `draft_relpath(path)`.
- Produces: nothing new.

- [ ] **Step 1: Write the failing test**
      `test_rollback_confirmation_says_creates_overwrites_and_leaves`: snapshot
      `sent` (with dossier), then delete the dossier's `math.md` (or whichever
      dossier file the fixture writes) and add a new file `figures/new.tex`
      beside the draft. Assert `said["details"]` contains `f"It creates
      {relpath_of_math}."`, `f"It overwrites {SURVEY-relative}."` for the draft,
      and `f"It leaves {relpath_of_new_figure}."`; and no detail says `"It
      overwrites"` for the deleted file.
- [ ] **Step 2: Run** `uv run pytest tests/webapp/test_webapp_tier4_rest.py -k
      confirmation_says -v` → FAIL.
- [ ] **Step 3: Implement.** Per path in `plan.restore`: `"It creates {rel}."`
      if `not path.exists()` else `"It overwrites {rel}."`; then `"It leaves
      {rel}."` per path in `plan.left`; keep the before-rollback line last. Keep
      the summary sentence; drop its "Files made since are left." only if the
      leaves lines make it redundant (builder's call).
- [ ] **Step 4: Run** the file → PASS, including the existing rollback test.
- [ ] **Step 5: Commit** "Say which files a rollback creates and which it leaves
      in the webapp's confirmation".

### Task 2: `has_dossier` in the versions payload, CLI text and suggestions

**Files:**

- Modify: `chitragupta/core/draft/dossier/_versions_commands.py`
  (`VersionEntry`, `_version_entry`)
- Modify: `chitragupta/cli/draft/_dossier_versions.py` (`versions_lines`)
- Modify: `frontend/src/runs/CommandForm.vue:65-67`
- Regenerate: `assets/schemas/` via `python -m scripts.gen_schemas`
- Test: `tests/core/draft/test_dossier_reads.py`,
  `tests/cli/draft/test_dossier_versions.py`,
  `frontend/tests/runs-form.test.ts`; update fixtures in `tests/feature-parity/`
  if they pin the entry's keys.

**Interfaces:**

- Consumes: `DOSSIER_COPY` from `chitragupta/core/draft/dossier/_versions.py`.
- Produces: `VersionEntry["has_dossier"]: bool`, true iff `(snap.path /
  DOSSIER_COPY).is_dir()`; generated TS type `DossierVersionsPayload` gains
  `has_dossier: boolean` on each entry.

- [ ] **Step 1: Write failing Python tests.** Core: a version from `dossier
      snapshot` has `has_dossier is True`; one taken with `take(...,
      with_dossier=False)` has `False`. CLI text: that second version's line
      ends with `(no dossier)`, the first's does not.
- [ ] **Step 2: Run** both test files → FAIL.
- [ ] **Step 3: Implement** the field in `_version_entry`, the marker in
      `versions_lines` (append two spaces and `(no dossier)` before `rstrip`),
      then run `python -m scripts.gen_schemas`.
- [ ] **Step 4: Run** the two files plus `tests/test_gen_schemas.py` and
      `tests/feature-parity/` → PASS.
- [ ] **Step 5: Write failing vitest cases** in `runs-form.test.ts`: with
      entries `003-sent` (`has_dossier: true`) and `002-old` (`has_dossier:
      false`), the `version` suggestions are `["003-sent"]` and the `against`
      suggestions are `["002-old", "003-sent"]` in payload order; with every
      entry `has_dossier: false`, the `version` list is empty. Update the
      existing cases at lines 109-111 and 130 to carry `has_dossier`.
- [ ] **Step 6: Implement** in `CommandForm.vue`: one `listVersions` call,
      `against` from every entry, `version` from entries with `has_dossier`. Run
      `cd frontend && npm test -- runs-form` → PASS, then `npm run typecheck`
      and `npm run lint`.
- [ ] **Step 7: Commit** "Mark versions that hold no dossier and suggest only
      the others for a rollback".

### Task 3: Quote printed `--force` commands; drop the redundant refusal key

**Files:**

- Modify: `chitragupta/cli/draft/_dossier_archive.py:31,52,81-82`
- Modify: `chitragupta/cli/draft/_dossier_writes.py:142`
- Test: `tests/cli/draft/test_dossier.py` (line 156 and new cases)

**Interfaces:**

- Consumes: `quoted(word: str) -> str` from
  `chitragupta/core/terminal_profile.py`.

- [ ] **Step 1: Write failing tests.** `render_rollback` with
      `draft="content/drafts/it's a draft.md"`, `performed=False` contains
      `f"dossier rollback {quoted(draft)} 001-sent --force"`; `render_restore`
      and `render_export` with `archive="exports/my export.tar.gz"` contain
      `f"dossier restore {quoted(archive)} --force"`. Change line 156's assert
      to `quoted(str(draft))`.
- [ ] **Step 2: Run** `uv run pytest tests/cli/draft/test_dossier.py -v` → FAIL
      on the new cases.
- [ ] **Step 3: Implement:** wrap the draft and archive values in `quoted(...)`
      at all three print sites; the snapshot name is a slug and stays bare.
      Delete `NotFound: _ERROR` from `REFUSALS["rollback"]`.
- [ ] **Step 4: Run** `tests/cli/draft/` → PASS.
- [ ] **Step 5: Commit** "Shell-quote the commands the dossier dry runs print".

### Task 4: Docs and the version bump

**Files:**

- Modify: `docs/CLI.md` (under "Every command and flag")
- Modify: `docs/FEATURES.md`
- Modify: `pyproject.toml` (`version = "9.16.1"`), `uv.lock` via `uv lock`
- Modify: `docs/CLI.md:326` area if it lists `dossier versions`' fields: add
  `has_dossier` (since 9.16.1)

- [ ] **Step 1:** Add a `chitragupta webapp` entry, its flags and defaults
      copied from `docs/web/QUICKSTART.md` and checked against `python -m
      chitragupta webapp --help` (127.0.0.1 only, printed token).
- [ ] **Step 2:** In `FEATURES.md`, add one line each, linking the page that
      documents it: `--json` and its schemas (under "Cross-cutting features"),
      learning a style from example papers via `dossier style --from` (near
      "Per-citekey style notes" or the dossier section), and `review activity`
      (under "Review layer"; it is not one of the eleven aids, so do not change
      that count).
- [ ] **Step 3:** Bump the version, `uv lock`, then run `uv run python
      scripts/check_version_bump.py --offline` → passes.
- [ ] **Step 4:** Run `mkdocs build --strict` (or the repo's docs check in
      `check_local.sh`) → no warnings.
- [ ] **Step 5: Commit** "Document the webapp command and three features, and
      bump to 9.16.1".

### Task 5: Re-record the demo

**Files:**

- Modify: `docs/images/demo.gif` (the narrow combined demo)
- Create (gitignored): `content/20261214_demo_9.16.1/`

- [ ] **Step 1:** Follow `.claude/skills/demo-recorder/SKILL.md` with
      `OUT=content/20261214_demo_9.16.1` instead of its timestamped default.
      Tour unchanged. Run `install_tools.sh --check` first and report what is
      missing before installing.
- [ ] **Step 2:** Copy only the narrow combined GIF to `docs/images/demo.gif`;
      everything else stays in `$OUT`.
- [ ] **Step 3:** `git status` → only `docs/images/demo.gif` changed; sample
      project unchanged.
- [ ] **Step 4: Commit** "Re-record the demo at 9.16.1".

### Task 6: Verify and open the PR

- [ ] **Step 1:** Run `bash scripts/check_local.sh` (needs pylint/ruff) →
      passes, coverage 100%.
- [ ] **Step 2:** Smoke test for real: in a temp copy of
      `docs/examples/sample-project`, rename a draft to a path with a space,
      take a snapshot, run `python -m chitragupta.draft dossier rollback
      "<path>" <ver>`, paste the printed `--force` line into the shell → it
      runs. Run `dossier versions` on it and see the marker on any version with
      no dossier.
- [ ] **Step 3:** Push, open the PR (mirror the repo's PR template, "Closes
      #1476"), wait for CI, then merge with `scripts/merge_pr.py` once green. No
      release.
