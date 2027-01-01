# Worker pool and priority queue (#1807) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** The webapp keeps workers ready, starts a person's call before an
automatic one, never lets slow calls take every worker, and runs every check
outside the core thread.

**Architecture:** A new `webapp/_queue.py` (no HTTP) replaces the slow lane's
first-in, first-out executor. `Spares` keeps several ready processes and submits
to that queue. The in-flight record moves from `app.state.writing` into
`webapp/_runs.py`.

**Tech Stack:** Python 3.13, `threading.Condition`, `concurrent.futures.Future`,
FastAPI, pytest.

**Spec:** [1809-save-checks.md](1809-save-checks.md), approved 2027-01-01.

## Global Constraints

- `[checks].workers` default 3; `[checks].slow_workers` default 2, always less
  than `workers`.
- Never add a second core executor or raise its `max_workers` (`_executor.py`).
- `_queue.py` and `_runs.py` import nothing from FastAPI.
- Confirmation slots (`CONFIRMING = 2`) and `share` are unchanged.
- 100% line and branch coverage; at most 25 statements a function, 250 code
  lines a module.
- Tests carry no docstrings or full-line comments.
- One MINOR version above `main` at merge time. This PR merges before the
  live-checks work.

## Review Focus

- `config.toml` with `workers = 1`, or `slow_workers >= workers`: refused by
  name at start, not a pool that never runs a slow call.
- A worker process that dies while waiting in the ready set: replaced, never
  handed a call.
- A cancelled waiting call: never runs and frees its place under the slow cap
  and the bound.
- The webapp closing with calls waiting and running: waiting ones are cancelled,
  no process is left.
- The same write clicked twice while queued behind slow calls: the second still
  gets the 503 `busy`.

Each is pinned by a test in the task that owns it (tasks 1, 3, 2, 3, 4).

---

### Task 1: The `[checks]` settings

**Files:**

- Modify: `chitragupta/core/config.py` (beside `WEBAPP_MIN_PASSAGE_CHARS`),
  `chitragupta/core/settings/list_core.py` (`_reports`), `config.toml.example`,
  `docs/CONFIG.md`
- Test: `tests/core/test_config.py`

**Interfaces:**

- Produces: `config.CHECK_WORKERS: int` (env `CHECKS_WORKERS`),
  `config.SLOW_CHECK_WORKERS: int` (env `CHECKS_SLOW_WORKERS`).

- [ ] **Step 1: Write the failing tests**, in the style the file already uses to
  load a config: defaults are `3` and `2`; `workers = 1` raises
  `ConfigValueError` naming `checks/workers`; `workers = 3, slow_workers = 3`
  raises it naming `checks/slow_workers`.
- [ ] **Step 2: Run**
  `.venv-full/bin/python -m pytest -q tests/core/test_config.py -k checks`.
  Expected: FAIL, no attribute `CHECK_WORKERS`.
- [ ] **Step 3: Implement** with `_get_positive_int`, then `ConfigValueError`
  for `workers < 2` and `slow_workers >= workers`. Add the two `S(...)` rows
  (`minimum=2`, `minimum=1`), the example section and the CONFIG.md rows.
- [ ] **Step 4: Run**
  `.venv-full/bin/python -m pytest -q tests/core/test_config.py tests/core/settings`.
  Expected: PASS.
- [ ] **Step 5: Commit** "Add the [checks] settings for the worker pool".

### Task 2: The priority queue

**Files:**

- Create: `chitragupta/webapp/_queue.py`
- Test: `tests/webapp/test_webapp_queue.py`

**Interfaces:**

- Produces:

```python
class Asked(IntEnum): PERSON = 0; AUTOMATIC = 1
class Cost(Enum): QUICK = "quick"; SLOW = "slow"

class RunQueue:
    def __init__(self, workers: int, slow_workers: int, name: str) -> None
    def submit(self, fn: Callable[..., T], *args: object,
               cost: Cost = Cost.SLOW, asked: Asked = Asked.PERSON) -> "Future[T]"
    def shutdown(self) -> None  # cancels every waiting call, waits for none
```

