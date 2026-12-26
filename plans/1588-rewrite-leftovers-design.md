# Rewrite leftovers, a one-row selection bar, and cards that close

Status: **built** in
[PR #1714](https://github.com/prasadtalasila/chitragupta/pull/1714),
9.52.1. Approved by the owner 2026-12-26, for issue
[#1588](https://github.com/prasadtalasila/chitragupta/issues/1588). What changed
on the way: Codex's terminals are turned off, a Style card stays open beside
another finding's fix of the same sentence, and an unsaved draft opened again
still knows which sentences were edited.

**Written for** whoever plans and builds #1588. **Assumed:** the rewrite of a
selection ([1484-selection-rewrite-design.md](1484-selection-rewrite-design.md))
and the card panel (`frontend/src/cards/`). **Not covered here:** #1706, an
accepted suggestion written as one long line.

Wireframes: <https://claude.ai/artifact/Jmmtg266QSPi5jAnzqRCai>, private to the
owner.

## Why

The work on #1484 left 28 small points. Checking them raised two more things.
The selection bar takes two rows on a full screen and more on a phone. And a
card can be closed only by a recorded decision, so an author who fixed the
sentence, or wants to look later, has no button that says so.

**Goals.** Settle all 28 points. Keep the bar on one row. Let a card go when its
sentence is edited, or when the author says "not now".

**Non-goals.** No new check. No change to what Accept, Dismiss or Reject record.
No re-ordering of buttons by live use.

**Anti-goals.** Hiding a card never reads as accepting it. A problem still in the
text after a Save is never left hidden by an edit.

## Decided by the owner, 2026-12-26

1. Cards both fold on edit and can be hidden for now.
2. Everything is one fix PR.
3. Buttons that do not fit go under ⋯. They are not grouped into a menu.
4. The order is Tighten, Clarify, Add citation, Ask for…, My actions, Copy to…,
   Move to…, ✎.
5. **Ground it** is renamed **Add citation**, and does what it did.
6. The number of buttons follows the bar's measured width.

## Approaches considered

| Question | Chosen | Turned down |
| --- | --- | --- |
| How many buttons show | measure the bar, as the draft toolbar does | a fixed number for each screen size: the open panes and the zoom change the room on one screen |
| A bar that is too narrow | ⋯ takes the last buttons | one Rewrite menu, a click more for the commonest actions; hiding only the counts, three rows on a phone |
| Closing a card | fold on edit, and × | one of the two alone: each answers a different wish |
| Two writers of `revisions.md` | read again and retry once | a lock: an agent edits the file directly and takes none |
| A title with a comma | the reader looks for whole titles first | quoting it in the file, which older entries and agents do not do |

## The selection bar

- It is one row. When room runs out the two counts ("14 words", "1 block
  selected") go first, then buttons from the right go under ⋯.
- `workspace/useOneRow.ts` does the measuring. It gains what the bar needs: its
  own gap, and a leading part that can be dropped.
- Today the bar draws Copy and Move, and `RewriteBar` draws the rest in a slot.
  One list needs one owner: the bar takes the rewrite actions as items, each with
  an id, a label and what it does. `RewriteBar` keeps the forms, which are
  anchored to the bar, since the button that opened one may be under ⋯.
- Under ⋯ the rewrite actions come first, then a line, then Copy to… and
  Move to…. ✎ reads "Edit actions…" there.
- When the actions are replaced by a reason ("Save first…"), the reason may take
  a row of its own. Copy to… and Move to… stay.
- Read view offers Copy and Move alone and a LaTeX draft the rewrite actions
  alone, as today.
- A click ignored because the bar has just changed says "The bar just changed.
  Press again."
- The bar opens after 5 s when the actions have not been read. They join it when
  they come, under the same guard against a misplaced click.

**Add citation.** The id stays `ground`, so the journal and saved changes still
read. `draft actions` still takes the name "Ground it". The label changes in
`core/draft/actions.py`, the docs and the `section-feedback` skill in its three
copies. Entries already in a `revisions.md` keep the old name.

## Cards that close

### Fold on edit

- A row whose words differ from those checked folds to one muted line, "edited ·
  checked when you save". It leaves the counts.
- Pressing it opens the row as it is today, so Discard, Reject and Edit here stay
  in reach.
- It applies to Style, Source, Uncited, Verbatim, Feedback, Rewrite and Skeleton.
  Coverage sits on a section and has no sentence.
- A row that says something better keeps it: "accepted, save to keep", "fixed,
  save to re-check".
- **Undo brings the card back.** `editor/tracked.ts` marks a sentence as touched
  for good today. It will compare the words with those last checked.
- After the Save the row stays folded until its check answers. Then it goes, or
  comes back when the problem is still there.
- **Style** needs its sentence, which the page does not know. The core knows it:
  an occurrence's id is made from it. `draft style --json` gains the sentence's
  span on each occurrence, an added property. A finding about the whole draft has
  none and never folds.

A restated passage goes once its words change, though only a full verbatim run
judges the new wording. That is so today, and the report line already counts it.

### Hide for now

- An open Style, Verbatim, Source, Uncited or Coverage row has a ×, named "Hide
  for now". Accepted and dismissed rows have none.
- Skeleton has none, because its rows must be settled before the expansion.
  Feedback and Rewrite have Discard and Reject.
- The panel's head shows "2 hidden · Show" while any are. Show brings back all of
  them. The panel stays while only hidden rows are left.
- A hidden row leaves the counts, the dots and the filters. Its underline stays.
- It is kept in the page's memory for each draft and shared by Edit and Read. A
  reload clears it, and closing the editor does not. Nothing is written, sent, or
  counted towards a style preference.
- The key is the card's own id and its place among rows with that id, never its
  line. Each id is made from the words, so an edited sentence that still has the
  problem gets a new id and shows after the Save.
- Focus goes to the next row, or to Show when none is left.

## The 28 points

### Punctuation, in `_rewrite_reply.py`

1. A `.` or `,` inside closing quotes or emphasis is dropped when the sentence
   goes on with a stop: `"stale".`, `*stale*.` A `!` or `?` stays.
2. The abbreviations gain `Fig`, `Figs`, `Eq`, `Eqs`, `Dr`, `Prof`, `Mr`, `Mrs`,
   `Ms`, `St`, `approx`, `ca`, `resp`, `ed`, `eds`, `vol`, `pp`. Not `no`, which
   is a word.
3. When the selected words ended with a stop of their own, the reply keeps
   whichever of `.`, `!` and `?` it ends with.

### Credit and the log

1. A card undone comes back as accepted only when its own change is redone, not
   when another card writes the same words.
2. A draft closed and opened again keeps an accepted rewrite that begins with the
   whole old sentence.
3. `main` now refuses to overwrite a `revisions.md` that moved. The webapp's entry
   is then lost, so it is tried once more on the new text.
4. `draft diff` looks for the report's own titles in a `Sections:` line, longest
   first, and splits what is left on commas. The webapp writes the whole title.

### The agent's turn

1. When the adapter's `send` raises, the turn ends with an error: prompts,
   summaries and rewrites alike.
2. A refinement sent during the check is told "The last answer is still being
   checked."
3. Claude Code's own turn taken for the answer: first find out whether
   `--replay-user-messages` echoes the prompt at the start of its turn. If it
   does, only text after the echo counts. If not, `docs/SECURITY.md` states the
   limit.
4. Codex's subagents, and
5. Codex's `write_stdin`: read the source at the installed version, 0.173.0, and
   try both with a local model. Codex has no login on this host. `docs/SECURITY.md`
   then says what was found, or still says "not measured".

### The bar and the card

1. The bar that stays shut: see the 5 s above.
2. The ignored click: see above.
3. The rows: see above.
4. A state answer clears only the requests taken before it was asked for.
5. The selection mark is drawn in the draft's editor alone.

### Accessibility

1. Source cards were already fixed. Feedback, Style and Skeleton rows are muted
   by colour, not opacity.
2. The visible reason is hidden from a screen reader, which hears the live one.
3. The announcement of a reply reads the whole sentence with the reply in it.
4. In forced colours the selection mark is an outline in `Highlight`, tried in a
   browser that emulates them.

### Small code points

1. A name or instruction with a control or invisible character is refused. An
   instruction may hold a line break, a tab and the two joiners some scripts need.
2. `actions.json` with `"v": true`, or two rows of one name, is damaged.
3. A length refusal says how long the input was. The route's two fields get types
   of their own.
4. `_cites` orders keys by where each citation stands.
5. **Closed with a reason:** the message for a span outside the draft. The page
   never sends one, and the refusal is right.
6. The two tests check what their names say.
7. `docs/SECURITY.md` names the saved queries' save and delete among the writes
   that take no `expect`.

## Calls made here, open to correction

1. Show brings back every hidden row, not one at a time.
2. A folded row can be opened.
3. Coverage does not fold.
4. A hidden row's underline stays in the text.
5. "Ground it" still works as a name in the CLI.

## Left to the builder

Module names, the new types, how the ⋯ menu is drawn, and the wording of refusals
not given here.

## Success

- [ ] Each point is fixed, or closed on the issue with its reason.
- [ ] The bar is one row at 1440, 1024 and 375 px in Chrome and Firefox, and every
      action is reachable by keyboard at each.
- [ ] Editing a sentence folds its card, Undo brings it back, and a Save with the
      problem still there shows it again.
- [ ] × writes nothing to disk and sends no request.
- [ ] Axe finds nothing serious in either theme.
- [ ] The first load stays within its 170,000 bytes.
- [ ] 100 % line and branch coverage in both suites.
