# Kurose and Ross, *Computer Networking* (ninth edition, chapters 1 to 3)

Status: **reference.**

This page describes how three chapters of a networking textbook tell their
story. It is not an account of the whole book: chapters 1 to 3 of 8 were read,
and the rest was only searched. It describes the book in our own words and
copies nothing from it. It is one of the references behind the [repertoire of
writing techniques](../README.md).

## Source and basis

**Source.** James F. Kurose and Keith W. Ross, *Computer Networking: A Top-Down
Approach*, ninth edition (Pearson, copyright 2026). The copyright page reserves
all rights.

**Basis.** Three kinds of evidence are kept apart. Claims below rest on chapters
1 to 3 unless they say otherwise.

- **Read in full:** the preface, the contents list and the other front matter;
  chapters 1, 2 and 3, with every box, summary, review question, problem,
  assignment, lab introduction and interview (pages 1 to 262).
- **Searched by script only:** chapters 4 to 8 (pages 263 to 634). Evidence from
  them is marked as such.
- **Not seen:** the interactive animations, the full texts of the assignments
  and labs, and the solutions, which are all outside the book.

By words this is about 42% of the book: 118,000 of the 278,000 words on the
pages from the start of the preface to the end of chapter 8, with headings,
captions, code and exercises included. The bibliography and the index are left
out.

Counts cover the running text of chapters 1 to 3 (about 78,300 words). They
leave out displayed formulas and definitions, code, bulleted and numbered lists,
captions, headings, boxes, exercises, labs and interviews, and are approximate.

**Two authors.** The title page names both. The preface is signed by neither and
does not say who wrote which part. Nothing below assigns a passage to either of
them. Small habits are uneven, though subject and task explain much of that.
Nothing seen points to two hands, but no test was made for it.

## The narrator

Two teachers in good spirits, showing a newcomer round. They say "we" and
"let's" and promise that the subject can be fun. The preface says that this is
policy: humour, comparisons and real examples are there to make the material
more enjoyable. There is no "I" for the narrator in the three chapters.

**The reassurance is mostly a first-chapter effect.** Chapter 1 notices twice
that the reader may feel overwhelmed (1.1, 1.8). Afterwards comfort is brief and
local: no need to fear an unfamiliar programming language, or to worry about one
parameter (both 2.6). Instead the narrators own up to dull stretches. They
report that students find the layout of packets dry (3.5), and concede that
opening and closing a connection may not sound thrilling (3.5).

The reader is "you", in three roles. In 1.1 it is someone with a phone and a
seat in a dull lecture. In chapter 2 it is a developer with an idea for an
application, who must choose services, write the code and register a name for a
new company. In chapter 3 the reader nearly disappears from the sentences ("you"
falls to 1.3 per 1,000 words), except in a few small scenes and when asked to
stop and check an argument.

**Narrator and authors are presented as the same people**, with a shared and
cheerful personality. They can joke about themselves in the third person: one
passage lets the reader complain that the authors have contradicted themselves
(2.2), and another hopes that a rich former student will remember them (2.6).
They tell no story about themselves in the chapters. The preface has one small
shared memory, of meeting as students on a networking course in 1979. The long
personal stories belong to guests, who are interviewed at the ends of the
chapters.

## The book's arc

**It can be judged only in part.** The plan is given in 1.5, 1.8 and the
preface: a self-contained first chapter, then a core of five chapters that
follow the layers of the Internet from the application downwards, then wireless
networks and security, which may be taught in either order.

- **Chapters 1 to 3 keep to it.** Chapter 1 divides a network into its edge and
  its core. Chapter 2 calls itself the first step of a journey down. The end of
  chapter 3 declares the edge finished and turns to the core.
- **Definitions are taken up again.** The summary of chapter 2 returns to the
  definition of a protocol from 1.1 and says how much has been added to it.
- **Beyond that, only the contents list and searches speak.** They show the
  announced order of layers, a section (6.7) that follows one request for a page
  through everything taught before, and an interview after every chapter.
  Whether the tone lasts is not known.

