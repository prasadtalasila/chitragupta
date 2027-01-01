# Checks after a save, on a pool of ready workers

Status: **proposed, not built.** Written 2027-01-01. Issues: #1807, #1808, #1809.

**Written for** the person building it. **Assumed:** the webapp's slow
lane (`webapp/_spare.py`), the page's check queue
(`frontend/src/checks/runs.ts`) and the review write routes. **Not
covered here:** checks started by an agent or the CLI, edits made outside
the webapp, and live checking of unsaved text.

## Intent

A person who saves a draft should find the quick checks already current,
without those checks, or any slow one, getting in the way of work.

- **Goals:** quick checks refresh after a save; a worker is ready before
  one is asked for; a slow check never delays a quick one; any queued or
  running check can be stopped; each automatic check can be turned on or
  off.
- **Non-goals:** live checks while typing; persisting the queue across a
  restart.
- **Anti-goals:** a save that feels slower; an automatic run that refuses
  the person's own click; report files appearing for a draft nobody ever
  checked.

## Approaches

| Approach | Trade-off |
| --- | --- |
| **The page queues checks after its own save** (chosen) | Smallest; misses edits made outside the webapp |
| The server watches drafts | Catches every edit; needs a watcher and a queue with no page to own it |
| Refresh when the Checks page opens | Least CPU; the person waits |

## What runs after a save

Times are command-line runs on a 175,000-byte survey citing 174 sources,
2027-01-01.

| Check | Default | Cost class | Measured |
| --- | --- | --- | --- |
| `uncited` | on | quick | 0.6 s |
| `quotation` | on | quick | 2.6 s |
| `verbatim`, exact and skip-gram only | on | quick | 10 s |
| `synthesis` | off | quick | 0.4 s |
| `authorship` | off | quick | 0.6 s |
| `provenance` | off | slow | 44 s |
| `coverage` | off | slow | 44 s |

`synthesis` and `authorship` are cheap and default off because neither
usually names something to fix straight after a save. Never offered:
full `verbatim` and `support` (minutes), `agenda` (filing it again would
overwrite the baseline `agenda-reviser` compares against), `digest`,
`union`, `figure` and `reader`.

## The pool and its queue

- `workers` processes are kept started with the builders' modules
  imported, each replaced as soon as it takes a call. Idle cost measured:
  33 MB and 0.23 s of import each. No model is loaded ahead of time.
- The first-in, first-out executor in `_spare.py` becomes a queue ordered
  by **who asked** (a person's click before an automatic run), then by
  arrival.
- **Priority alone does not stop slow work blocking quick work**, since a
  running call is not interrupted. So slow calls may hold at most
  `slow_workers` of the pool, always fewer than `workers`. The defaults,
  3 and 2, keep today's two slow calls at once and add one worker that
  only quick calls can use.
- **Every check runs in the pool**, clicked or automatic, quick or slow,
  so each can be stopped and none holds the single core thread.
- The cost class is declared by the route, not learnt from past timings.
  Quick: the checks marked quick above, and the `verbatim-cards` read,
  which a person waits on. Slow: everything else the slow lane serves
  today (`support`, full `verbatim`, `agenda`, renders, backups) and the
  two 44 s checks.
- Confirmations keep their own slots, as now.

## Saves and clicks that meet a running check

Each draft and check has at most one run going and one waiting. A save
while one runs marks it to run once more; further saves change nothing.
The page already does this for a single report (`pending` in `runs.ts`).

A click is never refused because of an automatic run:

- the same check with the same options: the click joins it;
- different options, or a route that excludes it (a full `verbatim` scan
  over the quick re-file): the automatic run is stopped and the click
  runs.

## What an automatic run writes

- **It keeps the filed report's own options** (`verbatim`'s `min_run` and
  `gap`, `uncited`'s `genre`, `synthesis`'s `unit`, `coverage`'s queries
  and `k`). The `uncited` and `verbatim` re-files do this today; the
  others need it. With no filed report, the defaults apply, and
  `coverage` takes the dossier's recorded queries or is skipped.
- It files Markdown and JSON first. Where the report was already filed
  with a PDF or TeX, the render (about 20 s) follows as a separate slow
  run, last in the queue, so no older render is left behind for long.
- It **replaces** the Uncited cards' re-file after a save. With its switch
  off, the cards refresh as they do today. The Verbatim cards' re-file
  before an Accept is a click, and stays.

## Stopping

Designed now, because it decides what a queued call is: it needs an
identity and a state (waiting, running, done) that the page can name.

- A waiting call is removed.
- A running call is stopped by closing its worker's input. The worker
  already treats that as its server going away, stops the programs it
  started, and exits.
- Reports must survive it. `.json` is written atomically; `.md` is not
  today and must be.
- A stopped run must not read as current. Today staleness takes the newer
  of the `.md` and `.json` times (`_report_files.py`), so a run stopped
  between them would. It is judged by the `.json`, which is written last,
  whenever there is one.
- The page's **Stop** then ends the check under way, not only the ones
  after it.

## Settings

In `config.toml`, in `config.toml.example` and on the setup screen, each
with an environment override like the other settings. The webapp reads
`config.toml` at start, so a change takes effect on the next start.

```toml
[webapp]
check_on_save = true            # the master switch
check_on_save_filed_only = true # only refresh reports already filed
check_on_save_uncited = true
check_on_save_quotation = true
check_on_save_verbatim = true   # exact and skip-gram tiers only
check_on_save_synthesis = false
check_on_save_authorship = false
check_on_save_provenance = false
check_on_save_coverage = false
workers = 3
slow_workers = 2
```

## Order of work

1. The warm pool, the priority queue and the cap on slow calls.
2. Stopping, and the atomic `.md` write.
3. Checks after a save, and the settings.

## Left to the builder

Internal names; how the page shows a queued automatic run, provided it is
visible and stoppable and does not open the console.
