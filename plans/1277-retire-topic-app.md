# WA-11: a topic view in the webapp, then retire `--app` and `--html` (#1277)

**Outcome (2026-12-05): S1 to S6 shipped in PR #1422, as 9.0.0.** On
the way, S6 deleted `_page.py` whole (the join moved into `_graph.py`,
without the three fields only the app read), kept the tier table's
numbers and retired rows 8 and 9 (tests look rows up by number),
rewrote `bench/topic_cluster_eval.py` to score the stored partitions,
and dropped the demo's topic-map capture instead of re-pointing it at
`#/topics/graph`. Four docs outside the mkdocs site
(`docs/SECURITY.md`, `docs/TOPIC-DISCOVERY-GRAPH.md`,
`docs/CODE-STANDARDS.md`, `docs/TECHNICAL-DEBT.md`) still describe the
removed exports.

Status: **approved by the owner on 2026-12-05, against `main` at
`1c5e72160` (8.5.0).** Owner decisions that day: option 4 of the issue;
**both** `corpus discover --app` and `corpus discover --html` are
removed; and, replacing the earlier answer to Q2, **the view and the
removal land together in #1277's one PR**, released as 9.0.0 with no
deprecation notice (owner: "do #1277 and WA-13 at one go", "don't
bother with the deprecation notice"). WA-13 is not filed: its scope is
section C of this plan, done in the same PR.

## Outcome so far (2026-12-05)

**S1 to S5 have landed on `wa-1277`; S6 (the removal, the docs of D
and the MAJOR bump) is next.** The owner paused after S1 for three
wireframe designs and chose Design A (B2) the same day.

What changed on the way, against the plan as written:

- **Main moved under it.** #1418 (the parity census) and #1419 (slow
  reads in a process of their own) landed after `1c5e72160`. The
  census already listed rows 6, 8 and 9 as `POSTPONED` to #1277, so S1
  routes row 6 and moves the pinned counts (97 of 106 routed, 9 not).
  Row 6 runs on the core executor, not #1419's spare lane: B3 item 2
  below found no slow request.
- **`build_topic_graph()` lives in `core/corpus/discover/_graph.py`**,
  not `_app.py`, so S6 can delete `_app.py` whole. `_app.write_app`
  calls it through `topic_graph_of()`. The graph route's builder is
  `read_topic_graph(origins)`, which parses `origins` as `--origins`
  does and leaves out `edges_withheld`, `communities` and `paths`: only
  the standalone app reads them, and every view built on them is a
  row-6 request. Its shape is `TopicGraph`, schema `api/topic-graph`.
- **The graph route is its own module** (`_routes/topic_graph.py`), not
  a `ReadRoute`: a `ReadRoute` must be a read view of a CLI leaf, and
  this route has none (`WEBAPP_ONLY`, `SUPPORT`).
- **List-valued fields repeat the key** (`why=A&why=B`), as every read
  route does, rather than `why=A,B`, since a label may hold a comma.
- **Row 6 has seventeen cases, not eight**: one per view, the two
  `--family` forms of `hops` and `path`, `--origins` on its own and on
  `--groups`, and the three refusals (`--origins` unknown, `--path`
  with `--origins`, a bad `--hops`). **The free-phrase search view has
  no case**: any phrase that is not a label or a near-miss loads the
  semantic resolver's model, which the suite forbids. The topic view
  only sends labels it was given by the graph route, so it never takes
  that rung; a free phrase sent to the route would load the model on
  the core executor.
