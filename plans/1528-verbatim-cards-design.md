# #1528 Verbatim cards: the source's wording beside each flagged passage

Issue: #1528. Builds on #1479 (card panel), #1486 (Sources cards, paper
overlay, `agenda --accept`), #1505 and #1506 (the latest card types).
Their designs' rules on panel, groups, freshness and anchoring hold here;
this page says only what differs.

Wireframes, approved 2026-12-22, rendered with the webapp's own
`CardPanel` and editor: branch `issue-assets/webapp-layout`,
`wireframes/proposals/verbatim-cards/01`-`08`.

## Intent

`review verbatim scan` finds where a draft reuses a source's wording or
restates it closely, but only as a report read away from the text. An
author revising a draft should see each such passage beside its source's
wording, and quote it, rephrase it, or record that it is fine, without
opening the report.

## What the reports showed

Measured 2026-12-22 on the 22 filed scans in the main project, review
digests excluded, and on a fresh 9.28.3 scan of one LaTeX chapter.

- 304 of the 409 `long` or `short` findings are restatements (embedding
  tier), and 279 of those cite their source already.
- The strongest and weakest uncited restatements read by hand were mostly
  false matches, so a person must be able to say so.
- In the LaTeX chapter, 20 of 21 lexical runs already sit in quotation
  marks that the scan does not recognise.
- 167 of 350 `source_text` values repeat a phrase.
- One draft passage often matches several papers, or several pages of one.
- Median lengths are 155 characters (draft) and 193 (source); the longest
  source side is 1,098.

## Goals

- A fifth card type, **Verbatim**, in Edit view and Read view (hidden by
  default in Read view, as every card is).
- One card per flagged passage, whatever number of papers it matches.
- Default filter **Open**: copied passages, and restatements whose source
  is not cited. **Cited** adds restatements that cite their source.
  **Done** shows accepted ones.
- Actions: **Quote it**, **See source**, **Accept** (with Undo) /
  **Unaccept**, **Rephrase**.
- The card panel is resizable, for every card type.
- The same rows in the CLI.
- 100 % line and branch coverage, Python and frontend.

## Non-goals

- Changing how any tier matches, its thresholds, or how an id is made.
- Caching tier 3's source vectors on disk.
- "Add to allowlist" on the card: the allowlist applies to every draft on
  the host.
- Adding a citation for the author.
- Naming the finding on an authorship entry when Quote it is saved.
  `docs/AUTHORSHIP.md` wants that, but #1533 defers accepted suggestions
  to #1483 and #1484, so there is nothing to pass it to yet. Quote it
  changes no word, so no word changes author meanwhile.

## Anti-goals

- Any citekey generated, guessed, rewritten or inserted (SOUL.md).
- Quotation marks put around words that are not the source's.
- A finding shown as current after its words changed.
- An agent accepting on the author's behalf (row 83, tier 4, human only).
- The browser matching text or computing the word diff.
- A new gate.

## Decisions made by the owner

1. **Accept is offered on every kind of finding**: copied prose, copied
   names and restatements.
2. **Restatements that already cite their source are hidden by default**
   and shown by a filter. Passages quoted and cited are never shown.
3. **The panel is resizable**, with today's 320 px as its minimum. An
   opened card shows both texts in full; there is no separate Compare
   window.
4. The wireframes, including both views, one card per passage, and the two
   scan fixes below.

## Approaches considered

**Showing long texts.** (Chosen) a resizable panel with full texts in the
opened row. A wide Compare overlay with a short excerpt on the card was
drawn first: it costs a click and a second surface. A fixed wider panel
takes width from the draft for everyone.

**Where cards come from.**

1. **(Chosen) A card read beside the report**, as `review uncited-cards`
   and `review sources`: it runs the two lexical tiers live, joins the
   filed embedding findings, and adds spans, passages and acceptance.
2. Everything in `review verbatim scan`. One command, but the scan would
   start reading agenda state, and its filed report would go stale on
   every Accept.
3. The browser joins report and acceptance. Breaks the core-computes rule.

## Design

### Two scan fixes, first

