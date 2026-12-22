# Section feedback: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [x]`) syntax for tracking.

**Goal:** A person asks for critique of one section and gets questions, notes
and suggested rewrites beside its sentences, kept nowhere and credited to the
agent when accepted.

**Architecture:** The agent writes a handoff file; `review feedback` checks it,
prints what passes and deletes it. The webapp's server takes that output,
**checks it again with the same core function**, and sends a `feedback` event.
The page holds the comments in memory, asks the server where each quote now is,
and names accepted rewrites in the Save, which the authorship journal replays
as the run's words.

**Tech stack:** Python stdlib, FastAPI, Vue 3, TypeScript, CodeMirror, vitest,
puppeteer.

**Spec:** [1483-section-feedback-design.md](1483-section-feedback-design.md).

## Global constraints

- Branch `1483-section-feedback`, one PR, one MINOR bump: 9.35.0, or the next
  free MINOR.
- No comment is written to disk except in `feedback.json`, which the command
  deletes, and in a waiting Save's file, which its recording deletes.
- `chitragupta/core/` never calls a model. `core/draft/` never imports
  `core/review/`.
- Line and branch coverage 100 %, Python and TypeScript. `max-args` 5,
  `max-locals` 15, 250 code lines a file.
- Comments only for critical constraints; none in tests. No citekey in a test
  outside the sample corpus's own (`sample_dt_sync_2023`, …), except one a test
  shows being refused, spelled `not_in_ledger_2020`.
- The first-load JS limit is 150,000 bytes: only the store's `feedback` handler
  may be in it.
- After payload types change: `python -m scripts.gen_schemas`.

## Review focus

1. The draft changed between the agent reading it and the command running: a
   quote that is gone is dropped and named, never placed wrongly (Task 2).
2. The same sentence twice in the draft: refused as ambiguous, and never
   replayed on the wrong one (Tasks 1, 3).
3. A comment arrives while an accepted rewrite is still unsaved: the accepted
   one stays accepted (Task 6).
4. An agent prints JSON that never went through the command, with an unknown
   citekey: no card (Task 4).
5. A quote with `*`, `$`, `\citep{}`, a `~`, or a hard line break in it is found
   as written (Task 1).

## Signed off

**Built** by the pull request that closes #1483, as 9.35.0. Fable signed off the
code too: three important and nine minor findings, all fixed.

Fable reviewed this plan on 2026-12-22: approve with changes, no blocker. All but
one finding is folded in. Not taken: leaving `authorship/pending/` out of an
export. A waiting Save already holds the whole draft before and after, so an
accepted rewrite in it reveals nothing more, and dropping it would lose who wrote
those words. Accepted as it is: a `feedback.json` whose command the person denied
stays until the next run, outside every snapshot and export.

## Files

| File | Responsibility |
| --- | --- |
| `core/draft/quotes.py` (new) | Find a quote in a text, white space ignored. Pure |
| `core/review/_feedback_sections.py` (new) | A section's lines from its title. Pure |
| `core/draft/draft_diff/_sections.py` | `cuts` with levels |
| `core/draft/dossier/_versions.py`, `_archive.py` | Leave `feedback.json` out |
| `core/review/_feedback_checks.py` (new) | One comment: its checks, warnings, id. Pure |
| `core/review/feedback.py` (new) | `check`, `place`, `build_feedback`; reads and deletes the file |
| `cli/review/feedback.py` (new) | The verb and its text |
| `core/draft/authorship/_accepted.py` (new) | Replaying accepted rewrites. Pure |
| `core/draft/authorship/_record.py`, `_store.py` | The waiting Save carries them; `run_now` |
| `webapp/agent/_feedback.py` (new) | From a command's output to a `feedback` event |
| `webapp/_routes/feedback.py` (new) | `POST /api/review/feedback/place` |
| `webapp/_routes/draft_text.py` | `accepted` in the Save |
| `frontend/src/cards/feedback/*`, `cards/feedbackType.ts` (new) | Cards, form, held comments |
| `.claude/skills/section-feedback/` and its two mirrors (new) | How the agent critiques |

`core/`, `cli/` and `webapp/` are in `chitragupta/`.

---

### Task 1: Finding quotes and sections

**Produces:**

