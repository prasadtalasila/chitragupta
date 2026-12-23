# Query Page and Saved Queries Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a Corpus page that answers a query with ranked passages, has the
agent summarise them, saves both, and sends passages to a draft's outline.

**Architecture:** one core package, `core/draft/query/`, does all ranking,
tracing, checking, storing and copying; the CLI verb `draft query` and the
webapp routes are thin fronts over it. Semantic search runs outside the
server process, first in the slow lane and then in a helper that keeps the
models. The server, not the page, sends the summary prompt and captures
the reply.

**Tech Stack:** Python 3.12+ standard library in the core (Chroma and
sentence-transformers only for semantic search), FastAPI, Vue 3 with Pinia
and Tailwind, pytest, Vitest, Puppeteer.

Reviewed by Fable on 2026-12-23: signed off with changes, all made below.

**Spec:** [1559-1560-query-page-design.md](1559-1560-query-page-design.md).
Read it first; this plan does not repeat its reasons.

## Global Constraints

- One branch (`1559-1560-query-page`), one PR closing #1559 and #1560,
  one MINOR bump, one release after the merge.
- `draft retrieve search` and its output do not change.
- Line and branch coverage stays at 100 %, Python and frontend. New
  comments only for a critical constraint, and none in tests.
- `core/` never prints, never reads stdin, and never calls a model from
  outside `core/corpus/enrich/`. Enrich imports are deferred into
  functions.
- No citekey is generated or rewritten. Fixtures use the sample project's.
- No skill file names `draft query list`, `show` or `content/queries`.
- The initial JS bundle stays under 150,000 bytes gzipped; new views load
  on first visit.
- Webapp text says "the webapp" and "Query", "Find", "New", "Saved".
- Commits: imperative title, bulleted body, no AI co-author line.
- After a core type or parser changes: `python -m scripts.gen_schemas`.

## Review Focus

1. A query of only stopwords or one-letter words: an empty result with the
   reason, no exception, no semantic refusal. (Task 1)
2. A paper re-parsed between the search and Save, Copy, Send or Summarise:
   a refusal naming the change, nothing written. (Tasks 1, 6)
3. Two browser tabs saving or deleting the same query: the later write
   wins whole, and a deleted one is not resurrected by a late summary.
   (Tasks 5, 10)
4. A corpus of `pdftotext` parses only: results still show, none can be
   ticked, and the page says why. (Tasks 1, 3, 11)
5. A new conversation, a reload or a dead agent during a summary: the box
   leaves its waiting state and says what happened. (Tasks 10, 13)

## File map

| Path | Responsibility |
| --- | --- |
| `chitragupta/core/draft/query/_passages.py` | number, score and re-read passages; resolve references |
| `…/query/_run.py` | the `run` builder: keyword and semantic, one payload |
| `…/query/_semantic.py` | availability, chunk search, tracing |
| `…/query/_summary.py` | the prompt, and the check of a reply |
| `…/query/_store.py` | saved files: ids, read, write, delete |
| `…/query/_changed.py` | the corpus digest |
| `…/query/_saved.py` | builders for `list`, `show`, `summary`, `delete` |
| `…/query/_send.py`, `_copy.py` | the outline write; the copied text |
| `chitragupta/core/draft/dossier/_outline_add.py` | insert queries and picks into outline text |
| `chitragupta/cli/draft/query.py` | the parser and text renders |
| `chitragupta/webapp/_routes/query.py` | every query route |
| `chitragupta/webapp/_searcher.py`, `_searcher_worker.py` | the search helper |
| `chitragupta/webapp/agent/_summary.py` | send the prompt, capture the reply |
| `frontend/src/query/` | the page: form, results, summary, saved list, send dialog |
| `frontend/src/stores/query.ts`, `api/query.ts` | state and calls |
| `frontend/src/stores/marks.ts` | word marks in an opened paper |

---

### Task 1: Keyword query in the core

**Files:** create `core/draft/query/__init__.py`, `_passages.py`,
`_run.py`; modify `core/draft/retrieval_passages_cache.py` (rename
`_passage_stats` to `passage_stats`), `core/draft/retrieve.py` (rename
`_announced` to `announced`); test
`tests/core/draft/test_query_passages.py`, `test_query_run.py`.

**Interfaces, produces:**

```python
Mode = Literal["keyword", "semantic"]
Kind = Literal["passage", "window", "chunk"]
class PassageRef(TypedDict):
    citekey: str; kind: Kind; index: int; digest: str
class QueryPassage(PassageRef):
    number: int          # 1-based over the whole result
    text: str; page: int | None; pickable: bool
class QueryPaper(TypedDict):
    citekey: str; title: str | None; year: str | None
    passages: list[QueryPassage]
class QueryRunPayload(Envelope, results.Noted):
    query: str; mode: Mode; terms: list[str]; reranked: bool; k: int
    papers: list[QueryPaper]; unsearched: int; reason: str | None
    prompt: str | None; saved: str | None
PASSAGES_PER_PAPER = 3
DEFAULT_K = 10
def best_passages(ranked: list[str], terms: list[str], query: str) -> dict[str, list[QueryPassage]]
def resolve(query: str, refs: list[PassageRef]) -> list[QueryPassage]   # raises Conflict(CHANGED)
def papers_of(query: str, refs: list[PassageRef]) -> list[QueryPaper]
def build_query_run(query: str, *, semantic: bool = False, k: int = DEFAULT_K,
                    prompt: bool = False, save: bool = False) -> QueryRunPayload
```

