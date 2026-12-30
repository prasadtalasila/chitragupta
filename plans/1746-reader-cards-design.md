# Profiles, part 1: reader cards and the read-through

Status: **design, approved by the owner 2026-12-29.** Written that day for
[#1746](https://github.com/prasadtalasila/chitragupta/issues/1746), from `main`
at 9.58.9.

**Written for** whoever plans and builds part 1. **Assumed:** the margin cards
(`frontend/src/cards/`), `review feedback`
(`plans/1483-section-feedback-design.md`), the command policy
(`chitragupta/core/policy/`) and the parity census (`tests/feature-parity/`).

Mockups: <https://claude.ai/artifact/1cbyUwpXcMrg5EbusWB6LY> (private to the
owner, who approved the three screens on 2026-12-29).

## Why

An author wants a draft read as any reader, or any mix of readers, without
writing each card by hand. In the trials on seven chapters, a model reading as
one reader found unexplained terms and wrong numbers. Today the cards are sample
pages in `docs/`, a run is pasted by hand, and its findings end up in issue
comments, away from the sentences they are about.

## The whole, and this part

The owner chose one new category, **Profiles**, beside Corpus and Activity. It
holds two halves with one shape: a full set, a profile that selects from it, and
a card, which is the short text a skill reads.

| Part | Holds | Issues |
| --- | --- | --- |
| **1 (this design)** | reader cards, the read-through, the Profiles screen | #1746 |
| 2 | reader profiles, subject and chapter graphs, cards worked out from them | #1757, #1758, #1759, half of #1722 |
| 3 | techniques, books, writing profiles and their cards | #1722, #1723 |

Parts 2 and 3 get designs of their own. This part must leave room for them and
build nothing of them: the menu shows no entry that does nothing.

**Goals.** Keep, copy, write and edit reader cards. Read one draft as one card.
Save the findings and show them beside their sentences. Do all of it from the
command line and the webapp.

**Non-goals.** No graphs, no profiles, no set operations, no use of a card while
drafting, no score.

**Anti-goals.** The read-through never changes the draft. No finding blocks
anything. Never show a finding that names a citekey the ledger does not hold.
Never call a model from `chitragupta/core/`. An upgrade never touches an
author's cards. With no card in a project, every command behaves as today.

## Decided by the owner, 2026-12-29

1. A category of its own, named **Profiles**.
2. The model saves a card; the author edits it. There is no accept step.
3. **One card is one file.** There are no versions beside it. A redo starts from
   its present text.
4. The model runs the draft against the card, saves the findings, and they show
   in the review cards panel.
5. A finding has two answers: **Reader knows this** adds its term to the
   draft's own known words (settled on 2026-12-30, below); **Dismiss** hides it
   for that sentence until the sentence changes.
6. Two editors: **Sections** and **Markdown**. Sections is shown first.
7. **A copied card must have a new name.**
8. **Chapters are read in sequence.** What an earlier chapter defined and
   explained need not be explained again.
9. **A separate agent does the reading**, never the conversation that asked.
10. A term an earlier chapter explains but its glossary lacks is suggested for
    that glossary.
11. The findings are **a review report of the draft**, like the other checks,
    and are items in its **agenda**.

## Decided by the owner, 2026-12-30

1. **A reading does not take the draft from the person.** An agent in a *Reads
   only* conversation may save the reader report, "if this does not effect the
   user for more than five seconds and user gets a status message while this
   process is being run". It may save nothing else.
2. The status message has a **Cancel** button, and says what editing meanwhile
   costs: a finding whose sentence changed does not show.
3. **An agent in a terminal saves a new card without asking.** Changing a card
   asks, as before, and so does a new one in the webapp.
4. **Known words belong to the draft, never to a copied card.** Reader knows
   this writes the term and its sentence into the draft's `scope.md`, for the
   card it was read with, a sample included. In a book a word is known from the
   chapter where it was marked, onwards. No card is made or changed by it.
5. **A draft needs no card.** "Whatever text comes under ## Reader can work as
   reader card till the cards are ready."

## Approaches considered

| Home | Trade-off | |
| --- | --- | --- |
| **A. One category, Profiles** | one way to list, edit, check and make cards, built once; the shared shape must be right early | **chosen** |
| B. Two categories, Readers and Writing | plainest names; five places in the top bar, similar screens and commands built twice | |
| C. No category, steps inside a draft | least to build; one card serves many drafts, so it has no clear home | |

