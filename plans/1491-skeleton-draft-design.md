# A skeleton before the full draft

Status: **approved by the owner 2026-12-24, with the two safeguards under
[Keeping the author's version](#keeping-the-authors-version).** Written for
[#1491](https://github.com/prasadtalasila/chitragupta/issues/1491) (CW-9).

**Written for** whoever plans and builds it. **Assumed:** the dossier
([docs/DOSSIER.md](../docs/DOSSIER.md)) and the shape of a genre skill
([docs/SKILL-STRUCTURE.md](../docs/SKILL-STRUCTURE.md)).

Decisions marked **(owner)** were made by the owner in chat on 2026-12-23
and 2026-12-24. Those marked **(proposed)** are this document's, and
approving it approves them.

## Why

A genre skill goes from retrieval straight to finished prose. An author who
would have dropped a third of the points, or taught them in another order,
finds out only after the prose exists, when both changes are expensive.

A skeleton puts a stop before the prose. Each paragraph is one point and one
supporting sentence, with its citekeys. The author cuts points that are not
relevant and rearranges the rest **(owner)**, then asks for the full draft.

**This changes #1491's purpose.** The issue argued from tokens: a thin first
draft is worth having if authors rewrite most of the prose, so it waited for
first-draft retention numbers. The trial below showed a different use, a
review stop, which does not depend on how much prose is kept. The retention
gate is therefore dropped, and the issue is rewritten to say so. The number
itself has not been measured, and the issue must say that too.

### The trial

On 2026-12-23 a skeleton on digital twin standards was written with
`textbook-chapter-writer` and a long prompt, then expanded with
`draft-reviser`. The owner judged that the approach works. It is one run of
each half, on one genre and one model, so it shows the idea is usable and
says nothing about how reliably an agent follows it. It also showed that:

- `draft-reviser` carries no drafting rules, so the session had to find the
  chapter skill's own rules itself;
- its "`Edit`, never `Write`" rule does not suit a pass that rewrites every
  section;
- stamping the skeleton was wrong: the stamp is for text that is final, and
  it makes the author's deliberate cuts read as drift.

## Goals

- An author can ask for a skeleton of a survey, a textbook chapter or a
  thesis chapter **(owner)**, edit it as an ordinary draft file, and have it
  expanded.
- The expansion keeps the author's order and never brings back a cut point.
- An author who does not ask for a skeleton sees no change.

## Not goals

- Tutorials, deep-research reports, digests and research papers.
- A board of draggable cards. It can be added later over the same file.
- Expanding one section at a time. The expander does the whole draft, and
  `draft-reviser` handles sections afterwards.
- Saving tokens. Retrieval and scoring run in full, and expansion adds a
  second session.

## What would make it a failure

- A skeleton run that carries on into full prose.
- An expansion that restores, merges away or silently reorders a point.
- A genre skill that follows its own steps less well than before.
- A skeleton that gets into a book, or is taken for a finished draft.

## Approaches

**Where the skeleton lives.**

| | What it is | Trade-off |
| --- | --- | --- |
| **A. The draft file (owner's choice)** | `content/drafts/<slug>` holds points instead of prose | The gate, snapshots and editor already work on it. It needs a visible status, because it looks like a draft |
| B. `outline.md` | Points are stored in the dossier beside the briefs and queries | Keeps plan and prose apart, but needs a new format, its own citation check and its own editing support |
| C. A, plus a board in the webapp | Each point is a card to drag or cut | Easiest to rearrange, and much the most to build |

**Which skill writes it.**

| | Trade-off |
| --- | --- |
| **One new `skeleton-writer` (recommended, tested first)** | The skill ends at the skeleton, so nothing has to be skipped, and the genre skills are untouched. It repeats the commands for scope and retrieval |
| A "stop here" step in each genre skill | No repetition, but the agent must ignore the rest of a skill written to finish, and every ordinary run carries the extra branch |
| Three skeleton skills, one a genre | Most of each would be the same text |

**Which skill expands it.** A new `skeleton-expander`, not `draft-reviser`,
whose rules (small edits, drift findings offered one at a time) point the
other way.

## The skeleton format

In Markdown:

```markdown
## Why Twins Need Standards

**Point:** Interoperability has levels, and each level fails in its own way.
A construction-engineering study takes its levels from a cloud standard [@key].

**Figure idea:** The levels as a ladder, with one failure beside each.
```

- A **point** is a paragraph that opens with `**Point:**`: at most 20 words,
  then one supporting sentence on the next line.
- **One-line entries** use the same shape: `**Figure idea:**`,
  `**Table idea:**`, `**Worked example:**`, `**Exercise:**`, `**Gap:**` and
  `**Your result:**`. The last marks where a thesis author's own results
  belong, and no agent ever fills it in.
- In a thesis chapter's `.tex` file the marker is `\textbf{Point:}` and
  citations are `\citep` or `\citet`.
- Two entries carry what the writer could not place, in the section it belongs
  to: `**Not grounded:**` for an outline claim with no source, and
  `**Unused pick:**` for a pick that supports no point. The author deletes the
  line, or turns it into a point. The expander writes neither.
- `(uncited)` ends a supporting sentence that has no source. A survey may not
  use it. A textbook chapter may. A thesis chapter may, except for a claim
  about the literature.
- In a textbook chapter, each teaching section opens with
  `**Serves:** Objective 1`, and each exercise names its objective. Before You
  Start (the background and the objectives) is ordinary text and is not
  parsed as points **(proposed)**.
- An author may add a point with no supporting sentence. The expander then
  looks for a source, as it would for an `outline.md` claim.

### Brief, claim, query, pick and point

**(owner)** The skills must know what each of these is. No link between them is
recorded.

| | What it is | Written by | In the draft |
| --- | --- | --- | --- |
| Brief | An instruction about a section: what to cover, stress or leave out | The author | Never. It is obeyed, not quoted |
| Claim | Something the author wants the section to say. It is not evidence | The author | Reworded, and only with a source found for it |
| Query | Words to search the corpus with | The author | Never. Only what it finds can be used |
| Pick | A passage the author chose as evidence | The author | Through a point that cites its paper |
| Point | One thing the draft will say, with what supports it | The skill, then the author | It becomes the prose |

**A point stands on its sources alone.** It is valid when it cites at least one
source and every key it cites has an `evidence.md` block. A textbook point
marked `(uncited)`, and a thesis author's `**Your result:**`, are the
exceptions. `stage skeleton` and `points` check this, which is stricter than
the gate: the gate asks only whether the paper is in the ledger. Claims and
picks are never consulted, so deleting one never affects a point. A pick's
passage is already in `evidence.md` by then, as a `quote:`.

One point may answer several claims, which is usual in a survey, and one claim
may need several points. Claims are merged only when one sentence states them
together. A claim with no source gets its own `**Not grounded:**` line and is
not hidden inside a merged point.

**What this gives up.** Code cannot tell that a claim was left out, or which
point answers it. The writer checks its points against the outline's claims
before it stops. How often one still goes missing is not measured.

**Where the definitions live.** The table goes into `genre-steps.md` §4, which
the genre skills read when a draft has an outline, and into `skeleton-writer`
itself. §4 names `brief:` today and never says what to do with it, so this
closes that gap for every genre skill. It also says that the `claim:` field of
`evidence.md` is a different thing: what a source establishes, in the skill's
words.

## The stage of a draft

One line in `scope.md`'s header, `- stage: <value>`, says where a draft is.
A dossier without the line behaves as today, so nothing on disk needs
migrating.

| Value | Meaning | Set by |
| --- | --- | --- |
| `skeleton-planned` | The author asked for a skeleton that is not written yet | `dossier init --skeleton` |
| `skeleton` | The skeleton is ready for the author | `dossier stage <draft> skeleton` |
| `expanding` | The author's edits are recorded, and prose is being written | `dossier stage <draft> expanding` |
| `draft` **(owner)** | A completed draft, whether a genre skill wrote it in one go or the expander finished it | `dossier stamp` |
| `revised` **(owner)** | `draft-reviser` or `corpus-reviser` has finished a pass on it | `dossier stamp` |
| *(no line)* | A draft from before this feature, or one still being written | |

**`stamp` sets the last two (proposed)**, so no genre skill or reviser needs
an edit. Every one of them already ends on `stamp`, and `agenda-reviser`
never runs it. The rule: from `expanding`, the stage becomes `draft`.
Otherwise it becomes `revised` if `retrieval.md` holds a revision marker
(`mark-revision` writes one at the start of every reviser pass), and `draft`
if it does not. An older draft gets its line at its next stamp. A person's
own edits do not change the stage: `status` already reports those as
`CHANGED since last stamp`.

**Transitions (proposed).** The stage only moves forward:
`skeleton-planned` (or no line), `skeleton`, `expanding`, `draft`, `revised`.
`skeleton` is refused on a draft already at `skeleton` or later, because a new
baseline would hide the author's cuts. The way back is `dossier rollback` to a
skeleton snapshot, which restores `scope.md` and its stage line too; a label
already taken gets a number (`skeleton-edited-2`). A draft that holds prose
cannot become a skeleton.

**An existing dossier (proposed).** `init --skeleton` adds the line to a
dossier that already exists, provided the draft is missing or holds only a
title and headings. That covers an author who ran `init` first, and the
webapp's title-only draft. Otherwise it refuses.

The name avoids `dossier skeleton`, which already exists and writes
`outline.md` from a draft's headings. That command does not change.

### `draft dossier stage <draft> <value>`

The command does the bookkeeping, so that an agent has nothing to forget:

- **`skeleton`** runs the citation gate and refuses on a failure. It refuses
  a draft with no points. It then takes a snapshot labelled `skeleton` and
  writes the line. It never stamps.
- **`expanding`** takes a snapshot of the author's version labelled
  `skeleton-edited`, then compares the draft with the newest skeleton
  snapshot. If anything is uncertain (a possible rewording, or a paragraph
  that does not parse), it changes nothing else, leaves the stage as it is,
  says which snapshot holds the author's version, lists the cases and exits 1.
  Settling a case edits the draft, so the copy comes first. Run again on the
  same text, it takes no second one. The agent asks the
  author once about the whole list, and records each answer with `dossier
  points <draft> --settle <id> same|cut`. Answers the author already gave in
  the webapp are used and not asked again. Only then does it append the cut
  points to `steering.md`, write the line and print the comparison. It also
  takes out of `steering.md` each line it wrote there for a point that is
  present again, and does not record a cut point whose words another point
  still has. Run again while
  already `expanding`, it prints the recorded comparison and writes nothing,
  so an interrupted session can resume.

**`dossier stamp`** has one rule at `skeleton-planned`, `skeleton` and
`expanding`. It refuses while the draft holds only a title and headings, or
while any skeleton marker, or anything near one, is left, and names the lines
and what to do; `**Your result:**` is the exception, reported and allowed.
Otherwise the draft becomes `draft`. So an author who changes their mind and
writes prose instead of the points is not stuck. In finished prose
`**Exercise 3 (Objective 1, easy).**` and `**Worked example.**` are labels,
not markers.

**The pipeline knows its own snapshots by the `trigger` in their manifest**,
`skeleton` or `skeleton-edited`, and never by the label. An author's own
`dossier snapshot --label "skeleton 3"` is therefore never the baseline.

### `draft dossier points <draft>`

Read-only, except for `--settle`, which records one answer in the dossier's
`skeleton-settled.json`. It lists every point and one-line entry by section
and compares them with the newest skeleton snapshot:

| Class | Rule |
| --- | --- |
| Kept | Same text, same section, same relative order |
| Moved | Same text, in another section or another order |
| Uncertain | A section has both an unmatched old point and an unmatched new one, so the new one may be a rewording; or an unmatched new point in another section is like the old one; or the old one's words are still in the file, in another entry or in Before You Start. Printed in likeliest pairs for the author to settle |
| Cut | In the snapshot, matched by nothing and in no question |
| New | In the draft, matched by nothing and in no question |

It also reports a kept point whose supporting sentence or citekeys changed,
a cited key with no `evidence.md` block, a heading that
`outline.md` has and the draft does not, and a textbook objective that no
section or exercise names any more.

Text is compared after folding case, spacing and markup. Similarity orders
the suggested pairs and decides whether to ask about two in different
sections. It never decides that a point was cut.

**When two points in different sections are alike.** Any one of these is
enough:

- they share at least 0.3 of their words (Dice, on the first five letters of
  each word of four letters or more);
- 0.6 of their letters match (`difflib`'s ratio), for short points;
- they have the same supporting sentence, beyond a bare citation.

The numbers come from the owner's trial skeleton on digital twin standards.
Its 51 entries give 1,113 pairs of entries from different sections, all
unrelated. Against them stand 17 real rewordings: 16 of its points beside the
sentence that replaced each in the expanded chapter, and one pair from a trial
over the sample corpus.

| Threshold | Rewordings asked about | Unrelated pairs asked about |
| --- | --- | --- |
| words >= 0.4 | 14 of 17 | 1 of 1,113 |
| words >= 0.33 | 14 of 17 | 8 of 1,113 |
| **words >= 0.3** | **16 of 17** | **15 of 1,113** |
| words >= 0.25 | 16 of 17 | 30 of 1,113 |
| letters >= 0.6 | 7 of 17 | 0 of 1,113 |
| letters >= 0.4 | 15 of 17 | 88 of 1,113 |

It is set low because the two mistakes cost differently: a needless question
costs one answer, and a missed rewording forbids a point the author kept. The
one missed shares no word with its rewording ("Published architectures cover
only part of the reference architecture" and "Few systems implement all of
it"), so such a pair is still recorded as cut. The 17 are few, and from one
author's chapter.

**A point is never lost in silence.** A paragraph that does not parse is
listed, however it was typed: indented, in a list or a quotation, with the
bold, the colon or the blank line wrong, after a LaTeX heading or `\label` on
the same line, or in Before You Start. Only a complete fence, a verbatim
environment, a comment and front matter made of `key: value` lines are text.

### Keeping the author's version

**(owner)** The expansion overwrites the draft file, so the author's edited
skeleton must be saved before any prose is written. `stage expanding` does it,
but an agent could skip that command. So:

1. **In the webapp**, **Expand to a full draft** takes the `skeleton-edited`
   snapshot itself, on the click, before it fills in the request. It is
   unavailable while the open text has unsaved edits. If the snapshot fails, no
   request is written.
2. **In the terminal** there is no button, so `stage expanding` is the
   expander's first step, before it reads anything else. It takes the snapshot
   before it asks anything.

`stage expanding` uses a `skeleton-edited` snapshot that already matches the
draft, and does not take a second one.

## What the author's edits mean

| The author... | What happens |
| --- | --- |
| Reorders sections in both `outline.md` and the skeleton | Nothing to resolve. Sections are matched by heading, and order is not compared |
| Leaves the two in different orders | The skeleton's order is used |
| Renames a heading in the draft only | The agent proposes the same rename in `outline.md`, and the author approves it ([Renaming a heading](#renaming-a-heading-in-both-files)) |
| Cuts a point | It is recorded in `steering.md` under a dated `## Cut from the skeleton`, and is never written again |
| Cuts a point that answers a claim in `outline.md` | The skeleton wins. The outline is not changed |
| Cuts every point that cites a paper | The `evidence.md` block stays, and the author is told it can be pruned |
| Moves a point ahead of one it depends on | The order is kept, the wording is repaired and the repair is reported |
| Cuts the last section or exercise that names an objective | Reported. Nothing is added to fill the gap |

Cut points go to `steering.md` and not `rejected.md`. A citekey in a
`rejected.md` row marks the *paper* as turned down, and later revisers trust
that, while here only a point was dropped. Cut exercises, examples and figure ideas
go to `steering.md` too, although a textbook chapter's `rejected.md` may also
hold such rows, so that all of an author's cuts are in one place. Every
reviser already reads `steering.md` first.

## Renaming a heading in both files

**(owner)** Queries and picks are matched to a section by its heading, so a
heading renamed only in the draft cuts them off. An agent may not write
`outline.md`, so the rename is a command that a person approves:

```bash
python -m chitragupta.draft dossier rename-heading <draft> --from "<old>" --to "<new>" [--apply]
```

- It changes that one heading in `outline.md`, keeping its level, brief,
  claims, queries and picks, and the `figures (<old>):` lines of
  `evidence.md`, which name the section too. It never writes the draft.
- It is a dry run without `--apply`, and `--apply` is a person's to allow,
  like every other write to the outline. The agent asks the author first, in
  chat: a trial on 2026-12-24 showed that not every session shows an approval
  prompt.
- It refuses if the draft has no heading `<new>`, if the outline lacks
  `<old>` or already has `<new>`, or if `<old>` appears twice.
- `dossier status` and `dossier points` name an outline heading that the draft
  lacks, with the likeliest new heading and the command to run. For a
  skeleton the match comes from shared points, and otherwise from position
  and shared citekeys.
- It works on any draft with an `outline.md`, not only a skeleton.
  `draft-reviser` offers it in its table of drift findings, one row there.
- The webapp shows the difference under that section of the outline, with a
  choice of which heading to keep.

If the author declines, the draft keeps its heading and the outline section is
reported as unmatched.

## `skeleton-writer`

One procedure for three genres:

1. Settle the genre from the request, or ask. Refuse any other genre and
   name the skill that writes it.
2. Name the reader and the scope, choose the collection, and open the
   dossier with `init --skeleton`, which also accepts an existing draft that
   holds no prose. If it refuses, stop.
3. Take the genre's opening step (table below).
4. Retrieve, score and record, following `outline.md` if there is one.
5. Write the arc for a survey or a thesis chapter, as their skills do.
6. Write the points in the genre's section order.
7. Rebuild the section map, run the verbatim scan, and run
   `dossier stage <draft> skeleton`.
8. Record the token mark, present the skeleton, and stop. Tell the author
   how to edit it and how to ask for the expansion.

| | Survey | Textbook chapter | Thesis chapter |
| --- | --- | --- | --- |
| Opening step | Group kept sources into themes | Write 3 to 5 learning objectives | State the research question |
| Section order | Framing, a section a theme, gaps | Before You Start, teaching sections, exercises, summary | The order that answers the question |
| Citations | Every point | Only where a source helps | Every point about the literature |
| One-line entries | Table ideas, gaps | Worked examples, exercises, figure ideas | Your results, figure ideas |
| File | `.md` | `.md` | `.tex` |

### How it uses `outline.md`

The outline's sections, in its order, become the skeleton's sections. The
genre's own sections (framing, gaps, exercises) are added around them.

| Field | In the skeleton |
| --- | --- |
| `brief:` | Steers which points the section makes and what it leaves out. Never printed |
| `claim:` | Becomes one or more points, reworded to the 20-word form, each with a source found for it. One that cannot be grounded becomes a `**Not grounded:**` line. The author decides whether to keep it |
| `queries:` | Run word for word before any other search, logged as `declared`. If they come up thin, further searches are logged as `extended` |
| `picks:` | Each gets an `evidence.md` block with the span as its `quote:`, and is used in at least one point of that section. A pick that supports no point becomes an `**Unused pick:**` line |

A section that declares only queries gets its points from what they find.
With no outline, or one that fails its check, the skill breaks the topic into
sub-themes itself. The genre skills follow the same rules, in `genre-steps.md`
§4; only the output differs.

The expander reads the outline again for `brief:` and for the picks' quotes.
It does not rerun the queries or bring back a claim whose point was cut.

The format and the genre table sit in the skill itself. The rules for scope,
scoring, thin results and disagreement stay in `genre-steps.md` and
`collection-scoping.md`, which it points to as the genre skills do.

Its description has to win a request such as "write a survey skeleton"
against `survey-writer`, so each of the three genre skills gets one line in
"When to invoke" that sends a skeleton request across. That is their only
change.

## `skeleton-expander`

1. Read `scope.md` and `steering.md`. Refuse a draft whose stage is not
   `skeleton` or `expanding`, and send it to `draft-reviser`.
2. Run `dossier stage <draft> expanding` and settle what it reports. Ask the
   author only about the uncertain cases. For a renamed heading, run
   `dossier rename-heading --apply`, which asks by itself.
3. Read the genre's drafting rules, from the table below.
4. Find a source for each new point that has none, with `--log`. If nothing
   supports it, say so and leave the claim out, except in a textbook
   chapter, where it may stay uncited.
5. Write the prose section by section, in the author's order. Whole sections
   may be rewritten. Every point is either in the prose or named in the
   report. Thesis chapters get `provenance.json` here, because the author
   may have moved citations between sections.
6. Run the steps that the skeleton left out: the critique, the gate, the
   references, the renders, the prose check and the verbatim scan.
7. Log the pass in `revisions.md`, then stamp, which
  moves the stage to `draft`, and record the token mark. This is the draft's
  first stamp.

| Genre | Read before writing |
| --- | --- |
| Survey | `docs/writing-standards/genres/survey.md`; `survey-writer`'s drafting, table, figure and final reread steps, and its reference file |
| Textbook chapter | `docs/writing-standards/genres/textbook-chapter.md`; `textbook-chapter-writer`'s steps for the background, motivation, sources, worked examples, exercises, figures, Check yourself blocks, closing the loop and the reread as a student, and its two reference files |
| Thesis chapter | `docs/writing-standards/genres/thesis-chapter.md`; `thesis-chapter-writer`'s drafting, provenance, figure and final reread steps, and its reference file |

Steps are named by their bold title and not their number. A test checks that
every file and title in the table exists, so a renamed step cannot leave the
expander pointing at nothing.

No new file goes into `.claude/skills-common/references/`: what the two
skills share with the genre skills is there already.

## Changes elsewhere

- **`draft-reviser`**: a row for renamed headings, and one row in "When to
  invoke" that sends a draft with a
  skeleton stage to `skeleton-expander`, since "expand" is one of its own
  trigger words.
- **`dossier init --skeleton`** writes `skeleton-planned`. It is refused for
  the four genres above that have no skeleton.
- **`dossier status`** prints the stage and the next command.
  `status --steps` shows the drafting, references, render and stamp tasks as
  not done at the three stages before `draft`.
- **`draft unit accept`** refuses a draft at `skeleton-planned`, `skeleton`
  or `expanding`, so a skeleton cannot be assembled into a book.
- **`draft render`** still works on a skeleton, with a one-line note.
- **Policy**: `dossier points` is read-only, and an agent may run `--settle`.
  `dossier stage` may be run by an agent, as `stamp` may, since it writes only
  dossier bookkeeping and snapshots. `rename-heading --apply` is a person's to
  allow, and so is `drop-pick --apply`.

## In the webapp

Every verb above is reachable from the webapp over the same core **(owner's
standing rule)**. The webapp does not run skills itself: it puts a message
that names the skill into the agent's prompt box, and the person sends it.
"Hand to agent" and "Feedback on one section" already work this way.

| Where | What the author sees | What it does |
| --- | --- | --- |
| New-draft dialog | "What should the agent write first?", the full draft or a skeleton, for the three genres | `init --skeleton` |
| Draft page, planned | The present preparation strip | "Hand to agent" fills in a request for `skeleton-writer` instead of the genre skill |
| Draft page, Skeleton step | "Skeleton: 46 points, 4 cut, 3 moved, 1 new" | The counts open the `points` list. **Expand to a full draft** fills in a request for `skeleton-expander` |
| Draft page, draft or revised | The stage, and **Revise...** | A small form: what to change, and whether to search again. It fills in a request for `draft-reviser`, or for `corpus-reviser` when "Re-check against the whole corpus" is chosen, with a note that this costs much more |
| Outline | "This heading differs from the draft", with the three choices | `rename-heading`, behind its confirmation, or an edit to the draft |

### Where reports go

A report that exists only in the chat is lost when the conversation closes, and
offers nothing to act on. Everything the author must decide is therefore read
from files by `dossier points`, and shown as cards of a new kind, **Skeleton**,
in the Cards panel beside the editor. The terminal prints the same list.

| Card | Read from | Actions |
| --- | --- | --- |
| Claim without a source | a `**Not grounded:**` line | **Find a source** opens Query with the claim's words. **Keep as uncited** makes it a point (textbook chapter only). **Drop** deletes the line. The outline keeps the claim |
| Pick not used | an `**Unused pick:**` line | **Add as a point** starts a point that cites it. **Drop here and in outline...** removes the pick from both files **(owner)**, after a confirmation that shows both lines |
| Reworded, or cut? | the comparison | **Same point** or **I cut the old one**, through `--settle` |
| Heading differs | the comparison | **Use the draft's heading** changes `outline.md`. **Use the outline's heading** changes the open draft text. **Leave both** |
| Objective with no section | the comparison | **Go to objectives** |
| Point without support | the rule for a valid point | **Find a source**, **Keep as uncited** (textbook chapter only) or **Drop** |

**Dropping a pick.** No command removes a pick today, only a hand edit of
`outline.md`. This adds one, a person's to allow like every outline write:

```bash
python -m chitragupta.draft dossier drop-pick <draft> --heading "<section>" --citekey <key> --digest <span digest> [--apply]
```

It removes that one line from the section's `picks:`, and the label too if
nothing is left under it. `outline.md` changes at once, and the skeleton's line
goes from the open text and is saved with it. If the pick's `evidence.md` block
is no longer cited, the author is told that it can be pruned.

`draft style` must skip the skeleton's marker lines. Today it reports the
citekey in an `**Unused pick:**` line as `BareCitekey`.

Actions that change the draft edit the open text and are not saved until the
author saves, as Style fixes already are. A thin declared query is shown by the
Outline step already. **Expand to a full draft** works with cards still open:
the expander asks about the uncertain ones, and leaves out every
`**Not grounded:**` and `**Unused pick:**` line and says so.

What the expander itself reports (wording repaired after a move, a new point
with no source) goes in its `revisions.md` entry, which `draft diff` prints
beside each changed section. Its chat message is a summary of that entry.

The wireframes are the owner's to approve: the new-draft dialog, the skeleton
page with its cards, and the Revise... form.

**Revise... is new (proposed).** Today neither reviser has a button. The author
types the request, and the harness picks the skill from its description. Now
that the stage is shown, the strip is the natural place for it.

### Three steps, one artefact each

| Step | Holds | File |
| --- | --- | --- |
| Prepare > **Outline** | The author's plan: briefs, claims, queries, picks | `outline.md` |
| Draft > **Skeleton** (new) | The points | The draft file until it is expanded, then the `skeleton-edited` snapshot |
| Draft > **Content** | The prose | The draft file |

- **While the draft is a skeleton**, the Skeleton step is where it is read,
  edited and settled. Content says that the full draft is not written, and
  links there. Points are never shown as if they were prose.
- **Once it is expanded**, Content holds the prose, and Skeleton shows the
  approved points and the cut ones, read only. It can be shown beside the draft
  or rolled back to.
- **With no skeleton**, the step reads "not used", as Outline does.
- The skeleton and the full draft share one file, one after the other, so the
  views are separate although the file is not.

**One merge.** Today's Prepare > Skeleton is a step with a single button, which
writes `outline.md` from the draft's headings. It is not a view: it runs once,
its result is what the Outline step shows, and it refuses ever after. The
Outline step's empty state already sends the author there to press it. So the
button moves into that empty state, as **Start from the draft's headings**
beside **Start empty**, and the old step leaves the menu. Its command and route
do not change. The step id `skeleton` then belongs to the new step.

**Changing one heading in an existing outline** needs no new outline. The
author edits it in Outline > Edit, or renames it in the draft. Either way the
two differ, and the Outline step and the Skeleton card offer the same three
choices, whichever file was changed.

The wireframes are on the `issue-assets/webapp-layout` branch, in
`wireframes/proposals/skeleton-draft/`.

OpenCode's copies of the skills end in `-opencode`, so the message uses that
name there, as the Feedback form does.

## Not measured

**(owner)** No skill-bench run is made for this work. What follows is therefore
unmeasured, and the PR says so:

- how reliably an agent stops at the skeleton, in any harness;
- whether an outline's claim is ever left out in silence;
- whether the expander takes its copy before it writes, and opens the files in
  its table. Earlier runs found that OpenCode with a local model often did not
  open a file that a step pointed to;
- the effect of the new definitions in `genre-steps.md` §4 on ordinary drafts.

`skeleton-writer` stays a skill of its own because it leaves the genre skills'
own steps alone, not because a comparison favoured it.

## Testing

- `points`: each class; a point moved between sections; two identical
  points; an uncertain pair answered each way; `.md` and `.tex`; a file the
  author edited so that a marker is malformed.
- `stage`: each transition, each refusal, a second skeleton, and an
  interrupted expansion.
- `unit accept` refuses, and `status --steps` does not call a skeleton done.
- The expander's table resolves. Both skills are inside a size cap, and
  their copies for the other harnesses match.
- `stamp`: each stage it writes, on a one-go draft, an expanded skeleton, a
  revised draft and an older draft with no line, and each refusal.
- A point stays valid when `outline.md` loses its claims and picks, and stops
  being valid when its citation or that key's `evidence.md` block goes.
- `drop-pick`: the right line goes when two picks share a paper, and every
  refusal.
- `rename-heading`: every refusal, the items kept, and an agent's `--apply`
  reaching a person.
- One webapp end-to-end test: create with the checkbox, edit, see the counts,
  rename a heading.

## Delivery

One branch, one PR and one MINOR version **(owner's standing rules)**. The
core verbs come first (`stage`, `points`, `rename-heading`, `drop-pick` and
`stamp`'s stages), then the two skills, the webapp and the
documentation: `docs/GENRE.md`, `docs/SKILL-STRUCTURE.md`,
`docs/DOSSIER.md`, `docs/CLI.md`, the webapp help, the roadmap row, #1491's
row in `docs/AUTHORSHIP.md` and the paper's credit in `docs/INSPIRATION.md`.
The six WRITE-A-* guides are not changed.

## Left to the builder

How likely pairs are ordered, module names, exact messages, the policy row
numbers, and any layout the wireframes do not show.