## The chapter's arc

| Beat | What happens | 1 | 2 | 3 |
| --- | --- | --- | --- | --- |
| 1. Place | Why this subject matters, or where the layer sits | Size of the Internet | Applications are the reason networks exist | Between two neighbours |
| 2. Plan | What comes, in order | By section | In prose, with fun assignments promised | In prose, with the method announced |
| 3. Principles | Needs and services, before any product | 1.1, 1.3 | 2.1 | 3.1, 3.2, 3.4, 3.6 |
| 4. Real systems | Named protocols and services | Within sections | 2.2 to 2.5 | 3.3, 3.5, 3.7 |
| 5. Newest work | The latest change comes late | End of 1.7 | End of 2.2 and of 2.6 | 3.7.2, 3.8 |
| 6. Summary | Looks back, then names the next step down | 1.8 | 2.7 | 3.9 |
| 7. Reader's turn | Review questions, problems, assignments, labs | Yes | Yes | Yes |
| 8. A witness | Someone who built what was taught | Leonard Kleinrock | Paul Mockapetris | Van Jacobson |

Chapter 3 states its method outright: principle and practice take turns. A
general account of reliable delivery (3.4) comes before the protocol that uses
it (3.5), and the same is done for congestion (3.6, 3.7). Chapter 2 ends its
exposition with a program explained line by line (2.6).

**Only chapter 1 has these.** The vast size and the doubt whether anyone could
understand it; one question answered twice; a whole section on attackers; a
history offered as a treat after the technology; a road map of the book. In
chapters 2 and 3 attacks are moved into boxes, and history shrinks to a
paragraph or a box. Whoever learnt "the chapter's arc" from chapter 1 alone
would copy an introduction. What lasts is mostly structural: the kept plan, the
comparisons and the unfinished steps.

## The section's arc

| Beat | What happens | Evidence |
| --- | --- | --- |
| 1. Link | The last step is recalled in a sentence or two | 1.2 to 1.5, 1.7, 1.8; 2.6; 3.5 to 3.8 |
| 2. Question | The reader's likely question is asked for them | 1.1, 1.5, 1.6; 2.1, 2.2, 2.6; 3.2 to 3.5, 3.7 |
| 3. Human comparison | A trip, a letter or a phone call stands in for the mechanism | 1.1, 1.3 to 1.5; 2.1, 2.3, 2.4; 3.1, 3.4, 3.6 |
| 4. Simple version and its flaw | A design is tried, fails for a stated reason, and is repaired | 1.3; 2.2, 2.4, 2.5; 3.4, 3.6, 3.7 |
| 5. Mechanism with a picture | A drawing is walked through | 1.1 to 1.6; 2.1 to 2.6; 3.1 to 3.8 |
| 6. Small numbers | One easy case is worked | 1.3, 1.4; 2.2; 3.3 to 3.5, 3.7 |
| 7. General form | A formula or a rule gathers the cases | 1.3, 1.4; 3.5, 3.7 |
| 8. Unfinished step | The next case is left to the reader | 1.3, 1.4; 3.4, 3.5, 3.7 |
| 9. Promise | A later chapter is named as the place for the rest | All three, least in 3 |

**The unfinished steps are real, and are usually announced.** A generalisation
left open in 1.3 returns as problem P2, and two steps from 1.4 as P13 and P17.
In 3.4 the text draws a protocol's sender and leaves its receiver to the
problems (P8). The derivation of an averaging formula (3.5) and of a loss
formula (3.7) are left in the same way (P32, P47). On the page itself the reader
is asked several times to stop and find a fault or convince themselves (3.4,
3.7).

Endings are more regular in chapter 3, where 3.2, 3.3, 3.5 and 3.7 each say that
the discussion is complete. Elsewhere a section may end on a summary, a joke or
nothing at all.

## What recurs across chapters

