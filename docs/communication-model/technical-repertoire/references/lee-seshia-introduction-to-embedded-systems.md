# Lee and Seshia, *Introduction to Embedded Systems* (second edition)

Status: **reference.**

This page describes how a co-authored engineering textbook tells its story. It
rests on a reading of the text of the whole book, apart from the bibliography
and the indexes. It describes the book in our own words and copies nothing from
it. It is one of the references behind the [repertoire of writing
techniques](../README.md).

## Source and basis

**Source.** Edward Ashford Lee and Sanjit Arunkumar Seshia, *Introduction to
Embedded Systems: A Cyber-Physical Systems Approach*, second edition (2017),
version 2.3,
<https://ptolemy.org/books/leeseshia/releases/LeeSeshia_DigitalV2_3.pdf>. This
is the authors' free version, produced in March 2025; MIT Press publishes the
printed edition. The book states its licence as Creative Commons
Attribution-NonCommercial-NoDerivatives 4.0 International.

**Basis.** The text of the whole book was read: the front matter, all 17
chapters with their examples, sidebars, code, summaries and exercises, and both
appendices with theirs. The bibliography and the two indexes were not read. Many
equations could not be read reliably, and the drawings were read through their
captions and the discussion of them, not as pictures.

Counts cover the running text and worked examples of chapters 1 to 17 (about
95,200 words). They leave out code, displayed equations, captions, headings,
lists, theorems, sidebars and exercises, and are approximate.

**Two authors.** The book does not say who wrote which part. Nothing below
assigns a passage to either of them.

## The narrator

A pair of engineering teachers who say "we" and almost never step forward. "I"
is never used for the narrator, and "my" occurs once, in an imagined engineer's
question (16). There is no personal story, no confession and no joke about
themselves. When one of the authors' own papers matters it is reported in the
third person, like anyone else's (1, 6).

They have opinions all the same. The preface argues that most books in the field
teach today's technologies when they should teach models, and the chapters keep
returning to that case. The manner is firm about engineering and modest about
coverage: again and again a topic is said to need a book of its own.

The reader is addressed mostly by job. "You" is rare. "The designer" and "the
programmer" carry the warnings, so the student is spoken to as somebody who will
one day be responsible for a brake, a pacemaker or an aircraft display.

**Narrator and authors are presented as the same people**, but as an office and
not as personalities.

## The book's arc

1. **A map, then three parts.** A dependency chart in the preface and four short
   part openings say what leads to what. Modelling (2 to 6), design (7 to 12)
   and analysis (13 to 17) are meant to be read side by side, although they are
   printed one after another.
2. **An argument runs under the syllabus.** The physical world does many things
   at once and in real time; ordinary programs do one thing after another and
   say nothing about time. The book wants that gap closed with models, and not
   only with more careful programming and testing.
3. **The remedy is printed before the disease.** Structured models of
   concurrency come in 6. Interrupts and threads then fail in instructive ways
   in 10 and 11, and both chapters send the reader back to 6.
4. **Part III returns to the examples of Part I.** Systems drawn early are later
   specified, compared and checked (13 to 15). In 5 an unsafe combination of
   lights is said to be unreachable; in 15 a similar claim is verified.
5. **The announced example is not the real one.** Chapter 1 presents a
   four-rotor aircraft as the case that will motivate everything, uses it as a
   tour of the contents, and never mentions it again. The example that does hold
   the book together is a pedestrian crossing.
6. **There is no farewell.** The last chapter ends with a summary and exercises,
   and the appendices close on exercises too.

## The chapter's arc

