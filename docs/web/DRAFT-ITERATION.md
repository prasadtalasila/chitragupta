# ✍ Iterating on a draft in the webapp

**Terminal twins:** [Iterating on a draft](../DRAFT-ITERATION.md) and
[Hand-editing a draft](../USER-EDITS.md).

Status: **how-to.**

**Written for** an author changing a draft that exists, by asking the
agent or by editing it themselves in the browser. **Assumed:** a draft
with a dossier ([Write a draft](WRITING-A-DRAFT.md)). **Not covered
here:** the reasoning behind the dossier-first revision loop, which is
the first terminal twin's.

## 📖 Read, Edit and Side by side

A draft opens in **Read** on its **Content** step.

- **Read** draws Markdown with its math (KaTeX, as MathML) and its
  figures. A citation is a chip showing the citekey; hover or focus
  shows the paper's title from the ledger. After a Gate, a citekey the
  gate did not know is marked. A `.tex` draft shows its source,
  highlighted and read-only, with its math drawn and its section lines
  styled as headings. HTML comments in a Markdown draft are not shown.
  A link such as `[see](#methods)` scrolls to and focuses the heading
  with that identifier; a link to no heading does nothing.
- **Edit** is the editor in the same pane. Unsaved text survives a
  switch to Read and back.
- **⫼ Side by side** shows Edit on the left and Read on the right,
  scrolled together, and Read refreshes on Save. It needs two halves of
  at least 380px; where they do not fit, the two become tabs, and the
  button says "Needs more width".

![Side by side: the editor on the left and the drawn draft on the
right, the toolbar above both](../images/web/draft-split-desktop.png)

To switch modes:

| From | Do | To |
| --- | --- | --- |
| Read | double-click a paragraph, or `Enter` on a focused one | Edit, at that line |
| either | `Ctrl+Shift+E` | the other |
| Edit, nothing unsaved | `Esc` | Read |
| either | the toolbar's ⫼ Side by side, Read or Edit | that mode |

## 🧰 The toolbar

On every step that shows a file, in this order:

| Button | What it does |
| --- | --- |
| ⫼ Side by side, Read, Edit | the mode switch above |
| Gate | runs `draft gate`; the console shows the result, and Read marks the citekeys it did not know |
| Stamp | `draft dossier stamp`, after a confirmation |
| Hand to agent | lets the agent write this draft |

Gate and Stamp show their mark from the draft's steps.

## ✏ Step 1: edit the file, at the same path

Edit writes the draft where it is, as the second terminal twin asks of
your own editor. **Save** writes it and runs the citation gate on what
it wrote:

- A failing gate does not undo the save: the file is kept, and the
  failing citekey shows at its line, so you can fix it and save again.
- A save is refused when the file changed on disk since Edit read it, or
  while the agent bound to the draft has a turn running.
- When the file on disk is not what the webapp last saved, because a
  skill or your own editor wrote it, Save takes a snapshot first.

**Discard**, beside Save while there is unsaved text, asks first, then
drops it and loads the saved file again. A dossier file saves the same
way, with no gate.

![Edit: the draft's Markdown in the editor with line numbers, Save and
"Saved on disk" above it, and the console showing the gate's
result](../images/web/draft-edit-desktop.png)

## 🗂 Step 2: leave the dossier alone

The webapp opens Scope, Sections and Steering in the same editor, but
the second terminal twin's rule holds: of the dossier, only `outline.md`
is yours to edit. Say why you made a change in the request you hand the
draft back with, and the agent records it in `steering.md`.

Leave **Stamp** alone after a hand edit as well. The next revision finds
your change by comparing the draft with its last stamp, and
`draft-reviser` stamps again once the gate passes.

## 🔁 Step 3: hand it back

Ask in the Agent pane, in plain words. With the draft bound (**Hand to
agent**, or **Agent** in Home's Open dialog), the agent may write it and
nothing else; `draft-reviser` runs the dossier-first loop the first
terminal twin describes, and a card asks you before any other write.
**Dossier › Status**, under Advanced, runs `draft dossier status` for
the same check a terminal would.

## ↩ Taking the agent back, and rolling back

Once handed over, **Hand to agent** becomes the menu **Agent writes ▾**:

- **Take back** unbinds the agent, which may then read only.
- **Roll back…** puts the draft, its figures and its dossier files back
  as they were at the bind, after saving the present state as a
  snapshot first, so a rollback can itself be undone.

On another draft's toolbar the button stays, with the note "The agent
writes …", and moves the grant after a confirmation naming both drafts.
The first terminal twin's
[Rolling back a webapp session](../DRAFT-ITERATION.md#-rolling-back-a-webapp-session)
has what a rollback restores, what it leaves and when it is refused;
there is no CLI verb for it.

## 📚 Re-grounding, renamed citekeys and the copy-edit pass

These are the agent's work in the webapp as in a terminal: ask for them
in the Agent pane. **Dossier › Acronyms** runs `acronyms-suggest` and
`apply-renames`, and **Prepare › Sections** writes `sections.md`.
