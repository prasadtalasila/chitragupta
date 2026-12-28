# #1665: a "Next" line on every draft and every book stage

Status: **design, approved by the owner on 2026-12-28.** Built as
9.58.0; two things changed on the way: a signed outline keeps its Sign
button in the box under the line, and the review button opens Report. The
build order is in [1665-next-line-build.md](1665-next-line-build.md).

**Written for** the person building #1665. **Assumed**: the webapp's draft
and Book screens, `draft dossier status --steps` and
`draft spec status --pipeline`. **Not covered here**: the step-by-step
build order, which the implementation plan holds.

## Intent

An author opening a draft or a book, perhaps after weeks away, sees one
sentence saying what it needs next and the button that opens it. Fixed
rules in the core choose it, with no model call, so the CLI and the webapp
say the same thing.

## Goals, non-goals, anti-goals

- **Goals:** a Next line on the draft screen and on each of the four book
  stages; the same sentences in the CLI; a mark on the draft's step panel.
- **Non-goals:** a new verb; a line per book only; tracking whether the
  author has read the built book; recording that a check was run; a mark in
  the icon-only panel of medium-width screens.
- **Anti-goals:** a line that blocks anything, sends a prompt, writes by
  itself or suggests **Stamp**; the same fact said twice on one screen; a
  browser-side rule that chooses the sentence.

## Constraints

- Only the citation gate blocks. No check becomes a gate.
- A button opens the place or the confirmation that exists today.
- The initial JS stays within its budget; line and branch coverage stays
  at 100%.
- No citekey is generated, guessed or rewritten.
- One PR, one MINOR version bump.

## Approaches considered

| Question | Options | Picked, and why |
| --- | --- | --- |
| Draft screen | A: mark in the step panel only. B: the mark and a one-line bar | **B.** On a phone the panel is hidden, so A shows nothing |
| Book | Leave it; Chapters only; all four stages | **All four**, the owner's choice |
| Book sentence | One per book; one per stage | **One per stage**, the owner's choice: each stage says what blocks it |

Also rejected: rebuilding the draft screen as Write / Check / Publish, which
discards the step menu; and letting the agent say what is next, which costs
tokens and cannot be tested.

## Drafts

`draft dossier status --steps` gains `next`: a rule id, a sentence, the
step-panel id it points at (or none) and the facts it rests on. It is null
when the steps are not known (no dossier, no genre). The first match wins.

| # | Fact | Sentence after "Next:" | Button opens |
| --- | --- | --- | --- |
| 1 | `scope.md` lacks the reader or what it covers | describe what this draft is about. | Scope |
| 2 | stage `skeleton-planned` | the skeleton is not written. | Hand to agent |
| 3 | stage `skeleton` | read the skeleton before it is expanded. | Skeleton |
| 4 | stage `expanding`, or no prose | the draft is not written. | Hand to agent |
| 5 | the gate fails | N citations are not in your library. | the first one |
| 6 | the gate cannot run | the citations cannot be checked; sync your library. | no button |
| 7 | no agenda, or one older than the draft | not reviewed, or changed since its review. | the agenda run |
| 8 | the agenda has items | N findings to look at. | Report |
| 9 | no PDF, or an older one | ready to render. | Render |
| 10 | the dossier drifted | nothing is waiting; the library has changed since this draft was started. | Upkeep |
| 11 | none of these | nothing is waiting. | no button |

