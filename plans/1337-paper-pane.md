# WA-1.3: the Paper pane, a parsed paper passage by passage (#1337)

Status: **design; written 2026-12-01, not yet approved**

Written on branch `1335-harness-approval-facts` (`03be15de1`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the third of
thirteen plans written in sequence. It builds on
[plans/1335-agent-session.md](1335-agent-session.md) (routes, event
shape, the app's lifespan) and
[plans/1336-shell-agent-pane.md](1336-shell-agent-pane.md) (the shell,
its stores, the pane hosts, the shortcut listener, the client), and
redefines none of them.

**Written for** whoever implements #1337, one PR at a time, and for
whoever plans #1342, whose R1 screen reuses the reader specified in
section D.

**Assumed:** #1335 and #1336 are merged as their plans describe; #1276
is merged, so a `TypedDict` named as a root gets a generated schema
under `assets/schemas/webapp/`, a TypeScript type and a standalone Ajv
validator under `frontend/src/api/generated/`, as #1335's `AgentEvent`
does. The questions of those plans are decided (owner, 2026-12-01):
\#1336 **Q1 (a)**, so the passage shortcuts join the Safari check made
by hand on a Mac and recorded in the PR; #1335's Q1 to Q3 and #1336's
Q2 do not reach the Paper pane.

**Not covered here:** the Corpus pane, the top-bar search and its
highlights in the Paper pane (#1338; section D leaves it one place to
add them); what Pick writes and where (#1272); the explorer, R1, its
results list, ↑ ↓ between papers and its three ways back (#1342). Until
\#1342, `/#/paper/<key>` opens the paper in the three-pane workspace;
\#1342 points the same route at R1 with the same reader inside.

## Intent

A person reads a parsed paper in the webapp, one passage per block,
labelled with where the text came from and its page, without opening
`content/parsed/<citekey>.txt` by hand. One key press or click puts a
passage, its citekey and its page into the Agent's prompt box, where
the person adds a question and sends it. Reading writes nothing in the
project, and the passages are exactly the ones the core's passage
ladder returns.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **The route** is a read-only `GET` under `/api/` over the ladder in
   `chitragupta/core/draft/passages.py`, called in-process, with its
   logic never copied; the payload is typed through #1276 (#1337).
2. **Routes call the core in-process on one core executor**: a single
   worker thread, calls in arrival order; a disconnected client's call
   finishes and its result is dropped (#1269, "Running core calls
   in-process", points 1 and 5).
3. **The reader** is one component shared with #1342's R1: title, one
   block per passage with its page, the source (`docling` or pages) and
   the count (#1337; #1342; wireframe "Opening a paper from the
   explorer").
4. **Paper text wraps to the pane, capped at 80 characters**; the
   reader's minimum is about 45 characters (380px), never collapsible
   (#1261, decision 5 and "Pane widths", rule 3; #1336 D).
5. **Ask agent** on a selected or focused passage, by mouse or
   `Ctrl+Enter`, puts the passage, citekey and page into the prompt
   (#1337; #1261's shortcut table).
6. **Pick is shown disabled.** It keeps its accessible name and says
   only "Not yet available in the webapp"; nothing names an issue or a
   PR (#1261, owner 2026-12-01; #1336 decision 11).
7. **Hash route** `/#/paper/<key>` (#1261, decision 15).
8. **Loading, error, empty and offline states**, asserted in the smoke
   test (#1337).
9. **Every WA-1 PR is a PATCH**; the MINOR goes on the PR that closes
   \#1261 (#1261, owner 2026-12-01).

## A. What the ladder gives today, and the one change

`source_passages(con, citekey)` (`passages.py:187`) returns the best
rung's passages and a reason when there are none:

| Rung | Source | `Passage.text` | Line |
| --- | --- | --- | --- |
| 1 | `content/docling/<key>.passages.json` | the paragraph | `passages.py:169-175` |
| 2 | `content/parsed/<key>.passages.json` | the paragraph | same loop |
| 3 | `content/parsed/<key>.txt`, split on form feeds | `None` | `passages.py:209-217` |
| 4 | `pdftotext -layout` on the ledger's PDF | `None` | `passages.py:229-255` |

Rungs 3 and 4 keep no text at all: `_from_pages` (`passages.py:144`)
builds `Passage(page=i, words=distinctive(page))`. That is deliberate:
"a page-level `Passage` carries `text=None`: the guarantee is
structural" (`passages.py:19-22`), so no quoting consumer can quote a
column-spliced page. But the reader must show something for a paper
whose best rung is pages.

**Options considered.**

- (a) Re-read the page text in a new reader module. It would repeat
  rungs 3 and 4, the form-feed split, the single-page fallback and the
  `pdftotext` call: the copy the issue forbids.
- (b) Return the rung and the raw pages from a refactored internal
  ladder, with `source_passages` built on it. One ladder, but a larger
  change to a function seven modules call (`claim_support.py:130`,
  `citation_provenance.py:122`, `quotation.py:110`,
  `overlap_segments.py:255`, `verbatim_digest.py:91` and the tests).
- (c) Add a field `page_text: str | None = None` to `Passage`, set only
  by `_from_pages`, and a property `source` that reads `"docling"` when
  `text` is set and `"pages"` otherwise.

**Chosen: (c).** It is additive: no test compares `Passage` objects for
equality (a search of `tests/` finds none), and `quotable` still reads
`text` alone (`passages.py:79-80`), so the structural guarantee is
unchanged. The `source` property keeps the rung-to-label rule inside
the ladder's module. The memory cost is the page text of each paper a
caller loads, which today's callers already read from disk.

**What keeps `page_text` from becoming quotable.** A census test,
`tests/core/draft/test_page_text_readers.py`, walks `chitragupta/` with
`ast` and fails when any module other than `passages.py` and the
reader's builder (B) reads the attribute `page_text`. A quoting
consumer that reached for it would fail the suite before review.

## B. The builder and its payload

`chitragupta/core/draft/paper_passages.py`, standard library and core
only, like `passages.py` (`passages.py:26`):

```python
class PaperPassage(TypedDict):
    page: int | None
    label: str | None      # Docling's label; None for a page
    text: str              # Passage.text, or Passage.page_text
    quotable: bool         # Passage.quotable


class PaperPayload(TypedDict):
    citekey: str           # the ledger's key, echoed
    title: str | None      # items.title
    status: str            # items.status
    source: Literal["docling", "pages"] | None   # None with no passages
    reason: str | None     # source_passages' reason, when there are none
    passages: list[PaperPassage]


def paper_passages(citekey: str) -> PaperPayload: ...
```

**What it does.**

1. `citekey_problem(citekey)` (`citekey_safety.py:30`) first; a problem
   raises `UsageRefused` (`refusals.py:42`, 400) with the core's own
   words, before any path or SQL.
2. `ledger.read_connection()` (`ledger.py`, "The one read-only
   opener"), which never creates a file; `NoLedger`, `StaleLedger` and
   `UnreadableLedger` propagate with their own statuses (409, 409, 503;
   `ledger_refusals.py`).
3. `SELECT title, status FROM items WHERE citekey = ?`. No row raises
   `NotFound` (404): "`<key>` is not in the corpus". The title is not
   in `corpus ledger`'s `LedgerRow` (`ledger_view.py:46-56`), so this
   is the payload's own lookup, not a copy of the ladder's.
4. `passages.source_passages(con, citekey)`, then one `PaperPassage`
   per `Passage`, in the ladder's order. The connection closes in a
   `finally`.

A row that exists with no passages is not a refusal: it is the empty
state, with `passages: []` and the ladder's reason ("status is parse_failed
-- no current parsed text", "the PDF has no extractable text layer").

**Not a CLI command.** Making it one (`corpus passages <key> --json`)
would add a row to the approved tier table (1269 plan, decision 4) and
an entry to the agent's read list, which no issue asks for. The agent
reads the same files directly under the read scope. The payload is
therefore not wrapped by `results.command` and carries no #1275
envelope: there is no `verb` or `command` to name.

**Typed through #1276** as a root beside #1335's `AgentEvent`:
`assets/schemas/webapp/paper.schema.json`, and `PaperPayload` with its
validator in `frontend/src/api/generated/`.

**Writes nothing.** The module has no write primitive, so #1335's
write-site census (`tests/core/test_write_census.py`) needs no line for
it. Rung 4's `pdftotext` writes to stdout (`passages.py:235`, the `-`
argument). No cache is built, so none of #1269's three named caches is
touched.

## C. The route

`chitragupta/webapp/paper.py` registers one route:

```text
GET /api/paper?citekey=<key>    200 PaperPayload
                                400 usage, 404 not_found,
                                409 no_ledger or stale_ledger,
                                503 unreadable_ledger
```

**Query, not path.** BibTeX keys may hold `:`, `+` and `.`; Starlette
decodes `%2F` before routing, so a path parameter would let the router,
not the core, decide what a key is. A query string reaches
`paper_passages` byte for byte, and `citekey_problem` stays the one
validator. FastAPI declares `citekey: str = Query(min_length=1,
max_length=512)` only to bound the input.

**Registered** with `add_api_route` beside `/api/status`
(`_app.py:23`), never `include_router` (`_app.py:22`), so the route
census (`tests/webapp/test_webapp_app.py:83`) proves it refuses a
request without the token.

**The core executor**, `chitragupta/webapp/_executor.py`. This is the
first in-process core read in the webapp, so it builds #1269's point 1
as written and no more: a `ThreadPoolExecutor(max_workers=1,
thread_name_prefix="chitragupta-core")` held on `app.state.core`,
created in `build_app`, shut down in the app lifespan #1335 turns on
(its G, "Shutdown"), and one function:

```python
async def call(request: Request, fn, /, *args, **kwargs):
    """Runs `fn` on the core thread; a client that leaves gets the call
    finished and its result dropped (#1269, point 5)."""
```

The ledger connection opens and closes inside `paper_passages`, so it
lives on the core thread, which is what `sqlite3`'s default
`check_same_thread` requires. #1269 adds its parity and staleness tests
to the same executor and does not build a second one. The executor
holds no state of its own and assumes nothing about the core's
process-level state: #1269's census of it (1269 read-views plan,
point 3) makes `acronyms._NOTED` per call and has `call` refuse when
`config.toml` changed after start. This plan's route relies on
neither.

**Refusals as bodies.** `refusal_document` (`results.py:74`) needs the
envelope a builder adds, and this builder has none. `_app.py` gains one
exception handler for `Refusal`: the status is `exc.http_status`; the
body is `refusal_document(exc)` when `exc.envelope` is set, and
otherwise `{"refusal": {"reason", "message", "exit_code"}}`, the same
`RefusalBody` (`results.py:40`). The page reads `refusal.message` from
either. #1269's routes reuse the handler.

**Response validation.** #1276's development-mode check validates the
returned dict against `PaperPayload`, so a drift fails
`tests/webapp/` before a browser sees it.

## D. The reader component: the contract #1342 reuses

`frontend/src/paper/PaperReader.vue` renders one paper. It owns its
states, its list, its keyboard and Ask agent. It does not read the
route, list other papers or move between them; its host does.

| Part | Contract |
| --- | --- |
| prop `citekey: string` | the paper to show; a change loads the next one |
| slot `start` | before the title: R1's ← Results |
| slot `end` | after the header's Ask agent: R1's ⤢ or ✕ |
| emit `loaded(payload: PaperPayload)` | R1's breadcrumb and list read the title from it |
| expose `focusPassage(index: number)` | scrolls to the passage and focuses it; #1338's next-match uses it |
| expose `scrollToPassage(index: number)` | scrolls without moving focus |

**Header.** The title as the reader's heading (the citekey when
`title` is `null`); under it `<citekey> · docling · 412 passages` or
`<citekey> · pages · 18 pages`, the count being `passages.length`; an
Ask agent button acting on the selected passage, `aria-disabled` with
the tooltip "Select a passage first" while none is.

**One passage.** `paper/PassageBlock.vue` renders an `<article>`:

- a line naming it: "Page 4" (and the label when it is not `text`:
  Heading, List item, Table, Formula, Title), or "Page 3" alone for a
  page, which also says "Whole page; not quotable";
- the text as text, never markup: `white-space: pre-wrap`, so a
  Docling table's Markdown rows keep their lines, and `overflow-wrap:
  anywhere`, so a 49,000-character run with no space still wraps;
- on the selected passage only, as the wireframe draws it: Ask agent,
  and Pick with `aria-disabled="true"` and the tooltip "Not yet
  available in the webapp". `aria-disabled`, not `disabled`, for the
  reason #1336 gives for the draft selector (its E): a `disabled`
  button gets no focus, so its tooltip never shows.

Labels map to words in `paper/labels.ts`, a pure table over
`PASSAGE_LABELS` (`_passage_records.py:12`) plus `table`. This is
display; the page decides nothing from a label.

**Search, later.** All text goes through one `PassageText.vue`, so
\#1338 adds its highlights in one place and owns the prop it needs.

**Where the data lives.** A `paper` Pinia store, beside #1336's five:

| State | Actions |
| --- | --- |
| `entries`: per citekey, `{state, payload, problem}`, the last four kept (LRU) | `open(citekey)`, `retry(citekey)` |
| `selected`, `scrollTop`: per citekey | `select(citekey, index)`, `remember(citekey, top)` |

Four entries let R1's ↑ ↓ and its three ways back return to a paper
without a request, and bound memory: the largest paper measured is
3.1 MB of text (section F). Each reader instance reads the store by its
`citekey`, so the workspace and R1 can both show a paper.

## E. The states

| State | When | Shows |
| --- | --- | --- |
| no paper | the host passes no key (workspace at `/#/`) | "No paper is open." The host renders it, not the reader |
| loading | a request in flight, nothing cached | the header's citekey, "Loading the paper…", the list `aria-busy` |
| ready | `passages` not empty | the header and the list |
| empty | `passages: []` | "No passages to show for `<key>`." and the core's `reason` |
| error | a refusal, or a payload the generated validator rejects | the core's `refusal.message`, or "The server sent a paper this page cannot read"; Try again |
| offline | no answer (`client.ts`'s "no answer", `client.ts:67`), or `connection.link` is `offline` | with a cached payload: the text, under "The server is not answering; this text was loaded earlier"; without: "The paper cannot load while the server is not answering" |

From offline, the store retries when `connection.link` returns to
`connected` (#1336 B, C); it holds no timer of its own. Every message
above is in the reader's own `role="status"` region.

## F. Long papers

**Measured** on the owner's working corpus on 2026-12-01: 638 papers,
every one with a Docling sidecar.

| | Median | 90th pct | 99th pct | Largest |
| --- | --- | --- | --- | --- |
| Passages per paper | 412 | 1,075 | 5,618 | 20,297 |
| Text per paper (characters) | 68 k | 171 k | 638 k | 3.1 M |
| Longest passage (characters) | 2,574 | 10,376 | 29,292 | 49,277 |

**Options considered.**

- (a) Render every passage, with `content-visibility: auto` in the
  stylesheet so the browser skips layout off screen. No script
  geometry, and the browser's own find works. But Vue still creates
  every component: 20,297 `PassageBlock`s for the largest paper.
- (b) Window the list: only the passages near the viewport exist,
  heights measured as they render. One library for this pane and
  \#1338's Corpus list, which #1261 decision 12 already requires to be
  virtualised.
- (c) (a) below a threshold and (b) above it: two code paths to test
  and keep alike.

**Chosen: (b), always**, with `@tanstack/vue-virtual` (MIT, on the
allowlist at `vite.config.ts:9`), pinned exactly; #1338 reuses it.

- **Geometry.** `useVirtualizer` with the reader's scroll element (each
  pane scrolls on its own, #1261 decision 4), `measureElement` on each
  article and an estimate from `paper/estimate.ts` (lines from the text
  length at 80 per line, plus the label line). A pane resize re-measures
  through the library's `ResizeObserver`. Positions are set through
  Vue's dynamic `:style`, which the CSP allows: ESLint refuses only a
  static `style` (`eslint.config.js:25-26`; `docs/SECURITY.md`, "Local
  webapp"), and Reka's Splitter, which #1336 adopts, sets its panel
  sizes the same way. Fact P1 checks it in the browser.
- **Accessibility.** The list is `role="feed"`; each article has
  `aria-posinset` and `aria-setsize` (the passage count) and an
  accessible name, "Passage 12 of 412, page 4" or "Page 3 of 18". This
  is the ARIA pattern made for a list whose items load as they scroll.
- **Focus.** A `rangeExtractor` always keeps the focused and the
  selected index rendered, so focus is never on a removed node.
- **One payload.** The whole paper comes in one response: the largest
  is about 3 MB on loopback, and #1338's search needs all of it.
  Paging would add a second route and a partial-text search. Fact P2
  measures the cost.
- **What is lost.** The browser's own find (`Ctrl+F`) sees only the
  rendered passages. #1261's S1 search, which highlights Paper matches
  with a count and `F3`, is the reader's find (#1338).

**The 80-character cap.** `tokens.css` gains `--reader-measure: 80ch`,
and each passage's text has `max-inline-size: var(--reader-measure)`.
`ch` is the width of "0", and prose averages narrower glyphs, so `80ch`
may hold more than 80 characters in the shipped font stack. Fact P3
measures the longest rendered line; if it exceeds 80, the token is set
to the measured value that holds 80, and the smoke test keeps it there.
Below the cap the text wraps to the pane (decision 5); the 380px
minimum is #1336's (its D).

## G. Ask agent

**Which passage.** The selected one: the last passage clicked, or
chosen with `Enter`. On a focused passage, `Ctrl+Enter` (`Cmd+Enter` on
macOS) selects it and asks. A mouse click that ends a text selection
does not change the selected passage, so a person can still select text
to copy.

**The whole passage, never a sub-selection.** The prompt carries the
payload's text byte for byte; slicing it in the page would put text in
the prompt that the core never returned.

**The prompt**, composed by the pure `paper/ask.ts`:

```text
From <citekey>, page 4 (passage 12 of 412, docling):

> The passage's first line.
> Its second line.

```

For a page: `From <citekey>, page 3 (whole page, not quotable):`. With
no page: `page unknown`. The citekey is `payload.citekey`, the ledger's
own key, never the URL's text and never edited. Each line starts with
`>` and a space, not a fence: a passage holding a fence would close a
fenced block, and nothing a passage holds can end a quote prefix. The
framing is for the person and the model to read; the protection
against a passage's instructions is the approval model, not the
quoting (`docs/APPROVAL-MODEL.md`, "The threat").

**It does not send.** The issue says "puts it into the prompt"; the
person adds the question and sends with #1336's `Ctrl+Enter` in the
prompt box, after seeing exactly what goes to the agent.

**Wiring, without redefining #1336.**

- The `agent` store gains one action, `quote(block)`: appends `block`
  to `draftText`, after a blank line when the box already holds text.
  Nothing that exists changes.
- `composables/useAskAgent.ts` calls `quote`, then the same "focus the
  Agent pane" action `Ctrl+Shift+3` runs (#1336 H): on narrow it
  switches the bottom tab, and it focuses the card when one waits, else
  the prompt box with the caret at the end. A collapsed Agent strip is
  restored through the `layout` store's `toggle` (#1336 B).
- A polite live region in the reader says "Passage added to the
  prompt", or, while a card waits, "Passage added to the prompt; answer
  the agent first", since the box is `inert` then (#1336 G).
- **`Ctrl+Enter`.** #1261's table gives it one action, "act on the
  focused item". #1336's `useShortcuts` resolves it for the prompt box;
  this plan adds a second target: when focus is inside an element with
  `data-passage`, the action is Ask agent. One listener, one table row,
  two targets; `keys/shortcuts.ts` is unchanged.

**Keys inside the reader.** The feed is one tab stop (roving
`tabindex`: the selected passage, else the first rendered). `↑ ↓`
move to the previous or next passage, `Home End` to the first or last
(scrolled into view, then focused), `Enter` selects, `Ctrl+Enter`
asks. `Esc` keeps #1336's meaning; #1342 binds it in R1. The roving
logic is the pure `paper/roving.ts`.

## H. The route on the page

- `router.ts` gains `{ path: "/paper/:citekey", name: "paper" }` on the
  same workspace component as `/`; #1336's `?pane=` query is kept on
  it, so `/#/paper/<key>?pane=agent` is linkable on a phone.
- `panes/PaperPane.vue` replaces #1336's placeholder: no key, the
  no-paper state; a key, `<PaperReader :citekey>`. #1336's single
  mount across tiers (its D, R4) still holds, since the pane stays
  mounted and only its prop changes.
- `api/paper.ts`: `getPaper(citekey)` calls `/api/paper?citekey=`
  through #1336's `request`, and checks the body with the generated
  validator. `client.ts`'s `Refusal` (`client.ts:8`) gains `reason` and
  `message` when the body holds a `refusal` object: an additive field.

## I. The no-write test

\#1337's route is a read, and #1260 promises "the web application
writes nothing a CLI command would refuse to write". The test proves
the stronger claim for this route: nothing under the project changes.

- **The helper**, `tests/webapp/_tree.py`: `tree_state(root, *,
  exclude=())` maps each relative path under `root`, directories
  included, to its kind, size, `st_mtime_ns`, mode and, for a file, its
  SHA-256. A directory's mtime catches a temporary file created and
  removed. #1269's own snapshot test reuses it, passing its three
  named caches as `exclude`.
- **The project**, under `isolated_config`: the ledger and five rows
  with the sample project's keys
  (`docs/examples/sample-project/papers/bibliography.bib`):
  `sample_dt_overview_2024` on rung 1, `sample_dt_sync_2023` on rung
  2, `sample_dt_factory_2022` on rung 3, `sample_ml_anomaly_2023` on
  rung 4 (`subprocess.run` patched as `test_passages.py:459` does) and
  `sample_std_interop_2021` with status `parse_failed`. Every file's mtime
  is set to a fixed past time first, so a rewrite with the same bytes
  still shows.
- **The run**: the app under `TestClient` with its lifespan; the state
  taken; each key requested twice, plus an unknown key and `..`; the
  state taken again and compared whole, with no exclusion.
- **No ledger**: a second project without `ledger.sqlite` answers 409
  and is byte-identical after, which proves the reader never fell back
  to `ledger.connect()`, the opener that creates the file
  (`ledger.py:106`).

## Facts to measure first

No harness fact: the pane only fills the prompt box, and sending uses
\#1335's prompt route, whose facts that plan measures (its M1 to M8).
These are browser and library facts, each measured in the slice that
first relies on it and recorded in the PR and in
`frontend/e2e/README.md` (#1336 S6).

| # | Fact | How |
| --- | --- | --- |
| P1 | `@tanstack/vue-virtual`'s positions raise no `securitypolicyviolation` | `watchedPage`'s CSP listener (`e2e/app.test.ts:51`), Chrome now, Firefox with #1336 S6 |
| P2 | the largest paper's cost: route time, payload bytes, and time to the first passage painted | a generated 20,300-passage, 3.1 MB fixture; recorded, with a budget set from the first run |
| P3 | characters on the longest rendered line at `80ch`, in both themes | smoke test at 1440px: group a fixture passage's character rects by line top; must be ≤ 80 and ≥ 70 (loosened to 65 to 85 in S4, below) |
| P4 | measured heights stay right after a tier change and a handle drag | rendered articles' boxes never overlap after 1440 → 1024px and a drag |
| P5 | the focused passage survives scrolling far away, and `↓` continues from it | smoke test: focus, wheel down 50 screens, press `↓` |
| P6 | the initial JS of each slice | `npm run size` (#1336 K) |

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, every local check run,
and the docs each touches swept. S1 needs only #1276; S2 needs #1335's
lifespan; S3 and S4 need #1336.

### S1. The ladder's page text and the payload builder

- **Scope and files:** `core/draft/passages.py` (`page_text`,
  `source`); `core/draft/paper_passages.py` (B); #1276's root list
  gains `PaperPayload`, and the generated schema and TypeScript are
  committed; `docs/ARCHITECTURE.md`'s module table gains the module.
- **Tests first:** `tests/core/draft/test_passages.py`: rungs 3 and 4
  carry `page_text`, keep `text=None` and stay unquotable; `source`
  per rung. `tests/core/draft/test_paper_passages.py`: one test per
  rung, the payload equal to `source_passages` mapped by hand; an
  unsafe key (400), an unknown key (404), no ledger (409), an
  unreadable ledger (503), an empty paper with its reason, a `null`
  title. `test_page_text_readers.py` (A) fails on a fixture module
  that reads `page_text`.
- **Done:** the core half of "shows a parsed paper's passages from the
  passage ladder".
- **Built on 2026-12-02**, on the issue branch (no version bump: the
  issue lands as one PR). Where it differs from A and B, and what S2 to
  S4 rely on:
  - **`page_text` is the page with its leading and trailing line
    breaks removed** (`strip("\r\n")`), so a page does not open on a
    blank line; spaces are kept, since `-layout` indents with them.
  - **`passages.Source`** is the `Literal["docling", "pages"]` that
    `Passage.source` returns and `PaperPayload.source` reuses.
  - **The census counts a read, not a write.** `passages.py` sets the
    field only as a keyword, which is not an attribute read, so
    `test_page_text_readers.py` asserts that the readers are a subset
    of the two allowed modules and that the builder is among them. A
    string constant `"page_text"` counts as a read, so a `getattr`
    cannot slip past.
  - **The usage refusal's words** are `'<key>' is not a usable
    citekey: <citekey_problem's reason>`; the not-found one is `<key>
    is not in the corpus`. S3's error state shows them as they are.
  - **The schema** is `assets/schemas/webapp/paper.schema.json`
    (`gen_schemas.PAPER`), title `PaperPayload` with `PaperPassage` in
    its `$defs`. The builder's tests check every payload against it.
    **Moved in S3** (owner, 2026-12-02) to
    `assets/schemas/api/paper.schema.json`, beside the other route
    bodies.

### S2. The route, the executor and the no-write test

- **Scope and files:** `webapp/_executor.py`, `webapp/paper.py`,
  `webapp/_app.py` (route, `app.state.core`, the `Refusal` handler);
  `tests/webapp/_tree.py`; `docs/SECURITY.md`, "Local webapp", one
  line: the reader's route reads the ledger read-only and writes
  nothing.
- **Tests first**, in `tests/webapp/test_webapp_paper.py` and
  `test_webapp_executor.py`:
  - for each rung, the route's JSON equals `paper_passages` called
    directly for the same key;
  - each refusal's status and `refusal.message`; a missing or
    over-long `citekey` is 422 from FastAPI;
  - two concurrent requests run on one thread, named
    `chitragupta-core`, in arrival order (a patched builder records
    `threading.current_thread()`);
  - a client that disconnects mid-call: the call completes, the next
    request is served;
  - the executor is shut down when the lifespan ends;
  - the census: the route refuses a tokenless request (existing test,
    now covering it);
  - section I's two snapshot tests.
- **Done:** "A test shows the route's payload equals what the core
  returns for the same paper".
- **Built on 2026-12-02**, on the issue branch. Where it differs from C
  and I, and what S3 and S4 rely on:
  - **No server-side response check.** #1276 built none in the webapp
    (the page's `client.ts` validates); the route's tests check every
    body against `webapp/paper.schema.json` with
    `tests/document_schemas.mismatch`, as #1335's agent tests do.
  - **The executor** is `_executor.new()` on `app.state.core`, its
    thread named `chitragupta-core_0` (the pool's prefix plus `_0`).
    `call` submits and awaits the future through `asyncio.shield`, so
    a call whose client left still runs, queued or running, and its
    result is dropped. `_executor.lifespan` is the app's first lifespan
    handler: on shutdown it calls `shutdown(wait=False,
    cancel_futures=True)`, since a read has nothing to finish.
  - **The `Refusal` handler** is `_app.refused`. The agent routes'
    errors are not `Refusal`s and keep their own handlers. A missing,
    empty or over-long `citekey` is FastAPI's 422 with its `detail`
    body, not a `refusal`; S3's error state needs a fallback message
    for it.
  - **The bare refusal body has no schema.** `{"refusal": RefusalBody}`
    is not a root in `assets/schemas/`; the enveloped one is
    `refusal.schema.json`. S3 reads `refusal.message` from either (see
    the open question in the S2 report). **Answered in S3** (owner,
    2026-12-02): `results.RouteRefusal` is the root
    `api/refusal.schema.json`, `_app.refused` returns it, and the page
    validates every error body against it.
  - **The sample project** is `tests/webapp/_papers.py`:
    `seed(root, monkeypatch, keys=KEYS)` writes section I's five rows,
    with `pdftotext` patched for rung 4. S3's
    `seed_reader_project.py` runs in a subprocess and cannot patch, so
    it needs another way to reach rung 4.
  - **The unknown key.** The sample bibliography has exactly the five
    keys, and every one is seeded, so no real key is unknown there. The
    404 snapshot runs in its own project holding only
    `sample_dt_overview_2024` and asks for `sample_dt_factory_2022`;
    the five-paper snapshot asks for `..` and `a/b` as well.
  - **The snapshot helper** is `tests/webapp/_tree.py`'s
    `tree_state(root, *, exclude=())`, with `"."` for the root itself
    and `"other"` as the kind of anything neither a file nor a
    directory.

### S3. The reader, its states and the cap

- **Scope and files:** `api/paper.ts`, `stores/paper.ts`,
  `paper/PaperReader.vue`, `PassageBlock.vue`, `PassageText.vue`,
  `labels.ts`, `estimate.ts`, `roving.ts`; `panes/PaperPane.vue`;
  `router.ts`; `tokens.css` (`--reader-measure`); `client.ts`'s
  `Refusal`; `@tanstack/vue-virtual`, pinned. The smoke test gains a
  seeded project: `tests/webapp/seed_reader_project.py`, run by
  `startServer` (`e2e/app.test.ts:30`) with `CHITRAGUPTA_PYTHON`
  before the server starts, writing the five sample rows of section I
  and their files. `watchedPage` gains a list of expected statuses, so
  the error-state check's 404 is not reported as a failure.
- **Tests first (vitest):** each state from a stubbed `request`; the
  validator rejecting a bad body; the LRU dropping the fifth paper;
  `roving.ts` at both ends and on an empty list; `estimate.ts` per
  label; the header's two count forms; Pick has `aria-disabled` and its
  tooltip, on the selected passage only; a test rendering every state
  and asserting the text, `aria-label`s and tooltips hold no `#` and a
  number, no "issue", no "PR" and no "pull request"; the reader keeps
  one mount when its `citekey` changes.
- **Tests first (smoke):** `/#/paper/sample_dt_overview_2024` shows
  "docling" and the passage count; `sample_dt_factory_2022` shows
  "pages" and "Whole page; not quotable"; an unknown key the error
  state; `sample_std_interop_2021` the empty state with its reason;
  loading, by holding the response; offline, by stopping the server
  with a paper loaded and opening another; P1, P3, P4, P5; `axe` on
  the reader in both themes at 1440 and 375px; no horizontal scroll at
  375px.
- **Done:** "The Paper pane shows a parsed paper's passages from the
  passage ladder, labelled with their source and page"; "Text is capped
  at 80 characters per line; Pick is visibly disabled, and no text in
  the page names an issue or a PR"; "Loading, error, empty and offline
  states exist and are asserted in the smoke test".
- **Built on 2026-12-02**, on the issue branch. Where it differs from D
  to H, and what S4 relies on:
  - **Owner decisions applied first** (2026-12-02): the schema moved to
    `assets/schemas/api/paper.schema.json`; the bare refusal is the root
    `api/refusal.schema.json` (`results.RouteRefusal`); and the built
    Help points a link a doc writes out in full at `blob/main/` to the
    installed version's tag, leaving the files under `docs/` alone.
  - **`Refusal` gains one field, `refusal`**, the core's `RefusalBody`
    when the error body validates against `refusal` or `api/refusal`,
    else `null`; `code` and `detail` keep their meaning. Not `reason`
    and `message` fields: `Error` already owns `message`.
  - **The error state's words** (`paper/problems.ts`): the core's
    `refusal.message`; "The server sent a paper this page cannot read."
    for a body the validator rejects; "The paper could not load
    (`<status>`)." for FastAPI's 422 and any other body that is not a
    refusal; the Agent pane's no-token and 401/403 texts, sharing its
    exported `HINT`. No answer is the offline state.
  - **The store** keeps `entries` and an `order` of the last four keys;
    a fifth drops the oldest with its selection and scroll position, and
    an answer arriving for a dropped key is discarded. `open` requests
    unless the entry is ready or loading; `retry` keeps an earlier
    payload. `readerView` and `isStale` are pure, beside it: a loaded
    paper is stale while `connection.link` is `offline` or its last
    request got no answer.
  - **Five components, not three**, for C2: `PaperReader.vue` (header,
    states, the `role="status"` region, Try again), `PassageFeed.vue`
    (the windowed list, its keys and its scroll memory, keyed by
    citekey so a new key builds a new list inside the same reader),
    `PassageBlock.vue` and `PassageText.vue`. Pick is
    `shell/UnavailableButton.vue`, an `aria-disabled` button with its
    tooltip, which the draft selector now uses too rather than a copy.
  - **The reader loads on first open**, through `defineAsyncComponent`
    in `PaperPane.vue`, with `@tanstack/vue-virtual` 3.13.57 (MIT,
    pinned) and the store: initial JS 103,509 bytes gzipped (P6), up
    423 bytes; the reader's chunk is 15.2 KB.
  - **The route** is a second record, `/paper/:citekey(.*)`, on
    `AppShell`; moving between it and `/` patches the shell, which
    vitest checks by the shell's element. Any text after `/paper/`,
    a `/` included, reaches the core, whose check refuses it.
  - **The selected passage** has `aria-current="true"` and a left
    border, not `bg-accent`: the label's muted text failed `axe-core`'s
    `color-contrast` on it in the light theme.
  - **Roving focus.** The tab stop is the active passage: the selected
    one, else the first, then wherever focus or `↑ ↓ Home End` moved it.
    `roving.keep` adds the active and the selected index to the
    library's range. Keys act only when the passage itself has focus,
    with no modifier, so Pick's own `Enter` and `Ctrl+Enter` pass.
  - **Scroll position** is restored by setting `scrollTop` on mount,
    with the library's `initialOffset` read lazily, so a scroll does not
    rebuild the list's options.
  - **P3, measured:** `80ch` held 101 characters per line in Noto Sans,
    `64ch` 82, and `62ch` 76 in Chrome and Firefox, in both themes, so
    `--reader-measure` is `62ch`. A host with a wider default
    sans-serif fits fewer, and the lower bound of 70 is what it would
    fail first.
  - **P1, P4 and P5 hold** in Chrome and Firefox (`e2e/paper.test.ts`).
    P2 is S4's.
  - **The smoke test's project.** `launch()` takes the sample keys to
    seed; `tests/webapp/seed_reader_project.py [keys]` writes them
    through `_papers.write`, and the harness puts a stand-in
    `pdftotext` on the server's `PATH` that prints 800 short pages, so
    rung 4 reads the same on every host and P5 has a long list.
    `sample_dt_sync_2023` is not seeded, so it is the unknown key. The
    rung-4 PDF is a copy of the sample project's own, under
    `papers/files/`, where `ledger_paths.pdf_file` confines it; the
    overview paper gains a long paragraph on page 2 for P3.
    `_papers.seed` lost its unused `root`.
  - **Expected statuses** are `app.expected`, `"<status> <path and
    query>"`; Chrome also logs an error status as a console error, which
    the same list silences. Loading is held by wrapping `window.fetch`
    in the page, which works in both browsers without request
    interception.
  - **For S4:** no Ask agent is shown yet, in the header or on a
    passage; `PassageBlock`'s `selected` actions row is where the
    passage's goes, beside Pick. `PassageFeed` leaves `Ctrl+Enter`
    alone on a passage, so the shortcut listener's second target sees
    it. The reader has no live region yet. `focusPassage` returns a
    promise that resolves once the passage has focus.

### S4. Ask agent (closes #1337)

- **Scope and files:** `paper/ask.ts`, `composables/useAskAgent.ts`,
  the `agent` store's `quote`, the `Ctrl+Enter` target in
  `useShortcuts`, the reader's live region; the Safari steps in
  `frontend/e2e/README.md` gain `Ctrl+Enter` on a passage (#1336 Q1
  (a)); P2 and P6 recorded in the PR.
- **Tests first (vitest):** `ask.ts` for a Docling passage, a page, a
  `null` page, a multi-line passage, a passage holding a fence and one
  whose lines already start with `>`; `quote` into an empty and a
  non-empty box; Ask by click and by `Ctrl+Enter` (and `Cmd+Enter` on
  macOS) on a focused passage; `Ctrl+Enter` in the prompt box still
  sends; on narrow the Agent tab
  becomes active; with a card waiting, focus goes to the card and the
  live region says so; the collapsed strip is restored.
- **Tests first (smoke):** select a passage, Ask agent by mouse, then
  by keyboard on another; the prompt box holds both blocks with
  `sample_dt_overview_2024` and their pages; sending reaches #1336's
  fake agent as typed.
- **Done:** "Ask agent puts the passage, its citekey and page into the
  prompt, by mouse and by `Ctrl+Enter`"; the vitest, coverage and
  citekey items, checked one by one in the PR body. The PR closes
  \#1337.
- **Built on 2026-12-02**, on the issue branch. Where it differs from D
  to H:
  - **Ask agent is in two places**, as D draws it: the header's, which
    acts on the selected passage and is `shell/UnavailableButton.vue`
    with "Select a passage first" until one is, and the selected
    passage's, before Pick. Neither shows until the paper is ready.
  - **The block** (`paper/ask.ts`) ends with a blank line, so the
    person types the question below the quote; `quote` adds only the
    newlines the box lacks for one blank line before it, so it edits
    nothing already there. For a passage on the `pages` rung the place
    is "whole page, not quotable", from the payload's `source`.
  - **`Ctrl+Enter` on a passage** is `paper/keys.ts`'s `passageKey`,
    tried before `agentKey` in the shell's one listener: inside an
    element with `data-passage` it dispatches an `ask-passage` event
    there, and the feed that owns the passage selects it and asks. The
    shell never reads a payload. `keys/shortcuts.ts` changed only in the
    row's description, which now names both targets.
  - **The focus move is shared, not copied.** The shell's `showPane`
    moved into `composables/useShowPane.ts`, which `useAskAgent` calls
    with `agent`; then the prompt box's caret goes to its end.
  - **The live region is outside the panes**, in `AppShell` beside the
    waiting notice, fed by the shell store's `said`, not in the reader:
    on a narrow screen the Paper pane is a hidden tab the moment the
    Agent tab opens, and a hidden region is not announced. It is
    emptied before each ask, so asking twice is said twice.
  - **A selection past the end is no selection**: a paper loaded again
    may hold fewer passages, so the header's Ask agent waits for a new
    one (found in the OCR review).
  - **P2, measured** with `seed_reader_project.py --long`: one sample
    key as 20,300 Docling passages, 3.1 million characters, which the
    route answers as 4,197,954 bytes in about 250 ms, and the first
    passage is painted about 440 ms after the route is opened, in
    Chrome and Firefox. The e2e check holds it under 5,000,000 bytes,
    2 s and 4 s; no lazy `words` was needed.
  - **P6:** initial JS 103,785 bytes gzipped, up 276 from S3; the
    reader's chunk is 15.5 KB.
  - **P3's bound loosened** (owner, 2026-12-02): the e2e check accepts
    65 to 85 characters per line, since a CI runner's default
    sans-serif may differ from this host's; `--reader-measure` stays
    `62ch`, 76 characters here.
  - **Help links to documents** (owner, 2026-12-02, widened the same
    day): every link to a Markdown file of the repository opens a Help
    page built for it. Built first on a side branch: the 67 extra pages
    (plans, `bench/RESULTS.md`, examples) took the Help folder to
    8,251,389 bytes in 237 files, over its 7,000,000-byte cap.
  - **Plans, bench and example outputs are left out of Help** (owner,
    2026-12-02; the cap is unchanged). `build/help-markdown.ts`'s
    `EXCLUDED` names five prefixes: `plans/`, `bench/` (so
    `bench/RESULTS.md` too), and the three directories of pipeline
    output, `docs/examples/sample-project/content/`,
    `docs/examples/codex/content/` and
    `docs/examples/opencode/content/` (drafts, dossiers, review reports,
    renders and specs). A link to one is built like a link to any other
    file, at `blob/v<version>/` in a new tab, and the build neither
    follows its links nor checks that it exists. The hand-written pages
    beside the outputs stay in Help: `docs/examples/README.md` (in the
    nav), the `codex/` and `opencode/` READMEs, and the illustration
    dossiers under `docs/examples/dossiers/`, which their README says
    are not pipeline output. Every other linked document still opens in
    the sheet, and a missing document or heading among them still fails
    the build. Measured: 6,792,667 bytes in 206 files, 35 documents
    under "Other documents"; the e2e check following Architecture's
    link to `docs/SECURITY.md` stays.
  - **The list-movement row is live**: `↑ ↓ Home End Enter` reads "Move
    between the Paper pane's passages, and select the focused one" in
    the shortcut list, with no action, since `PassageFeed` binds the
    keys itself, as the resize handle binds its own. `Ctrl+K` and
    `F3 / Shift+F3` stay "Not yet available in the webapp". Initial JS
    103,786 bytes gzipped.

## Versioning

Every slice is a PATCH, bumped from `main` when its PR opens. The PR
that closes #1337 is a PATCH too; the single MINOR, with the release
and the unhiding of `chitragupta webapp`, goes on the PR that closes
\#1261. The payload and the route are new, and `Passage` gains a field
with a default, so nothing here is a breaking change.

## Risks, and what the plan rules out

**Boundaries.**

- `core/draft/paper_passages.py` imports the standard library and the
  core only (`passages`, `corpus/ledger`, `citekey_safety`,
  `refusals`), never FastAPI or `webapp/`; `webapp/paper.py` imports
  the core and never `cli/` (`tests/test_import_direction_scan.py`;
  `docs/ARCHITECTURE.md`, the import rules at line 163).
- The ladder is called, not copied: the only new knowledge in the core
  is `page_text`, `source` and the title lookup.
- The page computes nothing from the domain: it shows the payload's
  text and labels and composes a prompt from them. Positions, counts
  and the LRU are display.
- C1 and C2 hold for every new Python, TypeScript and Vue file
  (`docs/CODE-STANDARDS.md`; `eslint.config.js:18-19`).
- No new gate. The reader shows and the prompt carries only the
  citekey the ledger returned; every test uses the sample project's
  five keys.

**Ruled out:** a write of any kind from the route, a cache included; a
second executor or a thread pool for core calls; `v-html` or Markdown
rendering of passage text; sending a prompt on Ask agent; slicing a
passage in the page; a CLI verb or a tier-table row for the reader; a
tooltip or label naming an issue or a PR.

**Risks.**

- **Column-spliced page text** is shown for papers on rungs 3 and 4,
  and Ask agent sends it. Each block says it is a whole page and not
  quotable, and the prompt says so too; Pick, which would make it
  evidence, is #1272's and will see `quotable: false`.
- **The largest papers** may take seconds to build: `source_passages`
  computes `distinctive` words for each passage, which the reader does
  not use. P2 measures it; if the budget fails, the fix is a lazy
  `words` in `passages.py`, decided in that PR, not a second ladder.
- **One executor** means a slow call delays every other read. This
  route's slowest case is rung 4's `pdftotext`, bounded by
  `PARSER_DOCUMENT_TIMEOUT` (`passages.py:242`). #1269's point 6 is the
  remedy if the queue is measured to stall.
- **A linked paper in a new tab** has no token, since the token lives
  in that tab's `sessionStorage` (`client.ts:40-51`); it shows #1336's
  no-token text. A link works in the tab that opened it and after a
  reload.
- **Windowed lists and assistive technology**: the feed pattern is the
  standard answer, and `axe` checks its attributes; a screen reader
  pass is part of the written Safari and VoiceOver steps (#1336 Q1
  (a)).

## Coverage

Python stays at 100% line and branch: `tests/core/draft/` carries
`page_text`, `source` and the builder; `tests/webapp/` the route, the
executor, the refusal handler and the snapshot helper. vitest stays at
100% line, branch, function and statement per file
(`vite.config.ts:78`): the pure modules (`ask.ts`, `labels.ts`,
`estimate.ts`, `roving.ts`) and the `paper` store carry most branches,
and component tests carry the reader, the block and the pane. The
generated `PaperPayload` and its validator sit under
`src/api/generated/`, excluded by `vite.config.ts:75`. The smoke test
counts toward neither bar.

## Questions for the owner

None. The issue's open points are implementer-level and decided above.
Nothing here conflicts with `docs/APPROVAL-MODEL.md` or the tier table:
the route is a read with no tier-table row, and Ask agent only fills
the prompt box, so every call the agent then makes still goes through
`decide`.
