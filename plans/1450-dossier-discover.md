# Dossier discover: questions across every draft

Status: **built, pending review and merge.** Written 2026-12-10 for
issue #1450, built on branch `1450-dossier-discover`, Task 6 before Task 5.
Amended 2026-12-10: the
owner added the two webapp follow-ups (Tasks 7 and 8), and Task 6 gained
the all-topics summary that Task 8 reads.

**Written for** whoever builds #1450. **Assumed:**
[docs/DOSSIER.md](../docs/DOSSIER.md) for the dossier's files,
[docs/TOPIC-DISCOVERY.md](../docs/TOPIC-DISCOVERY.md) for `corpus
discover`, and the issue thread for the comparison with basic-memory.
**Not covered here:** semantic (ChromaDB) search over judgements, and an
MCP front end. Both are later and separate.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** one read-only verb, `draft dossier discover`, that answers
questions across every dossier: where a paper is used, why it was kept
or rejected in each draft, what a draft depends on, which papers the
drafts disagree on, and how a topic's papers were used. The webapp
shows it in three places: Corpus › Papers › Usage, a Usage pane beside
each paper in the reader, and a Drafts column in Topics › Table.

**Architecture:** each call parses every dossier and draft with the
existing parsers, loads the rows into an in-memory SQLite database with
an FTS5 table, answers one view, and discards the database. Nothing is
stored, so nothing goes stale. The verb mirrors `corpus discover`: one
verb, views chosen by flags, `--json` everywhere, lock-free, and a
webapp read route that calls the same builder.

**Tech stack:** Python standard library only (`sqlite3` with FTS5,
`dataclasses`); argparse; the existing `Envelope`/`ReadRoute` plumbing.

**Spec:** issue #1450 and its first comment, as changed by the two
decisions in "Two changes from the issue" below.

## Two changes from the issue

1. **No stored index.** Measured on 2026-12-10 against the owner's own
   `content/dossiers/`: 23 dossiers, 802 evidence blocks and 1,459
   rejected rows, plus their drafts, parse in 0.039 s with the existing
   parsers. A stored index would add a rebuild step, staleness, a lock
   and a gitignore entry to save 40 ms. Build in memory per call;
   revisit only if a project measures over 1 s.
2. **One verb, `dossier discover`, not `context`, `why` and `find`.**
   It lines up with `corpus discover` (next section), so one skill
   teaches one shape for both.
3. **No `--since` or `--depth`.** The comment proposed them to bound
   output size. `--limit` bounds it already, and every view is one hop
   (a paper's drafts, or a draft's papers), so a depth has nothing to
   walk. Add them when a view needs them.

## Rulings made during the build

1. `--topic` (and now `--topics`) arrive whole in Task 6, so every
   earlier commit works on its own.
2. `docs/APPROVAL-MODEL.md`'s "45 read" becomes "46 read" wherever it
   occurs; `main` moved the lines.
3. Tests that need a ledger build it with `tests/_ledger_items.py`,
   from the sample bib's citekeys and titles only.
4. Citations come from the citation gate's own extractor, because the
   section parser misses `\citep{}`.
5. A dossier whose draft is missing reports a gap.
6. Contested means kept somewhere and rejected somewhere, the same draft
   included; `across_drafts` is true when some keeping draft differs
   from some rejecting draft.
7. The skill bench is run by the controller after the code tasks.
8. Plan review, 2026-12-10: approved with changes, all applied here,
   then approved. Two changes fix code already built: a test key
   outside the sample bib (Task 3) and a placeholder key (Task 4).
9. **Limits.** `paper`, `draft`, `contested` and `find` honour
   `--limit` (default 20), and the payload carries `truncated: bool` so
   a cut list never looks complete. `topics` ignores `--limit` and
   returns every label. `topic` returns every member of the one topic.
10. **Draft paths.** Every row that names a draft carries `path`, the
    draft file relative to the project
    (`content/drafts/dt-overview/survey.md`, or `.tex`), so the webapp
    decides whether the webapp links a draft, and a link goes to the
    dossier key (`draftUrl(row.draft)`), since `/drafts/:key` takes the
    key (Ruling 23). `path` is
    `null` when the draft file is missing (Ruling 5); `topics` rows name
    no draft and have no `path`. The webapp then shows the draft name
    without a link.
11. **Topic labels resolve cheaply.** `--topic` uses only the exact and
    fuzzy label matchers of `corpus discover`, never the embedding or
    reranker rungs, so it stays cheap and works without `enrich`. A
    label that matches nothing is refused with the five closest labels.