| Thread | Where it returns |
| --- | --- |
| The post | A letter from Alice to Bob (1.1); addresses (1.3, 2.1, 2.4); an office memo in a second envelope (1.5); a letter's heading (2.3); a return address (2.6, 3.2); two houses of cousins who write to each other (3.1, 3.2); review question R2 of 3 |
| The house and its door | New in 2.1, for a program and its connection to the network; 2.2, 2.6, 3.2, 3.5 |
| Alice and Bob | 1.1, 1.5; correspondents by email in 2.3; 2.4; the exercises of 1 and 2. By script: the main cast of 8 |
| Someone dictating over the phone | 3.4, twice: first to invent a protocol, then to show its cost |
| Road travel | 1.1, 1.3, 1.4, 1.8 and two exercises of 1. Not in 2 or 3, apart from a stray word. By script: a roundabout in 4.2 |
| The airline | All of the layering argument in 1.5, and P30. Later only a choice between train and plane (2.1) |
| The definition of a protocol, and the opening greeting | 1.1, 1.3; 2.3, where mail programs introduce themselves; 2.7; 3.5 |
| The drawing of the whole network | Figures in 1.1 to 1.3, then 2.1 and 3.1, with a different part marked each time |
| Losing data and sending it again | 1.4, 2.1, 3.3, 3.4, 3.5, 3.8 |
| One lost or slow item that blocks the rest | 2.2 through three versions of one protocol, then 3.8 |
| Google, Netflix and Amazon | 1.2, 1.3, 1.7, 2.1, 2.2, 2.4, 2.5 |

**The promise about letters is kept.** Section 1.1 announces that comparison as
one the book will use often, and it returns in more sections than any other.
Roads, which looked equally important in chapter 1, vanish for two chapters.

**Words that recur.** "Recall" occurs 5, 12 and 20 times in the three chapters,
as there is more to look back on. "Jargon" and "buzzword" fade: 5, 2 and 0.

**Seams.** Chapter 1 has three pointers that lead nowhere, one of them in its
question R13. Chapters 2 and 3 have many more, mostly wrong numbers:

- Five pointers in 3.6 and 3.7 send the reader to chapter 7 for matters treated
  in 3.6 and 3.7 themselves.
- The example programs of 2.6 are placed in 2.7 (3.2), the box on securing
  connections in 2.3 instead of 2.1 (2.2), and QUIC in 3.7 instead of 3.8 (2.2).
- 2.2 promises an account of shared Web caches in 2.2.5, which now covers only
  the browser's own cache.
- The summary of 3 looks back on a study of how slow start delays a download.
  The chapter has none, although problem P58 still asks about it.

The preface explains how this can happen: each edition retires material to a
website to make room. That the wrong pointers come from there is our inference.

## How the book explains and argues

- **Correct a simple version, step by step.** This is the main method of
  chapter 3. A protocol for reliable delivery goes through five numbered
  versions as the channel gets worse; one is called fatally flawed after it has
  been drawn. The result is then found too slow and rebuilt twice (3.4).
  Congestion gets three scenarios (3.6). A single central directory (2.4) and a
  single store of videos (2.5) are each proposed in order to be rejected, with
  the reasons listed.
- **Comparison first, and at length.** A comparison is a scene with steps, not a
  passing likeness. The driver who asks the way (1.3) has five conversations,
  and the cousins (3.1) get substitutes who lose letters, so that a second and
  weaker service can be explained.
- **The likeness is mapped part by part, and made to do sums.** Car for bit and
  caravan for packet (1.4); a printed list of what each member of the household
  stands for (3.1); water through shared hoses, divided by the number of users
  (3.6). The habit holds in all three chapters.
- **Limits of a comparison are rarely stated.** Chapter 1 has one clear
  exception, in 1.5. None was found in 2 or 3.
- **Small comparisons are used once.** A child who keeps asking for treats
  (3.7), a climber and a partner on the rope (3.5).
- **From one to many.** One packet, then three, then a path of any length (1.3);
  one large object on a connection, then eight small ones interleaved with it
  (2.2).
- **The reader's objection is voiced**, about ten times in 2 and 3, with a "you
  may be wondering": why use the unreliable service at all, or how many
  transport protocols there really are.
