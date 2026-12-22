# Authorship journal, label sidecar and `review authorship`

Status: **approved by the owner 2026-12-22, with four fixes from a second
review, all included below, and built in PR #1543.** For issue #1533, a
MINOR version.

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

The page is edited in the same PR, so after it the two agree. Against the
page as merged in #1538, the rules that change are:

| # | Change | Why |
| --- | --- | --- |
| 1 | A report writes nothing; it labels unrecorded text the person's in memory | The page said both that a report writes and that `review` only reads. A report run by an agent mid-run would have credited its words to the person for good |
| 2 | A run's end with no matching start credits the person, not "that run" | The record cannot show who wrote it |
| 3 | A snapshot taken by the open run's own session records the run's work so far, as the run's, and leaves it open | The page credited the person |
| 4 | A snapshot a person takes closes an open run | Matches today: such a snapshot breaks the pair |
| 5 | A skill started inside a webapp turn of the same session records what came before it as that turn's | The page credited the person |
| 6 | A return to a text the journal knows is written as a `restore`, whoever's command did it | Covers text put back outside a rollback, as today |
| 7 | Entries computed rather than witnessed carry `"inferred": true` | The page called every entry without `declared_by` observed. #1541 needs to tell them apart |
| 8 | `head` is not rebuildable from the journal; the unit list stands in for it | Citekeys, comments and edits inside a kept block are never recorded |

## Limits kept on purpose

- Words typed in an outside editor while a run is open become the run's
  when it ends. The page and today's code do the same; #1532 is the fix.
  An interrupted run stays open for its own session, so its next end mark
  or snapshot claims them too. A run whose end could not be recorded is
  closed instead.
- A person who retypes a whole earlier text exactly gets its old labels.

## Moments

A new package, `core/draft/authorship/`. Every function that writes takes
a per-draft lock, since the webapp and a terminal may both write, and
first records any Save still waiting (below).

| Function | Does | Called from |
| --- | --- | --- |
| Start | Records unrecorded changes as the person's, then marks a run open in `authorship/open.json` | Wherever a run's start is marked today: `checkpoint(..., "start")`, and `mark_revision` inside a session, whether or not its snapshot is skipped |
| Finish | Records changes since the start as the run's and closes it. With no open run of its own, records them as the person's | `checkpoint(..., "end")` |
| Person's step | Records the text now on disk as the person's, or as a `restore`; leaves an open run open | After the writes of a rollback, a carry (each draft it changes) and a carry Undo |
| Save | Leaves the text before and after in `authorship/pending/`, then writes the draft and returns; both are recorded as the person's just after the response. The snapshot a Save takes records nothing itself, so no diff delays the answer | The webapp's Save |
| Snapshot | Inside the open run's own session, records progress as the run's. Otherwise records the person's step and, unless the snapshot only precedes one of the writes above, closes the run | `take()`, except for `agent-run` snapshots |

Rules:

- **A run is matched by its own mark.** A webapp turn finishes by turn id,
  because Claude's session id is not known when a new conversation's first
  turn starts; the webapp fills the session in once the harness reports
  it. Everything else matches by harness and session. A mark with no
  session yet matches nothing but its own turn.
- **A rollback or carry is a person's decision even in the agent's
  shell**: policy asks the person each time. So the text it brings is
  never the run's. The run's work before it is recorded first, by the
  snapshot those commands take.
- **A waiting Save is a file, not a queued job**, so an agent run ending
  in a terminal a moment later cannot claim the saved words, and a webapp
  that dies loses nothing: the next function to take the lock records it.
- **A webapp turn may contain a skill run in the same session.** The
  skill's start then records the difference so far as the turn's, and the
  skill's finish leaves the turn open, so the turn's own finish takes
  what follows. A webapp start always records earlier changes as the
  person's.
- **A run that never ends** leaves its unrecorded words the person's, at
  the next start or person's step.
- **A restore takes the labels of the latest entry** that ended at that
  text, when several did.
- **No dossier, no record**, as with checkpoints.

## What is stored

As the page specifies, under the dossier's `authorship/`:
`journal/person.jsonl`, `labels.json`, `head.<md|tex>`, plus `open.json`
and `pending/`.

- The person's id is the constant `person`, and an agent's `for` is
  `person`, until #1537 adds names.
