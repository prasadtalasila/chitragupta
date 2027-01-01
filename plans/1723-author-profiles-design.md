# Author profiles and author cards

Status: **draft, waiting for the owner's approval.** Written 2026-12-29 for
[#1723](https://github.com/prasadtalasila/chitragupta/issues/1723), from `main`
at 9.58.15. It is part 3 of the Profiles category that
[#1762](https://github.com/prasadtalasila/chitragupta/pull/1762) begins.

**Written for** whoever plans and builds #1723. **Assumed:** the
[technical repertoire](../docs/communication-model/technical-repertoire/README.md)
and, on branch `1746-reader-cards`, `plans/1746-reader-cards-design.md`.

## Why

The repertoire describes 92 writing techniques, and the wheel already ships its
pages, but nothing reads them. An author should be able to choose a way of
telling a technical story, and have a draft planned and written that way.

**Goals.** The catalogue becomes data. A profile selects from it. Code works out
a short card for the draft's genre, and the drafting skills read that card. Five
starter profiles ship.

**Non-goals.** Learning a profile from a book or from the author's papers. A
skill that adds a book (#1722). Merging profiles. Scores.

**Anti-goals.** A profile never overrides a genre or a writing standard. A card
never asks a model to invent an opinion, an event or standing. Nothing here
blocks a draft. No shipped profile names a book or a person as its model. With
no profile chosen, every command and skill behaves as today.

## Decided by the owner

1. An author profile is a named way of writing a book, not a person (2026-12-28).
2. Shipped profiles mix techniques from several books (2026-12-28).
3. The catalogue is TOML, and its docs pages are generated from it (2026-12-29).
4. A profile is TOML, and the author card is generated from it (2026-12-29).
5. Its entries are **choices**, not rules (2026-12-29).
6. Each choice has a place, and about three are core, at most five (2026-12-30;
   six before the trial).
7. A shape that does not suit the genre is refused, not trimmed (2026-12-29).
8. The card is never edited; the profile is (2026-12-29).
9. A trial comes first (2026-12-29).
10. The trial's result is to go on (2026-12-30).
11. Every card opens by forbidding its method's words as labels in the text
    (2026-12-30).
12. Two techniques join the catalogue (2026-12-30): *set the options side by
    side, in the same terms*, and *a plain definition, with its limit, before
    the term is used*. They take the next free WE ids.

13. WE20 joins them (2027-01-01): *keep sums and set questions out of the running
    text*. So 95 are selectable.

The rest is the designer's proposal.

## Approaches considered

| Master copy | Trade-off | |
| --- | --- | --- |
| **A. TOML in `assets/`, docs pages generated** | one source, and authors can add techniques in the same format; one conversion | **chosen** |
| B. Markdown pages, read each time | least change; a technique is split over three tables, and a shifted column breaks it | |
| C. Markdown pages, compiled at release | docs stay as they are; authors' techniques need a second format | |

For the profile, Markdown with fixed headings was also weighed, as reader cards
use. TOML won because a profile is a list of ids and settings. GEXF, which
reader graphs use, was rejected: techniques have an order inside a shape and no
relations to walk.

## Step 1: the trial

It uses hand-made cards and no new code. It decides whether the rest is built.

Twelve chapters on models for digital twins exist in
`content/drafts/book-chapters/narrative-styles/`, each written from a long
description of one book. `lee-seshia.md` has the build-and-repair structure.
Write two more, with the same reader, sources, objectives and length:

- one from a hand-made `build-and-repair` card;
- one with no profile.

The author reads the three without being told which is which, and says which is
best and which moves are visible. `lee-seshia.md` may be recognised, so the
comparison that counts is between the two new chapters. **Go on** if the card's
chapter is visibly different and the author would rather keep it. If it is
different and worse, mend the card and try once more. **Stop** if it cannot be
told apart, or is worse again. One topic and one reader show whether the card has
an effect, not how large it is elsewhere.

### First round, 2026-12-29

The owner read the two chapters as X and Y and kept **X, the one with no
profile**. The passage that decided it defines the field model and the surrogate
model side by side, in plain words, with the limit of each. The chapter with the
card introduces both in the middle of its story of faults and repairs. By the
rule above, the card is mended and the trial repeated once.

The letters had been given away for the first labels, so the chapters were
relabelled by a second random draw before the owner read them.

### Second round, 2026-12-30: go on

The card was mended: plain definitions first, options side by side where the
reader chooses, build-and-repair in one section only, three core choices instead
of five, and a line that forbids naming the method in the text. Two new writers
drafted P and Q. The owner kept **Q, the one with the mended card**. The passage
that decided it is the list of the three model types, each with what it gives,
costs and cannot do.

**How far to trust it.** The owner had read what was changed on the card, so this
round was only partly blind. The deciding move was put on the card because of
the owner's own answer in the first round. It is one topic, one reader and one
chapter for each side. It shows that a card can carry a preference into a
chapter, and that a badly made card does harm.

### Third round, 2026-12-30: two different cards

One chapter was written with a `rule-and-practice` card and one with a
`plain-guide` card. Each visibly follows its card, and the owner finds the cards
clearly helpful. One chapter repeated a check ("ten times") from its card in the
text, so every card now says that its checks are not for the text.

**The two cards are kept** in `assets/profiles/writing/cards/handwritten/`, named
`<profile>.<genre>.md` (owner, 2027-01-01). Two things differ from
the trial: the line about the checks, and "the oven" became "the chapter's own
example". The headings are now Markdown. They were made by hand, and no command
reads them yet.

**Decided from it by the owner, 2026-12-30:** decisions 10 to 12 above.

### Fourth round, 2027-01-01: stop

One card was generated from the `build-and-repair` profile, then improved: the
genre's own opening shown in the order, the genre's demands left out, amounts for
the length, and two core checks loosened. Two new writers each wrote about 2,000
words on applications of digital twins for the same first-year reader, one with
the skill alone (P) and one with the skill and the card (Q). The owner read them
without being told which was which and kept **P, the one with no card**: "better
and coherent", where Q was "choppy". The Background and the introduction decided
it.

**Likely cause, not proven.** The card gives seven steps for every section and
asks for a limit beside each definition, and nothing on it asks for flow. It says
how to write, which the skill already does well.

A card of 156 words was then drafted from the owner's own judgements, with no
order on it. It was not tried: the owner did not find it promising and stopped
the work. The branch is kept and not merged. Worth trying in the textbook skill
instead: a Background that develops one idea with one example, an introduction
that follows one case with its numbers until the reader needs the new idea, and
paragraphs that each pick up from the one before.

**Over the three blind comparisons** the owner kept no card, the card, and no
card. Each had one chapter a side.

## The catalogue

`assets/profiles/writing/catalogue/`, one TOML file for each family, and
`shapes.toml`.

```toml
[WE1]
name   = "Let a plausible attempt fail, then repair it"
does   = "Show the first idea a sensible person would have, the case that breaks it, and the smallest repair"
check  = "The failed attempt is on the page, and the repair changes only what failed"
tier   = "sensor"          # or "validator"
reader = "one they know of"
needs  = "nothing"         # or "true material", "standing", "open fiction allowed"
rules  = ["T5", "T13"]
# rules_note = "nearest T16"   where no rule fits
strains = []               # e.g. [{ rule = "§4.26", when = "it opens \"I think that\"" }]

because = "..."            # one text for the entry, when a genre is not "may"
[WE1.fit]                  # a genre left out means "may"
# survey = "must not"

[CS1]                      # in shapes.toml
name  = "The climb"
steps = ["CA2", "CA3", "CA4", "WE12", "CA8", "CA9"]
when  = "..."
costs = "..."
unsuited = { }             # genre = "reason", beyond what its steps forbid
```

- **94 techniques** are selectable: today's 92 and the two of decision 12. The
  five section beats that point to another technique (SA3, SA4, SA7, SA8, SA9)
  are aliases, and a profile may use either id. A shape may hold another shape.
  Of the 18, a profile may name the seven for a chapter (CS) and the nine for a
  section (SS). The two for a whole work (WS) wait for a book-wide choice.
- **A shape does not suit a genre** when one of its steps is forbidden there, or
  when its `unsuited` names the genre. The second is needed: the catalogue says
  that CS5 and SS7 hold the claim back and so do not fit a survey, a thesis
  chapter or a deep-research report, and no step of SS7 is forbidden in the last
  two.
- **The 20 mistakes of a writer** (PF11 to PF30) are converted too, in
  `mistakes.toml`. Each is a check on a draft, and none can be selected. Eight
  need judgement, and a model checks a draft for them; see *The careful editor*.
  The 17 false beliefs about learning a style (PF31 to PF47) say nothing
  about a draft, and stay hand-written in their page (owner, 2026-12-30).
- **Book marks stay in `docs/`**, and #1722 decides their form.
- **Rule numbers** resolve against
  `technical-repertoire/writing-standards/rule-numbers.md`; a test fails on one
  that is not there.
- A developer script writes the tables and the shapes into marked blocks of the
  pages under `technical-repertoire/catalogue/`. The prose around the blocks,
  such as *Notes for use*, stays hand-written. A test fails when a block is out
  of date. The first generated pages must hold every entry and note of today's.

**An author's own techniques** go in
`content/profiles/writing/techniques.toml`, in the same form. Their ids start
with `X-`, such as `X-opening-riddle`, so a later shipped id cannot clash.

## The profile

| | Place | Changed by |
| --- | --- | --- |
| samples | `assets/profiles/writing/<name>.toml` | nobody; read-only |
| the author's | `content/profiles/writing/<name>.toml` | the author |

Names, copying and hiding follow the reader cards: a copy needs a new name, a
sample is never changed, and an author's file wins over a sample of its name.

```toml
title   = "Build and repair"
summary = "Start with the plainest version, break it, and mend it."
genres  = ["textbook-chapter", "thesis-chapter"]
basis   = "Selected from the catalogue."
never_say = ["repair", "mend", "fault", "price"]

[shape.textbook-chapter]   # optional, for each genre
chapter  = "CS1"
sections = ["SS1"]         # at most two

[[prefers]]
id    = "WE1"
where = "section"          # chapter, section or anywhere
core  = true
note  = "Break it with a real operating condition."

[[avoids]]
id = "NA5"
```

`title`, `summary`, `genres` and one `prefers` are required. The check reports,
with the id or key:

- an unknown key, id, genre or place, and an id listed twice or on both sides;
- a preferred technique, or a shape, that one of the profile's genres forbids;
- an avoided technique that one of its genres requires;
- more than five core choices, or more than 25 in all;
- a chapter shape given as a section shape, or the reverse;
- `TH3`, which every genre forbids;
- the genres `digest`, whose body is the sources' own words, and
  `research-paper`, for which the catalogue has no column.

A profile that fails cannot make a card. It can always be opened and mended.

## The card

`card(profile, genre)` is plain code with no model. The same inputs give the
same text. It is printed, and an author's project never stores one. The two
hand-made cards in `assets/profiles/writing/cards/handwritten/` are what the
generator is compared with. The generated ones stand one folder up, and a test
fails when one of those is out of date.

1. **Order.** The chapter shape's steps in words, then the section shapes'. With
   none, the genre's own order stands, and the card says so. **Where a genre
   fixes the opening or the ending, that stands**, and the shape orders what lies
   between. A survey, a thesis chapter and a deep-research report open in four
   moves and end on the opening's problem and a next question. The card prints
   those first and last, so there is one order and not two. For a textbook chapter
   it prints Background and Learning Objectives first.
2. **Core choices**, about three, by place: what to do, the note, and the check.
3. **Where they fit**: the other choices, with the line "use one only where the
   passage needs it".
4. **Avoid.**
5. **Take care**: the standard beside each technique that strains one.
6. **Ask the author, never invent**: each choice that needs true material or
   standing.

It opens with the order of precedence: standards and genre, then the reader,
then this card. It then names the method words that must not appear as labels,
which the profile lists under `never_say`. A draft in a genre the profile does
not list gets no card, and the message names the genres it suits.

**A profile may combine its own order** (owner, 2027-01-01): `chapter_order` and
`section_order` list techniques, where `sections` stands for the sections. None
of the 18 shapes matched the two hand-made cards, and with an order of its own a
profile comes near each of them by its choices alone. A note on a step stands
beside it, and `[[avoids]]` takes a note on what to do instead. Rules that merge
several techniques into one phrase were tried and set aside (branch
`1723-merging-rules`, local): the owner wants the card to be the combination
that the profile makes, and nothing else.

**What genres allow today.** In a survey every shape loses a step, so a profile
has no shape there. `CS6` is the only chapter shape that a thesis chapter or a
deep-research report can use.

## Starter profiles

| Profile | Idea | Genres |
| --- | --- | --- |
| `build-and-repair` | start simple, see what it cannot do, add that | textbook |
| `rule-and-practice` | case, rule, worked example, task | textbook |
| `try-and-see` | do a step, look, then name it | tutorial |
| `principle-then-product` | the idea, then real systems | textbook, thesis chapter |
| `claim-and-rival` | defend a claim, and hear its rivals fairly | textbook, thesis chapter, deep research |
| `plain-guide` | everyday comparisons, gentle pacing | textbook, survey, thesis chapter, deep research |

Each draft selection had 16 to 19 techniques. `rule-and-practice` and
`plain-guide` were then cut to 7 and 9, to come near their trial cards: what a
shape or the genre already asks for is not chosen again. Measured against the published
marks, each draws on all twelve books, none of which shows every technique in it.
`rule-and-practice` leans on OpenStax: 14 of its 19, four of them clear habits of
that book alone (EX1, EX14, EG8, TH5).

A selection must drop what its listed genres forbid before it ships:

| Profile | To drop or replace |
| --- | --- |
| `build-and-repair` | CA9, EX3 (thesis chapter) |
| `rule-and-practice` | EX6, EG7 (tutorial) |
| `principle-then-product` | CA9, EX8 (thesis chapter) |

What a genre demands is not on the card (owner, 2027-01-01): the drafting skill
asks for it already.

The draft selections, before those changes:

- `build-and-repair`: CA2 CA3 CA4 CA8 CA9 SA2 SA6 SA10 WE1 WE2 WE4 WE12 TH1 EG3
  EX3 PF7 RH1 NA1
- `rule-and-practice`: CA2 CA8 CA9 SA2 SA5 SA6 EX1 EX2 EX6 EX11 EX14 EG1 EG7 EG8
  WE9 PF6 TH5 NA9 RH4
- `principle-then-product`: CA2 CA3 CA5 CA6 CA8 CA9 WE3 WE5 WE9 WE10 WE16 EX8 NA1
  NA10 EG3 PF3
- `claim-and-rival`: CA3 CA4 CA7 CA10 NA2 NA3 NA10 NA12 WE2 WE4 WE11 PF1 PF3 TH2
  TH5 SA1
- `plain-guide`: CA3 CA5 CA8 NA1 NA4 NA5 NA9 WE3 WE5 WE9 WE10 TH4 EG1 PF1 PF7 RH1

## Commands

```text
chitragupta profile technique list [--family WE] [--genre survey] [--json]
chitragupta profile technique show <id> [--json]
chitragupta profile author list | show <name> | check <name> [--json]
chitragupta profile author copy <name> <new-name>
chitragupta profile author delete <name>
chitragupta profile author card <name> --genre <genre> [--json]
chitragupta draft dossier set-author-profile <draft> <name> | --none
```

`set-author-profile` refuses a profile that fails its check or does not list the
draft's genre.

`profile card`, from #1762, stays the reader card's command.

## Use in drafting

- The dossier's `scope.md` records `- author profile: <name>`, beside
  `- language:`. A draft with no line has none. A book's choice for all its
  units waits for #1760, which must answer the same question for reader cards.
- **When it is chosen.** In the new-draft wizard, in the request itself ("with
  the build-and-repair profile"), or later with the command. A skill does not ask
  for one unprompted.
- **When it changes** on a draft that has prose, nothing is rewritten.
  `draft-reviser` follows the new choices in the sections it is asked to change,
  and reorders a chapter only when asked to.
- **When the recorded profile gives no card**, because it was deleted or broken
  since, the skill says so in one line and goes on without it.
- The skills that plan or write a survey, thesis chapter, textbook chapter,
  tutorial or deep-research report run `profile author card` twice: when
  planning, where the order is decided, and when writing. `skeleton-writer`,
  `skeleton-expander`, `draft-reviser` and `corpus-reviser` do so too.
- One shared reference in `.claude/skills-common/` tells them how. Each skill
  gains a pointer and no copy.
- Where a choice needs an opinion, an event or standing, the skill asks, or
  leaves the marked gap it uses today.

## The careful editor

An agent reads a draft for the eight mistakes that need judgement: PF16, PF17,
PF20, PF21, PF23, PF25, PF28 and PF30 (owner, 2026-12-31: in this PR).

| Approach | Trades | |
| --- | --- | --- |
| **A. One more reader in the read-through**, with the reserved name `careful-editor` | filing, dismissing, the agenda, the approval policy and the cards beside a draft are there already; its findings stand among those of readers | **proposed** |
| **B. A command of its own**, `review mistakes` | a name that says what it does; copies about 1,900 lines and the webapp's cards | not chosen |
| **C. Part of the drafting skills** | no new step; the agent that wrote a text judges it | not chosen |

Its card is the catalogue's own text of the eight. Each finding quotes the draft,
names one of the eight and gives the words to use instead. It never changes the
draft, never blocks it, and is a model's judgement that the author may dismiss.
Whether a source supports a claim stays the work of `review support`.

## The webapp

**Profiles › Writing** has two pages. *Techniques* lists the catalogue, with a
filter by family and by genre. *Profiles* lists samples and the author's own,
with Copy to edit, an editor and a preview of the card for a chosen genre. The
editor offers a form and the TOML text; saving checks the profile and refuses to
overwrite a file changed on disk.

Python reads TOML and does not write it, so the form needs a small writer. It
writes the keys above in a fixed order and drops `#` comments. The form says so
before the first save of a file that has some. The TOML view keeps them.

Beside a draft, its profile is shown and changed where its language is.

## Later: comparing a draft with its profile

Left for an issue of its own. It would report each choice as found, with the
passage, or not found. The catalogue proposes a countable check for 27 of the 92
techniques; the other 65 need a person or a model.

## Constraints

- Python 3 standard code only: no new dependency.
- Every command has a policy row and a webapp route, or a recorded reason.
- 100% line and branch coverage. `core/profile/` imports no drafting or review
  code; the genre names it needs are passed in or shared below both.
- `COMMUNICATION-MODEL.md` still calls an author profile a person's preferences.
  #1726 mends that, and must land before or with this.
- Depends on #1762 for the Profiles category and the `profile` command group.
- Citekeys are never generated, guessed or rewritten, and no check becomes a
  gate.

## Order of work

1. The trial, and the owner's judgement of it.
2. The catalogue as TOML, the generated pages and their tests.
3. Profiles, their check, the card, the five samples and the commands.
4. The dossier line and the skills.
5. The webapp.

## Done when

- [x] The owner has compared the trial chapters and said to go on
- [x] The generated catalogue pages hold every entry and note of today's pages
- [ ] Each starter profile passes its check, and has a card for each genre it
  lists
- [ ] No card asks for what its genre forbids, tested over every sample and
  genre
- [ ] An unknown id, a clash with a genre and an unsuitable shape are each
  refused, by name
- [ ] A project made by `chitragupta init` from the wheel can list, copy and use
  a profile
- [ ] An upgrade leaves `content/profiles/` untouched
- [ ] A draft with no author profile is written as it is today
- [ ] Everything but the trial works from the command line and the webapp

## Left to the builder

Module names, the wording of messages and cards, policy tiers, the final
selection and core choices of each starter profile, and the look of the editor.
