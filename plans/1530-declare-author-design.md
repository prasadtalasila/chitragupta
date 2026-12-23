# Declaring who wrote a draft's unrecorded text

Status: **approach and design approved by the owner 2026-12-22.** For
issues #1530 and #1541, one PR and one MINOR version.

**Written for** whoever builds or reviews that PR. **Assumed:**
[docs/AUTHORSHIP.md](../docs/AUTHORSHIP.md), which owns the journal's format,
and the code in `chitragupta/core/draft/authorship/`. **Not covered here:**
anything under [Not in this PR](#not-in-this-pr).

## Why

Drafts written by a skill before authorship was recorded count as the
person's. That over-claims human authorship, and the person who knows better
cannot say so. A co-author's emailed text has the same problem.

## The command

```text
chitragupta draft dossier declare-author <draft> --author agents
chitragupta draft dossier declare-author <draft> --author agents --at 003
chitragupta draft dossier declare-author <draft> --author ben --unrecorded
```

| Form | What it gives to the named author |
| --- | --- |
| neither flag | Every word with no recorded author, up to now |
| `--at <snapshot>` | The same, in that snapshot and earlier ones |
| `--unrecorded` | Only the change that is not recorded yet |

- `--author` is `agents` or a person's id. `person` is an id.
- Person-only, and denied to an agent. The webapp has the same command.
- One draft per command. `--at` and `--unrecorded` exclude each other.
- It never changes a word credited to a recorded agent run, a Save or any
  other observed step.
- A later declaration over the same text replaces the earlier one.
- `--unrecorded` must run before anything else records the change. With
  nothing unrecorded and a declared step last, it corrects that step's author.
- With nothing to declare it refuses and writes nothing. That includes a
  declaration that would change nobody, because the text already has that
  author.
- Without `--unrecorded` it is refused while a draft that has a record holds an
  unrecorded change. Recording the change on the way would make it the
  person's for good. The message says to take a snapshot or to use
  `--unrecorded` first.

## Approaches

| | Trade-off |
| --- | --- |
| **A `declare` entry naming the entries it covers** (chosen) | Append-only. Rollbacks, merges and `--at` follow from replaying the journal. Every release before it refuses a journal that holds one as written by a newer version |
| Rewrite the worked-out entries | Breaks the append-only rule, and two co-authors' copies would differ |
| Mark the snapshot | Ties authorship to snapshots again, which #1539 removes |

## The record

A baseline declaration, one line of `journal/ana.jsonl`:

```json
{"v": 1, "id": "d1", "prev": ["e9"], "kind": "declare", "at": "2026-12-22T10:00:00Z", "from": "f7", "to": "f7", "by": {"agent": "declared", "for": "ana"}, "declared_by": "ana", "covers": ["e1", "e2"]}
```

`by` is `{"person": "ben"}` for a person. An `--unrecorded` step is an
ordinary `edit` with `declared_by`.

**Replay.** Before the walk, each covered id is mapped to its latest
declaration. A covered entry is then read as if `by` were the declared author.
Every label after it follows, a `restore` to an older text included.

**What a baseline covers.** An entry whose author was worked out:

- an `inferred` entry by a person. One by an agent run the snapshots show is
  left alone;
- a carry or merge entry holding runs marked worked out, for those runs only,
  and not for a run already declared.

An observed entry and an `--unrecorded` step are never covered by a baseline.

**`--at N`.** For snapshot N and each earlier one, take the first entry that
ended at its text, with everything that entry follows. Taking the first, and
not the last, keeps a later rollback to N from pulling in later steps.

**The label.** In memory and in the sidecar, a declared person is
`declared:ben` and declared agents are `declared`. The mark then survives
merges, carries and rollbacks with no second list to keep in step.

## What a person sees

- `review authorship` counts declared words in the author's own row, and adds
  one line under the table when there are any:
  `Declared, not recorded: 40 of ben's units, 1200 of agents'.` People come first,
  in the order of the rows, and agents last.
- The Read view's hover text ends in "(declared)".
- The Versions screen has **Declare author…** at the top and on each row, which
  opens the form with the snapshot filled in. The confirmation says how many
  units change author before anything is written.

## My calls

- **An open agent run.** A baseline is refused while a run is open and has
  changed the draft, because nobody can yet say whose those words are.
  `--unrecorded` is allowed: the person states whose they are.
- **`dossier versions` does not show a declaration**, though #1530's first
  text asked for it. Declarations belong to the journal, not to a snapshot.
- **The row of a declared person** is that person's ordinary row.

## `corpus-reviser`

The docs say it marks no start. It does: it follows `draft-reviser`'s step 1,
which runs `mark-revision`. Only the wrong statements change, in the report
text, `docs/REVIEW.md`, `docs/DRAFT-ITERATION.md` and `docs/AUTHORSHIP.md`,
plus one test. No skill file changes.

## Limits kept on purpose

- A change already recorded, by a Save, a snapshot or an agent run's end,
  cannot be declared.
- Co-authors must upgrade together. An earlier release refuses a journal that
  holds a `declare` entry. It reads one that holds only `--unrecorded` steps,
  and shows those as recorded, not declared.
- Correcting a baseline after a merge can leave a few words under the earlier
  name: those only one side still held. `--at` after a merge can miss the same
  words.
- A correction that had to join two lines of work cannot itself be corrected
  with `--unrecorded`: the last step is then the join.
- A tutorial's `code/` and solution folders are outside the record.

## Not in this PR

Removing `agent-run` snapshots (#1539), accepted suggestions (#1483, #1484),
several drafts in one command.
