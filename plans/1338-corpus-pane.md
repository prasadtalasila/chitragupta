# WA-1.4: the Corpus pane and the top-bar search (#1338)

Status: **design; written 2026-12-01, not yet approved**

Written on branch `1335-harness-approval-facts` (`40fd4cbcc`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the fourth of
thirteen plans written in sequence. It builds on
[plans/1335-agent-session.md](1335-agent-session.md) (the app's
lifespan, the event shape),
[plans/1336-shell-agent-pane.md](1336-shell-agent-pane.md) (the shell,
its stores, the pane hosts, the shortcut listener, the client) and
[plans/1337-paper-pane.md](1337-paper-pane.md) (the core executor, the
`Refusal` handler, the no-write helper, `@tanstack/vue-virtual`, the
reader's `focusPassage` and `scrollToPassage`, and `PassageText.vue`
as the one place for highlights). None of them is redefined here.

**Written for** whoever implements #1338, one PR at a time; for
whoever plans #1342, which reuses the routes, the search box and the
list; and for the owner, whose answer of 2026-12-01 to the one
question is recorded at the end.

**Assumed:** #1335, #1336 and #1337 are merged as their plans describe;
\#1276 is merged and generates a schema, a TypeScript type and a
standalone Ajv validator for every #1275 payload, `LedgerPayload` and
`RetrieveSearchPayload` among them. The questions of those plans are
decided (owner, 2026-12-01): #1336 **Q1 (a)**, so the search shortcuts
join the Safari check made by hand on a Mac and recorded in the PR;
\#1335's Q1 to Q3 and #1336's Q2 do not reach the Corpus pane or the
search.

**Not covered here:** the explorer, its All / Citekey / Author / Title
switch, R1 and the landing page's paper search (#1342). #1342's E3
quick-find also opens on `Ctrl K`; this plan builds the one control
`Ctrl+K` reaches, the top-bar search box, so #1342 attaches its grouped
matches to that box as a suggestion list and `Ctrl+K` keeps one
meaning. Picking a passage (#1272). Search by passage
(`--unit passage`), which would add a second named cache to the
pane's reads for no requirement of this issue.

## Intent

A person finds a paper and a passage from the page instead of running
`corpus ledger` and `draft retrieve` in a terminal. The Corpus pane
lists the ledger, filters it by status and collection, and opens a
paper in the Paper pane. One search box in the top bar filters that
list by the same BM25 ranking `draft retrieve search` uses, and marks
the same words in the open paper and in the conversation, with a count
on each pane. `Esc` puts everything back as it was.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **Read-only `GET`s under `/api/`**, calling in-process the ledger
   reader and the BM25 search behind `draft retrieve`; payloads typed
   through #1276 (#1338; #1261, "Read endpoints").
2. **A route's payload equals the CLI's `--json` output for the same
   input** (#1338's checklist; #1269, the owner's rule of 2026-11-28).
3. **One core executor**, calls in arrival order, a disconnected
   client's result dropped (#1269, points 1 and 5), built by #1337
   (its C).
4. **`retrieval_index.json` is a named cache**: a read that rebuilds it
   stays tier 1, and only the no-write test's exclusion names it (1269
   plan, Q2, decided 2026-12-01; table row 33).
5. **The Corpus list is virtualised**, its rows container-queried, and
   `↑ ↓ Home End Enter` move and open (#1261, decisions 3 and 12, and
   the shortcut table).
6. **Search (S1)**: one top-bar box; the Corpus list filters, Paper and
   Agent highlight; a count on each pane header, on the tabs below
   900px; `F3` / `Shift+F3`, or `Enter` / `Shift+Enter` in the box,
   step through matches; `Esc` clears and restores the list (#1261,
   S1; #1338).
7. **Modifier keys only**; no single-character shortcut; `Cmd` for
   `Ctrl` on macOS (#1261, S2 and the table).
8. **Four states** asserted in the smoke test; initial JS at most
   150 KB gzipped (#1338; #1261, decision 11).
9. **Every WA-1 PR is a PATCH**; the MINOR goes on the PR that closes
   \#1261 (#1261, owner 2026-12-01).

## A. What the core gives today, and three additive fields

**The ledger.** `build_ledger` (`core/corpus/ledger_view.py:94-130`)
opens the ledger with `ledger.read_connection()`, which never creates a
file (`ledger.py:147-169`), and returns one of five views: `summary`
(totals and a count per status), `item`, `items` (every row, or those
of one status or collection), `collections` and `no_ledger`. A missing
or stale ledger is the `no_ledger` view, not a refusal
(`ledger_view.py:112-113`). The collection filter resolves a slug or
display path in the core (`collection_filter.py:18-40`) and refuses an
unknown or ambiguous one with `UsageRefused`
(`ledger_view.py:158-161`).

**The BM25 search.** `build_retrieve_search`
(`core/draft/retrieve.py:213-257`) refuses a missing ledger first
(`_announced`, line 112), ranks only parsed rows
(`retrieval.py:243-246`), scores a paper only when it holds a query
term (`retrieval_scoring.py:126`), and cuts one snippet per paper from
the text it ranked (`retrieval.py:256-266`). It writes
`content/retrieval_index.json` only when a fingerprint changed
(`retrieval_cache.py:84-85`; `config.py:116`), and writes a dossier row
only with `log`, which no route passes.

**What the pane cannot get from them**, and the change for each. Each
is a new key in an existing `--json` document; no text output changes,
so the MAJOR rule for an output format (DEVELOPER-AGENTS.md,
"Versioning and releases") is not reached, and #1276's approved rule
counts an added field as not breaking.

| Need | Today | Change |
| --- | --- | --- |
| a title per row | `LedgerRow` has no title (`ledger_view.py:46-56`), though `items.title` exists (`ledger.py:43`) | `LedgerRow` gains `title: str \| None`, set in `_row` (`ledger_view.py:138-141`); `ROW_FIELDS`, which the text renderer walks (`cli/corpus/ledger.py:89-94`), is unchanged |
| the collections, as data | `--collections` returns preformatted `lines` (`bib_collections.py:147-166`) | `LedgerCollections` gains `collections: list[CollectionEntry]`, each `{slug, display, papers}`; `report` is rebuilt on a new `bib_collections.entries(rows, names)`, so `lines` is unchanged |
| the words to mark | the ranked terms stay inside the core (`retrieval.py:239`) | `RetrieveSearchPayload` gains `terms: list[str]`, `query_terms(query)[0]`: the typed words and those acronym expansion and spelling correction added (`retrieval.py:95-98`) |

**Options considered.** For each need, a webapp-only route was
rejected: it has no CLI equivalent, so decision 2 could not hold. For
the collections, the page parsing `lines` was rejected: it computes
from a terminal's column layout. For the words, the page tokenizing the
query was rejected: a second copy of `_tokens.INDEX` (`_tokens.py:59`)
in TypeScript that misses the words the core adds, so a paper listed
for `DT` would show no mark. The added keys serve the CLI's JSON
readers too.

**One matching rule, written once in each language.** `_windows`
builds its word pattern inline (`retrieval.py:132`): a term not
preceded or followed by `[a-z0-9]`, on lower-cased text. S1 moves it to
`retrieval.term_pattern(term)`, used by `_windows` unchanged. The page's
`search/matches.ts` applies the same rule. A shared case file,
`tests/fixtures/search_match_cases.json` (text, terms, expected spans),
is read by a pytest test of `term_pattern` and a vitest test of
`matches.ts`, so the two cannot drift silently.

## B. The routes and their payloads

`chitragupta/webapp/corpus.py` registers both, with `add_api_route`
beside `/api/status` (`_app.py:23`), so the route census
(`tests/webapp/test_webapp_app.py:83-92`) proves each refuses a request
without the token. Each builds its arguments by hand from validated
query parameters (#1269, "Arguments are built by hand") and awaits
\#1337's `_executor.call`. The path is the CLI's layer and verb, a
convention #1269 can keep for every tier-1 route.

```text
GET /api/corpus/ledger
    ?list=true &status=<s> &collection=<c> &citekey=<k> &collections=true
    200 LedgerPayload             (every view, no_ledger included)
    400 usage                     (a collection naming none or several)
    503 unreadable_ledger

GET /api/draft/retrieve/search
    ?q=<query> &k=<n> &chars=<n> &collection=<c>
    200 RetrieveSearchPayload
    400 usage, 409 no_ledger or stale_ledger, 503 unreadable_ledger
```

**Arguments.**

- The ledger route mirrors the CLI's five options one to one, and
  passes them to `build_ledger` as the CLI does
  (`cli/corpus/ledger.py:62-73`); the builder's own precedence decides
  the view. `list` is declared with `Query(alias="list")`. Strings are
  bounded to 512 characters; `status` is not checked against
  `STATUSES`, because the CLI does not check it either.
- The search route takes `q` (1 to 512 characters), `k` (1 to 10,000,
  default 5), `chars` (1 to 2,000, default 500) and `collection`. It
  never accepts `unit`, `y_prev`, `log` or `origin`: `log` is a tier-4
  mode (table row 34), and the others are not used by the page. Passing
  none of them is how this route keeps a write mode out; #1269's
  scope-guard wiring for routes is #1269's.
- A missing or out-of-bounds parameter is FastAPI's `422`, before the
  core is called.

**Payloads.** The builders are `results.command`-wrapped
(`ledger_view.py:94`; `retrieve.py:213`), so each payload carries the
envelope and `notes`, and a refusal carries its envelope; #1337's
handler returns `refusal_document(exc)` for those (its C). The route
returns exactly what the builder returned: no field added, dropped or
renamed in `webapp/`. The `retrieve_shown` event the builder emits
(`retrieve.py:245`) reaches the default sink, which drops it
(`events.py:29-36`). The query text travels in the URL, which nothing
logs: the server runs with `access_log=False` (`_server.py:52`).

**Equal to the CLI.** The parity test (I) compares `response.json()`
with `json.loads` of the CLI's stdout for the same arguments, status
codes with exit codes, and refusal documents with the CLI's `--json`
refusals. The envelope's `command` is built from the bound arguments
(`results.py:82-84`), so a route that passed an argument the CLI would
not shows up as a different `command`.

## C. The filters

**Status.** Options are the statuses in the summary's `counts`
(`ledger_view.py:194`), each shown with its count, hiding those at
zero, plus All. Words come from `corpus/labels.ts`, a pure display
table, as #1337's `paper/labels.ts` is: Parsed, No PDF, Not yet
parsed, Parse failed. The page never decides a status; it sends one.

**Collection.** A combobox (Reka's `Combobox`, a sixth shadcn-vue
component, added in S3) over `collections` from `?collections=true`,
fetched on first open. Each option shows the display path and its
paper count; the value sent is the slug. With no collection recorded,
the control is `aria-disabled` and its tooltip gives the first of the
core's `lines` ("No collections recorded."), not words of the page's
own.

**Filtering happens on the server**: a change of either filter requests
`?list=true&status=…&collection=…`, so the list is the CLI's list.
Filtering or counting rows in the page was rejected as the domain
computation #1274 keeps out of the browser. The count reads "638
papers", or "212 of 638 papers": the list's length and `total`.

**While a search is active** (D), the collection filter is passed to
the search as `collection`, and the status filter is `aria-disabled`
on Parsed with the tooltip "Search covers parsed papers only", because
the ranking reads parsed rows alone. Clearing the search restores both.

Filters live in the `corpus` store for the tab's life, not in
`localStorage` or the route; #1342's explorer owns a linkable query.

## D. Search semantics

**One query, one request.** The search box sends `q` to the search
route with `k` set to the summary's `counts.parsed` (at least 1), so
every paper with a positive score is returned and the list is a filter,
not a top-five; and `chars=300` for the row's snippet. Fact C2 measures
the cost and names the fallback.

**What a match is, in each pane.**

| Pane | Matches | Count shown |
| --- | --- | --- |
| Corpus | the payload's `results`, in rank order; each row shows its snippet with the terms marked | "12 papers match" |
| Paper | each occurrence of a term in the open paper's passages, over the whole payload, rendered or not | "14 matches" |
| Agent | each occurrence in the conversation's text items, command subjects, results and refusal messages | "3 matches" |

A term matches by the rule in A, so "co" marks "co-simulation" but not
"control", exactly as the index counted it. Terms are whole
`[a-z0-9]+` words, so two terms never overlap. A query whose words are
all dropped (one character, or stopwords) returns no results and the
core's note "too short to search on (dropped): …"; the page shows the
notes under the Corpus count, and marks nothing.

**Typing.** A request goes 250 ms after the last keystroke.
`search/schedule.ts` keeps at most one request in flight per tab: a
query typed while one runs replaces any waiting query and is sent when
the running one returns. This bounds what one tab adds to the single
executor's queue, which matters because an aborted `fetch` does not
stop a core call (#1269, point 5). A result for a query that is no
longer the box's text is dropped.

**Stepping.** `F3` and `Shift+F3` anywhere, or `Enter` and
`Shift+Enter` in the box, go to the next or previous match of the
*step pane*: the pane that last held focus, kept from a `focusin` on
each pane host, and the Paper pane until one has. Order is passage or
item order, then offset; stepping wraps.

- **Paper:** from the box, `scrollToPassage(i)` (#1337 D), so focus
  stays in the box for the next `Enter`; from inside the pane,
  `focusPassage(i)`. The current mark has `aria-current="true"` and
  its own colour.
- **Agent:** scrolls the item into view, opening a collapsed command
  item when the match is in its output.
- **Corpus:** moves the active row to the next result and scrolls to
  it; it does not open the paper (F).
- A polite live region in the search landmark says "Match 3 of 14 in
  the paper", or "No match in the conversation".

**Counts on screen.** Each pane header shows its count beside the
heading. On medium, the Corpus drawer's button carries the Corpus
count. On narrow, each tab trigger carries its count ("Paper 14"),
with the accessible name "Paper, 14 matches". One polite live region
summarises after each result: "12 papers match. 14 matches in the
paper. 3 in the conversation." Counts are display of what the payload
and the matching rule give; the page ranks nothing.

**`Esc`.** #1336's handler gains a chain, `keys/escape.ts`, a pure
function from the page's state to one action, tried in order:

1. a dialog or sheet is open: close it (#1336, unchanged);
2. focus is in the search box and it holds text: clear the search;
   focus stays in the box;
3. focus is in the search box and it is empty: leave it, returning
   focus to the element that held it before `Ctrl+K`, or to the step
   pane;
4. focus is in another text box: leave it for its pane (#1336,
   unchanged);
5. a search is active: clear it;
6. nothing.

So `Esc` to leave the prompt box never clears a search, and a second
`Esc` does. #1342 inserts its R1 step ("← Results") into the same chain
rather than adding a listener.

**Clearing restores the list.** When a query goes from empty to
non-empty, the `corpus` store snapshots the unfiltered list's active
row and `scrollTop`. Clearing, by `Esc` or by deleting the text, drops
the results and the terms, removes every mark and count, and puts back
the ledger rows (still in the store, so no request), the snapshot's
scroll position and active row, and both filters. The open paper
stays open where it was: "restores the list" is about the list.

## E. `Ctrl+K` and `/`

\#1261's S1 said the search opens with "Ctrl K or `/`", and #1338
repeated it; S2, the shortcut table and #1261's checklist say there is
no single-character shortcut.

- **(a)** Bind `Ctrl+K` (`Cmd+K` on macOS) only.
- **(b)** Also bind `/` outside text boxes, as GitHub does: a
  single-character shortcut, which fails the checklist item and needs
  WCAG 2.1.4's off switch, which #1261 chose not to need.
- **(c)** (b) with that off switch: a setting, its storage and its
  tests, for a second way to reach a box one chord already reaches.

**Chosen: (a).** S2 is the rule, the table lists only `Ctrl+K`, and
the checklist tests for the absence of single-character shortcuts; the
`/` in S1 is a phrase in a sentence that no table or checklist item
repeats. The search box shows the hint "Ctrl K" ("⌘ K" on macOS) and
carries `aria-keyshortcuts`. The owner confirmed it and struck "or
`/`" from #1261 and #1338 (Q1).

**Binding.** `keys/shortcuts.ts` gains the rows #1336 showed as "Not
yet available in the webapp": `Ctrl+K` (focus the search box; on
narrow, expand it first; on medium, close the Corpus drawer first, so
focus can leave the sheet), `F3` and `Shift+F3`. `Enter` and
`Shift+Enter` are the box's own `keydown`, not table rows. `Ctrl+K`
does nothing while a modal dialog is open.

## F. The Corpus pane

**Components**, under `frontend/src/corpus/`, each inside ESLint's C1
and C2 limits (`eslint.config.js:18-19`):

| Path | Holds |
| --- | --- |
| `panes/CorpusPane.vue` | replaces #1336's placeholder: header, filters, list, states |
| `corpus/CorpusHeader.vue` | heading, count, notes under the count while searching |
| `corpus/StatusFilter.vue`, `CollectionFilter.vue` | C's two controls |
| `corpus/CorpusList.vue` | the virtualised listbox |
| `corpus/CorpusRow.vue` | one row; container queries |
| `corpus/rows.ts` | pure: a ledger row or a search hit as one display row |
| `corpus/labels.ts`, `estimate.ts` | pure: status words; a row's estimated height |
| `api/corpus.ts` | `getLedger(params)`, `searchCorpus(params)`, through #1336's `request`, each checked by its generated validator |
| `stores/corpus.ts` | summary, rows, collections, filters, state, active row, `scrollTop`, the snapshot |

**The list.** `@tanstack/vue-virtual`, as #1337 pinned it (its F), with
the pane's own scroll element, `measureElement` on each row and an
estimate from `estimate.ts`.

- **Pattern:** `role="listbox"` labelled "Papers", rows
  `role="option"` with `aria-setsize` and `aria-posinset`. The listbox
  holds focus and points at the active row with
  `aria-activedescendant`. A `rangeExtractor` keeps the active row and
  the open paper's row rendered, so the reference never names a removed
  node. A row holds no control, which a listbox option may not.
- **Keys:** `↑ ↓` move the active row, `Home End` to the first or
  last, `Enter` opens it. The logic is #1337's pure `paper/roving.ts`,
  moved to `lib/roving.ts` and shared by both lists.
- **Opening** is `Enter`, a click or a tap, never a move of the active
  row: each open fetches up to 3 MB on the single executor (#1337 F),
  and arrowing through ten rows must not queue ten papers. It routes to
  `/#/paper/<key>` with #1336's `pane` query kept. When #1342 moves this
  screen to `/#/workspace` and points `/#/paper/<key>` at its R1 screen,
  the link becomes `/#/workspace/<key>` (1342 A), and #1343 replaces it
  with an `openPaper` prop when the workspace retires (1343 plan, "The
  workspace retires"). On wide, focus stays in the list; on medium the
  drawer closes and focus goes to the reader; on narrow the Paper tab
  becomes active and focus goes to the reader.
- The open paper's row has `aria-current="true"`.

**A row**, container-queried on the pane's width:

- at 320px of pane and wider, one line: citekey, title, year, a status
  badge;
- narrower, two lines: the title, then citekey · year · status;
- while searching, a third block: the snippet, marked, clamped to three
  lines with `line-clamp`; status is not shown, since every hit is
  parsed.

A `null` title shows the citekey alone. Text is text: no `v-html`
(#1336's ESLint rule).

**Where the data comes from.** On first mount, the summary (no
parameters) and the list (`?list=true`) in that order; the summary
gives the status counts, `total` and `counts.parsed` for D's `k`.

## G. The states

| State | When | Corpus pane shows |
| --- | --- | --- |
| loading | a ledger request in flight with nothing cached | "Loading the corpus…", the list `aria-busy` |
| ready | rows | the list |
| no ledger | the `no_ledger` view | the payload's `message`, the core's own words, which say to run `corpus sync` |
| empty ledger | `total` is 0 | "The ledger has no papers yet." with the same sync command the CLI prints |
| empty list | a filter leaves no row | "No paper with this status." or "No paper in this collection.", and Clear filters |
| no match | a search returns no results | "No paper matches “<query>”.", and the core's notes |
| error | a refusal, or a payload the validator rejects | `refusal.message`, or "The server sent a list this page cannot read"; Try again |
| offline | `client.ts`'s "no answer", or `connection.link` is `offline` | the cached list under "The server is not answering; this list was loaded earlier", or "The corpus cannot load while the server is not answering" |

**The search box.** While a request runs, the box is `aria-busy` and
the list keeps the previous result, dimmed. A refusal shows in the
Corpus pane. Offline, the box says "Search needs the server", and the
last marks stay. A `missing_parsed` above zero adds a line under the
count: "N parsed papers have no text on disk and were ranked on their
title alone."

From offline, both stores retry when `connection.link` returns to
`connected` (#1336 B, C), with no timer of their own, as #1337's does.

## H. Marks in the Paper and Agent panes

**One component.** `search/MarkedText.vue` takes `text` and `spans`
(`[start, end]` pairs) and renders text segments and `<mark>`
elements with `v-for`; no `v-html`, no inline style. #1337's
`PassageText.vue` renders through it, as that plan left room for, and
\#1336's `ConversationItem.vue` does the same for its text. Both take
their spans from the `search` store.

**Rejected:** the CSS Custom Highlight API, which marks `Range`s
without touching the DOM: jsdom lacks it, so vitest could not reach it,
and a highlight is invisible to assistive technology.

**Where spans are computed.** The `search` store holds `query`,
`terms`, `state`, `problem`, the payload, `stepPane` and the current
match per pane, with `type`, `clear`, `retry` and `step`. Its getters
compute the Paper's spans per passage from the `paper` store's
entry for the open citekey (#1337 D), memoised on the citekey and the
terms; the Agent's spans per item from the `agent` store's `items`
(#1336 B), memoised per item on its text length, so a streaming delta
recomputes one item, not the conversation. Fact C3 measures both.

**Marks and the virtualised reader.** Spans exist for every passage;
only rendered passages render their marks. Stepping to a match in an
unrendered passage scrolls to it first (#1337's `scrollToPassage`),
then the mark exists.

**Colour.** `tokens.css` gains `--mark` and `--mark-current`, defined
for both themes with `light-dark()` like the other tokens; `axe` checks
their contrast with a search active (fact C6).

## I. Parity, staleness and the no-write tests

All in `tests/webapp/test_webapp_corpus.py`, on #1337's seeded project
with the sample project's five keys
(`docs/examples/sample-project/papers/bibliography.bib`). #1269 may
move them under its `tests/feature-parity/` with the rest.

- **Parity.** For each input, the route's status and JSON against a
  subprocess `python -m chitragupta.corpus ledger … --json` or
  `python -m chitragupta.draft retrieve search … --json` run in the
  project: the summary; `--list`; `--status parsed`; `--status
  parse_failed`; `--collection` by slug and by display path; an unknown
  collection (400 against exit 2, both documents compared);
  `--collections`; `--citekey` present and absent; no ledger. For the
  search: a title word (`synchronisation`), an acronym the sample's
  `acronyms.toml` expands, a misspelling the corrector fixes, a
  stopwords-only query, a query with a collection, an unknown
  collection, no ledger.
- **Staleness** (#1269, point 3, for the two builders this issue makes
  long-lived): search, change one parsed text file and one row's
  status, search and list again; each answer still equals the CLI's
  for the corpus as it is then.
- **The executor:** a patched builder records
  `threading.current_thread()`; both routes run on `chitragupta-core`.
- **No write, ledger route:** #1337's `tree_state` before and after
  every ledger input above; the states compared whole, with no
  exclusion.
- **No write, warm search:** after one search has built the cache, the
  state is taken, every search input runs, and the state is compared
  whole: a fresh cache is never rewritten.
- **The cold search:** from a project with no
  `retrieval_index.json`, the only differences are that file and the
  `content/` directory's own mtime. Nothing else, and no temporary file
  left behind.

## Facts to measure first

No harness fact: nothing here starts or talks to an agent. These are
corpus, browser and library facts, each measured in the slice that
first relies on it and recorded in the PR and in
`frontend/e2e/README.md` (#1336 S6).

| # | Fact | How |
| --- | --- | --- |
| C1 | the ledger list's route time and bytes at 638 rows | the owner's working corpus; recorded, with a budget from the first run |
| C2 | search time cold and warm, and bytes, with `k` = every parsed paper and `chars=300` | ten recorded queries on the owner's corpus, the 90th percentile of warm runs; budget 1 s. Over it, the page asks for `k=100` and the count reads "the 100 best matches" |
| C3 | marking time: the largest paper (20,297 passages, 3.1 MB) for three terms, and one streamed delta in a 200-item conversation | vitest on generated fixtures, timed; budgets 50 ms and 2 ms |
| C4 | `Ctrl+K`, `Cmd+K`, `F3` and `Shift+F3` reach the capture listener in a focused text box, and `preventDefault` stops the browser's own action | the smoke test in Chrome; Firefox with #1336 S6; Safari in the written check (#1336 Q1 (a)) |
| C5 | `Esc` in an `<input type="search">` does not also clear it natively before the chain runs | smoke test in Chrome and Firefox; if it does, the box is `type="text"` inside the `search` landmark |
| C6 | `axe` on the listbox with `aria-activedescendant`, and on the marks' contrast, in both themes | the smoke test, as #1336 L runs it |
| C7 | the initial JS of each slice | `npm run size` (#1336 K) |

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, every local check run,
and the docs each touches swept. S1 needs only #1276; S2 needs #1337
S2 (the executor, the handler, `_tree.py`); S3 to S5 need #1337 S3.

### S1. The three fields and the shared matching rule

- **Scope and files:** `core/corpus/ledger_view.py` (`title`,
  `CollectionEntry`, `collections`); `core/corpus/bib_collections.py`
  (`entries`, `report` on it); `core/draft/retrieve.py` (`terms`;
  `_announced` returns the terms with `expanded`);
  `core/draft/retrieval.py` (`term_pattern`, used by `_windows`);
  `tests/fixtures/search_match_cases.json`; #1276's regenerated schemas
  and TypeScript; `docs/CLI.md`'s JSON rows for the two commands.
- **Tests first:** `tests/core/corpus/test_ledger_view.py`: each row
  carries `title`, `None` for a `NULL`; the collections view's entries
  for nested, empty and named collections, and `[]` with none;
  `tests/core/corpus/test_bib_collections.py`: `report`'s lines are
  unchanged for every existing case. `test_ledger_cli.py`: the text
  of `--list` and `--collections` is byte for byte what it was.
  `tests/core/draft/test_retrieve.py`: `terms` for a plain query, an
  acronym, a correction, a stopwords-only query and `--unit passage`.
  `test_retrieval.py`: `term_pattern` against every case in the shared
  file; `_windows`' existing tests unchanged.
- **Done:** the core half of "A test shows each route's payload equals
  the CLI's `--json` output": the payloads hold what the page needs.
- **Built on 2026-12-02**, on the issue branch (no version bump: the
  issue lands as one PR). Where it differs from A, and what S2 to S5
  rely on:
  - **`CollectionEntry` lives in `bib_collections.py`**, beside
    `entries`, which returns it; `ledger_view.py` imports it, so the
    corpus layer has no import cycle. The schema names it
    `CollectionEntry` in `corpus/ledger.schema.json`'s `$defs`.
  - **`report` takes the entries, not the rows**: `report(found)`, so
    the collections view computes the counts once and `lines` and
    `collections` cannot disagree. Its lines are byte for byte what they
    were (a literal test, and the CLI's `--collections` text pinned).
  - **`title` is the row's second key**, after `citekey`, and is read
    directly: every ledger schema has the column. `ROW_FIELDS` is
    unchanged, so `--list` and `--citekey` print no title.
  - **`terms` is the payload's key after `query`.** It is
    `query_terms(query)[0]`, returned by `_announced` beside
    `expanded`; `--y-prev`'s context adds none, and `--unit passage`
    names the same terms. `evidence` ignores them.
  - **`term_pattern(term)`** is in `retrieval.py`, with the lookaround
    comment moved onto it; `_windows` builds its patterns through it, so
    its registered C1 count (27) is unchanged.
  - **The shared case file** is
    `tests/fixtures/search_match_cases.json`: a list of `name`, `text`,
    `terms` and `spans`, each span a `[start, end]` pair into the
    lower-cased text, all terms' spans sorted together. The Kelvin sign
    lowers to `k` in both languages. A dotted capital I lowers to two
    characters in both, so that case's spans are one character later
    than the text's; its `note` records the limit for S5's
    `matches.ts`, which must read the same file.
  - **`retrieve.py` is at 250 code lines**, the C2 ceiling: a later
    change to it must take lines out first.
  - **No CHANGELOG file exists**; the three keys are named in
    `docs/CLI.md`'s structured-output notes, and the PR body will name
    them too.

### S2. The routes, parity and the no-write tests

- **Scope and files:** `webapp/corpus.py`; `webapp/_app.py` (two
  `add_api_route` lines); `tests/webapp/test_webapp_corpus.py`;
  `docs/SECURITY.md`, "Local webapp", one line: the corpus routes read
  the ledger read-only, and search rebuilds only the named cache.
- **Tests first:** section I in full; each refusal's status and
  `refusal.message`; `422` for a missing `q`, a `k` of 0 and a 513
  character `collection`; the census now covering both routes; a
  search sent with `log=`, `unit=` and `y_prev=` behaves as one without
  them: the envelope's `command` names none, and no dossier is written.
- **Done:** "A test shows each route's payload equals the CLI's
  `--json` output for the same input".
- **Built on 2026-12-02**, on the issue branch. Where it differs from B
  and I, and what S3 to S5 rely on:
  - **`corpus.add(app)`**, as `paper.add(app)` does, registers both
    routes; `_app.py` gains that one call and the import. The bounds are
    `corpus.MAX_TEXT` (512, every string and `q`), `MAX_K` (10,000) and
    `MAX_CHARS` (2,000). `list` is `Query(alias="list")` on
    `list_all`; a value FastAPI cannot read as a bool is 422.
  - **Unknown query parameters are dropped by FastAPI**, so `log`,
    `unit`, `y_prev` and `origin` change nothing: the test sends all four
    with a real draft to log to, and the body equals the plain search's.
  - **Refusals are the CLI's enveloped documents** (`refusal.schema.json`),
    not `api/refusal`: both builders are `results.command`-wrapped. S3's
    `Refusal` reads `refusal.message` from either, as #1337 S3 built it.
  - **Status codes and exit codes**: 200 is exit 0, except an absent
    `citekey`, which the CLI exits 1 for (`ledger_verdict`) and the route
    answers 200 with `row: null`; 400 is 2; 409 is 1; 503 is exit 3 on
    the ledger route and exit 1 on the search, because only
    `build_ledger` sets `EXIT_UNREADABLE`. Both are the CLI's own codes.
    **Changed in S3** (owner, 2026-12-02): 503 is exit 3 on both.
  - **A stale ledger** is the `no_ledger` view on the ledger route (200)
    and `stale_ledger` (409) on the search, as in the CLI.
  - **The parity project** is the test's `tmp_path` with the
    checkout's `config.toml` copied in, the sample's `acronyms.toml` in
    `content/`, and acronym expansion and spelling correction on in both
    the server and the CLI (`RETRIEVAL_*` environment variables), so
    `DT` expands and `digtial` is corrected to `digital`. The CLI runs as
    `python -m` with `CHITRAGUPTA_PROJECT` and `BIB_FILE` set, no stdin
    and a 120 s timeout.
  - **The seed** is `_papers.write`, not `seed`: `seed` patches
    `subprocess.run` globally for the stand-in `pdftotext`, which would
    break the CLI subprocess. `_papers.write_collections()` adds
    `twins` (Digital Twins) to `sample_dt_overview_2024` and
    `twins.operations` (Operations) to `sample_dt_sync_2023` and
    `sample_dt_factory_2022`; S3's seed script should call it.
  - **The absent key** is `sample_dt_factory_2022` in a project seeded
    with `sample_dt_overview_2024` alone, as #1337 S2 did, since every
    sample key is seeded in the five-paper project.
  - **The no-write tests freeze the tree before the warm search too**:
    freezing rewrites every parsed file's mtime, which is in the cache's
    fingerprint, so a cache built before the freeze is rebuilt by the
    next search. The cold search adds `content/retrieval_index.json`
    and moves only `content/`'s mtime.
  - **Shared test helpers**, which `test_duplicate_helper_scan.py`
    required: the `client` fixture, with `PORT`, `TOKEN` and `AUTH`, is
    in `tests/webapp/conftest.py`, and `freeze(root)` (with `PAST`) in
    `tests/webapp/_tree.py`; the paper and corpus route tests use both.
  - **Found, not fixed:** a ledger damaged past its header (readable
    header, malformed page) makes `draft retrieve search` raise a bare
    `sqlite3.DatabaseError` from `ledger.all_items` inside `rank`, which
    the route answers as a 500 and the CLI as a traceback; `build_ledger`
    wraps the same error as `unreadable_ledger`. The 503 tests use a
    ledger that is not a database at all, which both builders refuse.
    **Fixed in S3** (owner, 2026-12-02).

### S3. The Corpus pane, its filters and its list

- **Scope and files:** F's components, `api/corpus.ts`,
  `stores/corpus.ts`; `lib/roving.ts` (moved from `paper/`); Combobox;
  `tokens.css` for the badges. The seed script #1337 added
  (`tests/webapp/seed_reader_project.py`) gains collections for three
  rows, and records `sample_std_interop_2021` as `parse_failed`, a
  status `ledger_view.py:17` knows, where #1337's plan wrote `failed`;
  its reader test then reads "status is parse_failed".
- **Tests first (vitest):** `rows.ts` for a ledger row, a hit and a
  `null` title; `labels.ts` for every status; `estimate.ts` at both
  widths; the store's requests for each filter change and each state of
  G; the listbox's keys at both ends, with `aria-activedescendant` on a
  rendered row after `End` on 5,000 rows; `Enter` and a click route to
  the paper, a move does not; focus after opening on each tier; the
  collection control disabled with the core's line when there are none;
  no text, `aria-label` or tooltip naming an issue or a PR.
- **Tests first (smoke):** the five rows with titles at 1440px; status
  and collection filters change the list and its count; `Enter` opens
  `sample_dt_overview_2024` in the Paper pane; at 1024px the drawer
  closes on open; at 375px the Paper tab becomes active; loading (held
  response), error (the ledger overwritten with garbage, then Try
  again after restoring it), no ledger (the file removed), empty list,
  offline (server stopped); C1 recorded; C6 for the list; no horizontal
  scroll at 375px.
- **Done:** "The Corpus pane lists and filters the ledger; the list is
  virtualised"; the Corpus half of the states item.
- **Built on 2026-12-02**, on the issue branch (no version bump).
  Where it differs from C, F and G, and what S4 and S5 rely on:
  - **Two owner decisions came first** (2026-12-02), each its own
    commit. `ledger.unreadable_refused()`, a context manager that is
    also a decorator, turns any `sqlite3.Error` inside it into
    `UnreadableLedger` and gives every such refusal exit 3
    (`EXIT_UNREADABLE`). `build_retrieve_search` is wrapped in it, so a
    damaged page past the header is the refusal (route 503, no
    traceback), and `draft retrieve search` exits 3 on an unreadable
    ledger, as `corpus ledger` does; `build_ledger` uses the same
    wrapper instead of its own `except`. `docs/CLI.md` says so.
    `draft retrieve evidence` still exits 1: the decision named search,
    and `retrieve.py` sits at the C2 ceiling (one dead line went to make
    room for the decorator).
  - **`lib/roving.ts` and `api/problems.ts`.** `paper/roving.ts` moved to
    `lib/`, and `paper/problems.ts` became `loadProblem(error, noun)`,
    whose words name a "paper" or a "list"; the Paper pane passes
    "paper", so its words are unchanged.
  - **The store** (`stores/corpus.ts`) asks for the summary, then
    `?list=true` with the filters, and drops an answer a later request
    overtook (one counter for every request). `view` is one of loading,
    ready, no_ledger, empty_ledger, empty_list, error, offline;
    `isStale` is the "loaded earlier" notice. `count` is
    `countLine(rows, total)`; `statuses` the summary's nonzero counts,
    in the server's order. The active row and `scrollTop` reset on a
    filter change. **No snapshot yet**: S4 adds it.
  - **The collections load after the list**, not on first open of the
    combobox: the disabled state with the core's line must be known
    before a person reaches the control. A failed load leaves them
    unknown, and opening the combobox asks again. They are not asked for
    when the list failed.
  - **The status filter is a native `<select>`** labelled "Status", its
    options "All (5)", then "Parsed (4)" and the rest. A sixth Reka
    control was not needed for five fixed choices; S4's disabled state
    with a tooltip needs a wrapper around it.
  - **The collection combobox** is shadcn-vue's new-york-v4 copy, seven
    of its files; `ComboboxInput` drops the registry's command-palette
    wrapper (a search icon and a bottom border), and `bg-popover`
    became `bg-background`, since no `--popover` token exists. "All
    collections" is the item `all collections`, which no slug path can
    be (it holds a space). With none recorded the control is
    `UnavailableButton` with the core's first line as its tooltip.
  - **The list and the combobox load once there is a list to show**
    (`defineAsyncComponent`), as the reader does: with both in the
    initial JS it was 145,735 bytes gzipped (the combobox 21 KB,
    `@tanstack/vue-virtual` 10 KB). Now 113,185 (C7), up 9.4 KB from
    #1337, mostly the ledger's generated validator. `searchCorpus` is in
    `api/corpus.ts` but tree-shaken until S4 imports it; its validator
    is 3.3 KB gzipped, so S4 has about 37 KB of headroom.
  - **The row's container** is the list's scroller (`@container` on it),
    not the pane, so the estimate and the query read the same width;
    `WIDE` is 320px in both. The words of a row are separated by real
    spaces between its spans, since a listbox option's name is its
    text; the title comes first in the DOM and moves after the key at
    320px and wider.
  - **Active and open rows.** The active row has `aria-selected="true"`
    and an outline while the listbox has keyboard focus; the open
    paper's row has `aria-current="true"` and the left border the
    selected passage uses (not `bg-accent`, which failed contrast in
    #1337). `rangeExtractor` keeps both rendered.
  - **Opening** pushes `/paper/<key>` with the route's query, `pane=paper`
    on narrow; on medium and narrow, after a frame, it closes the drawer
    and focuses the Paper pane. On wide, focus stays in the list.
  - **The no-ledger and error words keep the core's line breaks**
    (`whitespace-pre-line` on the status region).
  - **The seed** (`seed_reader_project.py`) calls
    `_papers.write_collections()`. `sample_std_interop_2021` was already
    `parse_failed`. The stand-in `pdftotext` makes
    `sample_ml_anomaly_2023` parsed, so the e2e project has four parsed
    papers, not three.
  - **The e2e harness** returns `project`, so a test can damage or
    remove the ledger. `e2e/corpus.test.ts` holds the loading state with
    a second page whose `fetch` is wrapped before the app loads, since
    the store loads once on mount.
  - **The 5,000-row vitest test repeats the five sample rows**, never a
    made-up key; jsdom's `offsetHeight` is stubbed there, since a
    measured height of 0 renders every row.
  - **C1 is not measured**: the owner's 638-row corpus is not on this
    host, and the sample project holds five papers. **C6 holds** in
    Chrome and Firefox.
  - **For S4:** `useCorpusStore().rows` holds the ledger rows by
    citekey order, for `fromHit(hit, row)`'s year; `CorpusList` takes
    `rows: DisplayRow[]`, so the pane passes hits while searching; the
    `Ctrl+K` row is still pending; `api/corpus.ts`'s `searchCorpus` is
    tested. The status `<select>` needs its `aria-disabled` and tooltip.

### S4. The search box and the Corpus filter

- **Scope and files:** `shell/SearchBox.vue` in `TopBar.vue`, between
  the project name and the draft selector, inside a `role="search"`
  landmark; on narrow, a search button that expands it
  over the top bar; `stores/search.ts` (query, request, result, terms,
  state); `search/schedule.ts`; `keys/escape.ts`; the `Ctrl+K` row; the
  corpus store's snapshot and restore; the status filter's search mode;
  the Corpus count and notes while searching.
- **Tests first (vitest):** `schedule.ts`: one request in flight, the
  latest waiting query sent next, a stale result dropped; the 250 ms
  debounce with fake timers; `escape.ts` for each of its six cases;
  `Ctrl+K` and `Cmd+K` focus the box from a text box, expand it on
  narrow, close the drawer on medium, do nothing under a modal; the
  snapshot taken on the first character and restored on `Esc` and on
  deleting the text; the search request carries
  `k` from `counts.parsed` and the collection filter; the status filter
  disabled with its tooltip while searching.
- **Tests first (smoke):** typing `synchronisation` narrows the list to
  the matching papers with marked snippets; `Esc` restores the five
  rows, the earlier scroll position and the active row; `Esc` in the
  prompt box leaves it and a second `Esc` clears the search; no match;
  a refused search; C2 and C5 recorded; C4 for `Ctrl+K`.
- **Done:** "One search bar filters the Corpus list … `Esc` clears it
  and restores the list".
- **Built on 2026-12-03**, on the issue branch (no version bump).
  Where it differs from C, D, E and G, and what S5 relies on:
  - **An owner decision came first** (2026-12-03), its own commit:
    `draft retrieve evidence` is wrapped in `ledger.unreadable_refused()`
    too, so it exits 3 on an unreadable ledger, a damaged page
    included, as `search` and `corpus ledger` do; `docs/CLI.md` says each
    used to exit 1. `retrieve.py` made room by turning `evidence()`'s
    docstring into the comment lines that bind it, the move
    DEVELOPER-AGENTS.md sanctions; it is at 246 code lines. No skill or
    other doc named the old code.
  - **`stores/search.ts` is a setup store**, so each Pinia owns its own
    `schedule`: `query`, `state` (idle, loading, ready, error, offline),
    `problem`, `payload`, and the getters `active` (the box holds more
    than spaces), `busy`, `terms` and `count` ("1 paper matches", "12
    papers match"). `type(text)`, `clear()`, `refresh()` (the collection
    changed; nothing while no search is active) and `retry()`.
  - **`k` is `counts.parsed`, at least 1 and at most 10,000**, the
    route's own bound, so a corpus past it is not refused with a 422.
  - **`search/schedule.ts`** is generic: `schedule(run, deliver,
    current)`. It debounces 250 ms, keeps one request in flight, sends
    only the latest waiting query (never one equal to the query that
    just returned), and delivers an outcome (a value or
    an error) only while its query is still the box's text. `cancel()`
    drops the timer and the waiting query; the running call's result is
    then dropped because the text changed.
  - **The snapshot** is the corpus store's `snapshot`, taken by
    `snapshotList()` on the first character. The list moves to the top
    (`top()`) only when a result arrives, so a search cleared before
    any result changes nothing. `restoreList()` puts back the active row
    and `scrollTop`. A filter change under a search (the collection)
    resets the snapshot's place to the top, since the list it described
    is gone.
  - **The list keeps two measurement caches.** `CorpusList` keys a hit
    as `hit-<index>` in the virtualizer and a ledger row by its index.
    With one cache, the ledger row 0 kept the hit's taller height, and
    when it shrank on `Esc` TanStack moved the scroll by the difference
    (148 px restored as 114 in Chrome). `CorpusList` also scrolls to the
    store's `scrollTop` whenever its rows change, after the render.
  - **The status filter while searching** is an `UnavailableButton`
    reading Parsed, labelled by "Status", with the tooltip "Search
    covers parsed papers only", the pattern the collection control uses
    when none is recorded, rather than a native `<select>` with
    `aria-disabled`, which a person could still change.
  - **The notes and the `missing_parsed` line** show in the Corpus
    pane's status region, under the filters, not in the one-line pane
    header beside the count, so they are announced with the result. The
    core's notes are shown trimmed, `[note]` prefix kept.
  - **A refused search** replaces the list with `refusal.message` and
    Try again (`search.retry()`); offline keeps the last result, and the
    box says "Search needs the server" (also when the connection is
    down before any search). `SearchBox` retries an offline search when
    `connection.link` returns to `connected`.
  - **`shell/SearchBox.vue`** is an `<input type="search">` labelled
    "Search the corpus" in a `role="search"` element, with
    `aria-keyshortcuts` and a `Ctrl K` / `⌘ K` hint hidden while it
    holds text. On narrow it is the Search button; `shell.searchOpen`
    expands it over the top bar with a Close search button (clears and
    collapses); it folds away when focus leaves it empty.
  - **`Ctrl+K`** is the `search` action (`key: "k"`, primary). The
    handler is `composables/useSearchKeys.ts`: it does nothing (and lets
    the key through) while the menu, the new-conversation dialog, the
    shortcut list or Help is open; otherwise it expands the box on
    narrow, closes the Corpus drawer, waits a frame and focuses it. The
    `Esc` row's words now say it also clears the search.
  - **`Esc`** is `keys/escape.ts`'s `escapeStep`, five outcomes for the
    six cases (2 and 5 both clear). Leaving an empty box goes back to
    the element that lost focus to it (`relatedTarget` on its `focus`,
    kept in `search/focus.ts` as a plain element, so a click counts as
    well as `Ctrl+K`; an element inside the search landmark does not
    count), or to the Paper pane, which stands in for the
    step pane until S5 adds it.
  - **C2, C4 and C5** are in `frontend/e2e/README.md`. C2 was measured on
    the sample project only (5.1 ms cold, 1.1 ms warm); the 1 s budget
    on the owner's corpus is still owed. C4 and C5 hold in Chrome and
    Firefox. C7: 114,583 bytes gzipped, up 1,398. The Safari steps gain
    `Cmd+K`; S5 adds `F3`.
  - **For S5:** the step pane does not exist yet: `leaveSearch()` falls
    back to the Paper pane, and should use `stepPane`. `search.terms` is
    the payload's `terms`, `[]` when no result is shown. The pane's
    count is `CorpusHeader`'s; S5 moves the other counts beside it.
    `search/` holds `schedule.ts` and `focus.ts`; `matches.ts` and
    `MarkedText.vue` go there. A known race, not this slice's: the
    Paper pane's "says it again" test in `paper-ask-shell.test.ts`
    failed once in six coverage runs, reading the live region between a
    `settle()` and the `requestAnimationFrame` that fills it.

### S5. Marks, counts and stepping (closes #1338)

- **Scope and files:** `search/matches.ts`, `search/MarkedText.vue`;
  `PassageText.vue` and `ConversationItem.vue` render through it; the
  store's span getters, `stepPane` and `step`; the count in each pane
  header, on the Corpus drawer button and on the narrow tabs; `F3` and
  `Shift+F3` rows; `Enter` and `Shift+Enter` in the box; the live
  regions; `--mark` and `--mark-current`; the fake agent (#1336 L)
  gains a scenario whose reply names `synchronisation`; Safari steps in
  `frontend/e2e/README.md` gain `Ctrl+K` and `F3`.
- **Tests first (vitest):** `matches.ts` against every case in the
  shared file, and for empty terms and empty text; `MarkedText` renders
  marks as elements, never markup, for text holding `<`; Paper spans
  over every passage, rendered or not; Agent spans recomputed for the
  streaming item only (a spy counts calls); stepping order, wrap,
  `aria-current`, `scrollToPassage` from the box and `focusPassage`
  from the pane; opening a collapsed command item; the step pane
  following `focusin`; counts and accessible names on each tier; C3's
  timings.
- **Tests first (smoke):** with `sample_dt_sync_2023` open and the
  fake reply streamed, the search shows a count on all three headers at
  1440px and on the three tabs at 375px; `F3` and `Enter` in the box
  step through the Paper's marks; `Esc` removes every mark and count;
  `axe` in both themes with a search active; C4 for `F3`, C7 recorded.
- **Done:** "… highlights Paper and Agent, with per-pane counts (on the
  tabs below 900px)"; "Initial JS stays at or under 150 KB gzipped";
  the vitest, coverage and citekey items, checked one by one in the PR
  body. The PR closes #1338.
- **Built on 2026-12-03**, on the issue branch (no version bump). Where
  it differs from D, E and H:
  - **`search/matches.ts`** is the core's rule as one regular expression
    over every term, compiled once per set of terms, on lower-cased
    text; it reads every case of the shared file, the dotted capital I
    included, and gives the same spans. `segments` cuts a text into
    plain runs and marks; `collect` keeps a pane's spans per slot and
    every match in slot order; `itemMarker` memoises an item's spans on
    its texts' lengths (a `WeakMap` on the item), so a streamed delta
    matches one item. `itemTexts` names what a search marks in an item:
    a prompt's and a reply's text, a command's subject and output, a
    refusal's subject and message, an error's message; never the page's
    own words ("You allowed this once.", "Stopped").
  - **`search/useMarks.ts`** holds the store's marks, counts, the step
    pane and `step`, spread into `stores/search.ts`'s setup store, so the
    store stays inside C1. The open paper is the `paper` store's new
    `shown`, set by `open` and cleared by the reader's unmount, not the
    route: the store has no router.
  - **Counts.** The Paper and Agent counts are in `PaneSection`'s header,
    after the heading ("14 matches"); the Corpus keeps `CorpusHeader`'s
    "12 papers match". The medium tier's Corpus button and the narrow
    tabs carry `search/CountBadge.vue`: the number shown, hidden from
    assistive technology, and ", 14 matches" in `sr-only` text, so the
    name is "Paper, 14 matches" with no `aria-label` hiding the Agent
    tab's "(waiting for you)". A count of 0 is shown ("0 matches").
  - **One live region**, `search.said`, in the search landmark: the
    summary after each result ("12 papers match. 14 matches in the
    paper. 3 matches in the conversation.", each pane's count in full),
    then each step ("Match 3 of 14 in the paper", "Match 2 of 12 in the
    list", "No match in the conversation"). It is emptied before each
    step, so the same line twice is said twice.
  - **Stepping** is `composables/useStepping.ts`. The step pane follows
    `focusin` on `PaneSection`. The Paper and the Corpus get a
    `search-step` event (`STEP_EVENT`) on the feed or the listbox, as
    Ask agent's is sent; the feed scrolls to the passage from the box and
    focuses it from inside the pane, the listbox moves its active row.
    A frame later the current mark is scrolled into view (`nearest`),
    and a closed `<details>` around it is opened. The Corpus steps from
    its active row, so the first `F3` goes to the second hit. `F3` and
    `Enter` do nothing, and are not taken, while no search is active;
    while the first result is on its way they are taken and do nothing.
  - **The `F3` row** is one row of the table, `shift: "either"`, so
    `F3 / Shift+F3` stays one line of the shortcut list; the handler
    reads `shiftKey` for the direction. No row is pending any more, so
    the `pending` flag and the list's "Not yet available" line are gone.
  - **Leaving an empty box** goes to the step pane (`leaveSearch(pane)`),
    and on to the Paper pane when the step pane cannot take focus: on
    the medium tier the Corpus pane sits in a closed drawer. `Enter`
    while an input method is composing is left to it.
  - **Colours.** `--mark` and `--mark-current` (an amber, with a 1px
    outline as a second cue) are Tailwind colours `bg-mark` and
    `bg-mark-current`; text on both is `--foreground`. `axe` passes in
    both themes at 1440 and 375px (C6).
  - **C3** is in vitest (`search-matches.test.ts`), best of three: 6.6 ms
    for 20,297 passages and 3.1 million characters, 0.07 ms for a delta
    in a 200-item conversation; 10.3 ms and 0.10 ms under coverage
    (budgets 50 and 2). The paper fixture puts a term in one passage of
    ten: six marks in every passage took 58 ms under the suite, the time
    being in recording 121,000 marks, which a real search does not give.
    The test measures the pure function; the store reads the passages
    through Pinia's reactive proxy as well, which C3 does not time.
  - **The smoke test** (`e2e/marks.test.ts`) opens
    `sample_dt_overview_2024` and searches "synchronisation asset", not
    `sample_dt_sync_2023` and "synchronisation": the seeded sync paper's
    one passage holds neither word, and the ranking reads the parsed
    text file, not the Docling passages, so a word found only in the
    passages ranks no paper. The Corpus hit comes from the sync paper's
    title; the Paper has seven marks; the reply, a JSON step list the
    fake agent already reads, names both words, so `fake_claude.py` is
    unchanged. C4 for `F3` and `Shift+F3` holds in Chrome and Firefox.
  - **C7**: 117,133 bytes gzipped, up 2,550.
  - **`MarkedText` renders a fragment**, so a passage's `<p>` no longer
    holds one text node: `e2e/paper.test.ts`'s line-length helper walks
    every text node of the passage instead of its first child.
  - **The OCR delegate review** of the whole issue (75 of 105 files; the
    Markdown, the tests under `frontend/tests/` and the JSON case file
    excluded by OCR) found the two items above in S5, both fixed. The
    Python half raised nothing against the repository's rules.
  - **The flaky ask test** (`paper-ask-shell.test.ts`, "says it again")
    now queues `requestAnimationFrame` and runs the frame by hand, so it
    reads the live region on either side of the frame that fills it.

## Versioning

Every slice is a PATCH, bumped from `main` when its PR opens; the PR
that closes #1338 is a PATCH too. The single MINOR, with the release
and the unhiding of `chitragupta webapp`, goes on the PR that closes
\#1261. S1 adds three keys to `--json` documents and changes no text
output and no argument, so it is additive under #1276's rule; the
CHANGELOG entry names the three keys.

## Risks, and what the plan rules out

**Boundaries.**

- `core/` changes stay in the standard library and inside their layer:
  `bib_collections.entries` in `core/corpus/`, `term_pattern` and
  `terms` in `core/draft/` (`tests/test_import_direction_scan.py`;
  `docs/ARCHITECTURE.md`, the import rules).
- `webapp/corpus.py` imports the two builders and #1337's executor,
  never `cli/`, and holds no logic but argument bounds: the builders are
  called, not copied (#1269, "No logic is copied").
- The page computes nothing from the domain: the server filters, ranks
  and names the terms; the page marks where the named words occur, by
  the one rule the shared case file pins, and counts the marks.
- C1 and C2 hold for every new Python, TypeScript and Vue file
  (`docs/CODE-STANDARDS.md`; `eslint.config.js:18-19`).
- No new gate. The list and the search show only the citekeys the
  ledger returned; every test uses the sample project's five keys.

**Ruled out:** a write other than the named cache, and that only
through `build_retrieve_search`; `log`, `unit` or `y_prev` on the
route; warming the index at server start, a write no person asked for;
counting, sorting or filtering ledger rows in the page; a second
tokenizer in TypeScript; `v-html` for snippets or marks; a
single-character shortcut; a tooltip or label naming an issue or a PR.

**Risks.**

- **A cold first search** tokenizes every parsed paper and holds the
  executor meanwhile, so a paper opened during it waits. C2 measures
  it; the box shows it is working, and the Paper pane shows its own
  loading state, so neither looks broken.
- **The browser's matching may differ from Python's** on characters
  whose lower case is ASCII only in Python (the Kelvin sign) or changes
  length (`İ`). Only marks are affected, never the list; the shared
  cases record the known differences as expected.
- **`Ctrl+K` and `F3` belong to the browser** in some of the three; C4
  shows whether `preventDefault` wins, and the written Safari check
  records it there.

## Coverage

Python stays at 100% line and branch: `tests/core/corpus/` and
`tests/core/draft/` carry the three fields and `term_pattern`;
`tests/webapp/test_webapp_corpus.py` the routes, parity, staleness and
the no-write tests. vitest stays at 100% line, branch, function and
statement per file (`vite.config.ts:78`): the pure modules (`rows.ts`,
`labels.ts`, `estimate.ts`, `roving.ts`, `schedule.ts`, `escape.ts`,
`matches.ts`) carry most branches; the `corpus` and `search` stores are
tested with a real `createPinia()`; component tests carry the pane, the
list, the row, the filters, the box and `MarkedText`. Generated types
and validators are excluded (`vite.config.ts:75`). The smoke test
counts toward neither bar.

## Questions for the owner

### Q1. Strike `/` from the search's shortcut

\#1261's S1 and #1338's body said the search opens with "Ctrl K or `/`";
S2, the shortcut table and #1261's checklist forbid any
single-character shortcut (E).

- **(a)** `Ctrl+K` (`Cmd+K` on macOS) only; the two issue texts drop
  "or `/`".
- **(b)** Also `/` outside text boxes, with an off switch for WCAG
  2.1.4, and the checklist item reworded.

**Decided (owner, 2026-12-01): (a).** `Ctrl+K` (`Cmd+K` on macOS)
only; there is no `/` shortcut, and "or `/`" is struck from #1261 and
\#1338. It is what S2 and the checklist already test, and `Ctrl+K`
reaches the box from every context, text boxes included. This plan
builds it (E, S4).

Nothing else here needs the owner, and nothing conflicts with
`docs/APPROVAL-MODEL.md` or the tier table: both routes are tier-1 reads
(table rows 4 and 33), and the only write is Q2's named cache.
