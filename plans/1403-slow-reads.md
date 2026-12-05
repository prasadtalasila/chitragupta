# #1403: the webapp's slow reads, each in a fresh process

Status: **built**, in the PR that also fixes #1413, as 8.7.0.
Issue #1420 extended the lane to every route of a slow verb, with dedupe
and a bound; see [1420-slow-verbs.md](1420-slow-verbs.md).

**Written for** whoever next changes how the webapp runs a core call.
**Assumed:** [1269-read-views.md](1269-read-views.md), section C (the
core executor, its six points) and fact T1. **Not covered here:** the
write routes that file the same two reports (`review verbatim scan
--write`, `review support --write`), which still run on the core
executor as a person's click; see "Left as it was".

## The decisions

1. **A fresh process per slow read, never a long-lived pool.** The
   owner chose it on 2026-12-05: "new worker is created every time",
   with one always ready. A child serves one call and exits, so no memo
   outlives a call, and a corpus sync needs no recycling: the next read
   starts from what is on disk, as a CLI run does. The cost is what a
   warm process would keep. Measured below: 5 s of a 5-minute scan, but
   about 176 s of a `review support` run, most of it the entailment
   model's load, paid again on every call.
2. **One spare, started ahead.** `Spares.prime()` starts it when the
   server starts. A read takes the spare and starts the next at once, so
   the start of a process never delays a read. A spare that died while
   waiting is replaced, not used.
3. **Two slots.** At most two slow reads run at once (`SLOTS`), each in
   its own child; a third waits for a slot. Two let a support run and a
   scan overlap without loading the entailment model three times over.
4. **Which reads.** `GET /api/review/verbatim/scan` and `GET
   /api/review/support`, marked `spare=True` on their `ReadRoute`. Every
   other read stays on the one core executor.
5. **The child is `python -P -c` calling `_spare_worker.main`**, not
   `-m`, since no submodule carries a `__main__` block,
   with the job runner's environment (`_jobs.environment()`): the
   server's interpreter and package, `CHITRAGUPTA_PROJECT` set to the
   root. The root is fixed at the child's first import of the core, so
   the worker module imports none of it at module level. The builder
   gets `write_scope=READ`, as on the core thread.
6. **What crosses the pipe.** The builder's module and name, and its
   keyword arguments, pickled, between the server and a child it
   started. The answer comes back on fd 1, which the child keeps for
   itself, sending a builder's own prints to stderr. An exception comes
   back as its class, arguments and fields, so a refusal whose
   `__init__` takes other arguments (`SpecProblems`) is rebuilt as
   itself, and the route answers as for a core call.
7. **No thread pool in the core, no lock.** The lane's two threads only
   wait on children; no core code runs on them. `config.toml` changed
   since start refuses a slow read with the same `409` as a core call.

## Measured on the owner's corpus, 2026-12-05

The largest draft, `content/drafts/survey/digital-twin-applications-survey.md`
(192 KB), on the owner's host.

| | |
| --- | --- |
| `review verbatim scan`, one process, first call | 308.4 s |
| the same, second call in the same process | 303.6 s |
| `review support`, one process, first call (model load included) | 767.5 s |
| the same, second call in the same process | 591.5 s |
| importing both builders in a fresh process | 0.11 s |
| the scan by route, in a spare, nothing else running | 292.1 s |
| a queued `GET /api/doctor` while a cold scan runs in a spare, 20 runs | median 1.40 s, p95 2.61 s, max 2.67 s |
| the same, a first run with `review support` timing beside it | median 1.43 s, p95 2.68 s, max 2.75 s |
| the same before this change (T1) | median 326 s, p95 331 s |

`GET /api/doctor` alone takes about 1.4 s on this corpus, so the
remaining wait is its own run.

## Left as it was

- **Writing the two reports.** The tier-2 write routes for `review
  verbatim scan --write` and `review support --write` run on the core
  executor, unrestricted, as a person's click, and still hold it as
  long as the read would. Moving them needs the write route's `409`
  bookkeeping and its scope carried to a child; not asked for here.
- **No timeout.** A child that never answers holds its slot until the
  server stops, as a CLI run would hold its terminal. Quick reads are
  not affected.
