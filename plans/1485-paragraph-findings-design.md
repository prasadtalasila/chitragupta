# Paragraph-level repetition findings in `draft style`

Status: **design, awaiting the owner's approval.** Written 2026-12-22 for issue
[#1485](https://github.com/prasadtalasila/chitragupta/issues/1485) (CW-3), on
branch `1485-paragraph-findings` from `main` at 9.32.0. One PR, a MINOR bump.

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
| "the same claim", undefined | word overlap and embeddings tie (average precision 0.52 and 0.54); embeddings add about 9 s to a 2 s command | same citekey and word overlap |
| `cut-candidate` | 0 real among the 24 strongest hits | dropped |
| `repeated-opener` on one word | mostly "Exercise 1, Exercise 2" and bold labels | two words, labels and exercise sections skipped: 5 hits |
| `flat-rhythm` by shape and length | 4 paragraphs at ±15 % over 5 sentences, 19 at ±25 % | length only, ±15 %, 5 sentences |

At the chosen overlap (Jaccard 0.2) `labored-point` flags 16 pairs: 7 clear, 4
partial, 5 wrong. It therefore misses half the clear restatements. One reader
labelled the pairs and the threshold was chosen on the same drafts, so these
numbers flatter the rule. The 16 pairs are 16 findings, each of two paragraphs
and one citekey.

The scripts, scores and labels are in `~/bench-runs/cw3-paragraphs` on the
owner's host. They quote unpublished drafts, so they are never committed. The
overlap used `registry.split_sentences`, citations removed, then `_norm` and
`stem_filter` as `_evidence_check.py` uses them, compared as sets. Ship the
same steps, or the threshold means something else.

## The three findings

All are `repair="review"`: `agenda-reviser` never works them unattended, and
`review agenda` lists them for a person. This narrows the issue, which let the
binary ones be repaired when a person asked. `flat-rhythm` is a continuous
measure, so R3 forbids optimising it in any case.

| Rule | Fires when | `match` |
| --- | --- | --- |
| `chitragupta.LaboredPoint` | two or more paragraphs of a level-2 section each hold a sentence citing the same key, and the sentences' stemmed content words overlap by Jaccard 0.2 or more | the shared citekeys, sorted, joined by commas |
| `chitragupta.RepeatedOpener` | three or more paragraphs under one heading, and at least half of them, open with the same two words | the two words |
| `chitragupta.FlatRhythm` | five consecutive sentences of one paragraph each within 15 % of their mean length in words | the first sentence's opening words |

- A "section" for `LaboredPoint` includes its subsections. `RepeatedOpener`
  uses the nearest heading of any level.
- Linked paragraphs join, whichever citekey links them, so a pair sharing two
  keys is one finding, and a chain of three paragraphs is one finding.
- Citations are removed before words are compared or counted.
- Skipped everywhere: tables, captions, lists, code, block quotations, the
  references section, and drafts whose recorded genre is `digest`, whose body
  is the papers' own words.
- Skipped by `RepeatedOpener`: a leading bold label or `\paragraph{}`, and
  sections of exercises, solutions, objectives, summaries, questions or a
  glossary.
- LaTeX tables must be excluded by environment. The benchmark's first pass
  read a `tabular` as prose.

The rules go in a new `chitragupta/core/draft/style_paragraphs.py`, added to
`PYTHON_CHECKS`.

## Identity and dismissal

One finding has **one occurrence**, however many paragraphs it names, so one
dismissal covers it all. Today an occurrence id hashes the sentence around it.
A finding may now carry `basis`, the compared sentences in draft order (for
`RepeatedOpener`, the openings), and the id hashes that instead. An edit to any
compared sentence therefore changes the id and lapses the dismissal; an edit
elsewhere does not. `basis` is internal and never reaches the payload.

The paragraphs are listed on the occurrence as `places: [{line, text}]`, the
first being the occurrence's own `line`. A place is named by its **line**, as
every other style finding is; there are no paragraph numbers to miscount.

Findings group by rule and match, and `group()` copies a Python-side finding's
extra keys to the group. The same citekey laboured in two sections is one group
of two occurrences, so `places` and `suggestions` must go on the occurrence,
and `message` must stay true of every occurrence in the group.

## Suggestions

An occurrence may carry `suggestions`, a list. Each has a `source`.

**`source: "rule"`** is always present, costs nothing and is the same every
run:

| Rule | Text | Extra fields |
| --- | --- | --- |
| `LaboredPoint` | "Trim the repeat at line 125." One for each paragraph after the first | `line`; `keep_citations`, keys in the repeating sentence that no other sentence of the finding's paragraphs cites; `new_words`, its content words found in no earlier compared sentence, in the order written |
| `RepeatedOpener` | "Reword some of these openings, or keep them if the parallel is deliberate." | none |
| `FlatRhythm` | "Join or split a sentence here to vary the length." | `line` |

It never says "delete". Cutting the whole later sentence would have removed a
citation from the paragraph in 4 of the 14 clear cases, and about half the
sentence's words were new.

**`source: "agent"`** exists only for `LaboredPoint`, the only rule it was
measured on. The agent hands it in:

```text
draft style suggest <draft> <id> --rewrite TEXT        the last paragraph, rewritten
draft style suggest <draft> <id> --not-a-repeat REASON
```

The agent writes, the core checks and stores. The text is an argument and not
stdin: the terminal policy refuses a piped chitragupta command under Codex and
OpenCode (`core/policy/terminal.py`), and asks for each one elsewhere. A
single-quoted argument is a plain command, as `dismiss --reason` is. It is one
line; whitespace is not significant in a paragraph.

A finding of three or more paragraphs takes a rewrite of the last one. Once
that is edited, the finding is derived again from the rest. The command
refuses:

- an id that is not a live `LaboredPoint`, or a draft with no dossier;
- empty text;
- a citekey or a number found in none of the finding's paragraphs;
- a rewrite that drops a citation no earlier paragraph of the finding holds.

It cannot see broken wording. In the benchmark 3 of 6 rewrites read had a
dangling reference ("Both positions", with one left), so the card offers Copy
and not Apply. A `--not-a-repeat` opinion is shown on the card and never hides
or dismisses the finding.

Suggestions live in the draft's dossier as `style-suggestions.jsonl`, one line
per suggestion: `id`, `kind` (`rewrite` or `not-a-repeat`), `text`,
`fingerprint` and `date`. The latest line for an id wins. The fingerprint
covers the full text of every paragraph the finding names. If any changes, the
suggestion is not shown.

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
- `draft style` prints the same places and suggestions under the finding. In
  the CLI a person asks their agent, and `draft style suggest --help` carries
  the instructions it needs.

## What it touches

- **Core:** `style_paragraphs.py`, `style_suggestions.py` (store and checks),
  `basis` and `places` in `style_occurrences.py`, `StyleFinding`'s types,
  `style_actions.py`, `style_report.py`.
- **CLI and policy:** the `suggest` verb beside `fix`, `dismiss` and
  `restore`; a draft-bound tier-4 policy row beside theirs (`rows.py`,
  `terminal_rows.py`'s `STYLE_VERBS`), `style-suggestions.jsonl` among the
  files only a command writes (`draft_paths.py`), and a test that the quoted
  form is accepted under Claude Code, Codex and OpenCode. A citation, slash or
  LaTeX command inside the text must not be read as a path.
- **Webapp:** the style card's detail, `findings.ts`, and the repeat of the
  style run at a turn's end in `DraftEditor.vue`. The `suggest` verb is the
  agent's, so it takes an AGENT parity entry and no button of its own.
- **Registered (R10):** every place a `draft style` rule is named: CLI.md,
  `assets/vale/README.md`, WRITING-STANDARDS.md, the generated schemas.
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
2. `FlatRhythm` measures length, not shape, at the stricter ±15 %.
3. Digests are exempt.
4. The rewrite may not add a number, as well as a citekey.
5. Places are named by line, not by paragraph number.
6. The agent passes its text as an argument, so it works in every harness.
7. The style run repeats when an agent turn ends.

## Success

- [ ] Fixtures for all three rules, including a LaTeX table, an exercise list,
      a digest and a three-paragraph chain.
- [ ] False-positive rates on this project's drafts, re-measured with the
      shipped code and recorded in `assets/vale/README.md`. `FlatRhythm`'s
      hits are read then; if most are not worth showing, it is dropped and the
      owner told. If more than half of `LaboredPoint`'s hits are neither clear
      nor partial restatements, the owner decides before it ships.
- [ ] A dismissal survives an edit elsewhere and lapses on an edit to a
      compared sentence; a suggestion lapses on an edit to either paragraph.
- [ ] `agenda-reviser` never receives one of these as unattended.
- [ ] 100 % line and branch coverage.