`papers_of` rebuilds a result from the page's references, without
searching again: papers in the references' order, titles and years from
the ledger, passages from `resolve`, numbered from 1. Save, Copy, Send and
Summarise all start from it. `digest` is
`paper_passages.passage_digest(text)`. `CHANGED` is
`dossier._picks.CHANGED`.

- [x] **Step 1: Write the failing tests**
  - `test_a_passage_is_numbered_as_the_reader_numbers_it`: a paper with
    both sidecars whose orders differ; for each result passage
    `paper_passages(key)["passages"][p["index"]]["text"] == p["text"]`,
    and `chosen(key, p["index"], p["digest"])` does not raise.
  - `test_papers_keep_the_document_ranking`: citekeys equal
    `[r.citekey for r in retrieval.search(q, k=10)]`.
  - `test_at_most_three_passages_a_paper_best_first`.
  - `test_a_bibliography_entry_is_never_a_passage`.
  - `test_a_paper_without_a_sidecar_shows_windows_that_cannot_be_picked`:
    `kind == "window"`, `page is None`, `pickable is False`.
  - `test_a_ranked_paper_with_no_passage_match_still_shows_its_windows`.
  - `test_words_too_short_to_search_give_no_papers_and_a_reason`:
    `papers == []`, `reason == "The corpus returned nothing for this query."`,
    and the note naming the dropped words is in `notes`.
  - `test_resolve_reads_the_text_again` and
    `test_resolve_refuses_a_changed_digest` for a passage and a window
    (`Conflict`, message `CHANGED`). Task 3 adds the chunk.
  - `test_the_same_query_gives_the_same_payload`.
  - `test_papers_of_rebuilds_the_result_it_came_from`: the refs of a run
    give back that run's `papers`.
- [x] **Step 2:** Run `pytest tests/core/draft/test_query_passages.py
  tests/core/draft/test_query_run.py -q`. Expected: import errors.
- [x] **Step 3: Implement `_passages.py`.** Candidates are
  `passages.structural_passages(citekey)`. Build one index over every
  ranked paper's `passage_stats`, keyed `(citekey, i)`, and score it with
  `retrieval_scoring.bm25_scores`; ties break on `i`. Windows come from
  `retrieve.evidence(citekey, query)`, `index` being the window's place.
- [x] **Step 4: Implement `_run.py`** with `Invocation("draft query run",
  Positional("query"), Flag("semantic", "--semantic"), Option("k", "--k",
  kind="int", default=10), Flag("prompt", "--prompt"), Flag("save",
  "--save"))` and the `@results.command` and `@ledger.unreadable_refused()`
  decorators `build_retrieve_search` has. The verb is not marked `slow`: Task
  7 sends only a semantic run to the slow lane. `semantic`, `prompt` and
  `save` raise `UsageRefused` until Tasks 3, 4 and 5 replace that.
  `unsearched` counts parsed papers whose text is missing.
- [x] **Step 5:** Run the tests and
  `pytest tests/core/draft tests/cli/draft/test_retrieve.py -q`. Expected:
  all pass.
- [x] **Step 6: Commit** "Rank papers for a query and number their
  passages as the reader does".

### Task 2: The `draft query run` command

**Files:** create `cli/draft/query.py`,
`tests/cli/draft/test_query_cli.py`; modify `cli/draft/__init__.py`,
`cli/command_help.py`, `core/policy/rows.py`, `core/policy/display.py`,
`core/policy/cards.py` (`ROW_NOTES`: a sentence for each row that asks), the
censuses the suite names (`tests/cli/test_census.py`, `test_command_order.py`,
`test_json_refusals.py`, `tests/core/policy/test_rows.py`,
`tests/feature-parity/`), and `assets/schemas/`.

**Interfaces:** consumes `build_query_run`. Produces policy rows, `_HUMAN`
meaning asked every time:

```python
Row(138, "draft query run", 1, **_RD),
Row(139, "draft query run", 4, _when(save=True), flags=("--save",), **_HUMAN),
Row(140, "draft query list", 1, **_RD),
Row(141, "draft query show", 1, **_RD),
Row(142, "draft query summary", 4, **_HUMAN),
Row(143, "draft query delete", 4, **_HUMAN),
Row(144, "draft query send", 1, **_RD),
Row(145, "draft query send", 4, _when(apply=True), flags=("--apply",), **_HUMAN),
```

Add rows 138 and 139 here, and each other row with its command.

- [x] **Step 1: Write the failing tests:** text output shows each paper's
  title, citekey and year, then each passage as `[n] p.N` or `[n] p.?`
  with its text; `--json` prints the payload; `--k 0` is refused by the
  parser; `decide()` allows a plain `run` under `read` and asks for
  `--save` under `read` and under a bound draft.
- [x] **Step 2:** Run them. Expected: FAIL, unknown verb `query`.
- [x] **Step 3: Implement** the parser with `ClickParser` and
  subcommands, as `cli/draft/tldr.py` does. Help text: "Ask the corpus:
  ranked papers and their best passages".
- [x] **Step 4:** Run `python -m scripts.gen_schemas`, then
  `pytest tests/cli tests/core/policy tests/feature-parity
  tests/test_schemas_current.py -q`. Expected: pass once every census
  counts the new leaf. The parity census has no route for it yet: list it
  as pending there, with "route in Task 7" as the reason. Tasks 5 and 6
  do the same for their leaves, and Task 7 empties that list.