| Beat | What happens | Evidence |
| --- | --- | --- |
| 1. Opening | A link to earlier chapters | 3, 4, 12, 15 |
| | A principle, a requirement or a claim about the field | 6, 9, 13, 17 |
| | A difficulty or a contrast | 5, 8, 10 |
| | A plan or statement of topic | 2, 11, 14 |
| | A definition | 1, 7 |
| | A question | 16 |
| 2. Plan | What the chapter will do | All but 12, whose plan waits for its first section |
| 3. Limit | What it will not do, or how much is left out | 2, 6, 7, 15, 16, 17; in a closing box in 12 |
| 4. Climb | The simplest case, then richer ones, each repairing a lack in the last | Kinds of hybrid system in 4; sensor models in 7; pipeline remedies in 8; schedulers in 12; ways to compare models in 14 |
| 5. Numbered examples | Small cases set apart on a coloured ground | All but 9; 178 in the chapters |
| 6. Failure | A plausible design goes wrong | 5, 9, 10, 11, 12, 14, 17 |
| 7. Side door | A box with history, tools, terms or harder theory | 15 chapters (not 2 or 4); 37 boxes |
| 8. Summary | A section that restates the chapter | All 17 |
| 9. Exercises | Often with the chapter's own example, altered | All but 1; 101 problems in the chapters |

No chapter has an epigraph. One quotation near the start of 13 is the nearest
thing.

Links are made at the start of chapters more than at the end. Only 5 closes by
passing an open problem to the next chapter; it calls the puzzle of circular
connections a conundrum and 6 takes up the same word.

## What recurs across chapters

| Thread | Where it returns |
| --- | --- |
| The traffic light, soon joined by a pedestrian | Built in 3; given a clock in 4; joined to a walk signal in 5; an exercise in 6; specified in 13; compared in 14; verified and then simplified in 15 |
| The car-park counter | 3, an exercise in 5, 14 |
| The thermostat | 3, 4, and a passing comparison in 10 |
| The helicopter that must not spin | All seven examples of 2, once more in 6 |
| The two-second timer and its interrupt | 10, then exercises in 13 and 15 |
| The program that notifies its listeners | Most examples in 11; its message queue returns in an exercise in 13 |
| One ARM microcontroller, with its board in 10 | 9, 10, 16 |
| A flight-control routine for a small drone | 13, 16 |
| Raising a number to a power, modulo another | 16, then 17, where its timing gives away a secret |
| The quadrotor | 1 only |

**Words that recur.** "Model" and its forms occur about 700 times and in every
chapter. Whether a system is determinate is asked in most chapters. "Subtle"
works as a warning bell: of its 37 uses, 23 are in 5 and 6, where similar
diagrams can mean different things. "Timing" changes its value: speed is a merit
in general computing, but here a task can be too early as well as too late (the
preface, 8 and 11).

**Text that recurs.** Some passages are repeated nearly word for word: a list of
names for the Internet of Things (preface, 1, 7), a paragraph about dedicated
processors (1, 8), a quotation about specifications (1, 13), notes on television
standards (8, 11). It suits chapters that may be read out of order. That is our
explanation; the book gives none.

## How the book explains and argues

- **The model is not the thing.** The distinction is stated in 1, repeated in
  the summary of 2, and used as a diagnosis later: infinitely many bounces in
  finite time belong to the equations and not to the ball (4).
- **First the intuition, then the formal version.** An idea is put in ordinary
  words and then again in sets and functions (2, 3, 13, 14, 17). In 14 a game
  between two machines comes before the definition that it stands for.
- **One system, many descriptions.** The crossing is drawn as a diagram, listed
  as a tuple, given a clock, joined to its surroundings, turned into a formula
  and cut from 188 states to 4.
- **Repair by repair.** In 11 a data race is fixed with a lock, the lock leads
  to deadlock, the trick that avoids the deadlock can report a healthy engine
  while it burns, and message passing removes that fault but may exhaust memory.
  In 17 a glucose meter leaks its reading, then only its owner, then one bit.
  The reader learns to distrust the word "fixed".
- **Everything has a price.** More expressive models are harder to analyse (6);
  predictable timing costs programming effort (8); better use of the processor
  costs a more complex scheduler (12).
- **A word is taken apart.** A box in 5 follows "synchronous" through several
  trades that use it differently. Others trace cybernetics (1) and the decibel
  (7).
- **People arrive with a thing named after them.** Inventors get a sentence or a
  short box. They do not argue with each other.
- **One true failure, briefly.** The Mars Pathfinder resets illustrate priority
  inversion, with the source given (12). Attacks on pacemakers and cars are
  reported from papers (17).
- **Open fiction is small and labelled by its form.** Two correspondents and an
  eavesdropper, the customary cast of cryptography, act out 17. An exercise in
  7, credited to a named contributor, puts the student in a rebel spaceship.