The order was also weighed: this part comes before the graphs, because six cards
already exist and the author sees findings at once. Until part 2, a card a model
writes can miss terms: the hand-written Chapter 5 card named 26 of 78.

Everything below this line is the designer's proposal unless it repeats a
decision above.

## The card

One Markdown file with fixed headings. The name is the file's stem: lower-case
letters, digits and hyphens, at most 40 characters.

```markdown
# ECE + ME

## Reader
An engineering graduate, mechanical or electronics. ...

## Use freely
- calculus
- Bayes' theorem

## Remind in one clause
- time constant

## Explain at first use
### software
- API
- broker

## Say which meaning is intended
- load: force, electrical power, or data traffic

## Start from
- Models: a warm body cooling, beside a capacitor discharging

## Wrong beliefs
- a live link makes a digital twin

## By chapter
### Data for digital twins
New, in this order: tuple, binding, broker, schema.
Shorten: aliasing, quantisation.
```

- **Reader** and at least one of the three term lists are required. The rest may
  be missing. An unknown `##` heading is an error.
- **One term is one bullet.** Terms hold commas, so a comma list cannot be split
  safely. `###` groups a list's terms and is optional.
- **By chapter** is free text under a heading for each chapter, for a card
  written with one book in mind. The skill uses the entry that fits the draft
  and passes over the rest. Its terms are not checked against the three lists.
- A term stands in one of the three lists only. Terms are compared without
  regard to case or runs of white space.
- The instructions to the model, today's `# TASK`, are not in the card. They
  belong to the skill.
- `profile card check` reports each problem with its line. A card that fails
  cannot be used for a read-through, and can always be opened and mended.

### Where cards live

| | Place | Changed by |
| --- | --- | --- |
| samples | `assets/profiles/readers/cards/` in the package | nobody; read-only |
| the author's | `content/profiles/readers/cards/<name>.md` | the author and the agent |

The six cards in `docs/communication-model/reader/cards/` move to `assets/` in
the new form, and the docs pages link there, so there is one copy. Terms that
share a line today are split into bullets. The chapter notes of the ECE, ME and
CS cards go under *By chapter*. Only `# TASK` and the reading rules beside it
leave the cards, for the skill.

**Names.** A name is unique over samples and the author's cards together. Copy
always asks for a name and refuses one in use, the original's included. If an
upgrade ships a sample whose name an author already uses, the author's card
wins, and the list says that a sample is hidden behind it.

## Commands

```text
chitragupta profile card list   [--json]
chitragupta profile card show   <name> [--json]
chitragupta profile card check  <name> [--json]
chitragupta profile card copy   <name> <new-name>
chitragupta profile card delete <name>

chitragupta review reader <draft> --card <name> [--alone] [--json]
chitragupta review reader <draft> --card <name> --brief [--alone] [--json]
chitragupta review reader <draft> --card <name> --knows <finding-id>
chitragupta review reader <draft> --card <name> --forgets <word>
chitragupta review agenda <draft> --accept <id>      # Dismiss
chitragupta review agenda <draft> --unaccept <id>    # Undo
```

- An author edits a card in any text editor and runs `check`, or uses the
  webapp.
- `review reader --knows` adds a finding's term to the draft's known words, and
  `--forgets` takes a word off. Given a finding's id instead of a word,
  `--forgets` undoes the press on that finding: only its sentence goes when the
  finding was about another sense and the word holds other sentences. Both
  answer with the report as it stands and render nothing.
- `review reader --card` takes in what an agent found (next section). With no
  handoff file waiting, it prints the filed report. It never starts a model.
- `profile` is a fifth command group: `chitragupta/profile.py`, `cli/profile/`,
  `core/profile/`. `core/profile/` imports neither the drafting nor the review
  code; review may import it.

## The read-through

Two new skills, both shipped to users:

- **`reader-card-writer`** writes or revises one card from the author's
  description, a syllabus or the sample nearest to it, saves it, and runs
  `check`. It marks nothing as proposed: the author edits the file.
