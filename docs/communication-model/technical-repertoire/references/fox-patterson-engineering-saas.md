# Fox and Patterson, *Engineering Software as a Service* (2021 beta)

Status: **reference.**

This page describes how a textbook on building software services tells its
story. It rests on a reading of the whole book, which calls itself a beta. It
describes the book in our own words and copies nothing from it. It is one of the
references behind the [repertoire of writing techniques](../README.md).

## Source and basis

**Source.** Armando Fox and David Patterson, *Engineering Software as a Service:
An Agile Approach Using Cloud Computing*, second edition, version 2.0b7 (8 July
2021). The two authors own the copyright. The book may be copied for personal
use and not passed on.

**Basis.** The whole book was read in order, from the title page to the last
note: 13 chapters on 418 numbered pages, with every caption, code listing,
margin note and self-check. There is no index. 78 pages, some from every
chapter, were also looked at as images.

- **It is a beta, and says so.** Three hands-on projects (6.9, 5.7, 12.8) are
  named as placeholders, and chapter 6 is said to be still changing.
- **Who else.** Armando Fox alone signs the preface. It thanks a reviewer for
  each of chapters 1 to 12, a proofreader, and the partners behind the online
  version. Arthur Klepchukov is credited with covers and graphics. The book does
  not say who wrote which part, and neither does this page.
- **What is not in the book.** The projects are printed only as short boxes with
  an address, and the work itself is online. No exercises stand at the end of a
  chapter.
- **The technical content was not checked,** but examples that looked wrong were
  tested. A fault below means that the book contradicts itself, points to the
  wrong place, or fails a test that takes one line, unless another ground is
  given.

Counts cover the running text of the sections, about 86,400 words. Lists,
summaries, self-checks, elaborations, fallacies and pitfalls, margin notes,
captions, code and quotations are counted apart. All counts are approximate.

## The narrator

Two enthusiastic teachers who also build things, and who want the reader to join
the trade. "We" is sometimes the pair and sometimes the pair with the reader at
a screen.

- **There is no "I".** When the authors hold a view they step forward as "your
  authors", which gives an opinion an owner without choosing between them (6.1,
  6.12, 10.8).
- **"You" is everywhere**: 10.7 uses per 1,000 words, almost the same as in
  [Haverbeke](haverbeke-eloquent-javascript.md), another book that teaches
  programming, and 29 in the fallacies and pitfalls, where the reader is about
  to make the mistake.
- **They cheer.** Things happen "happily" or "remarkably", and are "beautiful".
  They admit that a stretch is dense (6.6), and ask a beginner for patience and
  trust (8.1).
- **They tease themselves.** One author will give up an old editor only in death
  (2.3). In a sample team meeting, Armando is the one who brushed an idea aside
  (10.1).
- **They have an interest and mostly declare it.** They prefer Agile, praise
  named tools, and say in the afterword that no money ties them to the books
  they recommend, though friendships may.

## The book's arc

1. **A public disaster.** Two statements by one president, weeks apart, promise
   a health-insurance website and then regret it (1.1). A table sets that site
   beside a large shop. The question is why one can build what the other cannot.
2. **An answer in three parts.** Agile work, cloud services and productive tools
   form a triangle in which each side helps the others (1.12). It is drawn in
   chapter 1 and again in 13.
3. **Part I, the tools** (2 to 6): how to learn a language, the Web as services,
   the Rails framework in two helpings, then JavaScript by the plan used for
   Ruby.
4. **Part II, the process** (7 to 12). One diagram of a turn of the Agile cycle
   opens every chapter, with that chapter's box filled in: customer, tests, old
   code, team, design, deployment.
5. **Each chapter of Part II lets the rival speak.** A section near the end
   tells how planned, documented projects do the same job.
6. **A farewell that keeps its word.** The hope at the end of chapter 1, that
   the reader's code will find admirers, comes back as the last sentence.

## The chapter's arc