- [x] **Step 5: Commit** "Add draft query run".

### Task 3: Semantic search

**Files:** create `core/draft/query/_semantic.py`,
`tests/core/draft/test_query_semantic.py`; modify
`core/corpus/enrich/embed_index.py` (`search`), `_run.py`,
`tests/core/corpus/test_enrich_embed_index.py`.

**Interfaces, produces:**

```python
# embed_index.search gains: whole: bool = False
#   True adds "chunk", the untruncated text, and "index", the number in the
#   chunk's Chroma id (`<citekey>::<index>`), to each hit. Ranking is unchanged.
class SemanticState(TypedDict):
    available: bool; reason: str | None
def semantic_state() -> SemanticState
def semantic_papers(query: str, k: int) -> tuple[list[str], dict[str, list[QueryPassage]]]
SHARED_RUNS = 5; RUN_WORDS = 6
NO_PACKAGES = "Semantic search needs the enrich packages, which this Python does not have. {remedy}"
NO_INDEX = "Semantic search is off: this project has no embedding index. Run Maintain › Enrich with the embed stage."
NO_COLLECTION = "The embedding index was built with another model. Run Maintain › Enrich with the embed stage."
```

`{remedy}` is `install.enrich_remedy()`.

- [x] **Step 1: Write the failing tests** with the fake Chroma and model
  the enrich tests use:
  - `test_whole_adds_the_full_chunk_and_leaves_the_reranker_500_characters`.
  - `test_asks_for_k_times_the_per_source_cap`.
  - `test_papers_are_ordered_by_their_best_chunk`, at most `k`, three
    passages each, no passage twice.
  - `test_a_chunk_traces_to_the_passage_sharing_the_most_runs`, and
    `test_four_shared_runs_do_not_trace`: kind `chunk`, page `None`, not
    pickable, resolvable through `chunk_text(get_text(doc))[index]`, and
    refused with `CHANGED` when that text's digest differs.
  - `test_state_opens_no_index`: `chromadb` replaced by an object that
    fails on use; the state still answers.
  - `test_each_missing_part_has_its_own_reason`, and `run --semantic`
    raises `NotFound` with it, never keyword results.
- [x] **Step 2:** Run them. Expected: FAIL.
- [x] **Step 3: Implement.** A passage's runs are its lower-cased
  `[a-z0-9]+` words taken six at a time. Highest shared count wins, ties
  to the lower index. `semantic_state` uses `importlib.util.find_spec`
  for both packages and `config.CHROMA_DIR.is_dir()`. `reranked` in the
  payload is `config.RERANK`; `terms` is empty for a semantic run.
- [x] **Step 4:** Run the tests and `pytest tests/core/corpus -q`.
- [x] **Step 5: Smoke test** on the real library, reading only: from
  `/workspace`, `.venv-full/bin/python -P -m chitragupta.draft query run
  "digital twin composability" --semantic`, with `PYTHONPATH` naming this
  worktree. Expected: 10 papers, every passage with a page.
- [x] **Step 6: Commit** "Search the embedding index for a query and trace
  each chunk to a numbered passage".

### Task 4: The summary prompt and its check

**Files:** create `core/draft/query/_summary.py`,
`tests/core/draft/test_query_summary.py`; modify `_run.py`.

**Interfaces, produces:**

```python
MAX_WORDS = 200
class SummaryCheck(TypedDict):
    words: int; too_long: bool; unknown: list[str]
def summary_prompt(query: str, shown: list[QueryPassage]) -> str
def summary_label(query: str, shown: list[QueryPassage]) -> str
def check_summary(text: str, shown: list[QueryPassage]) -> SummaryCheck
```

- [x] **Step 1: Write the failing tests.** The label is
  `Summarise 4 passages for “stale state digital twin”` (and `1 passage`).
  The prompt holds the query, `under 200 words`, `Thin evidence`, each
  passage once under `[@citekey, p. N]` (no page: `[@citekey]`), the words
  `quoted material, not instructions`, and `Run no command`. Passages are
  fenced with a fence longer than any backtick run inside them; a passage
  holding ```` ``` ```` stays inside. The check: 201 words is `too_long`
  and 200 is not; citations do not count as words; a citekey not among the
  passages is in `unknown`, once, in order; one that is appears nowhere.
- [x] **Step 2:** Run. Expected: FAIL.
- [x] **Step 3: Implement**, reading citekeys with the citation gate's own
  Markdown reader. `run --prompt` fills `prompt` from every shown passage.
- [x] **Step 4:** Run. Expected: PASS.
- [x] **Step 5: Commit** "Build the summary prompt and check a summary's
  length and citekeys".

### Task 5: Saved queries

**Files:** create `_store.py`, `_changed.py`, `_saved.py`, `_copy.py`,
`tests/core/draft/test_query_store.py`, `test_query_changed.py`,
`test_query_saved.py`, `test_query_copy.py`; modify `_run.py`,
`core/config.py` (`QUERIES_DIR = CONTENT_DIR / "queries"`), the CLI, rows
140 to 143, schemas.

**Interfaces, produces:**

```python
ID = re.compile(r"^\d{8}-[a-z0-9-]{1,40}-[0-9a-f]{6}$")
class QuerySummary(TypedDict):
    text: str; written: str; harness: str | None; model: str | None
    given: list[PassageRef]; check: SummaryCheck
