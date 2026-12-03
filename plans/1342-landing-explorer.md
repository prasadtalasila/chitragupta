# WA-1.8: landing, corpus explorer and pane widths (#1342)

Status: **design; written 2026-12-01, not yet approved**

Written on branch `1335-harness-approval-facts` (`0ca84f35e`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the eighth of
thirteen plans written in sequence. It builds on
[plans/1336-shell-agent-pane.md](1336-shell-agent-pane.md) (the shell,
the stores, the Teleport pane hosts, the tiers, the `layout` store, the
budget check), [plans/1337-paper-pane.md](1337-paper-pane.md) (the
reader's contract, the four-paper store, the executor, the `Refusal`
handler, `_tree.py`), [plans/1338-corpus-pane.md](1338-corpus-pane.md)
(the route convention, `CorpusList`, `schedule.ts`, the `Esc` chain,
`Ctrl+K` on the top-bar box) and
[plans/1339-draft-scope.md](1339-draft-scope.md) (the scope route,
`agent.bind()`, the dossier-list route). None is redefined; where a
rule of theirs changes, it is named.

**Written for** whoever implements #1342, one PR at a time; for whoever
plans #1343, which reuses the screen table and the pane-width code; and
for the owner, whose answers of 2026-12-01 to the two questions are
recorded at the end.

**Assumed:** #1335 to #1339 are merged as their plans describe, and
\#1276 generates a schema, a type and a validator for every payload
named here. The questions of those plans that matter here are decided
(owner, 2026-12-01): **#1336 Q1 (a)**, so `Alt+←` and the explorer's
keys join the Safari check made by hand on a Mac and recorded in the
PR; **#1338 Q1 (a)**, so quick-find is reached by `Ctrl+K` alone, and
there is no `/` shortcut; **#1339 Q1 (c)** and **Q2 (a)**, so a genre
card binds a path that does not exist yet, `new: true`, with no
rollback. #1335's questions and #1336's Q2 do not reach these
screens.

**Not covered here:** the draft-steps rail and the book subway, and
their 56px minimums (#1343); what Continue opens once #1343 exists;
Sync itself (#1271); starting a book (#1272's `spec init`); the topic
view (#1277); `doctor` in the Health sheet.

## Intent

A person opening the webapp lands on a screen that starts a draft,
continues one, and shows whether the corpus is healthy. A full-width
explorer finds a paper by citekey, author or title, shows its details,
and opens it beside the Agent; every way back returns to the same
results. Every screen follows one set of pane-width rules, and the
Agent keeps one width everywhere, so the conversation never rewraps.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **Landing is H1 plus H3's footer**: paper search, genre cards, a
   Continue list with Drafts / Dossiers / Reviews tabs, a health strip
   with Sync and Health (#1342; #1261, "Pages").
2. **Sync is shown disabled**, and only a person may ever run it
   (#1342; APPROVAL-MODEL.md, the always-denied list).
3. **Disabled actions** keep their accessible name and say only "Not
   yet available in the webapp"; nothing names an issue or a PR (#1261,
   owner 2026-12-01).
4. **The explorer is E1 with E3's quick-find**; **a paper opens as R1**
   at `/#/paper/<key>`, with three ways back to `/#/corpus` restoring
   query, filters, scroll position and selected row (#1342; #1261,
   "R1").
5. **The pane-width rules** of 2026-11-30, on every screen (#1261,
   "Pane widths on every screen").
6. **A genre card switches the conversation to the draft's scope**
   through #1339 (#1342; #1339 I).
7. **The Continue list reads tier-1 commands**; what has no route is a
   disabled state, never a copy of logic (#1342).
8. **Every WA-1 PR is a PATCH**; the MINOR goes on the PR that closes
   \#1261 (#1261, owner 2026-12-01).
9. **The health strip becomes a status bar on every screen** (owner,
   2026-12-01, #1271 Q1): a slim bar along the bottom of every screen,
   above the tabs on phones, showing the last sync, drifted dossiers,
   Health, Sync (disabled until #1271) and a running job's progress.
   There is no top-bar job chip. This plan builds the bar with Sync
   disabled; #1271 lights Sync up and adds the job's progress.

## A. Screens, routes and the narrow tabs

Four screens. Each declares its panes, its tabs below 900px and its
storage name in `shell/screens.ts`; #1343 adds its rows there.

| Route | Screen | ≥1200px | 900–1199px | <900px tabs | Storage |
| --- | --- | --- | --- | --- | --- |
| `/#/` | landing | main, Agent | main, Agent | Home, Corpus, Agent | `landing` |
| `/#/corpus?<q>` | explorer | table, detail, Agent | table, Agent; detail in a `Sheet` | Home, Corpus, Agent | `explorer` |
| `/#/paper/<key>?<q>` | R1 | list, reader, Agent | reader, Agent; list in a `Sheet` | Home, Corpus, Agent | `reader` |
| `/#/workspace/:citekey?` | workspace | as #1336 D | as #1336 D | Corpus, Paper, Agent | `workspace` |

**The workspace moves to `/#/workspace`.** #1336 put it at `/#/` and
\#1337 opened papers in it at `/#/paper/<key>`, foreseeing that #1342
"points the same route at R1". #1261 says there is no standalone
outline page; its three panes belong to #1343's Outline step. Until
then `/#/workspace` keeps #1336–#1338's screen and smoke tests, linked
from nowhere. Two paths change: #1336's `?pane=` query moves with it,
and #1338's Corpus pane opens `/#/workspace/<key>` (its F, "Opening").

**Tabs below 900px are per screen.** The selected wireframes draw Home,
Corpus and Agent on these three screens; #1336 drew Corpus, Paper and
Agent for its one. Options: (a) one global set; (b) a set per screen,
Agent always last. **Chosen: (b).** Home and Corpus are route links
(`/#/` and the explorer's last URL); Agent is #1336's trigger, so its
host, `forceMount` and waiting dot are unchanged. `AgentPane` is still
rendered once in `AppShell` and teleported (#1336 D, fact R4): a route
change moves the host, never the pane. #1338's tab counts follow: the
Corpus tab here carries none, and R1's Paper count is in the reader's
header, which is full screen.

**The explorer's state, `?<q>`,** is parsed and written by one pure
module, `explorer/query.ts`:

| Key | Meaning | Default |
| --- | --- | --- |
| `q` | the search text | empty: every paper |
| `in` | `all`, `citekey`, `author`, `title` | `all` |
| `author` | one author's exact name (quick-find) | none |
| `status`, `collection` | #1338's two filters | none |
| `sort`, `desc` | the sorted column; descending | `match` with `q`, else `citekey` |
| `sel` | the selected citekey | none |

Unknown keys and bad values fall back to defaults; keys are written in
a fixed order with defaults omitted, so one state has one URL, which
the store's caches key on.

**The query also rides on `/#/paper/<key>`.** Options: (a) the state
only in a Pinia store, lost on reload; (b) also in `sessionStorage`, a
second store of truth; (c) on the paper route. **Chosen: (c):** a
reload or a copied link rebuilds R1's list and its way back from the
URL. The path stays the issue's; the query is additive, as `?pane=` is.

## B. What the core gives, and what it gains

Each addition is a key or an option of an existing tier-1 command; no
existing text output changes.

**The ledger** (`build_ledger`, `core/corpus/ledger_view.py:94-130`):

| Need | Today | Change |
| --- | --- | --- |
| authors per row | inside `items.bib_fields` JSON (`ledger_bib_fields.py:53-64`), not in `LedgerRow` (`ledger_view.py:46-56`) | `LedgerRow.authors: list[str]`, each "Given Family"; `ROW_FIELDS` unchanged, so the text is too |
| last sync | per row, ISO 8601 UTC (`ledger_upsert.py:111`) | `LedgerSummary.last_synced`, `MAX(last_synced)` or `None` |
| field search | none | `--find TEXT`, `--in {all,citekey,author,title}`, combinable with `--status` and `--collection` |
| an author's papers | none | `--author NAME`, exact |
| sort | `ORDER BY citekey` (`ledger_view.py:149-156`) | `--sort {match,citekey,title,authors,year,status}`, `--desc` |
| quick-find groups | none | `--find TEXT --grouped [--limit N]`: a new view, `found` |

**One author grammar.** The zero-width `and` split exists twice, in
`bib_reader._parse_authors` (`bib_reader.py:129-138`) and
`references_ieee._format_authors` (`references_ieee.py:36-42`). A third
copy was rejected: S1 adds `bib_names.split_authors(field)` beside
`split_name` (`bib_names.py:15`), whose docstring already claims "the
one copy of a grammar", and both callers use it. "and others" is
dropped and a braced corporate name stays one unit.

**The matching rule**, `core/corpus/ledger_find.py` (new, standard
library only, like `ledger_view.py`):

- compare after `casefold()` with `{` `}` removed; the query splits on
  whitespace;
- a row matches when every word is a substring of the chosen field
  (citekey, title, or any author's name); `all` takes a word from any;
- `sort=match` ranks: citekey equals the query; starts with it; the
  title holds the whole query; an author's name does; then citekey;
- `found` holds `citekeys` and `titles` (rows, at most `limit`,
  default 5, in rank order), `authors` (`{name, papers}`, most papers
  first), and `counts`, each group's full size ("Titles 11").

**Options considered.** (a) #1338's BM25 route: it ranks parsed papers
only, and E1 lists "no PDF" rows. (b) Filtering the full list in the
page: #1338 rules out filtering, sorting or counting ledger rows there.
(c) Options on `corpus ledger`, which keep the parity rule (a route
equals a CLI command). **Chosen: (c)**, which the owner confirmed (Q1).
The options are on `corpus ledger`, not on `corpus discover`, the topic
explorer, which needs `enrich` and whose webapp views are postponed to
\#1277.

**The dossier list** (`dossier/__init__.py:273-288`), given `draft` by
\#1339 S2, gains `genre` (the `- genre:` line of `scope.md`) and
`modified` (the draft's mtime, ISO 8601 UTC). `review/_units.genre_of`
reads that line today (`_units.py:91-106`); S1 moves the reader into
`core/draft/dossier/` as `recorded_genre(dossier)`, and `genre_of`
calls it, so the drafting layer never imports the review layer.

**The drift report** (`dossier status --all`, `_status.py:200-221`):
`Drift.as_dict` (`_drift.py:88-110`) gains `clean`, the existing
property (`_drift.py:85`). The CLI's "no drift" comes from `is_clean`
(`cli/draft/_dossier_drift.py:31`); the page needs that verdict without
copying it. "Drifted dossiers" are the entries with `corpus_available`
true and `clean` false: a count of the core's verdicts, as #1338's
"212 of 638" is a list's length.

**The `--json` projection.** `dossier status` and `tldr show` drop keys
before printing (`_status.py:176`, `tldr.py:162`) through `printed`
(`cli/_run.py:119-122`), which `webapp/` may not import. S1 moves it to
`core/results.py`; `cli/_run.py` and `_dossier_run.py:39` import it. A
route returns `printed(payload, NOT_YET_PRINTED)`, so it equals the
CLI's stdout and #1338's "nothing added, dropped or renamed in
`webapp/`" holds: the projection is the core's.

## C. The routes

\#1338's convention: `add_api_route` beside `/api/status` (`_app.py:23`)
so the census covers each; arguments built by hand from bounded
parameters; `await _executor.call(...)` (#1337 C); #1337's refusal
handler.

```text
GET /api/corpus/ledger            #1338's route, new parameters:
    find, in, author, sort, desc, grouped, limit
GET /api/draft/dossier/status     ?all=true | ?draft=<path>
GET /api/draft/tldr/show          ?citekey=<key>
GET /api/draft/figures            ?citekey=<key>
```

`find` and `author` are 1 to 512 characters, `limit` 1 to 50, `in` and
`sort` are `Literal`s, so a bad value is FastAPI's `422`. `dossier
status` passes `as_json=True`, as `--json` does
(`_dossier_reads.py:79`).
`tldr show` and `figures` are tier-table rows 57 and 58, whose consumer
column already names #1261; `dossier status` is row 13, which reads the
retrieval index read-only. This plan builds row 13's route (Q2,
decided). None
rebuilds a cache, and #1337's `tree_state` proves it for every input.

**Two things have no command.** No tier-1 command lists filed review
reports, so the Reviews tab is a disabled state (D); none says which
drafts cite a paper, so the detail pane's "Cited in" is one too (F).

## D. The landing screen

| Path (`frontend/src/`) | Holds |
| --- | --- |
| `screens/LandingScreen.vue` | the main pane's layout; the Agent host |
| `landing/PaperSearch.vue` | "Find a paper: citekey, author or title" |
| `landing/GenreCards.vue`, `NewDraftDialog.vue` | the cards; the dialog a card opens |
| `landing/genres.json`, `genres.ts` | display: id, label, hint, suffix, skill |
| `landing/ContinueList.vue`, `DraftRow.vue`, `DossierRow.vue` | the three tabs |
| `shell/StatusBar.vue`, `shell/HealthSheet.vue` | the status bar every screen shows (decision 9); the sheet Health opens |
| `landing/slug.ts`, `age.ts` | pure: a file name from a topic; "2d ago" |
| `stores/landing.ts` | the dossier list, with its state |
| `stores/status.ts` | the drift report and the ledger summary the status bar shows, each with its state |

**Layout** by the main pane's container width, as drawn: from 720px,
genres and Continue side by side; narrower, Continue above the genres;
below 900px of shell, Continue alone, a "+ New" button opening a
`Sheet` of the cards, and the status bar above the tabs.

**Paper search.** `Enter` routes to `/#/corpus?q=<text>`. It offers no
suggestions: the top-bar box has them (G), and two lists on one screen
would compete for `↓`.

**Genre cards.** `genres.json` lists Survey, Thesis chapter, Textbook
chapter, Tutorial, Deep research and Digest with their `GENRES` ids
(`dossier/__init__.py:32-40`), suffix (`.tex` for a thesis chapter,
`.md` otherwise) and skill. A pytest test fails when an id is not in
`GENRES` or its skill directory is missing under `.claude/skills/`; the
core's `research-paper` has no writer skill yet, so no card. **Book**
is the dashed card, `aria-disabled` with the tooltip "Not yet available
in the webapp": a book starts with `draft spec init`, which no draft
scope covers (tier-table row 41, R5).

**Starting a draft.** Options: (a) the card fills the prompt and the
agent's `dossier init` card binds it (#1339 I (a)), so the scope
switches on a later card, not the genre card the issue names; (b) the
card asks for the topic and the file, binds through #1339's scope route,
then fills the prompt; (c) (b), and sends. **Chosen: (b)**, which #1339
I left open for #1342; (c) is refused for #1337's reason: the person
sends what goes to the agent.

`NewDraftDialog` asks "What is it about?" and "File": `content/drafts/`
and a name `slug.ts` suggests from the topic (lower-case ASCII letters,
digits and hyphens, the genre's suffix), editable, with genre-steps.md's
hint that a draft that may gain figures wants a topic directory.
**Start**:

1. `agent.bind(path)` (#1339 J). `422` shows `draft_problem`'s words
   under the field; `409` shows "This draft is open for writing in
   another tab"; the dialog stays open.
2. On `200`, when the `session` event's `binding.new` is false, the
   dialog says the file exists and the conversation now writes it.
3. #1337's `quote` fills the prompt box: "Start a `<label>` in
   `<path>` with the `<skill>` skill. Topic: `<topic>`." Focus moves
   there by #1337's `useAskAgent` step. Nothing is sent.

**Drafts tab.** `GET /api/draft/dossier/list` (#1339 D), the entries
with a `draft`, in the core's order (by name,
`dossier/__init__.py:152-157`): name, genre label, "edited 2d ago".
**Continue** runs the draft selector's `agent.bind()`, after the same
confirmation, named "Continue `<path>`: let the agent write it". #1343
points the row at the draft's home screen; the wireframe's step chip and
agenda count are #1343's state and are not drawn.

**Dossiers tab.** The drift report: the name, "(draft missing)" for a
`null` draft, then "No drift" or each finding list's length (missing,
renamed, unresolved collections, candidates); "Drift unavailable" when
`corpus_available` is false.

**Reviews tab.** Its trigger works; its panel says "Not yet available in
the webapp." and no count is shown.

**The status bar** (decision 9) replaces the landing's health strip.
`AppShell` renders it once, a slim bar along the bottom of every
screen, above the tabs below 900px, so it is the landing's
corpus-health footer and is there on every other screen too. It shows
"last sync" with `age.ts` of `last_synced` ("never" when `null`), "N
dossiers drifted" above zero; **Health**, opening a `Sheet` with the
summary's totals and counts per status (#1338's `corpus/labels.ts`),
its failures, and the drift rows with their findings open; and
**Sync**, `aria-disabled` with the tooltip "Not yet available in the
webapp". It leaves a place at its end for a running job's progress,
which #1271 fills. `stores/status.ts` loads the summary and the drift
report once per page load and again when a screen asks.

**States.** Each of the three requests has loading, error, empty and
offline in its own region; a no-ledger summary shows its `message`
(#1338 G); no dossiers reads "No drafts yet. Start one from a card."

## E. The corpus explorer

| Path (`frontend/src/`) | Holds |
| --- | --- |
| `screens/ExplorerScreen.vue` | table pane, detail host, Agent host |
| `explorer/ExplorerSearch.vue` | the box, the All / Citekey / Author / Title `ToggleGroup`, #1338's two filters |
| `explorer/ResultsTable.vue`, `ResultRow.vue` | the virtualised grid |
| `explorer/ResultCards.vue` | below 900px: #1338's `CorpusList` over these rows |
| `explorer/DetailPane.vue` | F |
| `explorer/query.ts`, `columns.ts` | pure: A's query; column names and sort keys |
| `api/explorer.ts`, `stores/explorer.ts` | the three reads; the query, rows per serialised query (last five), `total`, state, `sel`, `scrollTop` per serialised query |

**The search.** 250 ms after typing, `?list=true` with `find`, `in`,
`status`, `collection`, `sort` and `desc`, through #1338's
`schedule.ts` (one request in flight, the latest waiting one next, a
stale result dropped). The URL changes by `router.replace`, so typing
adds no history entry. An empty box lists every row.

**The table**: Citekey, Title, Authors, Year, Status. A header is a
button with `aria-sort`; a click sets `sort`, a second `desc`, and
requests again: the order is the server's. Under it, "12 of 412 ·
sorted by match": the rows' length, the summary's `total`, the sort's
name.

- **Pattern:** `role="grid"` with `aria-rowcount`; rows `role="row"`
  with `aria-rowindex` and `aria-selected`; the grid holds focus with
  `aria-activedescendant`, as #1338's listbox does (fact X2).
- **Virtualised** with #1337's `@tanstack/vue-virtual`, a
  `rangeExtractor` keeping the selected row rendered.
- **Keys:** `↑ ↓ Home End` move the selection (`lib/roving.ts`, #1338
  F) and write `sel` by `replace`; `Enter` or a double-click opens R1.

**At 900–1199px** the switch moves under the box and the detail is a
right `Sheet`, opened by a click or `Enter` on a row and closed by `Esc`
or ✕; `Enter` with it open opens the paper. **Below 900px** the rows
are cards; a tap opens the detail full screen inside the Corpus tab,
with ←, pushing `view=detail` so Back closes it too.

**An author's papers.** `/#/corpus?author=<name>` lists `--author`'s
rows under "Author · 6 papers in the corpus", with **Ask agent about
this author**, which fills the prompt with "Papers by `<name>` in the
corpus:" and their citekeys as the payload lists them.

## F. The detail pane

Title (the citekey when `null`), authors, year and status come from the
row. Three more lines load once the selection has rested 300 ms, each
single-flight:

| Line | Source | Otherwise |
| --- | --- | --- |
| "parsed · docling · 38 passages" | #1337's `paper` store: `source`, `passages.length` | not parsed: the status alone |
| "4 figures" | `figures`: the list's length | its `reason`, in the core's words |
| Abstract or summary | `tldr show`: `summary`, headed by `source` | the payload's note |
| Cited in | no command | "Not yet available in the webapp" |

**Why the count loads the paper.** Options: (a) a count route, a
payload with no CLI command; (b) no count until the paper opens; (c)
load it into #1337's four-paper store. **Chosen: (c)**: the reader then
opens with no request, and the rest and single-flight bound the cost
\#1338 F guarded against. Fact X4 measures a held `↓`.

**Actions:** **Open paper**; **Ask agent**, filling the prompt with
"About `<citekey>` (`<title>`):" through `quote`; **Copy citekey**,
`navigator.clipboard.writeText` of the row's `citekey` (a secure
context on `127.0.0.1`), announced politely. Every citekey on screen
came from a payload.

## G. Quick-find on the top-bar box

\#1338 built the one box `Ctrl+K` reaches and left the grouped matches
to this plan. The box becomes a Reka `Combobox` input with a popup;
\#1338's behaviour is otherwise unchanged.

- **Requests:** 250 ms after typing, `?find=<text>&grouped=true&limit=5`
  on a second `schedule.ts` lane, never waiting behind a BM25 search.
- **The popup:** Citekeys, Authors and Titles under headings carrying
  the core's `counts`. It opens on typing; it closes on `Esc`, a choice,
  or focus leaving.
- **Keys:** `↓` enters the list; `↑ ↓` move across all groups; `Enter`
  on an active option chooses it. **With no active option, `Enter` and
  `Shift+Enter` keep #1338's meaning** (next and previous match). The
  wireframe's "Tab: next group" is not bound: `Tab` must leave a
  combobox.
- **Choosing** a citekey or title routes to `/#/paper/<key>` with no
  query, so R1's list is the whole ledger with that paper selected; an
  author routes to `/#/corpus?author=<name>`.
- **Below 900px** #1338's expanded box covers the screen and the
  groups fill it, as the phone board draws.
- **`Esc`** gains a step before #1338's step 2: "the popup is open:
  close it".

## H. R1, opening a paper

`screens/ReaderScreen.vue` holds a results list, #1337's `PaperReader`
for the route's `citekey`, and the Agent.

- **The list** is #1338's `CorpusList` and `CorpusRow` over the
  explorer store's rows for the route's `?<q>`, fetched if not cached.
  Its header has "Results 12", a compact search box (editing refetches
  and stays in R1) and **⤢ Table**. The open paper's row is selected.
- **Moving.** `↑ ↓` select at once and open after 300 ms of rest, by
  `router.replace`: a walk through ten rows loads one paper, and Back
  leaves R1 in one step. #1338 F's "a move does not open" still holds
  for the Corpus pane; R1 is the list the issue asks to open on a move.
- **The reader's slots** (#1337 D): `start` holds **← Results**. At
  900–1199px the list is a left `Sheet` behind "☰ Results · 12", and
  `start` adds **Prev** and **Next**, which act as `↑ ↓`. Below 900px
  the reader fills the Corpus tab and the top bar leads with ←.
- **The breadcrumb**, `shell/Breadcrumb.vue`, a `nav` labelled
  "Breadcrumb": "Corpus ▸ "`<q>`" ▸ `<title>`", its first two items
  links to the explorer URL; "Home" on the landing, "Corpus" on the
  explorer.

**Three ways back**, each to the explorer URL from the route's `?<q>`
with `sel` set to the open paper:

1. **← Results**, or `Esc` with focus in the reader, the list or on
   `<body>`: a step after #1338's step 5, so a first `Esc` still clears
   an active search, and in a text box the first `Esc` only leaves it
   (#1338's step 4);
2. **⤢ Table**, the same;
3. **the breadcrumb**, or Back / `Alt+←`, handled by the hash history
   with no binding.

For 1 and 2, when the previous history entry is that explorer URL (the
store records it on navigation) the page calls `router.back()`,
otherwise `router.push`; Back and ← Results never disagree, and a paper
reached from quick-find still has a way back.

**Restoring.** Entering the explorer, the store takes the cached rows
for the serialised query (no request) and its saved `scrollTop`; after
the virtualiser's first measure it scrolls there, then brings `sel`
into view if it is not. Without a saved offset (reload, link) it scrolls
`sel` into view. Focus goes to the grid with `sel` active, and the
detail shows it, as the "after going back" board draws.

## I. Pane widths on every screen

\#1336 D built the mechanism for one screen: px in `localStorage`,
converted to Reka percentages, `PaneHandle`. This plan applies it to
every screen in A.

| Screen | Pane | Default | Minimum | Below it |
| --- | --- | --- | --- | --- |
| all | Agent | 380px | 280px | a strip with a dot while a reply streams |
| landing | main | the rest | 380px | never collapses |
| explorer | table | the rest | 380px | never collapses |
| explorer | detail | 320px | 240px | a strip |
| reader | list | 260px | 200px | a strip |
| reader | reader | the rest | 380px (about 45 characters) | never collapses |

The issue fixes the list, reader and Agent rows. The landing's main
pane and the table are, on their screens, the pane that absorbs window
changes, so they take the reader's minimum; the detail's defaults let a
1200px shell hold table, detail and Agent.

**One rule, `layout/sizes.ts`.** `fit(shellPx, panes, saved)` gives
Reka's percentages and the tier: each side pane gets its saved px (or
default), clamped to its minimum, or its strip when collapsed; the
flexible pane gets the rest less the handles; if that is below its
minimum, the screen drops a tier (#1261 rule 2). #1336's `tierFor`
becomes this rule's workspace case. **Clamped values are used, never
saved**, so a narrow window does not shrink the width a wide one uses.
*Superseded by #1385:* the tier comes from the minimums, and the side
panes are shrunk to fit beside the flexible pane's minimum instead.

**Saving.** Reka's `@layout` gives percentages after a drag or a key;
the store converts each side pane back to px against the group's
measured width and writes `chitragupta.layout.agent` (one key for every
screen), and `chitragupta.layout.<screen>.<pane>` and
`.<pane>.collapsed`, through #1336's `lib/storage.ts`. The Agent's
collapse is per screen; its width is not. Every screen's group reads
the one reactive `agentWidth` on mount and route change.

**Neighbours only.** Reka may take width from a third panel once a
neighbour reaches its minimum. Fact X1 measures it; if so, `PaneHandle`
pins the far panel's `min-size` to its current size for the drag.

**Handles:** two on a three-pane screen at ≥1200px, one otherwise at
≥900px, none below. Each is #1336's `PaneHandle`, named for its pane
("Resize Agent pane", "Resize results list", "Resize details"), with
`← →`, `Enter` and double-click.

## J. Shortcuts and focus

- **No new table row.** `↑ ↓ Home End Enter` are "move within a focused
  list"; `Esc` gains two steps (G, H); `Alt+←` is the browser's.
- **`Ctrl+Shift+1/2/3`** (#1336 H) focus the first, middle and Agent
  panes: explorer table, detail, Agent; R1 list, reader, Agent. On the
  two-pane landing, `Ctrl+Shift+2` does nothing and says so politely.
- **After a route change** focus goes to the new screen's heading
  (`tabindex="-1"`), except after a way back, which focuses the grid.

## Facts to measure first

No harness fact: these screens start no agent and change no approval;
the genre card uses #1339's route, whose facts that plan measures (D1
to D3). Each fact below is measured in the slice that first relies on
it and recorded in the PR and in `frontend/e2e/README.md` (#1336 S6).

| # | Fact | How |
| --- | --- | --- |
| X1 | Whether Reka 2.12's Splitter takes width from a non-neighbour | vitest on the copied component: three panels, a drag past a minimum |
| X2 | `axe` on the virtualised grid with `aria-activedescendant`, and on the combobox popup, both themes | the smoke test, as #1336 L runs it |
| X3 | `--find`, `--grouped` and `dossier status --all` times on the owner's corpus | recorded; budgets 200 ms, 100 ms, 2 s from the first run. Over 2 s, the landing loads the drift last |
| X4 | Requests for a held `↓` through 30 rows, in the table and R1's list | the smoke test counts them: one paper per rest |
| X5 | Back and `Alt+←` restore the explorer | the smoke test in Chrome and Firefox; Safari in the written check |
| X6 | The restored `scrollTop` within one row of the saved one | the smoke test, a generated 5,000-row ledger, 1440 and 375px |
| X7 | The initial JS of each slice, with every screen but the shell lazy | `npm run size` (#1336 K) |

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, every local check run,
and the docs each touches swept. S1 and S2 need #1338 S2 and #1339 S2;
S3 onward need #1339 S4.

### S1. The core: authors, find, the new fields, `printed`

- **Files:** `core/corpus/bib_names.py` (`split_authors`), with
  `bib_reader.py` and `core/references_ieee.py` on it;
  `core/corpus/ledger_find.py` (new); `ledger_view.py`;
  `cli/corpus/ledger.py` (options, `found` text);
  `core/draft/dossier/__init__.py` (`recorded_genre`, `genre`,
  `modified`); `core/review/_units.py`; `_drift.py` (`clean`);
  `core/results.py`, `cli/_run.py`, `_dossier_run.py` (`printed`);
  \#1276's regenerated schemas; `docs/CLI.md`.
- **Tests first:** `split_authors` on wrapped `and`, "and others", a
  braced name; `ledger_find` per field, AND of words, braces, case,
  rank order, `--author` equality, `found` groups, counts and `limit`;
  `authors` from `bib_fields` and `[]` for `NULL`; `last_synced` the
  maximum and `None` when empty; `--list`, `--status` and the summary
  text byte for byte as before; `genre` and `modified` for `.md` and
  `.tex`, `genre_of`'s cases unchanged; `clean` equal to `is_clean` on
  every drift fixture; every `--json` output unchanged by the move.
- **Done:** the core half of the explorer's search item and of the
  landing's data.

### S2. The routes, parity and the no-write tests

- **Files:** `webapp/corpus.py` (the new parameters), `webapp/drafts.py`
  (`dossier status`), `webapp/papers.py` (`tldr show`, `figures`),
  `_app.py`, `tests/webapp/test_webapp_explorer.py`; one line in
  `docs/SECURITY.md`, "Local webapp".
- **Tests first,** on #1337's seeded project with the sample's five
  keys (`docs/examples/sample-project/papers/bibliography.bib`): each
  route's status and JSON against the CLI's `--json` for `--find` in
  each field, `--author`, each `--sort` with and without `--desc`,
  `--grouped`; `dossier status --all` with none, a clean dossier and
  one citing a missing `<citekey>`; `tldr show` with and without a
  summary; `figures` with no index; an unknown key; `422` for a bad
  `in`, `limit=0`, a 513-character `find`; `tree_state` unchanged; the
  census and the `chitragupta-core` thread for each.
- **Done:** the parity under the explorer and the Continue list; "no
  new check is promoted into a gate".

### S3. Screens, routes and pane widths

- **Files:** `shell/screens.ts`, `router.ts` (four lazy screens, the
  workspace moved), `layout/sizes.ts` and the `layout` store's keys,
  `PaneHandle` names, per-screen tabs in `NarrowLayout.vue`,
  `shell/Breadcrumb.vue`, `explorer/query.ts`, #1338's open path; the
  three new screens empty but for headings and the Agent; #1336–#1338's
  smoke tests moved to `/#/workspace`.
- **Tests first:** `query.ts` round trips, unknown keys, bad values,
  key order; `fit` for each screen at 1440, 1199, 1024 and 899px and
  with a 700px Agent, clamping without saving, collapse per screen; X1;
  one `AgentPane` mount across four screens and three tiers; tabs per
  screen with Agent last. Smoke: the Agent's `clientWidth` equal on
  every screen after a drag and after a reload; each screen's handles
  by keyboard; no horizontal scroll at 375px.
- **Done:** "The pane-width rules hold on every screen; the Agent width
  is the same on every screen".

### S4. The landing

- **Files:** D's components, `stores/landing.ts`, `stores/status.ts`,
  `AppShell` (the status bar), `api/landing.ts`;
  `tests/webapp/test_genre_cards.py` for `genres.json`.
- **Tests first (vitest):** `slug.ts` on spaces, accents, symbols and an
  empty topic; `age.ts` per unit and `null`; each tab's rows and four
  states; the Reviews panel; Book and Sync `aria-disabled` with the
  exact tooltip; the status bar's four states and its items; every state
  rendered with no `#` and a digit, "issue", "PR" or "pull request" in
  text, labels or tooltips; the dialog posting once, its `422` and `409`
  text, the prompt filled and not sent; Continue binding after its
  confirmation; the drift count from `clean` and `corpus_available`
  alone.
- **Tests first (smoke):** the three layouts at 1440, 1024 and 375px;
  Survey's card binds `content/drafts/<slug>.md` (the selector shows it,
  the prompt holds the text); the status bar equal to the payloads on
  each of the four screens, along the bottom and above the tabs at
  375px; Health opens; `axe` in both themes.
- **Done:** "Landing shows paper search, genre cards, the Continue list
  with three tabs and the corpus-health footer".

### S5. The explorer and quick-find

- **Files:** E's and F's components; `ToggleGroup`; the `Combobox`
  input in #1338's `SearchBox.vue`; the second lane; the popup's `Esc`
  step.
- **Tests first (vitest):** one request per change of text, field,
  filter or sort, with `replace`; `aria-sort`; the grid's keys at both
  ends of 5,000 rows; detail requests once per rest; each detail line's
  states; Copy citekey; the author view and its prompt; the popup's
  groups, `↓` into it, `Enter` with and without an active option,
  `Esc` closing it before clearing; the sheet at 1024px; the full-screen
  detail and Back at 375px.
- **Tests first (smoke):** `synchronisation` in each field; `Ctrl+K`, a
  title opening R1, an author opening the author view; X2, X3, X4.
- **Done:** "The corpus explorer searches with the All / Citekey /
  Author / Title switch; Ctrl K quick-find opens a paper".

### S6. R1 and the ways back (closes #1342)

- **Files:** `screens/ReaderScreen.vue`, the list header, the slots,
  Prev / Next, the R1 breadcrumb, the `Esc` step, back and restore; the
  Safari steps for `Alt+←` and `Esc`.
- **Tests first (vitest):** select at once and open after the rest
  with `replace`; `back()` against `push`; the restore order (rows,
  offset, `sel`, focus); `Esc` in the reader, in a text box, and with a
  search active.
- **Tests first (smoke):** for each way back at 1440px: search, sort by
  year, filter by status, scroll, select, open with `Enter`, `↓` twice,
  go back; query, filter, sort, scroll (X6) and selection match, the
  selection being the last paper opened. The drawer with Prev / Next at
  1024px; the full-screen reader and ← at 375px; a reload on R1 keeps
  its list; `axe` in both themes; X5, X7.
- **Done:** the R1, layout, `axe` and bundle items; the coverage and
  citekey items, checked one by one in the PR body. Closes #1342.

## Versioning

Every slice is a PATCH, bumped from `main` when its PR opens, the
closing PR included. The single MINOR, the release and the unhiding of
`chitragupta webapp` go on the PR that closes #1261. S1 adds options
and a view to `corpus ledger` and keys to three `--json` documents,
with no existing output or argument changed, so it is additive; the
CHANGELOG names each addition.

## Risks, and what the plan rules out

**Boundaries.**

- `ledger_find.py` stays in `core/corpus/`, standard library only;
  `recorded_genre` in `core/draft/dossier/`, so review imports drafting
  and never the reverse; `printed` in `core/results.py`, imported by
  `cli/` (`tests/test_import_direction_scan.py`;
  `docs/ARCHITECTURE.md`, the import rules).
- `webapp/` imports builders and #1337's executor, never `cli/`, and
  holds no logic but argument bounds (#1269, "No logic is copied").
- The page computes nothing from the domain: the server matches, ranks,
  sorts, groups and judges drift; the page shows list lengths, a
  relative time, and a suggested file name the scope route re-checks.
- C1 and C2 hold for every new file (`docs/CODE-STANDARDS.md`;
  `eslint.config.js:18-19`).
- No new gate; every citekey shown, copied or quoted came from a
  payload, and tests use the sample's keys and `<citekey>`.

**Ruled out:** filtering, sorting or counting ledger rows in the page;
a second author parser or a copy of `is_clean`; Sync enabled; a label
naming an issue or a PR; a bind without a person's click; sending a
prompt from a card or a button; `Tab` bound in the popup; a
single-character shortcut; sizes outside `localStorage`; saving a
clamped width.

**Risks.**

- **`dossier status --all` is slow** with many dossiers, since each
  drift re-runs its queries, and it holds the single executor. X3
  measures it; the landing loads it last.
- **The detail's count loads papers**, up to 3 MB per resting
  selection; the rest, single-flight and the four-paper store bound it
  (X4).
- **The workspace has no link** until #1343. The explorer and R1 cover
  reading, and the webapp stays hidden until #1261 closes.
- **Guessing the back stack** can miss when the explorer URL is not the
  previous entry; the fallback is `push`, costing one history entry.

## Coverage

Python stays at 100% line and branch: `tests/core/corpus/` carries
`split_authors`, `ledger_find` and the ledger fields;
`tests/core/draft/dossier/` the list fields and `clean`;
`tests/webapp/` the routes, parity, no-write and the genre file. vitest
stays at 100% line, branch, function and statement per file
(`vite.config.ts:78`): the pure modules (`query.ts`, `sizes.ts`,
`screens.ts`, `columns.ts`, `slug.ts`, `age.ts`, `escape.ts`) carry
most branches; the `landing`, `explorer` and `layout` stores run on a
real `createPinia()`; component tests carry the screens, the grid, the
detail, the dialog and the combobox. The smoke test counts toward
neither bar.

## Questions for the owner

Both were answered by the owner on 2026-12-01; B, C and S2 apply the
answers.

### Q1. Field search as options of `corpus ledger`

The explorer and quick-find need search by citekey, author or title
over every ledger row, a server-side sort and an author view (B), and
\#1338's parity rule wants a CLI command behind each route.

- **(a)** Options on `corpus ledger`: `--find`, `--in`, `--author`,
  `--sort`, `--desc`, `--grouped`, `--limit`. Tier-table row 4 ("every
  view") and its allowlist entry cover them unchanged.
- **(b)** A new read command, `corpus find`: a new row and entry.
- **(c)** A webapp-only route, breaking the parity rule.

**Decided (owner, 2026-12-01): (a).** Field search is options on
`corpus ledger` (`--find`, `--in`, `--author`, `--sort`, with `--desc`,
`--grouped` and `--limit`). It is not under `corpus discover`, the
topic explorer, which needs `enrich` and whose webapp views are
postponed to #1277. Tier-table row 4 and its allowlist entry cover the
options unchanged.

### Q2. Who builds the `dossier status` route

\#1342 says the Continue list reads "#1269's tier-1 commands" and shows
a disabled state for "anything #1269 has not built yet". #1269 follows
\#1261 in the epic's order (#1260, "Order"), so none of its routes
exists yet, and the Dossiers tab and the status bar's drift count need
`dossier status --all` (row 13).

- **(a)** Build `GET /api/draft/dossier/status` here, in #1338's
  convention, with parity and no-write tests; #1269 adopts it as it
  adopts #1338's routes. `tldr show` and `figures`, whose rows already
  name #1261, are built here either way.
- **(b)** Show the Dossiers tab and the drift count disabled until
  \#1269.

**Decided (owner, 2026-12-01): (a).** #1342 builds the `dossier
status` route (S2); #1269 adopts it.

Nothing here conflicts with `docs/APPROVAL-MODEL.md` or the tier table:
every route is a tier-1 read, the only write is #1339's binding started
by a person's click, and Sync stays a person's action, disabled.