12. Task 4's census updates beyond its brief (row and route counts, `PATHLESS`,
    the packaging table, the CLI.md re-render, `test_rows.py`) are accepted,
    since the census tests demand them.
13. The policy decide-test uses the policy suite's `layout` fixture, since a
    hand-built layout is denied.
14. A row's `path` is relative to `config.PROJECT_ROOT`, not `CONTENT_DIR`, and
    is `null` outside it.
15. The frontend's generated types are gitignored, so only the schema JSON is
    committed.
16. The nested-path test, with `PROJECT_ROOT` the temporary parent, is accepted
    as proof that `path` is root-relative.
17. Task 6 ran before Task 5, so the skill's view table never names a flag that
    does not exist yet.
18. The AST test, `test_corpus_never_imports_dossier`, forbids
    `chitragupta.core.draft.dossier` imports, not all of `core.draft`, because
    ten corpus modules legitimately import `draft.passages` and
    `draft.retrieval`.
19. In `--topics`, a member cited in any draft counts as kept, and the single-
    topic view marks it `used`, so the Drafts column never calls a cited paper
    unused.
20. The skill's topic row covers both `--topic` and `--topics`, carries no issue
    or PR number, and names the payload fields to read (`gaps`, `truncated`,
    `path`).
21. The skill never calls `retrieve search --log`; it resolves a name with
    `dossier discover --title`, falls back to `corpus ledger --find`, and tells
    the person to run the converge stage when `topic_set.json` is missing.
22. The controller runs ruff, pylint and the frontend lint on each task's
    changed files before review, since reviewers missed lint twice.
23. The webapp links a draft by its dossier key, `draftUrl(row.draft)`, because
    `/drafts/:key` takes the key, and `path` only decides link or no link.
24. The frontend reads rows through a local `UsageRow` type and a cast, because
    the generated schema types `rows` as `unknown[]`.
25. A paper no draft uses shows an empty state in the webapp, from the
    `not_found` refusal, while the CLI keeps `NotFound` and its hint.

## The topic graph and dossier discovery: how they differ

| | Topic discovery (`corpus discover`) | Dossier discovery (`dossier discover`) |
| --- | --- | --- |
| Question | What does the corpus say, and what is near what? | What did our drafts decide about each paper, and why? |
| Layer | Corpus; knows nothing of drafts | Drafting; reads dossiers and drafts |
| Nodes | Topics and papers | Drafts, sections, passages and papers |
| Edges | Computed: shared members (overlap) and cosine (semantic) | Recorded: kept, rejected and cited, written by skills and people |
| Derivation | Expensive (embeddings); the `topic-graph` enrich stage | Cheap (parsing); every call |
| Storage | `content/topic_graph.json`, derive once, read many | None; in memory per call |
| Changes when | The corpus or the enrich settings change | Any draft or dossier edit |

## What to align, and what not to

**Align:**

1. **Reader shape.** One verb, views by flag, `--json`, lock-free, no
   new computation beyond joins. An agent that has learnt one learns
   the other.
2. **The citekey is the join key,** and keys are stable labels on both
   sides: topic labels there, draft paths here. Never an id.
3. **Dependency runs one way.** The drafting layer may read
   `topic_set.json`; the corpus layer never reads a dossier, so `corpus
   discover` stays independent of any draft.
4. **Two kinds of evidence are never merged into one score,** just as
   the topic graph keeps overlap and semantic edges apart. Topic
   membership is what the corpus says; kept or rejected is what a
   writer decided. Their disagreement is the useful signal: a topic's
   central paper rejected in every draft, or a topic no draft has
   touched.
5. **The webapp computes nothing.** The view is a `ReadRoute` over the
   same builder, as the Topics views are.

**Do not align storage.** The topic graph stores a JSON file because it
is expensive to derive. Dossier rows are cheap to derive and change on
every edit, so a stored copy would only add staleness.

## Global constraints

- Never fabricate a citekey. Tests and fixtures use only citekeys
  already present in `docs/examples/sample-project/content/dossiers/`
  (`sample_dt_factory_2022`, `sample_dt_overview_2024`,
  `sample_dt_sync_2023`, `sample_ml_anomaly_2023`,
  `sample_std_interop_2021`). Build a disagreement by copying a real
  row into a second dossier, never by writing a new key.
- Read-only. The verb writes no file, under any flag.
- Every citekey shown carries `in_ledger`; a key that left the corpus
  is shown and marked, never dropped.
- `versions/` snapshot copies are not dossiers (`all_dossiers()`
  already excludes them).
- Standard library only; works without the `enrich` extra and on
  Windows.
