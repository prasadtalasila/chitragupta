# ⚡ Parallelism: design and roadmap

Status: **implemented.**

This page describes how the parse path schedules its work, for someone
changing it. Which worker count to choose on your own machine is in
[PERFORMANCE.md](PERFORMANCE.md), and the rules behind this design are in
[DESIGN.md](DESIGN.md#-parallelism-and-resource-design).

## 🏷 Two words for two different things

| Term | What it means here | Where it lives |
| --- | --- | --- |
| **Parallelism** | Several documents, or pieces of a long PDF, parsed at once across several CPUs and GPUs, to cut the wall clock of **one** run. Opt-in, off by default | `chitragupta/core/corpus/sync_pool.py`, `chitragupta/core/corpus/pdf_text/`, `chitragupta/core/corpus/pdf_split/` |
| **Concurrency control** | Stopping two **separate** runs from corrupting `content/` when they overlap. Always on | `chitragupta/core/runlock.py` |

## 📍 Where parallelism lives

In the pipeline, only the PDF parse is parallel. Two entry points reach
it: `python -m chitragupta.corpus sync`, and the `docling` stage of
`python -m chitragupta.enrich`. Each keeps its own pool loop
(`sync_pool.py` and `enrich/_docling_pool.py`), so that enrichment never
depends on the core entry point, and both ask
`chitragupta/core/corpus/pdf_text/` how many workers, which start method
and which GPU.

**The two disagree on what `[parser].backend` means.** `sync` follows it;
enrichment always runs Docling. So `resolve_workers`, `worker_ceiling`,
`gpu_count` and `usable_devices` take an explicit `docling: bool`.
Reading `config.PARSER` there would hide every GPU from enrichment on a
`pdftotext`-configured host, the shipped default.

The webapp's concurrency is between requests, not a parallel stage, and
nothing below applies to it:

- Core calls run on one thread, in arrival order.
- Every `review` report the webapp files, the editor's typing checks and
  spelling suggestions, the slow verbs (`review verbatim scan`, `review
  verbatim-cards`, `review agenda`, `review support`, `draft render`,
  `draft dossier declare-author`, `draft dossier backups`), the
  every-dossier drift read behind the status bar, the check of an
  uploaded backup, and the authorship record's catch-up each run in a
  process of their own, `[checks].workers` at once (default 3), of which
  slow ones take at most `[checks].slow_workers` (default 2). At most
  eight more than `workers` run or wait (`chitragupta/webapp/_spare.py`
  and `_queue.py`).
- The confirmations of `declare-author`, `dossier restore` and measuring
  a style's papers are slow too. They run in the same kind of process,
  in two slots of their own, so a dialog never waits behind a slow verb.
  The same one asked for again while it runs is joined, not run twice.
- `corpus sync` and `enrich` share one job lane, and
  `draft book assemble` has another: one child process each
  (`chitragupta/webapp/_jobs.py`).
- Semantic searches from the Query page share one process that keeps the
  models loaded, one search at a time. It ends after ten idle minutes,
  and when a `corpus sync` or `enrich` starts, which frees the GPU for
  the parse (`chitragupta/webapp/_searcher.py`).

## 🔄 The parse path, end to end

In `sync`, the main process holds the run lock and the ledger, and:

1. calls `prestart_pool()`, so the workers' imports begin in the
   background;
2. reads the bibliography (~2.5 s) and asks the ledger which documents
   need a parse;
3. resolves the worker count and submits the documents
   biggest-file-first, because a large one picked up last would set the
   wall clock by itself. With docling, a PDF over 40 pages is
   [split](#-splitting-a-long-pdf) and goes before those;
4. each worker claims a GPU, builds one converter, and returns
   `(citekey, out_path, exception)` for each document;
5. as each result lands, writes its ledger row; at the end, reports the
   results in bibliography order, not completion order, so identical runs
   print identically.

Only the extraction crosses the process boundary: ledger writes stay
serial, because sqlite has a single writer. Enrichment works the
same way, but adopts its cached documents first, in the parent, and saves
its cache as each result lands.

## 🧩 Components

All in `chitragupta/core/corpus/pdf_text/` unless noted.

### 🧮 `resolve_workers(n_docs, docling) -> (workers, complaint)`

The minimum of what you asked for, what the machine can sustain and how
many documents need a parse, floored at 1. The last ceiling stops 12
workers paying 12 model loads to parse 3 documents. An over-large request
is **clamped and said out loud on stderr**.

### 📏 `worker_ceiling(docling)`

The machine ceiling alone: `allowed_cpus() // 4`
(`_CPUS_PER_DOCLING_WORKER`) when `docling` is true, `allowed_cpus()`
otherwise. It does not depend on the document count, so `prestart_pool`
can consult it before the bibliography is read. `allowed_cpus()` counts
the CPUs **this process may run on** (`os.sched_getaffinity`), which in a
container is fewer than the machine's.

> **The divisor of 4 is measurably too conservative**: 32 workers beat
> the 12 it permits by ~1.4x. Not yet changed; see [Roadmap](#-roadmap).

### 🧵 `docling_threads(workers)`

Divides docling's `num_threads` down so `workers × threads` fits the
machine, capped at docling's default of 4. Forcing 1/2/4/8 at 12 workers
moves a full-corpus run by only 1.9%; the division is kept because it is
correct, not for speed.

### 🔀 `process_pool_context()`

Chooses `forkserver` if the platform has it and CUDA is untouched, `spawn`
otherwise. **Never plain `fork`**: this process holds the run lock and the
ledger as live sqlite connections, which SQLite's documentation says not
to carry across `fork()`. It also measured no faster than `forkserver`.

### 🚀 `prestart_pool()`

Starts the forkserver *before* `sync` reads the bibliography, so its 3.4 s
torch/docling import overlaps the 2.5 s of reading. It declines when no
pool is coming: not docling, `workers = 1`, or a machine whose ceiling is
1 whatever was asked for.

### 🔧 `init_worker(counter, lock, devices)`

Pool initialiser. Each worker takes index `i` from a shared counter under
a lock and claims `cuda:devices[i % len(devices)]`, because a pool creates
workers lazily and numbers none of them. Without it, docling's
`AcceleratorDevice.AUTO` resolves to `cuda:0` in every process. `devices`
is a **list of cards**, not a count, so a full card stays out of the
rotation.

### 🖥 `usable_devices(docling)`

`gpu_count(docling)` narrowed to the cards with at least 2.5 GiB free (a
docling worker's ~1.7 GiB of models, its CUDA context, and margin). A
worker on a full card fails in ~19s, and the pool hands the next document
to whoever is free first, so it draws in the whole queue: in one real run,
four such workers **claimed and failed 334 of 456 documents**.

- **`CUDA_VISIBLE_DEVICES` is applied to the mapping, not just the
  count.** nvidia-smi reports *physical* indices, so with
  `CUDA_VISIBLE_DEVICES=3,1` this process's `cuda:0` is physical card 3.
- **Every unknown means "usable".** No nvidia-smi, an unreadable value, or
  a device list naming UUIDs all leave the full list in place: refusing a
  GPU without a measurement is the worse mistake.

If *every* card is full the run parses on the CPU, 4.7x slower with OCR
off and 1.8x with it on, but it finishes.

### 🛟 CUDA-OOM fallback in `_extract_docling()`

The backstop for a card filled between the check and the model load. A
parse that fails with `CUDA out of memory` (torch's
allocator) or `CUDA error: out of memory` (the driver; 240 of the 334
failures above) demotes that worker to `cpu` for the rest of the run,
with a warning, and retries the document at once. An OOM that survives
the CPU retry is `transient`. **Enrichment falls back the same way**
(`_convert()` in `enrich/_docling_document.py`), in its pool and in a serial
run; a document that still fails there is tried again by the next run.

### 🔢 `gpu_count(docling)`

`0` when `docling` is false. Otherwise reads `nvidia-smi --list-gpus`,
applying `CUDA_VISIBLE_DEVICES` by hand since nvidia-smi ignores it, and
falls back to torch only where the driver's CLI is absent, so the parent
need not import torch.

### ⏱ `as_they_land()` in `chitragupta/core/corpus/pdf_text/_stall.py`

Yields futures as they complete, abandoning the run if the **whole pool**
goes silent for `[parser].stall_timeout` (default 1800 s), with a warning
at half of it. It is not a per-document deadline, because pool-wide silence
separates a hung worker from a slow document (the slowest legitimate one
takes 246s) better than any per-document number. `sync` and the enrichment
stage's pool both use it.

A piece of a split PDF counts as a completion, and so does one that ran
past its own limit.

## 📖 Splitting a long PDF

In `chitragupta/core/corpus/pdf_split/`, for docling with more than one
worker, in `sync` and in the enrichment stage. A PDF over 40 pages is
parsed in pieces by several workers, then joined into the outputs a whole
parse writes. There is no setting.

- **Piece size.** The first pieces are 10 pages. Once one lands, the next
  are sized from that PDF's own seconds per page to take half the piece
  limit, between 2 and 20 pages. So that a piece can be sized when it is
  cut, a run with a long PDF submits only as much work as it has workers.
- **Piece limit.** A quarter of `stall_timeout`, or of `document_timeout`
  if that is set and smaller: 450 s by default. The worker enforces it
  itself (`_deadline.py`), because docling does not check its own timeout
  during formula recognition, usually the slowest step. A piece that runs
  over is halved and both halves are queued. A single page that runs over
  fails the PDF.
- **Joining.** Every page must be present once under its own number, or the
  PDF fails. A paragraph that a cut left in two is rejoined by docling's own
  rule for a paragraph that crosses a page. A list or table is not.
- **Failure.** One failed piece fails the whole PDF, and the error names its
  pages. A partial parse is never written.

The slowest piece sets the time, so a book full of equations is still slow.
[PERFORMANCE.md](PERFORMANCE.md#-a-long-pdf-split-across-workers) has the
timings.

## ♻ Worker lifecycle

A cold worker imports torch and docling (~3.2 s), builds a converter
(0.13 s) and loads the models at its first conversion (5.17 s). Under
`forkserver` the imports are inherited; the model load is per process and
shareable by no start method, which is why `forkserver` saves a fixed
1-2s and not a multiple
([PERFORMANCE.md](PERFORMANCE.md#-parserstart_method----per-worker-startup)).

The converter is **built once per worker and reused**, because
`DocumentConverter.initialized_pipelines` is an *instance* attribute: one
converter per document could reload every model per document.

## ⚖ How the worker count is decided

- `[parser].workers = 1`, the default, is a different code path, not "a
  pool of one": no pool, no subprocess, no pickling. A routine sync
  re-parses few documents, so pool setup would cost more than it saves.
- `<int>` or `"auto"` resolves to
  `min(requested, worker_ceiling(docling), n_docs)`, where a PDF that will
  be split counts as its 10-page pieces.

| Backend | Executor | Why |
| --- | --- | --- |
| `docling` | `ProcessPoolExecutor` | in-process, holds the GIL |
| `pdftotext` | `ThreadPoolExecutor` | external subprocess, releases the GIL |

### 🧠 Why there is no memory term

**RAM is not one of the ceilings**, by design: `"auto"` resolves to 24
workers on a 96-CPU host whatever its memory. A memory ceiling floors at
one worker, and a single worker whose memory grows with the document
exceeds RAM at any width, so it would make failure rarer without making
it impossible. The per-document term is bounded instead:
`chitragupta/core/corpus/enrich/_docling_crops.py` renders each figure crop and
releases it, so a docling worker peaks at about 4.2 GiB whatever the
document ([PERFORMANCE.md](PERFORMANCE.md#-memory-bounded-per-document)).
At that bound, 24 workers is ~101 GiB against 251 GB on that host.

An `available_bytes // per_worker_estimate` term could only be fitted from
one corpus on one machine, and would serialise runs on smaller hosts never
at risk.

Not covered: a cgroup CPU *quota* (`docker --cpus=2`) throttles without
narrowing the affinity mask, so set `[parser].workers` explicitly there.

## 🐛 Failure and interruption

In `sync`:

| Event | Behaviour |
| --- | --- |
| One document fails | `parse_failed`, **deterministic**: **not** retried until the file changes or `--reparse`. The batch continues |
| One document runs out of time | The same, and **named in the summary on its own line**, since the fix is `[parser].document_timeout`: raise it, then `--reparse`. A page of a split PDF that passes the piece limit counts too; there the fix is `stall_timeout` |
| The machine fails a document (`OSError`, `MemoryError`: disk full, permissions) | A **transient** failure, retried next run. The batch continues |
| A worker dies (OOM killer) | `BrokenProcessPool` takes the whole pool, so **every document without a result yet** is a transient failure. The run still writes its ledger, prints its summary, and exits nonzero |
| The pool goes silent | The watchdog abandons the outstanding documents as **transient** failures |
| Ctrl+C | `interrupt_guard` terminates workers (SIGTERM, grace period, then kill) and exits 130 |

**The enrichment pool answers a dead worker differently**: it rebuilds the
pool up to `_MAX_POOL_REBUILDS` (2) more times, halving `workers` each time
(memory pressure is the realistic cause) and resubmitting smallest-first
(the culprit was likely submitted early by biggest-first). A rebuilt pool
that lands nothing ends the loop early. `sync_pool.py` deliberately does
not do this: its unfinished documents are retried next run.

Ctrl+C needs an explicit SIGINT handler because `except KeyboardInterrupt`
around the result loop **does not work**: the process sits until in-flight
workers finish. Skipping interpreter shutdown (`os._exit`) is safe because
each result is on disk as it lands.

## 🔒 Concurrency control: one writer at a time

`sync` and `enrich` take one lock, a dedicated sqlite file
(`content/pipeline.lock.db`) held under `BEGIN IMMEDIATE`. A second run
exits 2, naming the holder's pid, host and age; readers (the citation
gate, retrieval, `corpus ledger`) are unaffected, and `kill -9` releases
it at once. [DESIGN.md](DESIGN.md#-one-writer-at-a-time) has the commit
points, the rejected alternatives and the conflict policy.

## 🗺 Roadmap

Ordered by measured benefit over risk. Figures in
[PERFORMANCE.md](PERFORMANCE.md).

### ▶ 1. Stop hard-coding `_CPUS_PER_DOCLING_WORKER = 4`

The largest known win, at ~1.4x. A docling worker occupies closer to one
CPU than four, and the target is a region: 32 and 48 workers land within
0.9% of each other over three runs each, so the fix is "a much smaller
divisor". It is blocked because it was validated on one machine and one
corpus, and a CPU-only machine would likely want a different value. It
needs a per-backend measured default, or a short calibration run.

### ▶ 2. Selective OCR

OCR costs 2.1x to 2.9x serially and 3.1x to 4.8x at 12 to 24 workers,
to recover content in a minority of documents (of 16 sampled, ~2
materially). Running it only on bitmap-heavy pages would make a global
tax per-document.

### ▶ 3. Cache the model load across runs

~5s per worker per run: irrelevant to a bulk parse, dominant for a
three-document top-up. Needs a resident pool, a large change to a batch
pipeline.

### ▶ 4. Batch inference across documents

Each worker uses ~7% of a GPU. Batching would use the cards properly, but
docling exposes no batch API, so this is upstream work.

### 🚫 Not planned

- **Threads for docling.** It holds the GIL.
- **Bit-reproducible output under load.** docling exposes no determinism
  setting, and torch's *raises* on ops with no deterministic
  implementation
  ([ARCHITECTURE.md](ARCHITECTURE.md#-what-is-reproducible-and-what-is-not)).

### ❓ Open questions

Where is the OCR optimum? It was swept only to 24 workers, and was still
improving there.

Settled: past ~32 workers the curve **plateaus rather than reversing**.
Per-worker startup (12.7% of the run at 48 workers) and host CPU (56% to
78% busy) flatten it; the GPUs, `num_threads` and the long-document tail
do not.
