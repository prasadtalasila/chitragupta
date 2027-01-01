---
name: section-feedback-opencode
description: Gives feedback on one section of an existing draft in content/drafts/, as questions, notes and suggested rewrites tied to its sentences, or suggests new words for one passage -- written for the dossier's reader and checked by `python -m chitragupta.review feedback`. Triggers when the user asks for feedback, critique or comments on a section ("give me feedback on section 2"), asks to see one passage rewritten ("tighten this sentence", "ground this claim"), or when the webapp's Feedback form asks. Never edits the draft, and keeps no comment. To make a change or apply a rewrite, use draft-reviser-opencode; to work the review agenda, agenda-reviser-opencode; for a named reader, reader-read-through-opencode. Never fabricates a citekey.
tags: [review, feedback, critique]
---

# section-feedback-opencode

Paths are from the project root.

## 1. Read before judging

Settle the draft and the one section; ask if you cannot tell. For a whole
draft, ask which section comes first. Then read:

- `scope.md` in the draft's dossier: the reader, what it covers and its
  glossary;
- `.claude/skills-common/references/writing-for-a-card.md`, if `scope.md`
  has a `- card:` line;
- `steering.md` there: what the user has already ruled on;
- the section, and enough around it to know what the reader has met.

If the user said what to look for, the comments are about that. It is
never a reason to edit the draft or bring in a new paper.

## 2. Choose the comments

Write as that reader. Give the comments that matter most, ten at most.
Each is one of:

- `question`: something the reader would have to ask;
- `note`: what does not work and what to do about it;
- `rewrite`: the words to put in a sentence's place, when showing is
  clearer than telling.

Every comment says what to do. Leave out praise, and what the prose check
already reports.

A rewrite keeps each claim, number and citation it replaces, and cites
only what the section already cites. If the point needs another paper, say
so in a note, naming it only if it is in the ledger. Never write a citekey
you have not seen there.

## 3. Hand them over

Write `feedback.json` in the draft's dossier folder,
`content/dossiers/<topic>/<stem>/`:

```json
{"section": "2. Keeping the twin true",
 "comments": [
   {"kind": "note", "quote": "The exact sentence.", "text": "Say when."}]}
```

- `section` is the heading's title, without its `#` marks, or null for
  the text above the first `##`. Add `"line": <n>`, the heading's line,
  when two headings share a title.
- `quote` is the whole sentence, copied exactly, citation included.

Then run it, with `--json`: the webapp reads the comments from that.

```bash
python -m chitragupta.review feedback content/drafts/<path> --json
```

It deletes the file and lists under `dropped` each comment it left out and
why. If it refused the file or dropped everything, fix the cause, write the
file again and run it once more. Never show the user a dropped comment.
Done when `comments` is printed.

## 4. Say what came of it

In the webapp the comments appear beside the draft: give their count by
kind, what was left out and why, and stop.

In a terminal, list `comments`, numbered: the line, the kind, the start of
the quote, the text in full and any `warnings`. No other copy is kept.

Offer no rewrite outside `comments`: it was never checked.

When the user says "apply 2", hand that rewrite to `draft-reviser-opencode`, word
for word: it edits, gates and logs. Drop the others when told to, and do
not raise them again.

## 5. Rewriting one passage

In the webapp, say that selecting the words in Edit offers this in one
click. In a terminal:

1. Take the action's instruction from
   `python -m chitragupta.draft actions list`, or the user's own words.
2. Hand over one `rewrite`, as in step 3. For "Add citation", cite a paper
   `evidence.md` keeps and add `--ground`; if none supports the claim, say
   so and write nothing.
3. Show it, and hand over an accepted one as step 4 says. A follow-up is
   a new `rewrite`.
