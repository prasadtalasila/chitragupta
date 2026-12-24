# 🧾 Authorship provenance: who wrote each word of a draft

Status: **partly built.** #1533 built the journal, the sidecar and `review
authorship`, #1545 the labels on carried text, and #1537 named co-authors and
the merge of their work. #1530 and #1541 built declared authors, #1483
accepted suggestions from the webapp, and #1484 rewrites of selected words;
since #1539 no `agent-run` snapshot is taken. What later issues need from the
record is under [the open co-writing
issues](#-how-the-open-co-writing-issues-meet-this-design).
The design was discussed on
[#1530](https://github.com/prasadtalasila/chitragupta/issues/1530),
[#1532](https://github.com/prasadtalasila/chitragupta/issues/1532) and
[#1533](https://github.com/prasadtalasila/chitragupta/issues/1533).

**Written for** whoever builds or reviews that work. **Assumed:** you
know what `review authorship` reports ([REVIEW.md](REVIEW.md)) and what a
snapshot is ([DRAFT-ITERATION.md](DRAFT-ITERATION.md)). **Not covered
here:** citation provenance, which asks whether a cited paper supports a
claim and is a different subject
([CITATION-PROVENANCE.md](CITATION-PROVENANCE.md)). On this page
"provenance" always means authorship: which person or agent run wrote a
word.

## ❗ The problem

`review retention`, which `review authorship` replaced, answered "how much
of each agent run's text is still in the draft?". It read every snapshot
of the draft in order, diffed each against the next word by word, and
carried an author label for every word. A step was an agent run's only
when an `agent-run` start and end checkpoint bracketed it; every other
step was "yours".

That design had four costs:

1. **Authorship drives the snapshot count.** Each agent turn takes two
   full snapshots, a start and an end, mainly so that retention can tell
   whose step it was. `dossier versions` then has to hide them.
2. **Every call re-reads the whole history.** The measurement on #1533
   was about 2 s per snapshot on a 14,632-word draft: 158.7 s at 80
   snapshots.
3. **There is one person.** Every word no agent run can be shown to have
   written is "yours". Two co-authors cannot be told apart.
4. **A moved block changes author.** The word diff sees a move as a
   delete plus an insert, so the mover becomes the author
   ([Limits](#-limits-and-open-questions)).

## 🧩 Two concerns, two stores

A snapshot and an authorship record answer different questions and need
different things kept.

| | Snapshot | Authorship |
| --- | --- | --- |
| Question | What did the draft look like then, and can I go back? | Who wrote each word that is here now? |
| Must keep | The full text, dossier files and figures of a milestone | A label per current word, and a count per author |
| Size | Snapshots × draft size | One draft's worth of labels, plus what each step inserted |
| Who decides how many | The person, by milestones | Nobody: it is a by-product of each step |

Counting contributions never needs the discarded words. It needs the
labels on the words that are kept, and running totals. So authorship
gets its own small store in the dossier, and snapshots go back to being
milestones a person chose.

The store has two parts:

- **The journal** is the record: one entry per step, append-only.
- **The sidecar** is a cache: the labels and totals for the current
  text, rebuilt from the journal whenever it is missing or out of date.
  `head`, the text itself, cannot be rebuilt: the journal does not record
  citekeys, comments or edits inside a kept block. When it is missing and
  the draft has moved on, the unit list the journal gives stands in for
  it in the next diff.

```text
content/dossiers/<draft path minus suffix>/authorship/
    journal/<person>.jsonl    the record, one file per person
    labels.json               the sidecar
    head.<md|tex>             the text the sidecar describes
    open.json                 the agent run in progress, if any
    pending/                  webapp Saves not yet recorded