- **`reader-read-through`** reads one draft, or one section, as one card. It
  reads the card with what earlier chapters taught, the draft and the dossier's
  `scope.md`, whose reader stays the draft's main reader.

**Who reads.** The conversation that was asked starts a fresh subagent and gives
it only the card, the terms taught earlier, the paths of the draft, its
`scope.md` and the earlier chapters, and the task. It passes on nothing it knows
about the draft: it may have written it. The subagent reads, searches and runs
`review reader`; the conversation gets back the counts and what was dropped.
Stop ends the subagent too, and its tokens count towards the draft. In a harness
that cannot start one, the skill says so, asks for a new conversation to do the
reading, and stops.

The skill keeps the task the trials used: two lists, worst first.

| Kind | Limit | Each finding holds |
| --- | --- | --- |
| **wording** | 20 | the quote, the card line it breaks, the smallest fix, and the term if it is about one |
| **correction** | none | the quote, what is wrong with the working shown, the right value and what it assumes |

The agent writes `reader.json` in the draft's dossier and runs `review reader
--card`, as `section-feedback` does with `feedback.json`:

```json
{"card": "ece-me", "section": null, "as_read": "3fa85f64a1b2", "findings": [
  {"kind": "wording", "term": "broker", "quote": "The sentence.",
   "why": "New to this reader.", "fix": "a message broker, a program that ..."}]}
```

`as_read` is the mark of the text that `--brief` printed when the reader
started, so that a draft edited meanwhile makes the new report stale.

The command checks the card, the draft and the report on file first, and what it
refuses then leaves the file where it is, as does a file written for another
card. Otherwise it takes the file and deletes it, whether or not it can be used.
It checks each finding, files the report, and prints counts, what was dropped
and why, and the report's path. It prints no long list, because the agent
stream cuts output at 16 KB.

**The person keeps the draft.** The conversation may only read, so it changes
neither the draft nor its dossier but for two things: `reader.json` in the
dossier of a draft that is there, and the report `review reader` files from it.
Both are saved unasked only for a draft and card whose reading the webapp
follows while a page can show its line. Any other asks, naming both.
`review feedback` differs: it files nothing, and its conversation still asks
before it writes `feedback.json`. `--knows` and `--forgets` stay a person's, and
a conversation that holds one draft still files no reading of another. The person
edits while the agent reads. A finding whose sentence is gone when the hand-over
is taken in is dropped, and the report is stale, because `as_read` is not the
text on disk.

**A finding is dropped, with the reason,** when its quote is not in the draft
exactly once, or when it names a citekey that is not in the ledger. A quote may
come from anywhere in the draft, tables, equations, code, captions and headings
included, because that is where many wrong numbers are. This is wider than
`review feedback`, whose rewrites need plain prose. Each run keeps its first 20
wording findings. Corrections are capped at 200, to refuse a runaway file.

## What earlier chapters taught

The reader of Chapter 5 is the card's reader **who has read Chapters 1 to 4**.
The trials ignored this: Chapter 2's glossary defines *REST API*, and the shared
card still asked for it to be explained in Chapters 3 and 4.

**Where it comes from.** For a draft that is a unit of a book, code collects the
terms in the `## Glossary` of each unit before it in the book's outline
(`spec.md`), with their definitions and chapters. No model is used. Units after
it, appendices included, do not count. An earlier unit counts whether or not it
has been accepted; one with no glossary is named in the result. A draft in no
book has nothing taught earlier.

### How it is used

| The term is | The read-through |
| --- | --- |
| in an earlier glossary, in the same sense | treats it as known: no finding |
| in an earlier glossary, in another sense | may ask which meaning is intended, and names the earlier chapter |
| in no earlier glossary, but explained in earlier prose | the skill searches the earlier chapters before it reports a term, and leaves this one out |
| used earlier, never explained | reports it |

The second row is real: Chapter 4 defines *schema* as "twin as schema", and
Chapter 5 uses the word for a data format. Only the model can judge the sense,
so code gives it the definition and never drops a finding on the word alone. It
hands such a finding over with `"sense": "other"`.

