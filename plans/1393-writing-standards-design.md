# #1393: the structure and sentence rules of four scientific-writing standards

Status: **design; written 2026-12-03, approved by the owner on 2026-12-03**

Branch `1393-writing-standards`, from `origin/main` at `35e40c804`.
Written for whoever implements #1393 and for the owner. The issue body
is the starting spec; this file records where the owner's answers
(2026-12-03, in a brainstorming session) change it. Where the two
disagree, this file wins.

## Intent

A survey, thesis chapter or deep-research report should frame its
problem, order its information and end its argument the way a careful
reviewer expects, before a person has to point it out. Today's standards
come from technical-writing sources that cover the sentence and hardly
the argument; some §4 rules are stricter than the four references
(Williams & Bizup, Schimel, Zinsser, Turabian), and phrases all four
condemn go unreported.

The rules serve two kinds of text, and the owner wants both:

- **Text the author writes or pastes**, which WA-6's editor (#1272)
  lints inline with `draft style` findings.
- **Text a model writes**, as a guard against a later or local model
  drifting into these habits. Measured 2026-12-03, the 466k words in the
  owner's `content/drafts/` almost never match the issue's patterns,
  while the 9.2M words of parsed corpus papers match them often (for
  example 1,783 amplifiers, 513 wordy phrases, 316 "it is important to
  note that"). Most of the improvement to model-written drafts therefore
  comes from Parts A and C, not B.

## Goals

- §4 says old-before-new comes first, allows the passive for topic
  continuity and repeatable methods, and stops asking for short
  sentences for their own sake.
- The argument's shape (problem as condition and cost, question before
  objectives, a specific gap, limitations early, a sharper ending) is in
  the genre files and the drafting skills.
- The fixed phrases the references condemn are reported by `draft
  style`; those with one claim-preserving repair are fixed unattended.

## Non-goals

- No new gate. Every rule and check is advisory (SOUL.md, ARCHITECTURE.md
  Layer 4).
- No density or score is optimised (R3).
- No venue-style fields (see "Changes from the issue").
- No skill bench for Part C's skill edits (owner).

## Anti-goals

- A rule that makes the draft say something different. An `edit` rule
  whose repair can change strength, attribution or a number is a defect.
- A skill writing the author's argument fields. They are the author's
  words or nothing.
- Committed text from the four references. Only the citation, in
  INSPIRATION.md, and hand-written phrase lists.
- A fabricated, guessed or rewritten citekey anywhere, tests included.

## Changes from the issue (owner, 2026-12-03)

| Issue says | Decided |
| --- | --- |
| `CitationVerbTense` (B1) | **Dropped.** Past-to-present needs subject agreement, which the sentence decides |
| Venue-style fields in `scope.md` (pronoun, contractions, number style, *p* leading zero, dash style, e.g./i.e. comma, citation-verb tense, heading case) | **Dropped.** So are the three B1 rules they would have switched on: `DashSpacing`, `ExampleComma`, house `PValueZero`. `Journals.PValueZero` stays `review` |
| `WordyPhrases` beats `Microsoft.Wordiness` | **Kept, as the one exception to the overlap rule below.** `Microsoft.Wordiness` cannot be `edit`: it is vendored byte-identical, and its list swaps meaning ("eliminate" and "extract" to "remove", "inform" to "tell") |
| Overlaps between a new rule and an existing one | **The existing rule wins** (a `SHADOWED_BY` entry naming the existing rule), except `WordyPhrases` over `Microsoft.Wordiness` |
| "Update the matching rule messages" of `NegatedPair`, `PseudoCleft`, `ConclusionMarkers` | Vendored files cannot be edited. The new message lives in a `MESSAGES` override in `style_vendored.py` |
| B3 quotation check beside the style checks | **In `review quotation`**, as a second universe of spans: the draft's own prose quotations |
| `scope.md` fields; a missing field is reported | **Argument fields only**: `problem.condition`, `problem.consequence`, `question`, `key_terms`, `objections`. `dossier init` writes them **empty**. **Only the author fills them**; no skill writes them. An empty or absent field means its use is **skipped silently**; nothing reports it |
| Opening/Challenge/Action/Resolution outline "into the dossier" | A `## Arc` section of `scope.md`, **written by the skill**, placed **before `## Glossary`** |
| Calibrate each rule on `docs/examples/` drafts | **Calibrate on the parsed corpus text** (`content/docling/`), where the patterns occur. Record counts and false-positive classes only; never commit corpus text |
| Single PR | One branch, five slices, one PR carrying the MINOR bump |

