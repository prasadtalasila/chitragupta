# Brian W. Kernighan, *Understanding the Digital World* (2017)

Status: **reference.**

This page describes how a book on computing for the general reader tells its
story. It rests on a reading of the whole book, with its code and figures. It
describes the book in our own words and copies nothing from it. It is one of the
references behind the [repertoire of writing techniques](../README.md).

## Source and basis

**Source.** Brian W. Kernighan, *Understanding the Digital World: What You Need
to Know about Computers, the Internet, Privacy, and Security* (Princeton
University Press, 2017, ISBN 978-0-691-17654-3). Author's page:
<https://www.kernighan.com/udw.html>. All rights are reserved.

**Basis.** The whole book was read in order, from the preface to the glossary;
the index was skimmed. The program listings and most of the other figures were
looked at as images. This is a revised text: the preface speaks of an earlier
edition. Technical claims were not checked against other sources.

**Where the book comes from.** It grew out of a university course for students
outside engineering, physics and mathematics. The epigraphs, summaries and
advice may come from that purpose.

Counts cover the 13 chapters (about 89,400 words) and are approximate. They were
not repeated after the full reading.

## The narrator

A veteran teacher and programmer guiding non-specialists. The narrator has seen
the history from inside, says so briefly, and moves on. Authority comes from
long use: own machines, own classes, own mistakes, such as being unimpressed by
an early look at the Web (10). The humour is dry and often sits in parentheses.
The reader is a capable citizen who needs enough understanding to be sceptical,
to choose well and to stay safe.

## The book's arc

1. A layered climb in three parts: hardware, software, communications. Data and
   privacy are the last two subjects of the third. Each part uses what the
   previous one built, and each opens with a route that is broadly kept.
2. The mood darkens as it climbs, after a warning: surveillance is already in
   the preface and introduction. The early chapters explain how things work; the
   later ones explain what they do to the reader and what to do about it.
3. A few big ideas are named in the introduction and collected again in the last
   chapter. The introduction numbers three; the last chapter counts four.
4. One distinction, what a thing does against how it is built, returns in 1, 3,
   4, 5, 6, 9 and 13. It is hardly used in 10 to 12, where the thread is
   informed suspicion.
5. The hardware and software parts each end with a wrap-up. Chapter 13 does that
   job for the third part and the whole book.

## The chapter's arc

| Beat | What happens | Evidence |
| --- | --- | --- |
| 1. Epigraph | A short quotation from a pioneer, a public figure or a joke | All 13 chapters; also the introduction, Part I, the notes, glossary and index |
| 2. Orientation | A plan, a recap or a plain statement of the subject | Plan in 1, 2, 6, 8, 11; recap in 3, 5, 9, 13; analogy in 4; the author's course in 7; a confusion cleared up in 10; a worry in 12 |
| 3. Permission | The reader is told which details can be skipped | Preface, 2, 4, 5, 7 |
| 4. Explanation | Everyday comparison, plain definition, worked case, then real-world scale | Throughout |
| 5. Consequence | Law, money, privacy or safety | Mostly 5, 6, 8 to 12 |
| 6. Summary | A section with that title. It restates in 1, 3, 4, 5, 6, 9 and 11. In 2, 7, 8, 10 and 12 it mostly argues or adds new matter, such as wireless encryption (8) or the dispute over a locked phone (12) | Chapters 1 to 12; a caution closes 5, 6, 9, 10 and 11 |

## How the book explains and argues

- **Analogies are tools with a warning label.** A comparison is offered, its
  weak point is named, and a better one may replace it. Cooking recipes give way
  to tax forms (4), which are called imperfect too. The recipe returns in 5, now
  for a robot cook under attack. A postcard stands for a packet, until packets
  turn out to arrive twice (9.4).
- **One small example, many settings.** A program that adds up numbers appears
  on an invented machine and inside its memory (3), then in five languages (5),
  then as a lesson in loops (7). Finding the tallest person in a room turns into
  a way to sort (4) and a program for the largest number (7).
- **First attempts fail and are repaired.** A copying program cannot stop until
  a test is added (3.1). An average breaks on an empty list (4.1). A temperature
  function lacks its brackets (5.3). In 7.5 the program that finds the largest
  number fails when all are negative; the reader is asked for a fix, and one
  follows in 7.7.
