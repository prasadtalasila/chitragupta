# #1760 trial: does a reader card make a better first draft?

Run on 2026-12-31, before any code. Task 1 of
[the plan](1760-write-with-reader-card.md).

**Result.** Three trials:

1. Inside a book, a card against a one-paragraph description of the same reader:
   no difference found.
2. In a chapter that stands alone, a card against no reader named: a clear one.
3. In such a chapter, a card against one sentence on the reader: both could be
   followed. The judges preferred the card's, for the wrong beliefs it put right
   and its fit to what the reader wants.

## What was compared

Two late sections of a digital twins book, each written twice each way, so eight
texts. Section 1 is "Keeping a Model Current", section 2 "Driving a Simulator
from a Twin". The card was `ece-me`.

- **Without:** the outline, the evidence, `scope.md` and the chapter up to the
  section.
- **With:** the same, plus the card, the terms earlier chapters taught (what
  `review reader --brief` prints), and the rules planned for the skills.

`scope.md` described the same ECE + ME reader for both. The book's own describes
a software engineer, which would have handed the win to the card. A fresh agent
judged each text without being told how it was written, or that there were two
ways.

## Findings

| Text | Section | Card | Words | Cannot follow | Explained again | Ambiguous | Wrong belief | Looks wrong | Clarity, 1 to 5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| K | 1 | no | 1568 | 1 | 0 | 1 | 0 | 0 | 4 |
| M | 1 | no | 1556 | 0 | 1 | 2 | 0 | 1 | 4 |
| V | 1 | yes | 1570 | 0 | 0 | 1 | 0 | 1 | 5 |
| J | 1 | yes | 1591 | 0 | 0 | 1 | 0 | 0 | 4 |
| Q | 2 | no | 2159 | 1 | 1 | 0 | 0 | 1 | 4 |
| H | 2 | no | 2321 | 0 | 1 | 0 | 0 | 1 | 5 |
| S | 2 | yes | 2329 | 1 | 2 | 0 | 0 | 2 | 4 |
| Z | 2 | yes | 2321 | 1 | 2 | 0 | 0 | 0 | 4 |
| **All without** | | | | **2** | **3** | **3** | **0** | **3** | **17 of 20** |
| **All with** | | | | **2** | **4** | **2** | **0** | **3** | **17 of 20** |

The totals differ by one at most, and two runs of the same kind differ by as
much. Every citekey was one the evidence held.

## Why, as far as the findings show

- **The description did the work.** One sentence on who the reader is was enough
  for the writer to explain software terms and use engineering ones freely.
- **What was explained again came mostly from the same chapter.** Six of the
  seven repeats were of terms that chapter had explained itself. A list of terms
  from earlier chapters cannot prevent those.
- **What the reader could not follow was on no list.** None of the four was a
  term on the card.

## Limits

- Two sections of one book, one card, one model, and few findings of any kind.
  A small effect would not show.
- Both writers read the whole chapter up to the section. A writer who sees less
  of it might gain more from the lists.
- An agent judged the texts, not a reader. No person has checked the findings.
- The first four texts were written one at a time, and the last four may have
  been written in parallel.

## Second trial: a short chapter that stands alone

Run the same day, at the owner's request. `textbook-chapter-writer` wrote about
1,000 words on applications of digital twins three times, from the same corpus:
with the `ece` card, with the `me` card, and with no reader named. Each passed
the gate. One fresh agent for each card then read all three without being told
how they were made.

| Read as | Chapter | Cannot follow | Taught needlessly | Clarity | Relevance | Teaching | Rank |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ECE | written for ECE | 0 | 0 | 5 | 5 | 5 | 1 |
| ECE | written for ME | 9 | 0 | 2 | 4 | 4 | 2 |
| ECE | no card | 0 | 2 | 4 | 2 | 4 | 3 |
| ME | written for ME | 1 | 0 | 5 | 5 | 5 | 1 |
| ME | written for ECE | 5 | 2 | 3 | 4 | 4 | 2 |
| ME | no card | 0 | 3 | 4 | 3 | 4 | 3 |

- With no reader named, the skill wrote for a first-year student of any subject:
  easy to follow, and it taught sensors and feedback from the start.
- The cards changed the running example, the terms explained and the beliefs put
  right, and not the wording alone.

**Limits.** One chapter of each kind. Each judge measured with the card its best
chapter was written from. The chapter without a card had no description of its
reader either, so this shows that naming the reader matters, and not that a card
does more than a sentence would.

## Third trial: a card against one sentence

Run on 2027-01-01, at the owner's request. Two more chapters, written the same
way as in the second trial, each with one sentence on its reader in place of the
card:

- **ECE:** "An electronics and communication engineering graduate who programs in
  Python and for microcontrollers, and knows little of machines."
- **ME:** "A mechanical engineering graduate who has programmed only in C."

Both passed the gate. A fresh agent for each reader compared the pair without
being told how they were made.

| Read as | Written from | Cannot follow | Taught needlessly | Wrong beliefs put right, of 6 | Looks wrong | Clarity | Relevance | Teaching | Rank |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ECE | card | 0 | 0 | 5 | 0 | 4 | 5 | 5 | 1 |
| ECE | sentence | 1 | 0 | 1 | 1 | 4 | 3 | 4 | 2 |
| ME | card | 0 | 0 | 4 | 0 | 4 | 5 | 4 | 1 |
| ME | sentence | 0 | 2 | 1 | 0 | 5 | 3 | 5 | 2 |

- **One sentence was enough to be followed.** The term lists made little
  difference: one term not followed, and two taught needlessly, over two chapters.
- **The card's gain was in what the chapter teaches**: the beliefs put right and
  the decisions the reader has to make. A sentence does not hold either.
- The judges were about 85% and 75% sure. The ME one found the sentence chapter
  clearer and better taught.

**Limits.** One chapter of each kind. The judge counts wrong beliefs from the
card that one writer was given and the other was not, so that gain is partly
built in: it shows that the writer used the card, and not that readers learn
more. A belief a chapter never mentions counts as left standing.
