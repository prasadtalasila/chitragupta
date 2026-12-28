# Writing standards drawn from technical books

Status: **reference.**

This page turns what the technical books do into 27 standards, BT1 to BT27. It
sets them beside the project's own rules, in both directions, and then sets the
books beside those rules. It is part of the [repertoire of writing
techniques](../README.md).

**Books.** F&P is Fox and Patterson; OS is OpenStax *Precalculus*; A&L is Alread
and Leslie; T is Tanenbaum and co-authors; K&R is Kurose and Ross, chapters 1 to
3 only; L&S is Lee and Seshia; Hav is Haverbeke. **Marks.** ✓ a clear habit in
several parts; ◐ once or twice, or only in part; ✗ not found, or the opposite;
blank, not recorded; n/a, no such unit. The last column counts ✓ in this group.
Numbers are chapters or sections of the book.

**These standards bind nobody.** The project's own standards are in
[WRITING-STANDARDS.md](../../../WRITING-STANDARDS.md), and they win wherever the
two disagree. The numbers with § and T are explained in [the rule
list](rule-numbers.md). Only the citation gate blocks a draft.

## Standards from these books

Each rests on at least two books of the group that show it clearly. Where it
rests on one book, or on the faults of several, the table says so. "Good" is a
judgement: no book was measured for what its readers learn.