## Approaches considered

1. **One branch, five slices, one PR (chosen).** Matches the owner's
   one-PR-per-issue rule and the issue's own "single PR".
2. Two PRs, prose (A+C) then code (B). Earlier review of the prose, but
   against the one-PR rule. Rejected.
3. Edit the vendored ai-tells messages in place. Breaks the
   byte-identical vendoring that `style_vendored.py` and
   `assets/vale/README.md` rely on. Rejected for an override map.

Where this file says "the issue's B1 table", "B2 table" or Part C, it
means the appendix at the end, a verbatim snapshot of the issue.

For the quotation check: extending `review quotation` (chosen) reuses its
matcher, three outcomes and agenda wiring, and keeps `draft style` a
text-only check that never opens the ledger. A new style check was
rejected because `style` would start depending on the corpus.

For the arc: `scope.md` (chosen) is already skill-written and read by
every reviser before an edit. A new `arc.md` would be a 12th dossier
file; a section in `sections.md` would put a prose block inside a parsed
table; not recording it leaves a reviser nothing to check against.
`outline.md` is ruled out: it is the author's, and a skill may not
rewrite it (DOSSIER.md).

## The design, by slice

Every slice runs the full suite and keeps line and branch coverage at
100%. Tests carry no comments (house style). At most two subagents at a
time, each in its own worktree, committing to this branch.

### S1. Standards text and vendored messages (Part A)

- `docs/WRITING-STANDARDS.md` §4: old-before-new is the primary sentence
  rule; active voice the default, the passive allowed for topic
  continuity and a repeatable method; "main clause early, a long
  sentence is fine when it does not sprawl" replaces "short sentences";
  a paragraph's point goes in its first or last sentence, never the
  middle; the four judgement rules (new information last, connectives
  only for a real relation, affirmatives over stacked negatives, one
  tense frame). The source line credits the four references.
- §4 habits list: contrast, pseudo-cleft and repeated openings are
  faults of frequency; the closing habit is a restatement that adds
  nothing; the objection habit separates an objection no reader holds
  from one a reader really holds, and answering the strongest real
  objection is required.
- §6: topic-string, linking and data-versus-inference reread prompts.
- §10 (`docs/writing-standards/figures.md`) and §13
  (`docs/writing-standards/tables.md`): a caption describes and does not
  interpret; a figure's scale neither exaggerates nor hides a contrast
  (reread only).
- §9: state the four-part test for `edit` (binary check; one fixed
  rewrite; cannot change the claim; no venue dependence). With venue
  fields dropped, condition 4 reads "a rule whose right form depends on
  a venue choice is not `edit`". Replace the "Short sentences" row.
- `style_vendored.py`: a `MESSAGES` map, rule to replacement message,
  applied before the section suffix, for `ai-tells.NegatedPair`,
  `ai-tells.PseudoCleft`, `ai-tells.ConclusionMarkers`. The messages
  name frequency or an empty restatement, never a ban. A test pins that
  every key is a rule in `SECTIONS`.
- `assets/vale/styles/chitragupta/Strawman.yml`: message narrowed as
  above (a house file, editable).
- `docs/INSPIRATION.md`: the four references, how each is used, which
  rules came from which. No quoted text.

### S2. Automatic fixes (B1, 13 rules, `edit`, level `warning`)