- Drift comes last (the owner's choice). It fires on any change to the
  library, and only an agent's re-grounding pass clears it, so higher up it
  would hide the review and render rules for good.
- A finding the author accepts (`review agenda --accept`) leaves the items,
  so rule 8 moves on. A misquote cannot be accepted, so it stays.
- Checks and Style record nothing, so no rule suggests them.

**The Hand to agent button** (a builder's-check call):

- At stage `expanding` the button reads **Expand** and opens the Skeleton
  step's existing Expand control.
- With no prose otherwise, it is today's **Hand to agent**, unchanged.
- Rule 2 shows in the CLI only: in the webapp the guide strip or the agent's
  hold hides the bar at that stage.

**CLI:** the text form of `status --steps` prints `Next: <sentence>`.

**Webapp:**

- The bar sits under the toolbar. A run's result line sits above it.
- The result line no longer repeats the gate's failure while the bar says
  it.
- The step named by `next` shows a "next" badge in the panel. A step the
  author has not ticked is not listed, so it gets no badge.
- While the guide strip of a new draft shows, the bar and badge are hidden.
- While the agent holds the draft, the bar and badge are hidden. This is
  the webapp's own state; the CLI still prints the sentence.

## Books

Each stage of `draft spec status --pipeline` gains its own `next`, or null.
The CLI prints it under that stage. The chapter numbers the sentences use
("chapter 1", appendix "A") move from the browser into the core. The first
match wins within a stage.

### Outline

| Fact | Sentence | Button |
| --- | --- | --- |
| the outline does not parse | fix the outline. | the Edit tab |
| unsigned | sign the outline. | Sign the outline… |
| changed since sign-off | sign the outline again; TITLES changed. (With no chapter changed: "its text changed outside every chapter".) | Sign the outline… |
| signed | the outline is signed. | Chapters |

### Chapters

| Fact | Sentence | Button |
| --- | --- | --- |
| the outline does not parse, is unsigned or changed | sign the outline first. | Outline |
| no chapters | the outline has no chapters. | Outline |
| a chapter is not accepted | N chapters wait for you. Start with TITLE, STATE. | Write chapter N…, or Review chapter N |
| all accepted | every chapter is accepted. | Assemble |

### Assemble

No line shows while a run is going.

| Fact | Sentence | Button |
| --- | --- | --- |
| the outline is not signed as it stands | sign the outline before assembling. | Outline |
| a chapter is not accepted | accept every chapter before assembling; TITLE is STATE. | Chapters |
| the last run failed at a step, and nothing changed since | fix what stopped step N, then assemble again. | the stage that fixes it, when there is one |
| the last run was cut off or stopped, or failed before a chapter or the outline changed | the last run did not finish; assemble again. | Assemble… |
| no book yet | assemble the book. | Assemble… |
| `book.tex` was deleted after a finished run | book.tex is missing; assemble again. | Assemble… |
| the book is out of date | assemble again; the built book is out of date. | Assemble… |
| built and current | the book is built. | Read |

A missing author is not a rule: the assembly dialog asks for one.

### Read

| Fact | Sentence | Button |
| --- | --- | --- |
| never assembled | assemble the book; there is nothing to read yet. | Assemble |
| the last run did not finish | the last assembly did not finish. | Assemble |
| `book.tex` was deleted after a finished run | book.tex is missing; assemble again. | Assemble |
| out of date | assemble again; the built book is out of date. | Assemble |
| built and current | nothing is waiting. | no button |

"Out of date" keeps what the browser checks today: a unit or acceptance
newer than the book, an outline or chapter that no longer matches, and a
chapter in the outline that the book lacks. All of it moves into the core,
and the Assemble and Read stages use the same answer.

### What the new lines replace

| Stage | Removed |
| --- | --- |
| Outline | the sign-off box's changed-chapter messages and its Sign button |
| Chapters | the current inline "Next" markup (same look, now the shared component) |
| Assemble | the stop's "Waits for…" sentence, the text beside **Assemble**, the checklist's button for the stage the line points at, and the stopped box's **Fix it** button. The checklist and the stopped run's message stay |
| Read | the "not assembled yet" box and both amber banners; the out-of-date reasons move under the line |

One shared component draws the line on the draft and the book.

## Tests and documentation

- A test for every row above, in the core.
- A test that no rule suggests Stamp and no button sends a prompt or writes
  without today's confirmation.
- The bar follows a save, a gate run, a review and a render without a
  reload.
- JSON schemas and generated types are regenerated; `docs/web/`, the CLI
  docs, the Help pages and the screenshots are updated.

## Left to the builder

The shape of the `next` object, where the rules live within the drafting
layer, component names, and the bar's exact spacing.
