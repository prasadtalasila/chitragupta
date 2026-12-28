# Pitfalls and fallacies in general-audience books

Status: **reference.**

This page keeps three things apart: how a book warns its reader, how its writers
went wrong, and what people wrongly believe about learning a style from books.
It holds only what the general-audience books support. The techniques, checks
and fallacies are defined in the
[catalogue](../catalogue/pitfalls-and-fallacies.md). It is part of the
[repertoire of writing techniques](../README.md).

**Books.** Ker is Kernighan; Lee P is *Plato and the Nerd*; Lee C is *The
Coevolution*; Hardy; and Abbott, whose book is a novel. **Marks.** ✓ a clear
habit in several parts; ◐ once or twice, or only in part; ✗ not found, or the
opposite; blank, not recorded; n/a, no such unit. The last column counts ✓ in
this group. Numbers are chapters or sections of the book.

## Part A: warning the reader

| ID | Technique | Ker | Lee P | Lee C | Hardy | Abbott | ✓ |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |
| [PF1](../catalogue/pitfalls-and-fallacies.md#pf1) | Voice the reader's question or objection | ✓ | ◐ | ✓ | ◐ | ✓ | 3 |
| [PF2](../catalogue/pitfalls-and-fallacies.md#pf2) | A false belief as a heading, then refuted | | | | ◐ | | 0 |
| [PF3](../catalogue/pitfalls-and-fallacies.md#pf3) | Correct a common belief in passing | ◐ | | | ✓ | ✓ | 2 |
| [PF4](../catalogue/pitfalls-and-fallacies.md#pf4) | Pair a warning with its opposite | | | | | | 0 |
| [PF5](../catalogue/pitfalls-and-fallacies.md#pf5) | Show the wrong version, labelled | ◐ | | | | | 0 |
| [PF6](../catalogue/pitfalls-and-fallacies.md#pf6) | The yes-or-no question of a doubtful reader | | | | | | 0 |
| [PF7](../catalogue/pitfalls-and-fallacies.md#pf7) | End a warning on what to do | ✓ | | | | | 1 |

| ID | Technique | Where to see it |
| --- | --- | --- |
| [PF1](../catalogue/pitfalls-and-fallacies.md#pf1) | Voice the reader's question or objection | Ker introduction, 2.4, 4.3, 9.2; Lee C, sometimes as mock outrage; Abbott 1, 3, 4, 5, 9 |
| [PF2](../catalogue/pitfalls-and-fallacies.md#pf2) | A false belief as a heading, then refuted | Hardy 7, 9, 10, 21, without headings |
| [PF3](../catalogue/pitfalls-and-fallacies.md#pf3) | Correct a common belief in passing | Hardy 7, 9, 10, 21, 22, 27; Abbott 13 to 18; Ker 10 |
| [PF5](../catalogue/pitfalls-and-fallacies.md#pf5) | Show the wrong version, labelled | Ker 3.1, 5.3, 7.5 |
| [PF7](../catalogue/pitfalls-and-fallacies.md#pf7) | End a warning on what to do | Ker 10.7, 10.8, 12.1, 12.2, sorted by how cautious the reader is |

These books seldom use boxes or headings for a warning. They have four other
ways.

- **The voiced doubt** ([PF1](../catalogue/pitfalls-and-fallacies.md#pf1)). Ker
  grants the reader a "so what?" and answers it. Lee C lets the reader object,
  sometimes in mock outrage. Abbott's narrator answers doubts where they arise.
- **The common belief, rejected**
  ([PF3](../catalogue/pitfalls-and-fallacies.md#pf3)). Hardy takes on beliefs
  about mathematics and mathematicians one by one (7, 9, 10, 21, 22, 27).
- **The advice that is sorted**
  ([PF7](../catalogue/pitfalls-and-fallacies.md#pf7)). Ker says what each
  protection costs, and orders it by how cautious the reader wants to be (10.7,
  10.8).
- **The mistake seen from outside.** Abbott lets the reader watch a narrower
  world fail, and then shows the narrator making the same mistake
  ([TH7](../catalogue/threads.md#th7)). The reader is left to ask what they are
  missing themselves.

**One warning about objections.** Hardy keeps the critics for a closing note. A
thesis chapter in this project answers each objection where it arises.

## Part B: how the writers went wrong

Faults were recorded for two of the five books, and most of them in Ker. Hardy's
and Abbott's books were read in full, and hardly any faults of this kind were
noted. Lee's two books were read in part, so a gap there means nothing. The
[technical page](technical.md) has the fuller list, and its checks apply here as
well.

| ID | Pitfall | What happened | How to detect it |
| --- | --- | --- | --- |
| [PF12](../catalogue/pitfalls-and-fallacies.md#pf12) | The stale pointer | Ker promises compression for chapter 9 and treats it in 8, credits software layers to 5 when they are in 6, and gives one wrong figure number (12) | Follow every internal reference after the last change, and let a program write the numbers |
| [PF15](../catalogue/pitfalls-and-fallacies.md#pf15) | The listing or test that nobody ran | Ker, in the copy read, has a repaired line that has lost its minus sign (5.3) | Run every listing as printed, and check line numbers after each edit |
| [PF19](../catalogue/pitfalls-and-fallacies.md#pf19) | Two values for one fact | Ker counts the languages in wide use one way in 5.2 and another in 5.7 | List every number with its subject, and sort the list by subject |
| [PF21](../catalogue/pitfalls-and-fallacies.md#pf21) | The summary with new matter, or of the last edition | Ker: the summaries of 2, 7, 8, 10 and 12 mostly argue or add, for example wireless encryption (8) | Match each sentence of the summary to a passage, and each section to a sentence |
| [PF29](../catalogue/pitfalls-and-fallacies.md#pf29) | The word used before its meaning is fixed | Hardy leans on the word "real" for many sections before 22 says how it is meant | For each term, find its first use and its definition. They should be the same place |

Two more risks are of another kind:

- **Borrowed authority.** Hardy's modesty and rankings work because of a career.
  Copied without one, they read as self-pity or as rudeness.
- **A dated aside.** Hardy writes of a world of men, and Abbott's narrator is
  contemptuous of women. The second is a character's view. Neither is to be
  copied.

## Part C: false beliefs about learning a style from books

| ID | What people believe | What these books show |
| --- | --- | --- |
| [PF31](../catalogue/pitfalls-and-fallacies.md#pf31) | The first chapter is typical of the book | The technical group shows this best. In the general group, an abstract before each chapter is the rule in Lee P, while the personal way in is found only in 1 and 2 |
| [PF33](../catalogue/pitfalls-and-fallacies.md#pf33) | Average sentence length tells books apart | Lee P has a mean of 19.8 words and Lee C 19.9, though one defends a thesis and the other tells stories. L&S, a sober textbook, also has 19.8 |
| [PF34](../catalogue/pitfalls-and-fallacies.md#pf34) | One average describes a book | Abbott averages 27.1 words a sentence, and neither part does: 35.1 in the guidebook and 22.1 in the adventure. In Hardy the last section has 30% of the uses of "I" in a tenth of the words |
| [PF40](../catalogue/pitfalls-and-fallacies.md#pf40) | The author's name predicts the narrator | Lee P and Lee C share a narrator, a use of thinkers and a rhythm. They differ in stance, in the opening and in where the claim stands. A third book with the same name on it, L&S, has another narrator |
| [PF41](../catalogue/pitfalls-and-fallacies.md#pf41) | A habit seen in one author belongs to that author | Dry humour, admitted limits and everyday comparisons looked like Lee's until Ker showed them. Frequent "But" looked like Lee's until Abbott (6.8%) and Hardy (4.5%) showed it |
| [PF42](../catalogue/pitfalls-and-fallacies.md#pf42) | Reading the prose is enough | In Ker some of the jokes, and all the programs that fail, are in the figures and listings |
| [PF46](../catalogue/pitfalls-and-fallacies.md#pf46) | The narrator's opinions are the author's | In Abbott they belong to a character whose certainties the plot proves wrong (13 to 18). Ask first who is speaking |
| [PF47](../catalogue/pitfalls-and-fallacies.md#pf47) | Pronouns measure warmth | Hardy almost never says "you", yet the reader is always there: assumed, tested and ranked. In Abbott "I" and "you" belong to several speakers |

**What follows for a profile of a way of writing.** Read more than one work.
Compare with other authors before you call a habit personal. Record first who is
speaking. Mark which moves rest on standing, because the order can be borrowed
and the standing cannot. Name the profile after a way of writing and not after a
person.