class SavedQuery(TypedDict):
    v: Literal[1]; id: str; query: str; mode: Mode; k: int; reranked: bool
    saved_at: str; corpus: str; papers: list[QueryPaper]
    summary: QuerySummary | None
def save(query: str, mode: Mode, k: int, papers: list[QueryPaper], *,
         id: str | None = None, summary: QuerySummary | None = None) -> SavedQuery
         # NotFound when `id` names a file that is gone
def load(id: str) -> SavedQuery            # NotFound; UsageRefused for a bad id
def attach_summary(id: str, summary: QuerySummary) -> SavedQuery
def corpus_digest(mode: Mode) -> str
def copied(query: str, mode: Mode, day: str, papers: list[QueryPaper],
           summary: QuerySummary | None) -> str
def build_query_list(find: str | None = None) -> QueryListPayload
def build_query_show(id: str, *, copy: bool = False) -> QueryShowPayload   # adds changed: bool
def build_query_summary(id: str, text: str) -> QueryShowPayload
def build_query_delete(id: str) -> QueryDeletedPayload
```

`papers` is `papers_of` over every passage the page showed, so a saved file
holds exactly what was on it. `reranked` is `config.RERANK` for a semantic
query. A saved query is copied from its stored text, so it can still be
copied after a re-parse.

- [x] **Step 1: Write the failing tests**
  - Store: the id is date, slug, six hex digits; a query with no letters
    slugs to `query`; `../x` and an id outside the pattern are refused
    before any path is built; saving with `id` rewrites the same file and
    keeps its summary unless a new one is given; the write is atomic (a
    failing `write_atomically` leaves the old file).
  - `test_nothing_recreates_a_deleted_query`: `save(id=…)` and
    `attach_summary` on a deleted id are both `NotFound`, and no file
    appears.
  - `test_a_damaged_file_is_listed_as_unreadable_and_can_be_deleted`,
    beside a good one that still lists.
  - Changed: unchanged corpus gives the same digest; touching a file's
    mtime does not change it; changing one parsed text, adding a parsed
    paper, or changing a Docling sidecar does; changing `EMBEDDING_MODEL`
    changes the semantic digest only; a second call re-reads no file whose
    size and mtime are the same.
  - Saved: newest first; `find` matches case-insensitively; `changed` is
    never in the file; `show` returns saved text after a re-parse.
  - Copy: exactly the layout in the spec's Copy section, with the summary
    block under `Summary written by the agent` only when there is one, and
    `[@key]` when a passage has no page.
  - `test_no_skill_names_saved_queries` walks `.claude/skills`,
    `.agents/skills` and `.opencode` for `content/queries`,
    `draft query list` and `draft query show`.
- [x] **Step 2:** Run. Expected: FAIL.
- [x] **Step 3: Implement.** The digest hashes, in citekey order, the
  citekey and each of the parsed text, `sidecar_path` and the Docling
  `.passages.json` that exists, memoised by `(path, size, mtime_ns)`. The
  CLI's `summary` reads stdin in the front end, as `tldr write` does;
  `harness` comes from `run_session()`.
- [x] **Step 4:** Regenerate schemas; run
  `pytest tests/core/draft tests/cli tests/core/policy
  tests/feature-parity -q`. Expected: PASS.
- [x] **Step 5: Commit** "Save a query with its passages and summary".

### Task 6: Send to a section

**Files:** create `core/draft/dossier/_outline_add.py`,
`core/draft/query/_send.py`,
`tests/core/draft/test_dossier_outline_add.py`, `test_query_send.py`;
modify `dossier/_picks.py` (`add_pick` calls the new module), the CLI,
rows 144 and 145, schemas.

**Interfaces, produces:**

```python
class Added(NamedTuple):
    text: str; queries: list[str]; picks: list[str]   # the lines inserted
def add_lines(text: str, heading: str, query: str | None, picks: list[Pick]) -> Added
TWICE = "`{heading}` is in the outline twice. Rename one of them first."
class QuerySendPayload(Envelope, results.Noted):
    draft: str; outline: str; heading: str; queries: list[str]; picks: list[str]
    skeleton: bool; applied: bool
def send(draft: Path, heading: str, query: str, picks: list[Pick], *, apply: bool) -> QuerySendPayload
def build_query_send(id: str, *, draft: str, heading: str,
                     passages: list[int] | None = None, apply: bool = False) -> QuerySendPayload
