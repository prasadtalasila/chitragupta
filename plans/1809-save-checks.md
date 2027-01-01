# Checks after a save, on a pool of ready workers

Status: **approved 2027-01-01, not built.** Revised after
review. Issues: #1807, #1808, #1809.

**Written for** the person building it. **Assumed:** the webapp's slow
lane (`webapp/_spare.py`), the page's check queue
(`frontend/src/checks/runs.ts`) and the review write routes. **Not
covered here:** checks started by an agent or the CLI, edits made outside
the webapp, and live checking of unsaved text.

## Intent

A person who saves a draft should find the quick checks already current,
without those checks, or any slow one, getting in the way of work.

- **Goals:** quick checks refresh after a save; a worker is ready before
  one is asked for; a slow check never delays a quick one; a waiting or
  running check can be stopped; each automatic check can be turned on or
  off; a language server can later drive the same runs.
- **Non-goals:** live checks while typing; keeping the queue across a
  restart.
- **Anti-goals:** a save that feels slower; a click refused because of an
  automatic run; a report that reads as current for text it never read.

## Approaches

| Approach | Trade-off |
| --- | --- |
| **The webapp's own save queues the checks** (chosen) | Smallest; misses edits made outside the webapp |
| The server watches drafts | Catches every edit; needs a watcher and a queue with no page to own it |
| Refresh when the Checks page opens | Least CPU; the person waits |

## Ready for a language server

Decided earlier: checks share one contract in the core, and a language
server is a later translation layer over it. The live-checks design
(spelling first, not yet approved) defines that contract: findings with
start and end line and column, and a timing per check (typing, save,
demand).

- **The core decides what a save runs**, from one table (check, timing,
  cost class, default) and the settings. The page reports that a draft
  was saved, as an editor's `didSave` does, and is answered with the runs
  queued.
- **The queue knows nothing of HTTP.** It takes a draft, a check, who
  asked and the text's digest, and gives each run an identity a caller
  can stop.
- **A result names the text it read**, so a caller drops one for text
  that has since changed.
- **State is reported per run** (waiting, running, done, stopped).
- This plan defines no finding shape.

## What a save triggers today

The citation gate, inside the save; an authorship drain, queued in the
slow lane; and from the page, the Uncited cards' re-file and the Source
cards' `provenance` recheck where those cards are in use. The style check
follows on the core thread.

The new runs **replace** the Uncited re-file and the `provenance`
recheck, so the same report is never written twice. With a check's switch
off, its cards behave as today. The Verbatim cards' re-file before an
**Accept** is a click, and stays. The drain is quick and cannot be
stopped.

## What runs after a save

Warm medians on a 26,400-word survey, 2027-01-01, from the live-checks
benchmark.

| Check | Default | Cost class | Measured |
| --- | --- | --- | --- |
| `style` (runs today, on the core thread) | on | quick | 3.7 s |
| `uncited` | on | quick | 0.2 s |
| `provenance` (the recheck) | on | quick | 1.3 s, full run |
| `quotation` | on | quick | 2.3 s |
| `verbatim`, exact and skip-gram only | off | quick | 10 s, new worker |
| `synthesis` | off | quick | 0.1 s |
| `authorship` | off | quick | 0.3 s |
| `coverage` | off | slow | 26 s to 34 s |

These came from long-lived workers. The pool starts a new process for
each call, so measure that way before fixing the defaults. The
live-checks design counts a check as a save check at 5 s or less:
`verbatim` stays on only if it measures within that.

Measured in a new worker while building #1807, filing Markdown and JSON
only: `uncited` 0.4 s, the recheck 1.5 s, `quotation` 2.7 s, `verbatim`
10 s, so `verbatim` is off by default. A filed PDF changes this: the
recheck keeps it current and then takes about 43 s.

`style` runs after every save today, and when the editor opens, with no
way to turn it off. Taking it out of the list stops the run after a save
only. It files no report.

Spelling is not a check in the core yet: the editor has the browser's own
checker, always on. The live-checks design adds spelling to `draft style`
and runs it while typing, so it is not a save check and gets its switch
there.