```

Two names are chosen to keep clear of things that exist:

- The directory is `authorship/`, not `provenance/`, because the dossier
  already holds `provenance.json` for citation provenance
  ([DOSSIER.md](DOSSIER.md)).
- "The journal" on this page is the **authorship journal**. `draft carry`
  has a redo journal of its own (`core/_journal.py`), which makes a
  multi-file write land whole across a crash. The two meet in one place:
  [a carry](#-text-carried-between-drafts).

### 🏷 What a label means

A label says **who put the word into the draft**: the person who typed
or pasted it, or the agent run that wrote it. It does not say who
composed it. A sentence quoted from a cited paper is its authors'
wording, and it carries the label of whoever placed the quotation.

No label for "a source's words" is stored. Which spans are quotations or
close restatements is already computed from the current text by `review
quotation` and `review verbatim scan`, and a stored copy would go stale
with the next edit. A report that wants "of which, quoted from sources"
overlays those findings on the labels when it runs.

## 🧮 What is counted: words, equations, code blocks and figures

The draft is read as a sequence of units, in the order they appear.

| Unit | What counts as one | Whose it is |
| --- | --- | --- |
| Word | A word of prose. Inline mathematics between `$` signs is a word; in backticks it cannot be told from code, and neither is counted | Whoever inserted it |
| Equation | One displayed equation, whole | Whoever created it |
| Code block | One fenced code block, whole, however many lines | Whoever created it |
| Figure | One figure the draft's markers name, whole: its `.tex` and its `.txt` twin together | Whoever created it |

Citekeys and comments are not units, as today.

**The creator keeps an equation, a code block and a figure.** A later
change to one, by anybody, changes neither its owner nor any count. The
journal does not record such a change at all: the unit is simply kept.

An edited unit is the same unit when it can be recognised as such: a
figure by its name, an equation by its label, and an equation or code
block without a label by its place (one removed and one inserted at the
same spot in one step). A unit moved unchanged within a step is also the
same unit, and so are five or more words in a row that one step moved.

These outcomes follow, and are accepted:

- A full rewrite stays the creator's. An agent that rewrites every line
  of a person's code block, or regenerates a person's figure under the
  same name, leaves it the person's. A person who replaces an agent's
  equation at the same spot leaves it the agents'.
- The same act can come out two ways. A person who discards an agent's
  figure and draws another keeps it the agents' under the old name, and
  makes it their own under a new name.
- An unlabelled equation edited and moved in one step counts as new, so
  whoever did it is its creator. Splitting a code block gives the second
  part to whoever split it.
- A formatter, or any tool that rewrites a block or redraws a figure,
  creates nothing and owns nothing.

**The report says one percentage of the draft: units owned over all
units.** Every unit counts one, so a 200-line code block and a figure
each weigh what one word weighs. In a 20,000-word chapter with 40
equations, 15 code blocks and 10 figures, those 65 units are 0.32% of
the draft. The report therefore gives the count of each kind per author
beside the percentage.

A tutorial's `code/` directory and solution folders are not part of the
draft: they are not counted, and their author cannot be declared. A
generated image is counted like any figure once a draft has a way to name
one; today a draft's figure markers name only drawn figures.

## 👥 Authors: people and agents

An agent is one of the co-authors, with one difference: it always runs
for a person.

| Author | Identity | Where it comes from |
| --- | --- | --- |
| A person | A short id, such as `ana` | The config key `[author].id`, naming the person at this machine: lowercase letters, digits and hyphens, at most 32. Without it, the id is `person` |
| An agent run | A run id, with its skill, harness and session | The harness session the command or the webapp turn runs in, plus `for`: the person at the machine that ran it |

**The journal logs each run; a report shows one row for all agents.**
An entry names the run that wrote it, with its skill and the person it
ran `for`, because that is known when the entry is written and cannot be
recovered later. A report does not show runs. It has one row for each
person and one row, "agents", for every run together.

**Every skill's words are an agent's.** That includes `draft-reviser`
and `corpus-reviser`, which write a start and an end entry like any other
skill.

**Changing the id starts a new author.** Words recorded earlier keep the
name they were recorded under, `person` included.

**Text that was never recorded is `person`'s, whatever the id.** That is
an old draft's text and history, worked out when something is first
recorded for it. A co-author who only opens an old draft would otherwise
be credited with all of it. In a draft that has a record, a change found
unrecorded is the configured person's.

**A name must be one a person can have.** A journal may come from a
co-author, and its names are printed in reports, so a journal that names
anyone else is refused as damaged.

## 📜 The journal

One entry is one step: the change from one text to the next, by one
author. Entries are JSON objects, one per line.

| Field | Meaning |
| --- | --- |
| `v` | Format version, and so the word-splitting rules the positions assume |
| `id` | The entry's own id: random, except on an `inferred` entry, where it is computed from `prev`, `from`, `to` and `by`. Two co-authors who open the same old draft then write the same entries, and a reader drops an entry whose id it already has |
| `prev` | The ids of the entries this one follows: one, or several for a merge, or none for the first |
| `kind` | `edit`, `restore`, `merge` or `declare` |
| `at` | When it was written, UTC. Order comes from `prev`; `at` only settles a tie, such as which of two declarations made apart is the later |
| `from`, `to` | Fingerprints of the draft text before and after the step |
| `by` | The author: `{"person": "ana"}`, or `{"agent": "r7", "skill": ..., "harness": ..., "session": ..., "for": "ana"}`. For agents a person declared, `{"agent": "declared", "for": "ana"}`, which names the declaring person |
| `ops` | The change, as operations over word positions (below) |
| `removed` | How many words of each earlier author this step deleted |
| `declared_by` | On a `declare`, and on a step written by `--unrecorded`: the person who said who wrote it |
| `covers` | Only on a `declare`: the ids of the entries whose author it names |
| `inferred` | `true` only on an entry worked out later, from old snapshots or from text found with no record |
| `suggestion`, `accepted_by` | Only on a step replayed from an accepted suggestion: its id, and the person who accepted it |
| `action` | Optional, and only beside `suggestion`: what the person asked for when the suggestion is a rewrite of selected words. `tighten`, `clarify` or `ground` for a built-in action, `own` for a saved one or a typed instruction. It names the first request, whatever follow-ups came after |
| `carried_from` | Only on a step a carry wrote in its target: the source draft |
| `carried_to` | Only on a step a move wrote in its source: the target draft |
| `agents` | Only on a step a carry wrote in its target: each run the carried labels name, with its skill, harness and session |

`ops` is a list that walks the old text's words from first to last:

| Operation | Meaning |
| --- | --- |
| `["k", n]` | Keep the next `n` words. Their labels carry over |
| `["d", n]` | Delete the next `n` words |
| `["i", "text"]` | Insert these words, labelled with the entry's author. Words are joined by single spaces, without the punctuation between them |
| `["u", kind, "content"]` | Insert one whole unit, created by the entry's author. `kind` is `equation`, `code` or `figure`; the content is the equation or the block as the draft spells it, markers and fences included, or the figure's name |
| `["m", i]` | The unit at old position `i`, moved here with its label. The walk still deletes it at its old place, and `removed` does not count it. Used for an equation, code block or figure that changed order, and for each word of a moved run of at least five. Entries written before 9.32.1 never use it for a word |
| `["c", "text", runs]` | Insert these words with the labels they had in the draft they were carried from. Each run is `[author, n]`, or `[author, n, true]` when the author was worked out and not observed |
| `["cu", kind, "content", run]` | Insert one whole unit, as `u` does, with the label it had in the draft it was carried from |

Positions count units ([What is counted](#-what-is-counted-words-equations-code-blocks-and-figures)).
An equation, code block or figure whose content changed and whose
identity did not is covered by a keep, like an untouched one. There is
no operation for "modified", because nothing about the unit's label or
any count changes.

The four kinds:

- **`edit`**: the ordinary step. Its `ops` come from one word diff.
- **`restore`**: a return to a text the journal already knows, by a
  rollback, a carry's Undo or an editor. It has no `ops`. The labels
  become the ones that held after the entry named in `labels_of`, the
  latest that ended at that text.
- **`merge`**: several lines of work joined
  ([The merge](#-the-merge)). Its `ops` are the change from the first
  entry in `prev`, and `c` and `cu` bring in what only another one holds.
- **`declare`**: a person says who wrote earlier entries
  ([Declared steps](#-declared-steps)). It has no `ops`, and `from` equals
  `to`.

### 📣 Declared steps

Sometimes nothing recorded who wrote a text, and a person knows: a skill
wrote the draft before any record existed, or a co-author's paragraph
arrived by email. That person can say so:

```text
chitragupta draft dossier declare-author <draft> --author agents
chitragupta draft dossier declare-author <draft> --author agents --at 003
chitragupta draft dossier declare-author <draft> --author ben --unrecorded
```

| Form | What it gives to the named author |
| --- | --- |
| Neither flag, the **baseline** | Every word whose author was worked out, not recorded |
| `--at <snapshot>` | The same, in that snapshot and earlier ones |
| `--unrecorded` | Only the change that is not recorded yet |

`--author` is `agents` or a person's id. Only a person may run it: an agent
is always refused ([APPROVAL-MODEL.md](APPROVAL-MODEL.md)). The refusals are
listed in [CLI.md](CLI.md#-declaring-an-author).

**A baseline writes one `declare` entry** and changes no text. For a draft
with no record, the entries worked out from its snapshots come first. `covers`
names the entries it speaks for:

- an `inferred` entry by a person. An `inferred` entry by an agent run that
  the snapshots show is left alone;
- a carry or merge entry holding words whose author was worked out, for
  those words only.

A recorded entry is never covered, and neither is an `--unrecorded` step. So
a baseline cannot rename text recorded as somebody else's.

**A reader applies it before the replay.** Each covered entry is read as if
its `by` were the declared author, and every later label follows. A rollback
to an older text therefore brings back declared words. The journal's own
lines never change. When two declarations cover one entry, the later one
counts, so a wrong declaration is corrected by another.

**`--at` counts each snapshot from the first entry that reached its text**, so
a later rollback to that snapshot does not pull in the steps between.

**`--unrecorded` writes the change itself**, as an `edit` with `declared_by`,
or as a `merge` when it joins several lines of work. When nothing is
unrecorded and the last step was declared this way, the command corrects
that step with a `declare` that covers it.

Two examples, each one line of `journal/ana.jsonl`. In the first, `ana`
declares that a skill wrote an old draft. `s1` and `s2` are the entries worked
out from its snapshots:

```json
{"v": 1, "id": "d1", "prev": ["s2"], "kind": "declare", "at": "2026-12-21T08:00:00Z", "from": "f7", "to": "f7", "by": {"agent": "declared", "for": "ana"}, "declared_by": "ana", "covers": ["s1", "s2"]}
```

In the second, `ben` emailed the worked example's paragraph with one word
added, "live" before "sensor data". `ana` pasted it in and declared it
`ben`'s with `--unrecorded`:

```json
{"v": 1, "id": "d2", "prev": ["e5"], "kind": "edit", "at": "2026-12-21T13:10:00Z", "from": "f5", "to": "f8", "by": {"person": "ben"}, "ops": [["k", 14], ["i", "live"], ["k", 11]], "removed": {}, "declared_by": "ana"}
```

An entry was observed when it has neither `declared_by` nor `inferred`: the
core saw that author's step begin and end.

## 🗂 The sidecar

`labels.json` holds the answer for one text, so a report reads one small
file and diffs nothing.

| Field | Meaning |
| --- | --- |
| `entry`, `fingerprint` | The journal entry and the text this file describes |
| `origins` | The authors, in order of first appearance. A declared person is `declared:<id>`, declared agents are `declared` |
| `units`, `kinds` | How many units the text has, and how many of each kind |
| `runs` | The labels, as `[origin index, unit count]` pairs in text order |
| `written` | Units each author has ever inserted or created. It never decreases |
| `kept` | Units of each author in the text now, in all and by kind |
| `removed` | `[who removed, whose units, how many]` |
| `agents` | Skill, harness, session and `for` of each run id |

Authorship comes in long runs, so `runs` is short: a 25,000-word draft
after 100 steps needed about 1,700 pairs in the estimate below.

## ⏱ When an entry is written

An entry is written at each moment one writer's changes reach the core.
Each time, the core diffs `head` against the draft on disk, appends an
entry, and moves `head` and the sidecar forward.

| Moment | Entry written | Author |
| --- | --- | --- |
| A skill or an agent turn starts | One, if the draft differs from `head` | The person at this machine. Inside a webapp turn of the same session, that turn |
| A skill or an agent turn ends | One, if the draft changed | That run, if the core saw it start; otherwise the person |
| Save in the webapp | One, just after the Save returns | The person at this machine |
| Save that carries accepted suggestions | One for each suggestion replayed, then one for the remainder | The run that wrote each suggestion, then the person |
| A carry | One in each draft it changes | Nobody new: see [a carry](#-text-carried-between-drafts). |
| A snapshot is taken by the open run's own session | One first, if the draft differs from `head` | That run |
| `dossier stage <draft> expanding` keeps the author's skeleton, in any session | One first, if the draft differs from `head` | The person at this machine. The run starts after it |
| Any other snapshot is taken | One first, if the draft differs from `head` | The person at this machine |
| A rollback, or a carry's Undo | A `restore`, or an `edit` when the journal never saw the text | The person at this machine |
| A person runs `declare-author` | A `declare`; with `--unrecorded`, the step itself, with `declared_by` | The declared author |

These rules follow from the table.

**A turn's start and end are entries, not snapshots.** The start entry
records what the person had changed since the last entry, and the end
entry records what the run changed. Nothing else needs to be kept, so an
agent turn adds no snapshot.

**A report writes nothing.** It labels any difference from `head` the
person's, in memory, and says so when an agent run is still open. If it
wrote an entry, an agent that ran it mid-run would credit its own words to
the person for good.

**A person's command stays theirs in the agent's shell.** A rollback or a
carry is asked of the person every time, so what it brings in is never the
run's, even when the agent typed the command. The run stays open, and what
it writes next is its own. A snapshot the person takes for its own sake
closes the run instead: what follows is the person's.

**A person editing outside the webapp during a run is not seen.** The
run's end entry covers everything since its start, so those words become
the run's. That includes a run that was interrupted, if the same session
later ends a run it never started again. Only a record of each write, as
proposed in #1532, would separate them. It was not built: agents also
write drafts through the shell, so the record would need a hook before
and after every shell command as well as every file write.

**One saved file can hold two authors.** In the webapp an agent may
change the draft and the person may then type before saving. There are
two cases:

- *The agent wrote the file during a turn.* The turn's end already wrote
  the agent's entry, so the later Save diffs against the text the agent
  left and sees only the person's changes.
- *The agent's suggestion was applied to the unsaved text.* The page
  holds that suggestion, and nothing else does, so the Save carries each
  accepted one: its id, the words it replaces, its own, and its run. The
  core replays each on `head` and journals it as its run's step, then
  diffs the result against the saved text and journals the remainder as
  the person's. A suggestion that no longer applies, because the person
  had changed that region first or undid it, counts as the person's.

No text is compared in the browser in either case.

**A suggestion's author is the run that wrote it, whenever it is
accepted.** So whatever holds a suggestion holds the run that produced it:
the page, for `review feedback`'s comments and for the rewrites of selected
words, which are kept nowhere else. A reload ends both, so no suggestion
waits on disk. In a terminal nothing accepts one by id: the agent applies
the rewrite itself, and the run that applies it is credited. Text a person
changes before accepting is the person's: the suggestion is replayed as
written, and the rest is the remainder. A suggestion that is rejected or
dismissed never reaches the draft and leaves no entry.

**A fix the core builds without a model is the person's.** A `draft
style` fix, or putting a flagged run in quotation marks, is a
deterministic edit a person chose. No agent wrote it. The entry still
names the finding in `suggestion`, so a report can separate these later.

**Unknown origin is the person's.** A change made outside any skill and
outside the webapp appears as a difference from `head` at the next
moment in the table. It is labelled the person's, as today: the record
never credits an agent with words it cannot show the agent wrote.

## 🧪 Worked example

Two people, `ana` and `ben`, and two agent runs, `r7` and `r8`, both
started by `ana`. Fingerprints and entry ids are shortened to `f0`–`f5`
and `e1`–`e6`; `f0` is the empty draft.

**`e1`: `ana` writes and saves.**

> A digital twin mirrors a physical asset. It receives sensor data from
> the asset.

**`e2`: an agent turn (`r7`).** The agent writes the file. The turn's
end writes the entry; no Save is involved.

> A digital twin mirrors a physical asset. It **is updated with** sensor
> data from the asset. **The twin can also send commands back.**

**`e3`: `ben` edits and saves.** The file now holds `ana`'s, the
agent's and `ben`'s words. The diff is against `f2`, so it sees only
`ben`'s change.

> A digital twin mirrors a physical asset. It is **fed** sensor data
> from the asset. The twin can send commands back.

**`e4` and `e5`: one Save by `ana`.** In the unsaved text she accepts
suggestion `E1` from run `r8` ("mirrors" becomes "is a live model of") and
also changes "commands" to "set-points".

> A digital twin **is a live model of** a physical asset. It is fed
> sensor data from the asset. The twin can send **set-points** back.

**`e6`: `ana` rolls back** to a snapshot taken after `e3`.

| Entry | By | Operations | Label runs after it | Removed |
| --- | --- | --- | --- | --- |
| `e1` | `ana` | insert 14 | ana×14 | |
| `e2` | `r7` | keep 8, delete 1, insert 3, keep 5, insert 7 | ana×8, r7×3, ana×5, r7×7 | 1 of ana |
| `e3` | `ben` | keep 9, delete 2, insert 1, keep 8, delete 1, keep 3 | ana×8, r7×1, ben×1, ana×5, r7×6 | 3 of r7 |
| `e4` | `r8` | keep 3, delete 1, insert 5, keep 17 | ana×3, r8×5, ana×4, r7×1, ben×1, ana×5, r7×6 | 1 of ana |
| `e5` | `ana` | keep 23, delete 1, insert 1, keep 1 | ana×3, r8×5, ana×4, r7×1, ben×1, ana×5, r7×4, ana×1, r7×1 | 1 of r7 |
| `e6` | `ana` | restore | as after `e3` | |

The totals after `e5`, for a draft of 25 words:

| Author | Written | Kept | Share of the draft |
| --- | --- | --- | --- |
| `ana` | 15 | 13 | 52% |
| `ben` | 1 | 1 | 4% |
| agents | 15 | 11 | 44% |

Each row's written count, less the words others removed, is the kept
count: `ana` 15 − 2 = 13, and agents 15 − 4 = 11. The journal still
holds the two runs apart (`r7` wrote 10 and kept 6, `r8` wrote 5 and
kept 5); the report adds them.

After `e6` the kept counts are those after `e3` (`ana` 13, `ben` 1, `r7`
7, `r8` 0) and the written counts are unchanged: a rollback removes
words from the draft, and does not undo that they were written.

### 🧮 The same rules with an equation, a code block and a figure

A second, shorter history, to show the units that are not words.

1. `ana` writes 14 words and one displayed equation.
2. An agent run adds 6 words, one code block of 3 lines and one figure.
3. `ben` fixes a sign in the equation, rewrites two lines of the code
   block, and adds 2 words.

| Step | By | Operations | Units after it |
| --- | --- | --- | --- |
| 1 | `ana` | insert 14 words, create 1 equation | 15 |
| 2 | agent | keep 15, insert 6 words, create 1 code block, create 1 figure | 23 |
| 3 | `ben` | keep 23, insert 2 words | 25 |

`ben`'s work on the equation and the code block is inside the keep of
step 3: both are the same units as before, so the journal shows only his
two words.

| Author | Words | Equations | Code blocks | Figures | Units | Share of the draft |
| --- | --- | --- | --- | --- | --- | --- |
| `ana` | 14 | 1 | 0 | 0 | 15 | 60% |
| `ben` | 2 | 0 | 0 | 0 | 2 | 8% |
| agents | 6 | 0 | 1 | 1 | 8 | 32% |

Step 2 as stored:

```json
{"v": 1, "id": "u2", "prev": ["u1"], "kind": "edit", "at": "2026-12-21T14:02:00Z", "from": "g1", "to": "g2", "by": {"agent": "r9", "skill": "tutorial-writer", "harness": "claude-code", "session": "s-50", "for": "ana"}, "ops": [["k", 15], ["i", "The listing and figure show this"], ["u", "code", "```\nx = 0.0\nfor k in range(10):\n    x = a * x + b\n```"], ["u", "figure", "figures/step-response"]], "removed": {}}
```

### 📄 The journal for this example

The files are JSON Lines: each entry is exactly one line. The entries
below are wrapped to be read; the two under
[Declared steps](#-declared-steps) are shown as they are stored.
`ana`'s machine wrote five of the six:

```json
{"v": 1, "id": "e1", "prev": [], "kind": "edit",
 "at": "2026-12-21T09:02:11Z", "from": "f0", "to": "f1",
 "by": {"person": "ana"},
 "ops": [["i", "A digital twin mirrors a physical asset It receives sensor data from the asset"]],
 "removed": {}}

