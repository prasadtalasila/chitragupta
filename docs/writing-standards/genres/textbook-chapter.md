# 🎓 Textbook chapter: what the genre owes its reader

Assumes the core, §1–9 of [WRITING-STANDARDS.md](../../WRITING-STANDARDS.md).
This file holds the writing rules that apply to an undergraduate
textbook chapter, lecture notes, a course reader or a worked-examples
handout alone: who the genre is for, its house style, how often its
figures and numbered equations appear, and what its reread looks for.
The element rules are in [figures.md](../figures.md),
[mathematics.md](../mathematics.md) and [tables.md](../tables.md); this
file repeats none of them.

## 🎯 What a textbook chapter owes its reader

A textbook chapter **teaches a student who is studying the topic**:
sitting with the text, following an argument, working problems. Its
register is teaching, not persuading a reviewer, which is what separates
it from a survey and a thesis chapter. Its reader is reading rather than
doing, which is what separates it from a tutorial, whose reader is at a
keyboard producing a working result. Both are teaching genres and they
are not interchangeable: the most common failure is writing one when the
other was asked for, and the two have opposite rules about explanation,
so a wrong guess fails at both.

**Explanation is welcome here and belongs here.** A digression into
*why* is a feature of a textbook chapter and a defect in a tutorial.

A textbook chapter's unit for multi-source synthesis is the section
([WRITING-STANDARDS.md](../../WRITING-STANDARDS.md) §11): a paragraph
may rest on one source, but a section that cites at all spans two or
more citekeys and does not take them in blocks. Citing at all is
optional in this genre; most of a chapter is original worked examples
and exercises.

## 👥 Audience first

Before drafting anything, write down who the student is and what they
already know ([WRITING-STANDARDS.md](../../WRITING-STANDARDS.md) §1):
in the dossier's `scope.md`, not necessarily in the chapter. Everything
downstream depends on it: what can go unexplained, which prerequisites
need a recap, how much notation is safe.

Then check yourself against the **curse of knowledge**. You know this
material and the student does not, and the specific danger is the step
that feels too obvious to state. Every term is defined once, at first
use, and then used consistently: never two names for one concept, never
one name for two. The core's §2 lists the words that mark a skipped
step; in a chapter, a sentence carrying one of them is a candidate for
expansion, not for the chapter.

## 🧭 Before You Start

In this genre, core §3 is met by Background plus Learning Objectives
([WRITING-STANDARDS.md](../../WRITING-STANDARDS.md) §3). A chapter's
"Before You Start" holds exactly two parts, in this order:

1. **Background**: one or two paragraphs, at most 150 words in total,
   describing the concepts and ideas the chapter relies on as one
   connected summary, not bullets and not "you are (not) assumed to
   know" sentences.
2. **Learning Objectives**: 3 to 5 "students will be able to..."
   statements, each with an observable verb.

The chapter prints no "covers" or "does not cover" lines and no
"assumed" or "not assumed to know" lines. A student reads one connected
summary and knows whether they are ready; four lists leave them to
assemble that picture themselves. The scope boundary is still decided:
it is recorded in the dossier's `scope.md` (reader, prior knowledge,
covers and does-not-cover, glossary), so a revision keeps it.

## 🪜 Teaching order

A chapter is ordered by what the student can learn next, not by how
the field is usually presented or how the sources are arranged.

- **Start from the one fact everything else needs.** Find the idea the
  student cannot do without before any other section makes sense, teach
  it first, and widen from there: each section uses only what an
  earlier one taught.
- **Gather more examples than the section needs, then keep the best.**
  Collect several candidate examples for each idea and choose the one
  that shows it most plainly and fails in the most instructive way; the
  first example that came to mind is rarely that one.
- **Close a section that introduces a term with a Check yourself
  block.** A short multiple-choice question in a box, `::: {.check}`,
  with its answer straight after it, so a student reading alone finds
  out which passage to reread before the exercises. Each wrong answer is
  one the section itself has just rebutted, never a joke option.
  `draft style` reports a section where a glossary term first appears
  and no block closes it (`SectionNoCheck`); the shape and the rules are
  in the skill's `references/check-yourself.md`.

## 🖋 House style for this genre

Beyond [WRITING-STANDARDS.md](../../WRITING-STANDARDS.md) §4:

- **Prefer a concrete instance over an abstract statement of the general
  case, then generalise from it.** Students build the general rule from
  instances, not the reverse, and this matters more here than in any
  other genre.
- **Put a worked instance beside each new symbol.** Notation follows
  [mathematics.md](../mathematics.md) §12 and the mathematical-prose
  rules it points to: a symbol is defined in its own sentence, and a
  student meets it in use straight away.

## 📐 Figures: common, and earned one at a time

A figure sits beside the worked example or the concept it clarifies.
Original ASCII-first diagrams suit this genre almost as well as they suit
a tutorial, but less automatically, because a chapter also leans on
prose explanation to do that work: most sections still need none. When
a chapter does draw one, the whole of [figures.md](../figures.md) §10
applies to it.

The temptation peculiar to this genre is the textbook diagram everyone
in the field already knows. Redrawing it from a source is the same
violation as copying the source's figure, in different pixels. Draw what
this chapter's own example needs instead, and attribute in the prose,
never inside the figure, where the citation gate cannot see a key.

## 🔢 Mathematics: more of it than any other genre

A worked example is mostly quantities, so this genre has more of
[mathematics.md](../mathematics.md) §12 than any other: every quantity
in it, `` `k = 4` `` as much as a displayed derivation, is written the
way §12 says. A quantity left as a bare code span renders as typewriter
text beside the equation that defines it, which is the thing §12 exists
to stop.

It also has more numbered equations than any other genre, because it has
more derivations. §12's rules for choosing them apply unchanged. In
practice: a worked example that chains several displayed steps to a
result numbers only that result, the one the student is meant to cite
back to, most often from the chapter's closing summary or a later
example that reuses it. A standalone definition is numbered the same way
if the chapter names it again later; a quantity that appears once and is
never pointed back at stays unnumbered.

## 👓 The reread

Read the draft once as the student named in `scope.md` before presenting
it ([WRITING-STANDARDS.md](../../WRITING-STANDARDS.md) §6), not as
yourself. In a textbook chapter, check specifically for:

- a Before You Start that holds anything but Background and
  Learning Objectives, or a Background over 150 words or written as a
  list;
- a term that arrives before it is defined;
- a step in a worked example that skips its reasoning;
- a Check yourself wrong answer that nothing in its section rebuts;
- notation that changes meaning partway through the chapter.

This pass catches more real problems in a chapter than any other single
step.
