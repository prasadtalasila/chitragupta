# Tanenbaum, Feamster and Wetherall, *Computer Networks* (sixth edition)

Status: **reference.**

This page describes how a networking textbook by three authors tells its story.
It rests on a reading of about four fifths of the book; the rest was searched.
It describes the book in our own words and copies nothing from it. It is one of
the references behind the [repertoire of writing techniques](../README.md).

## Source and basis

**Source.** Andrew S. Tanenbaum, Nick Feamster and David Wetherall, *Computer
Networks*, sixth edition, Global Edition (Pearson, 2021). The copyright page
reserves all rights. It also calls the Global Edition an authorised adaptation
of the United States edition of 2020; what was adapted is not stated.

**Basis.** About 317,000 of the 396,000 words from the preface to the end of the
reading list were read (80%, running heads, figure labels and code included).

- **Read in full:** the preface; chapters 1, 5, 6 and 8; the reading list that
  opens chapter 9; the notes about the authors; and the opening, the summary and
  every problem of chapters 2, 3, 4 and 7.
- **Sampled:** the rest of chapters 2, 3, 4 and 7, between 49% and 58% of each.
  The long stretches were: cables, radio, the telephone system, switching,
  satellites and policy (2); framing, error codes and the first sliding window
  (3); channel sharing, the start and the retrospect of Ethernet, bridges and
  virtual networks (4); parts of the name system, mail and the Web, Web
  tracking, some audio and video, and content delivery (7).
- **Only searched by script:** everything else. The main gaps are modulation,
  mobile and cable networks (2), the later data link protocols (3), Wi-Fi in
  detail and Bluetooth (4), and HTTP and live streaming (7). The bibliography
  and the index were not read, beyond the first page or so of the bibliography
  and the tail of the index. No claim is made about patterns inside the unread
  stretches.

Figures and layout were not seen, and formulas and figure labels were not always
readable.

Counts cover the running text of chapters 1 to 8 (about 302,000 words). They
leave out most headings, captions, figure labels, code and numbered lists, and
the problems, and are approximate.

**Three authors, and a fourth hand.** The preface says that one author is new to
this edition, and that Herbert Bos of the Vrije Universiteit revised chapter 8
very heavily. Bos is not on the title page. The preface does not say which
sentences of that chapter are theirs, nor who wrote what elsewhere. Two passages
in the chapters are tied to one author by initials (2.3, 8.13). Nothing else
below is assigned to a person.

## The narrator

A veteran "we" who has seen several fashions in networking come and go, and who
enjoyed watching. The authority is that of long acquaintance: the narrator
remembers which standard was meant to win, who blocked it, and what happened
next. Judgements are blunt and usually short. A design is called clever, flawed
or a flop, and a sentence of two or three words may serve as the verdict.

The narrator never says "I" in the chapters. The only true first-person singular
is in the preface, where each author signs a line of thanks to their family.
When a private memory is wanted, the text switches to the third person and adds
initials: a hotel conference whose laser link failed every sunny day (2.3), and
a photograph of zebras in Kenya that hides five plays (8.13).

The reader is a student who can take a joke and will not be flattered. "You" is
rare in the exposition (1.2 per 1,000 words) and serves two purposes: to put the
reader into a small scene, and to voice a wrong guess that is about to be
corrected. In 6.3 the reader is even asked to stop and solve a puzzle. The
invitation is more often "let us", used 107 times in the running text.

**Narrator and authors are presented as the same people**, as a group with a
shared temper.

## The book's arc

1. **Upwards from the wire.** A long first chapter, then physical layer, data
   link, shared channels, network, transport and applications, each resting on
   the one below. Security comes last because it touches every layer.
2. **The map is assembled from two failed maps.** Section 1.6 criticises both
   standard models of networking, then takes the layers of one and the protocols
   of the other. The book follows that hybrid.
3. **A second plot runs beside the technical one:** how things come to be
   adopted. Timing, committees, export law, company pride and money decide as
   much as merit does. Chapter 1 states this as an argument, and Ethernet (4.3),
   version 6 of the Internet protocol (5.7) and email encryption (8.11) are
   later cases.
4. **The thesis is that simple things that already work beat complete things on
   paper.** It gets a ranked list of ten principles in 5.7 and an elegy for the
   losers in 4.3. The narrator is fair enough to list the winners' faults too.