{"v": 1, "id": "e2", "prev": ["e1"], "kind": "edit",
 "at": "2026-12-21T09:14:03Z", "from": "f1", "to": "f2",
 "by": {"agent": "r7", "skill": "draft-reviser",
        "harness": "claude-code", "session": "s-41", "for": "ana"},
 "ops": [["k", 8], ["d", 1], ["i", "is updated with"], ["k", 5],
         ["i", "The twin can also send commands back"]],
 "removed": {"ana": 1}}

{"v": 1, "id": "e4", "prev": ["e3"], "kind": "edit",
 "at": "2026-12-21T11:30:40Z", "from": "f3", "to": "f4",
 "by": {"agent": "r8", "skill": "draft-reviser",
        "harness": "claude-code", "session": "s-44", "for": "ana"},
 "suggestion": "E1", "accepted_by": "ana",
 "ops": [["k", 3], ["d", 1], ["i", "is a live model of"], ["k", 17]],
 "removed": {"ana": 1}}

{"v": 1, "id": "e5", "prev": ["e4"], "kind": "edit",
 "at": "2026-12-21T11:30:40Z", "from": "f4", "to": "f5",
 "by": {"person": "ana"},
 "ops": [["k", 23], ["d", 1], ["i", "set-points"], ["k", 1]],
 "removed": {"r7": 1}}