- **LaTeX quotation marks.** Two faults. `_quote_char_spans` knows only
  `"..."`; it also recognises ` ``...'' ` when the draft is LaTeX, never
  across a blank line. And `_mask_for_scan` calls `_blank_code` without
  `latex=True`, so Markdown's inline-code rule blanks everything between
  two LaTeX opening quotes, first quotation and `\citep` included. It
  passes the flag, the remedy that function's docstring already gives.
  *(Claude's call)* The matching rules do not change, but a LaTeX draft
  has more words scanned (9,461 against 9,306 in the chapter measured), so
  some findings there appear, merge differently or change
  `cites_source`. Markdown drafts are unaffected. The new quote rule is a
  separate function used only by the scan, so the prose checks sharing
  `quote_spans` do not change.
- **Repeated source text.** `_source_windows` cuts a long sentence into
  overlapping windows and `_align_section` joins them with spaces.
  `SourceSentence` gains its word range within its sentence, and the join
  skips words already taken. Only `source_text` changes.

The sample project's `*.verbatim.{json,md}` are regenerated.

### Core: the card read

`review verbatim-cards <draft>`, a new tier-1 read row in
`core/policy/rows.py`, built in `core/review/verbatim_cards.py`. It never
runs tier 3. It returns the envelope and:

- `fingerprint` of the text the spans were read from; `latex`;
- `note`: set, with no cards, for a review digest, which is copied source
  text by design *(Claude's call; as `review uncited-cards` does for a
  genre where uncited prose is ordinary)*;
- `restatements`: when tier 3 last ran, how long it took, and how many of
  its findings no longer match the draft; plus the filed
  `tiers_not_run` reasons, so "none found" never reads as "checked" when
  the tier did not run;
- `scan_running`: false from the CLI;
- `cards`, in draft order.

Each card:

| Field | Meaning |
| --- | --- |
| `id`, `line`, `span` | the passage; keyed by id and line, as Sources |
| `kind` | `copied` (exact), `near copy` (skip-gram), `restated` |
| `cites_source`, `quoted` | as the finding |
| `state` | `open`, `cited`, `accepted` |
| `citekey`, `page`, `end_page`, `score` | the shown paper |
| `draft`, `source` | runs of `{text, mark}`, `mark` being `none`, `changed` or `dropped`, from `passage_diff`; `source` is null on `copied` |
| `matched_words` | as the finding |
| `passage` | digest, index and count for See source, or null |
| `also` | the other papers and pages with the same passage |
| `quote` | Quote it's edit, or null |
| `agenda_ids`, `accepted_ids` | every finding the card stands for |

A run's `mark` is `none`, `changed` or `dropped`; `source` is null on a
`copied` card. `passage_diff.annotate` returns Markdown today. Its comparison moves into
a function that returns runs, and `annotate` renders those, so the report
and the card cannot disagree.

The live tiers use the filed report's `min_run` and `gap`, or the defaults
with no report, and never its `limit`.

**One card per passage.** Lexical findings whose spans contain one
another merge. The longest is shown; among equals, a paper the paragraph
| `draft`, `source` | runs of `{text, mark}` from `passage_diff` (below) |
records every id on the card. A card is `accepted` only when all its ids
are recorded, so a new paper matching an accepted passage brings it back.

**Embedding findings** come from the filed report. One is shown only
where its exact `draft_text` is still in the draft, at the occurrence
nearest its filed position; otherwise it is dropped and counted in
`restatements`. This is the agenda's own rule (`_stale.py`): never
relocated by similarity. One that a live lexical finding for the same
paper now overlaps is dropped, as the scan does.

Their `quoted` and `cites_source` are worked out again on the current
draft, so adding the missing citation moves the card out of Open without
a new tier 3 run. The scan counts a passage as cited when its paragraph
cites any paper aligned there, so each embedding finding gains
`aligned_citekeys`, the papers aligned at its position. An older report
without it falls back to the filed value, or true if the paragraph cites
the shown paper.

**See source.** The core finds, among the paper's passages on the
finding's pages, the one holding the most of the source words, and sends
its digest as `SourcePassage`. With no readable passage the overlay opens
the whole paper, as a Sources card does.

### Quote it

*(Claude's call, narrower than the issue, which offers it on both lexical
tiers.)* Offered only when all of these hold:

- the finding is `copied`, and every word matched
  (`matched_words == span_words`): a near copy has words the source does
  not, and quoting it would misquote;
- the paragraph cites the paper the card shows, not merely another paper
  with the same words;
- no word of it is already quoted;
- it stays in one paragraph and holds no citation marker, no double
  quotation mark and no unbalanced markup.

The core sends the edit as `{match, text}`: the passage in `"..."`, or
` ``...'' ` in LaTeX. The browser applies it to the buffer through the
card's tracked span and only while the span still reads as `match`, as
Style fixes do; nothing is saved until the author saves. Otherwise the
card says why: "add the citation first", "already in quotation marks", or
nothing for a near copy.

### Accept and Unaccept

- `verbatim-run` joins `ACCEPTABLE` in `agenda/_accept.py`. The card calls
  the existing accept and unaccept routes with `agenda_ids`; there is no
  new write and no second record.
- An accepted run leaves the agenda, so `agenda-reviser` no longer repairs
  it. That is the point: a person has judged it.
- The agenda's id hashes section, citekey and words, so changing the words
  or the section heading brings the finding back.
- `--accept` resolves ids against the filed `verbatim.json`. When that
  report lacks any of the card's ids, Accept first re-files its lexical
  half: `review verbatim scan <draft> --write --lexical`. That re-runs
  tiers 1 and 2 and keeps the filed embedding findings whose words are
  still in the draft. `tiers_not_run` then carries a `partial` entry
  saying the restatements are from the earlier run, or that tier 3 did
  not run, so the report never claims it ran on this text.
- Nothing re-files on a save. `critique.md` and `verbatim recheck` use the
  filed report as their "before", and replacing it at every save would
  hide what a repair changed.
- `verbatim-run` is also the one class refused as stale, and
  `collect_agenda` says stale and acceptable classes never overlap. The
  order stays, stale first and then accepted; the comment and
  `TestStaleAndAcceptedDoNotOverlap` change.

### Freshness

- **After each save** the cards are read again. The read runs tiers 1 and
  2 on the saved text, on the background lane, so copied passages are
  current without touching the filed report.
- **Run verbatim...** in the Filters menu runs the full scan after a
  dialog that quotes the last run's time (101-182 s on a large draft with
  a GPU). The time is kept beside the report, as `_support_run.py` does.