- **Disputes between camps without names belong to chapter 1.** There supporters
  and critics argue about switching and layering. In 2 and 3 rival designs are
  tied to a company or a cited paper, and compared without a quarrel.
- **Nothing may be skipped.** Details are postponed or left to a cited source,
  but no hard section is made optional for the student.
- **People arrive in boxes and interviews.** Outside citations, hardly anybody
  real is named in the running text of 2 and 3. The founders of the Internet's
  main protocols get a box in 3.5.
- **The joke comes at the end of a hard stretch**, often in brackets.
- **Debts are declared.** Later chapters are named 23 times in 1, 12 in 2 and 9
  in 3, usually where the explanation stops.

### Four other voices

- **The boxes** are plain reporting: companies, attacks, founders. One, on a
  directory under attack (2.4), opens with a joke.
- **The exercises turn to "you" after chapter 1.** There they do not: 3.4 uses
  per 1,000 words, against 4.1 in the text. In 2 and 3 the review questions and
  problems have 9.2, against 2.5 in the text. The rate is highest in 2 (18.2),
  where many tasks are about the reader's own mail, department or computer, and
  5.9 in 3. Sentences are shorter than in the text (median 14 words against 20),
  and almost a third are questions. Jokes and encouragement stay outside: there
  is one exclamation mark in 8,900 words. So the exercises are a second voice,
  though a dry one. Only the assignments promise fun.
- **The assignments and labs** (about 1,400 words in 2 and 3) speak to "you"
  more than any other part, at 41 per 1,000 words.
- **The interviews** bring what the text leaves out: a career, a mistake, a
  mentor, a forecast. All three guests helped to build what their chapter
  teaches, and answer in the first person.

## The exercises of chapters 2 and 3

This covers 43 review questions and 83 problems (24 and 25 in 2, 19 and 58 in
3). Five programming assignments and four labs are described only in outline in
the book. The passage behind each item was looked up. 2:P9 means chapter 2,
problem 9; R marks a review question. Sorting the items by kind, and calling a
practice good, is our judgement. No effect on learning is claimed.

| Main link to the text | Review questions, 43 | Problems, 83 |
| --- | --- | --- |
| Find an answer in print, or nearly | 26 | 4 (5%) |
| Run a method or sum on new data | 5 | 19 (23%) |
| Change one thing and follow it | 2 | 22 (27%) |
| Use an idea in a new setting | 5 | 17 (20%) |
| Question a choice or a claim | 2 | 12 (14%) |
| Finish or build | 1 | 6 (7%) |
| Weak or lost | 2 | 3 (4%) |
| *Names a section or a figure* | 5 | 23 (28%) |

**How the ties are made.** In three ways.

1. **Headings.** Every review question stands under the number of its section or
   sections: 24 under a single one, 19 under a heading that spans three.
2. **References.** 11 problems name a section and 12 a figure. Another 8 use
   words such as "in our description" or name a program from the text. 52 are
   silent, but most follow the order of the sections.
3. **Pointers forward.** The text sends the reader to the exercises in 16
   places, and usually says what will be found there. 14 are honoured. Hardly
   any is named by number (P8 in 1, an assignment in 2).

**Division of work.** Review questions ask for recall or a short explanation (30
of 43). Problems calculate (17), explain (17), trace (10), design (9), prove (8)
or hunt a defect (7). Assignments build, and labs observe. The chapters read are
enough for 110 of the 126 items, and in part for 10 more.

**Order.** Difficulty rises inside a group and not over the whole set. The
reliable protocol is traced (3:P9), changed (P10 to P12), broken (P13) and then
redesigned for new channels (P17 to P21), after which plain sums begin again.

**Practices worth borrowing.**

| Do this | Check it by | Evidence |
| --- | --- | --- |
| Leave a step open, say so, and collect it | Every promise in the text has a problem, and names its number | 3:P8, P32, P33, P36, P47 |
| Keep recall in its own short set, under section headings | No later problem is answered by a printed sentence | 26 of 43 against 4 of 83 |
| Solve a case, then alter one number or assumption, and again | The second answer needs new thinking | 2:P12 and 13; 3:P45 and 46, P48 to 50 |
| Damage one part of a working design and ask what breaks | The answer is a sequence of events that fails | 3:P6, P11, P12 |
| Drop an assumption that the text made openly | The text states the assumption | 3:P13, P52, P56 |
| Hand a comparison back as a design task | The scene carries all the rules needed | 3:R2, on the letters of 3.1 |