- **Everyday comparisons are few**: a hair dryer beside a light bulb (7),
  railway signals (11).
- **What can wait is marked.** The dependency chart, one footnote (7) and the
  "probing further" boxes tell the reader what to put off.
- **Wit is rare and dry**: a guessed solution is called black magic (2), byte
  order is explained by the egg-eaters of Lilliput (9), and an electronic
  circuit comes from the study of squid nerves (10).

### The boxes and the exercises speak differently

- **Boxes** (about 11,700 words in the chapters) hold what would slow the main
  line: history, product lists, rival meanings and "probing further" theory.
  They are wordier and use nearly three times as many semicolons, many of them
  inside lists of citations.
- **Exercises** (about 12,000 words) turn to the student. "You" rises from 0.6
  to 9.5 per 1,000 words and about one sentence in nine is a question. They give
  some hints and no encouragement. They have no difficulty grade, and the
  solutions are for instructors only.

## Rhythm

| Feature | Running text and examples | Range by chapter | Sidebars |
| --- | --- | --- | --- |
| Sentence length, words | mean 19.8, median 18 | mean 18.0 to 22.1 | mean 20.3, median 19 |
| Sentences of 8 words or fewer | 8.9% | 5% to 13% | 8.6% |
| Questions, share of sentences | 0.9% | 0% to 3.7%, highest in 5 | 1.2% |
| Sentences opening with "But" or "However" | 1.8% | 0% to 3.7%, highest in 5 | 1.2% |
| "I" and "my", per 1,000 words | about 0 | one use, in 16 | 0 |
| "We" and "our", per 1,000 words | 7.2 | 1 to 15, highest in 2, lowest in 9 | 4.8 |
| "You" and "your", per 1,000 words | 0.6 | 0 to 2.7, highest in 17 | 0.3 |
| Semicolons, per 1,000 words | 0.9 | 0 to 2.2 | 2.6 |

Running text and examples hardly differ: 19.9 and 19.5 words a sentence. About
twenty sentences outside the exercises have an exclamation mark, and roughly
half of them mark the moment when a design or program fails.

**The three parts differ more than the two modes.**

| | Modelling, 2 to 6 | Design, 7 to 12 | Analysis, 13 to 17 |
| --- | --- | --- | --- |
| Mean / median sentence, words | 19.6 / 17 | 19.7 / 18 | 20.2 / 18 |
| "We" and "our", per 1,000 words | 10.2 | 4.2 | 8.8 |
| Sentences opening with "But" or "However" | 1.9% | 1.4% | 2.6% |
| "One can", "one must" and similar, uses (boxes and lists included) | 1 | 3 | 23 |

"We" is common where something is derived and rare where hardware is described,
so subject alone may explain that row. The impersonal "one" is harder to explain
by subject: 14 of the 23 uses are in 16, which also has most of the book's
spaced dashes and is the only chapter to open on a question. It looks like a
local habit. The book gives no way to say whose, or whether an editor or a later
edition is the cause. The blended voice of this book is even in structure and
uneven in small habits.

Chapter 1 taken alone (about 4,500 words, a small sample) has a mean of 18.8
words a sentence and a median of 17. Questions are 2.1% of its sentences, and
0.4% open with "But" or "However". It has 4.6 uses of "we" and "our" and 0.2 of
"you" and "your" per 1,000 words.

**Limits of these counts.**

- The sentence split was adjusted so that "et al." and similar abbreviations do
  not end a sentence. Unadjusted, it gives a mean of 19.2, a median of 18, 9.6%
  short sentences and 1.8% "But". A second split, the one used for Lee's two
  popular books, gives 19.4, 18, 9.1% and 1.8%.
- Symbols inside a sentence count as words, and where a displayed equation was
  removed, two sentences sometimes merged. Leaving out every sentence with
  visible mathematics gives a mean of 19.2 and a median of 17.
- The letter I occurs often as a symbol for current or inertia. Those uses were
  removed by hand.
- Splitting at semicolons and colons as well brings the mean down to 18.4.
- Text, examples and boxes were separated by their position on the page. A few
  paragraphs may be in the wrong group.

## Beside Lee's two popular books