Never automatic: full `verbatim` and `support` (minutes), `agenda` (filing it
again would overwrite the baseline `agenda-reviser` compares against),
`digest`, `union`, `figure` and `reader`.

## The pool and its queue

- `workers` processes run calls, with spares kept started and the
  builders' modules imported (33 MB each). No model is loaded ahead of
  time. The two confirmation slots and the searcher are separate.
- The first-in, first-out executor becomes a queue ordered by **who
  asked** (a click before an automatic run), then by arrival. It starts
  the **first call allowed to run**, not merely the head.
- **Priority alone does not stop slow work blocking quick work.** Slow
  calls hold at most `slow_workers`, fewer than `workers`. The defaults,
  3 and 2, keep today's two slow calls and add one worker for quick ones.
- **Every check's run goes to the pool**, clicked or automatic. The gate
  and the style check stay on the core thread.
- Quick: the checks marked quick, the authorship drain and the
  `verbatim-cards` read. Slow: the rest of what the lane serves today.
- **The queue owns the record of what is in flight**, keyed by draft and
  check, with the routes' exclusions. Today that lives in the HTTP layer
  (`app.state.writing`), where a server-started run would not be seen.
- Automatic runs have their own bound and never fill the room a click
  needs.

## Saves and clicks that meet a running check

Each draft and check has at most one run going and one waiting. A save
while one runs marks it to run once more; further saves change nothing.

A click on the same draft and check, or on a route that excludes it,
**stops the automatic run and runs**. Nothing is joined: comparing two
runs' options is not worth the code.

## Holds and permission

An automatic run follows only a person's save in the webapp. It looks
again when it **starts** whether an agent holds the draft, and is skipped
if one does, so it cannot rewrite reports in the middle of an agent's
pass.

## What a run writes

- **It keeps the filed report's own options** (`verbatim`'s `min_run` and
  `gap`, `uncited`'s `genre`, `synthesis`'s `unit`, `coverage`'s queries
  and `k`). With no filed report the defaults apply, and `coverage` takes
  the dossier's recorded queries or is skipped.
- An automatic run files Markdown and JSON only, as **Run all** does. An
  older PDF or TeX stays, and is shown as older than the report.
- **Every report records the digest of the draft it read**, and is stale
  when that differs from the draft on disk. A report with no digest is
  judged by file time, as now.

## Stopping

Designed now, because it decides what a queued run is.

- Only checks can be stopped: never the drain, a backup or a read.
- A waiting run is removed.
- A running one is stopped by closing its worker's input. The worker
  exits at once, skipping its cleanup, and stops only the programs the
  TeX engine module started, so any other child must be listed and
  stopped too.
- The caller sees **stopped**, not a failed run.
- `.json` is written atomically today; `.md` and `.run.json` are not, and
  must be.

## Settings

A new `[checks]` section, in `config.toml.example` and on the setup
screen, with environment overrides. `[webapp]` is for display only.

```toml
[checks]
on_save = true
on_save_run = ["style", "uncited", "provenance", "quotation"]
on_save_filed_only = true # only refresh reports already filed
workers = 3
slow_workers = 2          # must be less than workers
```

`verbatim`, `synthesis`, `authorship` and `coverage` may be added to the
list. As
with other settings, a running webapp refuses its core calls once
`config.toml` changes, until it is restarted.

The Source cards still file a missing `provenance` report when opened.

## Order of work

1. (#1807) The pool, the queue, the in-flight record and the slow cap.
2. (#1808) Stopping, atomic writes and the draft digest in reports.
3. (#1809) The save table, the runs after a save and the settings.

## Decided, and still open

**A save refreshes reports already filed** (owner, 2027-01-01), because
the cards and **Accept** read the filed one. The live-checks design says
otherwise and must be changed to match. It also lists `verbatim` and
`coverage` as on demand; the two need one timing table before step 3.

## Left to the builder

Internal names; how the page shows waiting and running checks, provided
each is visible and can be stopped, and none opens the console.
