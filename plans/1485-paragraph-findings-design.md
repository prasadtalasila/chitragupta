# Paragraph-level repetition findings in `draft style`

Status: **design, awaiting the owner's approval.** Written 2026-12-22 for issue
[#1485](https://github.com/prasadtalasila/chitragupta/issues/1485) (CW-3), on
branch `1485-paragraph-findings` from `main` at 9.32.1. One PR, a MINOR bump.
Reviewed by a Fable subagent the same day; its blocker and majors are folded in.

**Written for** whoever plans and builds #1485. **Assumed:** style findings,
their ids and dismissals (`chitragupta/core/draft/style_occurrences.py`,
`style_dismissed.py`, #1479), the margin cards
(`frontend/src/cards/style/`), and AUTO-IMPROVEMENT.md's R2, R3 and R10.
**Not covered here:** applying a rewrite with one click, and crediting it to
the agent; both belong to #1483.

## Why

Writers in Chakrabarty et al. (C&C '24, Tables 6 and 8, §6.6) named repetition
as one of four weaknesses of model prose, and asked to be shown where a point
was laboured. Every `draft style` rule reads a line, a sentence or one
paragraph, so none can see it.

**Goals.** Show an author where a section repeats itself, with a suggested
change they can judge. Work the same in the CLI and the webapp.

**Non-goals.** No embeddings, no one-click apply, no finding across sections.

**Anti-goals.** Never edit a draft unattended. Never let a suggestion remove a
citation unnoticed. Never call a model from `chitragupta/core/`.

## What the benchmark changed

Measured on 24 drafts of the owner's project, 2,161 paragraphs outside the
digests. Pairs of sentences sharing a citekey within one level-2 section were
labelled without their scores: 14 clear restatements, 17 partial, 128 distinct.

| Issue text | Measured | Design |
| --- | --- | --- |
| `labored-point` at 3 or more paragraphs | all 14 clear restatements span exactly 2 | 2 or more |
| "the same claim", undefined | word overlap and embeddings tie (average precision 0.52 and 0.54); embeddings added about 9 s to a 2 s command, timed once | same citekey and word overlap |
| `cut-candidate` | 0 real among the 24 strongest hits | dropped |
| `repeated-opener` on one word | mostly "Exercise 1, Exercise 2" and bold labels | two words, labels and exercise sections skipped: 5 hits, 3 of them artefacts and 2 deliberate parallels |
| `flat-rhythm` by shape and length | 3 paragraphs with every sentence within 15 % of the mean of 5: 1 a deliberate list, 2 arguably flat | length only, 15 %, 5 sentences |

At the chosen overlap (Jaccard 0.2) `LaboredPoint` flags 16 pairs: 7 clear, 4
partial, 5 wrong. Each is one pair of paragraphs sharing one citekey. It misses
half the clear restatements that share a citekey; those that share none were
not sampled. One reader labelled the pairs and the threshold was chosen on the
same drafts, so these numbers flatter the rule. The threshold is also sharp:
0.19 flags 18 and 0.21 flags 12, with 7 and 6 clear.

A local model asked whether each flagged pair was a repeat rejected all 5 wrong
ones and at most 1 of the 7 clear ones. That is why its opinion is
shown on the card.

The scripts, scores and labels are in `~/bench-runs/cw3-paragraphs` on the
owner's host. They quote unpublished drafts, so they are never committed. The
overlap used these steps. Ship the same ones, or the threshold means something
else:

1. paragraphs from `style_profile.draft_blocks`, but a `.tex` paragraph's words
   read from the file, as `draft_blocks` blanks its citations;
2. only paragraphs of 12 or more words that do not start as a list, table,
   figure, caption, code or display equation;
3. sentences from `registry.split_sentences`, citekeys from
   `extract_citekeys_from_line`;
4. citations removed, then `_norm` and `stem_filter` as `_evidence_check.py`
   uses them, compared as sets.

## The three findings

All are `repair="review"`: `agenda-reviser` never works them unattended, and
`review agenda` lists them for a person. This narrows the issue, which let the
binary ones be repaired when a person asked. `flat-rhythm` is a continuous
measure, so R3 forbids optimising it in any case.

| Rule | Fires when | `match` |
| --- | --- | --- |
| `chitragupta.LaboredPoint` | two paragraphs of a level-2 section each hold a sentence citing the same key, and the sentences' stemmed content words overlap by Jaccard 0.2 or more | the earlier sentence's first six words |
| `chitragupta.RepeatedOpener` | three or more paragraphs under one heading, and at least half of them, open with the same two words | the two words |
| `chitragupta.FlatRhythm` | five consecutive sentences of one paragraph each within 15 % of their mean length in words | the first sentence's opening words |

- A "section" for `LaboredPoint` includes its subsections. `RepeatedOpener`
  uses the nearest heading of any level.
- A `LaboredPoint` finding is one **pair** of paragraphs, taken at its most
  similar pair of sentences. Three paragraphs making one point give up to three
  findings. Joining them would let a new paragraph change the id of a finding
  already dismissed, and the benchmark holds no such chain.
- Citations are removed before words are compared or counted.
- Skipped everywhere: tables, captions, lists, code, block quotations, the
  references section, and drafts whose recorded genre is `digest`, whose body
  is the papers' own words.
- Skipped by `RepeatedOpener`: a leading bold or italic label or
  `\paragraph{}`, an opening that is a `\ref` or a maths symbol, and
  sections of exercises, solutions, objectives, summaries, questions or a
  glossary.
- LaTeX tables must be excluded by environment. The benchmark's first pass
  read a `tabular` as prose.

The rules go in a new `chitragupta/core/draft/style_paragraphs.py`, added to
`PYTHON_CHECKS`.

## Identity and dismissal

Each finding is **one occurrence**, so one dismissal covers both paragraphs.
Today an occurrence id hashes the sentence around it. A finding may now carry
`basis`, the compared sentences in draft order with citations removed (for
`RepeatedOpener`, the openings), and the id hashes that instead. An edit to a
compared sentence therefore changes the id and lapses the dismissal; an edit
elsewhere, a new paragraph or a renamed citekey does not. `basis` is internal
and never reaches the payload.

The paragraphs are listed on the occurrence as `places: [{line, text}]`, the
first being the occurrence's own `line`. A place is named by the **line** its
sentence starts on, as other style findings are; there are no paragraph numbers
to miscount.

Findings group by rule and match, and `group()` copies a Python-side finding's
extra keys to the group. Two occurrences may share a group, so `places` and
`suggestions` must go on the occurrence, and `message` must stay true of every
occurrence in the group.

## Suggestions

An occurrence may carry `suggestions`, a list. Each has a `source`.

**`source: "rule"`** is always present, costs nothing and is the same every
run:

| Rule | Text | Extra fields |
| --- | --- | --- |
| `LaboredPoint` | "Trim the repeat at line 125." | `line`; `keep_citations`, keys in the repeating sentence that no other sentence of the two paragraphs cites; `new_words`, its content words not in the earlier sentence, in the order written |
| `RepeatedOpener` | "Reword some of these openings, or keep them if the parallel is deliberate." | none |
| `FlatRhythm` | "Join or split a sentence here to vary the length." | `line` |

It never says "delete". Cutting the whole later sentence would have removed a
citation from the paragraph in 4 of the 14 clear cases, and about half the
sentence's words were new.

**`source: "agent"`** exists only for `LaboredPoint`, the only rule it was
measured on. The agent hands it in:

```text
draft style suggest <draft> <id>                  the later paragraph, rewritten
draft style suggest <draft> <id> --not-a-repeat   why it is not a repeat
```

Either way the agent first writes its text with its file tool to
`style-rewrite.md` in the draft's dossier, and `suggest` reads that file, checks
it, stores the result and removes the file. The text never goes on the command
line. Measured with the policy functions: a quoted argument holding
`\citep{key}` or `$t$` is denied in the webapp and in all three terminals, and
a piped line is refused under Codex and OpenCode. A line naming only the draft
and the id is accepted everywhere. The agent writes, the core checks and
stores, and a refused rewrite stays in the file to be corrected.

The command refuses:

- an id that is not a live, undismissed `LaboredPoint`;
- a missing or empty file;
- a citekey or a number the later paragraph does not hold;
- a lost citation, by **count**. Each key must be cited at least as often as in
  the rest of the later paragraph, outside the repeating sentence, and at least
  once if the earlier paragraph does not cite it.

A count still cannot see a citation moved to a different claim or a dropped page
number, so the card shows the paragraph's citations before and after, as
written.

It cannot see broken wording. In the benchmark 3 of 6 rewrites read had a
dangling reference ("Both positions", with one left), so the card offers Copy
and not Apply. A `--not-a-repeat` opinion is shown on the card and never hides
or dismisses the finding.

Suggestions live in the draft's dossier as `style-suggestions.json`, written
only by the command: for each id its `kind` (`rewrite` or `not-a-repeat`),
`text`, `fingerprint` and `date`. A new one replaces the old, and each write
drops those whose finding is gone. The fingerprint covers the full text of both
paragraphs in draft order. If it no longer matches, the suggestion is not
shown.

## What a person sees

```text
Laboured point    lines 91 and 125 · same citation
  91   "…most were prototypes giving real-time observability…"
  125  "…reaches the same verdict from a different sample…"

Trim the repeat at line 125.
  Keep these citations: none only cited here
  Only said here: same, verdict, different, sample, control

[Go to 91] [Go to 125] [Ask agent] [Dismiss]

Agent's rewrite of line 125: "…"      [Copy]
  Citations before: [@a], [@b, p. 12]   after: [@b, p. 12]
```

- The citations line is always shown, in the card and in the CLI.
- **Go to** moves the editor to that place.
- **Ask agent** fills the agent box through `useFillPrompt`, naming the draft,
  the id and the `suggest` command. The person reads it and presses Send.
  Nothing is sent for them. It is disabled while the editor has unsaved
  text, with "Save first", because the agent reads the file on disk.
- When an agent turn ends and the editor has no unsaved text, the style run
  repeats, so a new suggestion appears without a reload. With unsaved text it
  appears after the next Save, when the style run repeats already.
- **Copy** copies the rewrite. Nothing is inserted.
- A `not-a-repeat` opinion takes the rewrite's place, at the same prominence:
  "Agent: not a repeat, because …".
- The style hook shows every finding to the agent after each write, and the
  drafting skills run `draft style` too. Each message therefore ends "For the
  author to decide; do not edit for this unasked."
- `draft style` prints the same places and suggestions under the finding. In
  the CLI a person asks their agent, and `draft style suggest --help` carries
  the instructions it needs.

## What it touches

- **Core:** `style_paragraphs.py`, `style_suggestions.py` (store and checks),
  `basis` and `places` in `style_occurrences.py`, `StyleFinding`'s types,
  `style_actions.py`, `style_report.py`.
- **CLI and policy:** the `suggest` verb beside `fix`, `dismiss` and
  `restore`; a draft-bound tier-4 row beside theirs, in `rows.py`,
  `binding.ROLES` and `terminal_rows.py`'s `STYLE_VERBS`;
  `style-rewrite.md` in `FILE_TOOL_DOSSIER` and `style-suggestions.json` in
  `COMMAND_DOSSIER`; a test of the command and of the file write under Claude
  Code, Codex, OpenCode and the webapp.
- **Dossier:** snapshots, rollback and export take the store with the folder;
  the plan checks that, and that `draft carry` leaves it behind.
- **Webapp:** the style card's detail, `findings.ts`, and the repeat of the
  style run at a turn's end in `DraftEditor.vue`. The `suggest` verb is the
  agent's, so it takes an AGENT parity entry and no button of its own.
- **Registered:** every place a `draft style` rule is named: CLI.md, AGENDA.md,
  AGENTS.md, `assets/vale/README.md`, WRITING-STANDARDS.md, the generated
  schemas. R10's table is for review aids; the issue asks for the same sweep.
- **Docs:** the roadmap row moves out, INSPIRATION.md credits the paper, and
  AUTHORSHIP.md's #1485 row is corrected (below).

## Known limit: who is credited

A rewrite the author copies and pastes is recorded in the authorship journal
as the author's words, although an agent wrote it. AUTHORSHIP.md says #1485
needs nothing from that design, which was true before the model step joined
this issue. #1483 brings accepted suggestions credited to the run that wrote
them. Until then AUTHORSHIP.md states the gap.

## Approaches considered

| How the model step runs | Trade-off | |
| --- | --- | --- |
| **A. The agent writes, the core checks and stores** | works in the CLI and the webapp with any agent; needs an agent turn | **chosen by the owner** |
| B. The webapp runs a hidden agent turn | smoother, but webapp-only and spends tokens out of sight | |
| C. The core calls a model directly | fastest, but adds keys, network access and a model dependency to the core | |

## Decided by the owner, 2026-12-22

Review-only findings; one dismissal per finding; a card with the suggestion,
jumps and Dismiss; the rule-written trim and the model step both in this PR;
word overlap and no embeddings; two paragraphs; `cut-candidate` dropped; two
words for `RepeatedOpener` with labels and exercises skipped; approach A.

## Calls made here, open to correction

1. The model step covers `LaboredPoint` only.
2. `FlatRhythm` measures length, not shape.
3. Digests are exempt, when `scope.md` records the genre.
4. The rewrite may not add a number, as well as a citekey.
5. Places are named by line, not by paragraph number.
6. The agent hands its text over in a dossier file, which works in every
   harness.
7. The style run repeats when an agent turn ends.
8. A finding is a pair of paragraphs, never a chain.

## Open for the owner

Whether `RepeatedOpener` and `FlatRhythm` belong in this PR. On these drafts
they give 2 and 3 real hits in 2,161 paragraphs, and about 2 of the 5 are worth
an author's time. Recommended: ship `LaboredPoint` alone and leave the other two
on the roadmap with these numbers.

## Success

- [ ] Fixtures for every rule shipped, including a LaTeX table, an exercise
      list, a digest and three paragraphs making one point.
- [ ] False-positive rates on this project's drafts, re-measured with the
      shipped code and recorded in `assets/vale/README.md`. If more than half
      of `LaboredPoint`'s hits are neither clear nor partial restatements, the
      owner decides before it ships.
- [ ] A dismissal survives an edit elsewhere and lapses on an edit to a
      compared sentence; a suggestion lapses on an edit to either paragraph.
- [ ] A rewrite that drops one of two citations of a key is refused when the
      other claim still needs it.
- [ ] `agenda-reviser` never receives one of these as unattended.
- [ ] 100 % line and branch coverage.