- Comments and docstrings only for critical constraints; none in tests.
- One branch and one PR for the issue, `1450-dossier-discover`; the
  single MINOR bump goes on that PR. No release without the owner's
  say-so.
- In a `.claude/worktrees` checkout, copy `config.toml.example` to
  `config.toml` before the first test run.

## Review focus

1. **A hand-edited `evidence.md` block with no `claim:`.** Expect the
   row listed with an empty claim and a gap entry naming file and line;
   no crash. Test in Task 1.
2. **User text with FTS5 syntax** (`twin"s`, `-sync`, `AND`, `*`).
   Expect results or none, never an `OperationalError`. Test in Task 2.
3. **A citekey no longer in the ledger.** Expect `in_ledger: false`.
   Test in Task 1.
4. **A LaTeX draft** (`trust-chapter.tex`, two keys in one `\citep`). Expect both
   keys attributed to the right section. Test in Task 1.
5. **No dossiers at all.** Expect an empty `rows`, exit 0, and a note.
   Test in Task 3.

---

### Task 1: Collect judgements and citations from every dossier (about 3 h)

**Files:**

- Create: `chitragupta/core/draft/dossier/_discover_rows.py`
- Modify: `chitragupta/core/draft/dossier/_citekeys.py` (add
  `rejected_rows`; make `rejected_reasons` call it)
- Test: `tests/core/draft/test_dossier_discover_rows.py`

**Interfaces:**

- Consumes: `all_dossiers()`, `find_draft()`, `known_citekeys()` from
  `chitragupta/core/draft/dossier/__init__.py`; `evidence_blocks()` from
  `_citekeys.py`; `fields()` from `_evidence_check.py`; `sections()` and
  `_citekeys()` from `_sections.py`.
- Produces:
  - `rejected_rows(dossier: Path) -> list[tuple[str, str, str]]`:
    `(citekey, query, reason)` for every row, in file order.
  - `@dataclass(frozen=True) Judgement(draft: str, citekey: str,
    verdict: Literal["kept", "rejected"], relevance: str, claim: str,
    query: str, reason: str, in_ledger: bool | None)`.
  - `@dataclass(frozen=True) Citation(draft: str, citekey: str,
    section: str, line: int, text: str)`; `text` is the paragraph,
    cut to 240 characters.
  - `@dataclass(frozen=True) Gap(draft: str, file: str, line: int,
    why: str)`.
  - `@dataclass(frozen=True) Collected(judgements: list[Judgement],
    citations: list[Citation], gaps: list[Gap], drafts: list[str])`.
  - `collect(dossiers: list[Path] | None = None) -> Collected`; `None`
    means `all_dossiers()`. `draft` is the dossier path relative to
    `config.DOSSIERS_DIR`, POSIX form, e.g. `dt-overview/survey`.

- [ ] **Step 1: Write the failing tests** with a `tmp_path` project made
  by copying the sample project's `content/` and pointing `config` at
  it (follow the fixture style in `tests/core/draft/test_dossier.py`):
  - `test_rejected_rows_keeps_every_row`: the survey dossier gives
    `[("sample_std_interop_2021", "digital twin synchronisation
    staleness", <reason>)]`.
  - `test_collect_kept_and_rejected_for_one_key`: for
    `sample_std_interop_2021` in `dt-overview/survey`, one `kept` and
    one `rejected` judgement.
  - `test_collect_tex_draft_attributes_both_keys`: `trust-chapter`
    citations include every key its `\citep{...}` lines name, each
    with a section title.
  - `test_block_without_claim_is_a_gap`: delete the `claim:` line from
    one block; the judgement has `claim == ""` and one `Gap` names
    `evidence.md` and the block's line.
  - `test_key_outside_ledger_is_marked`: with a ledger lacking one
    sample key, that key's judgements have `in_ledger is False`.
  - `test_snapshot_copy_not_counted`: a copy under
    `versions/1/dossier/` adds no judgement.
- [ ] **Step 2: Run** `uv run pytest
  tests/core/draft/test_dossier_discover_rows.py -q`. Expect: import
  errors.
- [ ] **Step 3: Implement** `rejected_rows`, then the dataclasses and
  `collect`. Citations come from splitting each draft on blank lines
  inside each `sections()` span and running `_citekeys(paragraph,
  known)`.
- [ ] **Step 4: Run** the same command plus `uv run pytest
  tests/core/draft -q -k "dossier"`. Expect: all pass;
  `rejected_reasons`' callers unchanged.
- [ ] **Step 5: Commit** `Collect dossier judgements and citations
  across drafts`.

### Task 2: In-memory index and full-text search (about 2 h)

**Files:**