| Beat | What happens | Evidence |
| --- | --- | --- |
| 1. Elder | A saying by a Turing Award winner, with a photograph and a short life in the margin. Two partners share chapters 3 and 5, and three share 12 | All 13 chapters |
| 2. Contents and concepts | A list of sections, then a page of prerequisites and big ideas. In Part II the rival methods are listed apart | All 13 |
| 3. Need | Why projects fail (7.1), what a released app meets (12.1), what has not been said so far (4.1) | Most |
| 4. Sections | Text, summary, optional elaboration, self-check | See below |
| 5. Projects | A box for hands-on work, between sections | 15 boxes in nine chapters |
| 6. The rival view | How plan-and-document handles the matter, with a table | 7 to 12 |
| 7. Fallacies and pitfalls | What people wrongly believe, and where they trip | 1 to 12 |
| 8. Concluding remarks | Where the idea came from, where it may go, and what to read | 1 to 12 |

Beats 6 to 8 are the book's own mark. The chapter does not stop when the lesson
is taught. It turns to other people, first to rivals, then to those who got it
wrong, then to those who came before.

Two chapters climb. Chapter 1 moves through older ways of organising work, each
answering a complaint about the last. Chapter 3 goes from fixed pages to
programs, services and a style for naming them. Chapter 9 is a job in four
steps. The others are sets of tools held together by a frame.

Chapter 1 is a poor sample of the rest. It has no code to speak of, no project
and the shortest sentences.

## The section's arc

1. **Epigraph**, in about 30 sections, none of them in 4, 5 or 8. Some are
   jokes, some are laws of software evolution, numbered across chapter 9.
2. **Link or need.** Often a question left by the section before.
3. **Text with figures.** Code listings have numbered lines, and the prose
   refers to the numbers. 189 figures have captions, some as long as a
   paragraph.
4. **Summary box.** 85 of them, close to the text and seldom adding anything.
5. **Elaboration.** 52, set small between two rules. Beginners are told at the
   first one that they may pass over them (1.2), and 1.10 says which chapters
   may be skimmed.
6. **Self-check** with its answer directly below.

Icons in the margin mark eight ideas, such as a towel for not repeating
yourself, and a painting for beautiful code. They are explained in 1.5 and 1.9.
A handshake for agreed conventions (4.6, 6.3) is never explained.

## What recurs across chapters

| Thread | Where it returns |
| --- | --- |
| RottenPotatoes, the announced app, for rating films | A class in 2.3, then models, forms and reviews (4, 5), a pop-up window (6), stories (7), tests (8), patterns (11), caching and attacks (12) |
| Hangman | Built on a small framework (3.7), then handed over complete on Rails (4.7), so that only the framework differs |
| Leap years | Test values (8.2), a music player that froze (8.8), its faulty code (9.3), smells (9.5), repair in steps (9.6) |
| A small theatre's box office | Five times "why" (7.2), a story or a task (7.10), an old code base (9.2), class diagrams (11.2) |
| The movie pop-up | Written (6.7), tested (6.8), changed to another data format (6.10) |
| Alice and Bob | Film reviewers (5.4), then targets of Mallory's attacks (12.9) |
| Things that change, kept apart from things that stay | 3.1, 3.9, 4.11, 11.1, 12.6 |
| "Programmers are optimists" | 9.8, 9.9, 10.8 |
| A lost rocket and a deadly machine | 1.3, then 13.4 |

**Bringing a case back is the book's great strength.** The leap-year thread is
the best: the reader meets a rule, then a true failure caused by it, then the
code, and at last its cure.

## How the book explains and argues

- **Name what is missing, then supply it.** The Web has no agreed way to name a
  remote function, and so REST is needed (3.5). Counting finished stories
  misleads, because some are harder, and so stories get points (7.4).
- **A repair that breaks something else.** A redirect after saving loses the
  message for the user. A special store keeps it for one more request, and then
  someone must decide where to show it (4.6). Renaming a database column fails
  whether code or schema goes first (12.4).
- **Bad code on purpose, with the label on.** Wrong lines say BAD or carry a
  warning (6.2, 6.3, 9.3, 12.7). The reasons follow in the text, and then a
  version that mends them.
- **Improve one listing in stages.** The faulty year calculation is rewritten
  three times, with a complexity score falling from 23 to 6.6 (9.6). Then the
  authors ask whether the next step is worth the calls it would break.
