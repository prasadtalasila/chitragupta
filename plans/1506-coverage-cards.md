# Coverage cards Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
superpowers:subagent-driven-development (recommended) or
superpowers:executing-plans to implement this plan task-by-task. Steps use
checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show, at each `##` heading of a draft, the uncited corpus papers that
the section's own queries found and `rejected.md` does not already name, with
See source and Reject, in the webapp and the CLI.

**Architecture:** The core extends `review coverage`'s filed report with each
paper's queries, ranks and retrieved passage. A new read (`review
coverage-cards`) combines that report with the cheap live parts (cited set,
`rejected.md`, headings, query placement) without re-running the searches.
Reject and unreject append or remove marked rows in `rejected.md`. The webapp
adds a third `CardType` and generalises #1486's `SourceOverlay` into a paper
overlay with a footer for card actions.

**Tech Stack:** Python 3 stdlib core, FastAPI webapp routes, Vue 3 + shadcn-vue,
vitest, Playwright e2e, generated JSON schemas (`scripts/gen_schemas.py`).

**Spec:** `plans/1506-coverage-cards-design.md` (approved 2026-12-16).
Wireframes: branch `issue-assets/webapp-layout`,
`wireframes/proposals/coverage-cards/` (c01-c13, c08b).

## Global Constraints

- One branch `1506-coverage-cards`, one PR, one MINOR bump in `pyproject.toml`
  (9.23.0 → 9.24.0). No release unless the owner says so.
- 100 % line and branch coverage, Python and frontend. No comments in tests;
  comments elsewhere only for critical constraints.
- Fixtures, docs and examples use only `docs/examples/sample-project` citekeys
  (`sample_dt_overview_2024`, `sample_dt_sync_2023`, `sample_dt_factory_2022`,
  `sample_ml_anomaly_2023`, `sample_std_interop_2021`). Never a made-up key.
- A key read bare from `rejected.md` counts only if the ledger holds it
  (`known_citekeys()`); with no readable ledger, only backticked and `@` keys
  count.
- The browser never matches text or places queries; the core sends lines,
  anchors and passage digests.
- New UI goes in the lazily loaded workspace chunk; initial JS must stay under
  its 150,000 B budget.
- Every new verb or flag gets a row in `chitragupta/core/policy/rows.py`; reject
  and unreject are tier 4, `_HUMAN`.
- Every feature exists in both the CLI and the webapp, over one core.
- Fixed strings: reason default `rejected from coverage card, no reason given`;
  placement ratio `1.2`; card chip `Coverage <n>`; filters `To judge` (default),
  `Rejected`; toast `Rejected <citekey> · written to rejected.md` with `Undo`
  and `Add reason`; disabled chip `Coverage · no recorded queries`.
- Commit trailers: no AI co-author lines (owner rule). PR-body bullets start
  with a letters-only verb.

## Review Focus

- `rejected.md` missing, or present without the table: `--reject` creates it
  from the dossier template (`_create.py:_REJECTED_TEMPLATE`) and appends the
  row (Task 6 test).
- A heading renamed or deleted after the report was filed: placement runs on the
  current text, so the rows of a deleted section move to the next-best section
  or Whole draft, and are never anchored to a line that no longer holds a
  heading (Task 3 test).
- A candidate that has left the ledger since the report was filed: its row is
  dropped and never shown (Task 5 test).
- A reason containing `|`, a newline or `<!--`: written as one line with `|`
  escaped as `\|`, and the marker still found (Task 6 test).
- A `rejected.md` with no final newline, or with CRLF endings, before a reject
  (Task 6 test).
- Two `##` headings with the same text: each placement and anchor uses the
  heading's line, and a query tied between them goes to Whole draft (Task 3
  test).

---

### Task 1: Read bare citekeys in `rejected.md`, everywhere

**Files:**

- Modify: `chitragupta/core/draft/dossier/_citekeys.py:45-78`
  (`rejected_row_lines`, `rejected_rows`, `rejected_reasons`)
- Modify: `chitragupta/core/draft/dossier/_discover_rows.py:135`,
  `chitragupta/core/draft/dossier/_drift.py:193` (pass `known`)
- Test: `tests/core/draft/test_dossier_rejected_bare.py` (new), and update
  `tests/core/draft/test_dossier_discover_rows.py` and drift tests in
  `tests/core/draft/test_dossier.py` where output grows