`DefectMarkers` (extended), `EmptyAmplifiers`, `Metadiscourse`,
`EvaluativeOpener`, `Redundancy`, `WordyPhrases`, `LightVerbs`,
`RangeWords`, `EtcAfterExample`, `AdverbHyphen`, `DecadeApostrophe`,
`ComprisedOf`, `InlineListColon`, with the matches, repairs and
exclusions in the issue's B1 table. `WordyPhrases` swaps "with the
exception of" to "except for" (not "except"), so a sentence-initial use
still reads.

Each rule: an original `.yml` in `assets/vale/styles/chitragupta/`, a
row in `assets/vale/README.md` and in §9, and three tests: the repair
output, that the repaired text no longer matches, and that a second
repair changes nothing. `SHADOWED_BY` gains
`"Microsoft.Wordiness": (..., "chitragupta.WordyPhrases")` and, for any
other overlap S2 or S3 finds, the new rule shadowed by the existing one.
`tests/core/draft/test_style_vendored.py` already fails on an
unrecorded overlap.

### S3. Findings for a person (B2, `review`, level `suggestion`)

`Amplifiers`, `Qualifiers`, `AttributedMetadiscourse`,
`GenericOpening`, `OpinionMarkers`, `ResearchNarrative`, `EffectSize`,
`DashOveruse`, `BlockListColon`, `VagueGap`, `WeakEnding`,
`LightVerbsGeneric`, `LongWord`, `Agentless`, `TrailingHedge`,
`DoubleNegative`, `ObservedAtEnd`, `ChainedWhich`, `CitationAsSubject`,
`SentenceNumeral`, `PositionalRef`, `Exclamation`, as the issue's B2
table states. Each is in `_ALWAYS_REVIEW` (or a `style_*.py` that
returns `repair: "review"` where a Vale pattern cannot express it:
`ResearchNarrative` across sentences, `CitationAsSubject` per
paragraph, `WeakEnding` last section only). Each has one positive and
one excluded test. A rule that duplicates an existing rule's findings
outright (likely `EffectSize` against `Journals.Significant`) is
dropped rather than shadowed, and the README says so.

**Calibration** (S2 and S3 rules): run every new rule over
`content/docling/` text and over `content/drafts/`; record, per rule, the
hit count and the false-positive classes in `assets/vale/README.md`. A
B1 rule with a false positive its exclusions cannot remove moves to B2.
No corpus or draft text is committed; the script that ran it is not
committed either (it reads private paths).

### S4. Checks in code (B3, `review`)

- **Table number** (`style_tables.py`): for a sentence with a
  `tableref`, report a numeral it states that occurs in none of that
  table's cells. Numbers are compared normalised (leading zero, trailing
  zeros, `%`, thousands separators).
- **Caption interprets** (`style_figures.py`, `style_tables.py`): a
  caption containing an evaluative word from a fixed list ("shows that",
  "demonstrates", "outperforms", "better", "clearly", "significant").
- **Key terms** (new `style_key_terms.py`, in `PYTHON_CHECKS`): when
  `scope.md`'s `key_terms` holds at least one term, report each body
  section in which none occurs. Empty or absent: no findings.
- **Prose quotations** (`review quotation`): each double-quoted span the
  draft writes (found by `core/quote_spans.py`, as `style_quotes.py`
  does) in a sentence that cites one or more citekeys is matched against
  those citekeys' parsed text with `_quotation_match`, allowing only an
  ellipsis and square-bracketed insertions. Found if any cited key
  contains it. Same three outcomes. A quotation that drops "not" or
  "never" is the case the tests must catch. The payload gains the prose
  spans beside the dossier `quote:` spans with their own universe
  (`no-prose-quotes` / `checked`), so a draft with no dossier can still
  be checked for prose quotations. `agenda`'s `misquoted_items` reads
  both. This changes the payload WA-3's view (#1269) types against;
  whichever merges second regenerates the types.
  - *Builder's call, recorded:* a span counts as a quotation when it
    has **four or more words**, so scare quotes and short quoted terms
    are skipped. LaTeX ``` ``...'' ``` spans count (thesis chapters are
    `.tex`), as `style_quotes.py` already treats them. A block quotation
    counts when its paragraph or the sentence that introduces it cites.
  - *Builder's call, recorded:* across several cited keys the verdict is
    `found` if any key finds it, else `absent` if any key is checkable
    and lacks it, else `unverifiable`. A prose span equal (after
    normalising whitespace and quote marks) to one of the dossier's
    `quote:` lines for the same key is checked once, under the dossier
    universe, so one error never gives two `misquoted` items.
  - *Builder's call, recorded:* a draft whose `scope.md` genre is
    `digest` is skipped by the prose universe; `review digest` already
    checks a digest's copied text.