5. **Problems return one layer up.** Lost, late and repeated messages are met on
   one wire in 3, then across a whole network in 6, where old packets reappear
   and the first cure no longer suffices. Congestion is shared out between 5.3
   and 6.3.
6. **History frames the technology.** The origin story is told in 1.4, before
   the details. Section 7.5 goes back over the same decades to show that the
   early design has been turned inside out.
7. **It ends on law and doubt.** Chapter 8 closes on privacy, speech and
   copyright, with a wager that the questions will outlive the edition. Chapter
   9 then hands the reader an annotated reading list, itself full of verdicts.

## The chapter's arc

| Beat | What happens | Evidence |
| --- | --- | --- |
| 1. Opening | The layer's job, set against its neighbour's | 2, 3, 5, 6, 7 |
| | A scene or a piece of history | 1, 4, 8 |
| 2. Why it is not trivial | An innocent first view is stated, then spoiled | 3; within the first sections of 6 |
| 3. Plan | What comes, in order, with the reason for the order | 2, 3, 7; as a longer preview inside 8.1 |
| 4. Design issues | The needs, before any solution | 1, 3, 4, 5, 6 |
| 5. Principles by ascent | An ideal or toy version, then repairs | 3, 4, 5.2, 6.2, 8.9 |
| 6. The real thing | Named systems and standards, field by field | All |
| 7. Retrospect | Why it won, or where it is going | 4.3, 6.6, 7.5 |
| 8. Policy | Who decides, who pays | 1, 2, 5, 8; as privacy and naming in 7 |
| 9. Summary | The chapter again in a page or two, almost without jokes | All eight |
| 10. Problems | From quick checks to programs | All eight, 435 in total |

The last beat before the problems is always the summary. Links to other chapters
sit inside sections and not at chapter ends: about 90 numbered pointers, 27 of
them in chapter 1, all looking forward.

## The section's arc

This is the pattern to learn, because it repeats at every scale.

| Beat | What happens | Evidence |
| --- | --- | --- |
| 1. Need | A task is stated as if it were easy | 3.1, 4.2, 6.2, 8.8 |
| 2. Obvious answer | The first idea is given fairly and worked through | 3.1, 5.2, 7.5, 8.9 |
| 3. The flaw | One bad case breaks it, often signalled by "Unfortunately" (59 sentence openings) | 3.1, 5.2, 6.2, 8.4, 8.9 |
| 4. Repair | The smallest change that removes the flaw | 3.1, 4.2, 5.2, 6.5, 8.9 |
| 5. New price | The repair costs something, or fails elsewhere | 3.2, 4.2, 5.2, 5.5, 8.5 |
| 6. Stop | A method that is good enough in practice, named and placed | 4.2, 5.2, 6.2 |
| 7. Exit | A quip, a pointer to further reading, or a plain stop | 1.7, 2.1, 4.7, 8.5 |

Examples of the climb: marking where a message begins (3.1) goes through four
methods; sharing a channel goes from shouting at will to listening first, to
taking turns, to a mixture (4.2); file sharing goes from a central list to
gossip to a trading market (7.5); proving who you are is shortened, broken,
repaired and broken again (8.9). Opening a connection (6.2) tries disposable
addresses, a memory of old numbers, a clock and an exchange of three messages,
and still needs mending when attackers learn to predict the clock. Closing one
(6.2) ends with a proof that no perfect answer exists, followed by the imperfect
answer that everybody uses.

**Where the pattern stops.** It carries nearly all the algorithms of 5 and 6:
broadcasting, queueing, address blocks, timers, the sending window. It gives way
to a catalogue, with an occasional joke, where a standard is described: the
headers in 5.7, 6.4 and 6.5, and the control messages and internal routing in
5.7. Address translation (5.7) receives seven objections and no repair, and
stays because it is useful. The old address classes (5.7) are explained after
the scheme that replaced them. In the new section 5.6 the pattern survives only
as product history: the limits of one tool lead to the next, without a worked
case.

## What recurs across chapters

