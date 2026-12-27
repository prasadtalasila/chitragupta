# Pitfalls and fallacies in technical books

Status: **reference.**

This page keeps three things apart: how a book warns its reader, how its writers
went wrong, and what people wrongly believe about learning a style from books.
The techniques, checks and fallacies are defined in the
[catalogue](../catalogue/pitfalls-and-fallacies.md). It is part of the
[repertoire of writing techniques](../README.md).

**Books.** F&P is Fox and Patterson; OS is OpenStax *Precalculus*; A&L is Alread
and Leslie; T is Tanenbaum and co-authors; K&R is Kurose and Ross, chapters 1 to
3 only; L&S is Lee and Seshia; Hav is Haverbeke. **Marks.** ✓ a clear habit in
several parts; ◐ once or twice, or only in part; ✗ not found, or the opposite;
blank, not recorded; n/a, no such unit. The last column counts ✓ in this group.
Numbers are chapters or sections of the book.

## Part A: warning the reader

| ID | Technique | F&P | OS | A&L | T | K&R | L&S | Hav | ✓ |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| [PF1](../catalogue/pitfalls-and-fallacies.md#pf1) | Voice the reader's question or objection | ✓ | ✓ | ✓ | ◐ | ✓ | ◐ | ✓ | 5 |
| [PF2](../catalogue/pitfalls-and-fallacies.md#pf2) | A false belief as a heading, then refuted | ✓ | ◐ | ◐ | | | | | 1 |
| [PF3](../catalogue/pitfalls-and-fallacies.md#pf3) | Correct a common belief in passing | ✓ | ✓ | ◐ | ✓ | | | ✓ | 4 |
| [PF4](../catalogue/pitfalls-and-fallacies.md#pf4) | Pair a warning with its opposite | ✓ | | | | | | | 1 |
| [PF5](../catalogue/pitfalls-and-fallacies.md#pf5) | Show the wrong version, labelled | ✓ | ◐ | ✓ | ◐ | ◐ | | ◐ | 2 |
| [PF6](../catalogue/pitfalls-and-fallacies.md#pf6) | The yes-or-no question of a doubtful reader | ✓ | ✓ | ◐ | | | | | 2 |
| [PF7](../catalogue/pitfalls-and-fallacies.md#pf7) | End a warning on what to do | ✓ | | ✓ | | | | | 2 |

| ID | Technique | Where to see it |
| --- | --- | --- |
| [PF1](../catalogue/pitfalls-and-fallacies.md#pf1) | Voice the reader's question or objection | F&P 5.1, 8.2, 8.6, 11.6; OS 2.2, 9.5, 11.5; A&L 2.1, 4.1, 6.6; K&R, about ten in 2 and 3; Hav 7, 8, 19, 20 |
| [PF2](../catalogue/pitfalls-and-fallacies.md#pf2) | A false belief as a heading, then refuted | F&P 1.11, 3.8, 9.8, 10.8, 12.11 (84 items in 12 chapters); OS, boxed yes-or-no doubts; A&L, beginner's questions |
| [PF3](../catalogue/pitfalls-and-fallacies.md#pf3) | Correct a common belief in passing | OS 1.7, 3.8, 4.1, 6.3; T 3, 6; Hav introduction, 2, 8, 13; F&P in its fallacies; A&L 1.1, 4.1 |
| [PF4](../catalogue/pitfalls-and-fallacies.md#pf4) | Pair a warning with its opposite | F&P 7.10, 8.11, 11.10 |
| [PF5](../catalogue/pitfalls-and-fallacies.md#pf5) | Show the wrong version, labelled | F&P 6.2, 6.3, 9.3, 12.7; A&L 4.1, 5.5, 6.5; T, K&R and Hav show the wrong version on purpose, and name the flaw only afterwards |
| [PF6](../catalogue/pitfalls-and-fallacies.md#pf6) | The yes-or-no question of a doubtful reader | OS 2.2, 3.3, 4.5, 9.5, 11.5; F&P, 28 true-or-false checks, of which 20 are false |
| [PF7](../catalogue/pitfalls-and-fallacies.md#pf7) | End a warning on what to do | F&P in the 65 pitfalls; A&L 2.1, 4.7, 5.2 |

**How F&P builds a warning.** The heading states the belief or the mistake. The
text grants why it tempts. It tells what goes wrong. It ends on something to do.
The book has 84 such items, 19 fallacies and 65 pitfalls, and it keeps the two
apart: a fallacy sounds right and is not, and a pitfall catches people who know
about it.

- **Why it works as a test.** The chapter has just praised a method. A warning
  against overdoing it shows where the method stops.
- **What it lacks.** Only seven of the 19 fallacies bring a source or a
  measurement. The rest argue from experience, and seldom say so.

**How OS asks a doubt.** About 70 boxes ask whether something must always be so.
The answers split almost evenly between yes and no, so guessing does not help.
F&P's true-or-false checks do not manage this: 20 of 28 are false.

**How A&L uses questions.** Some of its 69 questions sound real, such as whether
one may hang clothes on a sprinkler (2.1). A question that nobody asked is worth
nothing, so collect them from readers.

**A label or a fair hearing?** F&P and A&L show a wrong version as wrong from
the start ([PF5](../catalogue/pitfalls-and-fallacies.md#pf5)). T, K&R and Hav
present it straight, and let the reader feel the flaw before it is named
([WE1](../catalogue/ways-of-explaining.md#we1)). The first is safer where
readers copy code. The second teaches more where they judge a design.

## Part B: how the writers went wrong

These are faults to avoid and not habits. A fault here means that a book
contradicts itself, points to the wrong place or fails a short test. Some may be
mended in later versions. The catalogue turns each into a proposed check.

| ID | Pitfall | What happened | How to detect it |
| --- | --- | --- | --- |
| [PF11](../catalogue/pitfalls-and-fallacies.md#pf11) | The opening scene is dropped | OS leaves 25 of 73 openings behind, some of them questions asked aloud (3.4). L&S presents an aircraft as the case that will drive the book (1) and never uses it again | For each opening, mark the sentence that answers it. No sentence, no opening |
| [PF12](../catalogue/pitfalls-and-fallacies.md#pf12) | The stale pointer | F&P has at least ten references to parts that have moved or gone. K&R sends the reader to chapter 7 five times for matters in 3.6 and 3.7. T points to a missing subsection (a problem in 4). A&L names a section that does not exist (6.4). OS prints one bare address (8.5) | Follow every internal reference after the last change, and let a program write the numbers |
| [PF13](../catalogue/pitfalls-and-fallacies.md#pf13) | The promise that nobody keeps | T says that every chapter will treat policy, and 3, 4 and 6 have no such section. K&R announces a problem on what caching saves (2.2), and there is none. F&P announces a remedy that 6.11 does not give | List every "we will see" and "later", and tick each against the page that keeps it |
| [PF14](../catalogue/pitfalls-and-fallacies.md#pf14) | The worked example with a wrong sum | A&L: five of twelve worked examples contain a slip (4.1, 4.2, 4.5, 4.7). OS: more than a hundred slips were noted in the book, some in worked examples, after two rounds of review | Recompute each example by program from its stated data, and compare every printed line |
| [PF15](../catalogue/pitfalls-and-fallacies.md#pf15) | The listing or test that nobody ran | F&P has a test that expects the wrong answer for a year its own table explains (8), an answer that fits another line of the listing (2), and a pointer to a line that moved after the rewriting (9) | Run every listing as printed, and check line numbers after each edit |
| [PF16](../catalogue/pitfalls-and-fallacies.md#pf16) | The caption that contradicts the text | A&L: captions in 4.3 and 4.4 reverse which edge of a bent beam is pulled, a drawing in 4.8 says the opposite of its text, and so does a figure in I.3. OS has a caption with the wrong sign (10) | Read the captions alone, then beside the text, and mark each claim that both make |
| [PF17](../catalogue/pitfalls-and-fallacies.md#pf17) | Two terms swapped | A&L exchanges two words about materials in a definition and repeats this in the glossary (4.2). OS exchanges two conditions for continuity (12.3) and defines velocity wrongly | Check each definition against a source outside the draft, not against the draft |
| [PF18](../catalogue/pitfalls-and-fallacies.md#pf18) | Two names left by a rename | F&P changes the names of two database roles in the text and not in the figure (12), and one replacement turns a pair of alternatives into the same word twice (10). OS calls one thing an input on one page and an output on the next (1.3) | After a rename, search figures, captions, exercises and glossary for the old name |
| [PF19](../catalogue/pitfalls-and-fallacies.md#pf19) | Two values for one fact | A&L gives two temperatures at which steel loses half its strength (2.1, 3.3) and two for one kiln (3.5). F&P has two limits for the size of a story (7, 9). OS measures one earthquake in two ways that disagree (4.3, 4.6) | List every number with its subject, and sort the list by subject |
| [PF20](../catalogue/pitfalls-and-fallacies.md#pf20) | The comparison without its limit | OS compares the limit of a function with a dustbin's capacity, which teaches the wrong idea (12.1), and states no limit for any comparison. K&R states one clear limit in three chapters (1.5). Most everyday comparisons in T have none | For each comparison, finish the sentence "but unlike ...". If it matters, print it |
| [PF21](../catalogue/pitfalls-and-fallacies.md#pf21) | The summary with new matter, or of the last edition | T: the summary of 5 leaves out a new section and lists a topic that was removed. K&R: the summary of 3 looks back on a study the chapter no longer has | Match each sentence of the summary to a passage, and each section to a sentence |
| [PF22](../catalogue/pitfalls-and-fallacies.md#pf22) | The question whose answer is "True" | F&P: four answers are the bare word (7.1.1, 7.3.1, 9.7.1, 10.7.2). Of its 28 true-or-false checks only 7 are true and 20 false, so a guesser learns to say "false" | Read the answers without the questions: each must teach something, and they must not lean one way |
| [PF23](../catalogue/pitfalls-and-fallacies.md#pf23) | The exercise that rests on missing matter | T: two problems need a scheme the text no longer explains (5:15, 5:48), one a term never used (6:17), one a size not given (6:28). K&R: two items ask about removed topics (3:R19, 3:P55). OS: three exercises need figures that are lost. F&P: one self-check is empty (11.9.1) | Solve every exercise from the current text alone, before release |
| [PF24](../catalogue/pitfalls-and-fallacies.md#pf24) | The new section without an exercise | T: none on software-defined networking (5.6), on the Internet's own routing (5.7) or on policy (5.8), while one topic has six. K&R: none on delay-based control (3.7.2) or the newest protocol (3.8), and 16 items on 3.4.1 alone | Make a table of sections against exercises, and look for empty and crowded rows |
| [PF25](../catalogue/pitfalls-and-fallacies.md#pf25) | The claim that its evidence does not carry | F&P reads the success of small projects as success of one method (1.3), though the survey sorted by cost. T passes verdicts with no source. A&L gives figures for deaths and costs with no source beside them. K&R has camps without names (1) | For each verdict, ask what else would explain the same facts, and who says so |
| [PF26](../catalogue/pitfalls-and-fallacies.md#pf26) | Saying it again | F&P can say one thing in text, summary, self-check and closing remarks. A&L reprints passages in 3.3 and 3.6. OS prints an example again as an exercise (5.1). T introduces one trouble twice (5.3, 6.6) | Search for repeated runs of eight words, and ask what each device adds |
| [PF27](../catalogue/pitfalls-and-fallacies.md#pf27) | The voice that changes without a reason | A&L turns to "you" in one group of 17 sections and never in another of 20. In T the new parts of 5 to 7 have longer sentences and no "let us", and the reader becomes the attacker in 8.1 to 8.3 only | Count pronouns and sentence length by section, and explain or mend each jump |
| [PF28](../catalogue/pitfalls-and-fallacies.md#pf28) | The joke at somebody's expense | T has jokes about nations, faiths, wives and secretaries, and they explain nothing | Ask who would not laugh. If that is a group of people, cut it |
| [PF29](../catalogue/pitfalls-and-fallacies.md#pf29) | The word used before its meaning is fixed | T uses terms in 1 with a promise to explain them later. F&P never explains one short form (2) or one icon (4.6, 6.3) | For each term, find its first use and its definition. They should be the same place |
| [PF30](../catalogue/pitfalls-and-fallacies.md#pf30) | The device used where nothing needs it | OS gives a list of steps for finding a term that is already given (11.1), and equal boxes for a great idea and a small trick | Remove the device: if one sentence does its work, keep the sentence |

**What they have in common.** Most sit in the seams: references, captions,
summaries, answers and exercises. The main argument was usually brought up to
date, and the parts around it were not. Read those parts again after every
revision.

## Part C: false beliefs about learning a style from books

| ID | What people believe | What these books show |
| --- | --- | --- |
| [PF31](../catalogue/pitfalls-and-fallacies.md#pf31) | The first chapter is typical of the book | Reassurance, unnamed camps, late history and dry exercises marked chapter 1 of K&R, and none carried over to 2 and 3. The introduction of A&L shows only one of its two voices. Chapter 1 of F&P has the shortest sentences, no project and hardly any code |
| [PF32](../catalogue/pitfalls-and-fallacies.md#pf32) | First chapters ask more questions | True of K&R (2.8%, then 2.1% and 1.7%). Not of T, where chapter 1 asks at the book's average; nor of OS (1.2% in 1, 3.7% in 12); nor of F&P (1.3% in 1, half the book's rate) |
| [PF33](../catalogue/pitfalls-and-fallacies.md#pf33) | Average sentence length tells books apart | T has a mean of 19.7 words and L&S 19.8, and one jokes while the other never does. F&P has the longest average of the group and one of the chattiest narrators |
| [PF34](../catalogue/pitfalls-and-fallacies.md#pf34) | One average describes a book | A&L has two registers, one with 3.0 uses of "you" per 1,000 words and one with none. In F&P "you" runs from 6.8 in the rival sections to 29.1 in the warnings |
| [PF35](../catalogue/pitfalls-and-fallacies.md#pf35) | The announced example is the real one | L&S announces an aircraft and then lives on a pedestrian crossing. A&L announces nothing, and one museum returns four times. OS drops a third of its opening scenes. In F&P and K&R the announced case is the real one, so count the returns |
| [PF36](../catalogue/pitfalls-and-fallacies.md#pf36) | A co-authored book cannot hold a confession | A&L tells in plain "we" how both authors passed their examinations. T ties two memories to one author by initials (2.3, 8.13) |
| [PF37](../catalogue/pitfalls-and-fallacies.md#pf37) | The subject or the genre sets the voice | T and K&R teach the same subject: one teases and judges, the other cheers and reassures. Six co-authored textbooks have six tempers |
| [PF38](../catalogue/pitfalls-and-fallacies.md#pf38) | Exercises are always the second voice | They are in T, L&S, Hav, and K&R 2 and 3. In F&P it is the warnings, in OS the boxed questions, and in A&L the beginner's questions |
| [PF39](../catalogue/pitfalls-and-fallacies.md#pf39) | A textbook must have summaries, exercises and epigraphs | A&L sets no exercise, and few of its conclusions summarise. F&P has moved its projects to the Web. Only F&P and Hav use epigraphs as a system. The genre allows these parts and does not demand them |
| [PF40](../catalogue/pitfalls-and-fallacies.md#pf40) | The author's name predicts the narrator | The first person, the staged thinkers and the frequent "But" of Lee's two popular books are missing from L&S |
| [PF41](../catalogue/pitfalls-and-fallacies.md#pf41) | A habit seen in one author belongs to that author | Frequent "we" looked like one author's mark until Hav (10.2) and OS (25.9) showed it too |
| [PF42](../catalogue/pitfalls-and-fallacies.md#pf42) | Reading the prose is enough | In Hav, prose alone suggests that invented characters hold the book together. Two of 21 chapters have such a story, and the thread is the code that returns. In A&L jokes, cases and contradictions are in captions and glossaries |
| [PF43](../catalogue/pitfalls-and-fallacies.md#pf43) | A shared voice is even in structure and uneven only in small habits | True of L&S and OS. In A&L structure and habits change together: how a section ends predicts whether it says "you" |
| [PF44](../catalogue/pitfalls-and-fallacies.md#pf44) | Few questions in the text means few questions | Five technical books move them into exercises or boxes. With its boxes counted in, OS rises from 2.1% to 3.2% |
| [PF45](../catalogue/pitfalls-and-fallacies.md#pf45) | A reviewed book is a safe model for its sums | OS names two rounds of review and separate accuracy checks, and more than a hundred slips were noted. A&L has slips in five of twelve worked examples. Copy the form, and recompute the content |
| [PF47](../catalogue/pitfalls-and-fallacies.md#pf47) | Pronouns measure warmth | OS says "we" more than any other book, and it means a class doing sums. L&S hardly says "you", and addresses the reader by job, as the designer |

**What follows for a profile of a way of writing.** Read whole works, with their
code, boxes, captions and exercises. Count each kind of text apart. Count the
returns of an example, and not its announcements. Name the profile after a way
of writing and not after a person. Recompute any example whose form you copy.