- Create: `chitragupta/core/draft/dossier/_discover_index.py`
- Test: `tests/core/draft/test_dossier_discover_index.py`

**Interfaces:**

- Consumes: `Collected` from Task 1.
- Produces:
  - `open_index(collected: Collected) -> sqlite3.Connection`: a
    `:memory:` database with tables `judgements`, `citations` and FTS5
    table `texts(kind, draft, citekey, body)` holding claims,
    relevances, reasons, queries and passage text.
  - `search(con: sqlite3.Connection, text: str, limit: int) ->
    list[sqlite3.Row]`: columns `kind, draft, citekey, body, rank`.
  - `FTS5: bool`, false when this SQLite lacks FTS5; `search` then uses
    `LIKE` over the same rows.

- [ ] **Step 1: Write the failing tests:**
  - `test_search_finds_reason_text`: searching `staleness` returns the
    survey's rejected row for `sample_std_interop_2021`.
  - `test_search_tolerates_fts_syntax`: each of `twin"s`, `-sync`,
    `AND`, `*` returns a list without raising.
  - `test_like_fallback_matches`: with `FTS5` patched false, `search`
    returns the same citekeys for `staleness`.
- [ ] **Step 2: Run** `uv run pytest
  tests/core/draft/test_dossier_discover_index.py -q`. Expect: FAIL.
- [ ] **Step 3: Implement.** Quote each user word as an FTS5 string
  (`"word"`, inner `"` doubled) and join with spaces; never pass raw
  text to `MATCH`.
- [ ] **Step 4: Run** the same command. Expect: PASS.
- [ ] **Step 5: Commit** `Index dossier rows in memory for full-text
  search`.

### Task 3: The builder and its views (about 4 h)

**Files:**

- Create: `chitragupta/core/draft/dossier/_discover.py`
- Test: `tests/core/draft/test_dossier_discover.py`

**Interfaces:**

- Consumes: Tasks 1 and 2; the ledger `items` table via
  `ledger.read_connection()` for `--title`.
- Produces:
  - `DossierDiscoverPayload(Envelope, results.Noted)` with keys `view:
    str` (`paper`, `draft`, `contested`, `find`; Task 6 adds `topic`
    and `topics`), `rows: list[dict]`, `gaps: list[dict]`,
    `drafts_read: int`, `truncated: bool` (Ruling 9). Every row names
    its draft by `draft` (dossier key) and `path` (Ruling 10).
  - `build_dossier_discover(query: str | None = None, *, paper: str |
    None = None, title: str | None = None, draft: str | None = None,
    contested: bool = False, topic: str | None = None, limit: int = 20)
    -> DossierDiscoverPayload`. Model it on
    `_evidence_check.build_dossier_check_evidence`.
  - Views:
    - `paper=<citekey>`: one row per draft, holding the paper's
      judgements and its citations.
    - `title=<words>`: resolved to one citekey through ledger titles,
      then the `paper` view.
    - `draft=<partial path>`: each citekey the draft cites or judged,
      with verdicts.
    - `contested=True`: citekeys kept in one draft or section and
      rejected in another, with both reasons.
    - `query=<text>`: the `find` view, over `search()`.
    - `topic=` and `topics=`: added by Task 6, not here (Ruling 1).

- [ ] **Step 1: Write the failing tests:**
  - `test_paper_view_lists_each_draft`: `paper="sample_dt_sync_2023"`
    gives four rows, one per sample dossier, each with `kept`.
  - `test_contested_view_needs_two_verdicts`: in the copied project,
    copy the survey's rejected row into `trust-chapter/rejected.md`;
    `contested=True` lists `sample_std_interop_2021` with drafts
    `dt-overview/survey` and `dt-overview/trust-chapter` and both
    reasons.
  - `test_draft_partial_path`: `draft="trust"` resolves to
    `dt-overview/trust-chapter`; `draft="staleness"` raises
    `UsageRefused` whose message lists both staleness drafts.
  - `test_title_resolves_through_ledger`: one title word unique to a
    sample paper resolves to its citekey; a word matching none raises
    `NotFound` whose hint names `retrieve search`.
  - `test_unknown_paper_hints_find`: in the copied project, delete every
    row for `sample_ml_anomaly_2023` from the evidence and rejected files
    and its citations from the drafts, then ask for that real key; it
    raises `NotFound` whose hint names `dossier discover "<text>"`. Never
    query a key outside the sample bib.
  - `test_limit_marks_truncated`: `limit=1` on `paper` gives
    `truncated is True`; the default gives `False`.
  - `test_rows_carry_draft_path`: the `trust-chapter` row's `path` ends
    in `.tex`, the survey's in `.md`.
  - `test_missing_draft_path_is_null`: with the survey's draft file
    deleted from the copied project, its rows have `path is None`.
  - `test_one_view_only`: `paper` and `contested` together raise
    `UsageRefused`.
  - `test_no_dossiers_is_empty_not_error`: an empty `content/` gives
    `rows == []` and a note.
  - `test_limit_caps_rows`: `limit=1` on `paper` gives one row.
