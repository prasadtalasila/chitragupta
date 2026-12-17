# Private recordings: a real project's drafts

`scripts/private_run.sh OUT [--only-working]` records the demo on the
drafts in `content/drafts/` of a real project (`SRC`, default
`/workspace`). Nothing in it is published, so it may show the person's
own drafts. Pass the venv python as `PY`.

## What it does

1. **Discover** (`discover.py`). Copies the project's config,
   bibliography, ledger, drafts, dossiers and specs to a throwaway
   directory, so no command runs in, or imports from, the real project's
   folder. In the copy it runs the gate on every draft, `spec align` on
   every book and dry-run `draft carry` on candidate pairs, and writes
   `discovery.json`: `focus` (a gate-passing draft with a dossier and the
   most citations), `book` (the first whose outline parses), `carry`
   (`source`, `section`, `target`: the first pair a dry run accepts) and a
   row per draft. A choice nothing supports is null.
2. **The terminal tour** (`private_tour.sh`), recorded by asciinema at 80
   columns. It attempts every CLI verb, the ones that write or approve
   (`spec sign`, `unit accept`) in the copy only, and `install` with `HOME`
   in the copy. Every step is tried, with a time limit; one that fails is
   shown as it failed, and `report-cli.json` lists each step with its
   heading (`marker`), `ok` and the first line of the failure.
3. **The webapp tour** (`webapp_private_tour.test.ts`) at both sizes.
   Each step (home, read, gate, carry, book) is tried with a short wait,
   the page is reset after a failure, and `report-<size>.json` lists each
   step with the range of frames it recorded. The server runs on the same
   kind of copy. A host path on screen fails the run.
4. **Render and combine** as for the published demo: `cli-`, `webapp-` and
   `demo-<size>`.

## Coverage: what a tour must show

The webapp tours run every screen the webapp lists: Activity, every
Corpus view (`corpus/views.ts`) and every draft step
(`workspace/catalogue.ts`), read by `scripts/tour_features.ts`, so a new
view or step is recorded without a script change. Sync and Enrich are opened
and not started, since their logs print the project's path. The terminal
tours run every CLI verb in `core/policy/rows.py`, the private tour all of
them, except any `coverage.toml` excludes with a reason (none today).
`tests/test_demo_recorder_coverage.py` fails for a verb in neither, and
for an excluded verb a tour now runs.

## `--only-working`

One pass records everything; the cut follows it. `only_working.sh` drops
each failed step's events from the cast (`trim_cast.py`, by the heading
the step printed) and its frames from the webapp (`trim_frames.py`, by
frame range), renders and encodes them as usual, and writes
`only-working/`. The full recording stays beside it. A step is cut whole,
caption included, so a flow that breaks halfway loses the part that
worked.

## Rules

- Never edit, sign or write in the real project. The tours work on copies.
- A failed step is not a failed run; a host path on screen is.
- No citekey is written into a script: discovery reads them from drafts.
