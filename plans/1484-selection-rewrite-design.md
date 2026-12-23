# Rewrite a selection, refined in a temporary thread

Status: **design, approved by the owner 2026-12-23.** Written 2026-12-23 for issue
[#1484](https://github.com/prasadtalasila/chitragupta/issues/1484) (CW-2), on
branch `1484-selection-rewrite` from `main` at 9.39.0. One PR, a MINOR bump.

**Written for** whoever plans and builds #1484. **Assumed:** section feedback
([1483-section-feedback-design.md](1483-section-feedback-design.md)), the Query
page's summary (`chitragupta/webapp/agent/_summary.py`), the authorship journal
([AUTHORSHIP.md](../docs/AUTHORSHIP.md)) and the bar a selection opens
(`frontend/src/carry/SelectionBar.vue`).

## Why

In Chakrabarty et al. (C&C '24, §5.3), nine of the ten outputs writers kept most
were rewrites of text they had selected. Writers refined them in follow-ups
(Table 11) and turned the templates into their own (Table 5). Here, a scoped
change means describing the place to `draft-reviser` in words.

**Goals.** Select words, run Tighten, Clarify, Ground it or an instruction of
your own, refine the reply, accept it. Save an instruction as your own action.

**Non-goals.** No Elaborate action. No rewriting in Read view. No rewriting
across paragraphs. No learning from decisions (#1489).

**Anti-goals.** The draft never changes before Accept, nor the file before
Save. No reply is written to a file unless it is accepted. No rewrite citing a
paper it may not cite is shown. Nothing in `chitragupta/core/` calls a model.

## Decided by the owner, 2026-12-23

1. A thread is temporary. The page holds it and a reload ends it.
2. The actions join the bar that already offers Copy to… and Move to….
3. One click sends the request. The prompt box is not involved.
4. The server reads the agent's reply. The agent writes no file and runs no
   command.
5. LaTeX drafts are included.

## Approaches considered

| How the reply travels | Trade-off | |
| --- | --- | --- |
| **1. The server sends the prompt and reads the reply** | no approval prompt, no file, short rounds; a badly formed reply has to be asked for again | **chosen** |
| 2. #1483's `feedback.json` and `review feedback` | built already; two prompts a round until the draft is handed over | |
| 3. The agent edits the draft, Reject reverts | little new code; changes the file before Accept | |

Where the actions appear: the existing bar was chosen over a floating bar, the
row beside Feedback…, and a margin card. Each of those adds a second selection
UI. Wireframes: <https://claude.ai/artifact/CK2HCiZbD4AeBexBY3n5Ev>, private to
the owner. The builder copies them to the `issue-assets/webapp-layout` branch,
as #1483's were.

## What a person sees

```text
31 words (Tighten) (Clarify) (Ground it) (My actions ▾) (Ask for…) (✎) │ 1 block selected (Copy to…) (Move to…)
```

- **My actions** appears once there is a saved one. **Ask for…** opens a small
  form: the instruction, and a tick box that saves it under a name. **✎** opens
  the list of actions to edit.
- The actions are replaced by a reason, and Copy and Move still work, when:
  - the selection crosses a paragraph, or touches a heading, table, equation or
    code: "Select words within one paragraph";
  - the editor has unsaved changes: "Save first: the agent reads the saved file";
  - the agent is busy or not ready: "The agent is working".
- In Read view the bar is as it is today.
- **LaTeX drafts** are included: the bar
  does not open for a `.tex` draft today, because Copy and Move read Markdown
  only. It opens there with the rewrite actions alone.

Clicking an action clears the selection and opens a **Rewrite** card beside the
text, a new card type:

```text
REWRITE  Tighten
Now        "Comparing periodic pull, threshold push and…"
           Tighten                                   ← what was asked
Suggested  "Across nine simulated production cells…"   31 → 23 words
(Accept) (Again) (Reject)
[ Refine it… ] (Send)
```

- While the agent writes, the card says so and offers **Stop**.
- **Again** asks for a different wording. **Send** refines the latest reply.
  Earlier replies fold into one line each. Only the latest can be accepted.
- **Accept** puts the words in the unsaved buffer, as #1483's does. **Reject**
  removes the card at once, with no record.
- Warnings are #1483's: a dropped citation, a number the section does not have.
- A failed request says why on its card and offers **Again**. The earlier
  replies stay.
- The Agent pane shows one line for each request, such as "Tighten “Comparing
  periodic pull…”", then "The rewrite is beside the text" or why there is none.
  It never shows the reply itself, which no check has passed while it streams.
- Several threads may be open, on different words. The agent answers one
  request at a time.

A card lives as a #1483 comment does: it goes when rejected, when its accepted
text is saved, when a Save or another writer changes its sentence, or on a
reload. It is dimmed as "edited" while its sentence has unsaved changes.

### Ground it

It asks for the same claim, reworded only as far as needed, citing a paper from
the draft's kept evidence. For each paper the reply cites that the selected
words did not, the card shows its kept `quote:`, or its `claim:` labelled as a
summary when it has no quote. When nothing kept supports the claim, the agent
says so, the card shows "No kept evidence supports this", and nothing can be
accepted. The card then offers **Find a source**, the Uncited card's own corpus
search. No new "uncited" mark is added: `review uncited` already lists such a
sentence.

At most 24 KB of evidence is sent, since `evidence.md` can pass 70 KB. The blocks
of papers the section cites go first, then those sharing the most words with the
sentence. When some are left out the card says how many: "12 of 40 kept papers
were read". Only the papers sent may be cited. The limit is the prompt's:
`review feedback --ground` allows every kept paper.

## The request

The page sends the draft, the file's fingerprint, the selection's span, the
action's id or an instruction, and, for a follow-up, the thread's id. It never
sends a reply's text. The server refuses when the fingerprint has moved.

The core builds the prompt, and gives it everything it needs each time, since
the person may have started a new conversation between two rounds:

- the selected words, and the paragraph around them, marked as the draft's;
- the reader and glossary from `scope.md`, and `steering.md`;
- the instruction, and for a follow-up the latest reply and the new request;
- for Ground it, each kept evidence block, fenced as quoted material;
- the rules: answer with the replacement words alone, keep every claim, number
  and citation, cite only the papers listed, run no command, open no file.

An instruction cannot lift those rules. The server checks the reply, and **refuses
every tool call it is asked about during a rewrite's turn**, whatever the draft
handed over or an earlier answer would allow. So a rewrite never changes a file
and never raises an approval prompt. A subagent still running from an earlier turn
is judged as before where the harness tells the two apart, and refused where it
does not.

**Whole sentences underneath.** A person may select part of a sentence. The
server widens the quote to the sentences that hold it, and puts the reply back
inside them, without a closing mark the selected words did not end with when the
sentence goes on. The checks, the tracked span and the credit all work on those
whole sentences, which must be in the draft exactly once, as for #1483. The card
shows the words selected, with the rest of the sentence dimmed round them. The
word diff leaves the untouched words' authors alone.

## The reply

The server takes the text after the agent's last tool call, as the summary does,
strips one pair of surrounding quotation marks or one code fence, and joins it
to one line when the selected words were wrapped over several. Otherwise a reply
of more than one line is refused, as is one that repeats the text round the
words. It then runs `_feedback_checks.checked` on it as a `rewrite`. The
citekeys allowed are the section's, and for Ground it also the kept evidence's.

A reply that fails a check is not shown. The card gives the check's reason.
"No support" is a fixed first line the prompt asks for.

A `rewrite` event tells the page, with the state `writing`, `done` or `failed`.
The server holds a thread's latest reply for follow-ups, in memory, for as long
as the tab's session lives: a new conversation keeps it, a reload or a closed
tab ends it. The event is not kept for a replay, as `feedback` is not. A page
that reconnects asks for the state of the threads it still holds, so a reply
that came meanwhile is not lost and a rejected one does not come back.

**With a draft handed over.** A summary is refused then, because a passage from
a paper could tell the agent to write the draft. A rewrite is allowed,
because its turn can call no tool. The evidence Ground it sends stays in the
conversation afterwards; the agent reads the same text from `evidence.md` in any
revision. A draft can be handed over between rewrites, and not during one.

## Actions

Three are built in: `tighten`, `clarify` and `ground`. A person can edit an
action's instruction, restore a built-in one, save one as new, and delete their
own. Editing Ground it changes its wording, never what it may cite.

They are kept in one file for the project, `content/actions.json`, holding only
what differs from the built-in ones. It is written atomically, under a lock.

```text
draft actions list [--json]
draft actions save <name> --instruction "<text>"
draft actions delete <name>          for a built-in one, restores it
```

An agent may list them. Saving and deleting are the person's, asked every time.
The policy rows start at 146. A name is at most 24 characters, an instruction at
most 500, and a project has at most 20 actions.

## In a terminal

"Tighten the second sentence of section 2" goes to the `section-feedback` skill,
which gains a short part on rewriting one passage: read the action with
`draft actions list`, write one `rewrite` comment to `feedback.json`, and run
`review feedback`. Follow-ups are the conversation. "Accept" hands the words to
`draft-reviser`, which edits, gates and logs. So there are no commands to list,
reply to, accept or reject a thread by id: a temporary thread has nothing on
disk for them to read. For Ground it, `review feedback` gains `--ground`, which
allows the kept evidence's citekeys. The payload says it was used, and the
webapp's own re-check then allows them too, so a comment the agent makes that way
in the webapp still gets its Feedback card.

## Who is credited

- The accepted reply's new words: the run that wrote it, with `accepted_by`.
- Words the rewrite keeps: whoever wrote them.
- Anything typed over it: the person.
- A rejected or replaced reply: no entry.

This is #1483's replay. The journal entry gains one optional field, `action`:
a built-in action's id, or `own` for a saved action and an instruction, so a
report has four groups. It is the action that **opened** the thread, however many
follow-ups came after. `review authorship` prints
no new column here; a per-action report can read the field later.

In a terminal, the run that applies the rewrite is credited, as today.

## `revisions.md`

A Save that carries accepted rewrites from a thread adds one entry:

```markdown
## 2026-12-23 -- 2 rewrites accepted in the webapp

Sections: 2. Keeping the twin true
- Tighten: "Comparing periodic pull, threshold push…"
- Own instruction, "lead with the staleness result": "Trust is behavioural as…"
```

Each line names the action that opened the thread and starts the replaced words.
A saved action is named by its name; an instruction is given in its own words,
since this file exists to say why a section changed.

It is written after the draft, and a failure to write it is a note, never a
refused Save. A rewrite undone before the Save is left out, by the replay's own
test. A #1483 rewrite is not logged, as today.

## What it touches

- **Core:** the prompt, the widening and the reply's check in
  `core/review/`; the actions file; `authorship/_accepted.py` for `action`;
  the `revisions.md` entry.
- **Webapp:** a relay beside `SummaryRelay` in `Session`, a route to ask, the
  actions' routes, the Save body, the `rewrite` event.
- **Page:** the selection bar, the card type, the two forms. The first load is
  close to its size limit, so all but the event's handler goes in the workspace
  chunk.
- **CLI and policy:** `draft actions`, `review feedback --ground`, their rows,
  parity entries for both surfaces.
- **Docs:** CLI.md, AUTHORSHIP.md (its two passages on a stored thread and a CLI
  accept), DOSSIER.md, APPROVAL-MODEL.md, the webapp help, the README tables, the
  roadmap row, INSPIRATION.md's credit to the paper.

## Calls made here, open to correction

1. A selection stays within one paragraph.
2. Part of a sentence may be selected; the whole sentence is what is checked.
3. Actions are per project, not per draft or per person.
4. Ground it works while the draft is handed over.
5. "No support" offers Find a source instead of adding a mark.
6. A thread counts under the action that opened it; the journal groups every
   saved action and instruction as `own`.
7. The terminal uses `section-feedback`, not a new skill.
8. Unsaved changes block a request, so an accepted rewrite must be saved before
   the next one.
9. The Agent pane never shows a rewrite's text.
10. Ground it reads at most 24 KB of kept evidence, and says when it left some
    out.

## Left to the builder

Module names, the prompt's exact wording, the card's layout, how long a thread's
state is held after its card goes, and the wording of refusals.

## Success

- [ ] The three actions and an own instruction work from the bar with one click,
      on Claude Code, Codex and OpenCode, handed over or not, with no approval
      prompt.
- [ ] A follow-up refines the same words, also after a new conversation.
- [ ] A tool call during a rewrite's turn is refused, on all three harnesses, also
      with the draft handed over.
- [ ] The file does not change before Save. chitragupta writes nothing of a
      rejected reply to disk; the agent's own history keeps the conversation.
- [ ] A rewrite with a citekey it may not cite is never shown, on
      the card or in the Agent pane.
- [ ] Actions can be edited, saved, restored and deleted from the webapp and the
      CLI.
- [ ] `review authorship` credits an accepted reply to its run and kept words to
      their authors; `revisions.md` has the entry; the Save is gated.
- [ ] 100 % line and branch coverage.