- A card whose words changed in the buffer is drawn dashed, "edited,
  re-checks after save"; only Rephrase works on it.
- The status dot reads "Verbatim 2 d" for the restatements' age, amber
  when some no longer match the draft.

### Webapp

- `cards/verbatimType.ts` and `cards/verbatim/`, following
  `cards/uncited/`; `additive`, tracked under its own name. Everything
  loads in the draft workspace's lazy chunk: the initial JS has almost no
  headroom under its 150,000-byte budget.
- Sort weight: copied 2.6, near copy 2.55, restated 2.3, accepted 0.
- Paper names cut short in a narrow title appear in full in the opened
  row, with the page.
- **Resizable panel.** `CardPanel` uses the shared `ResizableHandle`
  between the text and the cards. Minimum 320 px; the text keeps at least
  320 px, so a narrower window shrinks the panel without forgetting the
  chosen width. Width is remembered per view, beside the panel's other
  state; double-click resets it. The handle works by keyboard, as the
  others do. Below 640 px the cards stay under the text, and their box
  grows from 192 px to at most half the view's height.
- Cards must follow their lines while the text rewraps. Read view watches
  for this already; the build tests it in Edit view.

### CLI

- `review verbatim-cards <draft> [--json]`: every card, with its accept
  command.
- `review verbatim scan <draft> --line N`: the cards for the block holding
  line N, after the normal output, as `review provenance --line N`.
- `review verbatim scan <draft> --write --lexical`: the re-file above; the
  accept command printed for a card says to run it first when needed.

### Documentation

`docs/PLAGIARISM.md`, `docs/CLI.md`, `docs/REVIEW.md`, `docs/AGENDA.md`
(what can be accepted), `docs/web/REVIEW.md`, and the skill reference for
repairing a verbatim run if its wording on acceptance changes.
`docs/AUTHORSHIP.md`'s row for this issue says the fingerprint is on the
card read, not the scan.

## Constraints

- One PR for the issue, MINOR **9.31.0**, merged after #1533 (9.29.0) and
  #1540 (9.30.0). All three touch the policy rows, routes and schemas;
  this branch takes the next free policy row numbers when it merges.
- A release needs the owner's say-so.
- `verbatim_check` modules and functions stay under the size ratchets.

## Left to the builder

File split, test layout, exact message wording, and the panel handle's
internals.
