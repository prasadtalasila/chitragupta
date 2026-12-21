# Authorship journal, label sidecar and `review authorship`

Status: **scope and approach chosen by the owner 2026-12-21; this design
awaits approval.** For issue #1533, one PR, a MINOR version.

**Written for** whoever plans and builds #1533. **Assumed:**
[docs/AUTHORSHIP.md](../docs/AUTHORSHIP.md), which owns the entry format,
the sidecar format, the units and the reasons. This page says which part
of it #1533 builds and where the build departs from it. **Not covered
here:** anything under [Not in this PR](#not-in-this-pr).

## Why

`review retention` re-diffs every snapshot on every call: 158.7 s at 80
snapshots (#1533). It also skips equations, code blocks and figures.
Recording each step's author once makes a report's cost independent of
history, and lets #1539 stop taking two snapshots per agent turn.

## Goals

- `review authorship` and the Read view's tint read stored labels.
- Every unit (word, displayed equation, fenced code block, figure) has an
  author. For now that is `person` or an agent run.
- Existing drafts keep their history: it is computed from their snapshots.

## Must not happen

- An agent credited with words the record cannot show it wrote.
- A command failing because the journal could not be written. A failure
  is a note, as a failed checkpoint is today.
- A label written into the draft, a model call, or any gate, agenda or
  loop acting on the numbers.

## Approaches

| | Trade-off |
| --- | --- |
| **1. Write entries at each moment** (chosen by the owner) | One labelling path for live steps and backfill; #1539 can later drop the snapshots without touching it. Touches the most places |
| 2. Catch up from snapshots | Smallest, but rests on the snapshots #1539 deletes |
| 3. Harness hooks (#1532) | Most direct evidence; three harnesses to support, and shell edits can escape |

## Departures from docs/AUTHORSHIP.md

The page is edited in the same PR to say what was built.

1. **Reports write nothing.** The page has a report append an entry, and
   also says `review` commands only read. Reading wins: a report diffs any
   unrecorded change in memory and labels it the person's, which is the
   label the next entry gives it. An agent running the report mid-run
   therefore cannot credit its own unfinished words to the person.
2. **A webapp Save writes no entry.** Unrecorded text is the person's at
   the next moment anyway, so a Save entry would add 0.7-1.8 s (one diff,
   20,533 words) for the same label. A Save only ends an open terminal
   run (below). #1483 and #1484 will need a Save entry, to replay
   accepted suggestions.
3. **A rollback needs no call of its own.** When the text returns to a
   fingerprint an earlier entry ended at, the person's step is written as
   a `restore`. Carry Undo gets the same treatment, as today.

## Moments

Three functions, in a new package `core/draft/authorship/`. Each works
under a per-draft lock, since the webapp and a terminal may both write.

| Function | Does | Called from |
| --- | --- | --- |
| `start(draft, session, turn)` | Records unrecorded changes as the person's, then marks a run open (`authorship/open.json`: harness, session, the webapp's turn id if any, when) | Wherever a run's start is marked today: `checkpoint(..., "start")`, and `mark_revision` inside a session, whether or not its snapshot is skipped |
| `finish(draft, session, skill)` | Records changes since the start as the run's and closes it. With no open run of its own, records them as the person's | `checkpoint(..., "end")` |
| `settle(draft)` | Records unrecorded changes as the person's and closes any open run | `take()`, for every snapshot except those below |

Rules:

- **A run is matched by its own mark.** A webapp turn finishes by turn id,
  because Claude's session id is not known when a new conversation's first
  turn starts; the webapp fills the session in once the harness reports
  it. Everything else matches by session. A mark with no session yet
  matches nothing but its own turn.
- **A snapshot from inside the open run's own session records the run's
  changes so far, as the run's, and leaves it open.** So a `dossier
  snapshot`, or a carry, run by the agent mid-run stays the run's work, and
  the journal knows the snapshot's text if someone rolls back to it. Any
  other snapshot is a person's act; it settles and closes the run, as a
  snapshot between start and end breaks the pair today.
- **`agent-run` snapshots never settle on their own**: `start` and
  `finish` already ran.
- **A webapp turn may contain a skill run in the same session.** The
  skill's start then records the difference so far as the turn's, and the
  skill's finish leaves the turn open, so the turn's own finish takes
  what follows. A webapp start always records earlier changes as the
  person's.
- **A webapp Save during an open terminal run** deletes `open.json` and
  diffs nothing. (During a webapp turn the server already refuses Saves.)
- **A run that never ends** leaves its words the person's, at the next
  start or settle.
- **No dossier, no record**, as with checkpoints.

## What is stored

As the page specifies, under the dossier's `authorship/`:
`journal/person.jsonl`, `labels.json`, `head.<md|tex>`, plus `open.json`.

- The person's id is the constant `person`, and an agent's `for` is
  `person`, until #1537 adds names.
- Built kinds: `edit`, `restore`. Built operations: `k`, `d`, `i`, `u`.
  A reader that meets any other kind, operation or `v` says the journal
  is from a newer version and refuses; it never guesses.
- Entry and run ids are unique without coordination between machines.
- **The three files land together**, through the redo journal carries
  already use (`core/_journal.py`), so a crash leaves all of them old or
  has the next writer finish them.
- **If `head` or `labels.json` is missing or out of step** (a co-author's
  machine, a deleted cache), the labels are rebuilt by replaying the
  journal. `head`'s raw text cannot be, since citekeys, comments and later
  edits to a kept block are never recorded; the unit list the journal
  gives stands in for it in the next diff, and an edited block is still
  matched by its place.
- `authorship/` is a subfolder, so snapshots do not copy it, rollback
  does not touch it, and bundles carry it, exactly like `versions/`.

## Units

`_retention_words.py` moves to `core/draft/authorship/` and becomes the
unit splitter. Words are found by today's rules, plus inline mathematics,
which the page counts as one word. Added to them: displayed equations,
fenced code blocks (in LaTeX, the listing
environments `blank_latex_verbatim` blanks) and figures the draft's
markers name.

Identity follows the page: a figure by name, an equation by label, and an
unlabelled equation or a code block by place, or by identical content
within a step. An edited unit is covered by a keep and keeps its creator.

**Words are diffed as their own sequence, by today's diff**, and the other
units are matched apart from them, then both are merged into one list of
operations. Mixing them, or trimming the unchanged ends first, changes
which repeated words are taken as new.

## Existing drafts

The first `start`, `finish` or `settle` on a draft with snapshots and no
journal replays the snapshots through the same labelling function, with
today's `step_of` rules choosing each author. Each run keeps its skill,
harness and session. Until then a report does the same in memory, so it
costs what it costs today and writes nothing. A draft with neither
snapshots nor journal starts as all the person's, until #1530.

## Labels that change on purpose

Backfill follows today's rules, since old snapshots show nothing more.
Live steps differ from them here:

| Case | Today | New |
| --- | --- | --- |
| A turn's words before a skill starts inside it | person | that turn |
| A run's words before its own mid-run snapshot | person | that run |
| A run started in one session and ended from another | agent | person: the record cannot show who wrote it |
| A webapp Save during a terminal run, when the Save takes no snapshot | that run | person |
| The rest of a turn whose draft was bound after it began, following a skill | that turn | person |
| Inline mathematics | not counted | a word |

## The report

`review authorship` replaces `review retention`, with no alias (owner,
2026-12-21). So do the policy rows' names (121, 122), the routes, the
schemas, the report file's suffix and the webapp's catalogue entry.

```text
author   words  equations  code  figures  written  kept  share
person      13          0     0        0       16    13    52%
agents      12          0     0        0       15    12    48%
```

- `share` is kept units over all units in the draft. All agents are one
  row. The per-section and per-run rows go.
- Notes say when an unfinished run's changes are being counted as the
  person's, and when a draft has no agent run on record.
- The text says "words written and kept", never a claim of contribution.
- The tint stays agent-only and keeps naming the skill on hover, since a
  label knows its run. An agent's equation, code block or figure is
  tinted whole.
- Reports already on disk as `<stem>.retention.*` are left alone.

## Removed

`retention.py`'s snapshot walk, `_retention_attribute.py` and
`_retention_render.py`. `step_of` survives inside the backfill.

## How we know it works

- **Same labels as before.** A frozen copy of the old labelling, kept in
  `tests/`, runs beside the new path on the same histories: every word
  label must match, live and backfilled, except for the
  [intended differences](#labels-that-change-on-purpose).
- The page's worked examples pass as tests, limited to one person.
- Replaying the journal gives the stored sidecar, after every step.
- A crash between any two writes loses no entry and mislabels nothing.
- A report leaves the dossier byte-identical.
- On #1533's 80-snapshot synthetic draft, a report on recorded text does
  no word diff. Its time goes in the PR.

## Not in this PR

| Left out | Where |
| --- | --- |
| Stopping `agent-run` snapshots; removing `dossier versions --all` | #1539 |
| Named people, `merge` entries | #1537 |
| `declare-author` | #1530 |
| Moved prose keeping its author | #1536 |
| Accepted suggestions as entries | #1483, #1484 |
| Carried text keeping its labels; until then it is whoever carried it | No issue yet |
| `corpus-reviser`'s missing start mark: a skill edit needs a bench run | #1539 |

## Left to the builder

Module split, lock helper, id format, schema type names, docs wording.
Docs that name `review retention` are swept in this PR.