| No. | Standard | How to check it | Books it comes from | Techniques |
| --- | --- | --- | --- | --- |
| BT1 | Give a concrete case before the rule or the term. | Find the first general sentence of each section: a case stands above it. | F&P, OS, A&L, T, K&R, Hav | [EG1](../catalogue/examples.md#eg1), [SA3](../catalogue/arcs.md#sa3) |
| BT2 | Show the attempt that a sensible reader would make, and the case that breaks it, before the design that works. | The failed attempt is on the page, and the repair touches only what failed. | F&P, OS, T, K&R, L&S, Hav | [WE1](../catalogue/ways-of-explaining.md#we1), [SA4](../catalogue/arcs.md#sa4) |
| BT3 | Name the price of every solution and the limit of every rule. | Each remedy has a cost beside it, and each rule a case where it fails. | F&P, OS, A&L, T, K&R, L&S, Hav | [WE2](../catalogue/ways-of-explaining.md#we2), [SA7](../catalogue/arcs.md#sa7), [WE12](../catalogue/ways-of-explaining.md#we12) |
| BT4 | Bring at least one example back, changed, in a later section. | List the returns; each has a new idea beside it. | F&P, OS, A&L, K&R, L&S, Hav | [TH1](../catalogue/threads.md#th1), [EG3](../catalogue/examples.md#eg3) |
| BT5 | Announce the route, and keep to it. | Compare the announced list with the headings. | F&P, OS, K&R | [CA3](../catalogue/arcs.md#ca3) |
| BT6 | Link the opening of each section to a result, a term or a problem of the last one. | Read only the first two sentences of each section, in order. | F&P, OS, T, K&R, L&S, Hav | [SA1](../catalogue/arcs.md#sa1) |
| BT7 | Close the chapter with a summary that adds nothing new. | Match each sentence of the summary to a passage, and each section to a sentence. | F&P, OS, T, K&R, L&S, Hav | [CA8](../catalogue/arcs.md#ca8) |
| BT8 | Say what is left out or simplified, where it happens. | Each simplification is named beside the text it affects. | F&P, OS, A&L, T, L&S, Hav | [NA1](../catalogue/narrator.md#na1) |
| BT9 | Pull apart two terms that readers mix, with a case in which only one applies. | The separating case is on the page. | F&P, OS, T, L&S, Hav | [WE4](../catalogue/ways-of-explaining.md#we4), [WE8](../catalogue/ways-of-explaining.md#we8) |
| BT10 | Turn each number that matters into a small sum or a consequence. | A reader can say what a tenfold change would do. | F&P, OS, A&L, T, K&R, L&S | [WE5](../catalogue/ways-of-explaining.md#we5) |
| BT11 | Ask the question a doubtful reader would ask, and answer it there with the reason. | Name the reader who holds it. The answer adds a case. | F&P, OS, A&L, K&R, Hav | [PF1](../catalogue/pitfalls-and-fallacies.md#pf1), [PF6](../catalogue/pitfalls-and-fallacies.md#pf6), [SA8](../catalogue/arcs.md#sa8) |
| BT12 | Give the reader something to do before the section ends. | Each section has one task that needs only the page and the desk. | F&P, OS, A&L, K&R, Hav | [EX2](../catalogue/exercises.md#ex2), [EX14](../catalogue/exercises.md#ex14), [SA9](../catalogue/arcs.md#sa9) |
| BT13 | Let some exercises change one thing in the chapter's own example, and name that example. | The exercise names a section or a figure, and the change fits in one sentence. | F&P, OS, T, K&R, L&S, Hav | [EX3](../catalogue/exercises.md#ex3), [EX4](../catalogue/exercises.md#ex4) |
| BT14 | Put the answer, with its reason, straight after a check question. | Read the answers alone: each teaches something, and none is one word. | F&P, OS, A&L | [EX11](../catalogue/exercises.md#ex11) |
| BT15 | Label a wrong version as wrong, say why, and make the least change that mends it. | The label can be seen without reading the text. | F&P, A&L | [PF5](../catalogue/pitfalls-and-fallacies.md#pf5), [EG2](../catalogue/examples.md#eg2) |
| BT16 | Explain an odd design by the event that made it so. | Without the story the design looks arbitrary. The story has a source. | F&P, A&L, T, Hav | [WE6](../catalogue/ways-of-explaining.md#we6) |
| BT17 | Put side matter in a box or a note, and never let the box correct the text. | The main text reads without the boxes. | F&P, K&R, L&S | [WE16](../catalogue/ways-of-explaining.md#we16) |
| BT18 | Leave one step open, say so, and collect it in a numbered exercise. | Every open step has an exercise, and the number is right. | K&R, Hav | [EX5](../catalogue/exercises.md#ex5), [EX6](../catalogue/exercises.md#ex6) |
| BT19 | Mark an opinion, and give its owner and its reason. | Each judgement has a name or "we", and a "because". | F&P, A&L, Hav | [NA3](../catalogue/narrator.md#na3) |
| BT20 | State the aims in verbs that can be tested, and give each one an example and a task. | A table of aims against examples and exercises has no empty cell. | OS, very strongly; F&P and Hav once each | [EX1](../catalogue/exercises.md#ex1), [EX16](../catalogue/exercises.md#ex16) |
| BT21 | Answer the opening scene, or cut it. | The answer says which question it answers. | OS, very strongly (30 of 73 sections answer it); its 25 dropped scenes and L&S's aircraft show the fault | [TH5](../catalogue/threads.md#th5) |
| BT22 | Give a clever reader's false belief a heading, grant why it tempts, and refute it. | A sensible person could hold it. The first lines say why. | F&P, very strongly (84 items in 12 chapters); OS and A&L in part | [PF2](../catalogue/pitfalls-and-fallacies.md#pf2), [PF4](../catalogue/pitfalls-and-fallacies.md#pf4) |
| BT23 | Keep quick recall in a short set of its own, under section headings. | No problem in the main set is answered by a printed sentence. | K&R, very strongly; OS in part | [EX10](../catalogue/exercises.md#ex10) |
| BT24 | Recompute every worked example and run every listing before release. | A program reproduces each printed result. | By their faults: OS, A&L and F&P | [PF14](../catalogue/pitfalls-and-fallacies.md#pf14), [PF15](../catalogue/pitfalls-and-fallacies.md#pf15) |
| BT25 | Follow every internal pointer after the last change. | A program or a person opens each target. | By their faults: F&P, A&L, T and K&R | [PF12](../catalogue/pitfalls-and-fallacies.md#pf12), [PF13](../catalogue/pitfalls-and-fallacies.md#pf13), [PF21](../catalogue/pitfalls-and-fallacies.md#pf21) |
| BT26 | Give every section that teaches something new at least one exercise, and start with the newest. | A table of sections against exercises has no empty row. | F&P and OS by example; T and K&R by their faults | [EX16](../catalogue/exercises.md#ex16), [PF24](../catalogue/pitfalls-and-fallacies.md#pf24) |
| BT27 | Keep one way of addressing the reader, or change it only with the job. | Count "you" and "we" by section, and explain each jump. | [RH6](../catalogue/rhythm.md#rh6) in F&P, OS, A&L, T and K&R; A&L and T also show the unexplained jump | [NA6](../catalogue/narrator.md#na6), [RH6](../catalogue/rhythm.md#rh6), [PF27](../catalogue/pitfalls-and-fallacies.md#pf27) |

**Left out on purpose.** Some strong moves come from one book and are not yet
standards: the paired warning
([PF4](../catalogue/pitfalls-and-fallacies.md#pf4)), the rule of thumb with its
exception ([WE15](../catalogue/ways-of-explaining.md#we15)) and the call for an
expert ([NA13](../catalogue/narrator.md#na13)). They stay in the catalogue.
Nothing here sets a sentence length, because no figure says what helps a reader.

## Beside the project's rules

"Wider" means that the standard asks for more than the rule, and "narrower" that
it asks for one part of it.

| No. | Beside the project's rules | Rules | Remark |
| --- | --- | --- | --- |
| BT1 | same | §4.8, T8 | |
| BT2 | wider | T13, T5 | T13 asks for the need. This asks for the attempt too |
| BT3 | wider | §7.1, §4.15 | §7.1 covers gaps in knowledge, not costs |
| BT4 | no existing rule | | The commonest thread, and no rule asks for it |
| BT5 | wider | §3 | Phrase it so that it does not clash with §4.25 |
| BT6 | wider | §6.3, T4 | §6.3 binds sentences |
| BT7 | wider | §4.13 | §4.13 allows a restatement and does not ask for one |
| BT8 | same | §7.1, §3 | |
| BT9 | wider | §2.2 | §2.2 keeps terms steady. This teaches the difference |
| BT10 | no existing rule | | Nearest §4.24, which only asks for the number |
| BT11 | same | §4.15 | |
| BT12 | wider | T6, T17 | Any small task will do, not only a multiple-choice block |
| BT13 | wider | T17, T18 | The naming rests on K&R alone; T and F&P do it in part |
| BT14 | wider | T6, T7 | Open questions count here. T6 wants several choices |
| BT15 | no existing rule | | Nearest T15 |
| BT16 | no existing rule | | T1 allows it. §4.17 asks for the source |
| BT17 | no existing rule | | Nearest §5 |
| BT18 | narrower | T17 | One way to fade support |
| BT19 | clashes in part | §6.4 supports; §4.26 clashes | Write "our view is ... because", and not "we think that" at the head of a sentence |
| BT20 | same | T3, T12, T18 | |
| BT21 | no existing rule | | |
| BT22 | wider | §4.15, T7 | T7 does this inside the Check yourself block only |
| BT23 | clashes in part | T18 | T18 bars recall. The Check yourself block (T6) may hold it |
| BT24 | no existing rule | | No tool here recomputes an example |
| BT25 | narrower | §6.1 | One part of the reread, made exact |
| BT26 | no existing rule | | The standards check that an exercise has an objective, and not the reverse |
| BT27 | no existing rule | | |

## From the project's rules to these books

This is the other direction: which rules find support here. The last column
counts the books that agree in full among those for which something is recorded,
from the table below. "Not recorded" is a gap in what is known, and not a
finding about the books.

| Rule | In short | Standards behind it | Agree in full, of the books recorded |
| --- | --- | --- | :---: |
| §2.2 | Define each term once, at first use; one name per thing | BT9 | 1 of 5 |
| §3 | Say what is covered, what is not, and what the reader must know | BT5, BT8 | 2 of 3 |
| §4.8 | Give a concrete case first, then generalise | BT1 | 6 of 7 |
| §4.9 | Cut empty hedging; state real doubt once, precisely | none | 1 of 1 |
| §4.13 | No closing line that only repeats its paragraph; a section or document may end by restating | BT7 | not recorded |
| §4.15 | Give no reply to an objection nobody raised. Answer one a reader holds, and the strongest above all | BT3, BT11, BT22 | 6 of 7 |
| §4.26 | Do not open a sentence with "I think that" | BT19 | 0 of 1 |
| §4.28 | At most one pair of dashes in a sentence | none | 1 of 1 |
| §4.32 | No exclamation mark in prose | none | 1 of 6 |
| §6.1 | Reread the draft as the reader, before showing it | BT25 | 0 of 5 |
| §6.3 | Each sentence links to the one before it | BT6 | not recorded |
| §6.4 | Show which words give the data and which give your inference | BT19 | not recorded |
| §7.1 | State a gap plainly; do not smooth it over | BT3, BT8 | 6 of 7 |
| §8.1 | Choose one dialect with the reader, record it, and keep to it | none | 1 of 2 |
| §10.10 | A sentence refers to every captioned figure | none | 1 of 2 |
| §12.9 | Number an equation only if it stands alone, ends a derivation or is used again; never type the number | none | 1 of 2 |
| T1 | Explain why: a digression into the reason is welcome in this genre | none | 2 of 2 |
| T3 | Give 3 to 5 objectives, each with a verb that an exercise can test; never "understand" or "appreciate" | BT20 | 0 of 7 |
| T4 | Teach first the fact that all else needs; each section uses only what came earlier | BT6 | 3 of 6 |
| T5 | Collect several examples, and keep the plainest and most instructive | BT2 | not recorded |
| T6 | Close a section that introduces a term with a Check yourself block: a short multiple-choice question with its answer straight after it | BT12, BT14 | 0 of 6 |
| T7 | Each wrong answer in that block is one the section has just rebutted | BT14, BT22 | 0 of 1 |
| T8 | Give a concrete case before the general rule (§4.8, held more strictly) | BT1 | 6 of 7 |
| T12 | Drop a section, example or exercise that serves no objective | BT20 | not recorded |
| T13 | Establish the need before the mechanism | BT2 | 5 of 7 |
| T15 | Give the reason for each step of a worked example | none | 2 of 3 |
| T17 | Fade the support: a full example, one with a step left out, then a problem | BT12, BT13, BT18 | 1 of 5 |
| T18 | Exercises serve a stated objective, not recall of the reading. Mix the difficulty, and cut any exercise that serves no objective | BT13, BT20, BT23 | 0 of 7 |
| T19 | Give solutions or hints, and say which | none | 2 of 6 |

- **Best supported:** the concrete case first (§4.8), what is not known (§7.1),
  the need before the mechanism (T13), and the answered objection (§4.15).
- **No book of this group agrees in full** on the words that hide a skipped step
  (§2.4), the exercise label (§2.5), stated objectives (T3), the Check yourself
  block (T6) or exercises that are more than recall (T18). Only K&R agrees on
  fading support (T17).
- **What the books do and no rule asks for:** an example that returns, a number
  made meaningful, history as the reason for a design, a labelled wrong version,
  an opening that is answered, and an exercise for every section.

## The books beside the project's rules

✓ here means that the book agrees, ◐ that it agrees in part or strains the rule,
and ✗ that it clashes or falls short.

| No. | Rule, in short | F&P | OS | A&L | T | K&R | L&S | Hav | ✓ |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| §2.2 | Define a term once, at first use; one name for each thing | ◐ | ◐ | ◐ | ◐ | | ✓ | | 1 |
| §2.4 | No "obviously", "simply", "easy" and the like | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | 0 |
| §2.5 | Label each exercise with number, objective and grade | ◐ | ✗ | n/a | ✗ | ✗ | ✗ | ◐ | 0 |
| §3 | State the scope, and what the reader must know | ✓ | | | | ◐ | ✓ | | 2 |
| §4.8, T8 | Give a concrete case before the general rule | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ✓ | 6 |
| §4.9 | State real doubt once, and precisely | ✓ | | | | | | | 1 |
| §4.15 | Answer the objection a reader really holds | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ✓ | 6 |
| §4.17 | Name the source behind an authority | ◐ | | ◐ | ◐ | ◐ | | | 0 |
| §4.21 | No "Interestingly," as an opener | ◐ | | ◐ | ◐ | ✗ | | | 0 |
| §4.25 | No generic opening | ◐ | | | | | ◐ | | 0 |
| §4.26 | No "I think that" as an opener | ◐ | | | | | | | 0 |
| §4.28 | At most one pair of dashes in a sentence | ✓ | | | | | | | 1 |
| §4.32 | No exclamation mark in prose | ✗ | ◐ | ✓ | ◐ | ✗ | ✗ | | 1 |
| §6.1 | Reread as the reader: no lost pointers or contradictions | ✗ | ◐ | ✗ | ✗ | ✗ | | | 0 |
| §7.1 | Say plainly what is not known or left out | ✓ | ✓ | ✓ | ✓ | ◐ | ✓ | ✓ | 6 |
| §8.1 | Keep one spelling dialect | ✓ | | ◐ | | | | | 1 |
| §10.9 | Let a caption describe, not argue | ◐ | | ◐ | | | | | 0 |
| §10.10 | Refer to every figure in the text | ◐ | | ✓ | | | | | 1 |
| §11.1 | Bring sources together in one unit | ◐ | | | | | ◐ | | 0 |
| §11.4 | Do not make sources the subjects of a paragraph | ◐ | | | | | | | 0 |
| §11.5 | Cite what needs a citation | ◐ | | ◐ | | | | | 0 |
| §12.9 | Number an equation only when it is needed again | ✗ | ✓ | | | | | | 1 |
| T1 | Explain why; explanation belongs here | ✓ | ✓ | | | | | | 2 |
| T2 | Before You Start: a short Background and the objectives only | ✗ | | | | | | | 0 |
| T3 | State 3 to 5 objectives a student can be tested on | ✗ | ◐ | ✗ | ✗ | ✗ | ✗ | ◐ | 0 |
| T4 | Order by what the student can learn next | ◐ | ◐ | ◐ | ✓ | ✓ | ✓ | | 3 |
| T6 | Close a section on new terms with a Check yourself block | ◐ | ◐ | ◐ | ✗ | ✗ | ✗ | | 0 |
| T7 | Each wrong answer is one the section has just rebutted | ◐ | | | | | | | 0 |
| T10 | Keep a figure in support of the text beside it | ◐ | | ◐ | | | | | 0 |
| T13 | Show the need before the mechanism | ✓ | ◐ | ✓ | ✓ | ✓ | ◐ | ✓ | 5 |
| T15 | Give the reason for each step of a worked example | ✓ | ◐ | ✓ | | | | | 2 |
| T17 | Fade the support from example to exercise | ✗ | ✗ | ✗ | ◐ | ✓ | | | 1 |
| T18 | Set exercises that serve the objectives, not recall | ◐ | ◐ | ✗ | ◐ | ◐ | ◐ | ◐ | 0 |
| T19 | Give solutions or hints, and say which | ✓ | ✗ | n/a | ✗ | ✗ | ✗ | ✓ | 2 |
| C1, C2, §16.1 | Cite only citekeys that the ledger holds | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0 |

**Nothing is recorded in this group on these rules:** §1.1 and §1.2, §2.1, §2.3,
§4.1 to §4.7, §4.10 to §4.14, §4.16, §4.18 to §4.20, §4.22 to §4.24, §4.27,
§4.29 to §4.31, §5, §6.2 to §6.4, §7.2 to §7.4, §8.2 and §8.3, §9.1 to §9.3,
§10.1 to §10.8, §11.2 and §11.3, §12.1 to §12.8, §12.10 and §12.11, §13.1 to
§13.6, §14.1 to §14.3, §15, §16.2, T5, T9, T11, T12, T14, T16, T20.

**How to read it.**

- **The word rules are strict.** One "of course" makes a finding, so every book
  has a ✗ in §2.4. Some uses are literal, such as an easy problem.
- **Two rows of one kind can differ.** A few exclamation marks count as a
  partial habit in the rhythm table ([RH5](../catalogue/rhythm.md#rh5)) and may
  still be a clash here.
- **The citation rules cannot apply** to a printed book. They bind every draft
  made with this project.
