# Usage panel: combined filters, answers in the panel, deep links

Status: **built, pending review and merge.** Written 2026-12-11 for
issue #1455, built on branch `1455-usage-panel` (from `main` at
4e8f5a648).

**Written for** whoever builds #1455. **Assumed:**
[plans/1450-dossier-discover.md](1450-dossier-discover.md) and its 25
Rulings, which still hold unless a Ruling below replaces one;
[docs/DOSSIER.md](../docs/DOSSIER.md)'s "Questions across every dossier";
the owner's approved wireframes (six screens, sample-project data), linked
from the issue. **Not covered here:** the reader's Usage tab and the Topics
› Table Drafts column, which keep the shapes they read today.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `draft dossier discover` takes any mix of filters (paper, draft,
topic, verdict, text) with a blank filter meaning all, and the webapp's
Corpus › Papers › Usage view asks it from its own form and shows the
answer in the panel, in four layouts, with links that open the draft,
the dossier and the review at the line, block or row, and a way back to
the same answer.

**Architecture:** the per-call in-memory index from #1450 stays. A new
filter step writes the matching `(draft, citekey)` pairs into a temporary
table, `chosen`, and every existing view joins on it, so one view's SQL
serves a single selector and any combination. The view (the payload's
`view`, which is the webapp's layout) follows from `--group-by` and
`--verdict`, and falls back to the old one-selector mapping when no
grouping is given, so every call 9.10.0 answered answers the same way.
Rows gain the fields a link needs (dossier file and line of each
judgement, citing lines, the paper's title), and the payload gains the
resolved `filters` and a `summary` of counts, so the browser derives
nothing. The webapp's Usage view leaves the generic `RunsView` for its own
component; the targets read `line`, `key` and `usage` from their query.

**Tech stack:** Python standard library (`sqlite3`); argparse; the
`Envelope`/`ReadRoute` plumbing; Vue 3, vue-router, Pinia, shadcn-vue,
vitest, the Chrome e2e harness.

**Spec:** issue #1455 and the wireframes, as settled by the decisions and
Rulings below.

## Decisions already made by the owner

1. `--title`, `--contested` and `--topics` stay as working shortcuts;
   `--verdict` and `--group-by` are added; filters combine; a blank filter
   means all, cut by `--limit` with `total` reported.
2. The issue's single MINOR bump lands on its one PR: 9.12.0, since #1457
   took 9.11.0 while this branch was built.
3. Every row carries what a link needs: draft key, citing line(s), the
   dossier file of the judgement, and its line in that file.
4. The Usage view becomes its own screen component, results in the
   panel; the run still goes to the console.
5. The Draft suggestion bug is fixed as part of this.
6. One branch, one PR; at most two implementer subagents, and the tasks
   run in order.

## Rulings

1. **Additive payload, not one new flat row.** `docs/CLI.md`'s table makes
   a removed row type or renamed property MAJOR, and the owner set MINOR.
   So the six row types stay; each gains properties (PATCH class), and the
   payload gains `filters`, `summary` and `group_by`. `PaperRow` is the
   card row (one per draft and paper), `DraftRow` the table row,
   `ContestedRow` and `TopicsRow`/`TopicRow` as before. `group_by` picks
   the row type: `paper` gives `view: "paper"` (ordered by citekey, then
   draft), `draft` gives `view: "draft"` (ordered by draft, then
   citekey), `topic` gives `"topics"`, or `"topic"` when a topic filter is
   set. `--verdict contested` gives `"contested"` unless grouped by topic.
2. **No grouping given keeps 9.10.0's answer.** With `group_by` None:
   only a draft gives `draft`; only a topic gives `topic`; only a text
   query gives `find`; anything else, the blank call included, gives
   `paper`. The payload's `group_by` echoes the grouping used (`find`
   echoes `paper`). Pinned by Review focus 1.
3. **`--paper` takes a citekey or title words.** Exact match first against
   the ledger's keys and every key a dossier row or draft citation names
   (so a key that left the corpus still resolves); otherwise the words go
   to the existing `_title_key`. When the title search finds nothing and
   the value is one word, the `NotFound` names both ("no citekey and no
   title"). `--title` skips the key step. `--title` with `--paper`,
   `--contested` with a `--verdict` other than `contested`, and `--topics`
   with a `--group-by` other than `topic` are refused as conflicting.
4. **The text query becomes a filter.** Alone, with no grouping, it is
   still the `find` view (Ruling 2). With any other filter or a grouping,
   it keeps the pairs that have at least one hit, through the same quoted
   `search()`, with no row limit inside the filter. Rows carry no hit
   text: the card already shows the claim, relevance or reason a hit
   came from.
5. **Verdicts filter pairs.** `kept`: the pair has a kept judgement;
   `rejected`: a rejected one; `cited`: a citation in the draft;
   `contested`: the paper is kept in some chosen pair and rejected in
   another (1450 Ruling 6, now over the filtered pairs, so `--draft X
   --verdict contested` is contested within X).
6. **Empty answers.** A paper no dossier or draft mentions stays
   `NotFound` (1450 Ruling 25), whatever the other filters. Filters that
   narrow a found paper, or the whole set, to nothing give `rows: []`, a
   zero `summary` and a note; exit 0.
7. **Limits.** `--limit` cuts `paper`, `draft`, `contested` and `find`
   rows as before; `topic` and `topics` return every row. `summary`
   counts the whole answer before the cut: `drafts`, `papers`, `kept`,
   `rejected`, `cited` (pairs) and `citations` (citing paragraphs).
   Pinned by Review focus 5.
8. **Line numbers.** A kept judgement's line is its evidence block's
   heading line (`evidence_block_spans()[key][0] + 1`); a rejected one's
   is its table row's line, from a new `rejected_row_lines`, which
   `rejected_rows` then calls. So the wireframe's "Rejected row" link is
   feasible. A citation's line is the first line of the citing paragraph
   (as #1450 records it), not the line holding the key; the wireframe's
   "line 22" shows that number. In Markdown it equals the paragraph
   block's `data-line`; in a `.tex` draft the Read pane is CodeMirror over
   the source, so it is the document line itself.
9. **Draft deep link.** `#/drafts/<key>?line=<n>&key=<citekey>`:
   `DraftDocument` scrolls its reader to `line` with the reader's existing
   `scrollToLine`, `chip()` marks every chip of `key` with `data-marked`,
   and ▲▼ step through the lines the reader reports for that key
   (Markdown: the `data-line` of each marked chip's block; TeX: the lines
   whose `\cite…{}` names the key, read from the document text, because
   CodeMirror does not render off-screen widgets). The draft opens in
   Read mode.
10. **Dossier deep link.** `#/drafts/<key>/-/dossier/<file>?line=<n>&key=<citekey>`
    scrolls to the element with that exact `data-line` (a heading, or a
    table row, since markdown-it maps `tr`) and adds `data-target`; with
    no `line` (the Retrieval log link) it goes to the first block whose
    text names the key.
11. **Review deep link.** `#/drafts/<key>/-/reviews/<kind>?key=<citekey>`
    hides every rendered list item, table row and paragraph of the report
    that does not name the key, keeps headings, and shows a removable chip
    "Only <citekey> ✕". The match is the exact key at word boundaries.
    Reports that do not name papers per entry (coverage, uncited) show
    "No entry in this report names <citekey>". Usage links only the
    support review, as the wireframe does; a report not yet run shows the
    existing "Not run yet" state. This is a display filter over text the
    report already holds, not a computed answer.
12. **"← Usage results" round-trips through the query.** The Usage view's
    URL holds the question: `paper`, `draft`, `topic`, `verdict`, `q`,
    `group`, `limit`, and `ask=1` when the answer is shown. Every link out
    of an answer adds `usage=<that query string>`. A target with `usage`
    shows **← Usage results**, which goes to `/corpus/usage?<usage>`,
    keeping only those eight keys. **← Discover** drops `ask` and keeps
    the rest, so the form comes back filled; a chip's ✕ drops its key and
    keeps `ask`.
13. **Group by starts unpressed.** The form sends no `group_by` until one
    is pressed, so a Draft-only question gets the draft table (Ruling 2).
    The answer's chips show the grouping the payload echoes.
14. **Suggestions.** Draft: the dossier list's `name` (the bug: the
    generic form offered `entry.draft`, a path `--draft` refuses). Paper:
    the ledger titles store, value the citekey, label the title. Topic:
    the labels of `getDraftUse()`. `CommandForm` keeps paths, which every
    other command's `draft` field takes; Review focus 4's census test
    proves no `RunsView` hosts the discover route any more.
15. **The console stays collapsed.** `logged()` gains `{ open: false }`;
    the entry is added (and marked unread on the narrow tier) without
    opening the console.
16. **Sizes.** Python C1/C2 (25 statements, 250 code lines): the filter
    step goes in a new `_discover_filters.py`, since `_discover.py` (177)
    and `_discover_views.py` (163) cannot absorb it. Frontend ESLint
    `max-lines` 250 and `max-statements` 25: one component per layout.
    Every new screen piece loads with the lazy `CorpusScreen` chunk, so
    the 150 KB initial budget is untouched; `npm run size` confirms.
    Coverage stays 100% lines and branches, per file on the frontend.
17. **The skill.** `dossier-explorer` is at 3,459 of its 3,500-byte cap.
    The filters table replaces the view table; if the rewrite still needs
    more room, raise the cap with its reason in the cap row (caps are
    guidelines), and bench it.

## Global constraints

- Never fabricate a citekey. Test code uses only the sample project's
  keys: `sample_dt_factory_2022`, `sample_dt_overview_2024`,
  `sample_dt_sync_2023`, `sample_ml_anomaly_2023`,
  `sample_std_interop_2021`. Prose and docs write `<citekey>`. A bad
  value in a test is a title phrase that matches nothing, never a
  made-up key. `grep -rnE "sample_zzz|--paper x\b" tests/ frontend/`
  returns nothing at every commit.
- Sample facts the tests rely on: `sample_dt_sync_2023` is kept in all
  four `dt-overview/*` dossiers; `sample_std_interop_2021` is kept
  (evidence block at line 27) and rejected (rejected row at line 5) in
  `dt-overview/survey`; topic labels include `digital twin`, `anomaly
  detection`, `interoperability standards`.
- Read-only. No file written under any flag. No new gate check.
- Comments and docstrings only for critical constraints; none in tests.
- `uv run python -m scripts.gen_schemas` after any payload change;
  `tests/test_schemas_current.py` checks it. Frontend types under
  `frontend/src/api/generated/` are gitignored and regenerated by
  `npm` scripts (1450 Ruling 15).
- In a `.claude/worktrees` checkout, copy `config.toml.example` to
  `config.toml` before the first test run.
- The controller runs ruff, pylint and the frontend lint on each task's
  changed files before review (1450 Ruling 22).
- Commits are PATCH-sized steps on one branch; the MINOR bump to 9.11.0
  and the PR come in Task 7. No release without the owner's say-so.

## Review focus

1. **A 9.10.0 call changes its answer.** Each single-selector call
   (`--paper`, `--title`, `--draft`, `--contested`, `--topic`, `--topics`,
   a text query) keeps its `view` and every key it had. Task 2,
   `test_legacy_calls_keep_their_view_and_keys`.
2. **`--paper` misreads its value.** A key no longer in the ledger but in
   a dossier resolves as that key, not as title words; title words that
   match several papers are refused with candidates. Task 2,
   `test_paper_key_outside_ledger_resolves_as_key`.
3. **A link lands on the wrong line.** The line a row gives is the line
   the reader scrolls to and marks, in `.md` and `.tex`. Task 1
   (`test_citation_line_starts_the_citing_paragraph`), Task 6 (reader
   tests) and the e2e test in Task 6.
4. **The way back loses the answer, or opens anything else.** ←
   Usage results restores the same filters and shows the answer; a
   `usage` value holding other keys or a path cannot send the router
   elsewhere. Task 4 (`usage-ask`), Task 6 (`usage-back`); plus the
   census that no `RunsView` hosts the discover route, Task 4.
5. **A cut list counts as complete.** `summary` counts the whole answer,
   `truncated` is true when rows were cut, and the panel shows "showing N
   of total". Task 2 (`test_summary_counts_before_the_cut`), Task 5.

---

### Task 1: Lines and titles on every row (about 3 h)

**Files:**

- Modify: `chitragupta/core/draft/dossier/_citekeys.py` (add
  `rejected_row_lines`; `rejected_rows` calls it),
  `_discover_rows.py` (`Judgement.line`), `_discover_index.py` (a `line`
  column on `judgements`), `_discover_shapes.py`, `_discover_views.py`
- Test: `tests/core/draft/test_dossier_discover_rows.py`,
  `tests/core/draft/test_dossier_discover.py`

**Interfaces:**

- Consumes: `evidence_block_spans()`, `_ROW_SPLIT`, `_citekeys()` in
  `_citekeys.py`; the ledger rows from `_corpus_rows()`.
- Produces:
  - `rejected_row_lines(dossier: Path) -> list[tuple[int, str, str, str]]`:
    `(line, citekey, query, reason)`, 1-based, file order.
  - `Judgement(..., line: int)` as the last field.
  - Shapes (all additions): `JudgementEntry.file: str` (`evidence.md` or
    `rejected.md`) and `.line: int`; `KeptEntry.file`, `.line`,
    `.citations: list[CitationEntry]`; `RejectedEntry.file`, `.line`;
    `DraftRow.judgements: list[JudgementEntry]`,
    `.citations: list[CitationEntry]`, `.title: str | None`;
    `PaperRow.title: str | None`; `ContestedRow.title: str | None`.
  - `titles() -> dict[str, str]` in `_discover_rows.py`, `{}` with no
    ledger.

- [ ] **Step 1: Write the failing tests:**
  - `test_rejected_row_lines_give_file_lines`: the survey dossier gives
    `[(5, "sample_std_interop_2021", "digital twin synchronisation
    staleness", <reason>)]`, and `rejected_rows` still gives the tuple
    without the line.
  - `test_judgement_lines_point_at_block_and_row`: in `collect()`,
    `sample_std_interop_2021` in `dt-overview/survey` has a kept
    judgement with `line == 27` and a rejected one with `line == 5`.
  - `test_citation_line_starts_the_citing_paragraph`: for every citation
    of `sample_dt_sync_2023` in `dt-overview/survey` and
    `dt-overview/trust-chapter`, line `line - 1` of the draft is blank
    (or `line == 1`) and the paragraph from `line` names the key.
  - `test_paper_row_judgements_carry_file_and_line`:
    `build_dossier_discover(paper="sample_std_interop_2021")` gives the
    survey row with judgements `("evidence.md", 27)` and
    `("rejected.md", 5)`.
  - `test_draft_row_carries_judgements_and_citations`: the `draft` view
    for `dt-overview/survey` gives the `sample_dt_sync_2023` row with at
    least one citation whose `line` is an int above 0, and a kept
    judgement with `file == "evidence.md"`.
  - `test_contested_entries_carry_lines_and_citations`: the contested
    row for `sample_std_interop_2021` has a kept entry with `line == 27`
    and its survey citations, and a rejected entry with `line == 5`.
  - `test_rows_carry_title_from_ledger`: with the ledger built from
    `tests/_ledger_items.py`, the `paper` row's `title` equals that
    item's title; with no ledger, `title is None`.
- [ ] **Step 2: Run** `uv run pytest tests/core/draft/test_dossier_discover_rows.py
  tests/core/draft/test_dossier_discover.py -q`. Expect: FAIL on the new
  names and keys.
- [ ] **Step 3: Implement** the parser, the field, the column, and the
  additions in each view's SELECTs; run `uv run python -m
  scripts.gen_schemas`.
- [ ] **Step 4: Run** the same command, `uv run pytest tests/core/draft
  -q -k "dossier"` and `uv run pytest tests/test_schemas_current.py -q`.
  Expect: PASS; `rejected_reasons`' callers unchanged.
- [ ] **Step 5: Commit** `Give every dossier discover row the lines a link needs`.

### Task 2: Filters that combine (about 5 h)

**Files:**

- Create: `chitragupta/core/draft/dossier/_discover_filters.py`
- Modify: `_discover.py` (builder, `DISCOVER`, payload), `_discover_views.py`
  and `_discover_topics.py` (join on `chosen`; `resolve_label` public;
  contested ordered across-drafts first), `_discover_shapes.py`
  (`Filters`, `Summary`)
- Test: `tests/core/draft/test_dossier_discover.py`,
  `tests/core/draft/test_dossier_discover_filters.py`

**Interfaces:**

- Consumes: Task 1; `_title_key`, `_resolve_draft` (move both into
  `_discover_filters.py`); `search()`; `members_of()`.
- Produces:
  - `VERDICTS = ("kept", "rejected", "cited", "contested")`,
    `GROUPS = ("paper", "draft", "topic")`.
  - `@dataclass(frozen=True) Ask(paper: str | None, draft: str | None,
    topic: str | None, verdict: str | None, query: str | None,
    group_by: str | None)`, the resolved question.
  - `ask_of(collected: Collected, *, query, paper, title, draft, topic,
    verdict, group_by, contested: bool, topics: bool) -> Ask`: applies the
    shortcuts, refuses conflicts and unknown verdicts or groupings with
    `UsageRefused`, resolves paper (Ruling 3), draft and topic label.
  - `choose(con: sqlite3.Connection, ask: Ask) -> None`: fills temporary
    table `chosen(draft, citekey)`.
  - `view_of(ask: Ask, given: dict[str, bool]) -> str` (Rulings 1, 2).
  - `summary(con: sqlite3.Connection) -> Summary`, `Summary` a TypedDict
    of `drafts, papers, kept, rejected, cited, citations: int`.
  - `Filters` TypedDict: `paper, title, draft, topic, verdict, query:
    str | None; group_by: str`.
  - `build_dossier_discover(query=None, *, paper=None, title=None,
    draft=None, contested=False, topic=None, topics=False, verdict=None,
    group_by=None, limit=20)`; `DISCOVER` gains `Option("verdict",
    "--verdict")` and `Option("group_by", "--group-by")`.
  - `DossierDiscoverPayload` gains `group_by: str`, `filters: Filters`,
    `summary: Summary`.

- [ ] **Step 1: Write the failing tests** (replace `test_one_view_only`):
  - `test_legacy_calls_keep_their_view_and_keys`: for each of
    `paper="sample_dt_sync_2023"`, `title=<a sample title word>`,
    `draft="trust"`, `contested=True`, `topic="digital twin"`,
    `topics=True`, `query="staleness"`, the `view` is `paper`, `paper`,
    `draft`, `contested`, `topic`, `topics`, `find`, and each row's keys
    include the 9.10.0 key set for that row type, written out in the
    test.
  - `test_blank_call_answers_every_pair`: no arguments gives `view ==
    "paper"`, `summary["drafts"] == 4`, `total` equal to the number of
    distinct `(draft, citekey)` pairs in `collect()`, and `truncated`
    true at `limit=1`.
  - `test_filters_narrow_together`: `paper="sample_dt_sync_2023",
    draft="survey"` gives one row, draft `dt-overview/survey`.
  - `test_verdict_rejected`: `verdict="rejected"` gives exactly the
    survey's `sample_std_interop_2021` row.
  - `test_verdict_cited_needs_a_citation`: every row of
    `verdict="cited"` has a non-empty `citations`.
  - `test_contested_within_a_draft_filter`: `draft="survey",
    verdict="contested"` lists `sample_std_interop_2021`; `--contested`
    gives the same rows as `verdict="contested"`.
  - `test_contested_across_drafts_first`: with the survey's rejected row
    copied into `trust-chapter/rejected.md` (1450's test setup), the
    across-drafts row comes before any within-one-draft row.
  - `test_group_by_draft_orders_by_draft`: `group_by="draft"` gives
    `view == "draft"` with rows sorted by `(draft, citekey)`.
  - `test_group_by_topic_counts_filtered_pairs`: `group_by="topic",
    draft="survey"` gives `view == "topics"` and, per row, `used +
    rejected + unused == members`; `topic="digital twin",
    group_by="topic"` gives `view == "topic"`.
  - `test_query_narrows_other_filters`: `query="staleness",
    draft="survey"` gives `view == "paper"` and only pairs with a hit,
    including `sample_std_interop_2021`.
  - `test_paper_key_outside_ledger_resolves_as_key`: with a ledger
    lacking `sample_ml_anomaly_2023`, `paper="sample_ml_anomaly_2023"`
    gives rows for that key, `in_ledger is False`.
  - `test_paper_title_words_resolve`: `paper=<words unique to one sample
    title>` gives that paper's rows and `filters["paper"]` is its key;
    words matching several raise `UsageRefused` naming candidates.
  - `test_paper_no_key_no_title`: `paper="nonexistentword"` raises
    `NotFound` naming both a citekey and a title.
  - `test_conflicting_shortcuts_refused`: `title` with `paper`;
    `contested=True, verdict="kept"`; `topics=True, group_by="draft"`;
    `verdict="maybe"`; `group_by="section"`: each raises `UsageRefused`.
  - `test_narrowed_to_nothing_is_empty`: `paper="sample_dt_sync_2023",
    verdict="rejected"` gives `rows == []`, zero `summary`, a note.
  - `test_summary_counts_before_the_cut`: blank call at `limit=1` gives
    `len(rows) == 1` and `summary` equal to the blank call at
    `limit=1000`.
  - `test_filters_echo_resolved_values`: `draft="trust", topic="digital
    twin"` echoes `filters["draft"] == "dt-overview/trust-chapter"` and
    the resolved label.
- [ ] **Step 2: Run** `uv run pytest tests/core/draft -q -k discover`.
  Expect: FAIL.
- [ ] **Step 3: Implement.** One `INSERT INTO chosen SELECT …` with a
  clause per filter given; each view adds `JOIN chosen USING (draft,
  citekey)`. Regenerate the schemas.
- [ ] **Step 4: Run** the same command and `uv run pytest
  tests/test_schemas_current.py tests/test_corpus_never_imports_draft.py
  -q`. Expect: PASS.
- [ ] **Step 5: Commit** `Let dossier discover filters combine, blank meaning all`.

### Task 3: CLI flags, text, route, policy and parity (about 3 h)

**Files:**

- Modify: `chitragupta/cli/draft/_dossier_discover_parser.py` (`--verdict`
  with `choices`, `--group-by` with `choices`, help and two examples),
  `_dossier_reads.py` (`BUILDS` lambda), `_dossier_discover.py` (a first
  line naming the filters, a `summary` line, "showing N of total"),
  `chitragupta/core/policy/rows.py` (`DISPLAY` adds `verdict group_by`),
  `chitragupta/webapp/_routes/draft_reads.py` (`Discover.verdict:
  Literal[...] | None`, `.group_by: Literal[...] | None`),
  `read_views.py` (the two fields), `tests/feature-parity/_parity_cases_read.py`,
  the regenerated schemas, `docs/CLI.md` (the verb's entry; re-render
  any generated table its test names)
- Test: `tests/cli/draft/test_dossier_discover.py`,
  `tests/webapp/test_read_views.py`, `tests/feature-parity`

**Interfaces:**

- Consumes: Task 2's builder.
- Produces: `python -P -m chitragupta.draft dossier discover [query]
  [--paper P] [--title W] [--draft D] [--topic T] [--verdict V]
  [--group-by G] [--contested] [--topics] [--limit N] [--json]`, still
  row 107, allowed under every scope; `GET /api/draft/dossier/discover`
  with the same fields.

- [ ] **Step 1: Write the failing tests:**
  - `test_cli_blank_answers`: no arguments, `--json`, exit 0, `view ==
    "paper"`.
  - `test_cli_verdict_and_draft`: `--draft survey --verdict rejected
    --json` gives the one `sample_std_interop_2021` row.
  - `test_cli_bad_verdict_is_argparse_error`: `--verdict maybe` exits 2.
  - `test_cli_text_heads_with_filters_and_summary`: text output for
    `--paper sample_dt_sync_2023` starts with a line naming the paper
    and ends its rows with "4 drafts · 4 kept · 0 rejected".
  - Parity cases (row 107): `{"verdict": "rejected", "draft": "survey"}`,
    `{"group_by": "draft"}`, `{"paper": SYNC, "group_by": "topic"}`; the
    `{}` case now answers on both sides.
  - `test_policy_allows_discover_filters`: `decide` on `… dossier
    discover --verdict kept --group-by draft` under `read` answers allow.
- [ ] **Step 2: Run** `uv run pytest tests/cli/draft/test_dossier_discover.py -q`.
  Expect: FAIL.
- [ ] **Step 3: Implement** and regenerate the schemas.
- [ ] **Step 4: Run** `uv run pytest tests/cli/draft tests/webapp
  tests/feature-parity tests/core/policy tests/test_schemas_current.py
  tests/test_docs_pins.py -q`. Expect: PASS.
- [ ] **Step 5: Commit** `Add --verdict and --group-by to dossier discover`.

### Task 4: The Usage form (about 4 h)

**Files:**

- Create: `frontend/src/api/usage.ts`, `frontend/src/usage/ask.ts`,
  `frontend/src/usage/UsageView.vue`, `frontend/src/usage/UsageForm.vue`
- Modify: `frontend/src/corpus/views.ts` (`CorpusKind` gains `"usage"`;
  the usage entry's `kind: "usage"`, same `runs`),
  `frontend/src/screens/CorpusScreen.vue` (renders `UsageView`),
  `frontend/src/stores/console.ts` (`logged(verb, run, { open })`)
- Test: `frontend/tests/usage-ask.test.ts`, `usage-form.test.ts`,
  `corpus-screen.test.ts`, `console.test.ts`,
  `workspace-catalogue.test.ts`

**Interfaces:**

- Consumes: the route from Task 3 via the generated types and validator;
  `listDrafts()`, `useLedgerTitlesStore()`, `getDraftUse()`.
- Produces:
  - `type UsageAsk = { paper?: string; draft?: string; topic?: string;
    verdict?: Verdict; q?: string; group?: Group; limit: number }`.
  - `askOf(query: LocationQuery): UsageAsk`, `queryOf(ask: UsageAsk,
    shown: boolean): LocationQueryRaw`, `USAGE_KEYS` (the eight keys of
    Ruling 12), `backTo(usage: string): RouteLocationRaw`.
  - `getAnswer(ask: UsageAsk): Promise<DossierDiscoverPayload>` in
    `api/usage.ts`, logged with `{ open: false }`.
  - `UsageForm` emits `ask: [UsageAsk]`; `UsageView` reads the route,
    shows the form or (Task 5) the results.

- [ ] **Step 1: Write the failing tests:**
  - `usage-ask`: `askOf(queryOf(ask, true))` returns `ask` for a full
    ask; `backTo("paper=sample_dt_sync_2023&ask=1&x=/evil")` gives
    `{ path: "/corpus/usage", query: { paper: "sample_dt_sync_2023",
    ask: "1" } }`; a missing or bad `limit` gives 20.
  - `usage-form`: the Draft datalist offers `dt-overview/survey`, not
    `content/drafts/dt-overview/survey.md`; the Paper datalist offers
    `sample_dt_sync_2023` labelled with its ledger title; the Topic
    datalist offers `digital twin`; submitting a blank form sets `ask=1`
    and no other key; pressing Rejected and Draft sends
    `verdict=rejected&group_by=draft`; the intro line reads "Every field
    narrows the answer; a blank field means all."
  - `corpus-screen`: `/corpus/usage` renders `UsageView`, not `RunsView`.
  - `workspace-catalogue`: no `CorpusView` of kind `runs` lists `GET
    /api/draft/dossier/discover`, and the route still has one home.
  - `console`: `logged(…, …, { open: false })` adds the entry and leaves
    `consoleShown` false.
- [ ] **Step 2: Run** `npm --prefix frontend test -- usage-ask usage-form
  corpus-screen console workspace-catalogue`. Expect: FAIL.
- [ ] **Step 3: Implement.** A 2×2 grid of Paper, Draft, Topic, Text;
  the Verdict segmented control (Any first, pressed); Group by with none
  pressed (Ruling 13); Limit; Discover.
- [ ] **Step 4: Run** the same command plus `npm --prefix frontend run
  lint` and `run typecheck`. Expect: PASS.
- [ ] **Step 5: Commit** `Give Usage its own form with suggestions the command accepts`.

### Task 5: Answers in the panel (about 6 h)

**Files:**

- Create: `frontend/src/usage/UsageResults.vue` (top bar, chips,
  summary, layout switch), `PaperLayout.vue`, `DraftLayout.vue`,
  `ContestedLayout.vue`, `TopicLayout.vue`, `frontend/src/usage/links.ts`
- Modify: `UsageView.vue`
- Test: `frontend/tests/usage-results.test.ts`, `usage-layouts.test.ts`,
  `usage-links.test.ts`, and a `usage-data.ts` fixture built from real
  `dossier discover --json` output on the sample project

**Interfaces:**

- Consumes: Task 4; the payload's `view`, `rows`, `filters`, `summary`,
  `total`, `truncated`, `gaps`.
- Produces:
  - `draftLink(key: string, line: number, citekey: string, usage:
    string): RouteLocationRaw` → `/drafts/<key>?line=&key=&usage=`.
  - `dossierLink(key, file: "evidence.md" | "rejected.md" |
    "retrieval.md", citekey, usage, line?)`.
  - `reviewLink(key, kind: string, citekey, usage)`.
  - All through `draftUrl()`; never a path composed from `row.path`
    (1450 Ruling 23), and no link when `path` is null.

- [ ] **Step 1: Write the failing tests:**
  - `usage-links`: `draftLink("dt-overview/survey", 22,
    "sample_dt_sync_2023", "paper=sample_dt_sync_2023&ask=1")` gives path
    `/drafts/dt-overview/survey` and that query; `dossierLink` with no
    line has no `line` key.
  - `usage-results`: chips read "Paper: sample_dt_sync_2023 ✕" and
    "Draft: all"; ✕ on Paper replaces the route without `paper`, keeping
    `ask`; ← Discover drops `ask` only; the summary line is built from the
    fixture's `summary` numbers in the wireframe's form ("<d> drafts ·
    <k> kept · <r> rejected · <c> citations"); `truncated` shows
    "showing 1 of 12"; a `not_found` refusal shows "Not used in any
    draft"; gaps show "N dossier blocks could not be read".
  - `usage-layouts`, paper: one card per row with a KEPT or REJECTED
    pill, "Why kept:" with the relevance, the claim, one "Cited in"
    button per citation ("§<section> · line <n>") whose link is
    `draftLink`, "Evidence block" to `evidence.md` at the judgement's
    line, "Support review"; the side panel shows title, citekey, "Open
    in reader" to `/paper/<citekey>` and topic chips.
  - draft: header with Open draft, Dossier and Reviews; one table row
    per paper with title and citekey, verdict, section links, and
    "Rejected row" for a rejected judgement with its query and reason
    inline; `in_ledger: false` shows "not parsed in the ledger".
  - contested: Kept and Rejected columns per paper, each entry with its
    draft, claim or reason, its links, and "Retrieval log"; rows in
    payload order.
  - topic: one row per topic with three counts and a bar whose segments
    are `used`, `rejected`, `unused`; expanding one asks
    `topic=<label>&group_by=topic` plus the current filters and lists
    members with score and draft chips marked kept or rejected.
  - A row whose `path` is null shows the draft name with no link.
- [ ] **Step 2: Run** `npm --prefix frontend test -- usage`. Expect: FAIL.
- [ ] **Step 3: Implement.** Layouts render the payload in its order and
  compute no count.
- [ ] **Step 4: Run** the same, lint, typecheck and `npm --prefix
  frontend run build && npm --prefix frontend run size`. Expect: PASS,
  initial JS within budget.
- [ ] **Step 5: Commit** `Show the dossier discover answer in the Usage panel`.

### Task 6: Deep links land, and lead back (about 6 h)

**Files:**

- Create: `frontend/src/usage/UsageBack.vue`,
  `frontend/src/document/focus.ts`
- Modify: `frontend/src/document/render.ts` (`ReadContext.marked?:
  string`; `chip()` adds `data-marked`), `tex.ts` (`citedLines(key)`),
  `MarkdownRead.vue` and `TexRead.vue` (expose `citedLines(key):
  number[]` and `target(line: number | null, key: string): void`),
  `frontend/src/workspace/DraftDocument.vue` (prop `focus`, the ▲▼ bar),
  `StepView.vue`, `frontend/src/screens/DraftWorkspace.vue`,
  `DossierScreen.vue`, `ReviewScreen.vue` (Ruling 11 filter and chip),
  the generated styles for `[data-marked]` and `[data-target]`
- Test: `frontend/tests/document-focus.test.ts`,
  `document-read.test.ts`, `dossier-screen.test.ts`,
  `review-screen.test.ts`, `usage-back.test.ts`; e2e
  `frontend/e2e/usage.test.ts`

**Interfaces:**

- Consumes: Task 5's links; the readers' `scrollToLine`.
- Produces:
  - `type Focus = { line: number | null; key: string }`;
    `focusOf(query: LocationQuery): Focus | null` (null without `key`;
    `line` null unless a positive integer).
  - `DraftDocument` prop `focus?: Focus | null`: forces Read on first
    load, scrolls, marks, and shows "Citation i of n ▲ ▼".
  - `UsageBack` renders ← Usage results when `route.query.usage` is a
    string, linking `backTo()`.

- [ ] **Step 1: Write the failing tests:**
  - `document-focus`: `focusOf({ line: "22", key: "sample_dt_sync_2023"
    })` gives `{ line: 22, key }`; `line: "x"` gives `line: null`; no
    key gives null.
  - `document-read` (Markdown): with `marked: "sample_dt_sync_2023"`
    every chip of that key has `data-marked` and no other chip does;
    `citedLines` returns the blocks' `data-line`s in order;
    `target(line, key)` scrolls to the block whose `data-line` is `line`.
  - `document-read` (TeX): on `trust-chapter.tex`'s text,
    `citedLines("sample_dt_sync_2023")` equals the lines whose
    `\cite…{}` names it, and `target` calls `scrollToLine` with `line`.
  - `DraftDocument`: with a focus, ▼ moves to the next cited line and ▲
    back; the bar reads "Citation 1 of 3"; the mode is Read.
  - `dossier-screen`: `/drafts/dt-overview/survey/-/dossier/rejected.md?line=5&key=sample_std_interop_2021`
    marks the `tr` with `data-line="5"` as `data-target`; with no line,
    `retrieval.md` targets the first block naming the key.
  - `review-screen`: with `?key=sample_dt_sync_2023`, list items not
    naming it are hidden, headings stay, the chip "Only
    sample_dt_sync_2023 ✕" removes `key`; a report with no matching
    entry says "No entry in this report names sample_dt_sync_2023".
  - `usage-back`: shown only with `usage`; its link restores the
    answer's query; draft, dossier and review screens each render it.
  - e2e `usage.test.ts` (Chrome, sample project): ask Paper
    `sample_dt_sync_2023`, click the first "Cited in", see a marked chip
    in the viewport, click ← Usage results, see the same summary line.
- [ ] **Step 2: Run** `npm --prefix frontend test -- document-focus
  document-read dossier-screen review-screen usage-back`. Expect: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the same, lint, typecheck, the full `npm --prefix
  frontend test`, and `npm --prefix frontend run e2e -- usage`. Expect:
  PASS at 100% per-file coverage.
- [ ] **Step 5: Commit** `Open Usage links at the line, block or row,
  with a way back`.

### Task 7: Skill, docs, bench, version, PR (about 4 h plus the bench)

**Files:**

- Modify:
  - `.claude/skills/dossier-explorer/SKILL.md`,
    `.agents/skills/dossier-explorer/SKILL.md`,
    `.opencode/skills/dossier-explorer-opencode/SKILL.md`: the view table
    becomes a filters table (paper, draft, topic, verdict, text,
    group-by; blank means all; shortcuts still work); step 3 names
    `filters`, `summary`, `group_by` beside `gaps`, `truncated`, `path`.
    No issue or PR number. `tests/test_skill_size.py` cap row only if
    Ruling 17 needs it.
  - `bench/skill_bench_tasks.py`: `DOSSIER_EXPLORER_EXPECTED` names flags
    (`--paper`, `--title`, …), and the task gains two questions that need
    combined filters ("Which papers did the survey reject?", "Which
    papers in the topic digital twin did the trust chapter keep?").
  - `docs/DOSSIER.md`: the discover section's filters, groupings, the
    `summary` and the line fields.
  - `docs/web/EXPLORE.md`: the Usage form, the four layouts, the deep
    links and ← Usage results.
  - `docs/CLI.md`: any remaining text; `docs/FEATURES.md` row if its test
    asks.
  - `pyproject.toml`: 9.10.0 → 9.11.0; `uv lock` if the version is
    locked.
- Test: the skill census, `tests/test_features_doc.py`,
  `tests/test_docs_pins.py`, the full suite.

- [ ] **Step 1: Write** the skill, docs and bench changes.
- [ ] **Step 2: Run** `bash scripts/check_local.sh` (markdownlint
  included) and the full Python and frontend suites. Expect: all green,
  coverage 100%.
- [ ] **Step 3: Run** the skill bench on Claude Code, three runs, per
  `.claude/skills/skill-bench/SKILL.md`. Expect at least 10 of 12 right
  per run; below that, revise the table and rerun.
- [ ] **Step 4: Commit** `Document combined dossier discover filters and
  the Usage panel`,
  push, and open the PR for #1455 with a "Schema changes" line listing
  `assets/schemas/draft/dossier/discover.*.json` (PATCH-class additions;
  the release is MINOR for the new options), the bench numbers, and the
  e2e result.

## Self-review

- **Coverage:** every checklist item in the issue has a task: blank and
  combined filters (2), Paper as key or title (2), suggestions (4), four
  layouts with ← Discover and chips (5), deep links and the way back
  (6), docs and skill (7), coverage (every task), no citekey generated
  (Global constraints).
- **Infeasible as drawn:** none outright. The "line" on a Cited in
  button is the citing paragraph's first line (Ruling 8), and the review
  filter can only hide entries the report names the key in (Ruling 11).
- **Names:** `build_dossier_discover`, `ask_of`, `choose`, `view_of`,
  `Summary`, `Filters`, `UsageAsk`, `askOf`, `backTo`, `focusOf`,
  `draftLink` are spelled the same in every task.

## Rulings made during the build

Numbered as the controller issued them during the build.

- Ruling 4: The parser's bare arguments are checked early.
- Ruling 5: The frontend fixtures were repaired in Task 2.
- Ruling 6: `group_by` echoes the grouping asked for.
- Ruling 7: `getAnswer` omits blank fields; the route refuses an empty
  `verdict` or `group_by`.
- Ruling 8: A null `path` keeps the dossier and review links and hides the draft
   links.
- Ruling 9: A text-only ask uses `FindLayout`.
- Ruling 10: `not_found` shows the server's message.
- Ruling 11: The topics layout gets a legend and **Open in Topics**;
  `dossierFile`
    is narrowed.
- Ruling 12: The review chip reads "Paper: <citekey> ✕", with no count.
- Ruling 13: The key boundary treats `[\w:.-]` as key characters.
- Ruling 15: No test covers a key inside a longer key, since any such string
  would be an invented key.
- Ruling 17: The version is 9.12.0, because #1457 took 9.11.0 on `main` first.
