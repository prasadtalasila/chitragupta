# Retention, authorship tint, agent-run checkpoints, and token lines in bundles

Status: **approach and calls approved 2026-12-14 in conversation.** Written 2026-12-14 for issues
#1487 (CW-5) and #1495, on branch `1487-retention` (from `main` at
bda8365f). One PR closes both.

**Written for** whoever plans and builds #1487 and #1495. **Assumed:**
the snapshot store (`chitragupta/core/draft/dossier/_versions.py`,
DRAFT-ITERATION.md), the token log (`chitragupta/core/tokens/`,
TOKENS.md), the webapp agent pane (`chitragupta/webapp/agent/session.py`,
`draft_binding.py`), bundles (`_archive.py`, MIGRATION.md), and the
review-aid rules R3 and R10 (FEATURE-ROADMAP.md, AUTO-IMPROVEMENT.md).

## Why

Chakrabarty et al. (C&C '24, §5.3, Fig. 7) found writers kept under 35 %
of a model's first draft in half their stories, and that writers felt
they went "along with the narrative the AI created" (§6.3). chitragupta
cannot say how much of what its skills write survives a person's
editing. Two readers want that:

- **the author**: which text in the draft is still the agent's,
  untouched, so they know where their own judgement has not yet passed;
- **the skills' maintainer**: which skills' output is kept, so its
  tokens are worth spending; CW-9 (#1491) is gated on this number.

#1495: `content/tokens.jsonl` is outside every dossier, so a
`dossier export` bundle drops it and a restored project reports no token
use. The owner asked for it in the same PR.

## Owner decisions (2026-12-14)

1. **Text of unknown origin counts as the person's.** An agent edit with
   no checkpoint around it (Claude asked to fix a paragraph with no
   skill) is not attributed to the agent. The tint shows only provable
   agent text, and "agent words" is never inflated.
2. **Agent-run checkpoints are ordinary snapshots** in the dossier's
   `versions/`, with a new trigger `agent-run`. They survive rollbacks
   (subfolders are never restored or deleted), travel in bundles, can be
   diffed against and rolled back to. Size is not a concern.
3. **Agent-run checkpoints are hidden from version lists unless asked**:
   `dossier versions --all` in the CLI, a "Show agent-run checkpoints"
   box in the webapp, a hidden count always printed.
4. **Every version listing shows date and time to the minute, with the
   year**: `2026-12-14 11:02` in the CLI, `14 Dec 2026 11:02` in the
   webapp, and the webapp's version pickers show the same line, never a
   folder name. Wireframes: branch `issue-assets/webapp-layout`,
   `wireframes/proposals/versions-checkpoints/` (1-versions-default,
   2-versions-all, 3-cli), sources under
   `wireframes/src/versions-checkpoints/`.
5. **No version delete verb.** Clutter is answered by hiding (3).
6. **#1495 ships in this PR.**

Calls I made that the owner accepted:

7. **Retention counts words, by label propagation** (below), not
   Rouge-L: one pass yields both the per-section numbers and the tint.
8. **A later agent rewrite counts as "not kept"** for the earlier run.
   If draft-reviser rewrites survey-writer's §2, survey-writer's
   retention falls. That is the number CW-9 needs.
9. **The Diff/Roll back pickers follow the same show/hide setting** as
   the table.
10. **Restore's dry-run card in the webapp** shows "N token lines to add,
    M already present", as the CLI prints.

## Approaches considered

- **Agent-run checkpoints as snapshots in `versions/`** (chosen, decision
  2). Reuses `take`, `versions`, `diff --against`, rollback and export.
  Cost: a longer list, answered by decision 3.
- **A separate `authorship/` folder of text-only checkpoints.** Invisible
  in Versions, so no diff or rollback to them, and a second history beside
  `versions/`. Rejected by the owner.
- **A single top-level log file in the dossier.** A rollback writes
  top-level files back and would drop later rows (the #1460 trap), and
  `mark-revision`'s "unchanged" test compares top-level files, so a log
  growing at every mark would defeat its skip. Rejected.
- **Retention metric: Rouge-L recall per run** (the paper's). Gives one
  number per run but cannot say which words to tint, and counts words a
  run inherited as its own. Rejected for decision 7.

## Design

### Checkpoints

- **Trigger `agent-run`** joins `TRIGGERS` in `_versions.py`, taken
  with the dossier (`with_dossier=True`). **An `end` checkpoint is
  skipped when the draft and dossier are unchanged since the latest
  snapshot** (the `mark-revision` test). **A `start` checkpoint is never
  skipped**: retention pairs a run's end with the snapshot just before
  it, so the start must exist (builder-check finding 1).
- **Its record** (`snapshot.json`) gains optional fields: `phase`
  (`"start"` or `"end"`, agent-run only), `skill` (a name or null,
  agent-run only), and `harness` and `session` (as in the token log),
  written on **every** snapshot taken inside a harness session
  (`_session.current`, or the webapp adapter's own), so a `mark-revision`
  records them too. Older snapshots read without them.
- **Where end checkpoints are taken:**
  - `draft tokens mark` (`_mark.py`), which every skill already runs as
    its last step, takes an `end` checkpoint naming its `--skill`,
    whether or not a token line could be written.
  - The webapp agent pane, at each turn end with a draft bound
    (`session.py`, beside `_mark_turn`), takes an `end` checkpoint with
    `skill: null`. When the turn's skill already took one, the unchanged
    test skips the second.
- **Where start checkpoints are taken** (each only inside a harness
  session, so a person running the same command by hand starts no run):
  - The webapp agent pane, when a prompt is sent with a draft bound.
  - `dossier mark-revision` (draft-reviser and agenda-reviser open with
    it): its own snapshot is the start; when its unchanged test skips
    that snapshot, it writes an `agent-run` `start` instead.
  - `dossier init` (every genre skill opens with it) when the draft file
    already exists, as the new-draft wizard's stub does
    (`_init_create.py` writes a title line). When the draft does not
    exist yet, the start checkpoint records an empty draft, so a genre
    run's whole first draft pairs like any other run.
  - `corpus-reviser` runs none of these, so under decision 1 its words
    count as the person's. Known gap, named in the report's footnote and
    in DRAFT-ITERATION.md; closing it is a skill edit (a `mark-revision`
    step) left for a later issue.
- **Under a draft scope**, the checkpoint is taken by core code inside a
  command or the webapp the policy already lets run; no new agent-facing
  verb and no new policy row for it.

### Attribution (decision 1, 7, 8)

`core/review/retention.py` (new) walks the draft's versions in order,
plus the live draft as the last state, carrying a label for every word.

- **Words** are the draft's prose words, tokenised the way the other
  word-level aids do (`_passage_words.py` or `sentences.py`; builder's
  choice, documented). Citekeys, math, code and markers are not words.
- **Diff between consecutive states**: word-level LCS
  (`difflib.SequenceMatcher` on word lists, `autojunk=False`). Matched
  words keep their label; inserted words take the label of the step.
- **A step's label** is agent run `R` when the step ends at `R`'s
  `agent-run` `end` checkpoint **and** the snapshot just before it is a
  run start (an `agent-run` `start`, or a `mark-revision` carrying a
  `session`). A draft whose first snapshot is an `end` (written by hand,
  or by a run that started no checkpoint) is the person's. Pairing is by
  adjacency, not by session id: the webapp's own session id and the one
  `tokens mark` finds need not match across adapters (builder-check
  finding 4), and any snapshot in between (a `webapp-edit-*` from a Save
  mid-turn) breaks the pair. Every other step is labelled **person**,
  which includes unknown origin (decision 1).
- **Rollback**: a `before-rollback-*` snapshot followed by a state equal
  (fingerprint) to an earlier version restores that version's labels,
  not a diff. Builder documents and fixtures it.
- **Per section**: a word belongs to the section (heading) it sits in at
  the state where it was written. "Kept" counts the words of run `R`
  still labelled `R` in the live draft; `kept %` = kept / written.
  The report has one row per (section at writing time, run), sections in
  the current draft's order, sections gone since listed last.
- **The tint** is the live draft's words still labelled with an agent
  run, as source ranges.

### `review retention`

- A new review aid, registered in `review.AIDS` and
  `cli/review/_registry.py` with its help line (R10); **continuous**
  (R3): a person reads it, no agenda consumes it, no loop acts on it.
- `review retention <draft> [--json]` writes
  `content/review/<topic>/<stem>.retention.md` and `.json` like the
  other aids, and prints the table of the issue's example plus a total
  row and a line saying what counts as the person's (decision 1).
- **JSON** holds per-row numbers and the tint ranges (line, start
  column, end column, run) for the webapp. Deterministic; no model.
- A draft with no `agent-run` checkpoints says so and how they come to
  exist (a skill's closing mark, a webapp turn), exit 0.
- Policy: tier 1 read row (`_RD`), next free row number at build time
  (the carry branch reserves from 118). Parity: one core, a GET route,
  a parity row.

### Webapp

- **Review › Retention** step (wireframe nav): the table, plus a toggle
  that switches Read view's tint on for this draft.
- **Authorship tint in Read view** (`MarkdownRead.vue`; `TexRead.vue` if
  it shows source text, else documented as Markdown only): spans
  labelled agent and untouched get a light tint with the run's skill in
  a tooltip. Off by default; the toggle lives in Read view's toolbar as
  well.
- **Versions step** becomes a table (wireframes 1 and 2) instead of the
  command form: `#`, When, Taken by, About, Diff, Roll back…; the
  "Show agent-run checkpoints" box with a count chip; "N versions ·
  size". Diff opens the reviewer-copy/diff step with `--against` filled;
  Roll back… opens the existing confirm flow with the version filled.
- **"Taken by"** is derived: the trigger, except `manual` snapshots whose
  label starts `webapp-bind-`, `webapp-edit-`, `webapp-<row>-`,
  `before-rollback-` show that kind, and a plain `manual` shows
  `manual`.
- **Pickers** (`CommandForm.vue` `against` / `version`) show the same
  line and follow the show/hide setting (decision 9).

### CLI: `dossier versions`

- Newest first; `NNN  YYYY-MM-DD HH:MM  taken-by  about`; agent-run rows
  hidden unless `--all`; a closing line `N agent-run checkpoints hidden;
  --all shows them.` when N > 0. `--json` always lists every version and
  adds `hidden` (decision 3), plus the new optional fields.
- Newest-first is a change from today's oldest-first output; CLI.md and
  any test or skill reading the text order are updated.

### #1495: token lines in bundles

- **Export** adds the `tokens.jsonl` lines whose `draft` is one of the
  bundled drafts as a `tokens.jsonl` member at the bundle root. A
  topic or whole-project export takes the lines of every draft in it.
  Lines with no `draft` (finals, unattributed) are left out.
- **Restore** reads that member; the dry run reports
  `tokens.jsonl: N lines to add, M already present`; `--force` appends
  the N. "Already present" compares the whole line as parsed JSON, so
  restoring twice adds nothing. A bundle with no member (older bundles)
  reports nothing about tokens.
- MIGRATION.md's row and TOKENS.md say what a bundle carries.
- Webapp: restore's dry-run card shows the same counts (decision 10).

## Constraints

- **The citekey rule** (CLAUDE.md): fixtures use only citekeys the test
  corpus already has, or none; retention never touches citations.
- **R3**: retention never feeds an agenda, baseline or loop.
- **CLI/webapp parity over one core** (owner, 2026-12-13).
- **100 % line and branch coverage**; house style: minimal comments,
  none in tests; CODE-STANDARDS.md.
- **One MINOR bump** for the PR; release only on the owner's say-so.
- **No skill text changes**: every checkpoint is taken by code the
  skills already run, so no skill-bench run is needed.

## Left to the builder

- Word tokeniser choice, and the mapping from rendered Read view back to
  source ranges for the tint.
- The exact module split under `core/review/` and `webapp/_routes/`.
- Wording of report lines and notes, within decision 1's meaning.
- Policy and parity row numbers.