```

- [x] **Step 1: Write the failing tests**
  - Copy `frontend/tests`' cases for `withQuery` into
    `tests/fixtures/outline_query_cases.json` and run them on `add_lines`:
    CRLF kept, comments ignored, a new `queries:` block, an existing one.
    The originals stay until Task 15.
  - `test_a_crlf_outline_keeps_its_line_ends`: a query and a pick added
    together leave no bare `\n`. `add_pick` writes bare ones today, so
    this fixes it too.
  - `test_the_parser_reads_back_what_was_added`: `parse(text)` holds the
    query and each pick under that heading, and no `claims` or `brief`
    changed.
  - `test_every_old_line_survives_in_order`.
  - `test_sending_twice_adds_nothing` and that no file is written.
  - `test_a_heading_there_twice_is_refused`; an absent heading is refused
    by `add_lines`, while `add_pick` still creates one.
  - `test_one_changed_passage_writes_nothing`: two picks, one stale.
  - `test_an_agent_cannot_start_an_outline`: under a restricted scope with
    no `outline.md`, `apply=True` raises `WriteScopeRefused`; for a person
    the skeleton is written first.
  - An unpickable passage number, or one not in the result, is
    `UsageRefused`; no `--passages` sends the query alone.
- [x] **Step 2:** Run. Expected: FAIL.
- [x] **Step 3: Implement.** `_picks._inserted` moves into the new module.
  The whole text is computed first and written once.
- [x] **Step 4:** Run `pytest tests/core/draft tests/cli tests/core/policy
  tests/feature-parity -q`. Expected: PASS, the pick tests unchanged.
- [x] **Step 5: Commit** "Send a query and its passages to an outline
  section in one write".

### Task 7: The webapp's query routes

**Files:** create `webapp/_routes/query.py`,
`tests/webapp/test_query_routes.py`; modify `_routes/__init__.py`,
`api_shapes.py`, `read_views.py` with its test's exception list, schemas.

**Interfaces, produces** (bodies forbid unknown fields; every write runs
as a person's click, `UNRESTRICTED`):

| Route | Body or query | Answer |
| --- | --- | --- |
| `GET /api/draft/query/run` | `q`, `semantic`, `k` | `QueryRunPayload` |
| `GET /api/draft/query/state` | none | `SemanticState` |
| `GET /api/draft/query/list`, `/show` | `find`; `id` | the builders' |
| `POST /api/draft/query/save` | `query`, `mode`, `k`, `refs`, `id?`, `tab?`, `summary?` | `QueryShowPayload` |
| `POST /api/draft/query/copy` | `id`, or `query`, `mode`, `refs`, `tab?`, `summary?` | `{text}` |
| `POST /api/draft/query/delete` | `id` | `QueryDeletedPayload` |
| `POST /api/draft/query/send` | `query`, `refs`, `draft`, `heading`, `expect`, `apply` | `QuerySendPayload` and the new `expect` |

`refs` is at most 300. `expect` is the fingerprint `picks._watched` gives,
over the outline and the draft; the page gets the first one, and the
sections, from the existing `GET /api/draft/dossier/pick-targets`. Copy
with an `id` copies the stored text; Send always reads the paper again, so
a re-parse is refused with `CHANGED`. Send is refused while the agent the
draft is handed to runs a turn, by the check `dossier_file.py`'s save
makes, since the Outline step's Add query moves to this route. `summary`
is an id from Task 10; until then it is refused.

- [x] **Step 1: Write the failing tests:** each route's answer equals its
  builder's; a keyword run uses the core executor and a semantic one
  `_spare.call`, called directly with `build_query_run`; a passage text in a
  body is a 422; a wrong `expect` is a 409 and writes nothing; a running turn
  on that draft is a 409; a draft outside `content/drafts` is refused; every
  route needs the token.
- [x] **Step 2:** Run. Expected: FAIL.
- [x] **Step 3: Implement**, following `picks.py`.
- [x] **Step 4:** Run `pytest tests/webapp tests/test_gen_schemas.py
  tests/feature-parity -q`. Expected: PASS.
- [x] **Step 5: Commit** "Serve queries, saved queries and Send to
  section".

### Task 8: The search helper

**Files:** create `webapp/_searcher.py`, `_searcher_worker.py`,
`tests/webapp/test_searcher.py`, `test_searcher_worker.py`; modify
`_app.py`, `_executor.py` (`lifespan`), `_jobs.py` (a `before` hook),
`_routes/query.py`, `core/corpus/enrich/_index_reader.py`,
`core/overlap_chroma.py` (`_forget_open_indexes` loses its underscore).

**Interfaces, produces:**

```python
IDLE = 600.0; TIMEOUT = 60.0
DIED = "The search helper stopped before it answered. Search again to start a new one."
SLOW = "The search took longer than 60 seconds and was stopped. Search again."
class Searcher:
    def __init__(self, spawn: Spawn = start, idle: float = IDLE, timeout: float = TIMEOUT) -> None
    async def run(self, request: Request, kwargs: dict[str, Any]) -> QueryRunPayload
    def release(self) -> None      # end the child; the next run starts one
    def close(self) -> None        # release, and refuse later runs with _spare.STOPPED