- **Say when to stop.** Advice often gets its opposite as company: too many
  negative checks and careless positive ones (7.10), worship of full test
  coverage and neglect of tests (8.11), too many patterns and too few (11.10).
- **A small sum.** Every value of one 64-bit input would take five centuries to
  test (1.4). A one-in-a-million event happens 8,000 times a day at eight
  billion hits (12.11). A mean of 190 ms hides that one request in five is too
  slow (12.3).
- **Comparisons are few.**
- **History as the reason.** Browsers send only two kinds of request, and Rails
  works round it (4.4). JavaScript was made in ten days (6.1, 6.11).

### Two rival methods: is the comparison fair?

**Fairer than most, and not neutral.** What is done well:

- Critics of Agile are quoted at length before the authors answer (1.3).
- The first fallacy in the book is that Agile suits everything (1.11). 7.11
  lists where it may fail: absent customers, very large projects, safety.
- 11.8 is a model. It opens on a strength of the rival, gives the charge that
  you cannot build a skyscraper as you build a doghouse, gives the reply, and
  finds that both have a point.
- Tables put the two methods side by side, task by task (7.9, 8.10, 9.7, 13.1).

What tips the scale:

- **Room.** The six rival sections have about 7,000 words of running text, one
  sixth of the running text of Part II. Much of the rest is contents pages of
  standards.
- **Tone.** The planned side gets "alas", "dismal" and "dreaded". 7.9 hints that
  if a task is unclear, the task is probably to blame. The rhythm cools too:
  "you" falls to 6.8.
- **One weak inference.** Success rates of small and of large projects are read
  as success of Agile and failure of planning (1.3). The survey sorted projects
  by cost. The text adds, without a source, that the large ones do not use Agile
  and the small ones mostly do.
- **A borrowed ending.** 9.7 describes maintenance in a planned project, then
  reveals that its three bullets came from the Agile manifesto. It is the
  wittiest turn in the book, and an argument for one side.

### Other voices

- **The elders.** About 70 attributed quotations. The preface defends them: they
  amuse, they set standards, and they carry the history of the field.
- **The margin.** About 140 notes, besides the 13 short lives. By our rough
  sorting a third tell history or introduce a person, a quarter give a second
  name for something, and the rest add a caution, a shortcut or a pointer. They
  earn their place when they give the reason for an odd word (cookie, scrum,
  fork), or a number too good to lose. They distract when they correct the main
  text: the rule for looking up a method is stated in 2.3, and only the margin
  says that it is incomplete.
- **Named critics.** Someone who dislikes the patterns (11.11), someone who
  doubts scaling (12.2). They are quoted and mostly not refuted. In 1.3 and 10.7
  named critics and supporters face each other.
- **The reader** objects now and then and is taken seriously, even told that the
  objection is not unreasonable (8.2).

## Rhythm

| Feature | Running text | Range by chapter | Self-checks | Fallacies and pitfalls | Elaborations | Rival sections |
| --- | --- | --- | --- | --- | --- | --- |
| Words | 86,400 | 2,100 in 13 to 10,100 in 6 | 7,800 | 10,000 | 7,100 | 7,000 |
| Mean / median sentence, words | 25.0 / 24 | 22.6 / 22 in 1 to 29.0 / 27 in 3 | 15.8 / 15 | 25.9 / 25 | 28.5 / 28 | 22.4 / 21 |
| Sentences of 8 words or fewer | 4.8% | 2.3% in 11 to 9.0% in 13 | 35.4% | 9.6% | 6.4% | 6.1% |
| Questions, share of sentences | 2.7% (94) | 1.0% in 2 to 4.5% in 4 | 12.9% | 3.6% | 5.2% | 0.6% |
| Sentences opening with "But" or "However" | 2.5% | 0.9% in 7 to 4.6% in 8 | 1.0% | 4.1% | 2.0% | 1.3% |
| "I" and "my" for the narrator | 0 | none | 0 | 0 | 0 | 0 |
| "We" and "our", per 1,000 words | 8.6 | 3.4 in 10 to 14.3 in 9 | 3.5 | 4.8 | 7.0 | 4.5 |
| "You" and "your", per 1,000 words | 10.7 | 6.9 in 3 to 19.2 in 9 | 12.2 | 29.1 | 8.3 | 6.8 |
| Semicolons, per 1,000 words | 1.6 | 0.5 in 8 to 3.9 in 9 | 2.6 | 3.1 | 2.1 | 1.0 |

