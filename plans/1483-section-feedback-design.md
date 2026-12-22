# Feedback on one section, as temporary margin comments

Status: **design, approved by the owner 2026-12-22.** Written 2026-12-22 for issue
[#1483](https://github.com/prasadtalasila/chitragupta/issues/1483) (CW-1), on
branch `1483-section-feedback` from `main` at 9.34.0. One PR, a MINOR bump.

**Written for** whoever plans and builds #1483. **Assumed:** margin cards
(`frontend/src/cards/`), the authorship journal (AUTHORSHIP.md), the command
policy (`chitragupta/core/policy/`) and the agent stream
(`chitragupta/webapp/agent/`).

## Why

Writers in Chakrabarty et al. (C&C '24, §6.1, §6.2) valued feedback most of all
the help they were given, and wanted it on one section, not the whole draft.
Here, critique asked of the agent lands in the Agent pane, away from the
sentences it is about.

**Goals.** Critique of one section, shown beside its sentences: questions,
notes and suggested rewrites. Accept or discard each in one click.

**Non-goals.** No threads or replies (#1484), no learning from decisions
(#1489), no whole-draft review, no cards in Read view.

**Anti-goals.** Never store a comment. Never change the draft unasked. Never
show a rewrite holding a citekey the section does not have, or any comment
holding one the ledger does not have. Never call a model
from `chitragupta/core/`.

## Decided by the owner, 2026-12-22

1. Comments are temporary, and a discarded one leaves no trace.
2. Comments are not stored.
3. Approach 1, below, chosen after comparing what each gives #1484 and #1489.

## Approaches considered

| How comments travel | Trade-off | |
| --- | --- | --- |
| **1. The agent hands them to a checking command, which prints them** | same checks in the terminal and the webapp; needs a file that lives for seconds | **chosen** |
| 2. The webapp reads the agent's reply | no file, but nothing checks citekeys in the terminal | |
| 3. A file kept until comments are discarded | survives a reload and allows commands by id, but is the storage the owner ruled out | |

#1484 needs a store for its threads. It can save what this command prints, so
the command, the cards and Accept carry over.

## What a person sees

**Webapp, Edit view.** A **Feedback…** button beside Save opens a small form: the
section, preset to the one holding the cursor, and an optional short prompt in
the person's own words, "What should it look for?". Left empty, the agent gives
general feedback. The form fills the agent box through `useFillPrompt`, and the
person reads it and presses Send. It is disabled while there are unsaved changes, with "Save
first", because the agent reads the file on disk.

The comments then appear as a new card type, **Feedback**:

```text
note      Repeats ¶1's 71% result. Cut it?          [Edit here] [Discard]
question  "Delta" is used before it is defined.     [Edit here] [Discard]
rewrite   "Threshold push matched that volume but…"
          → "Threshold push matched that volume, yet missed slow drift [@a]."
          Drops [@b].                      [Accept] [Edit here] [Discard]
                                                         [Discard all]
```

- **Accept** swaps the text in the unsaved buffer, as one line even where the
  draft was hard-wrapped. Nothing is written until
  Save, which gates the draft as today.
- **Edit here** selects the sentence. To change a rewrite, accept it, then type.
- **Discard** removes the card at once: no reason, no confirmation, no undo.
  **Discard all** clears the draft's comments.
- Filters: All, Questions, Notes, Rewrites.

Wireframes, drawn on the real webapp with the sample project:
[wireframes/proposals/section-feedback](https://github.com/prasadtalasila/chitragupta/tree/issue-assets/webapp-layout/wireframes/proposals/section-feedback).

**Terminal.** "Give me feedback on section 2" runs a new skill,
`section-feedback`. The optional prompt is said the same way: "…is the argument
clear to a second-year student?". The person sees the same comments as a numbered list, and
says "apply 2, drop the rest". The agent makes that edit through
`draft-reviser`'s loop, so it is gated, logged in `revisions.md` and credited to
the agent as any revision is.

## How long a comment lasts

A comment is held in the page's memory, per draft. It goes when it is
discarded, when its rewrite is accepted and saved, when a Save or a write by
anyone else leaves its sentence changed, or when the page reloads. While its
sentence has unsaved changes the card stays, dimmed as "edited".

It survives switching between Read and Edit view, a change elsewhere in the
draft, and an agent turn that leaves its sentence alone. New comments join those
already shown; an identical one is not added twice.

## The command

```text
review feedback <draft> [--json]
```

The agent first writes `feedback.json` in the draft's dossier with its file
tool, then runs the command. Text cannot go on the command line: the policy
denies an argument holding `\citep{key}`, and Codex and OpenCode refuse a pipe.

```json
{"section": "Transport", "line": 57, "comments": [
  {"kind": "note", "quote": "The exact sentence.", "text": "Repeats ¶1."},
  {"kind": "rewrite", "quote": "The exact sentence.", "text": "The new one."}]}
```

`section` is a heading's title and includes its subsections. `line` is needed
only when two headings share a title. A Markdown `#` title is not a section, as
in `draft diff`. A null `section` is the text before the first section, which is
where an introduction under the title sits, or the whole file when it has no
section.

The command reads the file and **deletes it whatever happens next**, so a
refused one is written again. Snapshots and exports skip the file, in case an
agent wrote it and stopped or the person denied the command; it then stays until
the next run.

**It refuses the whole file** when it is missing or malformed, names no such
section, or holds more than 20 comments or prints more than 12 KB. The agent
stream cuts a command's output at 16 KB.

**It drops one comment, says why, and prints the rest,** when:

- its quote is not in the section, or is found more than once in the draft.
  Runs of white space count as equal, so a hard-wrapped line still matches;
- its quote crosses a paragraph, or touches a heading, code block, table or
  displayed equation;
- it is a rewrite citing a key the section does not already cite;
- it names, in any kind of comment, a key that is not in the ledger. A note may
  name a ledger paper the section does not cite yet.

**It prints with a warning** a rewrite that drops a citation or holds a number
its section does not. A person judges those; the card shows the warning.

Each printed comment has an `id`, its `kind`, `text`, `warnings`, line, span and
`quote` as the draft spells it. The id hashes the kind, the quote and the text,
so the same comment has the same id wherever it is printed (R2). The payload
also has the draft's fingerprint and the `run`: the open run's id, harness and
session, or a new id when none is open.

The dropped comments go to the agent as notes, and never to a card.

It is a review **verb**, not an aid: it files no report, so it goes in `VERBS`
as `sources` does. It never appears in `review agenda`, and nothing repairs
from it unattended (R3).

## From the agent to the cards

The server, not the browser, recognises the command's result, checks that its
output is this payload, and publishes a new `feedback` event. The event names
the draft the command read, and the page shows its cards on that draft, whether
or not the draft is handed to the agent. A result it cannot read publishes
nothing, and the output is still in the Agent pane.

The event is **not** kept for replay. A replay after a reload would bring back
discarded comments. The cost: comments that arrive while the page is
disconnected are seen only in the Agent pane.

Positions come from the core, never from a text search in the browser. After a
load, a Save or a re-read, the page sends its comments' quotes to a read route,
which finds them in the text on disk with the command's own matcher. A comment
it cannot find once is dropped. Between those moments the editor's tracked spans
move the cards, and Accept is the `replaceClaim` that "Quote it" uses.

Asking for feedback does not hand the draft over, because that would give the
agent write access to the draft just to comment on it. Until it is handed over,
the person is asked twice: for the handoff file, then for the command. The form
says so.

## Who is credited

AUTHORSHIP.md says an accepted rewrite is the words of the run that wrote it.
It specifies two fields for this, `suggestion` and `accepted_by`, that no code
reads or writes yet, so this issue adds them.

1. The Save carries each accepted comment: `id`, `quote`, `text`, `run`.
2. `authorship.saved` keeps them in the waiting Save's file.
3. When that Save is recorded, each rewrite is replayed on the text before it
   and journalled as its run's step, with `suggestion` and `accepted_by`.
4. The difference from there to the saved text is the person's.

A rewrite is skipped, and its words are the person's, when its quote is not
found exactly once, or when the saved text still has the quote and not the
rewrite, as after an Undo. An accepted rewrite kept in an unsaved buffer keeps
its credit until it is saved. A waiting Save without the new field reads as
today.

In the terminal there is no accept command: the agent applies the rewrite, and
the run that applies it is credited.

Three passages of AUTHORSHIP.md change to match: the core holds the suggestion
(now the page holds it and the Save carries it), a CLI accept credited to the
run that wrote it, and a rewrite accepted days later from a store. The last two
stay for #1484, which will have a store.

## The skill

`section-feedback` reads the dossier's `scope.md` (for the reader) and
`steering.md`, then the section, and writes at most ten comments. It quotes
whole sentences, says what to do about each point, repeats no `draft style`
finding, and never edits the draft. The webapp's prompt names the skill, the
draft, the section and the person's prompt, if any. That prompt narrows what the
skill looks for; it never lets it edit the draft or cite a new paper.

It ships in every harness's skill folder. Its description must not take over
requests to revise a draft (`draft-reviser`) or to work the agenda
(`agenda-reviser`).

## What it touches

- **Core:** `chitragupta/core/review/` for the reader, the checks and the
  matcher; `authorship/_record.py` for the replay; the snapshot and export
  copies for the skipped file.
- **Policy:** a draft-bound tier-4 row beside `draft style dismiss`, and
  `feedback.json` in `FILE_TOOL_DOSSIER`. Test the write and the command under
  Claude Code, Codex, OpenCode and the webapp.
- **Webapp:** the `feedback` event, the route that finds quotes, the Save body,
  the card type and the form. The command is the agent's, so it takes an AGENT
  parity entry.
- **Size:** the page's first load is close to its 150 KB limit, so all but the
  event's handler belongs in the workspace chunk.
- **Docs:** CLI.md, AUTHORSHIP.md, DOSSIER.md, the webapp help, AGENTS.md's
  skill list, the README tables, the roadmap row, and INSPIRATION.md's credit to
  the paper.
- **Issue #1483:** its by-id apply and dismiss commands are replaced by asking
  the agent, because nothing is stored for a second command to read.

## Calls made here, open to correction

1. "Citekeys already in that section's dossier" means the keys the section
   cites now. A paper kept in the dossier but not cited there is refused.
2. A dropped citation or a new number is a warning, not a refusal.
3. A comment's quote must appear once in the draft.
4. A new skill, not a mode of `draft-reviser`, which exists to edit.
5. Discard has no undo.
6. Asking for feedback never hands the draft over by itself.
7. A note may name a ledger paper the section does not cite.

## Left to the builder

Module names, card layout, the form's look, the wording of refusals, and how
the server recognises the command's output on each harness.

## Success

- [ ] Section feedback from the webapp and the terminal, over one core.
- [ ] Comments sit beside their sentences and stay there through edits
      elsewhere, a Save and an agent turn.
- [ ] A rewrite with a citekey the section lacks, or any comment with one the
      ledger lacks, is never printed or shown.
- [ ] Cards appear whether or not the draft is handed to the agent.
- [ ] No comment is on disk after the command ends, nor in any snapshot or
      export; a discarded one does not return after a reload.
- [ ] `review authorship` credits an accepted rewrite to its run, and words
      typed over it to the person.
- [ ] 100 % line and branch coverage.
