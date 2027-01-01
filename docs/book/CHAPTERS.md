# ✏ Write and accept the chapters

Status: **tutorial**, steps 3, 3b and 4 of [Write a book](../WRITE-A-BOOK.md).

You need a signed outline ([step 2](SIGN-OFF.md)). How each genre drafts
a chapter is in that genre's own tutorial, linked in step 3.

## ▶ Step 3: hand each chapter to its author

The outline owns the book's structure; the genre skills own its content.
`spec seed` hands the structure over:

```bash
chitragupta draft spec seed content/drafts/twins --genre textbook-chapter
```

```text
  ch-what                  What a twin is, and is not
    added: The model half
    added: The data half
  ch-fidelity              Choosing fidelity
    added: Fidelity against a decision
    added: When more fidelity makes things worse
```

For each chapter with sections, it creates the chapter's dossier if
there is none and writes the section names into its `outline.md`, as bare
`##` headings. `ch-cost` and `ch-sync` declare no sections, so they get
nothing; each is still written, as one file named for the chapter's id.

- It refuses an unsigned outline, whose section names would look decided.
- It never rewrites a heading, so run it again when the outline gains a
  section. `--dry-run` says what it would add.
- `--genre` is for the dossiers it creates. For a chapter of another
  genre, run `chitragupta draft dossier init <chapter> --genre <genre>`
  first: a genre already recorded stays.

**Filling the headings in is the chapter author's job**, in the same
[`outline.md`](../DOSSIER.md) every genre uses: `brief:` (steering, never
printed), `claim:` (your prose, grounded or reported back) and
`queries:` (run verbatim). Until then `dossier outline <draft> --check`
reports each heading as "nothing declared". Each chapter also gets its
own `scope.md`: the reader, what the chapter covers, what it leaves to
another, and the glossary.

Fill in the glossary most carefully. Chapter authors working in parallel
define the same term three ways unless each `scope.md` pins it, and
step 5's terminology registry reports it when they do.

Each genre's tutorial has the field-by-field walk-through and a filled-in
example:

| Chapter is | Follow |
| --- | --- |
| teaching material, worked examples, exercises | [WRITE-A-TEXTBOOK-CHAPTER.md](../WRITE-A-TEXTBOOK-CHAPTER.md) |
| a hands-on lab the reader follows at a keyboard | [WRITE-A-TUTORIAL.md](../WRITE-A-TUTORIAL.md) |
| a literature map or state-of-the-art chapter | [WRITE-A-SURVEY.md](../WRITE-A-SURVEY.md) |
| an RQ-driven argument | [WRITE-A-THESIS-CHAPTER.md](../WRITE-A-THESIS-CHAPTER.md) |
| a multi-perspective, contradiction-mapped report | [WRITE-A-DEEP-RESEARCH-REPORT.md](../WRITE-A-DEEP-RESEARCH-REPORT.md) |

A book may mix them.

## ▶ Step 3b: generate one unit

A **unit** is one file you write and accept, and in most books that is a
chapter:

| The outline says | The unit is | Its file |
| --- | --- | --- |
| a chapter with two or more sections, or one section titled differently from the chapter | the chapter | `<chapter-id>.md` |
| a chapter with exactly one section carrying the chapter's own title (a [retrofitted](RETROFIT.md) book) | that section | `<section-id>.md` |
| a chapter with no sections (`ch-cost`, a preface, an appendix) | the chapter | `<chapter-id>.md` |
| a [generated page](BACK-MATTER.md#-generated-pages), such as `{#glossary}` | none: made at assembly | none |
| a part (`{#front}` and `{#back}` included) | none | none |

A thesis chapter's file ends in `.tex` instead. Ask for the unit's
contract, which is what it is written *from*:

```bash
chitragupta draft unit contract content/drafts/twins ch-what --source sample_dt_overview_2024
chitragupta draft unit contract content/drafts/twins ch-what --json   # for a skill
```

```text
# What a twin is, and is not
- unit: ch-what
- in: Part I: Foundations
- draft: content/drafts/twins/ch-what.md
- sources: sample_dt_overview_2024
- input digest: 6308a33dca71
- outline: signed off

Establish the vocabulary the rest of the book leans on, and settle the
twin/shadow distinction early -- later chapters assume it. Must not
drift into architecture; that is Part II's job.
```

It holds the unit's title, its brief, the part above it, and the papers
it is grounded in. `--source` is repeatable. All of these go into the
input digest, so a unit grounded in other papers is a different unit to
write; [what the digest leaves out](DESIGN-NOTES.md#-what-the-input-digest-covers-and-what-it-must-not).
Asking for a part, or for a section inside a chapter that is itself the
unit, is refused with the list of units that do exist.

Then write the unit. A genre skill drafts it from the contract and saves
it at the `draft:` path. Once other units are accepted, hand the skill
what they settled too:

```bash
chitragupta draft registry excerpt content/drafts/twins ch-what
```

**Not every unit goes through a skill.** A preface or an "about the
author" page is in your own voice, so you write it by hand, and accept it
like a chapter ([front matter](FRONT-MATTER.md#-the-preface)).

## ▶ Step 4: accept the unit

First check that what was written still matches what you approved:

```bash
chitragupta draft spec align content/drafts/twins
```

```text
content/specs/twins/spec.md: Composable Twins
  ch-what                  What a twin is, and is not
    renamed: The data half -> The data half, revisited
  ch-cost                  What a twin costs
    described at chapter level; nothing to align.
  ch-fidelity              Choosing fidelity
    not written yet: content/drafts/twins/ch-fidelity.md
  ch-sync                  Keeping it in step
    described at chapter level; nothing to align.
```

It compares the sections the outline declares with the chapter's `##`
headings, and reports a declared section **not authored**, an authored
one **not declared**, a **renamed** heading, and sections **out of
order**. Numbering and a `{#id}` are ignored: `3.1 The model half`,
`The model half {#sec-model}` and `The model half` are the same section.
It changes nothing, and exits 1 on any finding.

**Every `##` heading counts**, so a textbook chapter's Learning
Objectives, Summary and Exercises are "not declared" until the outline
has them. Declare them, or give the chapter no sections in the outline.

Other chapters can link to a section by its outline id, as in
`[the data half](#sec-data)`. The chapter needs no `{#id}` for that:
[the assembly adds the label](ASSEMBLE.md#-step-6-assemble-the-book).

A chapter the outline gives no sections is not compared
([why](DESIGN-NOTES.md#-why-a-chapter-is-the-authored-document)).

```bash
chitragupta draft unit accept content/drafts/twins ch-what --source sample_dt_overview_2024
```

```text
OK    content/drafts/twins/ch-what.md: 2 citation(s), all verified against the ledger.
Accepted ch-what at input digest 6308a33dca71.
Wrote content/specs/twins/units/ch-what.json.
```

`accept` refuses six ways, checked in this order:

1. **The unit's chapter is not signed off**, or [its part
   changed](SIGN-OFF.md) since. Only its own chapter and part count,
   so revising chapter 7 does not stop you accepting one in chapter 3.
2. **The chapter does not match the outline**, as `spec align` reports.
   The record says a human approved this prose against that outline.
3. **There is no draft.**
4. **The draft is a [skeleton](../DOSSIER.md#-the-stage-of-a-draft)** whose
   prose is not written yet.
5. **A `--source` is not in the ledger**, or its PDF never parsed. The
   record keeps the claim that the unit is grounded in that paper, so it
   is held to [CLAUDE.md](../../CLAUDE.md)'s one rule.
6. **The citation gate refuses the draft.** This is the project's one
   gate, `chitragupta draft gate`, run on the text that is recorded.

The record holds the input digest, the sources, the citekeys the unit
cites and a digest of its prose. It has **no timestamp**, so accepting
an unchanged unit twice gives the same bytes.

`accept-many` accepts several units at once, as the webapp's **Accept
selected** does:

```bash
chitragupta draft unit accept-many content/drafts/twins ch-what ch-cost
```

Each unit keeps the sources already recorded with it, and a first
acceptance records none, so give those to `accept` with `--source`. A
unit that is refused is reported and left as it was while the others go
on, and the exit status is then 1. Only a person may run it: an agent
accepts one unit at a time.

Repeat steps 3b and 4 per unit. `unit status` is the board:

```bash
chitragupta draft unit status content/drafts/twins
```

```text
  ch-what                  accepted                               dossier: agrees
  ch-cost                  unwritten                              dossier: no dossier
  ch-fidelity              stale: draft changed since accepted    dossier: disagrees
  ch-sync                  unwritten                              dossier: no dossier

  1 of 4 unit(s) accepted and current.
```

| State | Means |
| --- | --- |
| `unwritten` | no draft on disk |
| `drafted` | prose exists, nobody accepted it (or its record cannot be read) |
| `accepted` | the record matches both the contract and the prose |
| `stale: inputs changed` | the unit's title or brief changed in the outline, or it moved to another part, or its chapter's sections no longer match its headings |
| `stale: draft changed since accepted` | the prose changed after acceptance |

It exits 0 only when every unit is accepted and current. A section
added, dropped, renamed or moved in the outline makes its chapter stale,
as `accept` would now refuse it; `spec align` lists what moved. A
reworded section brief does not.

The `dossier:` column answers another question, whether the prose changed
since the [dossier was stamped](../DOSSIER.md): `agrees`, `disagrees`,
`not stamped`, `stamped, no draft` or `no dossier`. It is reported and
never enforced.

A record whose unit has left the outline is listed below the summary and
not deleted ([what a removal leaves](CHANGING-THE-OUTLINE.md#-what-a-removal-leaves-behind)).

**Moving a section between chapters.** `draft carry`, or the webapp's
Carry dialog, moves or copies a section into or out of a chapter, and
shows first what that does to the book
([CARRY-TEXT.md](../CARRY-TEXT.md#-carrying-into-and-out-of-a-book-chapter)).

Next: [build the registries](REGISTRIES.md).