### S5. Argument structure (Part C)

- `dossier/_create.py`: `scope.md`'s skeleton gains the five argument
  bullets, empty, after the existing bullets:
  `- problem.condition:`, `- problem.consequence:`, `- question:`,
  `- key_terms:`, `- objections:`. `key_terms` and `objections` take
  indented sub-bullets; an objection is `- <objection> -> <section
  heading>`. A parser in `dossier/` returns each field or `None`;
  malformed is treated as empty (never fatal).
- `## Arc`: four labelled paragraphs (Opening, Challenge, Action,
  Resolution), written by `survey-writer`, `thesis-chapter-writer` and
  `deep-research` at the outline step, inserted before `## Glossary`.
  The glossary parser and `dossier stamp` are checked against it by test.
- `docs/DOSSIER.md`: the argument bullets are the author's (no skill
  writes them; `agenda-reviser` already may not touch `scope.md`); `##
  Arc` is the skill's.
- Genre files (`docs/writing-standards/genres/` and each skill's
  `references/` copy): survey, thesis-chapter and deep-research get the
  introduction moves, question before objectives (ordered by
  importance), the gap as a specific unknown, limitations early, the
  ending; survey is ordered by concept. Textbook and tutorial get the
  teaching order.
- Skills: the three drafting skills read the argument fields if filled
  (frame the problem from `problem.*`, state `question`, answer each
  `objections` entry in its named section) and write `## Arc`; the
  reread checks that Opening, Challenge and Resolution alone carry the
  key points. No issue or PR numbers in skill files. No bench.
