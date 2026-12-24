# 💡 Design notes: why the book track works this way

Status: **explanation**, part of [Write a book](../WRITE-A-BOOK.md).

The reasoning behind the steps, for anyone about to change one. How to run
anything is on the step pages.

## 💡 Why an id is required on every heading

An id derived from the heading text would change the moment someone
rewords the heading, and every unit written against the old spelling would
silently become an orphan. In one chapter a person would notice, but not
across 300 pages. Cross-references resolve against the same ids, so they
have to outlive an edit to the words around them.

## 💡 Why sign-off is a sibling file

The digest goes in `signoff.md` because writing it into `spec.md` would
change the file it just measured. Twelve hex digits answer "is this the
same document?" on one line.

`signoff.md` carries **no timestamp**, so two sign-offs of an unchanged
outline are byte-identical and "did this change?" is a diff. Checks ask
only what was approved, never when.

## 💡 Why sign-off is recorded per chapter

`signoff.md` records the whole-file digest **and one digest per chapter**,
over that chapter's `###` heading and everything under it.

With a whole-file digest alone, any edit froze the book. On a
fifteen-chapter book, editing one character in one chapter's brief made
**every one of the 672 sections that outline declared** read
`signed_off: False`, and `accept` refused across the entire book, though
a book is revised chapter by chapter over weeks. Re-signing was worse:
it re-approves all fifteen chapters at once, so the record cannot tell
"a human read this" from "a human re-approved it while fixing something
else".

The digests are keyed by chapter **id**, not title, so a reworded heading
does not orphan the record of its own approval.

A chapter's place is checked apart from its digest. The part above it
(id, heading and brief) is compared with the signed copy,
`spec.signed.md`, and a chapter whose part changed cannot be accepted
until the outline is signed again. Folding the part into each chapter
digest would have done the same, but every chapter signed before it
would then read as changed, and every book would need signing again.
The book's `- solutions:` and `- author:` lines are in neither check:
no chapter's contract reads them.

**A `signoff.md` with no chapter lines falls back to the whole-book
digest.** Nothing adds them on a human's behalf, since that would invent
an approval. Re-run `spec sign` to record them.

## 💡 Why a chapter is the authored document

A chapter is one file; its sections are the headings inside it.

This gives `spec align` something to compare. With one file per section,
every file *is* a section, so what was written could not disagree with
what was approved. It also matches the real book,
`digital-twins-for-software-engineers`, which has one file per chapter and
was brought under the track by [retrofitting](RETROFIT.md).

**Alignment is scoped to chapters the outline describes at section
level**: two or more declared sections, or one whose title differs from
the chapter's own. Anything else reports "described at chapter level;
nothing to align", with no finding. The real book's outline declares
**4 sections against 161 authored headings** across its first four
chapters. Without the rule, `align` would put roughly 225 findings on a
book that is not wrong, and people turn such a check off.

## 💡 Structure and artifact are different units

`spec.md` declares **structure**: headings a human approves before any
prose exists. `unit accept` records an **artifact**: a file the citation
gate runs on, whose text is hashed and whose citekeys are extracted. A
heading has no existence of its own on disk. Alignment has content only
while the outline is finer than the file, so collapsing the two in either
direction leaves "did you write what you said you would?" with no possible
answer.

So the `unit` commands work on **acceptance units**
([which entries are units](CHAPTERS.md#-step-3b-generate-one-unit)). A
chapter with no sections is one by itself, so a preface or an appendix can
be accepted.

`chitragupta/core/review/_units.py` uses the word in a third sense: the
scale at which the multi-source rule binds, a paragraph for a thesis
chapter and a section for a textbook one. That unit measures evidence and
this one is a file, so the two are not expected to agree.

## ✅ What `status`'s exit code is, and is not

`spec status` and `unit status` exit non-zero on an outline nobody has
signed or a unit nobody has accepted. That exit code is not a gate.

[ARCHITECTURE.md](../ARCHITECTURE.md)'s "Layer 4" draws the line by **what
a check is measured against**: the citation gate is measured against the
ledger, which is ground truth. These two read back a record of a
*person's decision* and report it. They judge no draft's content, refuse
no write and block no draft: `chitragupta draft gate` remains the only
gate, and `.claude/hooks/citation_gate_hook.py` the only automatic
refusal.

The exit code lets a skill ask the question without parsing prose. On a
non-zero exit the skill stops and asks you to approve the outline first,
and that is the human gate.

## 🔒 What the input digest covers, and what it must not

`input_digest` is what makes an unchanged unit free to re-run. It covers
the unit's id, title and brief, the ids of the part and chapter above it,
the sorted set of sources, and a `registries:` field that is always empty
([why](#-why-a-registry-excerpt-is-not-hashed-into-a-units-contract)).
It leaves out:

- **The unit's own prose.** A digest that moved with the output could not
  answer "does this unit need regenerating?".
- **The sign-off state and the draft's path.** Neither changes what should
  be written.
- **The order and repetition of the sources.** A unit grounded in the same
  papers hashes the same.
- **The sections of a chapter that is itself the unit.** Their titles and
  briefs move the chapter's sign-off digest, not this one. `unit status`
  compares the titles with the chapter's headings instead, by the check
  `accept` runs, so a chapter is stale exactly when `accept` would refuse
  it for its sections.

Each part is labelled before hashing (`sources:`, `registries:`), so a
citekey and a registry line cannot collide into the same text.

## 💡 Why `registry check` exits 0, when the two `status` commands do not

The two `status` commands report whether a **human decided** something.
`registry check` reports a **machine's reading of prose**: which sentences
it thinks match, which reference it thinks dangles. However mechanical
the arithmetic, that is a judgement, so it counts as evidence and never as
a verdict.
[ARCHITECTURE.md](../ARCHITECTURE.md)'s "Layer 4" says such a check
"reports and never blocks, **whichever layer it lives in**", and that a
harness may guarantee that it runs and is seen, "never that they were
obeyed".

No flag changes this: DEVELOPER-AGENTS.md bars promoting a new check into
a gate. `registry build --glossary` exiting 1 is not such a flag: it is a
build declining to write a page with terms missing from it
([the pages](REGISTRIES.md#-the-glossary-and-the-list-of-symbols)).

The guarantee is that it runs: `draft book assemble` prints every finding
before it composes, ahead of the human sign-off in step 8. A caller can
ignore an exit code, but it cannot give that sign-off.

## 🚫 What the registries cannot see

- **Contradiction.** Duplicate claims are decidable and flagged. Two
  chapters asserting opposite things are not, and nothing here claims to
  detect them. The final human sign-off covers that.
- **A definition that does not use the bullet shape** is not registered.
- **Consistent use.** A term is checked for being *defined* once, not for
  being used later the way the definition meant.

## 💡 Why a registry excerpt is not hashed into a unit's contract

`registry excerpt <book> <unit-id>` prints what the *other* accepted units
settled: their terminology and symbols, and the ids a unit may point at.

A registry grows with every acceptance, so hashing it in would mark every
later unit stale each time an earlier one was accepted, and an unchanged
unit would no longer cost nothing to re-run. The excerpt is given at
generation time instead, and `registry check` catches inconsistency
afterwards over the whole book. `registries` stays in the contract, empty
and labelled, for a caller that does want to pin one.