{"v": 1, "id": "e6", "prev": ["e5"], "kind": "restore",
 "at": "2026-12-21T12:05:19Z", "from": "f5", "to": "f3",
 "by": {"person": "ana"}, "labels_of": "e3"}
```

`ben`'s machine wrote one, in `journal/ben.jsonl`:

```json
{"v": 1, "id": "e3", "prev": ["e2"], "kind": "edit",
 "at": "2026-12-21T10:47:52Z", "from": "f2", "to": "f3",
 "by": {"person": "ben"},
 "ops": [["k", 9], ["d", 2], ["i", "fed"], ["k", 8], ["d", 1], ["k", 3]],
 "removed": {"r7": 3}}
```

### 📄 The sidecar after `e5`

```json
{"v": 1, "entry": "e5", "fingerprint": "f5", "units": 25,
 "kinds": {"word": 25},
 "origins": ["ana", "r7", "ben", "r8"],
 "runs": [[0, 3], [3, 5], [0, 4], [1, 1], [2, 1], [0, 5], [1, 4],
          [0, 1], [1, 1]],
 "written": {"ana": 15, "r7": 10, "ben": 1, "r8": 5},
 "kept": {"ana": 13, "r7": 6, "ben": 1, "r8": 5},
 "removed": [["r7", "ana", 1], ["ben", "r7", 3], ["r8", "ana", 1],
             ["ana", "r7", 1]],
 "agents": {
   "r7": {"skill": "draft-reviser", "harness": "claude-code",
          "session": "s-41", "for": "ana"},
   "r8": {"skill": "draft-reviser", "harness": "claude-code",
          "session": "s-44", "for": "ana"}}}
