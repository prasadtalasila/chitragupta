# #1479 Style findings inline: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** every `draft style` occurrence carries its exact span, a stable id and
(where Vale has one) its fix; the CLI can fix, dismiss and restore by id; the
webapp Edit view shows margin cards with the same actions.

**Architecture:** the core (`chitragupta/core/draft/`) computes groups,
occurrences, ids, fix edits and dismissals; the CLI and the webapp routes call
it; the Vue editor only draws spans and splices the core's edit into its buffer.

**Tech Stack:** Python 3.12+, Vale JSON, argparse CLI, Starlette webapp routes,
Vue 3 + CodeMirror 6, pytest, vitest, Playwright e2e.

**Spec:** `plans/1479-style-findings-inline-design.md` (approved). Read it
first; this plan does not restate it.

## Global Constraints

- Read `DEVELOPER-AGENTS.md` and `docs/CODE-STANDARDS.md` before the first edit:
  module ≤ 250 code lines (C2), functions ≤ 25 statements, minimal comments,
  none in tests.
- In this worktree run `cp config.toml.example config.toml` once before pytest
  (untracked).
- Never put a real-looking citekey in a fixture beyond what existing style tests
  already use (CLAUDE.md's rule).
- `draft style` stays advisory and exits 0; no gate changes.
- Group id: first 7 hex of sha256(`rule\x00match`). Occurrence id: `<group>.<4
  hex>`, the 4 hex from sha256(`normalised sentence\x00index-in-sentence`).
- One PR for #1479, one MINOR bump on it, no release without the owner.
- No AI co-author trailers on commits (owner rule); commit messages in the
  repo's plain sentence style.

## Review Focus

1. A draft with non-ASCII/astral characters before a span (é, —, emoji): the
   webapp underline and the CLI fix land on the right characters. (Task 1 Python
   test with "é—" before the match; Task 6 vitest with an emoji.)
2. A `.tex` draft: spans come from blanked text but sentence hashing and fixes
   use the original; a fix next to `\citep{...}` refuses when it would overlap.
   (Task 3.)
3. Editing another paragraph does not change ids or revive a dismissal; editing
   the dismissed sentence does. (Task 2.)
4. Fixing twice / fixing after the file changed: a stale id is "not found",
   never a wrong edit. (Task 3.)
5. Same (rule, match) from two Python checks at different lines merges into one
   group with two occurrences. (Task 1.)

---

### Task 1: Occurrences, ids and fix edits in the core

**Files:**

- Create: `chitragupta/core/draft/style_occurrences.py`
- Modify: `chitragupta/core/draft/style_check.py` (`collapse`, `check`,
  `StyleFinding`), `chitragupta/core/draft/style_vendored.py` only if
  `reconcile` drops `Span`/`Action`
- Modify: the JSON schema for `draft style` under `assets/schemas/` and the
  generated frontend types (regenerate the way DEVELOPER-AGENTS.md says for
  #1276)
- Test: `tests/core/draft/test_style_occurrences.py`, update
  `tests/core/draft/test_style_check.py`

**Interfaces (Produces):**

- `class Occurrence(TypedDict)`: `id: str`, `line: int`, `column:
  NotRequired[int]`, `end_column: NotRequired[int]` (1-based inclusive
  code-point columns, as Vale), `fix: NotRequired[Fix]`, `dismissed:
  NotRequired[Dismissal]`.
- `class Fix(TypedDict)`: `kind: Literal["replace","remove"]`, `replacements:
  NotRequired[list[str]]`.
- `class Dismissal(TypedDict)`: `reason: str | None`, `date: str` (defined here,
  filled by Task 2).
- `StyleFinding` gains `id: str`, `occurrences: list[Occurrence]`, `dismissed:
  int`; `count` = live occurrences.
- `group_id(rule: str, match: str) -> str`
- `sentence_at(text: str, line: int, column: int | None) -> str` (normalised;
  whole line when `column` is None; `""` for line 0)
- `occurrence_id(group: str, sentence: str, index: int) -> str`
- `group(findings: list[dict], text: str) -> list[StyleFinding]` replacing
  `collapse` (Vale dicts and Python-side dicts both; Python dicts have
  `rule/match/line/...` keys, Vale dicts `Check/Match/Line/Span/Action`).

- [ ] Write failing tests: ids stable when a line is inserted above; differ when
      the sentence changes; two matches in one sentence get distinct ids;
      `Microsoft.Wordiness`-style Vale dict with `Action
      {"Name":"replace","Params":["use"]}` yields
      `fix={"kind":"replace","replacements":["use"]}`; `remove` yields
      `{"kind":"remove"}`; `edit` yields no fix; two Python findings with same
      rule+match at lines 3 and 9 give one group, `count == 2`; text "café — the
      obviously" gives the span columns Vale reports unchanged.
- [ ] Run `python -m pytest tests/core/draft/test_style_occurrences.py -q` →
      fails.
- [ ] Implement; keep `collapse`'s sort order (`-count, line`). Python-side
      findings pass through `group` too (spec: merged).
- [ ] Update existing `test_style_check.py` expectations; regenerate schema +
      types; run `python -m pytest tests/core/draft -q -k style` → pass.
- [ ] Commit.

### Task 2: Dismissals in the dossier

**Files:**

- Create: `chitragupta/core/draft/style_dismissed.py`
- Modify: `chitragupta/core/draft/dossier/__init__.py` (`STYLE_DISMISSED_MD =
  "style-dismissed.md"`, not in `FILES`), `style_check.check` (mark dismissed,
  recount)
- Test: `tests/core/draft/test_style_dismissed.py`

**Interfaces (Produces):**

- `read(draft: Path) -> dict[str, DismissedRow]` (empty when no dossier or file)
- `DismissedRow(TypedDict)`: `id, rule, match, sentence, reason: str | None,
  date: str`
- `dismiss(draft: Path, finding: StyleFinding, occurrence: Occurrence, sentence:
  str, reason: str | None) -> DismissedRow` (raises `UsageRefused` without a
  dossier, or if already dismissed)
- `restore(draft: Path, occurrence_id: str) -> DismissedRow` (raises
  `UsageRefused` if absent)
- `apply(findings: list[StyleFinding], rows: dict) -> list[StyleFinding]` sets
  `dismissed` on occurrences, `count`/`dismissed` per group.

- [ ] Failing tests: dismiss then `check` shows `count` one lower and the
      occurrence carries `dismissed`; insert a paragraph elsewhere → still
      dismissed; change the sentence → finding back, row stays; `restore`
      removes the row; file is a Markdown table a person can read (assert header
      line); no dossier → `UsageRefused`; `dossier status` on an existing
      dossier does not report the file missing.
- [ ] Run → fail. Implement. Run `python -m pytest tests/core/draft -q -k "style
      or dossier"` → pass.
- [ ] Commit.

### Task 3: Fix in the core and the CLI verbs

**Files:**

- Create: `chitragupta/core/draft/style_fix.py`,
  `chitragupta/core/draft/style_actions.py` (builders for fix/dismiss/restore
  with `@results.command` INVOCATIONs, as `style_check.build_style`)
- Modify: `chitragupta/cli/draft/style.py` (dispatch on first word
  `fix|dismiss|restore`; `--dismissed`),
  `chitragupta/core/draft/style_report.py` (group id + occurrence ids, "(N
  dismissed)", `--dismissed` view), `chitragupta/core/policy/rows.py` (rows
  115–117: `draft style fix` 4, `draft style dismiss` 4, `draft style restore`
  4, draft-scoped like row 109), snapshot label kind in `dossier/_rollback.py`
  (`take_cli_snapshot(draft, "style-fix")` or reuse with a `cli-` prefix)
- Test: `tests/core/draft/test_style_fix.py`, `tests/cli/...` per existing CLI
  test layout, policy row tests that enumerate rows

**Interfaces:**

- Consumes: Task 1 `group`, `Occurrence`, `Fix`; Task 2 `dismiss`, `restore`,
  `read`.
- Produces: `apply_fix(text: str, occ: Occurrence, match: str, replacement: str
  | None) -> str` (pure; keeps initial capital, eats one adjacent space on
  remove, capitalises next word when removal began a sentence);
  `build_style_fix(draft: str, id: str, with_: str | None = None) ->
  StyleFixPayload` (`changed: list[{id, line, before, after}]`, `skipped:
  list[{id, reason}]`, `snapshot: str | None`, `gate`);
  `build_style_dismiss(draft, id, reason=None)`, `build_style_restore(draft,
  id)`.

- [ ] Failing tests: "is comprised of"→"comprises" style replace; remove: `"This
      is obviously true."` → `"This is true."` and `"Obviously the sky."` →
      `"The sky."`; "Utilize X" → "Use X"; group fix on a `repair="review"`
      group refuses listing occurrence ids; occurrence fix on review allowed;
      several replacements without `--with` → skipped and named; overlap with
      `\citep{a}` or `[@a]` → refused; stale id → refused "not found"; snapshot
      taken; exit 0 for `draft style` listing; `draft style fix` writes
      atomically and runs the gate.
- [ ] Run → fail. Implement. CLI text shows every occurrence id under its group.
- [ ] Run `python -m pytest tests/core/draft tests/cli tests/core/policy -q` →
      pass. Update the CLI reference page for `draft style` in `docs/` (find it
      with `grep -rl "draft style" docs`).
- [ ] Commit.

### Task 4: Agenda reads dismissals

**Files:**

- Modify: `chitragupta/core/review/agenda/_items_findings.py::prose_items`,
  `assets/schemas/agenda.schema.json` (or wherever the agenda schema lives),
  `.claude/skills/agenda-reviser/SKILL.md` (one line: an item's places are its
  listed occurrences) and its shipped copy if skills are mirrored (check
  DEVELOPER-AGENTS.md)
- Test: existing agenda tests under `tests/core/review/`

- [ ] Failing tests: group with all occurrences dismissed → no item; partly
      dismissed → summary count is the live count and `detail["occurrences"]`
      lists only live `{id, line}`; item id unchanged.
- [ ] Run → fail. Implement. Run `python -m pytest tests/core/review -q` → pass.
      Commit.

### Task 5: Webapp routes for dismiss and restore

**Files:**

- Modify: the webapp route module that registers tier-4 draft writes (follow
  `chitragupta/webapp/_routes/style_authored.py` / row-109 pattern for `draft
  tokens mark`), register `POST /api/draft/style/dismiss` and
  `/api/draft/style/restore` over Task 3's builders
- Test: `tests/webapp/` beside `test_tier4_routes.py`; route/policy parity tests
  that enumerate routes

- [ ] Failing tests: POST dismiss then GET `/api/draft/style` shows it
      dismissed; restore undoes; unknown id → 4xx with the core's message;
      agent-session call obeys the policy row.
- [ ] Implement, run `python -m pytest tests/webapp -q` → pass. Commit.

### Task 6: Margin cards in the Edit view

**Files:**

- Modify: `frontend/src/editor/findings.ts` (Finding gains `id, group, from?,
  to?, fix?, dismissed?, rule, repair`), `frontend/src/editor/codemirror.ts`
  (span decorations by severity, position mapping via a StateField, `applyFix`,
  `select`), `frontend/src/editor/DraftEditor.vue`
- Create: `frontend/src/editor/StyleCards.vue` (cards + chips),
  `frontend/src/editor/columns.ts` (code-point column → UTF-16 offset per line)
- Modify: `frontend/src/api/draftText.ts` (dismiss/restore calls)
- Test: vitest beside existing editor tests; one Playwright e2e in the existing
  e2e suite for fix-then-save and dismiss

- [ ] Failing vitest: column conversion with an emoji earlier on the line; a fix
      splices the core's replacement; editing inside the span disables Fix;
      chips filter All/Errors/Warnings/Suggestions/Dismissed; Dismissed cards
      show Restore.
- [ ] Implement. Cards in a right margin aligned to `lineBlockAt`, a list below
      the editor under ~768px. Fixed cards grey out ("fixed, save to re-check")
      until the post-save style run.
- [ ] Run `npm --prefix frontend run test` and type-check/lint as
      DEVELOPER-AGENTS.md says → pass; run the e2e → pass. Update the webapp
      help page for the Edit view (mind the help bundle cap). Commit.

### Task 7: Docs, version, PR

- [ ] `docs/WRITING-STANDARDS.md` §9: how a finding is set aside (dismiss vs
      `style_exceptions.toml`).
- [ ] MINOR version bump and CHANGELOG entry per DEVELOPER-AGENTS.md.
- [ ] Full suite (split runs), frontend checks, `scripts/check_local`
      equivalents.
- [ ] Push branch, open one PR closing #1479; merge on green CI with
      `scripts/merge_pr.py` (owner's standing rule); no release.