**Interfaces:**

- Produces: `rejected_cell_citekeys(cell: str, known: set[str] | None) ->
  list[str]` in `_citekeys.py`; `rejected_row_lines(dossier: Path, known:
  set[str] | None = None) -> list[tuple[int, str, str, str]]`, and the same
  `known` keyword on `rejected_rows` and `rejected_reasons`.

- [ ] **Step 1: Write the failing tests**

```python
ROWS = (
    "| citekey | query that surfaced it | why rejected |\n|---|---|---|\n"
    "| sample_dt_sync_2023, sample_ml_anomaly_2023 (dup) | q one | general |\n"
    "| sample_std_interop_2021 (Builder round) | q two | off-topic |\n"
    "| `sample_dt_factory_2022` | q three | kept elsewhere |\n"
    "| not_in_ledger_key | q four | gone |\n"
)
KNOWN = {"sample_dt_sync_2023", "sample_ml_anomaly_2023", "sample_std_interop_2021", "sample_dt_factory_2022"}

def test_bare_comma_listed_and_annotated_keys_are_read_with_known(tmp_path):
    (tmp_path / "rejected.md").write_text(ROWS)
    keys = [key for _, key, _, _ in rejected_row_lines(tmp_path, KNOWN)]
    assert keys == ["sample_dt_sync_2023", "sample_ml_anomaly_2023", "sample_std_interop_2021", "sample_dt_factory_2022"]

def test_without_known_only_delimited_keys_are_read(tmp_path):
    (tmp_path / "rejected.md").write_text(ROWS)
    assert [key for _, key, _, _ in rejected_row_lines(tmp_path)] == ["sample_dt_factory_2022"]
```

Plus: discover lists the bare-key rows of a fixture dossier; drift's `declined`
includes them.

- [ ] **Step 2: Run** `pytest tests/core/draft/test_dossier_rejected_bare.py
      -q`. Expected: FAIL (first test reads only the backticked key).

- [ ] **Step 3: Implement.** `rejected_cell_citekeys` = `_citekeys(cell, known)`
      plus, when `known` is given, every `PANDOC_KEY` token of the cell
      (`findall`) that is in `known`; order kept, duplicates dropped. A cell
      written `a/b` with no spaces reads as one token, so neither key is found
      (accepted: real rows space the slash). `rejected_row_lines` uses it on
      `cells[0]`. Discover and drift pass the ledger keys they load once per run
      (`dossier.known_citekeys()`).

- [ ] **Step 4: Run** the new test file plus `pytest tests/core/draft -q -k
      "discover or drift or dossier"`. Expected: PASS after updating the
      expected outputs that grew.

- [ ] **Step 5: Commit** `Read bare and annotated citekeys in rejected.md
      (#1506)`.

### Task 2: Remove rejected rows by the same rule (renames and carry)

**Files:**

- Modify: `chitragupta/core/draft/dossier/_rejected_rows.py` (`_without`,
  `drop_rejected`)
- Modify: `chitragupta/core/draft/dossier/_renames.py:202`;
  `chitragupta/core/draft/carry/dossier_edits.py:106-138` (`_tokens`,
  `_dropped`, `_rows_naming`, `_reopened`)
- Test: `tests/core/draft/test_dossier_renames.py`,
  `tests/core/draft/carry/test_carry_apply.py`,
  `tests/core/draft/carry/test_carry_undo.py`

**Interfaces:**

- Consumes: `rejected_cell_citekeys(cell, known)` and `COVERAGE_MARK` (Task 1,
  in `dossier/_citekeys.py`).
- Produces: `drop_rejected(text: str, old: str, left=..., *, at_form: bool =
  False, known: set[str] | None = None) -> str`. With `known`, a bare `old`
  token, its trailing `(…)` annotation and one separator (`,` or `/`) are
  removed from the citekey cell; the row is dropped only when `left` finds no
  key left. Carry's `_tokens(row)` becomes `_tokens(row, known)`, the union of
  backticked tokens and `rejected_cell_citekeys(cell, known)`; `_rows_naming`
  and `Reopened.still_rejected` use it.