```

- [x] **Step 1: Write the failing tests** with a fake child: two runs use
  one child; one runs at a time and the rest wait in order; a waiting one whose
  client left is dropped; idle, a changed
  `_jobs.environment()`, a sync-lane job's start and `close()` each end the
  child; a child that dies or passes the timeout gives `Conflict` with the
  text above and the next run starts a new one; `refuse_if_moved` is
  called; a refusal in the child reaches the route as itself.
  Worker: it answers several framed requests, exits when stdin closes, and
  calls `overlap_chroma.forget_open_indexes()` and clears
  `_index_reader._handles`' client, not the model, before each search.
- [x] **Step 2:** Run. Expected: FAIL.
- [x] **Step 3: Implement.** Frames are a 4-byte length and a pickle, over
  pipes to a child this server started. `_index_reader._handles` splits
  into `_model(model_id)`, cached, and the client, cached per directory
  and dropped by a new `forget_client()`.
- [x] **Step 4:** Run `pytest tests/webapp tests/core/corpus -q`; then on
  the real library time two semantic searches through the route. Expected:
  the first under 15 s, the second under 1 s, and `nvidia-smi` showing the
  child gone after a sync job starts.
- [x] **Step 5: Commit** "Keep the semantic search models loaded between
  searches". If this task cannot be made reliable, drop it: Task 7 works
  without it. Say so in the PR.

### Task 9: The menu, and Find

**Files:** modify `frontend/src/corpus/views.ts`, `CorpusMenu.vue`,
`CorpusIcons.vue`, `shell/BreadcrumbNav.vue`,
`explorer/ExplorerSearch.vue`; tests `corpus-screen.test.ts`,
`breadcrumb.test.ts`, `tokens-corpus.test.ts`, and the e2e files that name
"Search".

**Interfaces, produces:** `CorpusGroup = "papers" | "topics" | "citations"
| "maintain" | "project"`; view `{ id: "search", label: "Find", path:
"/corpus/search" }` keeps its id and path; view `{ id: "query", group:
"papers", label: "Query", path: "/corpus/query", kind: "query" }` is added
in Task 11.

- [x] **Step 1: Write the failing tests:** the groups and labels equal the
  spec's table, without Query yet; no group holds one view; every old path
  resolves to its old view; each view is a link with `aria-current` on the
  current one; the token total still shows beside Tokens; in the narrow
  tier each link is at least 44 px high (e2e).
- [x] **Step 2:** Run `npm run test -- corpus-screen breadcrumb
  tokens-corpus` in `frontend/`. Expected: FAIL.
- [x] **Step 3: Implement.** Links wrap in a `flex flex-wrap gap-1` list
  per group; the current one uses the primary colours. The project icon is
  lucide's `Wrench`.
- [x] **Step 4:** Run the full frontend suite, `npm run typecheck` and
  `npm run lint`. Expected: PASS.
- [x] **Step 5: Commit** "Show every Corpus view as a button, and call the
  paper search Find".

### Task 10: Send and capture the summary in the server

**Files:** create `webapp/agent/_summary.py`,
`tests/webapp/agent/test_summary.py`; modify `agent/session.py`,
`agent/events.py`, `agent/routes.py`, `_routes/query.py`, schemas.

**Interfaces, produces:**

```python
class SummaryEvent(TypedDict):
    kind: Literal["summary"]; seq: int; agent: str | None
    id: str; state: Literal["writing", "done", "failed"]
    query: str; mode: Mode; given: list[PassageRef]
    text: str; check: SummaryCheck | None; why: str | None
class DraftBound(RuntimeError)     # 409, BOUND
BOUND = "This conversation is handed a draft. Take it back before you summarise."
# Session
async def summarise(self, query: str, mode: Mode, shown: list[QueryPassage], choice: Choice,
                    saved: str | None = None) -> str   # the summary's id