- [ ] **Step 2: Run** `uv run pytest
  tests/core/draft/test_dossier_discover.py -q`. Expect: FAIL.
- [ ] **Step 3: Implement** the builder. Write each view as one SQL
  query over `open_index()`'s connection.
- [ ] **Step 4: Run** the same command. Expect: PASS.
- [ ] **Step 5: Commit** `Answer cross-draft questions from the
  dossiers`.

### Task 4: CLI verb, approval row and webapp read route (about 3 h)

**Files:**

- Create: `chitragupta/cli/draft/_dossier_discover.py`
  (`render_discover`, `discover_lines`)
- Modify:
  - `chitragupta/cli/draft/dossier.py`: `_add_discover_parser`; flags
    `query` (positional, optional), `--paper`, `--title`, `--draft`,
    `--contested`, `--limit`, `--json`; help with one example each.
    No `--topic` here; Task 6 adds it (Ruling 1).
  - `chitragupta/cli/draft/_dossier_reads.py`: `BUILDS`, `RENDERS`,
    `LINES`, `ARGS`, `REFUSALS`.
  - `chitragupta/core/policy/rows.py`: `Row(107, "draft dossier
    discover", 1, **_RD)`, and a `DISPLAY` entry `"draft dossier
    discover": "query paper title draft contested limit"`; Task 6
    adds "topic topics".
  - `chitragupta/webapp/_routes/draft_reads.py`: a `ReadRoute` for
    `/api/draft/dossier/discover`.
  - `chitragupta/webapp/_routes/read_views.py`: its `VIEWS` entry.
  - `tests/feature-parity/test_parity_read.py`: add 107 to
    `DRAFTING_ROWS`, raise its path count, and add row-107 cases to
    `tests/feature-parity/_parity_cases_read.py`.
  - `frontend/src/corpus/views.ts`: a `CORPUS_VIEWS` entry `{ id:
    "usage", group: "papers", label: "Usage", path: "/corpus/usage",
    kind: "runs", runs: ["GET /api/draft/dossier/discover"] }`, its one
    home. The question is across drafts, so it belongs on the Corpus
    screen, not in one draft's steps. `frontend/tests/corpus-screen.test.ts`
    lists the new view.
  - `docs/APPROVAL-MODEL.md`: "45 read" becomes "46 read" at lines 44,
    214 and 273 (Ruling 2).
- Test: `tests/cli/draft/test_dossier_discover.py`

**Interfaces:**

- Consumes: `build_dossier_discover` from Task 3.
- Produces: `python -P -m chitragupta.draft dossier discover ...`,
  allowed without an approval card under every scope.

- [ ] **Step 1: Write the failing tests:**
  - `test_cli_json_paper_view`: running the CLI with `--paper
    sample_dt_sync_2023 --json` prints JSON with `view == "paper"` and
    four rows.
  - `test_cli_text_ends_with_gaps`: text output ends with an `unparsed:`
    line when a gap exists, and has no such line otherwise.
  - `test_policy_allows_discover`: `decide` on `python -P -m
    chitragupta.draft dossier discover --paper sample_dt_sync_2023`
    under the `read`
    scope answers allow.
- [ ] **Step 2: Run** `uv run pytest tests/cli/draft/test_dossier_discover.py
  -q`. Expect: FAIL.
- [ ] **Step 3: Implement** the parser, the renderers and the
  registrations; then run `uv run python scripts/gen_schemas.py`.
- [ ] **Step 4: Run** `uv run pytest tests/cli/draft tests/webapp
  tests/feature-parity tests/core/policy tests/test_schemas_current.py
  -q`, then `npm --prefix frontend test -- workspace-catalogue
  corpus-screen`. Expect: PASS, including the one-home census.
- [ ] **Step 5: Commit** `Add draft dossier discover to the CLI, the
  policy and the webapp`.

### Task 4a: Corrections from the plan review (about 2 h)

Runs after Task 4. It brings the Task 3 code already built up to
Rulings 9 and 10, and removes a test key that is not in the sample bib.

**Files:**