**Missing glossary lines.** When the reader finds a term explained in an earlier
chapter whose glossary lacks it, it hands over the term, the chapter, the
sentence that explains it and a definition. The command checks that the sentence
is in that chapter once and that the glossary still lacks the term, and lists
the line in the report under `glossary`. It is a suggestion, not a finding: it
is not counted, and nothing writes it unasked. The command line prints the line;
the webapp lists it with the Reader report, where **Ask agent to add** fills the
agent box. One whose term has since been added is no longer shown.

- **The card is not changed.** What a book teaches belongs to the book, and what
  its reader brought to it is kept with the draft (next section); the card
  serves other drafts too.
- `review reader <draft> --card <name> --brief` prints the card with the terms
  taught earlier and the known words. The skill starts from it, and a person can
  read it.
- `--alone`, and a tick box in **Read as…**, read a chapter as if it stood by
  itself, for a reader who dips in. It is off by default.
- The report records which it was, and the earlier terms it used. A part is
  stale when one of those terms has gone, moved after this chapter or been
  redefined. New ones do not make it stale.

## Known words

They stand in the draft's `scope.md`, under `## Reader`, in a `###` subsection
for each card, named by the card's file name:

```markdown
## Reader

An engineering graduate, mechanical or electronics.

### ece-me

- broker
  > The report reads from a message broker.
- broker (in another sense)
  > The broker sold the shares.
```

Code writes an entry from the finding: its term, and its place in the draft on
one line. No model, no definition, no date and no chapter number. A person may
write one by hand, with or without a sentence. A bullet may hold several, one
to a
`>` line. The usual sense and another sense have a bullet each, in plain words,
so that taking one off never takes the other, and another sense never counts as
the usual one in a later chapter.

- The same word again for the same card adds nothing. Taking one off removes its
  bullet and its sentences and leaves every other byte; an empty subsection left
  by that goes. So an Undo gives the file back as it was.
- Both strings are untrusted: one line each, control characters out. A term that
  reads as `draft digest:` or ends in `(in another sense)`, and `<!--` in either,
  get one backslash, which reading takes off again.
- Any other line there is said in the notes with its number.
- **The description** is the whole section without the parts, and a part is a
  `###` named `draft-reader` or as a card can be named, holding only words and
  their sentences. The author's own headings, and a named part with prose in it,
  stay in the description. Code blocks and comments hide what stands in them.

**What counts.**

| The draft | Known to its reader |
| --- | --- |
| in a book | its own list and those of the units before it, in the outline's order as it is at each read |
| in no book, or read alone | its own list |

An earlier chapter that cannot be read is passed over with a note. One function
works this out for the settled state, the agenda, Checks and the brief.

- A wording finding whose whole term is known is settled: "known", or "known
  since <title of the unit>". A correction never is.
- A finding with `"sense": "other"` is settled only by the draft's own list, and
  only when that holds its very sentence as another sense; the card's *Use
  freely* never settles one.
- **A known finding that a later reading misses stays in the report**, as a
  dismissed one does, so that taking the word off or moving a chapter opens it.
  A reading `--alone` keeps those the draft or the card settles, and not those
  known since an earlier chapter.
- Reordering the outline, or taking a word off, opens the finding again with no
  command. Known words make no report stale.
- `--brief` prints them after the terms taught, under "Known in this book" or
  "Known in this draft": the word, the unit's title, the sentences.
- The card's own *Use freely* still settles, for a person who edits a card.

## A draft with no card

The description under `## Reader` in a draft's `scope.md` stands in for a card
under the reserved name `draft-reader`: `--card draft-reader`, and
`### draft-reader` for its known words. No card may take that name.

- The brief prints the description and says that it lists no terms: the reader
  judges from it what such a person knows. `rule` may quote it.
- Known words and earlier chapters count as they do for a card.
- With no `scope.md`, or no text there, it is refused, saying to write the reader
  there or to name a card.
- A part goes stale with "the draft's reader changed" when the description does.
- The webapp and the report call it "this draft's reader". The skill uses it when
  the person names no card, and offers a card only when asked.

## The report

`reader` is a review **aid**, the thirteenth, beside `support`, `verbatim` and
the rest. It files `content/review/<topic>/<stem>.reader.json` and `.md`, with
`.tex` and `.pdf` as for the others. `review results`, `review activity`, the
export bundle and the Checks page take it in as they do any aid.

**One report for a draft holds a part for each card.** A run replaces its card's
part. A run on one section replaces that section's findings for that card.