| Thread | Where it returns |
| --- | --- |
| The telephone system, as ancestor, rival and warning | All eight; most in 2, with its phone companies' greed a side plot |
| The quarrel over connections: set up a path first, or send each packet alone | 1, 2, 4, 5, 6. In 4.7, 5.7 and 6.7 connections creep back into designs whose supporters dislike them |
| The official seven-layer model as the committee product that lost | 1 at length; smaller appearances in 3, 4, 5 and 8 |
| The Hawaiian radio network and its simple rule | 1, 2, the main story in 4, 7, and problems in 4 |
| The military research network that became the Internet | 1, 5, 6, 7 |
| The sliding window | 3, then 5 in passing, 6, and problems in both 3 and 6 |
| Shared music and its lawsuits | 1, 7, 8 |
| Alice, Bob and the intruder Trudy | One foretaste in 7, then about 700 namings in the text of 8 and 84 in its problems |
| Birthdays as a way to break things | 8.2, 8.7, and two problems in 8 |
| Physical transport of data against wires | A dog with tapes in the first problem of 1, then vans and lorries of storage in 2.1 |
| Infinity as an ordinary number | 5.2 and 5.7, where routers slowly count up to it; 6.7 and 7.5, where it turns out to be too small |
| The old packet that will not die | 5.2, 5.7, 6.2, 6.5 and 6.7, where limits are put on its life or its number |
| The argument that only the two ends can be sure | 5.1, 5.7, 6.2 |

**Announced threads against real ones.** The announced order of layers is kept.
Two other promises are not. Chapter 1 says that each chapter will treat policy
where appropriate, and 3, 4 and 6 have no section for it. Chapter 1 also says
that the security chapter begins with cryptography; it now begins with
attackers, as the preface explains.

**Words that recur.** "Unfortunately" is the hinge of the method. "In practice"
separates what a standard says from what is done. "Elegant" and "clever" are
praise, but not a promise of success. "Political" is never a compliment.

**Seams.** The outline in 1.10 describes an older chapter 8. Two problems in 5
ask about a scheme for travelling computers that the text no longer explains,
though one refers to it as already stated, and the summary of 5 still lists the
topic. That summary and the problems of 5 leave out the new section 5.6; other
gaps in the problems are listed under the exercises. Version 6 of the Internet
protocol is only starting to spread in one part of 5.7, and carries a quarter of
a large firm's traffic in another. The trouble with oversized buffers is
introduced twice, in 5.3 and 6.6. A problem in 4 sends the reader to a
subsection that does not exist, and in 8.10 a pointer to encryption modes leads
to the section on spoofing. They look like traces of earlier editions; that is
our explanation, and the book gives none. They are faults to avoid and not
habits.

## How the book explains and argues

- **Break it in front of the reader.** A flawed scheme is presented straight,
  sometimes with praise for its brevity, and only then attacked. The reader
  feels the flaw before learning the rule. After the attack comes the rule as a
  moral.
- **Own up to a simplification.** An explanation is finished, and only then does
  the narrator admit that a difficulty was hidden or passed over. The omission
  becomes the next need (5.2, 5.5, 5.7, 6.2).
- **Actors with motives.** Machines, packets and protocols talk, doubt, wait
  politely and get confused. A receiver and a sender trade misunderstandings
  until one message is lost (8.2). Human roles have jobs, grudges and bank
  accounts.
- **Small invented plots with consequences.** A sacked employee floods a
  mail-order firm with false orders (8.4). A clerk swaps encrypted bonus fields
  (8.5). A secretary forges a reference with pairs of synonyms, and the plot
  gets an alternative ending (8.7) and a sequel in the problems. A bank pays a
  doubtful character twice, because old messages turn up late, and two armies on
  opposite hills cannot agree when to attack (both 6.2). All are plainly
  fiction, and each one carries the mechanism.
- **Short everyday comparisons.** Queues at cash machines, a party in a loud
  room, a car carried on a train, letters and phone calls. Most last from one
  sentence to a paragraph, and are used once and dropped, unlike the extended
  scenes in [Kurose and Ross](kurose-ross-computer-networking.md). The leaking
  bucket of 5.3 is an exception: it returns in 5.4 and the problems, and sums
  are done with it.
- **Back-of-the-envelope sums as jokes with a point.** The narrator divides
  tapes by driving time, or asks how long a search would last against the life
  of the sun (2.1, 8.5). The number surprises, and then settles the argument. In
  5 and 6 most sums are sober: one set of round figures for each idea.
- **Little formal mathematics** (5 and 6). A heavy result is quoted and then
  tried on figures (5.4). Proofs are told in words (6.2) or drawn as a graph
  (6.3).
