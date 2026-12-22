---
name: section-feedback-opencode
description: Gives feedback on one section of an existing draft in content/drafts/, as questions, notes and suggested rewrites tied to its sentences -- reads the dossier's reader and steering, writes the comments to a handoff file, and runs `python -m chitragupta.review feedback`, which checks and prints them. Triggers when the user asks for feedback, critique or comments on a section ("give me feedback on section 2", "is the argument in the introduction clear?"), or when the webapp's Feedback form asks for it. Never edits the draft, and keeps no comment. To make a change, or to apply a suggested rewrite, use draft-reviser-opencode instead; to work the review agenda, agenda-reviser-opencode. Never fabricates a citekey.
tags: [review, feedback, critique]
---

# section-feedback-opencode

Critiques one section and hands over comments for a person to decide
on. Paths are from the project root.

## 1. Read before judging

Settle the draft and the one section. If the user named neither and you
cannot tell which, ask. For a whole draft, ask which section comes first.
Then read:

- `scope.md` in the draft's dossier, for the reader, what the draft
  covers and its glossary;
- `steering.md` there, for what the user has already ruled on;
- the section itself, and enough around it to know what the reader has
  met by then.

If the user said what to look for, the comments are about that. It is
never a reason to edit the draft or bring in a new paper.

## 2. Choose the comments

Write as that reader. Give the comments that matter most, ten at most and
fewer when fewer matter. Each is one of:

- `question`: something the reader would have to ask, such as a term used
  before it is defined or a step left out;
- `note`: what does not work and what to do about it, such as "Repeats
  the paragraph above. Cut it, or say what it adds.";
- `rewrite`: the words to put in a sentence's place, when showing is
  clearer than telling.

Every comment says what to do. Leave out praise, and what the prose check
already reports, such as a hedge or a spelling.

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

- `section` is the heading's title, without its `#` marks. Use null for
  the text above the first `##`. Add `"line": <n>`, the heading's line,
  when two headings share a title.
- `quote` is the whole sentence, copied exactly, citation included.

Then run it, with `--json`: the webapp reads the comments from that.

```bash
python -m chitragupta.review feedback content/drafts/<path> --json
```

The command deletes the file, checks every comment and lists under
`dropped` each one it left out and why. If it refused the file or dropped
everything, fix the cause, write the file again and run it once more.
Never show the user a comment it dropped. Done when `comments` is printed.

## 4. Say what came of it

In the webapp the comments appear beside the draft: give their count by
kind, say what was left out and why, and stop.

In a terminal, list `comments`, numbered: the line, the kind, the start of
the quote, the text in full and any `warnings`. Say the user can ask for
one to be applied by number. Nothing is saved, so the list in this
conversation is the only copy.

Either way, offer no rewrite of your own beside those: one that is not in
`comments` was never checked.

When the user then says "apply 2", hand that rewrite to `draft-reviser-opencode`,
word for word, as the change to make: it edits, gates and logs. Drop the
others when told to, and do not raise them again.