- [ ] **Step 1: Write the failing tests:**
  - `drop_rejected(ROWS, "sample_ml_anomaly_2023", known=KNOWN)` leaves `|
    sample_dt_sync_2023 | q one | general |`; dropping `sample_std_interop_2021`
    removes its row; `/`-separated cells keep the other key.
  - Carry reopening `sample_dt_sync_2023` from a bare multi-key row `|
    sample_dt_sync_2023, sample_dt_overview_2024, sample_ml_anomaly_2023 (dup) |
    q | r |` keeps the row naming the other two, and `still_rejected ==
    ["sample_dt_overview_2024", "sample_ml_anomaly_2023"]` (Fable C1).
  - A rename keeps a marked row's `<!-- coverage-card 2026-12-16 -->` marker
    intact (design §5).
  - Carry Undo after a later `review coverage --reject` refuses as
    `undo.py:223-241` does for any later change (whole-file restore), with its
    existing message.
- [ ] **Step 2: Run** those tests. Expected: FAIL.
- [ ] **Step 3: Implement**; renames and carry pass `dossier.known_citekeys()`.
- [ ] **Step 4: Run** `/workspace/.venv-full/bin/python -m pytest
      tests/core/draft/test_dossier_renames.py tests/core/draft/carry -q`.
      Expected: PASS.
- [ ] **Step 5: Commit** `Remove bare rejected keys on rename and carry by the
      same rule (#1506)`.

### Task 3: Place each query at a section

**Files:**

- Create: `chitragupta/core/review/_coverage_place.py`
- Test: `tests/core/review/test_coverage_place.py`

**Interfaces:**

- Consumes: `Outline` from `chitragupta/core/draft/dossier/_outline.py`
  (`sections: dict[str, OutlineSection]`, each with `queries`); the ledger
  tokeniser in `chitragupta/core/draft/_tokens.py`.
- Produces:

```python
Method = Literal["exact", "outline", "heading", "text", "none"]

@dataclass(frozen=True)
class Heading:
    title: str
    line: int

@dataclass(frozen=True)
class Placement:
    heading: Heading | None  # None = Whole draft
    method: Method

def draft_headings(text: str, genre: str | None) -> list[tuple[Heading, str]]: ...
    # each `##` heading with its section text (heading + body to the next `##`), apparatus skipped
def place_queries(text: str, queries: list[str], *, genre: str | None,
                  outline: Outline | None, logged: dict[str, str]) -> dict[str, Placement]: ...
    # logged: query -> the retrieval.md `section` cell (Task 4)
RATIO = 1.2
APPARATUS: dict[str, frozenset[str]]
```

- [ ] **Step 1: Write the failing tests**, one per method in order of
      precedence: a logged section that exists → `exact`; an outline-declared
      query → `outline`; a query equal to a heading after case/whitespace
      folding → `heading`; a query whose words occur only in one section's body
      → `text`; a query scoring zero, or tied within `RATIO` between two
      sections (including two headings with the same title) → `none`; a logged
      section whose heading was deleted falls through to the next method; the
      title line and `References` are never targets; for
      `genre="deep-research"`, the headings in `APPARATUS["deep-research"]` are
      never targets, and a test reads
      `.claude/skills/deep-research/references/report.md` and asserts every `##`
      apparatus heading it names is in that constant (Fable I1). Tests use short
      drafts with sample-project prose.
- [ ] **Step 2: Run** `pytest tests/core/review/test_coverage_place.py -q`.
      Expected: FAIL (module missing).