- **History as cause.** An odd design is explained by the accident behind it: a
  grudging compromise, a colour the standard only suggested, a rival's wife at
  the switchboard (2.5). The origin comes with the people named. Hindsight is
  fair: the early address plan is defended by an imagined speaker of its time
  (5.7).
- **Two camps, both allowed to speak.** Disputes about version 6 of the Internet
  protocol are reported blow by blow, with the winner announced (5.7). The camps
  usually have no names.
- **Own side criticised.** The successful protocols get a list of faults right
  after the failed ones (1.6). A sample program of the authors' own is reviewed
  harshly by its authors (6.1), yet 5.6 and 6.7 cite work by one of the authors
  without remarking on it.
- **Comparison tables settle or open an argument** between two designs (2.5,
  7.4; in 5.1 the table comes first).
- **What can wait is hardly marked.** There are "for the curious" asides, and
  remarks that details lie beyond the book. No route round a hard section was
  seen in the parts read.
- **Pointers out.** Sections often end with a named book or paper for more.

### The comedy

The humour is a method and not decoration. It has a few repeatable forms:

1. **The absurd last item** in a list that began seriously, including the rows
   of a reference table (1.7, 8.1).
2. **The bracketed aside** that deflates the sentence it sits in. The running
   text has about 8 bracketed phrases per 1,000 words, though most only give an
   abbreviation or an example.
3. **The very short verdict** after a long explanation.
4. **Overdone sympathy** for a machine or a villain in difficulty.
5. **The impossible suggestion made politely**, such as asking customers to move
   house (2.5).
6. **Names with a grin** for invented firms and people.
7. **The stock saying bent to fit machines**: a proverb, a nursery tale, a
   baseball player's muddled remark (5.7, 6.5).

It is uneven. Queueing (5.4) and policy (5.8) have almost none.

The usual targets are committees, telephone companies, governments and
marketing. Students and beginners are seldom the target, though a clever-looking
wrong answer is.

### Two other voices

- **The preface** is signed by all three, mostly in "we". It lists changes
  chapter by chapter, praises the people who made them, and offers a mass of
  abbreviations as a game.
- **The problems** (435, about 19,400 words) turn to the student. "You" rises
  from 1.2 to 9.1 per 1,000 words, but unevenly: 2.0 in 2, 17.5 in 7. More than
  a quarter of the sentences are questions. Some of the jokes and characters go
  on living there: the dog, a miserly classmate, the secretary's victim, the two
  armies. There is no grade and no stated aim, and the solutions are for
  instructors. The next section examines two of the sets.

## The exercises of chapters 5 and 6

This section covers the 56 problems of 5 and the 54 of 6 only. Both chapters and
their problems were read in full, and the passage behind each problem was looked
up. References such as 5:17 mean chapter 5, problem 17. What counts as a good
practice is our judgement from two chapters. The book reports nothing about what
students learn from its problems, so no effect on learning is claimed.

**How they are tied to the text.** Each problem was put under one main kind.

| Link | Problems | Described example |
| --- | --- | --- |
| Run a method, formula or worked sum again on new data | 35 | A tree method shown on one network is run on the drawing of another (5:13) |
| Find an answer the text already gives, or nearly | 17 | Reasons why a speed test misleads, listed in 6.7.3 (6:50) |
| Use an idea in a new setting | 17 | Whether a company may keep two exits once addresses are translated (5:42) |
| Question a choice or a claim | 14 | Is a neat pattern in a table luck or a rule? (5:12) |
| Change one thing and follow the consequences | 13 | One new line is added to a network already solved (5:17) |
| Finish or build what the text leaves undone | 9 | The sample file server, which its authors had criticised, is extended (6:52) |
| Weak or lost link | 5 | See the faults below |

**Stated or silent.** Only 23 of the 110 say where they come from: 22 name a
figure, one says "in the text", and none names a section or a page. Those 22
return to just 15 figures. The other 87 are silent. Usually a term gives the
place away, but a student who is stuck is not told what to reread. The traffic
is one-way too, since neither chapter sends its reader to a problem. The chapter
alone is enough to answer about four problems in five. For 19 it helps in part,
and for 4 it is not enough.

**Order and difficulty.** The problems follow the sections, with a few strays,
and the programs come last. Difficulty does not climb steadily: a one-line sum
(5:22) comes soon after a derivation (5:20). Inside a small group it sometimes
does. The bucket of 5.3 is first put into a formula (5:26), and then starts part
full, so that the formula covers only half the work (5:27).