**Faults.** Two items rest on topics that are gone (3:R19, 3:P55), and the
second also omits figures it needs and gives one rate as two different numbers.
Two pointers are wrong (3:P42 names 3.5.4 for 3.5.3; the directory lab names 2.5
for 2.4). One promise is broken and one half kept: no problem treats what
caching saves, announced in 2.2; and of the two questions about opening a
connection announced in 3.5, none asks why three messages are needed and not
two, while the initial numbers come up only in problems on forged connections
(3:P29, P57). The fourth assignment builds a Web proxy, which the text no longer
explains. Three items are outside research only (2:R15, P2, P25), and two need
mail headers nobody explains (2:R17, P16). The preface says that some problems
need more mathematics, but none is marked. Coverage is uneven: 3.4.1 alone has
16 of the 77 items in 3, while delay-based control (3.7.2), signals from the
network (3.7.3) and QUIC (3.8) have none.

**Beside [Tanenbaum and
co-authors](tanenbaum-feamster-wetherall-computer-networks.md).** Chapters 5 and
6 of that book were examined in the same way. Both books follow the order of the
sections, put programs last, give no grade, and leave the newest material almost
untested. Both have problems that outlived their text. This book ties more
tightly: headings, pointers forward, more named places. It also bends more and
asks for less from print, because the review questions take the recall. The
other book has more life in its problems: its jokes and characters come back
there, and here only a letter, a remote login and two names do.

## Rhythm

| Feature | Ch. 1 | Ch. 2 | Ch. 3 | Ch. 1 to 3 |
| --- | --- | --- | --- | --- |
| Words counted | 24,400 | 25,200 | 28,700 | 78,300 |
| Sentence length, mean / median | 22.0 / 20 | 21.0 / 20 | 22.7 / 21 | 21.9 / 20 |
| Sentences of 8 words or fewer | 4.5% | 4.8% | 5.1% | 4.8% |
| Questions, share of sentences | 2.8% (31) | 2.1% (25) | 1.7% (22) | 2.2% (78) |
| Sentences opening with "But" or "However" | 2.4% | 2.9% | 2.5% | 2.6% |
| "I" and "my" for the narrator | 0 | 0 | 0 | 0 |
| "We" and "our", per 1,000 words | 9.2 | 8.1 | 9.4 | 8.9 |
| "You" and "your", per 1,000 words | 4.1 | 4.0 | 1.3 | 3.0 |
| Semicolons, per 1,000 words | 3.2 | 3.0 | 2.4 | 2.9 |
| Exclamation marks | 25 | 18 | 31 | 74 |

**What lasts and what does not.** "We", the exclamation marks and the length of
the sentences hold steady. Questions become rarer with each chapter.

**The averages hide the shape.** "You" is commonest where the reader has a job
to do or a scene to enter: 15.5 in 1.1 and 8.1 in 2.4. It is absent from 1.2,
2.5, 3.1, 3.6 and the summaries of 2 and 3. "We" is highest in openings and
summaries, where the authors describe their route (29 to 52 per 1,000 words).

**Limits of these counts.**

- In the sentence split, a capital letter before a full stop may end a sentence,
  because many end on a router's or a host's letter. Unadjusted, the split gives
  a mean of 20.7 in 2 and 22.4 in 3.
- Lists, captions, code and boxes were marked by hand from the page layout.
  Chapters 2 and 3 put much of their explanation into lists, which are not
  counted.
- One exclamation mark in a company name is left out of the count for chapter 2.
- Symbols inside sentences count as words. The letter I in quoted speech is not
  the narrator's.

## Beside another co-authored textbook