- [ ] **Step 1: Write the failing tests**, gating calls on `threading.Event` as
  `test_webapp_slow_lane.py` does:
  - `test_a_quick_call_starts_while_slow_calls_hold_their_cap`:
    `RunQueue(3, 2, "t")`, two running and one waiting slow call, then a quick
    one; the quick one starts, the third slow one has not.
  - `test_a_person_is_served_before_an_earlier_automatic_call`: one worker busy;
    submit automatic then person; order run is person, automatic.
  - `test_calls_asked_alike_run_in_arrival_order`.
  - `test_a_cancelled_waiting_call_never_runs_and_frees_its_slow_place`.
  - `test_a_call_that_raises_sets_the_error_and_the_worker_goes_on`.
  - `test_shutdown_cancels_the_waiting_calls`: `waiting.cancelled() is True`.
- [ ] **Step 2: Run** the new file. Expected: FAIL, no module `_queue`.
- [ ] **Step 3: Implement.** `workers` daemon-less threads on one `Condition`.
  Each takes the least `(asked, sequence)` entry **that may start now** (a slow
  one only while fewer than `slow_workers` run slow), so a blocked slow head
  never holds back a quick call. Skip entries whose
  `set_running_or_notify_cancel()` is False.
- [ ] **Step 4: Run** the new file. Expected: PASS.
- [ ] **Step 5: Commit** "Add a priority queue with a cap on slow calls".

### Task 3: `Spares` on the queue, with several ready processes

**Files:**

- Modify: `chitragupta/webapp/_spare.py`, `chitragupta/webapp/_app.py:78`
- Test: `tests/webapp/test_webapp_spare.py`,
  `tests/webapp/test_webapp_slow_lane.py`

**Interfaces:**

- Consumes: `RunQueue`, `Cost`, `Asked`; `config.CHECK_WORKERS`,
  `config.SLOW_CHECK_WORKERS`.
- Produces:

```python
Spares(warm, spawn=start, workers: int = 3, slow_workers: int = 2)
Spares.submit(called, fn, kwargs, cost=Cost.SLOW, asked=Asked.PERSON) -> Future
begin(request, mode, fn, /, cost=Cost.SLOW, **kwargs) -> Future
```

`_spare.py` is 316 lines long; if the code-lines ratchet fails, move `_Shared`,
`share` and `_pass_on` to `webapp/_spare_shared.py`.

- [ ] **Step 1: Write the failing tests:**
  - `test_as_many_spares_as_workers_are_started_ahead`: after `prime()` with a
    counting `spawn`, 3 started; taking one starts one more.
  - `test_a_ready_spare_that_died_is_replaced_not_used` (extend the existing one
    to several).
  - `test_a_quick_call_runs_beside_two_slow_ones`.
  - `test_automatic_calls_never_fill_the_room_a_person_needs`: with
    `AUTOMATIC_QUEUED` automatic calls waiting, the next automatic raises
    `Full`, a person's is accepted.
  - `test_close_leaves_no_ready_spare_running`.
- [ ] **Step 2: Run** both files. Expected: FAIL on the new tests only.
- [ ] **Step 3: Implement.** `_ready` becomes a list of `(Popen, env)`; a stale
  or dead one is killed when met. `SLOTS` goes; the person bound is
  `workers + QUEUED`, and `AUTOMATIC_QUEUED = 8` counts automatic calls apart.
  Update the existing tests that read `SLOTS` to `workers` and `slow_workers`.
- [ ] **Step 4: Run**
  `.venv-full/bin/python -m pytest -q` on `test_webapp_spare.py`,
  `test_webapp_slow_lane.py`, `test_webapp_slow_routes.py` and
  `test_webapp_serve.py` under `tests/webapp/`.
  Expected: PASS.