**Range.** 39 problems ask for a calculation, but only 19 of those just put
numbers into one rule. Another 30 ask for an explanation, 9 for a trace, 7 for a
comparison, 6 for a design, 6 for a hidden defect, 3 for a proof and 6 for a
program. The other four ask for recall or for a look at the real Internet. 42
have several steps or parts, and 17 need two separate parts of the book. Scenes
are few: the two armies return in greater number (6:13), the unhappy player of
6.5 becomes "you" (6:35), and a mistaken friend must be put right (5:44).

**Coverage is lopsided.** Routing inside one network (5.2) has 14 problems and
address blocks (5.7.2) have 10. No problem is built on software-defined
networking (5.6), on the Internet's own routing protocols (5.7.6, 5.7.7) or on
policy (5.8). With label switching and Internet multicast, which lend at most a
definition, that is about a fifth of the chapter's words. In 6 the newer
protocols (6.5.11, 6.6) and header compression (6.7.7) have none, while six
problems set sequence numbers against the life of a packet (6:8, 11, 33, 42, 43,
46). Much of what the preface calls new is untested, although it thanks Jesse
Donkervliet for many new exercises. It does not say which ones.

**Practices worth borrowing.**

| Do this | Check it by | Evidence |
| --- | --- | --- |
| Reuse a figure the student has studied, name it, and change one thing | The figure exists, and the change fits in one sentence | 5:17, 5:28, 6:4, 6:9 |
| Follow a plain sum with one that the bare formula cannot finish | The second needs a decision before the arithmetic | 5:26 and 27 |
| Repair a flaw, then ask for a case that defeats the repair | The second problem builds on the first | 5:5 and 6 |
| Doubt the book: luck or rule, promise or tendency, a tempting wrong inference | The claim is in the text, and the reasons to test it are too | 5:12, 5:31, 5:44, 6:33 |
| Make two sections meet | Neither passage is enough alone | 5:33, 5:42, 6:20, 6:51 |
| Move a method to a drawing made for another purpose | The drawing holds all the data | 5:9, 5:13, 5:16 |
| Close with building: extend the chapter's own program, or turn advice into code | The starting code or rule is named | 6:52, 6:53 |

The third row is the section pattern of this book handed to the student: need,
repair, new flaw.

**Faults.** Two problems rest on home agents for travelling computers, which the
text no longer explains (5:15, 5:48). One asks about "credits", a word 6 never
uses for its buffer grants (6:17). Two have no real footing in their chapter
(5:4, 6:44). One names one routing method and supplies the messages of another
(5:7). One needs a packet size that is not given (6:28), one gives a threshold
without a unit (6:38), and one treats as equal two time limits that the text
keeps apart (6:10).

## Rhythm

| Feature | Running text | Range by chapter | Problems |
| --- | --- | --- | --- |
| Sentence length, words | mean 19.7, median 18 | mean 19.1 to 20.8 | mean 14.8, median 13 |
| Sentences of 8 words or fewer | 9.8% | 7.6% to 11.6%, highest in 7 | 24.8% |
| Questions, share of sentences | 1.1% (161) | 0.3% to 3.0%, highest in 8 | 27.7% |
| Sentences opening with "But" or "However" | 2.1% | 0.7% in 1 to 3.0% in 6 | 0.7% |
| "I" and "my" for the narrator | 0 | none | 0 |
| "We" and "our", per 1,000 words | 4.0 | 2.9 in 7 to 6.0 in 3 | 0.6 |
| "You" and "your", per 1,000 words | 1.2 | 0.2 in 5 to 3.1 in 8 | 9.1 |
| Semicolons, per 1,000 words | 0.9 | 0.4 to 1.4 | 1.0 |

Exclamation marks are rare, about ten in 302,000 words once a company name, a
formula and a figure label are set aside. The emphasis comes from sentence
length instead: a long explanation, then three or four words. The split ignores
one-word sentences, so the 9.8% is slightly too low.

**The averages hide seams.** Sections that the preface names as new or rewritten
do not sound like their neighbours, and chapter 8 has two halves. The preface
names new subjects and not section numbers, so matching them to sections was our
work.