The other two books are *[Plato and the Nerd](lee-plato-and-the-nerd.md)* (2017)
and *[The Coevolution](lee-coevolution.md)* (2020). This one has a second author
and is also a textbook, so the two differences arrive together.

- **Gone:** the first-person engineer, the jokes at their own expense, the
  personal episodes, the guests set against each other, and the turn on "But".
  No chapter here reaches the average "But" rate of either of those books.
- **Still here:** a preference for distinctions (model or thing, parallel or
  concurrent, problem or algorithm), a readiness to take a technical word apart,
  explanation in layers, admitted limits, and one thesis under the whole. Other
  authors have a thesis underneath too, and any careful textbook may have the
  rest, so this is likeness and not a signature.
- **Equal and uninformative:** the average sentence. It matches both of Lee's
  books almost exactly, while the narrators have little in common.
- **Probably genre:** summaries, exercises, numbered examples and boxes. They
  are common in textbooks and not required.
- **Perhaps co-authorship:** no "I", no anecdote, and one level tone. A textbook
  by one author could sound the same, so this remains a guess.
- **Perhaps the discipline:** formal definitions and dense citation.
- **Probably not date alone:** this second edition carries the same year as
  *Plato and the Nerd*. How much of its text is older was not checked.
- **What it cannot show:** how much of the voice is Seshia's, which author wrote
  what, or what editing did. The page describes the *book* and is weak evidence
  about either author.

The printed order hides one more thing. The book expects its parts to be read
side by side, so its arc is partly the instructor's to make.

## To write this way

1. Say what the field usually teaches, and what you will teach instead.
2. Choose one small system that can be redescribed many times. Build it early
   and test every new idea on it.
3. Climb: give the simplest version, name what it cannot do, and add only that.
4. Put the intuition in plain words before the formal statement.
5. Fix a fault, then show the fault that the fix creates. Stop when the cure is
   a better model.
6. State the price of every improvement.
7. Move history, tools and extra theory into boxes.
8. If you announce a motivating example, bring it back.

**Needs the author.** Less than a personal book does. The structure needs no
anecdotes, and plainly fictional roles can be drafted. What must be real: the
opinion about how the field is taught, the reported failures with their sources,
and the authority to tell a reader what a good engineer should prefer. A model
should ask for the first and the third, cite the second, and leave a marked gap
where any is missing.

**What can be borrowed.** Nearly all of the architecture. Only the quarrel in
the preface, and the ease with which the authors call accepted practice
mistaken, lean on their standing in the field.

## Fit with this project's writing standards

The section numbers are those of
[WRITING-STANDARDS.md](../../../WRITING-STANDARDS.md). The textbook rules are in
[their own page](../../../writing-standards/genres/textbook-chapter.md). The book
fits the textbook rules, though not completely.

| Habit | Standard |
| --- | --- |
| Terms marked and defined at first use | Agrees with §2 |
| Limits and omissions stated early | Agrees with §3 and §7 |
| Each section built on the last, simplest case first | Agrees with the [teaching order](../../../writing-standards/genres/textbook-chapter.md#-teaching-order) in the textbook rules |
| A small case shown failing before the remedy | Agrees with §4 and the textbook rules |
| Definition before the example, in many sections | Pulls against §4 and the textbook rules, which put the concrete instance first |
| No stated objectives, and no question straight after a new term | Falls short of the textbook rules: [Learning Objectives](../../../writing-standards/genres/textbook-chapter.md#-before-you-start) and [Check yourself blocks](../../../writing-standards/genres/textbook-chapter.md#-teaching-order) |
| Exercises with no grade or objective | Falls short of the exercise label in §2 |
| "Simply", "just", "easy", "of course", "clearly", "obviously" (183 uses in the chapters, exercises apart; some are literal) | Would be reported under §2, `DefectMarkers` or `Just` |
| "This chapter discusses" as an opening (14) | Would be reported under §4, `GenericOpening` |
| Exclamation marks at the point of failure | Would be reported under §4, `Exclamation` |
| Boxes that are mostly lists of products or citations | Strain §11, which wants sources brought together and not listed |

For a survey or thesis chapter, the parts worth taking are the stated limits,
the price attached to each method, and one example carried through every
comparison.
