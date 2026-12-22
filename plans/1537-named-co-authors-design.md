# Named co-authors in `review authorship`

Status: **approved by the owner 2026-12-22.** For issue #1537, one PR
and one MINOR version. Rechecked against `main` at 9.32.1.

**Written for** whoever plans and builds #1537. **Assumed:**
[docs/AUTHORSHIP.md](../docs/AUTHORSHIP.md), which owns the entry and
sidecar formats, and the code in `chitragupta/core/draft/authorship/`.
**Not covered here:** anything under [Not in this PR](#not-in-this-pr).

## Why

Every word no agent run wrote is recorded as `person`. Two co-authors of
one draft cannot be told apart, and an agent run does not say who started
it. The design page left the merge of two people's work unsettled; this
page settles it.

## Goals

- One report row for each person and one for all agents together.
- Two people can work apart, share the draft and its dossier by any means,
  and keep each word's author when their texts are merged.
- The Read view can highlight each author's text separately.

## Must not happen

- An old draft's words credited to whoever first opens it.
- A change to the report's rows, its explanatory text or the Read view when
  no name is set. The JSON may gain fields and ranges.
- A command failing because authorship could not be recorded. It is a note.
- A journal line rewritten or deleted.

## Decided by the owner (2026-12-22)

1. The merge example is worked before anything is built (below).
2. Declaring an author, for a baseline or a later step, belongs to #1530
   and #1541, with its success criteria.
3. Words already recorded as `person` stay `person`.
4. The config key is `[author].id`. Its default is `person`.
5. A merge is recorded once, as an entry (approach 1).

## Approaches

| | Trade-off |
| --- | --- |
| **1. One `merge` entry, written by the next recorded step** (chosen) | Every machine reads the same answer, and any way of sharing files works. Reading the journal must handle branches |
| 2. Work the merge out in each report | No new entry kind, but the merged text is never recorded, so later edits blur who wrote what, and every report repeats the diff |
| A git merge driver | Ruled out: each co-author must install it, and it misses files sent another way |

## The person's id

```toml
[author]
id = "ana"
```

- Lowercase letters, digits and hyphens, starting with a letter or digit,
  at most 32 characters.
- Refused: `agents`, `declared`, anything shaped like a run id (`r` and 12
  hex digits, or `snapshot-` and anything), and Windows device names such
  as `con`, because the id is a file name.
- A bad value is reported as other bad values in `config.toml` are.
- It is self-declared and nothing verifies it. It is not a security
  boundary.

It is used in three places: `by.person` on a person's step, `for` on an
agent run's step, and the journal file's name, `journal/<id>.jsonl`. A
machine appends only to its own person's file, agent entries included, and
reads every file in the folder.

Consequences the user docs must state:

- Co-authors set their ids before sharing. Two people who set none are one
  author, `person`, writing one file.
- One person on two machines, or on two git branches, also shares one file.
  Git keeps both sides' lines ([Sharing the files](#sharing-the-files)).
- Changing an id starts a new author. Earlier words keep the earlier id.

### Text whose author was never recorded

A draft with no journal gets entries worked out from its snapshots, then
one for any text the snapshots do not hold. All of them are marked
`inferred`. **Their person is always `person`, never the configured id**:
otherwise a co-author who first opens an old draft would be credited with
all of it. A declaration (#1530, #1541) is how a person claims it. Text in
a Save made in the webapp is observed, so it takes the configured id.

These entries get an id computed from `prev`, `from`, `to` and `by`, not a
random one. The operations are left out: they change when the diff does (as
in #1536), and two co-authors may run different releases. Two co-authors who each
open the same old draft then write the same entries, and the reader drops an
entry whose id it already has. With random ids, every old word would count as
written twice.

## Sharing the files

A step is recorded at a webapp Save, a snapshot, an agent run's start or
end, a rollback or a carry, and at no other moment. Words typed in another
editor and shared before any of these are credited to the co-author who
records next. So:

- The docs tell co-authors to take a snapshot before sharing.
- Recording writes two small files into `authorship/` when they are missing,
  so a shared git repository needs no setup:
  - `.gitattributes` with `journal/*.jsonl merge=union`. Git then keeps both
    sides' lines without a conflict. The union merge is built into git.
    Order never depends on line order.
  - `.gitignore` with `labels.json`, `head.*`, `open.json` and `.lock`.
    These are this machine's own and are worked out again. Committed, the
    first two would conflict at every merge. In a repository that already
    tracks them, the docs give the one `git rm --cached` command.
- `dossier export` records the draft's text as the person's step before it
  bundles, for each draft that already has a journal. It leaves out
  `open.json`, which describes a run on this machine.
- `dossier restore` never drops a journal line. For a `journal/*.jsonl`
  that exists here, it keeps the lines here and adds those only the archive
  has. Other files are overwritten, as today.
- A waiting Save (`pending/*.json`) stores the id of the person who saved,
  so another machine that records it credits them. One without an id, from
  an earlier release, is the person's at this machine.

## Reading a journal with branches

- Read every `journal/*.jsonl`, drop repeated ids, and order entries so
  each follows all of its `prev`. Break ties by `at`, then `id`, so every
  machine gets the same order.
- An entry with an empty `prev` starts a line of work. More than one is
  allowed.
- An entry whose `prev` is in no file refuses the journal, as today. The
  message adds that the missing entry may be in a co-author's journal file
  that was not shared.
- A **head** is an entry no other entry follows. One head is the ordinary
  case and behaves as today, sidecar included.
- With several heads the sidecar is not used. The labels of each head come
  from replaying its own ancestors.
- `restore` can name any earlier entry, on any branch.

## The merge

**When.** The next recorded step on a journal with several heads writes one
`merge` entry whose `prev` names every head, sorted by `at`, then `id`. Its
`to` is the text on disk. A report writes nothing: it works out the same
merge in memory.

- **Every head already ends at that text** (two people recorded the same
  merge): nothing is written until a step changes the text. That step
  writes the merge of the agreed text first, then its own entry. Writing it
  at once would let two machines answer each other's merges for ever.
- **A rollback, a carry or an Undo**: each already records the text on disk
  before its own step. That record is the merge, so the `restore` or
  carried `edit` after it follows one entry, as today. Only `merge` ever
  names several `prev`.

**Who.** `by` is the author of the step, chosen as for any other step: the
person at this machine, or the open run.

**Whose word.** Diff the merged text against each head's units, with the
diff every step uses. For each unit of the merged text:

| Found in | Label |
| --- | --- |
| One head | That head's label |
| Several heads, same label | That label |
| Several heads, different labels | The head where the unit sits in the longest unchanged run; on a tie, the first in `prev` |
| No head | The entry's author |

The third row is worth its extra code. In 150 simulated merges of
40-sentence texts, where the true author of all 89,495 words was known, it
gave 19 wrong labels. Letting the first head win every disagreement gave
656. The texts were sentences from `docs/`, not real drafts.

A draft recorded while git's conflict markers are still in it needs no
special case: both copies keep their authors, and removing one is an
ordinary deletion.

**How it is stored.** As the change from the first head, using operations that
exist, `m` for moved prose included. Units found only in another head, or
taking their label from one, are `c` and `cu` with their runs, as in a carry. A
run keeps its `true` mark when its author was worked out.

**What it counts.** Only units inserted by the merge itself (`i`, `u`) add
to `written`; carried ones were counted by the entry that wrote them.
`written` sums every entry once, however many branches lead to it.
`removed` is empty, because the branches already recorded their own
deletions; words dropped during the merge are not counted as removed. No
report shows `removed`.

Two people who each merge by hand and each add the same word both wrote it:
`written` counts it once for each, and `kept` gives it to one, by the rule
for heads that disagree.

**Format version.** `v` stays 1. Released versions already refuse an
unknown `kind`, and a journal folder with files beside `person.jsonl`, as
written by a newer version.

### Worked example

An agent run `r7`, started by `ana`, wrote the sentence. `ana` and `ben` each
changed it apart. `ana` merged the two by hand and added "directly".

| Version | Text |
| --- | --- |
| `e1`, `r7` | The twin receives sensor data from the asset. |
| `e2`, `ana` | The twin **streams** sensor data from the asset. |
| `e3`, `ben` | The twin receives **live** sensor data from the **physical** asset. |
| `e4`, merge by `ana` | The twin **streams live** sensor data **directly** from the **physical** asset. |

| Word | In `e2` | In `e3` | Label |
| --- | --- | --- | --- |
| The, twin, sensor, data, from, the, asset | `r7` | `r7` | `r7` |
| streams | `ana` | | `ana` |
| live, physical | | `ben` | `ben` |
| directly | | | `ana` |

```json
{"v": 1, "id": "e4", "prev": ["e2", "e3"], "kind": "merge", "at": "2026-12-22T10:00:00Z", "from": "f2", "to": "f4", "by": {"person": "ana"}, "ops": [["k", 3], ["c", "live", [["ben", 1]]], ["k", 2], ["i", "directly"], ["k", 2], ["c", "physical", [["ben", 1]]], ["k", 1]], "removed": {}}
```

`from` is the first head's text. The totals, for a draft of 11 words:

| Author | Written | Kept | Share |
| --- | --- | --- | --- |
| `ana` | 2 | 2 | 18% |
| `ben` | 2 | 2 | 18% |
| agents | 8 | 7 | 64% |

If both had typed "streams", the two heads would disagree on that word, and
it would go to the side with the longer unchanged run around it.

The labels above were checked by running `operations` on these texts with
a throwaway script. The entry and its replay are not built.

## The report

- Rows: the configured person first, always, even at zero; then other
  people by id; then `person`, when it is not the configured id; then
  `agents`, always. A person other than the configured one gets a row only
  with something written or kept. With no name set this is today's two
  rows.
- Whether an author is an agent is asked of the record's agent list, not
  by comparing with `person`.
- `tint` covers every author. Each range gains `author`: a person's id, or
  `agents`. `skill` is empty on a person's range.
- With a name set, the explanatory text says "the person at this machine"
  where it now says "the person". With none, it is unchanged.

## The Read view

With only `person` and `agents` in `rows`, the toolbar keeps today's
**Agent text** button and behaviour. With any other person, **Authors**
takes its place and opens a row under the toolbar. The button keeps its old
label until the report has loaded once, on the first click, because only the
report knows who is named:

```text
[ Authors v ]
  Show:  [■ agents]  [□ ana]  [□ ben]  [□ person]
```

- Opening it turns on agents only. Each toggle shows or hides one author.
- The toggles are the report's rows, in row order, and wrap when narrow.
- Hovering a tinted word names the author, and for an agent the skill.
- Agents keep today's colour. People take fixed colours in row order. They
  repeat past the last one, which the names on hover make bearable. Every
  colour meets WCAG AA contrast with the text on it, in both themes.
- Ranges of hidden authors are still walked, so a repeated word is matched
  at its own place; they are just not marked.

## Tests that must exist

- Two people and two runs give three rows, in the CLI and the webapp.
- With no id set, the rows, the written report and the Read view match
  today's.
- The worked example, from `ana.jsonl` and `ben.jsonl` on disk
  to its totals.
- Both people type the same word; both back-fill the same old draft; both
  record the same merge; three heads; a merge during an open run; a rollback
  and a carry on a journal with two heads.
- An archive restored over a newer journal loses no line.
- A missing co-author entry names the likely cause.
- Two lines of work in one person's file, joined by git's union merge.
- A real `git merge` of two clones conflicts in no `authorship/` file.
- A draft recorded with conflict markers in it, then resolved.
- The Read view highlights each author apart, and hovering names them.

Line and branch coverage stays at 100%.

## Limits kept on purpose

- Fewer than five words moved by one side count as retyped, as in any step.
- A journal shared without the draft text it describes is merged against
  the wrong text, and the words arriving later count as the receiver's.
  Share the draft and its dossier together.
- Co-authors need the same version. A release before this one, given only
  a journal it does not know by name, starts a second one.
- Text typed outside the webapp and shared unrecorded is the receiver's.
- Releases from 9.30.0 to 9.32.1 gave worked-out entries random ids. Two
  co-authors who both opened the same old draft in them get its `written`
  counts doubled. Who wrote each word, and `kept`, are unaffected.
- An assembled book still has no labels taken from its chapters.

## Not in this PR

- Declaring an author (#1530, #1541). It should follow soon: until then
  words recorded as `person` cannot be claimed.
- Removing `agent-run` snapshots (#1539).
- Accepted suggestions (#1483, #1484).

## Left to the builder

Module boundaries, the number of people's colours and their values, how
the branch replay is stored in memory, and the order of the tasks.
`docs/AUTHORSHIP.md` is edited in the same PR so that the two agree,
together with `docs/CLI.md`, `docs/REVIEW.md`, `docs/web/REVIEW.md`,
`docs/DOSSIER.md` and `config.toml.example`.