| | New or rewritten: 5.6, TCP CUBIC to BBR in 6, 6.7.2 to 6.7.4, 7.1, 7.3.5 | Rest of 5 to 7 | 8.1 to 8.3, attacks and defences | 8.4 to 8.13, cryptography onwards |
| --- | --- | --- | --- | --- |
| Words | 13,300 | 120,300 | 10,700 | 33,300 |
| Mean / median sentence, words | 23.2 / 21 | 19.2 / 18 | 20.9 / 19 | 19.3 / 18 |
| Questions, share of sentences | 1.4% | 0.7% | 5.5% | 2.3% |
| "We" and "our", per 1,000 words | 2.0 | 3.9 | 5.4 | 3.4 |
| "You" and "your", per 1,000 words | 0.5 | 0.7 | 8.4 | 1.5 |
| "Let us" or "let's", uses | 0 | 39 | 7 | 15 |

In the new parts of 5 to 7 the sentences are longer, "let us" disappears, the
plots stop except for a viewer who has slipped off to the kitchen (6.7), and
"ultimately" occurs 19 times against 10 in nine times as much text. The split is
not clean. Seven of those ten are in 5.3, the opening of 5.4, the external
routing part of 5.7, and 5.8, which also read like recent revision. In 8.1 to
8.3 the reader is cast as the attacker and spoken to directly. Subject may
explain part of this. The text does not say who wrote either group, so no name
can be put to a voice.

**Chapter 1 does not ask more questions than the rest.** Its rate is the book's
average, 1.1%. The other figures for that chapter (31,900 words) are a mean of
19.9 words and a median of 18, 8.3% short sentences, 0.7% opening with "But" or
"However", 3.9 uses of "we" and "our" and 2.6 of "you" and "your" per 1,000
words, 1.1 semicolons per 1,000 words, and no exclamation mark.

**Limits of these counts.**

- The sentence split keeps common abbreviations from ending a sentence. The
  unadjusted split gives a mean of 19.4, a median of 18, 10.5% short sentences
  and 2.1% "But".
- Running text was separated from headings, figure labels and lists by rules and
  not by hand. Some labels remain, and some short sentences were lost.
- Leaving out most sentences with visible mathematics or single letters gives a
  mean of 19.4 and a median of 18. Splitting at semicolons and colons as well
  gives a mean of 18.8.
- The letter I occurs as a symbol and inside quoted speech. Every use was
  checked by eye, and none belongs to the narrator.

## Beside another book on the same subject

[Kurose and Ross](kurose-ross-computer-networking.md) teach the same field in a
different voice. This is judged from chapters 1 to 3 of their book.

- **Opposite routes.** This book builds from the wire up; the other announces a
  descent from applications. This book's reading list says as much about its
  rival.
- **Opposite use of history.** Here it comes early and explains why the designs
  exist. There it comes late in chapter 1, as a reward.
- **Different comparisons.** The other book keeps a small family of scenes and
  makes them do sums. This book throws in a new one whenever it needs it, and
  keeps most of its long plots for the last chapter; the two armies of 6.2 are
  the exception.
- **Different warmth.** The other narrators cheer. These tease, and trust that
  the reader is enjoying it.
- **Different attitude to the field.** Both report disputes. Only this one
  regularly says who was wrong.
- **Shared:** "we" without "I", recalled links, a summary, unlabelled problems,
  and credit given to inventors. The climb by flaw and repair is shared too
  where a reliable protocol is built (3.4 in the other book).

## To write this way

1. Say what the job is and why a sensible person would think it easy.
2. Give the obvious answer a fair hearing. Then name the one case that breaks
   it.
3. Repair only that. State the price, and go round again until the result is
   good enough in practice. Say when no perfect answer exists. If you simplified
   on the way, own up, and let the omission open the next round.
4. Put characters into the attack: a motive, a method, a consequence. Draw the
   rule from the wreckage.
5. Do a rough sum whenever a claim about size or speed can be settled by one.
6. Tell how the design came to be chosen. Include timing, money and pride.
7. Judge plainly, in few words, after the evidence. Criticise your own side in
   the next breath.
8. Let the last item in a dry list be absurd, but not in every list.
9. Bring a problem back at a larger scale, and say what has changed.
10. Send the reader to one good source at the end of a section, and say why it
    is good.
11. In problems, address the student, and let a character or two come back.
12. Tie each problem to a passage, and tell the student which. Then bend the
    passage: alter one assumption, doubt one claim, or join it to another
    section.