- Modify: `chitragupta/core/draft/dossier/_discover.py`,
  `chitragupta/cli/draft/_dossier_discover.py` (print "showing first N"
  when truncated), the regenerated schemas and frontend types
- Test: `tests/core/draft/test_dossier_discover.py`,
  `tests/cli/draft/test_dossier_discover.py`

- [ ] **Step 1: Write the failing tests** `test_limit_marks_truncated`,
  `test_rows_carry_draft_path` and the new `test_unknown_paper_hints_find`
  (Task 3's list), and remove `sample_zzz_0000` from the test file.
  Confirm by `grep -rnE "sample_zzz|--paper x\b" tests/` returning
  nothing.
- [ ] **Step 2: Run** `uv run pytest tests/core/draft/test_dossier_discover.py
  -q`. Expect: FAIL on the two new fields.
- [ ] **Step 3: Implement** `truncated` and `path`; run `uv run python
  scripts/gen_schemas.py`.
- [ ] **Step 4: Run** `uv run pytest tests/core/draft tests/cli/draft
  tests/feature-parity tests/test_schemas_current.py -q -k "discover or
  parity or schemas"`. Expect: PASS.
- [ ] **Step 5: Commit** `Mark cut lists and name each draft's file in
  dossier discover`.

### Task 5: The `dossier-explorer` skill (about 3 h)

**Files:**

- Create: `.claude/skills/dossier-explorer/SKILL.md`,
  `.agents/skills/dossier-explorer/SKILL.md`,
  `.opencode/skills/dossier-explorer-opencode/SKILL.md` (same steps,
  each harness's wording, as the existing pairs differ)
- Modify: `tests/test_skill_size.py` (a cap row; about 4 KB)
- Test: the existing skill census tests

**Interfaces:**

- Consumes: the verb from Task 4.
- Produces: a skill whose description triggers on "which drafts cite",
  "why was this paper rejected", "where is this paper used", "compare
  how drafts treated", and "what did we decide about", and says to use
  draft-reviser to change a draft.

The body holds, in this order:

1. **Resolve the paper first.** Use `--title "<words>"`, or `retrieve
   search`, to get a citekey; never guess one.
2. **The question-to-view table:**

   | The user asks… | View |
   | --- | --- |
   | Where or how is paper X used? | `--paper` |
   | What does draft D depend on? | `--draft` |
   | Where do the drafts disagree? | `--contested` |
   | How were topic T's papers used? | `--topic` |
   | Anything else | the free-text `find` view |

3. **Always `--json`.** Read `gaps` before answering, and say when the
   answer is incomplete.
4. **Write nothing.** No dossier or draft edit, ever.

- [ ] **Step 1: Run** `uv run pytest tests -q -k "skill"`. Expect: FAIL
  naming the missing cap row or frontmatter.
- [ ] **Step 2: Write** the three files and the cap row.
- [ ] **Step 3: Run** the same command. Expect: PASS.
- [ ] **Step 4: Commit** `Add the dossier-explorer skill`.

### Task 6: The topic join, `--topic` and `--topics` (about 4 h)

**Files:**

- Modify:
  - `chitragupta/core/draft/dossier/_discover.py` (`topic` and `topics`
    parameters; both join the one-view-only refusal and its message)
  - `chitragupta/cli/draft/dossier.py` and `_dossier_reads.py` `ARGS`
    (`--topic`, `--topics`)
  - `chitragupta/core/policy/rows.py` `DISPLAY` (add "topic topics")
  - `chitragupta/webapp/_routes/draft_reads.py` (the query model and its
    kwargs) and `read_views.py` (the field list)
  - the generated schemas and frontend types (`uv run python
    scripts/gen_schemas.py`)
  - `tests/feature-parity/_parity_cases_read.py`: row-107 cases for
    `--topic` and `--topics`
  - `docs/ARCHITECTURE.md`: the drafting layer now reads
    `core.corpus.discover`'s data helpers; also correct the count of
    `_dossier_*.py` modules
- Test: `tests/core/draft/test_dossier_discover.py`, and a new
  `tests/test_corpus_never_imports_draft.py`

**Interfaces:**

- Consumes: `members_of()` and `topics_of()` from
  `chitragupta/core/corpus/discover/_data.py`; only the exact and fuzzy
  label matchers in `chitragupta/core/corpus/discover/_resolve.py`, never
  `resolve()` itself, which can load an embedding model (Ruling 11); and
  `corpus discover`'s refusal when `topic_set.json` is missing.
  Drafting imports corpus; never the reverse.
- Produces:
  - The `topic` view: one row per member citekey with `score`, the
    drafts that kept it, the drafts that rejected it, and `unused`
    when no dossier mentions it.
  - On the `paper` view, a `topics` list per paper from `topics_of()`.
    Topic membership and verdicts stay in separate fields, never
    combined into one score.
  - A `topics=True` view (CLI `--topics`): one row per topic label with
    `members`, `kept` (members kept in at least one draft), `rejected`
    (members rejected somewhere and kept nowhere) and `unused`, as four
    separate counts. This is what Task 8's column reads.
  - The `topic` parameter, the `--topic` and `--topics` flags, and the
    words "topic topics" in the `DISPLAY` entry, all added in this task
    (Ruling 1).

- [ ] **Step 1: Write the failing tests:**
  - `test_topic_view_uses_sample_topic_set`: on the sample project, a
    label from `content/topic_set.json` gives one row per member, each
    marked kept, rejected or `unused`.
  - `test_topic_missing_artefact_refuses`: with `topic_set.json`
    removed, the refusal names the enrich stage, as `corpus discover`'s
    does.
  - `test_paper_view_lists_topics`: the `paper` view's row for
    `sample_dt_sync_2023` carries its labels from `topics_of()`.
  - `test_topics_summary_counts`: on the sample project, every label in
    `topic_set.json` has one row, and for each row `kept + rejected +
    unused == members`.
  - `test_topic_unknown_label_refuses_with_closest`: a label matching
    nothing is refused, naming up to five labels from `topic_set.json`.
  - `test_topics_ignores_limit`: `topics=True, limit=1` still returns
    every label.
  - `test_one_view_only` gains `topic` and `topics`.
  - `test_corpus_never_imports_dossier` (new file): no module under
    `chitragupta/core/corpus/` imports `chitragupta.core.draft.dossier`,
    checked by parsing each file's imports with `ast`.
- [ ] **Step 2: Run** `uv run pytest tests/core/draft/test_dossier_discover.py
  -q -k topic`. Expect: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the same command, `uv run pytest
  tests/test_corpus_never_imports_draft.py tests/feature-parity
  tests/test_schemas_current.py -q`, and `uv run python
  scripts/gen_schemas.py` before it. Expect: PASS.
- [ ] **Step 5: Commit** `Join topic membership to dossier verdicts`.

### Task 7: A Usage pane beside each paper in the reader (about 4 h)

**Files:**

- Create: `frontend/src/paper/PaperUsage.vue`
- Modify: `frontend/src/screens/ReaderScreen.vue`. The second half of
  its `SplitPane` gets a two-tab strip, `Outline | Usage`, owned by the
  reader; `SplitPane.vue` and `split.ts` stay two-pane and unchanged.
  `Usage` renders `PaperUsage` for the open citekey.
- Test: `frontend/tests/paper-usage.test.ts`

**Interfaces:**

- Consumes: `GET /api/draft/dossier/discover` with `paper=<citekey>`
  (Task 4), through the generated client and types under
  `frontend/src/api/generated/`. The route's one home stays Corpus ›
  Papers › Usage. The census in `workspace-catalogue.test.ts` counts
  only the declared registries, never a component's fetch, so this pane
  leaves it unchanged.
- Produces: a pane listing, per row, the draft, the verdict, the claim
  or reason, and the sections citing the paper; each draft links to
  `draftUrl(row.draft)`, the dossier key, linked only when the row's
  `path` is not null (Ruling 23). When the payload's
  `truncated` is true, a line says "Showing the first N; see all in
  Usage". Below the list, a link to `/corpus/usage`. The pane asks with
  `limit=100`.

The pane computes nothing. It displays the payload's rows in the order
given. It fetches only when the pane is shown, and again when the
citekey changes while the Usage tab is chosen.

- [ ] **Step 1: Write the failing tests:**
  - `renders one row per draft from the payload`: a mocked payload with
    two rows for `sample_std_interop_2021` (kept and rejected in
    `dt-overview/survey`) renders two rows, each with its verdict word.
  - `says when no draft uses the paper`: `rows: []` renders "Not used in
    any draft".
  - `shows the gap count when the answer is incomplete`: a payload with
    two gaps renders "2 dossier blocks could not be read".
  - `refetches when the citekey changes`: changing the route's citekey
    issues a second request with the new `paper`.
  - `fetches nothing until the Usage tab is chosen`.
  - `links each draft by its path`: a `.tex` row links to its `.tex`
    path; a row with `path: null` shows the draft name with no link.
  - `says when the list is cut`: `truncated: true` renders the "Showing
    the first" line.
- [ ] **Step 2: Run** `npm --prefix frontend test -- paper-usage`.
  Expect: FAIL.
- [ ] **Step 3: Implement** `PaperUsage.vue` and the `Outline | Usage`
  tab strip. Use the
  existing table and empty-state components the reader already uses.
- [ ] **Step 4: Run** `npm --prefix frontend test -- paper-usage reader
  paper-reader`, plus the frontend lint and typecheck scripts. Expect:
  PASS.
- [ ] **Step 5: Commit** `Show where a paper is used beside it in the
  reader`.

### Task 8: A Drafts column in Topics › Table (about 3 h)

**Files:**

- Modify: `frontend/src/stores/topics.ts` (`Column` gains `"drafts"`;
  the store fetches the summary once, as it fetches the graph, and keeps
  it apart from the graph's numbers), `frontend/src/topics/rows.ts` (the
  `KEYS` record and the label lookup), `frontend/src/topics/TopicsTable.vue`
  (the column)
- Test: `frontend/tests/topics-rows.test.ts`,
  `frontend/tests/topics-store.test.ts` and
  `frontend/tests/topics-screen.test.ts`, extended

**Interfaces:**

- Consumes: Task 6's `topics=True` view: one row per label with
  `members`, `kept`, `rejected` and `unused`.
- Produces: a sortable `Drafts` column showing `kept · rejected ·
  unused` as three numbers, joined to each topic row by its label, the
  same keyed lookup `rows.ts` already does for the Groups cut. A topic
  missing from the summary shows an em dash and sorts last in either
  direction. The column never
  merges with the overlap or semantic numbers, and the browser derives
  no count.

- [ ] **Step 1: Write the failing tests:**
  - `shows kept, rejected and unused per topic`: with a mocked summary,
    the row for a sample label shows its three numbers.
  - `shows a dash when the summary lacks a topic`.
  - `shows the table without the column when the summary request
    fails`: a refused summary leaves the rest of the table as it was.
  - `sorts by kept`: clicking the header orders rows by `kept`, dashes
    last.
  - `ignores the edge family`: switching Edges between overlap and
    semantic leaves every Drafts cell unchanged.
- [ ] **Step 2: Run** `npm --prefix frontend test -- topics`. Expect:
  FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the same command and the frontend lint and
  typecheck scripts. Expect: PASS.
- [ ] **Step 5: Commit** `Show how the drafts used each topic's
  papers`.

### Task 9: Docs, bench task, version, local checks (about 4 h plus the bench run)

**Files:**

- Modify:
  - `docs/DOSSIER.md`: a "Questions across every dossier" section that
    says what each view answers, and why nothing is stored (the
    measurement above).
  - `docs/CLI.md`: the verb's entry and its webapp route row.
  - `docs/FEATURES.md`: a row.
  - `docs/TOPIC-DISCOVERY.md`: one paragraph pointing to `--topic` and
    `--topics`, and stating the one-way dependency.
  - `docs/web/EXPLORE.md`: the Usage view, the reader's Usage pane and
    the Topics › Table Drafts column.
  - `docs/DOSSIER.md`'s timing note: measure one `--topics` call and one
    `--paper` call through the webapp on the owner's project, and record
    both next to the 1 s revisit threshold.
  - `bench/skill_bench_tasks.py`: a `TIER2_TASKS["dossier-explorer"]`
    task. Seed it by copying the sample project and making the
    disagreement as in Task 3, then ask 10 questions; the expected
    commands are the views in the skill's table.
  - `pyproject.toml`: the MINOR version bump.
- Test: `tests/test_features_doc.py`, `tests/test_docs_pins.py`, and the
  full suite.

- [ ] **Step 1: Write** the docs and the bench task.
- [ ] **Step 2: Run** the local checks `DEVELOPER-AGENTS.md` lists under
  "Before claiming a task complete", markdownlint included. Expect: all
  green.
- [ ] **Step 3: Run** the skill bench on Claude Code, three runs (per
  `.claude/skills/skill-bench/SKILL.md`). Record which view each run
  chose for each question, and the matches. Expect at least 8 of 10
  right per run; below that, revise the skill's table and rerun.
- [ ] **Step 4: Commit** `Document dossier discover and bench its
  skill`, then open the PR for #1450 with the bench numbers in its test
  plan.

## Self-review

- **Coverage:** every view, approval row, webapp route and place, skill,
  bench task and topic join from the issue, this plan's decisions and
  the owner's follow-ups has a task. ChromaDB and MCP are out of scope,
  as stated at the top.
- **Names:** `build_dossier_discover`, `Collected`, `open_index`,
  `search` and Row 107 are spelled the same in every task.
- **Proportion:** signatures, test names and values only; no function
  bodies.