[Lee and Seshia](lee-seshia-introduction-to-embedded-systems.md) also say "we",
never use "I" for themselves and tell no personal story in the chapters. They
address "the designer" and stay level, where these authors joke, comfort and
speak to "you" (3.0 uses per 1,000 words, against 0.6). The gap narrows in
chapter 3 here, but does not close. So neither the genre nor a second author
fixes the tone. The pair cannot show which traits come from which author.

## To write this way

1. Open by saying why the subject matters or where it sits. Keep the grand doubt
   for the first chapter of a book.
2. Give the route, then follow it.
3. Set out the principle in general terms before the product that uses it.
4. Pick one family of everyday scenes and return to it. Say what stands for
   what, then make the scene do a calculation or lose a letter.
5. Build the true design by correcting simpler ones. Draw each, name its flaw
   and repair only that.
6. Give the reader a job to do: an application to design, a choice to make, a
   line of code to add.
7. Leave a step open, say in which problem it returns, and make sure that it
   does.
8. Voice the objection the reader is about to make. Admit when a stretch is dry.
9. End by saying what the reader can now do and which step comes next.
10. Put quick recall under section headings. Let the problems bend the text.

**What to avoid.** Section numbers typed by hand; a problem or promise whose
subject has been cut; new sections without a problem; jokes in the chapter and
none in the exercises; a comparison whose limits are never stated.

**Needs the author.** The scenes are open fiction, so a model may draft them.
What must be real: the witness, the history with its sources, the current
figures, and what the authors' own students find hard or dull. A model must
never invent an interview or an answer in one. It should ask for a guest or
leave a marked gap.

**What can be borrowed.** The structure, almost entirely. The interviews depend
on pioneers' standing, and on the authors being able to invite them.

## Fit with this project's writing standards

The section numbers are those of
[WRITING-STANDARDS.md](../../../WRITING-STANDARDS.md). The textbook rules are in
[their own page](../../../writing-standards/genres/textbook-chapter.md).

| Habit | Standard |
| --- | --- |
| A scene from daily life before a definition; a simple design before the real one | Agrees with §4 and the textbook rules (concrete instance first) |
| Each section built on the last, principle before protocol | Agrees with the [teaching order](../../../writing-standards/genres/textbook-chapter.md#-teaching-order) in the textbook rules |
| Scope and route given early | Agrees with §3 in part. The knowledge assumed of the reader is stated in the preface only |
| Drawbacks of each design reported | Agrees with §4 on answering real objections |
| A step left open and returned to as a problem | Agrees with the textbook skill on fading support |
| No stated objectives, and no question straight after a new term | Falls short of the textbook rules: [Learning Objectives](../../../writing-standards/genres/textbook-chapter.md#-before-you-start) and [Check yourself blocks](../../../writing-standards/genres/textbook-chapter.md#-teaching-order) |
| Review questions answered by a printed sentence (26 of 43 in 2 and 3) | Clashes with the textbook skill, where exercises are not recall. Kept apart as here, they do the work of a Check yourself block, but late and without an answer |
| Exercises with no grade, objective or solution; seven carry a hint in 2 and 3 | Falls short of the exercise label in §2, and of the skill's rule to give solutions or hints |
| Pointers from the text to a problem, and from a problem to a section | Adds something. The standards ask for neither |
| Topics with no exercise | Unseen by the standards, which check that an exercise has an objective but not the reverse |
| "Simply", "just", "of course", "clearly", "easy" and "easily" and their forms (138 uses in the running text; some are literal) | Would be reported in part under §2, `DefectMarkers` or `Just` |
| 74 exclamation marks | Would be reported under §4, `Exclamation` |
| "Interestingly" or "Importantly" opening a sentence (9) | Would be reported under §4, `EvaluativeOpener` |
| Supporters and critics without a name (chapter 1) | Strains §4, which asks for the source behind an authority |
| Pointers to matter that has moved or gone | Clashes with §6, the reread as the reader |

For a tutorial the comparisons are too long. For a survey or a thesis chapter,
the parts worth taking are the design improved by stated corrections and the
route that is announced and then kept.
