# Marijn Haverbeke, *Eloquent JavaScript* (4th edition, 2024)

Status: **reference.**

This page describes how a programming textbook tells its story. It rests on a
reading of the whole book, with its code, exercises and hints. It describes the
book in our own words and copies nothing from it. It is one of the references
behind the [repertoire of writing techniques](../README.md).

## Source and basis

**Source.** Marijn Haverbeke, *Eloquent JavaScript*, 4th edition (2024),
<https://eloquentjavascript.net/>. Licence: CC BY-NC 3.0.

**Basis.** The whole book was read: the introduction and all 21 chapters, with
the code, exercises and hints. The rhythm counts cover the prose of chapters 1
to 21 (about 81,500 words) without code, exercises, lists or quotations. They
are approximate.

## The narrator

A working programmer at the next bench: candid, playful and unimpressed by
authority, including the authority of the tools. The narrator once disliked the
language and says so, admits to preferences, and calls bad design bad. The
criticism falls on languages, browsers and habits, almost never on the learner.
The reader is an apprentice who will struggle, is told that this is normal, and
is also told that the effort is theirs to make.

## The book's arc

1. Language, then browser, then server. Five project chapters spend what the
   theory chapters taught.
2. **One argument runs underneath:** programs outgrow the people who write them,
   and the defence is good vocabulary, small parts and values that do not
   change. Functions, objects, modules, the robot, the game and the drawing
   program all return to it.
3. **Code is the recurring cast.** Examples come back changed:

   | Example | Where it returns |
   | --- | --- |
   | Adding the numbers 1 to 10 | Introduction, then 4, 5 and 12 |
   | The delivery robot and its route search | 7, then 8, 10, 19 and 20 |
   | A set-like group class | 6, 7, 11 |
   | A settings-file parser | 9, 10, 20 |
   | A two-dimensional vector | 6, 16, 17 |
   | A helper that builds page elements | 14, 16, 19, 21 |

   With the code and exercises left out, this thread cannot be seen, and the two
   sustained stories look more typical than they are.
4. The book uses itself as an example: its own address, its pages, and its
   editable code.
5. There is no farewell chapter. The last thing in the book is an exercise.

## The chapter's arc

| Beat | What happens | Evidence |
| --- | --- | --- |
| 1. Epigraph | A quotation, often witty or philosophical | All 21 chapters and the introduction |
| 2. Reason | The difficulty that makes the topic necessary, or a verdict on the topic | 3, 5, 8, 9, 10, 11, 13, 15, 17 |
| 3. First attempt | Working or plausible code is shown, then its weakness | 3, 5, 7, 8, 9, 11, 14 |
| 4. Repair | The new idea arrives as the fix, in short steps of prose and code | 3, 5, 7, 8, 9, 11, 14 |
| 5. Reference | The remaining features are covered plainly, with little story | 1, 2, 4, 9, 14, 15, 17, 18 |
| 6. Recap | A summary section | 15 chapters |
| 7. Hand-over | Exercises give the unfinished problem to the reader | 19 chapters, 60 exercises, 56 with hints |

## How the book explains and argues

- **Two sustained stories, and only two.** A man who turns into a squirrel keeps
  a diary and needs data structures (4). A phone-stealing crow needs
  asynchronous code (11). Each story has an ending, and the crow returns in that
  chapter's exercises.
- **Many one-line fictions elsewhere.** A farmer who keeps adding animals (3), a
  file of enemies (9), a new job drawing charts (17), a pharaoh whose name is
  hard to spell (18), unicyclists without an organiser (21). Each supplies a
  reason for a program and is then dropped.
- **Other people** appear mostly in the epigraphs.
- **Much of the comedy is inside the code**: in strings, names and comments. The
  surrounding prose is usually plainer.
- **Failure teaches.** Wrong code is shown on purpose, the output is examined,
  and the cause is worked out before the correction.
- **Candour, then history.** A design is called silly or ugly, and the accident
  that produced it is explained. Living with it is presented as the adult
  response.
- **Odd images are kept and extended.** Variables are tentacles in chapter 2, so
  objects become octopuses in chapter 4.
- **Trade-offs stay open.** On naming, structure and efficiency the book gives a
  preference and the reason, and leaves the choice to the reader.
- **Hard parts are not optional.** The reader may skip memorising, but is told
  to read the code closely and do the exercises.
- **A second voice in the exercises.** There the narrator becomes a coach: more
  questions, a warning about effort, and hints that stop short of the answer.

## Rhythm

| Feature | Whole book | Range by chapter |
| --- | --- | --- |
| Sentence length | mean 18.1 words, median 17 | |
| Sentences of 8 words or fewer | | 7% to 22% |
| Questions, share of sentences | 0.6% in the body, about 2% in the exercises | |
| Sentences opening with "But" or "However" | 2.6% | |
| "I" and "my", per 1,000 words | 1.1 | 0 to 3.4 |
| "We" and "our", per 1,000 words | 10.2 | 3 to 23, high in the project chapters |
| "You" and "your", per 1,000 words | 10.8 | 2 to 20 |

An empty cell means that no figure was recorded.

"We" here often means building code together. In [Lee's popular
books](lee-coevolution.md), which use it about as often, it more often means
reasoning together, or people in general.

## To write this way

1. Choose the one idea the whole book defends, and let every topic serve it.
2. Pick a few examples early, and bring them back larger each time.
3. Show the plausible first attempt, let it fail, then repair it.
4. Say plainly what is badly designed, and explain how it came to be so.
5. Use a sustained story rarely, and finish it when you do.
6. Leave the best improvement for the reader to build.

**Needs the author.** The blunt opinions and the personal history must be real.
The fiction need not be, as long as the text plainly presents it as fiction and
no evidence rests on it.

## Fit with this project's writing standards

The section numbers are those of
[WRITING-STANDARDS.md](../../../WRITING-STANDARDS.md). The textbook rules are in
[their own page](../../../writing-standards/genres/textbook-chapter.md). The book
suits the textbook genre, not a survey or thesis. Its recurring examples, worked
failures and graded exercises are close to what a textbook chapter needs. Two
strains: a tutorial keeps to one path, while this book leaves choices open; and
words such as "simply", "just" and "of course" would be reported (§2).
