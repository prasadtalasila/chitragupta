# #1420: every route of a slow verb off the core thread

Status: **built**, on branch `1420-slow-verbs`.

**Written for** whoever next changes how the webapp runs a core call.
**Assumed:** [1403-slow-reads.md](1403-slow-reads.md), which built the
lane this extends: a fresh process per call, one spare ready, two
slots. **Not covered here:** a machine-wide cap shared with terminal
runs, which the issue puts out of scope.

## The decisions

The owner decided 1 to 5 on 2026-12-05, in the issue. The rest are
choices made while building, recorded so a reviewer can tell them from
accidents.

1. **`slow` is on the verb's `Invocation`**, not on a route, so a read,
   a tier-2 write and a tier-4 write of one verb cannot drift apart.
   Set for exactly `corpus sync`, `enrich`, `review verbatim scan`,
   `review agenda`, `review support` and `draft render`, by the
   owner's judgement and with no new measurement. `results.slow(fn)`
   answers it for a builder, through any `__wrapped__` chain, so the
   parity recorder's wrappers still count. `ReadRoute.spare` is gone;
   `ReadRoute.slow` and `WriteRoute.slow` read the builder's flag.
2. **Every route of a slow verb runs in the lane.** Reads: scan,
   support and agenda. Writes: the scan and support reports, the agenda
   and its baseline recheck, the render. Tier 4: accepting an agenda
   finding. `_executor.begin` raises on a slow verb's builder, so none
   can land on the core thread by mistake.
3. **`corpus sync` and `enrich` keep the job runner.** Their flag is
   set for the record; no read, write or tier-4 route takes their
   builders (a test says so), and the job runner's own child, slot and
   streamed lines are unchanged.
4. **The parent keeps the bookkeeping.** A write's `409` key goes into
   `app.state.writing` in the server and is freed by the future of the
   child's call, not by the route, as before.
5. **A tier-4 write checks and writes in one child call.**
   `_authored.performed(home, path, arguments, expect)` runs in the
   child, finds the route by its module and path (its callables do not
   pickle), and calls `perform`: fingerprint, snapshot, builder, gate.
   The confirmation (`POST /api/confirm`) still runs on the core
   thread: it writes nothing and only reads the watched files.
6. **Identical means the same mode, builder and arguments.**
   `_spare.key(mode, fn, kwargs)` is the mode (`read`, `write`,
   `authored`), the builder's module and name, and the arguments as
   sorted JSON. `Spares.submit` keeps the keys running or waiting and
   refuses a second with `Dropped(DROPPED)`, a `503` that says it was
   dropped and did not run. A write's own refusal (`BUSY`, now worded
   "dropped", and a `503` too) is checked first, so an identical write
   meets that.
7. **A waiting call whose client left never starts.** `_spare.waited`
   waits on the call and on the request's `http.disconnect` at once
   (uvicorn does not cancel a handler when its client goes; a test
   transport does, which takes the same path). Either way it cancels
   the call's `concurrent.futures.Future`, which succeeds only while the
   call waits for a slot. A started call finishes and its answer is
   dropped. The asyncio wrapper is never cancelled itself, so a write's
   `503` lasts until its child ends.
8. **The bound is eight waiting**, beside the two running (`QUEUED`,
   `SLOTS`). One draft has nine slow routes in all (three reads, five
   writes, one tier-4); two running and eight waiting lets every one of
   them be asked at once, and the parity test that sends every read
   case together (seven slow reads) still fits. Past that, more than
   one draft's worth of minutes-long work is stacked, and the answer is
   `Conflict(FULL)`, saying the queue is full, how many are in it, and
   to ask again later. Not measured: the owner ruled out measuring.
9. **A dropped duplicate is `503`, a full queue `409`**, the owner's
   choice on 2026-12-05, so a client can tell them apart. Both keep the
   reason `conflict` (`Dropped` is a `Conflict` with another status):
   a new reason would change the closed `reason` set every document
   schema and the page validate, and the page already shows a refusal's
   own message.
10. **A spare started under another environment is ended, not used.**
    The spare is started ahead, so a change to the server's environment
    since (a `PATH` without pandoc, in the parity case that compares a
    render's refusal) would make the child answer otherwise than a call
    started now. `Spares` keeps the environment it started the spare
    with and starts a fresh one when it differs.

## Left as it was

- **No timeout**, as #1403: a child that never answers holds its slot
  until the server stops.
- **The confirmation of a slow tier-4 write** runs on the core thread;
  it is a fingerprint of a few files.