- [ ] **Step 3: Implement.** BM25 over `##` sections, scoring `###` text inside
      them, k1/b from the ledger's settings. `APPARATUS: dict[str,
      frozenset[str]]` is a module constant: `{"deep-research": {"Summary",
      "Synthesis Briefing", "Contradiction Map", "Peer-Review & Reliability
      Scorecard", "References"}}` plus `References` for every genre; the pin
      test keeps it in step with the skill's template.
- [ ] **Step 4: Run** the tests. Expected: PASS. Then run a scratch script (not
      committed) over the 21 real dossiers in `/workspace/content/dossiers` and
      record placed/whole counts per draft for the PR body. The brainstorm
      prototype gave dt-platforms 68 placed and 28 whole out of 96.
- [ ] **Step 5: Commit** `Place each recorded query at the draft section it fits
      (#1506)`.

### Task 4: `retrieval.md` gains a `section` column

**Files:**

- Modify: `chitragupta/core/draft/dossier/_retrieval.py` (log writer, line
  ~35-75), `chitragupta/core/draft/dossier/_retrieval_queries.py`
  (`_retrieval_rows`: accept 12 cells; add
  `recorded_queries_with_section(dossier) -> dict[str, str]`)
- Modify: the `draft retrieve search` invocation (`--section`),
  `chitragupta/core/policy/rows.py` (allowed args for `"draft retrieve search"`
  gain `section`)
- Modify: the dossier template header comment for `retrieval.md` in
  `chitragupta/core/draft/dossier/_create.py` (document the column)
- Modify: genre skills that log retrieval
  (`.claude/skills/{survey-writer,thesis-chapter-writer,textbook-chapter-writer,tutorial-writer,deep-research,review-digest}/SKILL.md`
  and the shared retrieval pointer file they use) to pass `--section
  "<heading>"` for a section's queries
- Test: `tests/core/draft/test_retrieval.py`,
  `tests/core/draft/test_retrieve.py`, `tests/core/policy/test_rows.py`

**Interfaces:**

- Produces: `recorded_queries_with_section(dossier: Path) -> dict[str, str]`
  (query → last non-empty section cell); `--section` on `draft retrieve search
  --log`.

- [ ] **Step 1: Write the failing tests:** a logged call with `--section
      "Background"` writes a 12-cell row ending `| Background |`; a call without
      `--section` for a query declared under an outline section fills that
      section; old 6-, 7-, 8-, 9- and 11-cell rows still parse, 10 is still
      refused; a `|` in a section is escaped.
- [ ] **Step 2: Run** them. Expected: FAIL.
- [ ] **Step 3: Implement** writer, parser and flag; edit the skills (no issue
      numbers in skill files; name the field in the step that uses it).
- [ ] **Step 4: Run** `pytest tests/core/draft/test_retrieval.py
      tests/core/draft/test_retrieve.py tests/core/policy -q` and the skill
      tests `pytest tests -q -k skill`. Expected: PASS. Then run `skill-bench`
      on Claude Code for the edited skills, 3 runs before and 3 after (the
      skill-bench skill has the procedure and its traps), and record whether
      `--section` appears in the logged rows.
- [ ] **Step 5: Commit** `Log the section each retrieval query was run for
      (#1506)`.

### Task 5: The report keeps queries, ranks and passages; the cards read it

**Files:**

- Modify: `chitragupta/core/review/citation_coverage.py` (`CoverageResult`,
  `compute_coverage`, `CoverageFinding`, `build_coverage` records run seconds)
- Create: `chitragupta/core/review/_coverage_passage.py` (snippet → passage in
  `paper_passages()` order, the `/api/paper` order `_sources_cards.py:96-104`
  uses), `chitragupta/core/review/_coverage_run.py` (copy of `_support_run.py`'s
  shape for `<stem>.coverage.run.json`),
  `chitragupta/core/review/coverage_cards.py`
- Modify: `assets/schemas/review/coverage.schema.json`; create
  `assets/schemas/review/coverage-cards.schema.json` and `.params.json` via
  `python scripts/gen_schemas.py`
- Test: `tests/core/review/test_citation_coverage.py`,
  `tests/core/review/test_coverage_cards.py` (new)

**Interfaces:**

- Consumes: `place_queries`, `draft_headings` (Task 3); `rejected_row_lines(…,
  known)` (Task 1); `recorded_queries`, `recorded_queries_with_section` (Task
  4); `paper_passages.paper_passages`, `paper_passages.passage_digest`.
- Produces:

```python
class CoverageHit(TypedDict):
    query: str
    rank: int

class CoveragePassage(TypedDict):
    page: int
    index: int
    digest: str

# CoverageFinding gains, for status uncited_candidates only:
#   queries: list[CoverageHit]; passage: CoveragePassage | None

class CoverageRow(TypedDict):
    citekey: str
    title: str
    best_rank: int
    queries: list[CoverageHit]
    passage: CoveragePassage | None

class RejectedRow(TypedDict):
    citekey: str
    reason: str          # marker stripped
    query: str
    by_card: bool        # written by --reject (carries the marker)
    date: str | None     # from the marker, e.g. "2026-12-16"; None for hand-written rows

class CoverageCard(TypedDict):
    id: str              # "whole" or f"h{line}"
    heading: str | None  # None = Whole draft
    line: int            # heading line, or 0 for Whole draft (the panel's top, as groups.ts treats line <= 0)
    queries: list[dict]  # {query, method}
    to_judge: list[CoverageRow]   # best rank first, then citekey
    rejected: list[RejectedRow]

class CoverageCardsPayload(review.AidEnvelope):
    report: Literal["missing", "current", "stale"]
    queries_total: int
    last_seconds: float | None
    cards: list[CoverageCard]

def build_coverage_cards(draft: Path, *, envelope: Envelope, notes: list[str]) -> CoverageCardsPayload: ...
INVOCATION = Invocation("review coverage-cards", Positional("draft", kind="path"))
```

- [ ] **Step 1: Write the failing tests** (ledger fixture with sample-project
      keys): `compute_coverage` records, for a paper found by two queries, both
      `{query, rank}`; the passage is chosen at run time by
      `snippet_passage(citekey, snippet) -> CoveragePassage | None`: normalise
      both sides as `retrieval.py:113-116` does (collapse whitespace, drop `[n]`
      markers), drop a leading copy of the paper's title
      (`retrieval.py:181-183`), then pick the passage sharing the most snippet
      tokens; `None` when no passage shares at least half of them or the paper
      has no parsed text (tests: a snippet spanning three passages → the one
      holding most of it; a snippet with `[12]` markers; a title-led snippet; an
      unparsed paper → `None`); a filed report from before this change (no
      `queries`/`passage` on its findings, as `agenda/_refresh.py:51-54` writes
      today) reads as `report="stale"`, never a KeyError (Fable I2);
      `RejectedRow.date` comes from the marker; `build_coverage_cards` with no
      filed report → `report="missing"`, `cards=[]`; with a filed report: rows
      exclude cited keys (read from the current draft text), exclude keys in
      `rejected.md` (bare form too), drop a key no longer in the ledger, sort by
      best rank then citekey, list a paper under every card whose queries found
      it; `report="stale"` when the ledger's sync time is after the report's
      mtime or `retrieval.md` has a query the report lacks; `last_seconds` read
      from `<stem>.coverage.run.json`. Existing finding ids and totals are
      unchanged (assert against a report filed before the change).
- [ ] **Step 2: Run** `pytest tests/core/review/test_citation_coverage.py
      tests/core/review/test_coverage_cards.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement**; regenerate schemas with `python
      scripts/gen_schemas.py`; register the read in
      `chitragupta/core/review/__init__.py` and
      `chitragupta/cli/review/_registry.py` like `sources`, and add policy row
      125 `review coverage-cards`, tier 1 read.
- [ ] **Step 4: Run** the tests and `pytest tests/test_document_schemas.py
      tests/test_gen_schemas.py tests/core/policy -q`. Expected: PASS.
- [ ] **Step 5: Commit** `Keep each coverage candidate's queries and passage,
      and build the cards from the filed report (#1506)`.

### Task 6: Reject, unreject and amend, on `review coverage`

Follows `review agenda --accept/--unaccept`
(`chitragupta/core/review/agenda/__init__.py:118-124,184-205`): the flags live
on the existing command and add fields to its one payload type.

**Files:**

- Create: `chitragupta/core/review/_coverage_reject.py`
- Modify: `chitragupta/core/review/citation_coverage.py` (`INVOCATION`,
  `build_coverage`, `CoveragePayload`), `chitragupta/cli/review/coverage.py`
  (`--query` no longer `required`; add `--section`, `--reject`, `--reason`,
  `--unreject`), `chitragupta/core/draft/dossier/_citekeys.py` (marker becomes a
  pattern), `chitragupta/core/policy/rows.py` (rows 126 `--reject`, 127
  `--unreject`, tier 4, `_HUMAN`, `flags=(…)` like row 123; `DISPLAY["review
  coverage"]` gains only `section reason`: reject and unreject select rows 126
  and 127)
- Test: `tests/core/review/test_coverage_reject.py`,
  `tests/cli/review/test_coverage_cli.py`, `tests/core/policy/test_rows.py`

**Interfaces:**

- Consumes: `build_coverage_cards` (Task 5), `rejected_cell_citekeys`,
  `COVERAGE_MARK` (Task 1).
- Produces:

```python
# dossier/_citekeys.py
COVERAGE_MARK = "<!-- coverage-card -->"          # kept for Task 1's callers: the dateless form
MARK = re.compile(r"<!-- coverage-card(?: (\d{4}-\d{2}-\d{2}))? -->\s*$")  # only at the end of the reason cell; group 1 = date
# rejected_row_lines strips MARK (any date), replacing the plain-string strip

# _coverage_reject.py
DEFAULT_REASON = "rejected from coverage card, no reason given"
def reject(draft: Path, citekey: str, reason: str | None, *, today: date) -> str: ...      # row written
def amend(draft: Path, citekey: str, reason: str) -> str: ...                             # row rewritten
def unreject(draft: Path, citekey: str) -> list[str]: ...                                 # rows removed

# CoveragePayload gains (all NotRequired), as agenda's accepted_now/unaccepted_now:
#   section: CoverageCard          (with --section)
#   rejected_now: list[str]        (with --reject)
#   reasoned_now: list[str]        (with --reject + --reason on a key the card already rejected)
#   unrejected_now: list[str]      (with --unreject)
```

Rules:

- **Queries (Fable C2).** `--query` is optional. With none, `build_coverage`
  uses `recorded_queries(dossier)` as `agenda/_refresh.py:24-37` does, and
  refuses (`NotFound`) when none are recorded. The webapp's "Run coverage" sends
  no queries.
- **No search for the flags.** With `--section`, `--reject` or `--unreject`,
  `build_coverage` reads the filed report and never calls `compute_coverage`;
  with no filed report, or one filed before this change (no `queries` on its
  findings), it refuses and names `review coverage <draft> --write`.
- **Carry Undo after a card reject** refuses as `undo.py:223-241` does for any
  later change; the test lives here, since it needs `reject`. `--section` on a
  stale report adds the note "stale: run review coverage <draft> --write".
- **Writing (Fable C3).** `reject` appends `| <citekey> | <best query> |
  <reason> <!-- coverage-card YYYY-MM-DD --> |`. `|` is escaped as `\|` in the
  query and reason cells; newlines in the reason become spaces; a reason
  containing `<!--` has it replaced by `<!-` so it cannot forge a marker. If the
  file does not end in a newline, one is added first. The row uses the file's
  own line ending (CRLF if the file's first line ends CRLF). A missing file is
  created from `_create.py:_REJECTED_TEMPLATE`. `amend` and `unreject` rewrite
  the whole file through a temp file and `os.replace`, as `_renames._write_all`
  does. No lock: dossier appends are lock-free (`_retrieval.py:52-58`).
- **Amend (Fable I4).** `--reject K --reason R` on a key whose only rejection is
  a marked row rewrites that row's reason (`reasoned_now`), keeping its date;
  this is the toast's "Add reason". On a key rejected by a hand-written row, or
  not a current candidate, or cited, `reject` refuses and names the cause.
- **Unreject** removes only marked rows for the key, and refuses when only
  hand-written rows name it.

- [ ] **Step 1: Write the failing tests** for every rule above, including: no
      trailing newline (the new row is its own line and `rejected_row_lines`
      reads both rows); a CRLF file stays CRLF; `|` in a query and in a reason;
      a reason containing `<!-- coverage-card -->` does not make the row look
      card-written; amend keeps the date; unreject of a hand-only key refuses;
      `--query` omitted with no `retrieval.md` rows refuses; `--section` with no
      filed report refuses; the `--json` payload carries `rejected_now` etc.
      CLI: `--section "<heading>"` prints rank, citekey, query, then "Already
      rejected".
- [ ] **Step 2: Run** them. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `/workspace/.venv-full/bin/python -m pytest
      tests/core/review tests/cli tests/core/policy tests/core/draft -q -n 8`.
      Expected: PASS.
- [ ] **Step 5: Commit** `Reject, amend and unreject a coverage candidate in
      rejected.md (#1506)`.

### Task 7: Webapp routes and parity

**Files:**

- Modify: `chitragupta/webapp/_routes/read_views.py`
  (`ReadView("/api/review/coverage-cards", "review coverage-cards",
  _same("draft"))`), `chitragupta/webapp/_routes/review_reads.py`,
  `chitragupta/webapp/_routes/review_writes.py` and `write_views.py` (reject,
  unreject, and "Run coverage" on the background lane, as `support` is),
  `chitragupta/webapp/_routes/_reads.py`, `_writes.py`
- Modify: `assets/schemas/webapp/read-views.json`, `write-views.json`
  (regenerate)
- Test: `tests/webapp/test_webapp_coverage_cards.py` (new),
  `tests/feature-parity/_parity_cases_read.py` and the write-parity cases

**Interfaces:**

- Produces: `GET /api/review/coverage-cards?draft=…`; `POST` routes for `review
  coverage --reject [--reason]` and `--unreject`, and `review coverage --write`
  on the background lane; the route adds `coverage_running` to the cards payload
  while the lane runs (as `support_running` in #1503).

- [ ] **Step 1: Write the failing tests:** each route returns the CLI's `--json`
      payload, plus `coverage_running` which the route adds (as
      `review_reads.py:107` adds `support_running`); reject and unreject from an
      agent session ask the person every time, exactly as row 123 does
      (`policy/cards.py:54`); a run in progress sets `coverage_running` and a
      second run returns 409 like support; "Run coverage" posts no queries.
- [ ] **Step 2: Run** `pytest tests/webapp -q -k coverage tests/feature-parity
      -q`. Expected: FAIL.
- [ ] **Step 3: Implement**, following #1503's sources routes.
- [ ] **Step 4: Run** the same. Expected: PASS.
- [ ] **Step 5: Commit** `Serve the Coverage cards and their writes in the
      webapp (#1506)`.

### Task 8: One paper overlay with a footer, and the Sources footer

**Files:**

- Create: `frontend/src/paper/PaperOverlay.vue` (generic; from
  `SourceOverlay.vue`)
- Modify: `frontend/src/paper/SourceOverlay.vue` (thin wrapper passing Sources
  values and its footer), `frontend/src/cards/sources/SeeSource.vue`
- Test: `frontend/tests/source-overlay.test.ts`,
  `frontend/tests/paper-overlay.test.ts` (new), `frontend/e2e/sources.test.ts`

**Interfaces:**

- Produces:

```ts
// PaperOverlay.vue props
{ citekey: string;
  passage: { page: number; index: number; digest: string } | null;  // null: whole paper from its start
  description: string;            // the line under the title
  marker: string;                 // e.g. "p. 13 · matched passage"
  note?: string | null; }          // Sources' support note
// emits: close; slots: footer, note-action
```

- [ ] **Step 1: Write the failing tests:** PaperOverlay with a passage opens on
      it, ▲/▼ add one neighbour per click, "Open whole paper" shows all, a
      missing digest shows "The paper was re-parsed; this passage is no longer
      in it.", Esc closes, the Corpus reader state is restored on close (port
      the existing `source-overlay.test.ts` cases to it). SourceOverlay: a weak
      / no support / check card shows footer Accept and Rephrase; Accept calls
      the shared `accept(card)` and closes; Rephrase calls `rephrase(card)` and
      closes; a supported card has an empty footer. e2e: Accept from the
      overlay, then Undo.
- [ ] **Step 2: Run** `cd frontend && npx vitest run
      tests/source-overlay.test.ts tests/paper-overlay.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement**; the overlay stays a lazy import.
- [ ] **Step 4: Run** the vitest files, `npm run build` (initial JS under
      150,000 B), and `npx vitest run -c vitest.e2e.config.ts
      e2e/sources.test.ts`. Expected: PASS.
- [ ] **Step 5: Commit** `Give the paper overlay a footer, and put Accept and
      Rephrase in the Sources one (#1506)`.

### Task 9: The Coverage card type

**Files:**

- Create: `frontend/src/api/coverage.ts`, `frontend/src/cards/coverageType.ts`,
  `frontend/src/cards/coverage/{context.ts,CoverageHeader.vue,CoverageSummary.vue,CoverageQuick.vue,CoverageDetail.vue,SeeCoverage.vue,RejectBox.vue}`
- Modify: `frontend/src/cards/types.ts` (optional `CardType.groups?():
  HeadingGroup[]`), `frontend/src/cards/groups.ts` (heading groups),
  `frontend/src/cards/CardPanel.vue`, `frontend/src/cards/ReadCards.vue`,
  `frontend/src/workspace/DraftDocument.vue`,
  `frontend/src/editor/DraftEditor.vue` (register the type; heading anchors from
  the payload's `line`)
- Test: `frontend/tests/cards-coverage.test.ts`,
  `frontend/tests/coverage-data.ts` (fixture from a real-shaped payload with
  sample-project keys), `frontend/e2e/coverage.test.ts`

**Interfaces:**

- Consumes: the generated `CoverageCardsPayload` types (Task 5), routes (Task
  7), `PaperOverlay` (Task 8).
- Produces: `useCoverageType(source): CardType<CoverageCardRow>` with `name:
  "Coverage"`, `views: ["edit", "read"]`, filters `to-judge` ("To judge",
  default) and `rejected` ("Rejected"); hidden by default in Read view. Row id
  `${card.id}:${citekey}` (unique per heading and key).
- Produces (Fable I6): `interface HeadingGroup { key: string; line: number;
  title: string; done?: string }` and `CardType.groups?(): HeadingGroup[]`. In
  `groups.ts`, rows of a type that declares `groups` are grouped by their
  group's `key`, never merged with other types' proximity groups, and titled by
  the group's `title`; a group with no rows renders its `done` line ("✓
  <heading> · nothing to judge"); `line <= 0` sits at the panel top (Whole
  draft).

- [ ] **Step 1: Write the failing tests:** `groups.ts`: heading groups never
      merge with a Sources group on a nearby line, keep their title, render an
      empty group's `done` line, and put `line 0` first; one group card per
      payload card at its `line`, title `<heading> · <n> to judge`, Whole draft
      at the top; a card with nothing to judge renders "✓ <heading> · nothing to
      judge"; each row shows citekey · rank (· "N queries" when >1) and quick
      actions See source and Reject; row Reject posts the reject route with no
      reason and shows the toast with Undo and Add reason; Undo posts unreject;
      Add reason opens the overlay with the reason box; the overlay's Reject…
      shows the inline box (optional reason, row preview, Cancel / Reject) and
      Reject closes the overlay; Rejected filter lists reasons, Unreject only on
      `by_card` rows, "written while drafting" otherwise; `report="missing"`
      with no recorded queries → disabled chip "Coverage · no recorded queries";
      `stale` → "Run coverage…" with the query count and `last_seconds`,
      confirming first. e2e: row Reject + Undo on the sample project; Read view
      shows the card when the chip is turned on; 600 px puts it in the drawer.
- [ ] **Step 2: Run** `cd frontend && npx vitest run
      tests/cards-coverage.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement**, mirroring `sourcesType.ts` and `cards/sources/`.
- [ ] **Step 4: Run** vitest with coverage (`npx vitest run --coverage`, 100 %),
      `npm run build` (budget), and `npx vitest run -c vitest.e2e.config.ts
      e2e/coverage.test.ts`. Expected: PASS.
- [ ] **Step 5: Commit** `Show the Coverage cards beside each section heading,
      in Edit and Read view (#1506)`.

### Task 10: Docs, version and the PR

**Files:**

- Modify: `docs/REVIEW.md` (coverage: queries, cards, reject), `docs/CLI.md`
  (`review coverage --section/--reject/--unreject`, `review coverage-cards`,
  `draft retrieve search --section`), `docs/web/DRAFT-ITERATION.md` and
  `docs/web/REVIEW.md` (Coverage cards, overlay footer), `docs/PERFORMANCE.md`
  (29.4 s on a 96-query draft; cards read the filed report),
  `docs/APPROVAL-MODEL.md` (rows 125-127), `docs/FEATURES.md`,
  `docs/FEATURE-ROADMAP.md` (#1506 row), `pyproject.toml` (9.24.0)
- Test: `tests/test_docs_pins.py`, `tests/test_features_doc.py`,
  `tests/test_docs_web_twins.py`

- [ ] **Step 1: Update** the docs; examples use sample-project keys only.
- [ ] **Step 2: Run** `bash scripts/check_local.sh` (copy `config.toml.example`
      to `config.toml` in the worktree first). Expected: green, 100 % coverage.
- [ ] **Step 3: Commit** `Document the Coverage cards, and bump to 9.24.0
      (#1506)`.
- [ ] **Step 4: Push** and open one PR (template headings mirrored; body lists
      the placement numbers from Task 3 and the bench result from Task 4). Merge
      on green CI with `scripts/merge_pr.py` per the owner's standing rule; no
      release.