**What to avoid.**

- Jokes at the expense of nations, faiths, wives or secretaries. This book has
  several, and they do not help the explanation.
- A quip where a reason is needed. "Everyone knows" and "history shows" are not
  evidence.
- Villains without a source. Say who lost, and cite who says so.
- Predictions stated as facts. They age first.
- Long runs of abbreviations and field descriptions with no question behind
  them.
- Pointers to sections that have since moved, and summaries that describe the
  last edition.
- Problems that ask only for a sentence the chapter has printed, or that lack a
  number the student needs. Solve each one from the current text before release.
- New sections without problems, beside six versions of an old one.
- Two tones in one chapter. New text should be brought to the voice of the old,
  or the old to the new.

**Needs the author.** Much of it. The humour, the verdicts and the inside
stories rest on long experience. A model may draft the invented plots, the sums
and the step-by-step repairs, provided the fiction is plainly fiction. It must
never invent:

- a first-hand memory, such as a conference, a journey or a photograph;
- a verdict on a standard, a company, a committee or a law, or the claim that
  something is well designed or a disaster;
- what "we" thought at the time, or what earlier editions said;
- insiders' tales about real inventors, their reasons or their words;
- a prediction or a wager in the author's name;
- a recommendation of a book as enjoyable or essential.

For each, ask the author, or leave a marked gap: *Author to supply: a failure
you saw yourself, with the place and the cause.* Tales about real people also
need a source.

**What can be borrowed.** The two-level structure almost entirely: the climb
through layers, and the climb through repairs. The verdicts depend on decades in
the field. A new author who copies their tone without the record will sound only
rude.

## Fit with this project's writing standards

The section numbers are those of
[WRITING-STANDARDS.md](../../../WRITING-STANDARDS.md). The textbook rules are in
[their own page](../../../writing-standards/genres/textbook-chapter.md).

| Habit | Standard |
| --- | --- |
| Need stated before the solution, simplest case first | Agrees with the [teaching order](../../../writing-standards/genres/textbook-chapter.md#-teaching-order) in the textbook rules |
| A plausible scheme shown failing before the remedy | Agrees with §4 and the textbook rules (concrete instance first) |
| Drawbacks of the preferred design reported | Agrees with §4 on answering real objections |
| Terms marked where they are introduced, mostly in passing | Agrees with §2 in part. Field-by-field sections arrive as lists of names |
| Terms used in chapter 1 with a promise to explain later | Clashes with §2 (define a term at first use) |
| No stated objectives, and no question straight after a new term | Falls short of the textbook rules: [Learning Objectives](../../../writing-standards/genres/textbook-chapter.md#-before-you-start) and [Check yourself blocks](../../../writing-standards/genres/textbook-chapter.md#-teaching-order) |
| Problems with no grade or objective, and no solutions or hints for the student beyond a rare nudge | Falls short of the exercise label in §2, and of the textbook skill's rule to give solutions or hints |
| Problems answered by a printed sentence (17 of 110 in 5 and 6) | Clashes with the textbook skill: exercises serve the objectives, not recall of the reading |
| A plain sum, then a bent one | Agrees with the textbook skill on mixed difficulty and on fading support, though these two chapters leave no half-finished example |
| Problems that reuse a named figure, doubt a claim or join two sections | Adds something. The standards tie an exercise to an objective, and do not ask for a named passage |
| Sections with no problem | Unseen by the standards, which check that each exercise has an objective but not that each objective has an exercise |
| "Simply", "just", "of course", "clearly", "obvious", "trivial" and "easy" and their forms (747 uses in the running text; some are literal) | Would be reported in part under §2, `DefectMarkers` or `Just` |
| "Interestingly", "Surprisingly", "Ironically", "Oddly" or "Importantly" opening a sentence (about 11, and "Unfortunately" 59 times besides) | Would be reported in part under §4, `EvaluativeOpener` |
| Verdicts and camps without a source | Strains §4, which asks for the source behind an authority |
| Pointers to matter that has moved or gone | Clashes with §6, the reread as the reader |
| Irony, idiom and local jokes | Strain a text meant for readers whose first language is not English |

For a tutorial the detours are too long. For a survey or thesis chapter, take
the need, answer, flaw and repair pattern, with a citation at each step, and
leave the jokes behind.