**A finding's place** is the sentence holding its quote, or every sentence the
quote touches. In a table it is the row, in code the line, and an equation, a
caption or a heading is one place. Its id is an agenda id, and hashes the class,
the section, the place, and the term, or the quote where there is no term. A
wording id also hashes the card.

**A decision outlives a re-run** in which the model words things differently. A
new finding takes the id of an earlier one of the same kind, at the same place,
and about the same term; or, with no term, whose quote overlaps its own. The
report therefore keeps a dismissed finding while its place exists, even when a
later run does not find it again. A second error found in the same table row
gets an id of its own and stays open.

**What is shown.** A finding whose place is no longer in the draft is not shown.
One whose term its reader knows, by the draft's known words or by *Use freely*
on the card, shows as settled, and so does a dismissed one: one muted line, as
other card types do. Undo stands on one the draft itself settled. The payload
says which of these it was, and in which earlier chapter.

**Stale.** The report records the draft's fingerprint and the card as they were
when each part was read. The time goes in a small file beside it, because the
data of a report holds no date. The readable report says when it was filed, and
that later answers show in the webapp and in `review reader`: rendering it alone
would leave its PDF older than it, which hides the PDF. A part is stale when
either has changed since, the report
is stale when any part is, and the dot's age is that of its oldest part. Neither
known words nor terms added to *Use freely* count as a change; otherwise each
press of **Reader knows this** would mark every report stale.

## The agenda

The agenda reads the filed reader report, as it reads the other aids', and gains
two classes:

| Class | Rank | Means |
| --- | --- | --- |
| `reader-correction` | after `prose`, before `unsupported-claim` | a number, count, reference or statement that a read-through found wrong |
| `reader-wording` | last | wording this reader cannot follow |

- **Both are always `[surfaced]`.** They are a model's judgement, and no re-run
  of a check can settle one, so `agenda-reviser` never repairs them. A person
  hands one to `draft-reviser`.
- **One item for one correction**, naming every card whose reader found it.
- **Dismiss is the agenda's acceptance**, as Accept is on the Source, Uncited
  and Verbatim cards: the same record, `<stem>.accepted.json`, so a card and the
  agenda never disagree. The button says *Dismiss*, because "Accept" beside a
  suggested wording would read as taking the suggestion. A wording finding is
  dismissed for its card; a correction for every card, because a number is right
  or wrong for every reader.
- **Settled findings are no items**, those settled by the card included.
- **`--baseline` cannot re-run it**, since that needs a model. The reader
  classes are left out of the comparison on both sides, and `notes` says so.
  `reader` is not listed in `not_refreshed`, which would stop `agenda-reviser`
  every time.
- With no reader report, `## Sources` says *not run*, as for any aid.

## The webapp

1. **Profiles › Readers › Cards.** A list of card, reader, whose, and where it
   was used, with **Edit** on the author's own and **Copy to edit** on samples.
   Copy asks for the new name at once and shows why a name is refused. **New
   card…** asks who the reader is, and fills the agent box for the person to
   send.
2. **The card editor.** Sections and Markdown edit the same unsaved text, and
   switching keeps it. A text that does not parse stays in Markdown, with its
   problems listed, until it does. Save checks the card, and refuses to
   overwrite a file changed on disk since it was opened, offering both texts.
   Delete asks once.
3. **Beside a draft.** A new card type, **Reader**, in Edit and Read view, with
   filters All, Wording, Corrections and Settled. Its dot names the card and the
   age of its report. When several cards have been read, the Filters menu picks
   one at a time, the newest first.
   - **Ask agent to fix** fills the agent box with the finding for
     `draft-reviser`. The person sends it.
   - **Reader knows this** shows only on findings with a term, and takes one
     click, samples included. **Undo** stands beside the message and on the
     settled finding. One settled by an earlier unit says "Known since <title>"
     and offers **Remove it there**, which asks once, naming the unit, and
     changes that unit's list. Both are refused while the agent holds the draft.
     An open Scope editor meets the change as any change on disk: unsaved text
     stays, with the choice between the two.
   - **Dismiss** takes one click, with Undo.
   - **Read as…**, beside Feedback…, asks for a card and a part of the draft. It
     is off while there are unsaved changes, because the agent reads the file.
     It fills the agent box and hands nothing over. It starts with the reader
     this draft was last read as, else this draft's own reader, else the first
     card. "This draft's reader" stands first in the list, with the first line
     of its description, and is left out when `scope.md` describes none.
   - **The status line** shows while a reading of this draft runs, here and on
     Checks: who reads, since when, and that a finding on a sentence changed
     meanwhile will not show. It ends with the counts, or with why nothing was
     saved. **Cancel** stops the reading and its subagent and saves nothing. It
     is off once the findings are being saved. When the request holds more than
     the reading, it first says that the whole request stops.

