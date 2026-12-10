# Dossier discover: questions across every draft

Status: **plan.** Written 2026-12-10 for #1450. Not yet built.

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
drafts disagree on, and how a topic's papers were used.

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
4. **A LaTeX draft** (`trust-chapter.tex`, `\citep{a,b}`). Expect both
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
    str` (`paper`, `draft`, `contested`, `find` or `topic`), `rows:
    list[dict]`, `gaps: list[dict]`, `drafts_read: int`.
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
    - `topic=`: Task 6.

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
  - `test_unknown_paper_hints_find`: `paper` with a key in no dossier
    raises `NotFound` whose hint names `dossier discover "<text>"`.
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
    `--contested`, `--topic`, `--limit`, `--json`; help with one example
    each.
  - `chitragupta/cli/draft/_dossier_reads.py`: `BUILDS`, `RENDERS`,
    `LINES`, `ARGS`, `REFUSALS`.
  - `chitragupta/core/policy/rows.py`: `Row(107, "draft dossier
    discover", 1, **_RD)`, and a `DISPLAY` entry `"draft dossier
    discover": "query paper title draft contested topic limit"`.
  - `chitragupta/webapp/_routes/draft_reads.py`: a `ReadRoute` for
    `/api/draft/dossier/discover`.
  - `chitragupta/webapp/_routes/read_views.py`: its `VIEWS` entry.
  - `tests/feature-parity/test_parity_read.py`: add 107 to
    `DRAFTING_ROWS`.
  - `frontend/src/corpus/views.ts`: a `CORPUS_VIEWS` entry `{ id:
    "usage", group: "papers", label: "Usage", path: "/corpus/usage",
    kind: "runs", runs: ["GET /api/draft/dossier/discover"] }`, its one
    home. The question is across drafts, so it belongs on the Corpus
    screen, not in one draft's steps. `frontend/tests/corpus-screen.test.ts`
    lists the new view.
  - `docs/APPROVAL-MODEL.md`: "45 read" becomes "46 read" at lines 44,
    211 and 242.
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
    chitragupta.draft dossier discover --paper x` under the `read`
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

### Task 6: The topic join, `--topic` (about 2 h)

**Files:**

- Modify: `chitragupta/core/draft/dossier/_discover.py`
- Test: `tests/core/draft/test_dossier_discover.py`

**Interfaces:**

- Consumes: `members_of()` and `topics_of()` from
  `chitragupta/core/corpus/discover/_data.py`; the topic-label resolver
  `corpus discover` uses (`chitragupta/core/corpus/discover/_resolve.py`)
  and its refusal when `topic_set.json` is missing. Drafting imports
  corpus; never the reverse.
- Produces:
  - The `topic` view: one row per member citekey with `score`, the
    drafts that kept it, the drafts that rejected it, and `unused`
    when no dossier mentions it.
  - On the `paper` view, a `topics` list per paper from `topics_of()`.
    Topic membership and verdicts stay in separate fields, never
    combined into one score.

- [ ] **Step 1: Write the failing tests:**
  - `test_topic_view_uses_sample_topic_set`: on the sample project, a
    label from `content/topic_set.json` gives one row per member, each
    marked kept, rejected or `unused`.
  - `test_topic_missing_artefact_refuses`: with `topic_set.json`
    removed, the refusal names the enrich stage, as `corpus discover`'s
    does.
  - `test_paper_view_lists_topics`: the `paper` view's row for
    `sample_dt_sync_2023` carries its labels from `topics_of()`.
- [ ] **Step 2: Run** `uv run pytest tests/core/draft/test_dossier_discover.py
  -q -k topic`. Expect: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the same command and `uv run pytest
  tests/test_import_direction_scan.py -q`. Expect: PASS.
- [ ] **Step 5: Commit** `Join topic membership to dossier verdicts`.

### Task 7: Docs, bench task, version, local checks (about 4 h plus the bench run)

**Files:**

- Modify:
  - `docs/DOSSIER.md`: a "Questions across every dossier" section that
    says what each view answers, and why nothing is stored (the
    measurement above).
  - `docs/CLI.md`: the verb's entry and its webapp route row.
  - `docs/FEATURES.md`: a row.
  - `docs/TOPIC-DISCOVERY.md`: one paragraph pointing to `--topic` and
    stating the one-way dependency.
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

- **Coverage:** every view, approval row, webapp route, skill, bench
  task and topic join from the issue and this plan's decisions has a
  task. ChromaDB and MCP are out of scope, as stated at the top.
- **Names:** `build_dossier_discover`, `Collected`, `open_index`,
  `search` and Row 107 are spelled the same in every task.
- **Proportion:** signatures, test names and values only; no function
  bodies.
