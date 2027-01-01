# Stop a waiting or running check (#1808)

Status: **design, waiting for approval.** Adds to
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

**One filing step in the core.** A builder that files a report does it
inside one context. On entry it takes the draft's digest, before the
draft is read. Every file (`.md`, renders, `.json`, `.run.json`) is
written to a staging folder. On success the files are moved into place.
The moves are one by one, so a stop during them is the only partial case,
and it lasts milliseconds. The CLI uses the same builders, so Ctrl-C
there leaves the previous report too.

A check that runs other checks (`agenda`) keeps each one that finished.

**Digest.** The JSON records the digest of the draft's bytes. A report is
stale when it differs from the draft on disk; a report with no digest is
judged by file time. A later rewrite of a filed report (`agenda
--accept`, reader marking) keeps the recorded digest.

**Stop.** One route takes a draft and a check. A waiting run is removed.
A running one has its worker's input closed. The original request is
answered as **stopped**, which the page does not show as a failure. The
drain, backups and reads cannot be stopped.

**Child programs.** `pdftotext` and the `pandoc` fragment call are started
the same way as the TeX engine's programs, so a stop ends them too.

**Where Stop shows.** The Checks page (the running check, and "Run all"),
the Source cards' `support` run and the Verbatim cards' full run. It is
webapp only: the CLI has Ctrl-C.

## Also in this PR

- A single **Run** files Markdown and JSON only. **Make the PDF** and the
  options form still render. An older PDF stays on disk and is no longer
  offered.
- The full-queue refusal no longer says "slow commands".
- A finished call frees only its own duplicate guard, so a resubmitted
  read keeps its guard.
- A call submitted while the server stops is refused as stopping, not
  answered with a 500.

## Done when

- Stop ends the running check and the programs it started.
- A stopped run leaves the previous report unchanged.
- Line and branch coverage stays at 100%.
- No citekey is generated, guessed or rewritten.

## Left to the builder

Internal names, the staging folder's place, clearing a staging folder a
killed run left behind, and the button's layout.