The running text includes the rival sections. The range by chapter leaves them
out. Running text has about 35 exclamation marks, once names and code are set
aside. Margin notes average about 19 words a sentence.

- **The sentences are long**, yet the book feels brisk. Summaries, boxes and
  answers break the page before the reader tires.
- **Questions come in runs** where a choice has to be made: nine about a
  shopping cart (3.8), five about shared code (10.1), a checklist (11.9).
  Chapters 4, 5, 8 and 9 reach 4%. Chapter 1 asks at 1.3%, half the book's rate.
- **"We" and "you" vary between chapters** by a factor of three to four, while
  the furniture is even.
- **The busiest speaker is not the exercise.** In the self-checks "you" is
  hardly commoner than in the text. In the fallacies and pitfalls it is nearly
  three times as common.

**Limits of these counts.**

- Kinds of text were told apart by typeface and position. Some scraps of figures
  may remain, and a code name in a sentence counts as a word.
- The letter I also numbers the first part and stands in quotations. Every use
  was looked at.

## Best practices

"Best" is our judgement. The book measures nothing about its own teaching.

| Do this | Check it by | Evidence |
| --- | --- | --- |
| Put an answer straight after the question, with its reason | The answer explains, and adds a case | 1.3.1, 2.4.1, 4.6.4, 10.2.1 |
| Name the false belief as a heading, then argue against it | A sensible person could hold it | 3.8, 9.8, 10.8, 12.11 |
| Pair a warning with its opposite | Neither extreme is safe | 7.10, 8.11, 11.10 |
| Take one bad specimen through several chapters | Each visit uses a new idea on it | 8.2, 8.8, 9.3, 9.5, 9.6 |
| Show the wrong version, labelled, then the least change that mends it | The reason stands between them | 6.3, 11.4, 11.6, 12.7 |
| Give the rival its own section, and begin with what it does well | A supporter would accept the account | 11.8; less so 7.9 |
| Teach the second of two similar things by the plan of the first | The headings match | Ruby in 2.3 and JavaScript in 6.2; methods in 9.5 and classes in 11.1 |
| Say who holds an opinion, and when | "Our view" has a date or a reason | 6.1, 6.10, 10.4 |

### The self-checks

There are 132, in 82 of the 87 teaching sections. The answer follows on the next
line.

- **What they ask.** 40 contain "why", 28 are true-or-false, 7 give lettered
  choices. Of the true-or-false ones 20 are false, one is "not necessarily" and
  only 7 are true, so a careful guesser says "false".
- **Good answers do more than confirm.** One gives a tempting wrong solution and
  the input that defeats it (2.4.1). Another tells what would happen instead
  (4.6.4). Four answers are the bare word "True" (7.1.1, 7.3.1, 9.7.1, 10.7.2).
- **The eye reaches the answer first.** Nothing hides it. A note beside the
  first one consoles those who have to read the section again.

Every self-check of five whole chapters was traced to its passage.

| What it asks | 2 | 4 | 8 | 9 | 12 | All |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Find an answer in print, or nearly | 3 | 1 | 4 | 6 | 5 | 19 |
| Run a method on new data | 3 | 0 | 0 | 0 | 0 | 3 |
| Change one thing and follow it | 2 | 2 | 0 | 0 | 1 | 5 |
| Use an idea in a new setting | 4 | 4 | 2 | 2 | 3 | 15 |
| Question a choice or a claim | 1 | 4 | 1 | 2 | 3 | 11 |
| Finish or build something | 1 | 0 | 0 | 0 | 0 | 1 |
| Weak or lost | 0 | 0 | 1 | 0 | 0 | 1 |
| **Total** | **14** | **11** | **8** | **10** | **12** | **55** |

