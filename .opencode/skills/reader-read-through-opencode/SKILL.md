---
name: reader-read-through-opencode
description: Has a separate agent read a draft in content/drafts/, or one section of it, as the reader on a reader card, and files what that reader cannot follow and which numbers, counts or statements look wrong -- checked by `python -m chitragupta.review reader`. Triggers when the user asks to read a draft as a card or as a kind of reader ("read chapter 5 as ece-me", "could a mechanical engineer follow this?", "do a read-through for my reader"), or when the webapp's Read as form asks. Never edits the draft. For comments, critique or a rewrite of one section, with no card named, use section-feedback-opencode; to make a change, or apply a finding, draft-reviser-opencode; to work the review agenda, agenda-reviser-opencode; to write or change a card, reader-card-writer-opencode. Never fabricates a citekey.
tags: [review, reader, profiles]
---

# reader-read-through-opencode

Paths are from the project root. Never edits the draft.

## 1. Settle what is read

- **The draft**, a file in `content/drafts/`; ask if you cannot tell.
- **The card.** `python -m chitragupta.profile card list` prints them. If
  the user named none, show the ones that fit and ask. If none fits, offer
  `reader-card-writer-opencode` and stop.
- **The part**: the whole draft, unless the user named a section.
- **Alone**: no, unless the user asks to read a chapter as if it stood by
  itself. Otherwise its reader has read the book's earlier chapters.

Several cards, or several sections, mean one reading each, one after the
other: all hand over in the same file.

## 2. Start one fresh subagent for the reading

This conversation never does the reading, however short the draft: it may
have written it. Start one `general` subagent with `task`, not a resumed
one, so that it sees nothing of this conversation. Send it this message,
filled in, and nothing else:

```text
Read `.claude/skills/reader-read-through/references/reading.md` and do what it says.
Draft: content/drafts/<topic>/<stem>.md
Scope: content/dossiers/<topic>/<stem>/scope.md
Card: <name>
Part: the whole draft
Alone: no
```

For a section, `Part` is its heading's title: `Part: 3.5 Marked reads`, or
`Part: Results, line 84` when two headings share it. Add no summary,
opinion, hint or history of the draft, no remark of the user's about it,
and nothing another card's reader found. Wait for it to finish.

If you cannot start one, say that a separate agent has to do the reading
and that none can start here. Give the user the message, filled in, to send
as the first one of a new conversation, and stop. Never read in its place.

## 3. Report what came back

The subagent returns what the command printed. If in doubt, run
`python -m chitragupta.review reader <draft>` alone. On a refusal, the line
"No reader.json was taken in", or a result without the card, say that no
reading was filed, and why. Report no counts: they are an older reading's.

Say, for each card:

- the count of wording findings and of corrections;
- each one left out, and why;
- each glossary line an earlier chapter lacks, a suggestion only;
- where the report is.

In the webapp the findings appear beside the draft, so stop there. In a
terminal, also list the card's open findings from the report, corrections
first, numbered in one run: the line, the id, the start of the quote, and
what to put instead. Say that a correction is a model's judgement, to be
checked before it is used.

## 4. Act only when asked

Change no text. When the user says "fix 2", hand that finding's quote and
its fix to `draft-reviser-opencode`, word for word: it edits, gates and logs. A
glossary line goes there too, for the earlier chapter it names.

To dismiss a finding, or to say that the reader knows a term, the user has
a button in the webapp, and in a terminal
`python -m chitragupta.review agenda <draft> --accept <id>` and
`python -m chitragupta.profile card knows <name> <term>`, for a card of
their own and not a sample. Both are the user's decisions.