4. **Review › Checks** gains **Reader**, under the question "Can this reader
   follow it?": what the report counted for each card, its findings, Read the
   report and Download. **Run** opens **Read as…**, because an agent does the
   reading.
5. **Review › Report** lists the two reader classes among the agenda's items,
   with Dismiss.

At phone width the Profiles menu and its page are two tabs, as Corpus is.

### How the page knows that a reading runs

The server works it out from the agent's own commands, which all three harnesses
report with the agent that ran them. No harness says that a skill started or
that a subagent ended.

| What the server hears | The reading |
| --- | --- |
| `review reader <draft> --card <name> --brief` | starts, at the time it was heard |
| the same command without `--brief`, alone or in a chain | is being saved |
| its answer | the filed report is read: the counts, or not saved and reading on, since the skill may mend a file once |
| the turn and every background agent ended, by Stop, an error or itself | is over, once the filed report was looked at again |

Several agents may read one draft as one card, each a section: the reading ends
with the last of them, and Cancel stops them all. A hand-over left by a cancelled
reading, a closed conversation or a crashed agent is deleted when it names that
reading's card, or names none and its reader was heard to write it.

The conversation that was asked may run `--brief` to look at a card. There the
command counts only after the skill's `reading.md` was opened, as OpenCode does,
which starts no separate agent in the webapp. A command that cannot be read with
certainty starts nothing.

## Constraints

- Python 3 standard code only: no new dependency.
- Every command has a policy row and a webapp route, or a recorded reason.
  `copy`, `delete`, `--knows`, `--forgets` and the agenda's `--accept` and
  `--unaccept` need the person's approval each time when an agent runs them.
- The initial JavaScript stays within its budget: Profiles loads on first visit.
- 100% line and branch coverage. One guide page, `docs/PROFILES.md`, its
  counterpart for the webapp, the help bundle, `REVIEW.md`, `AGENDA.md` and
  `ARCHITECTURE.md` are updated.
- The skills state no rule twice that a shared reference already holds.
- Citekeys are never generated, guessed or rewritten, and no check becomes a
  gate.

## Done when

- [ ] Each of the six samples passes `check`, and nothing of the present pages
  is missing from it but the task and its reading rules
- [ ] A card copied, edited in Sections, then in Markdown, and saved is the same
  file as one edited by hand
- [ ] Copying to a name in use is refused, in both surfaces
- [ ] A real chapter read with a card gives a filed report whose findings all
  stand beside their sentences
- [ ] After **Reader knows this**, neither this chapter nor a later one shows that
  term as open for that card, an earlier one does, and reordering the outline
  changes that; Undo gives `scope.md` back byte for byte; after
  **Dismiss**, a second run keeps that finding settled until its sentence changes
- [ ] A read asked for in a conversation that wrote the draft is done by a
  separate agent, in each harness that can start one
- [ ] A term explained in an earlier chapter and missing from its glossary is
  suggested once, and goes when the glossary has it
- [ ] In the trial book, *REST API* gets no finding in Chapters 3 and 4, and
  gets one with `--alone`
- [ ] A wrong number in a table row and one in an equation each get a finding
  beside them
- [ ] A draft with no card is read as its own reader
- [ ] An upgrade leaves `content/profiles/` untouched
- [ ] The report stands in Review › Checks and its open findings in the agenda;
  one dismissed on a card is gone from the agenda, and the reverse
- [ ] A `--baseline` recheck by `agenda-reviser` runs to its end with a reader
  report on file
- [ ] Everything above works from the command line and from the webapp

## Left to the builder

Module names inside the packages, how the parser reports lines, the wording of
messages, the exact policy tiers, and the order of tasks.