The best chapter is 4, on Rails, where most ask for the reason behind a design.
The weakest is 9, where six of ten can be read off the page. The lost one
(8.4.1) defends the text against advice from chapter 7 that chapter 7 does not
give. Eight of the 55 name a figure or a chapter, against none of 243 exercises
traced in OpenStax's *[Precalculus](openstax-precalculus.md)*.

### The fallacies and pitfalls

84 items: 19 fallacies under a stop sign and 65 pitfalls under a warning
triangle. A fallacy is a statement that sounds right and is not. A pitfall is a
danger that catches people who know about it (1.11).

- **The build.** The heading states the belief or the mistake. The text grants
  why it is tempting, tells what goes wrong, and ends on something to do. Some
  give a scene, such as the one-line change that grows until it touches the
  tests (10.8).
- **Evidence is thinner than the confidence.** Seven of the 19 fallacies bring a
  source or a measurement: loading times on cheap phones (6.11), delays at large
  shops (12.11). The rest argue from experience, which is fair for advice and is
  seldom said.
- **They test the lesson.** Because the chapter has just praised a method, a
  warning against overdoing it teaches where it stops.

### The projects

15 boxes send the reader to work online. Each has a title, one to four
sentences, an address and one to four little aqueducts for the effort. Three
have one, four have two, seven have three. The last, two whole turns of the
Agile cycle (10.5), has four, one more than the preface promises. A box states
no aim that a reader could be tested on, and names no section. Chapters 1, 9, 11
and 13 have none, so refactoring and patterns get no project here, though both
are called skills learnt by doing.

**Does support fade?** Not on the page. The text works everything out, the
self-check answers itself, and the project stands on its own elsewhere. In 4.7
the reader even receives the finished code. No listing leaves a line for the
reader to complete.

### Claims about teaching

The authors cite four studies on programming in pairs (2.2) and report the price
as well as the gain. They add that no careful experiment has settled the matter.
Two papers support the remark that students find planned methods tedious (1.2).
The rest is experience: many of their students say that working in pairs saved
them time (4.8). None of these sources was checked.

## Seams and faults

A beta may have faults, and some may be gone in later versions. Each one here
was confirmed on a page image, with printed page numbers. They are faults to
avoid and not habits.

**Promises to parts that have gone or moved.**

- A caption sends the reader to the preface for a survey of industry (p. 16).
  The preface has none.
- Chapter 3 is said to begin Part I (p. 33). Chapter 2 does.
- A law about late projects is placed in 7.10 (p. 217) and in chapter 7 (p.
  324). It stands in 10.8 (p. 330).
- A section called "To Learn More" is mentioned (p. 164). No section has that
  name.
- One box announces a remedy for test pages that drift from the real ones (p.
  190). 6.11 has none.
- Other wrong addresses: caching (p. 120), strong parameters (p. 134), Erb (p.
  211), a coming refactoring placed in the section that is announcing it (p.
  285).
- The sentence before the section on paper sketches introduces a measure of
  productivity (p. 211). That comes one section later.

**Unfinished.** Self-check 11.9.1 has neither question nor answer (p. 365). A
sentence on variables stops before its main clause (p. 158). A list item ends in
two loose words (p. 155).

**Examples that go wrong.**

- A test expects the year 2000 not to be a leap year (p. 247). Five pages
  earlier a table uses 2000 as an example of one (p. 242).
- An answer is right for line 16 of a listing, and the question deletes line 12
  (pp. 56, 58).
- The code offered as an acceptable alternative lacks the braces that would
  insert the values (p. 59).
- An empty string is said to count as true in Python (p. 51). It counts as
  false.
- A note says that line 7 mends the bug (p. 289). After the rewriting the repair
  is in line 18.
- A web page announces three claims about penguins and lists two (p. 28).
- The third letter of a word is asked for as its fifth (p. 159).

**Statements that disagree.**

- A story must be split above seven points (p. 226), or above eight (p. 293).
  The section named as the source of the eight gives only a beginner's scheme
  with a limit of 3 (p. 213).
- JavaScript has a new symbol type (p. 158), and no symbols (p. 168).
- A score of 6.6 is praised against a threshold (p. 290) that the table gives to
  another measure (p. 283).
