# Check yourself blocks

A student reading alone finds out they misread a section only when an
exercise at the end goes wrong. A short check closing the section, with
its answer straight after it, tells them which passage to reread before
they move on.

## Where a block goes

One block closes each `##` section in which a term from `scope.md`'s
`## Glossary` appears for the first time in the chapter. It goes at the
end of the section, after any `###` subsections. Before You Start
(Background, Learning Objectives), Summary, Exercises, Glossary and
References never carry one, and a term first met there counts from the
next body section that uses it. A section that introduces a term but
needs no check (it only names the term ahead of a later section, say)
gets none; say why in chat.

## The shape

```markdown
::: {.check}
**Check yourself.** Two systems watch the same pump. System A is a
photorealistic replica fed by forty sensors; an engineer adjusts the
pump by hand. System B is a two-line model fed by one probe; it writes
a speed limit to the pump's drive on its own. Which is the digital twin?

(a) A: forty sensors and a faithful replica is more of a twin.

(b) B: both arrows are automated.

(c) Neither, until A's model is at least as good as B's control.

*Answer: (b).* B closes both arrows without a person. (a) ranks by
sophistication, the axis the data-flow figure deliberately leaves out;
reread the figure's caption. (c) smuggles a fidelity question into a
classification question; reread the paragraph after the figure.
:::
```

- The div opens with `::: {.check}` and closes with `:::`, each on a
  line of its own. A PDF, `.tex` or book render draws it as a box; the
  Markdown keeps it as written.
- The question opens with **Check yourself.** in bold.
- One right answer and two or three wrong ones, labelled (a), (b), (c),
  (d), one per paragraph with a blank line between options. The PDF
  still sets them as one tight list, and GitHub and the webapp's Read
  view show one option per line; without the blank line they run
  together there. No backslash at the end of a line: it prints.
- The answer follows at once, opening *Answer: (x).*, then one
  sentence per wrong answer saying why it is wrong and what to reread.
  Not in Solutions and hints: the reader has no later moment to be told.
- The block cites nothing: no `[@citekey]` inside it.

## The wrong answers

Each wrong answer must be wrong for a reason the section has just dealt
with: it is rebutted by a sentence in the same section, and its
explanation names that passage by what it is ("the data-flow figure's
caption", "the second worked example"), since a rendered paragraph has
no number. A wrong answer is never a joke or a throwaway: a student who
picks it should learn which idea they have not yet got.

- Good: "(a) ranks by sophistication, the axis the data-flow figure
  deliberately leaves out". The section said the figure leaves
  fidelity out, so a reader who picks (a) rereads that caption.
- Bad: "(d) A pump cannot have a twin." Nothing in the section deals
  with it, so it diagnoses nothing.

## Sources

Greg Wilson, *Teaching Tech Together*, "Mental Models and Formative
Assessment": a check every 10-15 minutes, each wrong answer a plausible
distractor with diagnostic power. The Carpentries, *Lesson Development
Training*, "Designing Exercises": a formative check every 15-20 minutes
of teaching.