- [ ] **Step 5: Commit** "Keep several workers ready and queue calls by
  priority".

### Task 4: The in-flight record

**Files:**

- Create: `chitragupta/webapp/_runs.py`
- Modify: `chitragupta/webapp/_routes/__init__.py:112`, `_routes/_writes.py`
  (`in_flight`, `written`, `_released`), `tests/webapp/conftest.py:43`
- Test: `tests/webapp/test_webapp_runs.py`

**Interfaces:**

- Produces:

```python
class InFlight:
    def claim(self, key: str, draft: str, path: str, excludes: tuple[str, ...]) -> Callable[[], None]
    def running(self, path: str, draft: str) -> bool
```

`claim` raises `_spare.Dropped(BUSY)` for the same key, or while an excluded
path runs on the draft; the returned callable releases. `BUSY` moves here.
`app.state.writing` holds an `InFlight`;
`_writes.in_flight(request, path, draft)` keeps its signature.

- [ ] **Step 1: Write the failing tests:** same key refused; excluded path on
  the same draft refused and on another draft allowed; `running` true until
  released; releasing twice is harmless.
- [ ] **Step 2: Run** the new file. Expected: FAIL, no module `_runs`.
- [ ] **Step 3: Implement**, keeping the release on the core future's done
  callback (a client that leaves must still meet the 409 until the call ends).
- [ ] **Step 4: Run** `.venv-full/bin/python -m pytest -q -n auto tests/webapp`.
  Expected: PASS.
- [ ] **Step 5: Commit** "Keep the record of running writes apart from the
  routes".

### Task 5: Every check in the pool, by cost

**Files:**

- Modify: `chitragupta/webapp/_routes/_writes.py`, `review_writes.py`,
  `_reads.py`, `review_reads.py:222`, `draft_text.py:223`, `_routes/__init__.py`
  (`spare_modules`), `docs/SECURITY.md` where it describes the slow lane,
  `pyproject.toml`, `uv.lock`
- Test: `tests/webapp/test_webapp_slow_routes.py`

**Interfaces:**

- Produces: `WriteRoute.cost: Cost | None = None` and
  `ReadRoute.cost: Cost | None = None`. A route runs in the pool when `cost` is
  set or its builder is slow; `None` then means `Cost.SLOW`.

| Route | Cost |
| --- | --- |
| `provenance`, its recheck, `synthesis`, `uncited`, both re-files, `quotation`, `authorship`, the `verbatim-cards` read, the authorship drain | `QUICK` |
| full `verbatim` scan, `support`, `coverage`, `figure`, `union`, `agenda`, `digest`, both baseline rechecks | `SLOW` |

- [ ] **Step 1: Write the failing tests:** one parametrised over every route in
  `review_writes.ROUTES` asserting the cost in the table; one that a quick check
  answers while two gated slow calls run; one that a second identical click
  queued behind them gets 503 `busy`.
- [ ] **Step 2: Run** them. Expected: FAIL, `WriteRoute` has no `cost`.
- [ ] **Step 3: Implement**, and include the builders of routes with a cost in
  `spare_modules()`.
- [ ] **Step 4: Run** the full suite and `bash scripts/check_local.sh`, then
  `npm run e2e:firefox` from `frontend/`. Expected: PASS. Checks that ran on the
  core thread now run in a child process, so a test that patches a builder in
  the server will no longer reach it; move such a patch into the child
  (`tests/webapp/_spare_builders.py`).
- [ ] **Step 5: Smoke test** on a copy of `docs/examples/sample-project`: start
  the webapp, run **Support** and then **Uncited**; Uncited answers while
  Support runs. Record the time of a quick `verbatim` re-file in a new worker,
  which #1809 needs.
- [ ] **Step 6: Bump the version, commit** "Run every check in the worker pool",
  open the PR.