- The last number of a version is a patch (p. 65), and later a minor release (p.
  400).
- The first edition is dated 2014 (p. viii) and 2013 (p. 37).

**Names changed by search and replace.** The text on databases says primary and
replica, and its figure master and slave (pp. 376, 377). One step merges a
branch into "the main or main branch" (p. 319).

**What the seams tell.** Text about an older order survives in captions,
hand-over sentences and references, not in the main argument. No voice changes
with them.

## To write this way

1. Open the chapter with a voice from the field, and say in two lines who it is.
2. List what the reader needs already and what they should carry away.
3. Start from a true failure or a plain lack. Say what the usual tool cannot do.
4. Show the version that people write first. Label it as wrong, and say why
   before you mend it.
5. Keep one small app, and bring back its worst piece when you have a new idea
   to try on it.
6. End each section with one question and an answer that gives the reason.
7. Let the other school speak, and begin with what it does better.
8. Close with the beliefs a clever reader may now hold wrongly, and where the
   method should stop.

**What to avoid.**

- A pointer typed from memory to a section that has moved.
- A test, listing or line number that nobody has run or counted since the last
  change.
- A question whose whole answer is "True".
- A margin note that corrects the text.
- Success of one kind of project offered as proof for one method.
- Praise for a product where the idea would do.
- Four devices in a row that say the same thing: text, summary, self-check and
  closing remarks.

**Needs the author.** What must be real: the views signed "we believe", what
students report, talks with companies, and every quotation and its speaker. A
model may draft the invented users, the wrong listing and its repair, and the
question with its answer, and must run the code. It should never invent an
elder's saying, a survey or a colleague's opinion. Leave a marked gap: *Author
to supply: a mistake that your own team made here.*

**What can be borrowed.** The furniture, nearly all of it. The elders depend on
knowing the field's history, and the rival section on an author who has worked,
or listened, on the other side.

## Fit with this project's writing standards

The section numbers are those of
[WRITING-STANDARDS.md](../../../WRITING-STANDARDS.md). The textbook rules are in
[their own page](../../../writing-standards/genres/textbook-chapter.md).

| Habit | Standard |
| --- | --- |
| A question with its reasoned answer after nearly every section | **Near the [Check yourself block](../../../writing-standards/genres/textbook-chapter.md#-teaching-order).** The answer is beside the question, as the textbook rules ask. It is mostly open or true-or-false, where the block wants several choices, each rebutted in the section |
| Big ideas listed before each chapter | Falls short of the [Learning Objectives](../../../writing-standards/genres/textbook-chapter.md#-before-you-start) rule. They say what is true and seldom what a reader will be able to do |
| Prerequisites on the same page, with places to learn them | Agrees with §3. The textbook rules want a short connected Background in place of the list |
| Projects with a number and a grade of effort, but no objective | Agrees in part with the exercise label in §2 |
| An answer to every self-check but the empty one | Agrees with the rule to give solutions and say which |
| No half-finished example | Clashes with the textbook skill's rule to fade support |
| Faulty code labelled, explained and mended | Agrees with the textbook skill: give the reason for each step |
| Fallacies as headings | Agrees with §4 on answering a real objection. The standards do not ask for it |
| Rival method in its own section | Adds something. No rule asks for both sides |
| Summary box, self-check and closing remarks together | §4 allows a restatement at the end of a section; three run close to repeating |
| "Simply", "just", "of course", "obviously", "clearly", "easy" and "easily" (about 380 uses, boxes and self-checks included; some are literal) | Would be reported in part under §2 |
| About 35 exclamation marks in the running text | Would be reported under §4 |
| Captions that argue as well as describe (1.4, 3.4) | Strains §10 |
| References to parts that have moved | Clashes with §6, the reread as the reader |
| Synonyms explained in the margin; two names for one thing left by a rename | Agrees with §2 and breaks it |

For a textbook chapter, take the self-check, the returning specimen and the
fallacies. For a survey, take 11.8: strength first, charge, reply, and what both
sides miss. For a tutorial there is less, since the doing happens elsewhere.
