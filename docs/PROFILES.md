# 🪪 Reader cards and the read-through

**Webapp twin:** [Reader cards in the webapp](web/PROFILES.md).

Status: **how-to.**

A **reader card** describes one kind of reader. An agent can write a draft
for that reader. In a **read-through**, a separate agent reads a draft as
that reader, and reports what they could not follow and what looks wrong. It
never changes the draft, and no finding blocks anything.

For a read-through you need a draft
([WRITING-PROCESS.md](WRITING-PROCESS.md)). The [sample
project](examples/README.md) has a card, `my-engineers`, and the report of one
real reading made with it. The outputs below come from there.

## 🧾 What a card is

One Markdown file with fixed headings:

| Heading | Holds |
| --- | --- |
| `# Title` | the card's name on screen |
| `## Reader` | who they are, what they want, what loses them |
| `## Use freely` | terms they work with |
| `## Remind in one clause` | terms they have met and may have forgotten |
| `## Explain at first use` | terms new to them |
| `## Say which meaning is intended` | words they could take wrongly |
| `## Start from` | familiar cases an explanation can begin with |
| `## Wrong beliefs` | what such readers often have wrong |
| `## By chapter` | notes for one book, with a `###` heading for each chapter |

*Reader* and at least one of the three term lists are required. The rest
may be left out. Each term is a bullet of its own and stands in one of the
three lists only. `###` may group the terms of a list.

Six **samples** come with chitragupta. They were written for a book on
digital twins, and they are read-only:

```console
$ chitragupta profile card list
cs  sample  CS
ece  sample  ECE
ece-cs  sample  ECE + CS
ece-me  sample  ECE + ME
ece-me-cs  sample  ECE + ME + CS
me  sample  ME
my-engineers  yours  ECE + ME
```

