# Split long PDFs across parse workers

Status: **design, approved by the owner 2026-12-23.** Written 2026-12-23 against
`main` at 9.40.1. Issue #1585. One PR.
No new setting. A MINOR bump and a release, by the owner's decision.

Below, the *prose book* is a 403-page edited volume and the *formula book* a
440-page mathematics text whose pages are images dense with equations.

**Written for** whoever plans and builds this. **Assumed:** the corpus parse
(`chitragupta/core/corpus/sync_pool.py`, `pdf_text/`), the enrichment parse
(`chitragupta/core/corpus/enrich/docling_parse.py`, `_docling_pool.py`) and
docs/PARALLELISM.md.

## Why

One document is one job on one worker, so a book sets the length of a sync, and
a slow enough one is abandoned. On 2026-11-24, a 440-page
mathematics book was the last of 639 documents and hit `[parser].stall_timeout`.

**Goals.** A long PDF is parsed by many workers and still yields one `.txt`, one
`.md` and one passage sidecar, like any other document.

**Non-goals.** Speeding up formula recognition. Splitting for `pdftotext`, which
is already fast. Resuming a half-parsed book on the next run.

**Anti-goals.** Never write a parse with pages missing. Never report a page
number that is not the PDF's own. Never change how a short paper is parsed.

## Measured, 2026-12-23

96 CPUs, 6 A40s, docling 2.152.0, OCR and formulas on. Throwaway script, one run
each; times include loading the models but not joining the pieces.

| Document | Pieces | Workers | Time |
| --- | --- | --- | --- |
| 15-page paper | whole | 1 | 12 s |
| Prose book, 403 pages | whole | 1 | 396 s |
| same | 17 pages | 24 | 104 s |
| same | 5 pages | 24 | 103 s |
| same | 5 pages | 48 | 147 s |
| Formula book, 440 pages | 17 pages | 24 | none done in 560 s, stopped |
| same | 5 pages | 24 | 2,546 s, complete |

- The joined prose book kept all 403 pages, 24 tables and 156 pictures.
- With 17-page pieces, 20 pages differed in wording from the whole parse, 19 of
  them beside a cut. The usual cause is a paragraph crossing the cut and left in
  two. Docling joins those itself when it sees both pages.
- The formula book completed in 42 minutes, with all 440 pages. Its median
  5-page piece took about 470 s and its slowest 1,650 s, close to the 1,800 s
  stall limit. Three formulas were left undecoded.

## Approaches

1. **Split automatically inside the shared pool. Chosen by the owner,
   2026-12-23.** Costs new joining code.
2. Raise `stall_timeout`. No code, but books stay slow.
3. Split, and turn formulas off for long books. Fastest, but equations are lost.

## Design

**Piece size adjusts itself; there is no setting (owner, 2026-12-23).** Every
split PDF starts with 10-page pieces. Pieces are cut only when a worker is free
to take one, so later pieces can differ in size from the first:

- as each piece lands, its seconds per page are recorded for that PDF;
- the next piece is sized to take half the piece limit below (225 s by default)
  at the median rate so far, kept between 2 and 20 pages;
- a piece that timed out counts too, at the limit divided by its pages;
- until a first piece lands, pieces stay at 10 pages.

At the rates measured above, the formula book would drop to about 2 pages a
piece and the prose book would rise to 20, which means fewer cuts to mend. The
start size and the 2 and 20 bounds are the owner's (2026-12-23); the half is a
proposal. All are constants in the code. Only halving a timed-out piece goes
below 2 pages.

A PDF is split when it is longer than four starting pieces, so ordinary papers
are parsed whole, as now. `[parser].workers = 1` never splits.

**When.** Only with docling and a pool of more than one worker. The worker count
is sized on jobs, counting a split PDF as its number of starting pieces;
otherwise a book synced alone gets one worker.
Page counts come from `pypdfium2`, already in the `enrich` extra. If the count
fails, the PDF is parsed whole and docling reports any real fault.