```python
# core/draft/quotes.py
def find(text: str, quote: str) -> list[tuple[int, int]]     # [] for a blank quote
def only(text: str, quote: str) -> tuple[int, int] | None    # None unless exactly one
# core/review/_feedback_sections.py
class SectionRefused(UsageRefused): ...
def lines_of(text: str, suffix: str, title: str | None, line: int | None) -> tuple[int, int]
```

`find` joins the quote's escaped words with `\s+` and scans once, overlapping
matches included. `lines_of` uses the headings `draft_diff._sections` cuts at; a
section ends before the next cut whose level is the same or higher. To give it
levels, `draft_diff._sections` gains `cuts(text, suffix) -> list[Cut]`
(`title, level, line`) that `split` also uses.

- [x] Tests, `tests/core/draft/test_quotes.py`: a quote hard-wrapped across
  lines is found and the slice keeps its newline; each of `*a*`, `$x_1$`,
  `\citep{sample_dt_sync_2023}`, `Fig.~2` and `a (b) [c]` is found literally;
  twice gives two spans and `only` gives None; `"  "` gives `[]`; `aa` in `aaa`
  gives two.
- [x] Tests, `tests/core/review/test_feedback_sections.py`: a `##` section
  includes its `###`s and stops at the next `##`; a `#` title is never a
  section; None is everything above the first section, and the whole file with
  none; a `#` inside a code fence is not a heading; a repeated title without
  `line` is refused naming both lines, and with it is chosen; an unknown title is
  refused listing the sections; LaTeX `\section`/`\subsection`.
- [x] Implement; both files pass; `tests/core/draft/draft_diff` still passes.
  Commit.

### Task 2: `review feedback`

**Consumes:** Task 1. **Produces:**

```python
Kind = Literal["question", "note", "rewrite"]
class FeedbackComment(TypedDict):
    id: str; kind: Kind; line: int; span: ClaimSpan; quote: str; text: str; warnings: list[str]
class FeedbackRun(TypedDict):
    id: str; harness: str; session: str
class FeedbackPayload(Envelope, results.Noted):
    draft: str; section: str | None; section_line: int; fingerprint: str
    comments: list[FeedbackComment]; dropped: list[str]; run: FeedbackRun | None
class FeedbackPlace(TypedDict):
    id: str; line: int; span: ClaimSpan; quote: str
def check(draft: Path, asked: Asked) -> Checked           # Checked: comments, dropped, fingerprint
def asked_of(raw: object) -> Asked                         # UsageRefused on a wrong shape
def place(draft: Path, quotes: Mapping[str, str]) -> Placed   # Placed: fingerprint, places
def build_feedback(draft: str) -> FeedbackPayload
# core/draft/authorship: run_now(draft, where) -> {"id","harness","session"} | None
```

Constants: `MAX_COMMENTS = 20`, `MAX_TEXT = 2000` characters for a quote or a
text, `MAX_PRINTED = 12_000` bytes of the JSON as printed, `MAX_FILE = 100_000`
bytes. `dossier.FEEDBACK_JSON = "feedback.json"`. `id` is 8 hex characters of
sha256 over kind, white-space-normalised quote and text, joined by `\x00`.

Checks on a comment, in order; each drops it with a sentence naming its number:

1. the quote is once in the draft and inside the section;
2. it lies in one paragraph or list item: one `_blocks.spans` block that is not
   a table row or heading, and touches no code or displayed equation. `spans`
   cuts a fence at a blank line and names no kind, so those come from
   `_markdown_inert`'s non-prose spans and, in `.tex`, an environment scan;
3. every key it names is in the ledger with a parsed PDF
   (`citation_gate.citable`). Keys are read as Pandoc and as LaTeX, and also in
   backticks or bare when shaped `word_…_YYYY` or `word_…_nodate`;
4. a rewrite: each key is one the section cites; it is not the quote
   unchanged, white space aside; it does not start a heading, table, fence or
   list; in `.tex`, no unescaped `%`. Its text is stored as one line.

Warnings on a rewrite: `Drops the citation [@key]` for each key cited fewer
times than in the quote, and `Adds the number 71` for a number its section does
not hold.