- **Solutions have prices.** Public keys solve the sharing of secrets and are
  slow, so they only carry a faster key (12.1). Strong browser defences break
  sites (10.7), and Tor is slower and makes its user stand out (12.2).
- **Big numbers are made physical**: heartbeats, copies of a novel, hours of
  music.
- **The author runs the test too.** This includes looking up a friend in a paper
  directory (4.2), timing two sorts (4.3) and visiting a car maker's site with
  the defences down (11.2). When one sort is slower than theory predicts, the
  text says so and suggests a cause.
- **The reader's questions are voiced.** "So what?" gets an answer in the
  introduction. Why care about binary (2.4), or how the names came to be sorted
  (4.3)? Many legal questions are left open on purpose (11.5).
- **The reader is sent to try it**, with commands, experiments and small
  puzzles. There are no exercise sections, but some tasks in 3 and 7 change the
  book's own programs. Only a few are answered.
- **History comes as short human stories**: who built it, what went wrong, who
  received the credit. The people are mostly inventors, with some culprits and
  victims. History also explains designs: mail and login protocols trust
  everybody because their first users could be trusted (9.8).
- **Disputes are often given both sides**, as with software patents (5.4),
  scanned books (9.6) and real names (10.9), and a labelled personal opinion
  often follows. On net neutrality both sides are said to exist, but not set
  out.
- **Advice is direct.** Chapter 10 sorts it by how cautious the reader wants to
  be.
- **Figures carry some of the jokes.** A forged letter in 9.5 offers a
  knighthood. The map in 7.6 shows the White House, which pays off the preface's
  hope of teaching future presidents.

## Seams and faults

- **Wrong pointers.** Compression is promised for chapter 9 (2.2, 4.5) and
  treated in 8; software layers are credited to 5 and are in 6; one mention of
  Figure 12.3 means 12.4. Revision may be the cause, but the book does not say.
- **A count that shifts.** Fewer than a hundred programming languages are in
  wide use in 5.2, and perhaps a few hundred in frequent use in 5.7.
- **A slip in a correction.** In the copy read, the repaired line in 5.3 has
  lost its minus sign.

## Rhythm

| Feature | Whole book | Range by chapter |
| --- | --- | --- |
| Sentence length | mean 22.4 words, median 21 | |
| Sentences of 8 words or fewer | 9.7% | 6% to 15% |
| Questions, share of sentences | 3.7% | 0.3% to 8.0%, highest in chapter 11 |
| Sentences opening with "But" or "However" | 0.9% | |
| "I" and "my", per 1,000 words | 4.5 | 2 to 10, highest in chapter 11 |
| "We" and "our", per 1,000 words | 4.4 | |
| "You" and "your", per 1,000 words | 8.5 | 4 to 17, highest in chapter 10 |

An empty cell means that no range was recorded. The counts include some captions
and notes, so small differences from other books mean little.

**Beside Lee's two popular books.** Like [*Plato and the
Nerd*](lee-plato-and-the-nerd.md) and [*The Coevolution*](lee-coevolution.md),
this book has a first-person engineer with dry, self-directed humour, everyday
comparisons, permission to skip hard passages, admitted limits and labelled
opinions. Unlike them, it stages no debate between thinkers, argues for no
philosophical claim, and opens a sentence with "But" or "However" about a fifth
as often.

## To write this way

1. Name the few ideas the reader must keep, and return to them at the end.
2. Say what the chapter will do and what can be skipped.
3. Explain by comparison, and say where the comparison fails.
4. Carry one small example through several settings.
5. Break a working example, and let the reader look for the repair first.
6. Run your own test, and report the result that does not fit.
7. State what each remedy costs.
8. Give both sides of a dispute, then label your own view.
9. Close with a summary and something the reader can do.
10. Check every pointer again after a revision.

**Needs the author.** The classroom stories, old machines, personal habits and
measured results must be real. A model should ask for them and never invent
them.

## Fit with this project's writing standards

The section numbers are those of
[WRITING-STANDARDS.md](../../../WRITING-STANDARDS.md). The fit is mostly good:
scope comes early, terms are usually defined at first use and summaries close
the chapters. New matter in a summary does not fit. Clashes remain with
exclamation marks (§4, `Exclamation`) and "of course" (§2, `DefectMarkers`).
