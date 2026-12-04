# RP-5: a writing style learnt from example papers (#1181)

Status: **design; written and approved by the owner 2026-12-04.**

**Written for** whoever implements #1181 on one branch and one PR, and
for the owner, whose decisions of 2026-12-04 are recorded below.
**Assumed:** the dossier as [docs/DOSSIER.md](../docs/DOSSIER.md)
describes it; `draft style` as `chitragupta/core/draft/style_check.py`
runs it (one vendored `vale.ini`, rules picked by `--filter`); the
`repair` contract in [docs/WRITING-STANDARDS.md](../docs/WRITING-STANDARDS.md)
§9; the per-citekey `content/tldr/` cache in
`chitragupta/core/draft/tldr.py`.
**Not covered here:** the `research-paper-writer` skill (#1178), which
reads `style.md` the same way every other genre skill does once it
exists; any webapp view.

This plan replaces the issue body where the two differ. The issue's
"temporary `vale.ini` with `BasedOnStyles = chitragupta, profile`" is
not a mechanism `style_check.py` uses (it uses `--filter`, and its
docstring records that a second config section made Vale drop
`BasedOnStyles`), and the issue's rule types were tried on Vale 3.9.1,
while the pinned Vale is 3.26.0.

## Intent

An author wants a draft written the way a chosen set of papers is
written (their own earlier papers, a venue's, a group's). They name the
papers; chitragupta measures what can be counted, a model notes what
must be read, and both land in one per-draft `style.md` that every
genre skill reads before drafting. The writing standards always win
over the learnt style.

Goals:

1. Name example papers by collection or by citekeys; refuse any not in
   the ledger or not parsed (the citekey rule, applied to example
   papers).
2. A deterministic `## Measured` table: the same papers give a
   byte-identical table.
3. Per-paper `## Observed` notes cached once per citekey and reused by
   every draft and every set of papers that includes that citekey.
4. `draft style` reports the checkable features against the ranges,
   whenever the dossier has a `style.md`.
5. Every genre skill (and both revisers) drafts towards the style.

Non-goals: a webapp view; a style for `review-digest`; features
specific to one genre (contributions list, citations per related-work
paragraph); storing anything generated from Vale templates.

Anti-goals (failure even if it works): any sentence or phrase from
an example paper reaching `style.md`, a style note or a draft; a
profile finding overriding a writing standard; a new gate; a citekey
generated, guessed or rewritten.

## Decisions (owner, 2026-12-04)

1. **All of #1181 ships in one PR**, skill edits included.
2. **The writing standards always win.** There is no `resolution:`
   field and no way to flip a conflict to the profile.
3. **A feature is checked only where §9 allows it to be mechanised.**
   All five v1 features are measured and shown to the skill as targets;
   `draft style` checks only `heading-case` and `we-per-paragraph-max`.
   Sentence length (§9: mechanising it over-splits sentences; §4:
   "Length is not the fault") and passive share (§9: whether a passive
   is justified is a judgement) are guidance only.
4. **`repair` follows §9's four-part test**: `heading-case` is `edit`
   (binary, one fixed rewrite, cannot change the claim, not a venue
   choice); `we-per-paragraph-max` is `review` (no one fixed rewrite).
5. **No `--profile` flag.** `draft style` runs the profile checks when
   the draft's dossier has a `style.md`, as the `language:` line already
   switches the dialect rules on.
6. **v1 features**: `avg-sentence-words`, `longest-sentence-words`,
   `we-per-paragraph-max`, `passive-share`, `heading-case`.
   `intro-ends-in-contributions` is dropped.
7. **Conflicts**: measured features get theirs from a vendored lookup
   table (`found-by: table`); observed patterns get theirs from the
   skill (`found-by: skill`).
8. **Re-measuring is a separate command**, `dossier style <draft> --from
   ...`, because `dossier init` only ever creates missing files.
9. **Observations carry no quotes.** `seen-in:` citekeys are the only
   evidence, and a verbatim check enforces it.
10. **Observations are cached per citekey** in
    `content/style-notes/<citekey>.md`, following `content/tldr/`;
    measured values are recomputed on every run and never cached.
11. **The check uses fixed vendored rules and Python thresholds**
    (approach B below), not templates filled per run.

## Approaches considered

| | Approach | Trade-off | Outcome |
| --- | --- | --- | --- |
| A | Generate Vale rules per run from templates into a temporary styles folder with a copied `vale.ini` | Thresholds live in Vale rules, as the issue says; but new config plumbing `style_check.py` has avoided, per-run copies of every vendored style (links are unreliable on Windows), and measuring reads a number back out of a `metric` message | rejected |
| B | Fixed vendored detector rules in `assets/vale/styles/profile/`, picked by `--filter`; Python counts and compares with the ranges | Reuses the dialect mechanism; nothing generated at all; one Python function measures papers and checks drafts. A bare `vale-ls` shows detector matches but not "outside your range" (neither does A) | **chosen** |
| C | Python only, no Vale | Passive detection would need a tagger of our own; drops Vale's line positions | rejected |

Also rejected, from the issue: a folder of PDFs outside the ledger;
storing generated rules in the dossier; stopping `init` for the author
to resolve conflicts. For the observed half: reading selected parts of
each paper per draft (misses mid-section habits) and reading full
bodies per draft (about 8x the tokens every time) lost to the
per-citekey cache.

## What gets built

### 1. Commands

| Command | Does |
| --- | --- |
| `draft dossier init <draft> --genre G --style-from <spec>` | as today, plus writes `style.md` (calls the same code as `dossier style`) and the `scope.md` line |
| `draft dossier style <draft> --from <spec>` | creates or re-measures `style.md`: rewrites `## Measured` and the `found-by: table` conflicts; keeps `## Observed` and `found-by: skill` conflicts; reports (does not overwrite) a `low`/`high` the author edited by hand |
| `draft dossier style <draft> --check` | runs the verbatim overlap of `style.md` against each example paper and reports any run; reports which listed papers have a missing or stale note |
| `draft style-notes write <citekey>` | note on stdin; refuses a citekey not in the ledger or not parsed, an empty note, or a note sharing a verbatim run with that paper |
| `draft style-notes show <citekey> [--json]` | the note and whether it is fresh, stale or missing |

`<spec>` is `collection "<name>"` resolved through
`chitragupta/core/collection_filter.py` (unknown or ambiguous name exits
2, as `--collection` does), or a comma-separated citekey list. Every
key is checked against the ledger and the parsed text; one failure
refuses the whole command and names the key. `review-digest` refuses
`--style-from`.

### 2. `style.md` (per draft, in the dossier)

Outside `FILES`, like `math.md`, `outline.md` and `paper.md`, so
`status` does not report it missing. Built by a function in a new
`chitragupta/core/draft/dossier/_style.py` (it fills in values, as
`_scope()` does), and listed in `docs/DOSSIER.md`'s file table.
`paper A`-`paper E` below stand for the citekeys a real run writes.

```markdown
# Style learnt from example papers

- source: collection "My SE papers" (5 papers)
- papers: paper A, paper B, paper C, paper D, paper E
- measured-with: Vale 3.26.0, vendored detectors

## Measured

Written by `dossier style --from`. Edit `low`/`high` to move a range;
`values` keeps what was measured.

| feature | low | high | papers | values | repair |
| --- | --- | --- | --- | --- | --- |
| avg-sentence-words | 18.7 | 24.1 | 5 | 18.7, 19.2, 21.0, 22.8, 24.1 | guidance |
| passive-share | 0.08 | 0.21 | 5 | 0.08, 0.11, 0.12, 0.17, 0.21 | guidance |
| longest-sentence-words | 38 | 52 | 5 | 38, 41, 44, 47, 52 | guidance |
| we-per-paragraph-max | 2 | 4 | 5 | 2, 3, 3, 4, 4 | review |
| heading-case | sentence | sentence | 5 | sentence x5 | edit |

## Observed

Written by the drafting skill from `content/style-notes/`. Each pattern
needs two or more papers.

- Introductions open on a deployed system's problem, not on the field.
  seen-in: paper A, paper C, paper D

## Conflicts with the writing standards

The standards always win.

- feature: avg-sentence-words
  standard: §9, sentence length is not checked mechanically
  found-by: table
- pattern: related work walks through prior systems in date order
  standard: §11, synthesis grouped by theme
  found-by: skill
```

Rules for the measured half:

- Rows in the fixed v1 feature order; `values` sorted ascending.
  Numbers formatted with one fixed rule per feature (shares to two
  decimals, word means to one, maxima as integers).
- Fewer than three papers measured for a feature: the row is written
  with `low`/`high` as `-` and the feature is neither targeted nor
  checked.
- A paper with no headings (pypdf fallback parse) gives no
  `heading-case` value; `papers` counts only papers that gave one.
- `repair` is `edit`, `review` or `guidance`, fixed per feature in
  code, printed so the author can see it. `guidance` means "the skill
  aims for it; `draft style` does not report it".
- `scope.md` gains `- style: collection "<name>" (N papers)` or
  `- style: citekeys (N papers)`, so the revisers find the style.
- If `scope.md`'s `language:` is unset, the papers' dialect (the
  dialect rules' counts over their bodies, as `propose_language` does
  for a draft) fills it.

### 3. `content/style-notes/<citekey>.md` (per paper, shared)

Follows `tldr.py`: per citekey, `citekey_path` for the filename,
freshness re-derived on every read from a hash of the parsed text, an
uncomputable hash counting as stale. Written only through
`style-notes write`. Contents: a header with the fingerprint, then
bullet observations, no quotes. Code-measured values never go here.

### 4. Measuring (one function, papers and drafts alike)

Input for a paper: its passage sidecar (`_passage_sidecar.py`), which
already drops running heads, page numbers and captions and labels
`section_header`; references cut by `_reference_cut.py`. Input for a
draft: its text, blanked by `style_latex.for_vale` for `.tex`, with the
existing `BlockIgnores` and quote exemptions.

| Feature | Counted by |
| --- | --- |
| avg-sentence-words | `chitragupta/core/sentences.py`, words / sentences |
| longest-sentence-words | `sentences.py`, max words |
| we-per-paragraph-max | vendored `profile.We` (`existence`) matches, grouped per paragraph |
| passive-share | vendored `profile.Passive` (`sequence`: a form of "be" plus a past participle) matches / sentences |
| heading-case | vendored `profile.SentenceCase` and `profile.TitleCase` (`capitalization`) run over the headings; the majority wins |

The same function and the same Vale rules measure the papers and the
draft, so the tagger's bias on technical prose is shared.

### 5. Checking (`draft style`)

When `style.md` exists, `rule_filter` additionally keeps
`profile.We` and the one heading rule matching the measured case
(`SentenceCase` or `TitleCase`), exactly as it keeps one dialect rule
today; with no `style.md` every `profile.*` rule is excluded, so
drafts without a style behave as today. `profile.Passive` runs only
when measuring. Python then:

- reports each heading not matching the measured case, `repair: edit`,
  with its line;
- reports each paragraph whose "we" count exceeds `high`,
  `repair: review`, with its first line;
- reports nothing for the three `guidance` features.

Findings are tagged `[profile]` in the text report and carry
`"source": "profile"` in JSON. Exit 0 always. `edit` findings reach the
review agenda as `[unattended]` through the existing `prose` class; no
agenda code changes.

### 6. The vendored conflict table

`assets/vale/styles/profile/` holds the four detector rules. The
lookup table is `assets/style/style-conflicts.toml`: per feature, the
standards section that limits it and the effect (`not-checked`). v1
entries: `avg-sentence-words` and `longest-sentence-words` (§9, §4),
`passive-share` (§9). Both are covered by `VENDORED.sha256` and by
`tests/core/draft/test_style_vendored.py`'s list-files-table agreement.

### 7. Skills

One shared procedure file (placement is the builder's call within
`docs/writing-standards/styles/`, whose README already points at the
issue's `style.md`) says: if `style.md` exists, (1) run `style-notes
show` for each listed paper; write a note for each missing or stale one
by reading that paper's parsed body; (2) fill `## Observed` with
patterns seen in two or more notes, and record any pattern that clashes
with a standard under `## Conflicts` as `found-by: skill`; (3) draft
towards `## Observed` and every `guidance`/`review`/`edit` range not
listed as a conflict; (4) run `dossier style --check`; (5) list open
conflicts in the summary. Each of the five genre writers (survey,
thesis chapter, textbook chapter, tutorial, deep research) and both
revisers get one step line pointing at it, naming the `style.md`
fields the step uses. `agenda-reviser` and `review-digest` are
unchanged. The owner waived the skill bench for this issue
(2026-12-04).

### 8. Docs

`docs/DOSSIER.md` (file table, `style.md` section),
`docs/writing-standards/styles/README.md` (points at the procedure),
`docs/CLI.md` for the new commands, the five `WRITE-A-*` guides left
untouched.

## Constraints

- Line and branch coverage stays at 100%; no comments in tests.
- Test fixtures use citekeys from the sample project's own `.bib` and
  ledger, never invented ones.
- No new gate; `draft style` and `dossier style --check` exit 0 on
  findings.
- One PR, one MINOR bump.

## Calls made after the builder review (2026-12-04)

These were settled by the designer, not the owner; each can be
overturned in review.

1. **Enabling `profile` rules works as planned.** Spiked on Vale
   3.26.0: one `profile.<Rule> = suggestion` line per rule in
   `vale.ini` (as the third-party rules already have) makes them run;
   `.Name != "profile.<Rule>"` clauses in `--filter` exclude them; the
   house rules keep running beside them. A `sequence` rule
   (be-form + `VBN`) caught "was discarded". `rule_filter` excludes
   every `profile.*` rule unless the draft's dossier has `style.md`.
2. **Paper headings go to Vale as Markdown.** Each `section_header`
   record becomes a Markdown heading line (`#` and a space) in the text
   sent on stdin with `--ext=.md`, so `capitalization` sees heading
   scope. One-word headings are skipped (they satisfy both cases). A
   paper's value is the case most of its remaining headings match; a
   tie, or no heading left, gives no value.
3. **`heading-case` across papers**: `low` = `high` = the case only
   when every measured paper agrees; otherwise both are `-` and the
   feature is not checked.
4. **`low` and `high` are the plain minimum and maximum** of the
   per-paper values, no trimming. For `we-per-paragraph-max` and
   `longest-sentence-words` the per-paper value is itself that paper's
   maximum.
5. **A paragraph is one sidecar `text` record** for a paper, and a
   blank-line-separated block for a draft. `list_item`, `formula` and
   `table` records are not paragraphs.
6. **No skill bench.** The owner waived it for this issue on
   2026-12-04, overriding the standing bench-before-merge rule. The
   skill edits are still the PR's last slice.
7. **Fixtures** are synthetic passage sidecars written by the tests,
   keyed by citekeys from the sample project's own `.bib`; the sample
   project has no parsed directory to borrow.
8. **A `language:` already set is left alone**, even when the papers
   measure as another dialect; nothing is reported.

## Left to the builder

- The exact Vale patterns for `profile.Passive` and `profile.We`,
  checked on Vale 3.26.0.
- Text and JSON report shapes beyond the fields named above.
- The verbatim run length for `style-notes write` and `--check`
  (start from `review verbatim overlap`'s default, `--n 8`).
- How hand-edited `low`/`high` is detected on re-measure (for
  example, comparing against `values`).