- **Two facts the core did not print, now in its payloads** (B1's rule
  that the payload grows, never the browser): each topic's per-family
  `roles` on the graph route, from `_render.role()`, the one reading of
  the stored brokerage that the terminal's brokerage line now shares
  (the table's Role column); and `says` on the why view, the sentence
  `--why` prints, which the terminal now prints from the payload (P6).
- **The screen's place in the shell**: screen `topics`, flexible pane
  `topics`, side pane `inspector` (Details) on the right, phone tabs
  Home, Topics and Agent. The switch is `ViewSwitch.vue`; the one store
  is `stores/topics.ts`; its settings map to the query as `pin`, `sel`,
  `paper`, `origins`, `edges`, `groups`, `inflation`, `ask`, `q`, `hops`
  and `open`, defaults left out.
- **Presentation computed in the browser, beyond A's list**: a topic's
  ring with several pins is the nearest pin's hop, from one `--hops`
  answer per pin; a closed group's edges are bundled per group pair
  and family; the latched or hovered topic's neighbourhood is kept
  bright; the hierarchy panel leaves out a merge row naming a topic the
  Nodes choice hid. None reads a number the routes did not return.
- **Details reuses no explorer component.** `DetailPane.vue` reads the
  explorer's store, so a paper here shows the core's `--paper` view
  with a link to the reader (`#/paper/<key>`) instead.
- **Colours**: five `--topic-*` tokens in `tokens.css`, read through
  `getComputedStyle` on a probe and one canvas pixel, since cytoscape
  parses neither `light-dark()` nor `oklch()`.

The three B3 measurements:

1. **CSP: cytoscape runs under it with nothing refused.** Measured in
   Chrome 158 against `chitragupta webapp`'s own policy
   (`style-src 'self'`, `script-src 'self'`) by
   `frontend/e2e/topics.test.ts`: with a `securitypolicyviolation`
   listener installed before the graph view loads, no violation fires,
   the number of `<style>` elements is unchanged, cytoscape's container
   carries its class with `position: relative` from `base.css`, and its
   three canvases draw. The renderer injects its one `<style>` only
   when no element with the id `__________cytoscape_stylesheet` exists,
   so `TopicsCanvas.vue` places a hidden one; it never sets a `style`
   attribute. No CSP change was needed.
2. **Latency**, server side, on the largest corpus at hand (137 topics,
   638 papers, a 5 MB `topic_graph.json`), median of five in-process
   calls: graph route 206 ms (1.8 MB of JSON before compression),
   `groups=8` 217 ms, `groups=60` 216 ms, `hops=2` 194 ms, `hops=2`
   over one family 196 ms. Reading the artefact is most of each, so no
   request needs the spare lane.
3. **Chunk size**: `TopicsCanvas` (cytoscape and the canvas) 439.0 kB,
   139.3 kB gzipped, loaded on the graph view's first showing only;
   `TopicsScreen` (both views but the canvas) 76.6 kB, 16.8 kB gzipped.
   The initial JS went from 135,035 to 135,213 bytes gzipped against
   the 150,000 budget: the 178 bytes are the two route records, the
   screen's entry in the shell's tables and its breadcrumb, which every
   screen adds; no topic code is in it.

**Written for** whoever builds the webapp's topic view and then removes
the two exports, and for the owner approving both.

**Assumed:** the webapp as it stands after WA-6 (#1272): the Vue 3 SPA
of #1274, the generated payload types of #1276, the read and write
routes of #1269 to #1272, and the tier table's rows 6 to 9
(`plans/1269-tier-table.md`). The census of #1273 is planned but not
built.

**Not covered here:** `--out` (the Markdown topic overview), which
stays and is already routed by #1270 (`POST /api/corpus/discover/out`);
any topic feature the standalone app does not have today.

## The decision

**Option 4, widened by the owner: the webapp gets a topic view that
does everything `--app` does, and then `--app` and `--html` are both
removed.** One implementation of the topic graph, in `frontend/`, and
the browser computes nothing from the domain (#1274's rule).

| # | Option | Why not chosen |
| --- | --- | --- |
| 1 | Keep both, unchanged | Every topic feature built twice, six algorithms kept in two runtimes with case files to hold them together, two style sets and two interaction models, permanently |
| 2 | Freeze the standalone app | The twins, the case files, the node tooling and the C1/C2 ratchet stay forever for a view that only falls behind; the docs would have to explain two diverging views of one graph |
| 3 | Export a second Vite build of the Vue view | Constrains how the Vue view is bundled (one self-executing script, no `/api`), so the view would need a second data path (`data.js`) and the browser algorithms back for offline use, which is the duplication #1274 removed |
| **4** | **Retire the exports at parity** | **Chosen.** Least code: after it, the topic graph has one browser view and the terminal views |

**`--html` goes too (owner, 2026-12-05).** The issue had put it out of
scope. With `--app` gone it would be the only browser view outside the
webapp: a third presentation (a circle of topics with chords, clickable
for papers and neighbours) with its own template
(`_page_template.py`), its own tests and its own docs, for a reader the
owner no longer wants to serve.

**What a reader loses:** every way to hand the topic graph to someone
without chitragupta, as a folder (`--app`) or as one page (`--html`).
What remains: the webapp's topic view (`chitragupta webapp`, `#/topics`),
the terminal views of `docs/EXPLORE-CLI.md`, and `--out`, the Markdown
overview of one topic, which is still a file.

## One issue, one PR

Issue #1277 builds the topic view (B) and then removes the two exports
(C) on one branch, `wa-1277`, in one PR whose version is **MAJOR, 9.0.0**: two
documented features go (DEVELOPER-AGENTS.md, "Versioning and
releases"). No deprecation notice ships, since no release carries the
flags and the view together. The removal commits come after every
parity line (A) is proved by its tests, so the owner checks parity at
review, on the PR, rather than on a release. #1260's epic is
unaffected: Q1 of `plans/1273-parity-census.md` already takes #1277 out of it.

## A. What parity means

Parity is a checklist, each line a view of `docs/EXPLORE-WEB.md`, each
proved by a vitest test of the screen and a Python test of its route.
The removal commits may not start while a line is unticked.

| # | Standalone app | Webapp: where the data comes from | CLI twin |
| --- | --- | --- | --- |
| P1 | Grouped opening view (~8 boxes, bundled edges per group pair and family, click lists members, double-click opens), "Uncovered papers" panel | graph route (B1) for topics, edges, hierarchy, `uncovered`; the cut from row 6 `groups=N` | `--groups 8` |
| P2 | Resolution slider over the merge tree | row 6 `groups=N`, requested on release, not per tick | `--groups N` |
| P3 | Search (label and terms), Enter pins a chip, chips compose; ego rings by hop; the rest dimmed; panel with the topic's papers and stored brokerage | row 6 `phrase` (the topic view, `DiscoverTopic`) and `hops=N` (`DiscoverHops`, ring 1 typed by family) | `discover "T"`, `--hops N` |
| P4 | Disagreement grid at the slider's inflation | row 6 `clusters`, `inflation=X` | `--clusters --inflation X` |
| P5 | Path between exactly two pins, per family, every hop with its evidence; "no path" is an answer | row 6 `path=A,B`, `family=F` | `--path A B --family F` |
| P6 | Why no edge: the stored refusal in words | row 6 `why=A,B` | `--why A B` |
| P7 | Papers as nodes (double-click; cap of three topics; a paper in two opened topics drawn once and marked as a bridge) | membership from the graph route; bridges from row 6 `compare=A,B[,C]` | `--compare A B` |
| P8 | Nodes picker: four origin classes, last one refused, the whole view follows | row 6 `origins=...` on every request that takes it | `--origins` |
| P9 | Edges picker: two families, last one refused, a switched-off family leaves the hop walk and hides its path button | row 6 `family=F` on `hops` and `path` | `--family` |

`--html`'s page needs no line of its own: a topic's papers and linked
topics, and the hierarchy tree, are inside P1 and P3.

**Presentation, computed in the browser, and not a parity gap:** the
layout (cytoscape's circle then `cose`), click-to-latch focus and Esc's
order, dimming, the hover title, and marking which hops of a path lie
outside the current origin filter. The last one is needed because the
CLI refuses `--path` with `--origins` (the stored next-hop matrices
span the whole graph, `core/corpus/discover/__init__.py:124`): the view
asks for the path without `origins` and marks hops against the topics
it already shows, as the standalone app says it does.

**Dropped by design, also not a gap:** the standalone app's fallbacks
that compute a field missing from an old artefact in the browser. The
webapp refuses as the terminal does (`NotFound`, naming `enrich
--stages topic-graph`).

## B. How the view is built (#1277)

### B1. Routes

| Route | Serves | Census |
| --- | --- | --- |
| `GET /api/corpus/discover/graph` | `build_app_payload()`, renamed `build_topic_graph()`; `origins` filters what is returned, as `--app --origins` filters what ships | `WEBAPP_ONLY`, kind `SUPPORT`: no CLI leaf prints the whole graph |
| `GET /api/corpus/discover` | `build_discover()` with the CLI's parameters except `out`, `html`, `app` (`rows.py:186`'s list); one payload type per view (`DiscoverPayload`'s union) | **row 6**, `POSTPONED` becomes routed; one case per view (eight) |

Rows 8 and 9 get no route; section C deletes them.

Every request goes through `api/client.ts` and its generated
validators (#1276). No new core function computes anything: every view
above already has a Python implementation and a terminal twin
(#708, #709, #713 to #716). If one of P1 to P9 turns out to need
data no `DiscoverPayload` carries, the payload grows in the core and
its schema is regenerated; the browser never derives it.

### B2. The screen

**Layout: Design A, chosen by the owner on 2026-12-05.** The wireframes
are on `issue-assets/webapp-layout`, `wireframes/proposals/topics-switch-1277.png`
(board `H1` of `wireframes/src/proposals-1277.html`). The rejected
options were three single-view designs (`T1` to `T3`) and two other
table-first designs (`H2`, a preview graph beside the table; `H3`, the
table narrowing to a list beside the canvas).

- **Two views of one screen**, loaded on first visit like every other
  screen (`router.ts`), linked from the landing page and the explorer:
  - **Table view**, `#/topics`, which the page opens on: a sortable topic
    table grouped under the Groups cut (columns Pin, Topic, Papers,
    Origin, Role, Links), the search filter, the Nodes and Edges pickers
    and the Groups slider. A pair row offers the two paths, Why no edge,
    the disagreement grid and Uncovered once two topics are pinned. A
    Details column on the right shows the selected topic or the pair's
    answer, and the Agent keeps its column.
  - **Graph view**, `#/topics/graph`: board `T2`'s layout. One toolbar
    over the canvas (search, pinned chips, Nodes, Edges, Groups), the
    pair row under it, an inspector column, and the Agent column.
  - A **Table | Graph switch** in the screen's header, in the same place
    in both views. On a phone the switch sits above the table, and the
    graph view fills the screen with details in a bottom sheet.
- **Every setting survives the switch, both ways (owner, 2026-12-05).**
  One Pinia store holds the screen's state, and both views read and
  write only that store: the pinned topics, the selected topic, the
  Nodes (origins) and Edges (families) choices, the Groups cut, the
  disagreement grid's inflation, the open answer (path and its family,
  why, grid, uncovered) and the search text. Switching changes the
  route, never the store. The table's sort and the canvas's zoom and
  pan are kept as well, per view, so going back lands where you left.
  The store's state is also in the route's query, so a reload or a
  shared link opens the same state in either view. Tests: for every
  setting, set it in one view, switch, check it in the other, change it
  there, switch back and check again; and one test that loads a URL with
  every setting in its query.
- `cytoscape@3.34.2` from npm (the version `assets/webapp/vendor/`
  holds today), pinned in `frontend/package.json`, in the screen's own
  chunk so the 150 KB initial budget is untouched (#1274 already
  counted 435 KB here). `THIRD-PARTY-NOTICES.md` names the npm package
  beside the vendored copy until S6 removes the copy.
- Colours from `tokens.css` only, read with `getComputedStyle` for
  cytoscape's style sheet (#1274's rule against `cy_style.js`'s
  duplicate palette).
- The chips, pickers, slider and panel are shadcn-vue components; the
  panel reuses the explorer's `DetailPane.vue` where it shows a paper,
  and a paper node's citekey links to `#/paper/<key>`.
- 100% line and branch coverage in vitest, as the rest of `frontend/`.

### B3. Facts to measure, recorded in the PR

1. **CSP.** Whether cytoscape runs under the server's `style-src 'self'`
   and `script-src 'self'` (it sets styles through the CSSOM, which the
   header does not block, but this is measured, not assumed). If it
   does not, the work stops and asks: a CSP change is #1284's.
2. **Latency.** A row-6 request for `hops=2` and for `groups=N` on the
   largest corpus at hand, server side. The slider asks on release, so
   only a slow single request matters.
3. **The chunk size** of `#/topics`, and that the initial bundle did not
   grow.

### B4. Slices of the one PR

Each a commit; the full suite and vitest pass after each.

1. **S1** this plan; the two `GET` routes, their cases, the renamed
   builder; `cytoscape` added to `frontend/package.json`.
2. **S2** both views and the switch, with the shared store and its
   round-trip tests; the table, the canvas, P1 and P2. First thing:
   prove in a browser that cytoscape adds no `<style>` under the CSP.
3. **S3** P3 in both views: search, pins (ticks in the table, chips on
   the canvas), rings, the Details column and inspector.
4. **S4** P4, P5, P6.
5. **S5** P7, P8, P9; `docs/EXPLORE-WEB.md` rewritten for the webapp.
6. **S6** section C: the removal, its docs (D), the MAJOR bump.

## C. What the removal (S6) removes

### Code and assets

- `assets/webapp/*.js`, `index.html`, `style.css`, `vendor/` (twelve
  scripts, the stylesheet, the vendored copy of cytoscape and its
  README). **Not** `assets/webapp/app/`, the SPA's build output, whose
  cytoscape is the npm package #1277 adds.
- `core/corpus/discover/_app.py` (`APP_FILES`, `write_app`,
  `write_app_dir`), after `build_topic_graph()` has moved out of it.
- `core/corpus/discover/_page_template.py`, and from `_page.py`
  `build_html`, `write_page` and whatever only they call
  (`dendrogram_order` today). `build_payload` stays: the graph route
  is built on it.
- `core/corpus/discover/_export.py` and `ExportFailed`: its two views
  are the two exports.
- The `app` and `html` parameters of `build_discover` and `INVOCATION`;
  `--app` and `--html` in `cli/corpus/discover.py`;
  `assets/schemas/corpus/discover.params.json` regenerated.
- Rows 8 and 9 in `core/policy/rows.py`, the tier table and the census;
  the `Bash` allowlist entry is unchanged (it covers the verb).
- The sample project's `content/topic_map.html` and its row in
  `docs/examples/README.md`.
- `THIRD-PARTY-NOTICES.md`'s entry for the vendored copy (the npm
  entry stays).

### The browser twins

The six algorithms of the issue all live in `assets/webapp/` and go
with it: `computePath`, `computeCluster`, `egoStats`, the
hypergeometric tail in `absence.js`, `cutTree`, `hopsFrom`, and the
hand-written shape check `payload.js` (#855). Their Python twins
**stay**: the terminal views and the webapp's routes are built on them.

### Tests and tooling

- `tests/topic_app/*.test.js` (`page_template.test.js` included),
  `fixture.js`, `headless.js`.
- The case files stay as fixtures of the Python tests that read them,
  moved to `tests/core/corpus/cases/`: `brokerage_cases.json`,
  `cut_cases.json`, `hop_cases.json`, `mcl_cases.json`,
  `path_cases.json`, and `hypergeometric_cases.js`, rewritten as
  `hypergeometric_cases.json` so `test_webapp_hypergeometric.py`
  (renamed `test_topic_hypergeometric.py`) stops parsing JavaScript
  with a regex. Their readers: `test_enrich_topic_{brokerage,mcl,paths}.py`,
  `test_discover_{groups,hops}.py`, and the references in
  `core/corpus/enrich/topic_*.py` and
  `core/corpus/discover/_{hops,groups,absence}.py`.
- `tests/cli/corpus/test_discover_app.py`,
  `tests/core/corpus/test_discover_app.py`,
  `tests/cli/corpus/test_discover_page.py` (its `build_payload` cases
  kept, moved beside the graph route's tests), the `--html` and `--app`
  cases in `test_discover_origins.py`, `test_discover.py`,
  `test_decide*.py` and `test_write_census.py`, and
  `test_wheel_contents.py`'s `TOPIC_APP` check.
- `scripts/webapp_code_standards.js` (the C1/C2 ratchet), the root
  `package.json` and `package-lock.json` (acorn only), `release.py`'s
  exclusion of them, CI's "Install webapp dev dependencies" and "Test
  the webapp modules" steps, and the same line in
  `scripts/check_local.sh`. The OpenCode plugin step uses
  `node --test` with no npm install, and stays.

The removal PR re-runs this search and lists every remaining hit with
a reason (`draft render`'s own outputs and other `--html...` flags are
not this):

```console
rg -n -e "topic_app" -e "assets/webapp/[a-z]" -e "--app" -e "--html" \
   -e "topic_map" -e "write_app" -e "write_page"
```

## D. Docs

| When | File | Change |
| --- | --- | --- |
| S5 | `docs/EXPLORE-WEB.md` | Rewritten for `#/topics`: same nine sections, each naming its CLI twin, screenshots re-shot from the webapp |
| S1 | `docs/CLI.md` | Row 6 in the webapp table |
| S6 | every doc the `rg` above lists (16 docs and `DEVELOPER-AGENTS.md` on 2026-12-05) | Every mention of the two exports, `assets/webapp/*.js`, the ratchet and `tests/topic_app` removed or rewritten; `TOPIC-DISCOVERY.md` loses "The graph page" and "The interactive app" |
| S6 | `.claude/skills/demo-recorder/` (`tour.sh` step 37, `capture_topic_map.js`, `SKILL.md`), `docs/DEMO.md` | The tour drops the `--app` step; the topic-map capture drives `#/topics` in a running webapp instead of opening `topic_map.html` |

## Coverage

Python stays at 100% line and branch; `frontend/` stays at 100% under
vitest. The `node --test` coverage of `assets/webapp/*.js` ends with
the code it measured.

## Risks, and what the plan rules out

- **Retiring before parity.** Guarded by A's checklist: S6 starts only
  when every line has its tests, and the PR body maps each line to them.
- **The view quietly computes.** Ruled out by B1: every number comes
  from a route; review greps `frontend/src/topics/` for the six
  algorithm names.
- **No hand-off file remains, and no release warns first.** Accepted by
  the owner; 9.0.0's release notes say what went and what replaces it.
- **The census.** If #1273 lands first, its rows 6, 8 and 9 name
  #1277; this PR routes row 6, deletes rows 8 and 9, and moves the
  pinned counts.
- **No citekey is generated.** The view shows citekeys only as the
  payload carries them; tests use the sample project's keys.

## Questions for the owner

None open. Q1 (`--html` in the webapp) fell away when the owner chose
to remove `--html`. Q2 (when the removal starts) was first answered
(a), a release in between, then replaced by "at one go": one PR.