```

## 📦 Text carried between drafts

`draft carry` moves or copies a section from one draft to another, and
the book workflow does it routinely ([CARRY-TEXT.md](CARRY-TEXT.md)).
Seen from the target draft alone, carried text is an insertion by
whoever ran the carry, so an agent-written section would become that
person's on arrival. That is the moved-block problem across two files.

A carry therefore writes an entry in each draft it changes:

- **In the target**, the carried words arrive with a `["c", ...]`
  operation holding the label runs they had in the source, and an
  equation, code block or figure with a `["cu", ...]`. The entry names
  the source in `carried_from`. Every author of carried text gets a
  `written` count for it in the target, so kept never exceeds written
  there.
- **The authors come from the source's own record**, unit by unit, so a
  passage by several authors keeps each one's words apart. Only a source
  with no record has them worked out from its snapshots, and a source
  with neither gives the person. Those runs are marked worked out, in
  the target too, and so is text changed while a run was still open. A
  copy works this out in memory and writes nothing beside the source; a
  move records it there.
- **A run worked out from a snapshot** is named by the snapshot's
  number, which two drafts can share, so the source's path is added to
  its name when its words are carried (`snapshot-002@content/drafts/…`).
- **In the source**, a move is a deletion with nothing in `removed`: the
  words were not cut, they went elsewhere. A copy changes nothing.
- **Text the carry itself rewrites**, such as a renamed label, gets
  the person's label where it holds a word.

The authorship files a carry changes are placed by the carry's own redo
journal, with the drafts. They then land together or not at all, and
recovery after a crash finishes them with the rest. Until it has, nothing
else is recorded for those drafts, since recovery would overwrite it. An
Undo of a carry writes a `restore` in each draft, the same way.

A record that cannot be read never stops a carry. If it is the source's,
the carried words count as the person's, marked worked out; if it is the
target's, or its folder cannot be written, nothing is recorded there.
Either way a warning says so.

## 🧭 How the open co-writing issues meet this design

Read against the issues open on 21 December 2026, from the co-writing
epic onwards.

| Issue | What it needs from this design | What this design needs from it |
| --- | --- | --- |
| [#1482](https://github.com/prasadtalasila/chitragupta/issues/1482), the epic | "Measures of what is kept" are `review authorship`'s | Nothing |
| [#1483](https://github.com/prasadtalasila/chitragupta/issues/1483), feedback as margin comments | Built: a rewrite accepted in the webapp is credited to the run that wrote it. In a terminal the agent applies it, and that run is credited | Each comment carries its run, and its id goes in `suggestion` |
| [#1484](https://github.com/prasadtalasila/chitragupta/issues/1484), rewrite selected words | Built: each accepted reply is credited to the run that wrote it, and the entry's `action` names what was asked for. `review authorship` has no column for it; a report of what is kept per action can read the field | The page holds each reply with its run and its action, and the Save names both |
| [#1485](https://github.com/prasadtalasila/chitragupta/issues/1485), paragraph findings (closed unbuilt, 23 December) | Nothing. A `cut-candidate` a person acts on is a deletion, counted in `removed` | Nothing |
| [#1489](https://github.com/prasadtalasila/chitragupta/issues/1489), learnt preferences | A signal it lacks: whether an accepted suggestion's words were still there later. An accepted rewrite the person then rewrote is weak evidence of a preference | Its decision record uses the same suggestion ids. Dismissals stay in that record; they never reach this one |
| [#1490](https://github.com/prasadtalasila/chitragupta/issues/1490), a reader's read-through | Nothing: it changes no text. A finding turned into an accepted rewrite is #1483's case | Nothing |
| [#1491](https://github.com/prasadtalasila/chitragupta/issues/1491), a skeleton before the full draft | Built, and no longer gated on this design. The gate was first-draft retention (kept over written for the run whose entry follows the empty draft), which was never measured; it shipped as a stop for the author to cut and reorder points, which does not depend on that number. `dossier stage <draft> expanding` records what the author changed as theirs before the expanding run writes anything | Nothing |
| [#1513](https://github.com/prasadtalasila/chitragupta/issues/1513), the carry journal | Nothing | A carry's authorship files are steps of the redo journal, so its item 2 (report what recovery finished) covers them too |
| [#1528](https://github.com/prasadtalasila/chitragupta/issues/1528), verbatim cards | "Quote it" is a core-built fix: the person's. The card's spans, bound to a fingerprint, are what a report overlays to show quoted words apart from an author's own | The card read, `review verbatim-cards`, carries the fingerprint, not the scan |

One possible reuse is left open: an entry's operations map every word
position of the old text to the new one, so a comment or thread anchored
to a span could be carried through an edit by them, where today an
anchor is found again from the text.

## 🔗 How the journal meets versions

It does not follow them. The journal is ordered by its own `prev` links
and names texts by fingerprint, never by version number. A snapshot's
manifest already holds the fingerprint of the draft it kept, and that is
the only link:

- **Taking a snapshot** first writes an entry if the draft differs from
  `head`, so the snapshot's fingerprint is one the journal knows. This
  holds inside an agent run too.
- **A rollback** writes a `restore` naming the entry whose `to` is that
  fingerprint.
- **A report "as of version N"** replays the journal up to that entry.

Deleting a snapshot therefore changes no authorship, and an agent turn
needs no snapshot.

## 🤝 Sharing a draft between co-authors

Co-authors usually work on their own machines and exchange the draft
through a shared repository. The dossier travels with the draft, and so
does the journal.

- **One journal file per person.** Each machine appends only to its own
  person's file, so two people's entries never collide in a merge of the
  repository.
- **Order comes from `prev`**, never from a file, a line or a clock. All
  the files together form one history. In the example, `e3` in
  `ben.jsonl` follows `e2` in `ana.jsonl`.
- **The sidecar, `head` and `open.json` are this machine's own.** The
  sidecar is rebuilt from the journal when the entry it names is no
  longer the last one. `head` is written again from the draft while the
  draft still reads as the last entry left it, and the journal's unit
  list stands in for it otherwise.
- **Git needs no setup.** Recording writes a `.gitignore` into
  `authorship/` for those files, and a `.gitattributes` that gives the
  journal git's built-in union merge, which keeps both sides' lines. Two
  machines of one person, or two people who set no id, write one file,
  and it still merges.
- **`dossier export` records first**, and `dossier restore` adds the lines
  a journal here lacks and drops none.
- **A waiting Save names its person**, so another machine that records it
  credits them.
- **A file that arrives with no journal** is a difference from `head`
  like any other. It is labelled the receiving person's unless they
  declare its author ([Declared steps](#-declared-steps)).

What a co-author does is in
[DOSSIER.md](DOSSIER.md#-sharing-a-draft-with-a-co-author).

### 🔀 The merge

Two people working apart leave several entries that no other follows: the
journal's **heads**. The next recorded step writes one `merge` entry
whose `prev` names them all, sorted by `at`, then `id`. A report before
that step works out the same labels in memory and writes nothing.

The merged text is diffed against each head's, and each unit is labelled:

| Found in | Label |
| --- | --- |
| One head | That head's label |
| Several heads, same label | That label |
| Several heads, different labels | The head where the unit stands in the longest unchanged run; on a tie, the first in `prev` |
| No head | The merging step's author |

The third row was tried on 150 simulated merges of 40 sentences from
`docs/`, 89,495 words of known authors: 19 wrong labels, against 656 when
the first head always wins. Real drafts were not tried.

An agent run `r7` wrote the sentence, `ana` and `ben` each changed it
apart, and `ana` merged the two by hand, adding "directly":

| Entry | Text |
| --- | --- |
| `m1`, `r7` | The twin receives sensor data from the asset. |
| `m2`, `ana` | The twin **streams** sensor data from the asset. |
| `m3`, `ben` | The twin receives **live** sensor data from the **physical** asset. |
| `m4`, merge by `ana` | The twin **streams live** sensor data **directly** from the **physical** asset. |

```json
{"v": 1, "id": "m4", "prev": ["m2", "m3"], "kind": "merge", "at": "2026-12-22T10:00:00Z", "from": "h2", "to": "h4", "by": {"person": "ana"}, "ops": [["k", 3], ["c", "live", [["ben", 1]]], ["k", 2], ["i", "directly"], ["k", 2], ["c", "physical", [["ben", 1]]], ["k", 1]], "removed": {}}
```

`ana` and `ben` each hold 2 of the 11 words, and agents 7.

- **`written` counts each entry once.** What a merge carries in was
  counted where it was written. `removed` stays empty: words dropped while
  merging are not counted.
- **Two people who record the same merge** leave two heads with one text.
  Nothing is written until the text next changes; that step first joins
  the two heads, then writes its own entry. Joining them at once would let
  two machines answer each other for ever.
- **A rollback, a carry or an Undo** records the text on disk before its
  own step, and that record is the merge.
- **Conflict markers** left in a recorded draft need nothing special: both
  copies keep their authors, and removing one is a deletion.

## 📏 How much it stores

An estimate, from a simulation and not from anything built. It ran 100
steps on the real text of the five longest drafts of a private project
(17,268 to 25,655 words), alternating an agent run and one of three
people. Each step rewrote the stated share of the words in clustered
spans averaging 30 words. Sizes are uncompressed JSON. It counted words
only; equations, code blocks and figure names add their own text once,
when created.

| Draft, by words | Journal, 0.5% a step | Journal, 2% | Journal, 10% | Sidecar, 2% | 100 full copies |
| --- | --- | --- | --- | --- | --- |
| 25,655 | 111 KB | 412 KB | 2.4 MB | 45 KB | 18.4 MB |
| 22,762 | 100 KB | 333 KB | 2.1 MB | 42 KB | 14.3 MB |
| 21,155 | 92 KB | 312 KB | 1.7 MB | 41 KB | 13.3 MB |
| 20,972 | 92 KB | 308 KB | 1.7 MB | 40 KB | 13.1 MB |
| 17,268 | 82 KB | 247 KB | 1.5 MB | 34 KB | 11.1 MB |

"100 full copies" is one draft-sized snapshot per step, without the
dossier copy, for comparison.

- **The journal grows in step with the text written**: roughly steps ×
  share rewritten × draft size × 1.1. Nearly all of it is inserted text.
- **The sidecar has a ceiling** of one run per word, about 250 KB for
  the largest draft, however many steps follow.
- **`head`** is one more copy of the draft and does not grow.

Caveats: the simulated edits insert more than they delete, so the 10%
column is too high (the largest draft doubled in length). Random
positions fragment the labels more than real editing, which stays in a
few sections. The 2% rate is #1533's figure, not a measurement; no real
draft has more than seven snapshots. The simulated entry had no `id` or
`prev`, which add a few tens of bytes each.

## 🔁 What it replaces, and what can be removed

The replacements in the first table are #1533's and the removals in the
second are #1539's. Both are built.

**Replaced: `review retention`, in how it finds its labels and in what
it reports.** A report on who wrote the draft is still needed, with its
CLI command, its webapp twin and the Read view's tint. Everything under
it changes:

- The re-diff of every snapshot on every call goes.
- The table of agent runs, each with its skill, goes: agents are one
  row, and people are named.
- Words become units, and the report leads with a share of the draft.
  "Kept of written", which is what retention means, stays as a column.

The command is `review authorship`. `review retention` is removed, with
no alias left behind, and the change ships in a MINOR version: all three
are the owner's decisions.

| Today | With the journal |
| --- | --- |
| `retention.py`: `states`, `compute`, `step_of` and `_is_start` read every snapshot and work out each step's author from checkpoint pairs | Read `labels.json`; if the draft differs from `head`, diff once in memory |
| `_retention_attribute.py`: `attribute` re-diffs every consecutive pair of snapshots | One diff a step, done once, when the entry is written |
| The `seen` table in `attribute` recognises a rollback by fingerprint | A `restore` entry |
| One author for people: `PERSON = None` | A named person on every entry |

`_retention_words.py` (what a word is) becomes the unit splitter, since
it skips mathematics and code today, and `_retention_render.py` gains
the count of each kind. `attribute` is kept for one job, computing the
first entries of a draft that has snapshots and no journal
(`core/draft/authorship/_backfill.py`). It stays while such a draft can
still turn up, in an old project or a restored archive.

**Removed: `agent-run` snapshots.** Their purpose was to mark the
start and end of a run for retention. Entries do that.

| Code | What happened to it |
| --- | --- |
| `core/draft/dossier/_checkpoints.py` | Now `_runs.py`: `mark_run` writes to the journal only |
| The callers: `dossier init` (`_init_style.py`), `mark-revision` (`_retrieval.py`), `draft tokens mark` (`core/tokens/_mark.py`) | Call `mark_run`. `draft tokens mark` also keeps one ordinary snapshot, `skill-<name>-*`, so a first draft stays recoverable after edits no snapshot saw |
| `webapp/agent/_turn_checkpoints.py` | Now `_turn_runs.py`. Keeps its ordering of start and end; writes entries, not snapshots |
| `PHASES` and `RunMark` in `_versions.py` | Removed. `AGENT_RUN` and the manifest's run fields are still read from snapshots already on disk |
| `dossier versions --all` and its "checkpoints hidden" count (`_versions_commands.py`, `cli/draft/_dossier_versions.py`, the webapp's Versions view) | Removed, in a MINOR version by the owner's decision. An old snapshot not yet deleted is listed like any other |

The `agent-run` snapshots already on disk are deleted, by the owner's
decision, at the start or end of the next agent run on the draft
(`_delete_old`). A draft's journal is written from its snapshots before
any of them goes, since a deleted snapshot can no longer be read or
rolled back to. No other command deletes them: a rollback takes a
snapshot before it reads its version, so a deletion there could remove
the version it is going back to.

**Gaps that close without their own fix:**

- A run whose end checkpoint is missing, or an edit between two runs,
  no longer changes who is credited: each entry names its own author.
- #1532's record of sentence hashes is not needed, and #1532 is closed.
  Its other proposal, a harness hook that records each write, was not
  built ([When an entry is written](#-when-an-entry-is-written)).

**Not touched:** snapshots, rollback and `draft diff`; `revisions.md`;
`content/tokens.jsonl`; and citation provenance with its
`provenance.json`.

## ⚖ Why this is not the stored authorship DESIGN.md rules out

[DESIGN.md](DESIGN.md#-why-the-answer-is-not-record-who-wrote-it)
refuses a marker in the draft that says "this span is yours", because a
later edit falsifies it silently and the check reading it reports on a
document that no longer exists. That objection stands, and this design
is built to avoid it:

- **Labels are bound to a fingerprint, not to the live draft.** The
  sidecar says which text it describes. If the draft's fingerprint
  differs, the difference is diffed and journalled before anything is
  reported.
- **Nothing is written into the draft.**
- **The sidecar can always be rebuilt** from the journal.
- **No aid skips text because of a label.** DESIGN.md's second half
  stands unchanged: every sentence is measured the same way, whoever
  typed it first. `review authorship` stays a report a person reads.

What does change: the journal is a primary record. Today's labels can be
recomputed from snapshots at any time; once agent turns stop leaving
snapshots, an error in an entry cannot be recomputed away. Keeping the
inserted text in each entry is what limits that risk, since the labels
can be replayed from the first entry.

## 🚧 Limits and open questions

- **A short move is still a delete plus an insert.** Moved prose keeps its
  author only in runs of at least five unchanged words. Fewer, such as a
  heading moved alone, become the mover's, because a few common words
  deleted in one place and typed in another are no evidence of a move.
  Text a person retypes word for word in one step also counts as moved.
  Entries written before 9.32.1 are not corrected.
- **Word share is not contribution.** A brief, an outline, picks,
  queries and accept or reject decisions shape a draft and never appear
  as words. A paraphrase keeps an idea and discards every word. Reports
  should say "words written and kept", never "authorship".
- **A change to the word-splitting rules** shifts every position. The
  `v` field detects it. The remedy, not designed here, is an entry that
  maps the old positions of `head` to the new ones.
- **The person's id** is a self-declared config value. Nothing verifies
  it, which is acceptable for a private record and wrong for any claim
  made to a third party.
- **A change already recorded cannot be declared.** Once a draft has a
  record, a Save, a snapshot, an agent run's end, a rollback, a carry or an
  export names a change's author for good. Declare a pasted text before any
  of them.
- **Co-authors must upgrade together.** Releases before 9.36.0 refuse a
  journal that holds a `declare` entry. One that holds only `--unrecorded`
  steps they read, and show as recorded instead of declared. One that
  received a declared person's words by a carry they call damaged.
- **A baseline made after a merge** can miss words that only one side still
  held: with `--at`, or when it corrects an earlier baseline, those keep the
  name they had.
- **A correction that joined two lines of work** cannot itself be corrected
  with `--unrecorded`: the last step is then the join.
- **Text shared before it was recorded** is the receiver's. Text typed in
  an editor outside the webapp is recorded at the next snapshot, agent
  run, rollback, carry or export.
- **A journal shared without the draft it describes** is merged against
  the wrong text, and the words that arrive later count as the
  receiver's.
- **Releases from 9.30.0 to 9.32.1** gave `inferred` entries random ids.
  Two co-authors who both opened one old draft in them get its `written`
  counts doubled; who wrote each word, and `kept`, are right.
- **An assembled book** is composed from its chapters. Whether it reads
  its chapters' labels or has none of its own is not decided.
- **Whether a core-built fix is the person's** is a choice made on this
  page, not a measured one. The alternative is a third kind of author
  for tools.
- **Existing drafts** have snapshots and no journal. The first entry
  written for one is preceded by entries computed from its snapshots by the
  old rules, each marked `inferred`. Every draft is converted on its own,
  when first touched. Word labels do not change until a person declares
  otherwise.
- **Verbatim digests** are skipped, as decided on #1530: their copied
  runs are the cited authors' words.
- **Files outside the draft** (a tutorial's `code/`, a book's `img/`)
  are outside this record, as they are outside a snapshot. Figures the
  draft's markers name are inside it.
- **Copied code and equations** are credited to whoever pasted them. No
  check finds them, as `review quotation` finds quoted prose.
- **Existing equations, code blocks and figures** have no recorded
  creator, exactly like existing prose. A declaration covers them with the
  words around them; there is no declaring them one at a time.
- **Every number changed from `review retention`'s**, though the word
  labels did not: equations, code blocks, figures and inline mathematics
  are counted and were not before.
