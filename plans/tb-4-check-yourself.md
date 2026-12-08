# TB-4: Check yourself blocks in textbook chapters

Status: **built, in review.** Written 2026-12-08, for
[issue 1132](https://github.com/prasadtalasila/chitragupta/issues/1132),
part of [epic 1128](https://github.com/prasadtalasila/chitragupta/issues/1128).

**Written for** whoever builds TB-4. **It assumes**
`.claude/skills/textbook-chapter-writer/SKILL.md` and its
`references/textbook.md`, [tb-11-solutions-policy-and-apparatus.md](tb-11-solutions-policy-and-apparatus.md)
for the apparatus check this joins, and [SOUL.md](../SOUL.md) for why a
`draft style` finding reports and never blocks.

## Why

A student reading a chapter alone finds out they misread section 2 only
at exercise 7. Wilson (*Teaching Tech Together*, "Mental Models and
Formative Assessment") asks for a check every 10-15 minutes whose wrong
answers each have diagnostic power; the Carpentries (*Lesson Development
Training*, "Designing Exercises") ask for one every 15-20 minutes. A short
multiple-choice question closing each section that introduces a new idea,
with the answer straight after it, tells the reader which passage to
reread before moving on.

## Decisions the owner made (2026-12-07/08)

1. **No misconceptions list.** TB-3 (#1131) was closed as not planned,
   and with it the `## Expected misconceptions` table in `scope.md`. The
   owner confirmed the list alone is not wanted either. `scope.md` is
   unchanged by this work.
2. **Wrong answers are anchored in the section's own text.** A wrong
   answer is allowed only if a sentence in the same `##` section rebuts
   it. Its explanation in the answer names the passage to reread by what
   it is ("the data-flow figure's caption", "the second worked example"),
   because rendered paragraphs carry no numbers. Never a joke option.
3. **Where a block goes:** closing each `##` section in which a term from
   `scope.md`'s `## Glossary` appears for the first time in the chapter's
   body. *(My call, 2026-12-08:)* the apparatus sections do not count, as
   they neither carry a block nor "introduce" a term: Before You Start
   (Background, Learning objectives), Summary, Exercises, Glossary and
   References. A term first met in Background is first counted at the
   next body section that uses it.
4. **Shape:** one question, one right answer, two or three wrong ones,
   labelled (a), (b), (c) and an optional (d); then *Answer: (x).* with one explanation
   per wrong answer, immediately after the options (not in Solutions and
   hints: the reader has no later moment to be told).
5. **It renders as a boxed callout** (owner chose this over a plain bold
   paragraph after seeing both in rendered markdown and PDF). Source form:

   ```markdown
   ::: {.check}
   **Check yourself.** Two systems watch the same pump. ... Which is the digital twin?

   (a) A: forty sensors and a faithful replica is more of a twin.

   (b) B: both arrows are automated.

   (c) Neither, until A's model is at least as good as B's control.

   *Answer: (b).* B closes both arrows without a person. (a) ranks by
   sophistication, the axis the data-flow figure deliberately leaves out;
   reread the figure's caption. (c) smuggles a fidelity question into a
   classification question; reread the paragraph after the figure.
   :::
   ```

   In the PDF it is a thin-framed, lightly shaded box that may break
   across pages (`tcolorbox`, `breakable`).
6. **`SectionNoCheck`** is an advisory in `draft style`, never a gate.
7. **The box is drawn in LaTeX-bound output only** (PDF, `.tex`, the
   book). The md-to-md render copies the fenced div through unchanged, so
   on GitHub it reads as ordinary paragraphs with `:::` lines around them.
   Rewriting it as a GitHub alert (`> [!TIP]`) was mocked up and declined
   (2026-12-08): the student reads the PDF or the book, and an alert's
   title cannot say "Check yourself". The webapp needs nothing: it shows
   a draft's source in its editor and opens the PDF output.
8. **Options are separated by blank lines, and the box takes the figure
   accent** (2026-12-08, after side-by-side renders). Blank lines keep
   the PDF list tight and give one option per line on GitHub and in the
   webapp's Read view. The box is framed in the figure style's `cgAccent`
   through one macro, `\cgcheckcolors`, and reuses a tcolorbox the book
   preamble already loads. No skill-bench run for this change.

## Goals, non-goals, anti-goals

- **Goals:** a skill step and reference file that produce the block; a
  boxed render in a standalone PDF/tex and in an assembled book; the
  `SectionNoCheck` advisory.
- **Non-goals:** any `scope.md` or dossier field; reordering the drafting
  steps; a box in the `.md` render or the webapp (decision 7); thesis,
  survey or tutorial genres.
- **Anti-goals:** a check that blocks the gate; a citekey anywhere in a
  block (a block cites nothing); a wrong answer the section never
  rebuts; a "trick" or joke option.

## Approaches considered

| Approach | Trade-off | Outcome |
| --- | --- | --- |
| Plain bold lead-in, ordinary paragraphs | No render work, looks the same in every viewer; but the block's end is hard to see when skimming | Not chosen |
| **Boxed callout from a fenced div** | Reads as a textbook element; needs a filter, a LaTeX environment and book support; the `:::` lines stay visible wherever pandoc does not run, which includes chitragupta's own md-to-md render (`render_output/__init__.py`) | **Chosen** |

For where wrong answers come from: a `scope.md` misconceptions list was
refused (decision 1); leaving it to the agent's judgement with no anchor
was rejected because nothing could ever check it. The in-section anchor
(decision 2) is what remains.

## Constraints from the code as it stands

- **Filters:** pandoc Lua filters live in `assets/pandoc/` with a small
  Python helper each that returns their argv
  (`render_output/_unit_labels.py`, `_index_terms.py`), wired into
  `render_output/_pandoc.py`.
- **Preamble pieces:** `assets/latex/chitragupta-floats.tex` shows the
  pattern for a LaTeX definition: a standalone render gets it by
  `--include-in-header`; a fragment that needs it gets a copy beside it
  (`render_output/_floats.py`); `book-assembler`'s
  `assets/book-skeleton.tex` `\input`s it, documented in
  `references/latex-conventions.md`.
- **Style findings:** each `style_*.py` exposes `findings(draft)` and a
  `RULES` dict, and is listed in `style_rules.py`. `style_key_terms.py`
  splits a draft at every heading level (`#{2,6}`) and reads `key_terms`,
  not the glossary, so a `##`-level split that keeps `###` subsections
  inside its section is new code; only its `_uses` matcher is reusable.
  `dossier.glossary_terms(draft)` returns the glossary.
- **Textbook-only:** `apparatus.is_textbook(draft)` says whether a draft is
  a Markdown textbook chapter. The skill writes Markdown only.
- **TB-11 hook:** `registry/_apparatus.py`'s `REQUIRED` carries the
  comment "Self-checks join this when their block has a fixed shape."
  `apparatus.pieces()` detects headings, and its message says "heading",
  so joining it is a new detector, not one entry (see What gets built, 6).
- **No `tcolorbox` yet:** nothing in the repository loads it, so
  `chitragupta-check.tex` loads it itself.
- **Skill edits are benched:** the owner's standing rule is to measure a
  skill edit with `skill-bench` before merging (Claude Code, 3 runs before
  and 3 after).

## What gets built

1. **Reference file** `.claude/skills/textbook-chapter-writer/references/check-yourself.md`:
   the block's source form (decision 5), the placement rule (3), the
   shape (4), the wrong-answer rule (2) with one good and one bad example
   each, and the two sources credited.
2. **Skill step** in `SKILL.md`, inserted after the figure step (step 7)
   so a block can point at a figure that exists; the existing steps keep
   their order and are renumbered. Write a block closing each section
   that introduces a glossary term, reading the reference file first.
   Done when every such section ends in one, or the agent has said why a
   section has none.
3. **Render:** `assets/pandoc/check_blocks.lua` turns a `check` div into a
   `checkbox` environment for LaTeX-bound output and leaves other writers
   alone; `assets/latex/chitragupta-check.tex` defines the environment;
   both wired the way `_floats.py` is (header for a standalone render,
   copy beside a fragment that has a block).
4. **Book:** `book-skeleton.tex` gains `\input{chitragupta-check}`, and
   `latex-conventions.md` says when it is needed.
5. **`SectionNoCheck`** (`style_check_blocks.py`, rule id
   `section-no-check`, Vale-style name `chitragupta.SectionNoCheck`):
   textbook chapters only; one finding per `##` section in which a
   glossary term first appears and which has no `check` div. No glossary
   means no findings. Its `repair` text points at the reference file.
6. **TB-11 (my call, 2026-12-08): not joined.** `SectionNoCheck`
   already reports per section; a book-level "every chapter has one"
   would flag a chapter with no glossary that the style rule passes.
   Replace the comment on `REQUIRED` with one line saying self-checks are
   reported by `draft style`, not here.
7. **Docs:** the textbook genre page
   (`docs/writing-standards/genres/textbook-chapter.md`) gains the block
   in its apparatus; `docs/WRITE-A-TEXTBOOK-CHAPTER.md` is left alone.

## Left to the builder

- Exact colours and padding of the box (the mockup used a thin dark-blue
  frame on a pale blue fill); it must stay legible in greyscale print.
- Whether the lead-in and the answer label are emitted by the filter or
  left as the author wrote them (the source must still read correctly
  without the filter).
- How first appearance of a glossary term is matched (case, plural,
  acronym in brackets), reusing `style_key_terms._uses` where it fits.
- Test fixtures, and which existing sample draft (if any) gains a block
  (`docs/examples/sample-project/.../staleness-chapter.md` has a plain
  `**Check yourself:**` paragraph that could become the first boxed one).
- *(My call, 2026-12-08:)* a citekey inside a block is ruled out by the
  reference file only; no new check enforces it.