[Where the samples come
from](https://github.com/prasadtalasila/chitragupta/blob/main/docs/communication-model/reader/README.md)
says how they were made, and which have been tried.

## ✍ Step 1: make a card

Copy the sample nearest to your reader, under a name no card has. A name has
lower-case letters, digits and single hyphens, at most 40 characters:

```bash
chitragupta profile card copy ece-me my-ece-me
```

Or ask your coding agent for one, in your own words: "make a reader card
for second-year physics students who have never programmed". You can point
it at a syllabus or at a draft. The `reader-card-writer` skill starts from
the nearest sample, checks what it wrote, and names the terms it was least
sure of. Move those yourself. In a terminal, Claude Code saves a new card
without asking you, and asks before it changes a card you have. Codex and
OpenCode ask, or not, as you have set them.

## 🔧 Step 2: edit it

Your cards are in `content/profiles/readers/cards/`, one file each. Open
`my-ece-me.md` in any editor, save it as UTF-8, then check it:

```console
$ chitragupta profile card check my-ece-me
The card my-ece-me has no problems.
```

A file whose name no card can have, such as `Civil_Engineers.md`, is not a
card: `profile card list` names it, for you to rename.

A problem is printed with its line. A card with problems can still be
shown and mended, but no draft is written for it or read with it until
`check` passes. The title is what the webapp shows, so change it in a copy.

## 🖊 Write a draft for a card

A draft can name the card it is written for, in one line at the top of its
[`scope.md`](DOSSIER.md#scopemd-the-boundary), such as `- card: my-ece-me`. The
skills that write, revise or comment on the draft then follow that card: they
use the terms the reader knows freely, remind or explain the others, and put
the reader's wrong beliefs right.

| To | Do this |
| --- | --- |
| name a card in a new draft | add `"card": "my-ece-me"` to the `scope` of [`dossier init --prepare`](CLI.md#-chitragupta-draft-dossier) |
| name or change it in a draft you have | `chitragupta draft dossier set-card <draft> my-ece-me` |
| take it off | `chitragupta draft dossier set-card <draft> --none` |

- **The card and the text under `## Reader` both count.** The card says which
  terms are known; the text adds what is special to this draft.
- **With no `- card:` line, nothing changes**: the agent writes for the reader
  that `## Reader` describes. No card is ever chosen for you.
- **A card changes no text by itself.** After you name one for a draft that is
  already written, ask for a reading (Step 3) and have the findings fixed.
- **Each chapter of a book names its own card**, as any draft does.
- A card with problems, or one that does not exist, is refused. If the card is
  deleted or broken later, the agent says so in one line and goes on with
  `## Reader`.
- A [verbatim digest](VERBATIM-DIGEST.md) keeps its papers' words, so it does
  not use the card.

## 📄 Read a draft with no card

A card is optional. The text under `## Reader` in the draft's
[`scope.md`](DOSSIER.md#scopemd-the-boundary), your own `###` headings
included, can stand in for one, and you then need neither step above. Ask for
a reading and name no card: when `scope.md` has no `- card:` line, the skill
reads the draft as this draft's own reader. In a command, that reader is
called `draft-reader`:

```bash
chitragupta review reader <draft> --card draft-reader --brief
```

The description lists no terms, so the agent judges from it what such a
person knows. Make a card when several drafts share a reader, or when it
matters which terms are explained. No card can be called `draft-reader`, and a
draft whose `scope.md` describes no reader is refused, with what to do.

## 📖 Step 3: ask for a reading

Ask your agent, and name the draft and the card: "read
content/drafts/dt-overview/staleness-chapter.md as my-engineers". You can name
one section only. With no card named, the reading uses the card the draft is
written for, or else the draft's own reader. No command starts a reading by
itself: an agent has to do it.

**A separate agent does the reading.** The conversation you ask may have
written the draft, so the `reader-read-through` skill starts a new agent and
tells it only the draft, the card and the part to read. If your coding agent
cannot start one, the skill gives you a message to send in a new
conversation.

You can go on editing while it reads. A finding whose sentence you changed
meanwhile is left out, and the report says that the draft changed since.

The reader hands over two kinds of finding:

- **wording**: a term or sentence this reader cannot follow, with the words
  to put instead. At most 20 in one reading, the worst first.
- **correction**: a number, count, reference or statement that looks wrong,
  with the working and the right value. At most 200 are kept.

The agent files them with `chitragupta review reader`, the command you use
to see them. It checks each finding first, and leaves out a finding whose
quote is not in the draft exactly once, and one that names a citekey your
corpus does not hold, and says so. When it leaves out every finding, it
files nothing, the glossary lines handed over with them included, and the
report stays as it was. A new reading takes the place of the card's last one,
and the command says how many open findings it did not find again. To see how
the report stands now:

```console
$ chitragupta review reader content/drafts/dt-overview/staleness-chapter.md
Reader read-through: content/drafts/dt-overview/staleness-chapter.md
  my-engineers: 7 wording, 1 correction
```

It then prints the path of the report, which has every finding in full. That
file says when it was filed; what you answer later shows in the webapp and in
this command.
Read a draft with several cards and the one report holds a part for each.

## 📚 What earlier chapters teach

The reader of Chapter 5 has read Chapters 1 to 4. For a chapter of a
[book](WRITE-A-BOOK.md), chitragupta collects the terms that the earlier
chapters define, and the reader treats them as known.

They come from the `## Glossary` in each earlier chapter's
[`scope.md`](DOSSIER.md#scopemd-the-boundary), in the order of the book's
outline. A chapter counts whether or not you have accepted it. To see what
the reader starts from, print the card with these terms after it:

```bash
chitragupta review reader content/drafts/twin-basics/ch-staleness.md --card my-engineers --brief
```

For a term in no glossary, the reader searches the text of the earlier
chapters. When one of them explains the term, the report suggests a line for
that chapter's glossary, and nothing writes it unasked. When they only use
the term, it is reported.

The reader also knows the words you marked as known, here and in the earlier
chapters ([below](#-what-the-reader-knows-and-where)). `--brief` prints them
after the terms taught, each with its chapter and its sentence. When a word
that is taught or known means something else in this chapter, the reader
reports it as used in another sense.

## ✅ Step 4: answer the findings

| You decide that | Do this |
| --- | --- |
| the text should change | tell your agent "fix 2", by the number in its list. The `draft-reviser` skill makes that one change |
| this reader knows the term | `chitragupta review reader <draft> --card my-ece-me --knows <id>` |
| the reader does not know it after all | `chitragupta review reader <draft> --card my-ece-me --forgets broker` |
| the finding should not be shown again | `chitragupta review agenda <draft> --accept <id>` |
| it should come back after all | `chitragupta review agenda <draft> --unaccept <id>` |

- `--knows` keeps the term with this draft, for that card. No card is changed,
  so it works for a sample too. In a book, the word is known from this chapter
  onwards. A correction is never settled by it.
- `--accept` dismisses a finding in this draft. The id is in the report. A
  wording is dismissed for its card, and a correction for every card. It
  stays so after a new reading, until its sentence changes.
- A finding whose sentence changed is no longer shown, whether the error is
  gone or not. Only a new reading can tell.

Open findings also stand in the draft's [agenda](AGENDA.md), once you file
it again. They are always left to you: `agenda-reviser` repairs none of
them.

## 🧠 What the reader knows, and where

The words you mark are kept in the draft's `scope.md`, under its `## Reader`,
for each card ([the format](DOSSIER.md#what-the-reader-knows)). You can add
one there yourself.

| A word is | It counts for |
| --- | --- |
| marked in a chapter of a book | that chapter and every later one in the outline, for that card |
| marked in a draft of no book | that draft, for that card |
| defined in an earlier chapter's glossary | every later chapter, for every card |
| under *Use freely* on a card | every draft read with the card |

- The outline is read each time. Move a chapter, and its words count from its
  new place; a finding that this opens or settles needs no new reading.
- A draft that you add to an outline later brings its words with it.
- A word used in another sense is reported all the same, and only this draft can
  settle it. Mark that finding too, and its sentence is kept apart from the
  usual sense.
- A finding you marked stays in the report when a later reading does not find it
  again, as a dismissed one does. Take the word off and it is open again.
- A term that the reader knows in every draft belongs on the card: move it to
  *Use freely* there.

## 🕰 When a report is out of date

A card's part of the report is **stale** when, since it was read:

- the draft changed;
- the card changed, is gone, or has problems and cannot be used. A term added
  to *Use freely* does not count, nor does a word marked as known;
- the draft was read as its own reader, and the text under `## Reader`
  changed;
- an earlier chapter's definition that the reading used changed, or is gone.

The command says which:

```console
$ chitragupta review reader content/drafts/dt-overview/staleness-chapter.md
Reader read-through: content/drafts/dt-overview/staleness-chapter.md
  my-engineers: 7 wording, 1 correction; stale: the card changed since
```

Findings whose sentences are still there are shown all the same. Ask for a
new reading to bring the report up to date.

## 📁 Where the files are

| File | Holds |
| --- | --- |
| `content/profiles/readers/cards/<name>.md` | your cards |
| `content/dossiers/<topic>/<stem>/scope.md` | the card the draft is written for, its own reader, and the words marked as known |
| `content/review/<topic>/<stem>.reader.md` | the report, with `.json`, `.tex` and `.pdf` beside it |

An upgrade never touches your cards. If it brings a sample with the name of
one of yours, yours is used and `profile card list` says so. `draft dossier
export` packs the reports and not the cards, so keep the cards with a [full
backup](MIGRATION.md#-a-full-backup). The words marked as known go with the
draft's dossier.

## 🚧 Limits

- **A finding is a model's judgement.** Check a correction before you use
  it. In our trial, a model made eight readings: seven of a chapter, or a
  section of one, in one book, and one of the sample chapter. They used one
  card, whose copy read the sample, and the instructions were mended between
  them. The model that ran the trial then judged the findings, once; no
  person did. An error found by two readings counts twice.

    | | Right | Wrong | Not worth saying |
    | --- | --- | --- | --- |
    | 38 corrections | 23 | 6 | 9 |
    | 135 wordings | 110 | 3 | 22 |

    Two of the right corrections were errors planted for the test. The six
    wrong ones were two mistakes, each made in every reading of its chapter.
- **The glossaries decide what counts as taught.** A term that an earlier
  chapter explains and its glossary lacks depends on the reader finding the
  explanation. In three readings of the trial it did not, and reported the
  term.
- **A second reading shows partly other terms.** Every whole chapter of the
  book reached the limit of 20 wordings, so a term the report does not name
  may still need an explanation.
- **We have tried writing for a card on a few texts only**, judged by a model.
  In two sections late in a book, a card did no better than one paragraph
  about the same reader. In short chapters that stand alone, the judges
  preferred the text written for a card, mostly for the wrong beliefs it put
  right.
- **A report with no findings is no proof** that this reader can follow the
  draft. No real reader has checked the cards or the findings.
- **Let one reading of a draft finish before you start the next.** Each hands
  its findings over in the same file, so two at once can lose the findings of
  one, and no message says so.
- **Only Claude Code has been tried.** The skill is written for Codex and
  OpenCode too.

## ⏭ Next steps

- [CLI.md](CLI.md#-chitragupta-profile-card) has every command for cards, and
  [`review reader`](CLI.md#-chitragupta-review-reader) its flags and JSON.
- [REVIEW.md](REVIEW.md) has the other checks.
- [`review feedback`](REVIEW.md#-feedback-on-one-section-review-feedback) is
  for an opinion on one section, with no card.