**Pieces.** Each is a job calling `convert(pdf, page_range=(first, last))` with
today's converter, device claim and CPU fallback. Pieces queue beside ordinary
papers, longest documents first. Each piece's `DoclingDocument` goes to a
temporary directory as JSON, removed when the book finishes, fails or is
interrupted.

**Joining.** When the last piece lands, a worker:

1. joins them in page order with docling's `DoclingDocument.concatenate`;
2. checks that every page of the PDF is present exactly once under its own
   number, and fails the document if not;
3. mends each cut with docling's own rule: the last body paragraph before it and
   the first after it become one if the first ends in a lowercase letter, comma
   or hyphen and the second starts with a letter. Headers, footers, captions,
   footnotes, tables and pictures between them are skipped;
4. writes the outputs through the code that writes them today.

**Both parses.** `corpus sync` and the enrich stage share the splitting and
joining code. Enrich crops figures once, from the joined document, so picture
numbers stay unique. It records the PDF's fingerprint from before the first
piece.

**Piece limit (owner, 2026-12-23).** A piece may run for a quarter of the
timeout in `config.toml`. That is a quarter of `[parser].stall_timeout`: 450 s at
its default of 1,800 s. If `document_timeout` is set as well, the limit is a
quarter of the smaller one. If both are off, a piece has no limit.

- **Docling cannot enforce this alone.** Its own `document_timeout` is checked
  while pages are read, but not during formula recognition, which is the slow
  part. The worker needs its own deadline that stops formula recognition too,
  without losing the loaded models or breaking the pool.
- **A piece that times out is cut in half and both halves are queued again.**
  Otherwise the formula book could never finish: its median 5-page piece took
  about 470 s.
- **A single page that times out fails the book.** The error names the page and
  says to raise `stall_timeout`. As with `document_timeout` today, the book is
  not retried until `--reparse`.
- **A timed-out piece resets the `stall_timeout` clock,** as a finished one does,
  so a run is abandoned only when a worker hangs and its deadline fails too.

**Other failures.** If a piece fails for any other reason, the book fails, its
queued pieces are dropped, and the error names the page range. The retry flag
carries over from the piece. Nothing partial is written.

**Progress.** The `[3/639]` count stays in documents. A split book also logs
each piece, so a long book does not look hung.

## Done when

- The prose book, split, matches its whole parse at every cut that
  docling's rule covers, with the same tables, pictures and page numbers.
- It parses in under 2 minutes on this host.
- The formula book either completes or is reported as failed, naming the page,
  and the run goes on (owner, 2026-12-23, after the run below).
- A 15-page paper's output and time are unchanged.
- Tests cover: a failed piece, a missing page, a paragraph across a cut, a
  header between its halves, pieces shrinking for a slow PDF and growing for a
  fast one, a timed-out piece halved and requeued, a single page timing out, a
  deadline during formula recognition, both timeouts off, a failed page count,
  and Ctrl+C.
- Docs updated: PARALLELISM.md (splitting leaves "Not planned"), CONFIG.md
  and `config.toml.example` (what the two timeouts now bound), PERFORMANCE.md.

## Left to the builder

How the deadline stops formula recognition, on Windows too. Where the shared
code lives, how the join job enters the running pool, and the
piece file names.

## Known limits

- A book is not as fast as a paper. Its slowest piece sets the time, and formula
  recognition dominates that.
- The first wave is always 10 pages a piece. On the formula book most of that
  wave would probably hit the 450 s limit and be redone in halves, so the book
  could take longer than the 42 minutes measured with fixed 5-page pieces.
- One 5-page piece averaged 330 s a page, so a single page over 450 s is
  possible, and would fail the book at the default.
- Measured after the build: the formula book failed at the default, on a page
  that took over 450 s with 24 workers on 6 GPUs and 130 s alone. The owner
  chose to report the book as failed and move on, with no retry of the page.
- Measured after the build: the prose book and a paper took 181 s, not under
  2 minutes. Its slowest 10-page piece takes 96 s even alone.
- Speed varies within a book, so a slow stretch can follow fast pages.
- A list or table that crosses a cut is not mended.
