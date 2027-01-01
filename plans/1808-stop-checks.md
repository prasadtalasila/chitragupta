# Stop a waiting or running check (#1808)

Status: **approved 2027-01-01** (Opus review, changes folded in). Adds to
[1809-save-checks.md](1809-save-checks.md), which stays the design for
stopping, the queue and what is never stoppable.

## Intent

A thesis author can stop a check so that it stops using their machine. A
stopped run changes nothing on disk, and no report reads as current for
text it never read.

## Approaches

| Approach | Trade-off |
| --- | --- |
| Write each report file atomically | Smaller; a stop can leave a new `.md` beside an older `.json` and PDF |
| **Write all files aside, move them in at the end** (chosen, owner, 2027-01-01) | More work; a stop leaves the previous report as it was |

## Design

**One filing step in the core.** Every review builder that files a report
(all but `reader`, which an agent runs and the webapp never queues) runs
inside one context. On entry it takes the draft's digest, before the draft
is read. Every file (renders, `.md`, `.json`, `.run.json`) is written to a
hidden folder of this run's own beside the reports, and on success moved into
place, in that order. Nothing deletes an older render: the page already hides
one that is older than the `.md`. A builder called by another (`agenda`'s
refresh) commits on its own.

**A stop against a commit.** The worker closes a commit gate before it stops.
A closed gate discards the staged files. Once the outermost moves have
started, the stop leaves the call to answer normally.

**Digest.** The filed JSON records the digest of the draft the run started
from. A report is stale when it differs from the draft on disk (report list,
cards, agenda sources, the agenda step); a report with no digest is judged by
file time. Reader reports keep their own digest per part.

**Stop.** One route takes a draft and a check, finds the write claimed in
flight for them, and stops its call. A waiting call is withdrawn. A running
one has its worker's input closed. The original request is refused with the
reason `stopped` only when no answer arrived. Reads, confirmations, the drain
and backups cannot be stopped.

**Child programs.** `pdftotext` (both calls), the `pandoc` fragment call and
the figure check's `lualatex` are started like the TeX engine's programs, so
a stop ends them. The probes that take milliseconds are left as they are.

**Where Stop shows.** The Checks page (the running check, and "Run all"), the
Source cards' `support` run and the Verbatim cards' full run. It is webapp
only: the CLI has Ctrl-C.

## Also in this PR

- A single **Run** files Markdown and JSON only. **Make the PDF** and the
  options form still render. An older PDF stays on disk and is no longer
  offered. A later automatic re-file renders only what is still current.
- The full-queue refusal no longer says "slow commands".
- A finished call frees only its own duplicate guard, so a resubmitted
  read keeps its guard.
- A call submitted while the server stops is refused as stopping, not
  answered with a 500.

## Done when

- Stop ends the running check and the programs it started.
- A stopped run leaves the previous report unchanged, and is shown as
  stopped, not failed.
- Every report records its digest, and staleness is judged by it.
- Line and branch coverage stays at 100%.
- No citekey is generated, guessed or rewritten.

## Left to the builder

Internal names, the staging folder's place, clearing a staging folder a
killed run left behind, and the button's layout.
