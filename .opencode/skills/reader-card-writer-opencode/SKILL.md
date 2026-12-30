---
name: reader-card-writer-opencode
description: Writes or revises one reader card in content/profiles/readers/cards/ -- who a draft is written for, which terms that reader uses freely, which need a reminder and which an explanation -- from the user's description, a syllabus, a draft or the nearest sample, and checks it with `python -m chitragupta.profile card check`. Triggers when the user asks to make, write, extend or revise a reader card ("make a card for civil engineers", "add these terms to my card"), or when the webapp's New card form asks. Never edits the draft. To read a draft as a card's reader use reader-read-through-opencode; to re-target a draft at a different reader, corpus-reviser-opencode; for any other change to a draft, draft-reviser-opencode. Never writes a citekey.
tags: [reader, profiles, card]
---

# reader-card-writer-opencode

Paths are from the project root. Never edits the draft: a card is one
Markdown file, and the only file this skill writes.

## 1. Settle who the reader is

If the user has not said, ask in one message: what have they studied or
worked with, what do they want from the text, and is it for one draft or
several? Read what the user points at: a syllabus, or a draft and the
`scope.md` in its dossier.

`python -m chitragupta.profile card list` prints every card and whose it is.

- **To revise a card of the user's**, start from its present text. Keep
  every line they wrote unless they tell you otherwise.
- **For a new card**, start from the card they named, or the sample nearest
  to their reader. Give it a name no card has: lower-case letters, digits
  and single hyphens, at most 40 characters.
- **A sample is read-only.** To change one, write a new card, under a new
  name.

`python -m chitragupta.profile card show ece-me` prints a sample; copy its
layout.

## 2. Write the card

Write `content/profiles/readers/cards/<name>.md`: a `# Title` line, then
these headings and no other at that level.

| Heading | Holds |
| --- | --- |
| `## Reader` | a few lines: who they are, what they want, what loses them. Required |
| `## Use freely` | terms every such reader works with |
| `## Remind in one clause` | terms they have met and may have forgotten |
| `## Explain at first use` | terms new to them |
| `## Say which meaning is intended` | `- term: this meaning, or that one`, for a word they could take wrongly |
| `## Start from` | familiar cases an explanation can begin with |
| `## Wrong beliefs` | what such readers often have wrong |
| `## By chapter` | free text under a `###` for each chapter, for one book |

- At least one of the three term lists has a term. The other sections may
  be left out.
- One term is one bullet, never several on a line with commas. `###` may
  group the terms of a list.
- A term stands in one of the three lists only. For a card of mixed readers,
  *Use freely* holds only what every one of them works with, and *Explain*
  what is new to any of them.
- For a card written for one draft, go through that draft and place each
  technical term it uses, one an earlier chapter explains included: the
  read-through allows for those.
- When you doubt that they know a term, put it in the stricter list.
- Write no citekey and no instructions to a model.

## 3. Check it

Run `python -m chitragupta.profile card check <name>`. It prints each
problem with its line. Mend your own lines and run it again until it has
none. A problem in a line the user wrote: show it and ask first.

## 4. Say what you wrote

Give the path, the card it started from, the number of terms in each list,
and the terms you were least sure of, for the user to move. The card is
theirs to edit, in a text editor or the webapp. Mark nothing in the file as
proposed.

Copying, deleting, and `python -m chitragupta.profile card knows`, which
moves a term to *Use freely*, are the user's own commands. Then offer
`reader-read-through-opencode`, to read a draft with the card, and stop.
