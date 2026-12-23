# Split long PDFs: implementation plan

> **For agentic workers:** execute with superpowers:executing-plans, inline.

**Goal:** a PDF over 40 pages is parsed by many docling workers and joined into
the same outputs a whole parse writes.

**Spec:** `plans/split-long-pdfs-design.md` (issue #1585). Read it first.

**Architecture:** a new package, `chitragupta/core/corpus/pdf_split/`, used by
both pools (`sync_pool.py` and `enrich/_docling_pool.py`). The parent keeps a
`Dispatch` that submits work only as workers free up, so a book's later pieces
are sized from its earlier ones. Workers write each piece as docling JSON to a
temporary directory. A last job joins them and runs today's output code with a
stand-in converter that returns the joined document.

## Global constraints

- C1: 25 statements a function. C2: 250 code lines a module. 100% line and
  branch coverage. Comments only for binding constraints; none in tests.
- Core never prints. No new config key, CLI flag or schema change.
- `pdf_split` imports `pdf_text`; `pdf_text` never imports `pdf_split`.
- With no long PDF in the run, every job is submitted up front, as today.
- MINOR bump; release after merge.

## Review focus

- A PDF replaced on disk while its pieces are parsed: fail, retry next run.
- A worker killed mid-book: the book is unfinished, not half-written.
- A re-parse that fails leaves no old passage sidecar behind (sync's rule).
- A paragraph spanning three pieces is joined once, not duplicated.
- Several books in one run: each keeps its own speed and its own failure.

## Tasks

### 1. `_deadline.py` (built and proven first)

`piece_limit() -> float | None`; `within(seconds, work)` raises `Overran`
(a `BaseException`) in the calling thread through `PyThreadState_SetAsyncExc`,
which also works on Windows. Spike on the formula book: stopped 0.1 to 0.3 s
after limits of 25, 5 and 2 s; the next 2-page parse took its normal 44 s and
GPU memory did not grow. Tests: no limit, in time, overrun, an overrun that
lands while stopping, asked again when swallowed.

### 2. `_book.py`: which pages next

`Book(key, job, pdf_path, pages)`, pure bookkeeping, no executor:
`next_piece() -> (first, last) | None`, `landed(piece, seconds)`,
`overran(piece, limit) -> bool` (False for a single page, else both halves
queued first), `complete`. Constants `START_PAGES = 10`, `MIN_PAGES = 2`,
`MAX_PAGES = 20`, `SPLIT_ABOVE = 40`. `long_pdfs(items) -> dict[key, pages]`
counts with `pypdfium2` and leaves out any PDF it cannot count.
`job_count(n, long) -> int` for `resolve_workers`.
Tests: 10 until a rate is known; shrink to 2, grow to 20; halves; never a page
twice or missed, over random landings and overruns.

### 3. `_piece.py`: the worker's half

`parse_piece(PieceJob) -> PieceResult`, never raises. Uses the calling layer's
own converter builder, `annotated_output`, the CPU fallback on GPU memory
exhaustion, `check_docling_status`, then writes `model_dump_json()`.

### 4. `_join.py`

`join(files, pages) -> DoclingDocument`: concatenate, refuse unless its pages
are exactly 1..N, mend each cut with docling's rule including its hyphen
handling, delete the absorbed halves in one call. `Joined(files, pages,
fingerprint).convert(pdf_path)` is the stand-in converter; it refuses a PDF
whose size or mtime changed. Tested against real `docling_core` documents.

### 5. `_dispatch.py`

`Dispatch(executor, workers, jobs, books, ...)`: `start()`, `land(future)`
(a document's result, or None for a piece), `top_up()`, `broken`, `close()`.
Books first, most pages first; a join before anything else; then other
documents in today's order. `as_they_land` gains `top_up`, called after each
landing. `interrupt_guard` gains `cleanup`, since Ctrl+C skips `finally`.

### 6. Wire in `sync`, then enrich

`sync_pool._parse_parallel` and `_docling_pool._drain` use `Dispatch`.
`extract_text` and `_extract_docling` take an optional `converter`; `parse_doc`
already does. Existing pool tests must pass unchanged.

### 7. Measure, document, ship

Real runs of both books and a 15-page paper through `corpus sync` in a scratch
project, compared with a whole parse. Docs named in the spec, version bump, full
local checks, Fable review of the branch, PR, merge on green CI, tag, release.
