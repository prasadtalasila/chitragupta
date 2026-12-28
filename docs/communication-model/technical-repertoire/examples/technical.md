# Examples in technical books

Status: **reference.**

This page is about cases: how they are chosen, introduced, worked, varied and
brought back, and what goes wrong with them. The techniques are defined in the
[catalogue](../catalogue/examples.md). It is part of the [repertoire of writing
techniques](../README.md).

**Books.** F&P is Fox and Patterson; OS is OpenStax *Precalculus*; A&L is Alread
and Leslie; T is Tanenbaum and co-authors; K&R is Kurose and Ross, chapters 1 to
3 only; L&S is Lee and Seshia; Hav is Haverbeke. **Marks.** ✓ a clear habit in
several parts; ◐ once or twice, or only in part; ✗ not found, or the opposite;
blank, not recorded; n/a, no such unit. The last column counts ✓ in this group.
Numbers are chapters or sections of the book.

## The marks

| ID | Technique | F&P | OS | A&L | T | K&R | L&S | Hav | ✓ |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| [EG1](../catalogue/examples.md#eg1) | A concrete case before the rule | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ✓ | 6 |
| [EG2](../catalogue/examples.md#eg2) | Keep one bad specimen and mend it | ✓ | | | ◐ | ◐ | ◐ | | 1 |
| [EG3](../catalogue/examples.md#eg3) | Keep the data and change one thing | ◐ | ✓ | | | ◐ | ✓ | | 2 |
| [EG4](../catalogue/examples.md#eg4) | Solve one problem by two methods | ◐ | ✓ | | | | | | 1 |
| [EG5](../catalogue/examples.md#eg5) | A true case, with place, date and cause | ✓ | ◐ | ✓ | ✓ | ◐ | ◐ | ✗ | 3 |
| [EG6](../catalogue/examples.md#eg6) | An invented case that says it is invented | ✓ | ✓ | ✗ | ✓ | ✓ | ◐ | ✓ | 5 |
| [EG7](../catalogue/examples.md#eg7) | Give the reason for each step | ✓ | ◐ | ✓ | | | | | 2 |
| [EG8](../catalogue/examples.md#eg8) | Test the answer against the situation | | ✓ | | | | | | 1 |
| [EG9](../catalogue/examples.md#eg9) | Both systems of units, each in round figures | | | ✓ | | | | | 1 |
| [EG10](../catalogue/examples.md#eg10) | A caption that says what to look at | ◐ | | ✓ | | | | | 1 |

| ID | Technique | Where to see it |
| --- | --- | --- |
| [EG1](../catalogue/examples.md#eg1) | A concrete case before the rule | F&P 1.1, 7.8, 12.3; OS 3.5, 3.9, 9.4, 11.5; A&L I.2, 2.3; T 3.1, 5.2; K&R 1.3, 3.1; Hav throughout |
| [EG2](../catalogue/examples.md#eg2) | Keep one bad specimen and mend it | F&P 8.2, 8.8, 9.3, 9.5, 9.6; T 8.9; K&R 3.4; L&S 11, 17 |
| [EG3](../catalogue/examples.md#eg3) | Keep the data and change one thing | OS 1.5, 2.4, 3.9, 6.1, 11.7; L&S, one crossing in 3 to 5 and 13 to 15; F&P 3.7 and 4.7; K&R 1.3, 2.2 |
| [EG4](../catalogue/examples.md#eg4) | Solve one problem by two methods | OS 2.1, 6.3, 7.1, 9.1, 9.4, 9.7; F&P 3.7 and 4.7, one game on two frameworks |
| [EG5](../catalogue/examples.md#eg5) | A true case, with place, date and cause | F&P 1.1, 1.3, 8.8; A&L 2.1, 4.7, 4.8, 5.2; T 1.4, 2.5; L&S 12, 17 |
| [EG6](../catalogue/examples.md#eg6) | An invented case that says it is invented | T 6.2, 8.4, 8.5, 8.7; F&P 5.4, 10.1, 12.9; K&R 3.1, 3.4; Hav 4, 11; OS, one-line cases |
| [EG7](../catalogue/examples.md#eg7) | Give the reason for each step | F&P 6.6, 6.7, 9.6; A&L 4.1 to 4.7; OS, where the step is always there and the reason often missing |
| [EG8](../catalogue/examples.md#eg8) | Test the answer against the situation | OS 2.3, 3.2, 3.6, 3.9, 4.6, 8.1, 8.2 |
| [EG9](../catalogue/examples.md#eg9) | Both systems of units, each in round figures | A&L 4, twelve sums in two columns; five of the twelve contain a slip |
| [EG10](../catalogue/examples.md#eg10) | A caption that says what to look at | A&L 2.1, 4.5, 4.9, 5.5; F&P 1.4, 3.4, where some captions argue |

**Kept elsewhere.** A case that returns is [TH1](../catalogue/threads.md#th1).
Working one case through is [SA6](../catalogue/arcs.md#sa6). The opening scene
that is answered is [TH5](../catalogue/threads.md#th5). An example altered by
the student is [EX3](../catalogue/exercises.md#ex3). The wrong version with its
label is [PF5](../catalogue/pitfalls-and-fallacies.md#pf5).

## From choice to return

### Choosing

- **Small enough to be described many times.** L&S uses a pedestrian crossing,
  first with a few states and later with a clock, a formula and a proof. A
  larger example, the aircraft of chapter 1, never came back.
- **Something the reader handles.** A&L takes the reader's own foot and stride
  for the size of a stair, and a folded sheet of paper for a beam.
- **One that fails instructively.** The leap year in F&P gives test values, then
  a true failure, then bad code, then a repair.
- **Plain numbers.** OS divides 178 by 3 before it divides polynomials (3.5).

### Introducing

- **Case first, then the rule** ([EG1](../catalogue/examples.md#eg1)). Six of
  seven do it as a habit. L&S often gives the definition first.
- **Say whether it is true** ([EG5](../catalogue/examples.md#eg5),
  [EG6](../catalogue/examples.md#eg6)). A&L tells true failures with place and
  cause: a bank whose neighbour dug too close (4.7), glass that fell from a
  tower (5.2). T and Hav invent, and nobody could mistake their plots for
  reports.
- **Use a plot only if it carries the mechanism.** In T a clerk swaps encrypted
  bonus fields, and the swap is the flaw (8.5). Many one-line characters in OS
  only decorate a sum.

### Working

- **Every step, and why** ([EG7](../catalogue/examples.md#eg7)). OS always has
  the step and often lacks the reason. A&L and F&P give both.
- **A wrong specimen, kept and mended** ([EG2](../catalogue/examples.md#eg2)).
  F&P rewrites one faulty calculation in stages, and stops to ask whether the
  next step is worth its price (9.6).
- **Back to the situation** ([EG8](../catalogue/examples.md#eg8)). OS rejects
  impossible values aloud, and reads a result back in words with its units.

### Varying

- **One change at a time** ([EG3](../catalogue/examples.md#eg3)). OS uses one
  small table in five neighbouring examples (1.5). F&P builds one game on two
  frameworks, so that only the framework differs (3.7, 4.7).
- **Two methods, one problem** ([EG4](../catalogue/examples.md#eg4)). OS solves
  the same system several ways, and says when each is the better choice (9).
- **From one to many.** K&R sends one packet, then three, then a path of any
  length (1.3).

### Bringing back

- **With a new lesson each time** ([TH1](../catalogue/threads.md#th1)). One
  museum in A&L teaches concrete (3.5), a hollow floor (4.6), a roof that only
  looks like a vault (4.9) and joints (5.5). The book never announces it as a
  thread.
- **At a larger scale** ([TH7](../catalogue/threads.md#th7)). Lost messages in T
  are met on one wire (3) and then across a whole network (6), where the first
  cure is not enough.

## What goes wrong

- **Wrong sums, after review**
  ([PF14](../catalogue/pitfalls-and-fallacies.md#pf14)). A&L has slips in five
  of twelve worked examples. OS has more than a hundred slips in the book, some
  of them in worked examples.
- **Two columns of units double the work of checking**
  ([EG9](../catalogue/examples.md#eg9)). In one sum of A&L only the metric
  column is wrong (4.5).
- **Listings nobody ran** ([PF15](../catalogue/pitfalls-and-fallacies.md#pf15)).
  F&P has a test that contradicts its own table.
- **The scene that decorates**
  ([PF11](../catalogue/pitfalls-and-fallacies.md#pf11)). In OS a photograph is
  sometimes the last we see of a comet or a prism.
- **The comparison that teaches the wrong idea**
  ([PF20](../catalogue/pitfalls-and-fallacies.md#pf20)). OS likens the limit of
  a function to a dustbin's capacity (12.1).
- **The example that proves too much.** F&P reads the success of small projects
  as the success of one method (1.3)
  ([PF25](../catalogue/pitfalls-and-fallacies.md#pf25)).

## Choosing among them

| You want to | Take | And check |
| --- | --- | --- |
| introduce an idea | [EG1](../catalogue/examples.md#eg1), [WE10](../catalogue/ways-of-explaining.md#we10) | that the case has nothing in it but the idea |
| justify a design | [WE1](../catalogue/ways-of-explaining.md#we1), [EG2](../catalogue/examples.md#eg2) | that somebody would really meet the fault |
| train a method | [EG7](../catalogue/examples.md#eg7), [EG3](../catalogue/examples.md#eg3), [EX14](../catalogue/exercises.md#ex14) | that only one thing changes |
| teach a choice | [EG4](../catalogue/examples.md#eg4) | that the text says when to choose which |
| warn | [EG5](../catalogue/examples.md#eg5), [PF7](../catalogue/pitfalls-and-fallacies.md#pf7) | that the event has a source |
| hold a long text together | [TH1](../catalogue/threads.md#th1) | that each return has a new lesson |