- Built kinds: `edit`, `restore`. Built operations: `k`, `d`, `i`, `u`,
  and `m`, new to the page: an equation, code block or figure that moved.
  The page called such a unit the same one but gave no way to write it.
  A reader that meets any other kind, operation or `v` says the journal
  is from a newer version and refuses; it never guesses.
- Entry and run ids are unique without coordination between machines.
- **The entry is written first, then `head`, then `labels.json`.** A
  half-written last line is ignored, and the next append starts on a
  fresh line.
- **If `head` or `labels.json` is missing or behind** (a crash, a
  co-author's machine, a deleted cache), the labels are rebuilt by
  replaying the journal. For `head`, the draft on disk serves if its
  fingerprint matches the last entry; otherwise the unit list the journal
  gives stands in, and an edited block is still matched by its place.
  This is needed for a co-author's machine anyway, so no transaction over
  the three files is.
- `authorship/` is a subfolder, so snapshots do not copy it, rollback
  does not touch it, and bundles carry it, exactly like `versions/`.

## Units

`_retention_words.py` moves to `core/draft/authorship/` and becomes the
unit splitter.

| Unit | Markdown | LaTeX |
| --- | --- | --- |
| Word | Today's rules, plus `$...$` as one word | Today's rules, plus `$...$` and `\(...\)` |
| Equation | A fence under `<!-- math -->`, or `$$...$$` | `\[...\]`, `$$...$$`, or the display environments today's rules skip |
| Code block | Any other fence, except a raw LaTeX one, whose words count as today | `verbatim`, `lstlisting`, `minted` |
| Figure | A `<!-- figure: name -->` marker | A `% figure: name` comment or the `\input` above it, once |

Mathematics written in backticks looks the same as inline code, so
neither is counted. An equation's label is its `<!-- equation: id -->`
marker or `\label{}`.

Identity follows the page: a figure by name, an equation by label, and an
unlabelled equation or a code block by place, or by identical content
within a step. An edited unit is covered by a keep and keeps its creator.

**Words are diffed as their own sequence, by today's diff**, and the other
units are matched apart from them, then both are merged into one list of
operations. Mixing them, or trimming the unchanged ends first, changes
which repeated words are taken as new.

## Existing drafts

The first function to write for a draft with snapshots and no journal
replays the snapshots through the same labelling, with today's `step_of`
rules choosing each author. Each run keeps its skill, harness and
session. Until then a report does the same in memory, so it costs what it
costs today and writes nothing.

- Each draft has its own dossier and journal, so old drafts are converted
  one at a time, when first touched, and never affect each other.
- Every entry computed this way is `inferred`, and stays in the journal
  when a declaration later covers it (#1541).
- A rollback converts the draft first, through the snapshot it takes, so
  the text it returns to is one the journal knows.
- A draft with text but neither snapshots nor journal gets one `inferred`
  entry giving all of it to the person, until #1530.

## Labels that change on purpose

Backfill follows today's rules, since old snapshots show nothing more.
Live steps differ from them here:

| Case | Today | New |
| --- | --- | --- |
| A turn's words before a skill starts inside it | person | that turn |
| A run's words before its own mid-run snapshot | person | that run |
| A run started in one session and ended from another | agent | person: the record cannot show who wrote it |
| The agent's words after a webapp Save during a terminal run | person, or all that run's when the Save takes no snapshot | that run; the saved words are the person's |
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
  row. The per-section and per-run rows go, and with them CW-9's (#1491)
  first-draft number, which stays computable from the journal.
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
- A rollback or carry run in the agent's shell mid-run never becomes the
  run's, and what the run writes afterwards still does.
- A report leaves the dossier byte-identical.
- On #1533's 80-snapshot synthetic draft, a report on recorded text does
  no word diff. Its time goes in the PR.

## Not in this PR

| Left out | Where |
| --- | --- |
| Stopping `agent-run` snapshots; removing `dossier versions --all` | #1539 |
| Named people, `merge` entries | #1537 |
| `declare-author`, and its reach over inferred entries | #1530, #1541 |
| Moved prose keeping its author | #1536 |
| Accepted suggestions as entries | #1483, #1484 |
| Carried text keeping its labels; until then it is the person's | No issue yet |
| `corpus-reviser`'s missing start mark: a skill edit needs a bench run. Its words count as the person's | #1539 |

## Left to the builder

Module split, lock helper, id format, schema type names, docs wording.
Docs that name `review retention` are swept in this PR.
