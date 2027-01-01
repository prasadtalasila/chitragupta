# The technical repertoire

Status: **reference.**

This directory is a catalogue of writing techniques, drawn from twelve books
that explain technical or difficult subjects well. It says what each technique
is, how to check that a draft uses it, which genres allow it, and which books
show it. Two techniques, WE18 and WE19, come from a trial of our own instead.

**Written for** authors who want to choose how a draft explains things, and for
anyone who will build author profiles from it. An author profile, as meant here,
is a named *way of writing a book*: a selection from this catalogue. It is not a
person. [Author profiles](../../AUTHOR-PROFILES.md) says how to choose or write
one.

**Not covered here:** the rules a draft must follow. Those are in
[WRITING-STANDARDS.md](../../WRITING-STANDARDS.md) and the [genre
files](../../writing-standards/genres/README.md), and they win wherever this
directory disagrees with them. An author profile is made from the entries of the
catalogue. Nothing reads the pages on the books, and none of the checks proposed
in them is built unless the page says so.

## Where to look

| Directory | What it holds |
| --- | --- |
| [catalogue/](#the-catalogue) | Each technique, defined once |
| [references/](#the-books) | How a book tells its story, for four of the twelve books |
| references/best-practices/ | The marks for narrator, thread, way of explaining and rhythm, and what to borrow from each book: [technical](references/best-practices/technical.md), [general](references/best-practices/general.md) |
| chapter-arcs/ | The order of the moves in a chapter: [technical](chapter-arcs/technical.md), [general](chapter-arcs/general.md) |
| section-arcs/ | The order of the moves in a section: [technical](section-arcs/technical.md), [general](section-arcs/general.md) |
| examples/ | How cases are chosen, worked and brought back: [technical](examples/technical.md), [general](examples/general.md) |
| exercises/ | How practice is tied to the text: [technical](exercises/technical.md), [general](exercises/general.md) |
| pitfalls-and-fallacies/ | Warnings for the reader, and mistakes of the writer: [technical](pitfalls-and-fallacies/technical.md), [general](pitfalls-and-fallacies/general.md) |
| writing-standards/ | Standards drawn from the books, set beside the project's own rules: [technical](writing-standards/technical.md), [general](writing-standards/general.md), and [the project's rules, numbered](writing-standards/rule-numbers.md) |

Every directory but the catalogue has two pages, because the two kinds of book
have different aims. *Technical* means textbooks and programming books.
*General* means books for a general audience, and one of those is a novel. The
same technique has the same ID on both pages.

## The catalogue

| Family | Page | IDs |
| --- | --- | --- |
| Narrator: who speaks, to whom, and by what right | [narrator.md](catalogue/narrator.md) | NA |
| Arc: the order of the moves | [arcs.md](catalogue/arcs.md) | CA and SA for the beats of a chapter and a section; CS, SS and WS for the shapes they form |
| Thread: what returns, changed | [threads.md](catalogue/threads.md) | TH |
| Way of explaining: how one idea is got across | [ways-of-explaining.md](catalogue/ways-of-explaining.md) | WE |
| Examples, a kind of explaining | [examples.md](catalogue/examples.md) | EG |
| Pitfalls and fallacies, partly a kind of explaining | [pitfalls-and-fallacies.md](catalogue/pitfalls-and-fallacies.md) | PF |
| Exercises: practice tied to the text | [exercises.md](catalogue/exercises.md) | EX |
| Rhythm: what can be heard and mostly counted | [rhythm.md](catalogue/rhythm.md) | RH |

Standards drawn from the books are numbered BT in the technical page and BG in
the general one.

The entries are kept as data, in `assets/profiles/writing/catalogue/`, with one
TOML file for each page and one each for the shapes and for the mistakes of a
writer. `python -m scripts.render_repertoire` writes them into the pages, between
the `catalogue` comments. Change an entry in its TOML file and never in the
table. The rest of each page is written by hand.

## The marks

| Mark | Meaning |
| :---: | --- |
| ✓ | A clear habit, seen in several parts of the book |
| ◐ | Seen once or twice, or only in some parts |
| ✗ | Not found, or the book does the opposite |
| blank | Not recorded. It does not mean that the book lacks it |
| n/a | The book has no such unit, or the rule cannot apply |

In the tables that set the books beside the project's rules, ✓ means that the
book agrees, ◐ that it agrees in part, and ✗ that it clashes or falls short. A ✗
is never a fault. The books were not written to these rules.

## The books

| Short name | Book | How much was read |
| --- | --- | --- |
| **Technical** | | |
| F&P | Fox and Patterson, *Engineering Software as a Service*, second edition, version 2.0b7 (2021) | All |
| OS | [OpenStax, *Precalculus*](references/openstax-precalculus.md) | All |
| A&L | Alread and Leslie, *Design-Tech*, first edition (2007) | All |
| T | Tanenbaum, Feamster and Wetherall, *Computer Networks*, sixth edition, Global Edition (2021) | About 80% |
| K&R | Kurose and Ross, *Computer Networking*, ninth edition (copyright 2026) | About 42%: chapters 1 to 3 |
| L&S | Lee and Seshia, *Introduction to Embedded Systems*, second edition, version 2.3 (2017) | All |
| Hav | [Haverbeke, *Eloquent JavaScript*](references/haverbeke-eloquent-javascript.md) | All |
| **General audience** | | |
| Ker | Kernighan, *Understanding the Digital World* (2017) | All |
| Lee P | Lee, *Plato and the Nerd* (2017) | In part |
| Lee C | Lee, *The Coevolution* (2020) | In part |
| Hardy | [Hardy, *A Mathematician's Apology*](references/hardy-a-mathematicians-apology.md) | All |
| Abbott | [Abbott, *Flatland*](references/abbott-flatland.md), a novel | All |

"All" leaves out bibliographies and indexes. Four books have a page of their
own. The other eight reserve all rights or forbid redistribution or derivatives,
so their pages stay out of this repository until it is settled whether a
detailed description of them may be published here. The rights in each book, and
what was taken from it, are in
[INSPIRATION.md](../../INSPIRATION.md#-the-technical-repertoire).

## How far to trust this

- **"Best" is a judgement about writing.** No book was measured for what its
  readers learn, and no page here claims that a technique helps them.
- **Twelve books are few.** The groups also differ in length, date and subject.
- **One reader gave the marks.** Another could move some between ✓ and ◐. Genre
  fit and reader effect are judgements too, and the pages say so.
- **Some things cannot be borrowed.** A memory, an opinion, a true failure or
  the right to judge a field must come from the author. The catalogue marks
  them, and a draft must never make one up.