- [x] Tests, `tests/core/review/test_feedback.py`, on a two-section draft and
  the sample ledger: one test for each check and warning above, exact sentence
  asserted; the kept comments still print when one is dropped; `quote` and `span`
  are the draft's own slice; same input gives the same ids; 21 comments, an
  over-long text, a wrong `kind`, a non-list and broken JSON are each refused.
- [x] Tests for the file: it is gone after success, after a refusal and after a
  dropped comment; a missing one says how to write it; a `dossier snapshot` and
  an `export` taken while it exists leave it out; `run` is the open run's id in
  the same session, a new `r` + 12 hex id otherwise, and None with no session.
- [x] Policy: `Row(136, "review feedback", 4, **_DD)`, 136 in `binding.ROLES`
  as `_DRAFT`, `FEEDBACK_JSON` in `FILE_TOOL_DOSSIER` (and in
  `test_draft_paths.py`'s `_dossier_names()`, never in `dossier.FILES`).
  Tests: the write and the command are allowed with the draft bound under the
  webapp scope and under the terminal scope of each harness's hook, ask when
  unbound, and the command is refused by the guard for another draft.
- [x] CLI: in `VERBS` and `command_help`; text is a numbered list of
  `1. line 27  rewrite` with the quote, the text and `! warning` lines, then
  `Left out: …`. `--help` shows the file's shape, since that is what an agent
  reads. Tests for both forms.
- [x] Parity: row 136 is `NoRoute("AGENT", …)` with a test of this task as proof,
  repointed at Task 4's. Schemas regenerated. Census sizes updated. Commit.

### Task 3: Crediting an accepted rewrite

**Produces:** `authorship.Accepted` (`id, quote, text, harness, session, run`)
and `authorship.saved(draft, before, after, accepted=())`.

```python
# _accepted.py
def replays(before: str, after: str, accepted: Sequence[Accepted]) -> Iterator[tuple[Accepted, str]]
```

Yields each accepted rewrite with the text after it, in the order given, each on
the text the one before left. Skips one whose quote is not once in that text, or
whose quote is still in `after` while its rewrite is not.

`_Recorder._take` steps `before` by the Save's person, then each replay by its
run (`agent`, `harness`, `session`, `for`) with `suggestion` and `accepted_by` on
the entry, then `after` by the person. No `skill`: the id may be an open run's,
and `_labels._agents` would write it onto that run's other entries.

- [x] Tests, `tests/core/draft/authorship/test_accepted.py`: the rewrite's new
  words are the run's and its kept words keep their author; words typed over it
  are the person's; an undone one leaves no agent entry; two accepted in one
  Save give two entries; a quote present twice is skipped; a waiting Save written
  without `accepted` reads as before; a malformed `accepted` costs its credit and
  never the Save; the entry holds `suggestion` and `accepted_by`; a rollback
  over it still works.
- [x] Implement, full authorship folder passes. Commit.

### Task 4: The event and the routes

**Consumes:** `check`, `asked_of`, `place`, `Accepted`. **Produces:**

```python
class FeedbackEvent(TypedDict):  # events.py
    kind: Literal["feedback"]; seq: int; agent: str | None
    draft: str; section: str | None; comments: list[FeedbackComment]; run: FeedbackRun
# POST /api/review/feedback/place  {draft, quotes: {id: quote}}
#   -> api/feedback-placed: {fingerprint, places: list[FeedbackPlace]}
# POST /api/draft/text gains  accepted: list[{id, quote, text, run: {id, harness, session}}] = []
```

`_feedback.py` holds the relay as a mixin beside `TurnMarks`, since `session.py`
has four code lines to spare. It hears each `result`. When it is ok and its text
holds the verb, it takes the JSON document from the text, rebuilds an `Asked`
from its section, `section_line` and comments, runs `check` on the core executor,
and publishes the event with `keep=False`. The run is never read from the text:
the relay calls `run_now(draft, where)` with the session's own harness and id.
The draft must pass `confined`, `draft_problem` and `unlinked`. Nothing readable
or nothing left publishes nothing. `Session._end` waits for it.

The place route and `accepted` take up to 200 entries, since several rounds of
comments can be held at once; 20 is one command's limit.

- [x] Tests, `tests/webapp/agent/test_feedback_event.py`: a real command's
  output gives the event for its draft, bound or not; output with text around
  the JSON, as a harness mixes stderr in, still reads; forged output with
  `not_in_ledger_2020` gives none; a repeated section title still gives cards;
  the text form gives none; a symlinked draft gives none; a failed or cut-off
  result gives none; a page that attaches later is not sent it; a raising
  check is logged and the session goes on.
- [x] Tests for the routes: a place after an edit elsewhere moves the span, one
  whose sentence changed is absent; another folder's path is 403; a Save with
  `accepted` is recorded as the run's; 201 quotes and a bad run id are 422; an old
  page's Save without the field works.
- [x] `WEBAPP_ONLY` entry, `api_shapes`, schemas. Commit.

### Task 5: The skill

- [x] `.claude/skills/section-feedback/SKILL.md`, its `.agents` copy and its
  `.opencode` variant; `pyproject.toml`'s package lists, `opencode.json`, the
  bench task, and each test that lists the skills.
- [x] It says: resolve the draft and section; read `scope.md`, `steering.md`
  and the section; at most ten comments, fewer when fewer matter; follow the
  person's prompt when they gave one; quote whole sentences copied from the
  file; a rewrite cites only what its section cites; leave `draft style`
  findings alone; write `feedback.json`, run the command with `--json` (the
  cards read it), and once more only if everything was refused; in the webapp
  say the counts and stop; in the terminal show the list and, on "apply N",
  hand that rewrite to `draft-reviser` word for word.
- [x] The skill tests pass. Commit.

### Task 6: The cards

**Consumes:** the event, both routes. **Produces:** `useFeedbackType(source)`,
`acceptedOf(draft)`, `FeedbackAsk.vue`.

- `agent` store: `feedback: FeedbackEvent[]`, and a handler that only pushes.
- `cards/feedback/held.ts`: a module-level map from draft to comments, which
  outlives any view and dies with the page. Takes events out of the store; skips
  an id it holds.
- After the editor loads, saves or re-reads, and when comments arrive, it asks
  `place`. An answer whose fingerprint is not the editor's `expect` is dropped,
  since a re-read follows. A comment not placed is removed. A placed one loses
  its accepted mark only when the editor holds no unsaved text.
- Accept is `replaceClaim`; when it says no, the card says the sentence changed.
- `DraftEditor.save` sends `acceptedOf(draft)`.
- `source` gains `dirty`. The type is the first in the list, Edit view only, with
  the look of wireframes 04 to 09 and the form of 01 and 02. The section list is
  `GET /api/draft/dossier/sections`, less a Markdown `#` title and LaTeX levels
  below `\subsection`. The prompt gives the heading's line and names the command
  with `--json`. A dossier file's
  editor has no Feedback button.

- [x] Tests, `frontend/tests/cards-feedback*.test.ts`: the form starts on the
  section holding the cursor; a rewrite's warnings show; cards for this draft only;
  each kind's buttons; Accept changes the buffer and dims the card; Save sends it
  and it is gone; an undone one comes back open; Discard, Discard all; filters;
  the Review-focus case 3; edits elsewhere keep a card, an edit to its sentence
  dims it and a Save drops it; a failed `place` says so and keeps the cards;
  the button is off while unsaved; the filled prompt with and without the
  person's words; the "asks twice" line only when not handed over.
- [x] `npm run size` passes.
- [x] `frontend/e2e/feedback.test.ts` with the stand-in agent running the real
  command: ask, cards, Accept, Save, `review authorship` credits the run, reload
  leaves none. Commit.

### Task 7: Docs and shipping

- [x] CLI.md, AUTHORSHIP.md (the three passages and #1483's row), DOSSIER.md,
  REVIEW.md, FEATURES.md, ARCHITECTURE.md, SECURITY.md (the Save's new field and
  the route), `docs/web/`, AGENTS.md, README tables, HARNESS.md if it lists
  handoff files, the roadmap row, INSPIRATION.md. Grep for counts the new skill,
  verb, card type, row and event move.
- [x] Version 9.35.0, `uv lock`. Full suite with coverage, `check_local.sh`, the
  e2e suite in Chrome, and one run with a real agent.
- [x] Fable reviews the branch and its findings are fixed; the OpenCodeReview
  step. PR, green CI, merge, tag `v9.35.0`, check the release and PyPI. Edit
  #1483's by-id commands.
