# Gate an assembled book.tex from the webapp's book screen (#1395)

Status: **design; written 2026-12-03, awaiting the owner's approval**

**Written for** whoever implements #1395 in one PR. A candidate
implementation of this design is already on branch `1395-gate-book-tex`
(PR #1400, unmerged), built before the plan by mistake. It stays
unmerged until this plan is approved, and changes to match whatever the
owner decides below.

**Assumed:** WA-1 (#1261) and #1343 are closed. The book screen
(`BookScreen.vue`, `StopPanel.vue`), the action table
(`actions/actions.ts`) and `GET /api/draft/gate` (`webapp/drafts.py`)
are as on `main` at `35e40c804`.

## Intent

Section H of #1343's plan puts Gate on the Assemble stop, on `book.tex`.
PR #1389 left it out because the gate route takes only drafts. The CLI
already gates the assembled book, so the webapp is behind it. An author
should be able to gate the whole book from the book screen without
opening a terminal.

## A correction to the issue's premise

The issue says the file is `content/drafts/<book>/book.tex` and asks
that the route "still refuse any path outside `content/drafts/`". The
assembled book is not there:

- `draft render` and the book-assembler skill (step 6) write and gate
  `content/rendered/<book>/book.tex`.
- The pipeline's Assemble stop looks for the same file
  (`core/draft/spec/_pipeline.py`, `_book_tex`: the book's directory
  mirrored from `content/drafts/` to `content/rendered/`).

So a route that takes the file's path and also refuses everything outside
`content/drafts/` cannot gate the real `book.tex`. Decision 1 below
resolves this.

## Goals

- The Assemble stop shows **Gate**. Once `book.tex` exists it runs the
  citation gate on it, and the result shows in the read sheet, the way
  Gate does on a chapter.
- Before assembly, Gate is drawn disabled in the screen's existing "Not
  yet available in the webapp" style (aria-disabled, dashed, focusable,
  described by `WHY_ID`), never naming an issue or PR. Clicking it sends
  no request.
- The route answers what `draft gate content/rendered/<book>/book.tex
  --json` prints, refusals and exit code included.
- Anything the person supplies that lies outside `content/drafts/` is
  refused with 422 before the core runs.
- Gating writes nothing: `CHITRAGUPTA_GATE_CALLER` stays unset, and the
  no-write tests (#1269) cover the new input.

## Non-goals and anti-goals

- No separate `/api/book/gate` route. One route per CLI command is
  #1338's parity rule, and the issue rejects a separate route.
- No change to the gate itself, and no new check promoted into a gate.
- No Assemble *write* (that stays `ready: false`).
- **Anti-goal:** the browser working out the rendered path. The server
  owns path rules; the front end sends the book it already has.

## Decisions for the owner

1. **How the route names the book.** (Recommended: **A**)
   - **A. `GET /api/draft/gate?book=content/drafts/<book>`.** Validated by
     the `book_problem` bound the other book routes use. The server
     resolves it with the pipeline's own resolver (made public as
     `book_tex`) and calls `build_gate` on that path. Nothing the person
     types is outside `content/drafts/`, and the file gated is exactly
     the one the Assemble stop reports on. Exactly one of `draft` and
     `book` is accepted. This is what PR #1400 does.
   - **B. Let `draft=` also accept `content/rendered/<book>/book.tex`.**
     Closer to the CLI's argument, but it widens the route's path bound
     to `content/rendered/`, which the issue rules out, and the browser
     has to know the rendered path.
2. **When Gate is enabled.** (Recommended: when the stop is `assembled`
   or `stale`.) Those are the two states where `book.tex` exists; in
   `blocked` and `ready` it does not. The alternative is a new field on
   the pipeline payload saying whether `book.tex` exists, which is a
   schema change for information the state already carries.
3. **The version.** (Recommended: MINOR, 7.8.2 → 7.9.0, since it is new
   functionality and the issue's only PR.) If you want #1395 and #1397
   to ship as fix versions, as #1396 did, it is a PATCH (7.8.3). Either
   way, nothing is tagged or released without your say-so.

## Approach (with decision 1A)

- **Core.** Rename `_book_tex` to `book_tex` in
  `core/draft/spec/_pipeline.py`. No behaviour change.
- **Route.** `gate(request, draft=None, book=None)` in `webapp/drafts.py`.
  If both or neither are given: 422. `refused(..., draft=, book=)`
  checks the bounds. Path = `draft` or
  `draft_relpath(book_tex(Path(book)))`, then
  `build_gate([path], write_scope=READ)` on the core thread as now. A
  missing `book.tex` is `draft gate`'s own `not_found` refusal (HTTP 404,
  exit code 2), as on the CLI.
- **Front end.**
  - `reads.ts` gains `gateBook(book)`.
  - The `gate` action's `where` gains `"assemble"`.
  - `ActionsBar` takes an optional `off` list, and `ActionButton` takes
    an `off` flag OR'd with the existing write rule, so `unavailable()`
    keeps its one-argument form.
  - `StopPanel` passes `["gate"]` unless the Assemble stop is `assembled`
    or `stale`.
  - `BookScreen`'s Gate handler calls `gate(draft)` on a chapter and
    `gateBook(book)` on a stop.
- **Docs.** `docs/SECURITY.md`'s sentence on the draft-steps and book
  routes says the gate takes a draft or a book, and gates a book's
  rendered `book.tex`.

## Tests (success criteria → evidence)

| Criterion | Evidence |
| --- | --- |
| Working Gate once `book.tex` exists, disabled before | vitest: each of the four Assemble states; e2e: disabled on the sample's `blocked` stop |
| Route = `draft gate <book.tex> --json`, exit code included | `test_webapp_steps.py` parity: `book=` with no `book.tex` (refusal, exit 2) and with one (a copy of the sample's own `trust-chapter.tex`) |
| Outside `content/drafts/` refused before the core | the 422-before-core table gains `book=content/rendered/...`, `..`, both parameters at once, and an empty `draft` |
| Nothing written; axe clean | no-write check on the new inputs; the book e2e's axe sweeps (light/dark, 1440/1024/375) with Gate on screen |
| vitest 100%, Python 100% | `check_local.sh`, full `pytest --cov` |
| No citekey generated | the fixture copies a sample draft; no key is written by hand |

The parity helper `_same` maps HTTP status to exit code with a fixed
table (`404 → 1`), which is wrong for `draft gate`'s `not_found` (exit
code 2). It should compare the CLI's exit code with the refusal's own
`exit_code` instead. The documents must still be equal.

## Left to the builder

- Whether the e2e suite also covers the *enabled* Gate. That needs the
  sample book assembled inside the test (writing and accepting its
  unwritten chapter), which is a lot of setup for one button. Parity and
  vitest cover the enabled path either way.