- **When the fields are filled (owner, 2026-12-03):** the author always
  runs `dossier init` before calling a drafting skill, and fills the
  argument fields then. The skill's own step-0 `dossier init` stays: it
  only creates missing files (`_create.py`'s `init`), so it is a no-op
  on the author's dossier and still works when no dossier exists. Step 0
  of `survey-writer`, `thesis-chapter-writer` and `deep-research` reads
  the five fields after that call; each empty one is skipped. A dossier
  created before this release has no such bullets and `init` does not
  add them; that reads as empty. `DOSSIER.md` and
  `.claude/skills-common/references/genre-steps.md` §2 describe the
  author-first order. `draft-reviser` is not changed.
- *Builder's call, recorded:* `review-digest` is untouched by Part C:
  a digest gets no `## Arc` and no survey framing, though it runs
  survey-writer's workflow. Its skill says so in one line.

## Conflicts with work in flight

- **WA-6 (#1272):** both change `DOSSIER.md`, dossier validation,
  `dossier status` and the same three skills (`picks:` in `outline.md`
  there). Textual rebase only; no shared field.
- **WA-3 (#1269):** the `review quotation` payload change above.
- **WA-4 (#1270):** none in code. An agenda baseline taken before this
  release counts fewer finding classes, so the first `--baseline` run
  after upgrading rises and `agenda-reviser` stops. The CHANGELOG says
  to take a fresh baseline.
- **WA-5 (#1271), WA-7 (#1273):** none; no new verb or flag.
- All: version and CHANGELOG lines.

## Left to the builder

- Exact regexes and exclusion lists, within the issue's tables.
- Final wording of §4, §6, the messages and the genre files.
- Which `style_*.py` module hosts each B2 rule that Vale cannot express.
- How the repair tests apply a rule's swap (a small helper is fine).

## Appendix: the issue's rule tables and Part C (snapshot of #1393, 2026-12-03)

Copied verbatim from the issue so the builder has the tables in the
repo. The sections above override this appendix wherever they differ
(dropped rules, dropped venue fields, `WordyPhrases` swap, the quotation
check's home, the `scope.md` fields, the arc's location, calibration on
corpus text). Headings are re-levelled to sit under this one.

### B1. Mechanical fixes (`edit`)

| Rule | Section | Matches | The one repair | Exclusions and conditions |
| --- | --- | --- | --- | --- |
| `DefectMarkers` (extended) | §2 | "undoubtedly", "there is no question that" | Delete; upper-case the next word if it now opens the sentence | Quotations exempt, as today |
| `EmptyAmplifiers` | §4 | "really", "certainly" | Delete | "certainly" inside a quotation or title. The magnitude words go to `Amplifiers` in B2 |
| `Metadiscourse` | §4 | "it is important to note that", "it is interesting to note that", "it is worth noting that", "it should be noted that", "it should be pointed out that", "I might add" | Delete the phrase, including "that"; upper-case the next word if sentence-initial | Only the forms ending in "that"; "note that" alone is never matched, since mathematics uses it |
| `EvaluativeOpener` | §4 | sentence-initial "Interestingly,", "Importantly,", "Notably," | Delete with its comma; upper-case the next word | Only sentence-initial with a comma. "surprisingly" stays in B2, because it asserts an expectation |
| `Redundancy` | §4 | "each and every", "period of time", "past history", "end result", "final outcome", "close proximity", "revert back", "combine together" | `swap` to "each", "period", "history", "result", "outcome", "proximity", "revert", "combine" | Phrasal verbs with a technical sense ("set up", "separate out") are never listed |
| `WordyPhrases` | §4 | "for the purpose of", "with the exception of", "in the event that", "prior to", "subsequent to" | `swap` to "for", "except", "if", "before", "after" | Phrases only. Single long words (assistance, remainder, utilization) are in B2: "remainder" is a mathematical term. Where `Microsoft.Wordiness` reports the same words, this rule wins and the vendored finding is dropped, as `assets/vale/README.md` already does for overlaps |
| `LightVerbs` | §4 | a fixed table of exact forms: "make/made a decision", "reach/reached a conclusion", "give/gave consideration to", "provide/provided assistance to", "has/had an effect on" | `swap` to "decide/decided", "conclude/concluded", "consider/considered", "help/helped", "affects/affected" | Exact strings only, each tense listed. Verbs whose spelling varies by dialect ("analyse"/"analyze") are left to the generic pattern in B2 |
| `RangeWords` | §4 | "from 45–50", "between 45–50" (hyphen or en dash) | "from 45 to 50", "between 45 and 50" | Numerals on both sides only |
| `EtcAfterExample` | §4 | "such as", "including" or "e.g." followed by a list that ends in "etc." | Delete "etc." and the comma before it | Within one sentence and outside parentheses that open after the list |
| `AdverbHyphen` | §4 | `\b\w+ly-\w+` | Replace the hyphen with a space | Exception list: family-, early-, only-, friendly-, supply-, holy-, July-, and any term in `content/style_exceptions.toml` |
| `DecadeApostrophe` | §4 | `\b\d{4}'s\b`, `\b\d{2}'s\b` | Drop the apostrophe | — |
| `ComprisedOf` | §4 | "is/are/was/were comprised of" | "comprises/comprise/comprised/comprised" | — |
| `InlineListColon` | §4 | a colon directly after "are", "is", "include(s)", "such as", "consists of", with the list continuing on the same line | Delete the colon | A colon before a line break (a bulleted list) is in B2 |
| `DashSpacing` | §4 | an em dash with spaces, or a spaced en dash, against the recorded dash style | Respace to the recorded style | Runs only when `scope.md` records the dash style |
| `ExampleComma` | §4 | "e.g." or "i.e." not followed by a comma | Add the comma | Runs only when `scope.md` records the comma convention (common in en-US, often omitted in en-GB) |
| `CitationVerbTense` | §4 | `\citet{…}` or `[@key]` followed by a verb from a fixed list (show, find, propose, report, argue, demonstrate, suggest, observe, measure) in the tense the venue does not use | `swap` to the recorded tense | Runs only when `scope.md` records the tense. The draft's own results are never touched |
| `PValueZero` (house twin) | §4 | *p* < .05 or *p* < 0.05 against the recorded convention | Add or drop the leading zero | Runs only when `scope.md` records it. `Journals.PValueZero` stays as the `review` default when nothing is recorded |

### B2. Findings for a person (`review`)

| Rule | Section | Matches | Why it cannot be `edit` |
| --- | --- | --- | --- |
| `Amplifiers` | §4 | "substantially", "dramatically", "highly", "considerably", "markedly" | The repair is the number, which needs the evidence; "highly conserved" and "highly parallel" are terms |
| `Qualifiers` | §4 | "sort of", "kind of" (not after a/this/what), "somewhat", "more or less", "in a sense", "arguably", "surprisingly", "decidedly" | Deleting a qualifier strengthens the claim |
| `AttributedMetadiscourse` | §4 | `^It has been (shown\|suggested\|argued\|proposed) that`, "there is evidence that" | The repair is a citation, which is evidence |
| `GenericOpening` | §4 | "in recent years", "in today's", "nowadays", "for centuries", "since the dawn of", "throughout history", "has received (considerable\|growing\|increasing) attention", "has become increasingly", a dictionary definition ("is defined by Webster/Oxford"), "this (paper\|chapter\|report\|section) (discusses\|explores\|looks at\|is about)" | A temporal opener is sometimes a real claim, and the repair is a new first sentence |
| `OpinionMarkers` | §4 | sentence-initial "In my opinion", "In our opinion", "I think that", "I believe that", "I feel that" | Deleting it changes the stance the sentence takes |
| `ResearchNarrative` | §4 | "First,? (I\|we) (searched\|read\|looked at\|consulted\|collected)", "Then (I\|we)" across consecutive sentences | The repair is reordering by the reader's logic. Tutorials are exempt |
| `EffectSize` | §7 | "significant(ly)" in a sentence with no number other than the *p*-value; "no significant (effect\|difference)" | The repair is the effect size or the test's power, which needs the evidence; "no significant effect" may need to become "no detectable effect" only if the source supports it |
| `DashOveruse` | §4 | more than one pair of em dashes in one sentence | Which pair becomes commas or parentheses is a choice |
| `BlockListColon` | §4 | a colon after "are", "is", "include(s)" before a line break | The repair is "the following" or a rewritten lead-in |
| `VagueGap` | §7 | "little is known", "remains poorly understood", "has not been well studied", "few studies have" | The repair is naming the specific unknown |
| `WeakEnding` | §7 | "more research is needed", "may provide new insights", "deserves further study" (last section only) | The repair is a concrete next question |
| `LightVerbsGeneric` | §4 | `(conduct\|perform\|carry out\|undertake)\w* (a\|an\|the) \w+(tion\|ment\|sis\|ance) (of\|on\|into)`, "is capable of" | The verb form, and sometimes the spelling, depend on the sentence and dialect |
| `LongWord` | §4 | assistance, remainder, utilization, numerous, facilitate | Technical senses ("remainder" in division) |
| `Agentless` | §4 | "a decision was made", "mistakes were made", "it was decided" | The repair names the actor |
| `TrailingHedge` | §4 | a sentence ending ", it would seem.", ", at least.", ", however." | Moving "however" to the front lower-cases the next word, which may be a name; deleting a hedge strengthens the claim |
| `DoubleNegative` | §4 | `not (un\|in\|non)\w+`, "not without", "not fail to" | "not independent" is a real statistical claim |
| `ObservedAtEnd` | §4 | `(was\|were) (observed\|found\|detected)\.$` | The repair reorders the sentence |
| `ChainedWhich` | §4 | `, which[^.;]*, which` | The repair restructures the sentence |
| `CitationAsSubject` | §11 | a sentence opening `\citet{` or `Name et al. (YYYY) found`, counted per paragraph | A two-author contrast is legitimate |
| `SentenceNumeral` | §4 | a sentence opening with a numeral | Spelling out "2024" or "5 ms" is wrong; the usual repair is a recast |
| `PositionalRef` | §4 | "table below", "figure above", "shown below", "see above" | The repair is a `tableref`/`figureref`, which needs the id |
| `Exclamation` | §4 | `!` in prose, outside code, math and `![` | Rare enough to read each one |

### B3. Checks that need code beyond a Vale pattern (`review`)

- **The number the introducing sentence names is in the table.** For
  each sentence with a `tableref`, does any numeral it states occur
  among that table's cells? This makes part of §13's "whether that
  sentence explains the table" decidable. It goes beside
  `chitragupta/core/draft/style_tables.py`.
- **A quotation matches its source**, with an ellipsis and square
  brackets as the only permitted edits. Each quoted span inside a
  citation's sentence is compared with the parsed text of that citekey's
  PDF in the ledger, reusing the verbatim-scan matcher. A quotation that
  drops a "not" or "never" is the case to catch.
- **Each section uses the claim's key terms.** Given a `key_terms:` list
  in `scope.md`, report a body section in which none of them occurs.
  Binary per section; the repair is writing, so it is never `edit`.
- **A caption does not interpret.** Report a figure or table caption
  containing an evaluative word from a fixed list ("shows that",
  "demonstrates", "outperforms", "better", "clearly", "significant").
  It goes beside `style_figures.py` and `style_tables.py`.

### C. Argument structure in the genre files and outline steps

- `genres/survey.md`, `genres/thesis-chapter.md`,
  `genres/deep-research.md`:
  - the introduction moves: shared context → turn → problem as condition
    plus cost → claim;
  - the research question stated before the objectives ("to learn X,
    we did Y"), and the objectives ordered by importance, not by the
    order the work was done;
  - the gap stated as a specific unknown;
  - limitations early;
  - the ending returns to the opening's problem with a sharper claim,
    its significance and a concrete next question, and introduces no new
    idea.
- `genres/survey.md`: sections ordered by concept, never paper by paper
  or chronologically.
- `genres/textbook-chapter.md` and `genres/tutorial.md`: teaching order.
  Start from the one fact the reader needs before anything else can be
  learned, then widen; gather more examples than the section needs and
  keep the best.
- Outline step of `survey-writer`, `thesis-chapter-writer` and
  `deep-research`: write an Opening / Challenge / Action / Resolution
  outline into the dossier before drafting. The reread checks that the
  Opening, Challenge and Resolution alone carry the key points.
- Dossier `scope.md`: optional fields whose *presence* is the only thing
  checked:
  - `problem.condition:` and `problem.consequence:`, which give the
    problem statement;
  - `question:`, the research question the objectives serve;
  - `key_terms:`, four or five terms from the claim, read by the B3
    key-term check;
  - `objections:`, each entry naming the section that answers it.
- Dossier `scope.md`, beside `language:`, venue-style fields, so the
  choices the references disagree on are recorded once rather than
  re-decided per section. The four marked † switch on a B1 `edit` rule
  when recorded:
  - pronoun (`we` / `the author` / `you`);
  - contractions;
  - number style (numerals throughout, or spelled out below ten or below
    one hundred);
  - † the leading zero on a *p*-value;
  - † dash style (closed em dash or spaced en dash; follows the dialect
    by default);
  - † the comma after "e.g." and "i.e."; whether they appear outside
    parentheses;
  - † citation-verb tense (present or past);
  - heading case.