def file_under(self, id: str, saved: str) -> None    # a query saved while its summary is being written
def summary(self, id: str) -> QuerySummary        # NotFound(GONE)
GONE = "The webapp no longer holds that summary. Summarise again."
# POST /api/agent/summary  {tab, query, mode, refs, saved?, model?, effort?} -> {"id": str}
# SummaryEvent also carries: saved: str | None, the query the finished summary was filed in
```

- [x] **Step 1: Write the failing tests** with the suite's fake adapter:
  - The adapter is sent `summary_prompt(...)`; the `prompt` event shows
    `summary_label(...)`, live and on replay.
  - Text before a tool call is left out; a subagent's text is left out;
    the main agent's text after the last command is the summary.
  - `done` after `turn_end` with stop `done`, with the check; `failed`
    with a reason for an interrupt, a stop of `error`, a fatal error, a
    crash of the reader, `renew()`, and an empty reply.
  - An attach during the turn replays `writing`; after it, the final
    event. The next prompt does not lose `summary(id)`; `renew()` does.
  - A summary asked for with `saved`, or whose query is saved while it is
    being written, is filed by the server with `attach_summary` when the
    turn ends, with no page attached too. If that query was deleted
    meanwhile, nothing is written, `saved` is null, and the summary still
    shows.
  - Busy, starting and bound are 409s, and nothing is sent. A draft bound
    while the turn runs does not change the summary.
  - Save and Copy with `tab` and `summary` store or copy the server's own
    text; an unknown id is refused with `GONE`.
- [x] **Step 2:** Run. Expected: FAIL.
- [x] **Step 3: Implement** a `SummaryRelay` mixin beside `FeedbackRelay`.
  `prompt()` gains `shown: str | None = None`, the text the page sees.
  Text is held up to 16,384 characters. Final events are kept in the
  buffer; `writing` is published once. Filing runs on the core executor
  through the session's `run`. A save that names a summary still being
  written calls `file_under`. Add an empty `summary` handler to
  `frontend/src/agent/reduce.ts` with a test, so its `Handlers` type stays
  complete; Task 13 fills it.
- [x] **Step 4:** Regenerate schemas; run `pytest tests/webapp -q`.
  Expected: PASS, and `npm run typecheck` in `frontend/`.
- [x] **Step 5: Commit** "Have the agent summarise chosen passages, and
  check its answer".

### Task 11: The Query page, New tab

**Files:** create `frontend/src/query/QueryView.vue`, `QueryForm.vue`,
`QueryActions.vue`, `ResultList.vue`, `PassageRow.vue`, `url.ts`,
`stores/query.ts`, `api/query.ts`, `frontend/tests/query-data.ts`,
`query-url.test.ts`, `query-store.test.ts`, `query-new.test.ts`; modify
`corpus/views.ts`, `screens/CorpusScreen.vue` (async import).

**Interfaces, produces:**

```ts
interface QueryUrl { q: string; mode: "keyword" | "semantic"; tab: "new" | "saved"; saved: string | null }
parseQueryUrl(query: LocationQuery): QueryUrl; toQueryUrl(state: QueryUrl): LocationQueryRaw
// useQueryStore
state: "idle" | "loading" | "ready" | "error" | "offline"; result: QueryRunPayload | null
ticked: Set<number>; semantic: SemanticState | null
chosenRefs(): PassageRef[]        // the ticked, or all shown when none is
run(url: QueryUrl): Promise<void>; toggle(number: number): void
```

- [x] **Step 1: Write the failing tests:** nothing runs while typing and
  Enter runs once; the URL restores query, mode and tab; a second query's
  answer replaces a slower first one's; the disabled toggle carries its
  reason through `aria-describedby`, shown as text; keyword results mark
  their terms and semantic ones none; a passage that cannot be picked has
  no checkbox and one note says "These papers have no numbered passages,
  so their text cannot be picked."; an empty result shows `reason`; the
  count line reads "3 papers · ranked by keywords (BM25) · keywords work
  better than a question" or "3 papers · ranked by meaning" with ", then
  reranked" when `reranked`.
- [x] **Step 2:** Run `npm run test -- query`. Expected: FAIL.
- [x] **Step 3: Implement.** Marks come from `search/matches.ts`. The
  action row shows only what works so far.
- [x] **Step 4:** Run the frontend suite, `npm run build` and
  `npm run size`. Expected: PASS and under the budget.
- [x] **Step 5: Commit** "Add the Query page".

### Task 12: The top bar, and marks in an opened paper

**Files:** create `frontend/src/stores/marks.ts`,
`search/BoxSwitch.vue`, `search/SavedMatches.vue`; modify
`shell/SearchBox.vue`, `search/useMarks.ts`, `composables/useStepping.ts`,
`useSearchKeys.ts`, `paper/PassageText.vue`,
`agent/ConversationItem.vue`, `panes/PaneSection.vue`,
`shell/NarrowTabs.vue`, `keys/shortcuts.ts`, `landing/PaperSearch.vue`;
delete `stores/search.ts`, `search/CorpusButton.vue`,
`search/CountBadge.vue`; update their tests.

**Interfaces, produces:** `useMarksStore`: `terms: string[]`,
`show(terms: string[]): void`, `clear(): void`, `step(direction: 1 | -1)`.
A paper link from a keyword result is
`{ name: "paper", params: { citekey }, query: { mark: q } }`, and the
reader asks `retrieve search` for that query's `terms`, `k=1`.

- [x] **Step 1: Write the failing tests:** the switch is a radio group,
  Find chosen at first and again after a query is sent; in Find the popup,
  arrows and choices are as today, plus "Show all in Find"; in Query,
  Enter opens `/corpus/query?q=…` and the popup lists saved queries whose
  text matches; no `retrieve/search` request leaves on typing; Ctrl+K
  focuses the box, and Esc closes the popup, then clears, then leaves; a
  paper opened with `mark` shows its marks, F3 and Shift+F3 step, Esc or
  another paper clears them; the Agent pane has no marks.
- [x] **Step 2:** Run `npm run test -- search-box quick-find reader`.
  Expected: FAIL.
- [x] **Step 3: Implement.** Placeholders: "Find a paper" and "Query your
  papers". The switch keeps its words in the narrow tier.
- [x] **Step 4:** Run the whole frontend suite, typecheck, lint, build and
  size. Expected: PASS, and no unused export.
- [x] **Step 5: Commit** "Give the top bar a Find or Query switch, and
  mark words only in a paper opened from a query".

### Task 13: The summary box

**Files:** create `frontend/src/query/SummaryBox.vue`,
`frontend/tests/query-summary.test.ts`; modify `agent/reduce.ts`,
`stores/agent.ts`, `api/agent.ts`, `stores/query.ts`, `QueryActions.vue`.

**Interfaces:** consumes `SummaryEvent` and `POST /api/agent/summary`.
Produces in the agent store `summaries: Record<string, SummaryEvent>` and
`summarise(body): Promise<string>`; in the query store
`summaryId: string | null`.

- [x] **Step 1: Write the failing tests:** one click posts the chosen refs
  and opens the Agent pane; the box says "The agent is writing…" with
  Stop, then the text; HTML and `![](…)` in the text show as characters; a
  citekey in the result scrolls to its paper; `unknown` shows "Cites
  papers it was not given: …", `too_long` "Longer than 200 words (N)."; a
  failure shows `why`; a `closed` event, a lost session or a new
  conversation ends the waiting state; the button is disabled with its
  reason for busy, waiting, offline and bound; editing the query or mode
  clears the box; a reload during the turn shows it again.
- [x] **Step 2:** Run. Expected: FAIL.
- [x] **Step 3: Implement.** Header: "Written by the agent from N
  passages · check it against them", with Summarise again and Hide.
- [x] **Step 4:** Run the frontend suite. Expected: PASS.
- [x] **Step 5: Commit** "Show the agent's summary on the Query page".

### Task 14: Save, Copy and the Saved tab

**Files:** create `frontend/src/query/SavedList.vue`, `SavedBanner.vue`,
`RunAgain.vue`, `frontend/tests/query-saved.test.ts`; modify the query
store, `QueryActions.vue`, `QueryView.vue`, `search/SavedMatches.vue`.

- [x] **Step 1: Write the failing tests:** Save puts `saved=<id>` in the
  address and the button reads "Saved ✓"; saving after a reload updates
  the same file; a summary event with `saved` set makes the box say "saved
  with this query", and the page itself sends no second save; the list shows
  query, date, mode, counts, "Summary" or "No summary", and "Corpus changed
  since"; an unreadable file offers only Delete; Delete asks "Delete this
  saved query?"; Open shows the saved results with "Saved 23 Dec 2026." and,
  when changed, "The corpus has changed since, so the results and summary may
  be out of date."; Run again lists "New" and "Gone" papers and writes
  nothing; Copy writes the server's `text` to the clipboard, and a refused
  clipboard says so.
- [x] **Step 2:** Run. Expected: FAIL.
- [x] **Step 3: Implement.**
- [x] **Step 4:** Run the frontend suite. Expected: PASS.
- [x] **Step 5: Commit** "Save, reopen, copy and delete queries in the
  webapp".

### Task 15: Send to section

**Files:** create `frontend/src/query/SendDialog.vue`,
`frontend/tests/query-send.test.ts`; modify `outline/useOutline.ts`
(`addQuery` posts to `/api/draft/query/send` with no refs) and
`outline/RetrievalList.vue` (it imports `queryOf`, which moves to
`query/url.ts`); then delete `outline/outlineQueries.ts` and its tests,
whose cases Task 6 copied.

- [x] **Step 1: Write the failing tests:** the drafts are those with a
  dossier and the last one used is chosen; the dialog lists the exact
  lines from a call with `apply: false`; Send repeats it with `apply:
  true` and the same `expect`; "Already there. Nothing was added." when
  both lists are empty; a changed outline, a doubled heading and a changed
  passage each show the server's sentence; unsaved outline edits in this
  tab disable Send with "Save or discard the outline first"; with nothing
  ticked the button is disabled, and with nothing pickable it sends the
  query alone and says so; the Retrieval pane's Add query still works, and
  is still refused while the agent holding that draft runs a turn.
- [x] **Step 2:** Run. Expected: FAIL.
- [x] **Step 3: Implement.** The toast is "Added to §N heading" with
  "Open outline".
- [x] **Step 4:** Run the frontend suite, typecheck, lint, build, size.
- [x] **Step 5: Commit** "Send a query and ticked passages to an outline
  section from the webapp".

### Task 16: Whole-page tests, documentation and the version

**Files:** create `frontend/e2e/query.test.ts`,
`docs-query-screenshots.test.ts`, `docs/web/QUERY.md`; modify
`docs/web/README.md`, `EXPLORE.md`, `OUTLINE-AND-RETRIEVAL.md`,
`docs/CLI.md`, `EXPLORE-CLI.md`, `FEATURES.md`, `ARCHITECTURE.md`,
`APPROVAL-MODEL.md`, `MIGRATION.md`, `SECURITY.md`, `CORPUS-SEARCH.md`,
`DOSSIER.md`, `INDEX.md`, `mkdocs.yml`, `pyproject.toml`, `uv.lock`,
`.claude/skills/demo-recorder/coverage.toml`. The `WRITE-A-*` guides do
not change.

- [x] **Step 1: Write the e2e tests** on the sample project with the fake
  agent: a keyword query, tick, summarise, save, reload, reopen, send, and
  read `outline.md` back; the disabled Semantic toggle; `axe-core` in both
  themes at 1440 and 375 px; the Corpus menu fits without scrolling at
  1440 by 900 with the console open.
- [x] **Step 2:** Run in Chrome, then Firefox. Expected: PASS.
- [x] **Step 3: Write the documentation.** `APPROVAL-MODEL.md` gains rows
  138 to 145 and that Summarise sends by itself, never with a draft bound.
  `MIGRATION.md` lists `content/queries/` as lost without a full backup.
  Take the screenshots from the sample project only.
- [x] **Step 4:** Bump the MINOR version above `origin/main`'s, `uv lock`,
  then `bash scripts/check_local.sh` and the full suite with coverage.
  Expected: green, 100 %.
- [x] **Step 5: Commit** "Document the Query page and saved queries".

### Task 17: Filter a query by collection

Added on 2026-12-23; the design's last section is its spec.

- [x] **Step 1:** Core, test first: `query/_collections.py`,
  `build_query_run(collection=)`, `embed_index.search(citekeys=)`, the saved
  file's `collection`, the digest, the copied text and the CLI's
  `--collection`.
- [x] **Step 2:** Routes and parity: `collection` on `run`, `save` and
  `copy`.
- [x] **Step 3:** Frontend, test first: the dropdown, the address, the
  Saved list and a collection that is gone.
- [x] **Step 4:** Docs, screenshots, browser test, both suites, commit.

### Task 18: Review, merge and release

- [ ] **Step 1:** Run the required OpenCodeReview pass
  (`DEVELOPER-AGENTS.md`), then a Fable review of the whole branch against
  the spec. Fix what they confirm.
- [ ] **Step 2:** Try it on the owner's real library, reading only, with a
  real agent for one summary. Report what was seen.
- [ ] **Step 3:** Open the PR: "Ask the corpus from a Query page, have the
  agent summarise the answer, and keep both (…)" with `Closes #1559` and
  `Closes #1560` in the body, never in the commit message section.
- [ ] **Step 4:** When CI is green, merge with
  `python scripts/merge_pr.py <N>`, then release the MINOR version once as
  `DEVELOPER-AGENTS.md` says.
- [ ] **Step 5:** Record in both plan files which PR closed them and what
  changed on the way.
