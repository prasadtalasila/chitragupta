# Open a cited paper from its citekey, at the sentence's passage

Status: **built.** Approved by the owner 2026-12-23. Part 1 closed by #1582
(9.40.2), Part 2 by #1587 (9.43.0). Built by
[citekey-own-sentence-plan.md](citekey-own-sentence-plan.md), then
[citekey-opens-paper-plan.md](citekey-opens-paper-plan.md). No
issue is filed yet; rename this file for its issue number when one is.
Builds on #1486 (Source cards, the paper overlay).

Wireframes, on the real webapp: <https://claude.ai/artifact/8tuY193TSjZ5Ru7p7zh2Vo>
(private to the owner).

## Intent

While checking a draft, an author wants to go from a citekey to the place
in the paper that supports that sentence, without finding its Source card
first. #1486 gives the reason: a claim nobody can trace to its source
does not get checked.

The Source card stays. It answers "which of my citations need attention?"
over the whole draft; the citekey answers "what does the paper say here?"
for one sentence. Both read the same evidence.

## Part 1: the wrong-sentence bug (PATCH, first)

`citation_provenance.claims()` finds a citation's sentence with
`_claim_sentence.sentence_around(block, citekey)`, which returns the
**first** sentence of the block that cites the key. When a paragraph cites
one paper in several sentences, each citation gets the first one's claim,
and so its score, band, passage and finding id. `_claim_span.span_of` has
the same rule. In the sample survey, 6 of 20 citations carry an earlier
sentence's claim (line 14 shows line 10's). Provenance, support, the
agenda and the Source cards are all affected.

The fix:

- Each citation takes the sentence that holds **its own position**, not
  the first that names its key.
- One finding and one card per citekey per sentence. The same key twice in
  one sentence is one; in two sentences it is two, on one line or not.
- The claim, the span and the citekey positions (Part 2) come from one
  function, so they cannot disagree.
- A card's identity is its finding id and its sentence's start (line and
  column). Id and line alone no longer separate two cards on one line.
- A corrected citation has a new finding id. A filed report that lacks a
  current id counts as **stale** even when it is newer than the draft, so
  the webapp re-checks it. Today only the file times are compared, and
  the affected cards would stay "edited" until the next save.
- The release notes say that provenance and support change for these
  citations, and that one accepted under the wrong sentence must be
  accepted again.

Scoring does not change: each paper is still compared with the whole
sentence.

## Part 2: open from the citekey (MINOR)

### What the author sees

- **Hover or keyboard focus** on a citekey shows a preview: title, page,
  wording band, the first lines of the passage, and **Open paper**. It
  opens after a short delay, stays while the pointer is on it, and closes
  on `Esc`. In Read view it replaces today's title tip.
- **Shift+click** opens the paper overlay, in Read view and Edit view. In
  Read view `Enter` on a focused citekey does too. A tap on a touch screen
  shows the preview, whose button opens the paper.
- Right-click is unchanged, as is a plain click in Edit view. In Edit
  view, Shift+click on a citekey no longer extends a selection; anywhere
  else it does.
- **The overlay is the one See source opens**, with Accept and Rephrase
  when the card is flagged.

| Evidence for the citation | Preview says | Paper opens at |
| --- | --- | --- |
| A matched passage | page, band, passage | the passage |
| A whole page only | page, band, "a whole page, not a passage" | that page |
| Not checked, or the sentence changed | "not checked yet", or "edited, re-checks after save" | its start, with the reason |
| Paper has no readable text | the core's reason | does not open |
| Key not in the ledger | "not in the ledger" | does not open |

Opening at a whole page is new for See source as well, which starts such
a paper at its beginning today.

### Cards before the first check

With no provenance report filed, `review sources` lists every citation in
a new state, **unchecked**, with no band or passage. `provenance_report`
still says "missing", so an unchecked draft never reads as a checked one.
The cards fill in when the first check ends.

### What the core sends

`review sources` gains `sentences`, in document order. Each has its span
and its citekeys; each citekey has its card's identity and its places,
as lines and columns in the **draft file**. They do not depend on how wide
a panel is or how the text wraps.

```text
sentences: [
  { span: {from_line, from_col, to_line, to_col},
    citekeys: [ { citekey, card, places: [ {line, from_col, to_col} ] } ] } ]
```

Every citation the gate counts is there, in Markdown and LaTeX. The
reference list and keys in backticks are not: they are not citations.
`draft style` already reports a backticked key as `bare-citekey`.

### How the webapp uses it

- **Edit view:** places are mapped through unsaved edits, as the cards'
  spans are. A key typed since the last save has no place yet, and is
  "not checked yet".
- **Read view, Markdown:** each drawn citekey records its line and column
  in the source, and is matched to its place. A bare `@key`, plain text
  today, is drawn as a citekey too.
- **Read view, LaTeX:** the view shows the source text, so places apply
  directly, including to cite commands it does not draw as chips.
- If a drawn citekey matches no place, the paper opens from its start. The
  webapp never guesses between two sentences. This includes a citekey the
  core does not count as a citation but Read view draws.
- **The one exception to "no request on hover":** with the cards hidden,
  nothing else re-checks a missing or stale report, so "not checked yet"
  could stand for ever. Pointing at an unchecked or edited citekey starts
  one re-check in the background for each text. The preview never waits
  for it, and fills in when it ends.
- It works with the card panel hidden, and whatever filters are on.

### CLI

`review sources --json` prints `sentences`. `review provenance --line N`
prints unchecked cards and separates two sentences on one line. `draft
paper` gains `--page N`, for a citation matched to a whole page.

## Approaches

- **A (chosen, with the owner's grouping).** The core sends each sentence
  once, with its citekeys and their places. No request on hover, one
  answer shared with the cards, and no text matching in the browser.
- **B.** Ask the core for one line and column on each hover. Less data,
  but every hover waits, and unsaved edits make the positions wrong.
- **Rejected.** Count citekeys in the browser and pair them with cards in
  order. The two sides recognise different forms, so the count can slip.

## Not in this work

- Opening the PDF. #1486 chose the parsed text, and there is no PDF route.
- The reference list and backticked keys.
- Scoring a paper against part of a sentence.
- Citekeys in the dossier, the outline or rendered output.

## This would be a failure if

- a citekey opened at a passage matched to another sentence;
- hovering slowed down reading or typing, or covered the text being typed;
- the preview and the card disagreed about the same citation.

## Left to the builder

The hover delay, the preview's placement at pane edges, the field names
above, and how a card's identity is encoded.

## Done when

- The sample survey's 20 citations each carry their own sentence.
- Tests cover one key in two sentences of a paragraph, the same on one
  line, two keys in one sentence, a wrapped citation, a table row, a list
  item, a LaTeX cite command with options, and characters outside the
  basic plane before a citekey.
- End-to-end tests open a paper from a citekey in Read and Edit view, for
  Markdown and LaTeX, with the panel hidden, and after an unsaved edit
  above the citekey.
- Help, the shortcut list and `docs/web/REVIEW.md` name the gesture.
- Coverage stays at the repository's 100 % bar.
