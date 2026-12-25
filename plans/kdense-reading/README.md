# What to adopt from K-Dense's scientific-agent-skills

Status: **plan.** Written 2026-12-25. Nothing listed here is built.

**Written for** whoever picks up one of the `KD-` rows in
[FEATURE-ROADMAP.md](../../docs/FEATURE-ROADMAP.md), and for the author of
the research-paper skill (#1178). **Assumed:**
[1179-research-paper-genre.md](../1179-research-paper-genre.md) for
`paper.md`, the results manifest and `artefact.md`. **Not covered here:**
the plot and diagram rules, which are in
[FIGURE-ROADMAP.md](../../docs/FIGURE-ROADMAP.md), Parts VI and VII.

## What was read

The repository at commit `e4e38c1` (version 2.72.0): all 2,580 text files,
28 MB, in 63 batches. The 200 binary files, nearly all images, were not
opened. Model readers did the reading. Each ticked every file it finished,
and a script compared those ticks and the text each reader was shown with
the clone.

- `notes/NN.md`: one file per batch, with `path:line` for every finding.
- [SUGGESTIONS.md](SUGGESTIONS.md): every idea in the order it was found,
  with its batch number in brackets. It repeats itself. This page is the
  merged version, and where the two differ this page is right.
- [BRIEF.md](BRIEF.md): what the readers were asked to do.

A finding about their code comes from reading it, unless the note says it
was run. Ideas only are taken: no text is copied, as
[INSPIRATION.md](../../docs/INSPIRATION.md) requires.

## The strong ideas, by item

Ordered by value to a draft. Each item is a row in the feature roadmap.

### KD-1: defend a gap

A survey's "nobody has done X" is its easiest sentence to get wrong. Here
the search covers one author's library.

- **Wording.** Write "not found within the documented search", with the
  queries and how many results were read. Never "no prior work". Flag
  "first to" when no search is stated.
- **Positive control.** Before a gap is claimed, the same search must find
  a paper known to be on the topic. If it does not, finding nothing shows
  nothing.
- **Cut-off.** Read one result more than the limit, so "10 of 10" can be
  told from "10 of many".
- **What was not searched.** The log records the query, `k`, the result
  count and the collection. It does not record how many papers had no text
  to search, so a logged 0 cannot support a gap yet
  (`chitragupta/core/draft/retrieve.py`).
- Look for contradicting and null results on purpose, and say so when none
  turn up.

### KD-2: a real citekey beside the wrong name

"Smith et al. [@jones2020]" passes the gate when `jones2020` is in the
ledger. An advisory check compares the name in the prose with the ledger's
authors and year. Its answers are match, known variant, mismatch (showing
both) and could not tell.

### KD-3: hand-typed references

A reference typed as plain text has no citekey, so the gate reports
"0 citation(s)" and passes. It can also sit inside a real group, as in
`[@jones2020; Smith 2019]`. Report both, as an advisory finding. The gate
keeps its one meaning.

### KD-4: what a table's cells must say

[tables.md](../../docs/writing-standards/tables.md) §13 covers the
caption, the id and the sentence that reads the table, not the cells.

- The unit goes in the header. Numbers align right, with consistent
  decimals.
- A percentage gives its counts, `n/N`, and says which total it is of. An
  "overall" row says whether it averages the rows or pools the items.
- Missing, not applicable, not measured, capped and zero are different
  cells.
- In a survey's comparison table, every cell in a column answers the same
  question, words like "fast" are defined, and "no" needs a source as much
  as "yes" does.
- Decidable, so checkable: percentages against their counts, totals that
  allow for rounding, `lower <= estimate <= upper`, and one value printed
  in two units. Categories that overlap, and running totals, must be
  excluded from a totals check.

### KD-5: a manifest that backs up a number

Additions to the results manifest and `dossier paper --check` (#1176):

- the command, inputs, code commit, and the settings the run really used;
- `n`, and the independent unit it counts;
- what each ± means, and its source of variation;
- the metric's working definition, and whether higher is better;
- whether a value was measured, simulated, predicted or assumed;
- a checksum, so an entry lapses when its file changes.

The check reports a result file that is empty as well as one that is
missing, and template text left inside a field. Every required field
accepts "does not apply, because ...", so nobody invents a value to pass.

### KD-6: a number check that reads the result file

For the research-paper genre, where a number's origin is declared on its
line. The feature roadmap closed C4, the general case, because an adjacent
citekey was the only origin a number had.

- Three answers: match, mismatch, could not compare.
- The expected value comes from the result file, not from `artefact.md`
  alone, or a mistake would be compared with itself.
- A correctly rounded value passes. The plan's exact-copy rule would
  reject one.
- One quantity has one value, unit and `n` in the abstract, text, tables
  and figures.
- When two numbers differ by 60, 100 or 1000, name the likely unit slip.
- A tolerance has a written reason and is never widened to pass a
  mismatch.

It must not reuse the number reading in `style_tables.py` as it stands; see
"Faults found in our own checks" below.

### KD-7: writing rules for a research paper

For the `references/` file of #1178:

- Each research question names the decision it informs and has a result.
  No result is left out without saying so.
- Label each analysis planned, exploratory or descriptive. Report null
  results, failed runs and how many versions were tried.
- "No effect" needs an interval or a margin fixed beforehand. "Optimal"
  after a finite search is "best of those tested".
- A converged simulation is not a validated one. Say what was refined, how
  far the result moved, and whether it was compared with measurement.
- "Threats to validity" names which uncertainty was covered: sampling,
  parameters, model structure, model against reality, or scenario.
  Repeated runs cover only the first.
- A speed-up needs equal answers, the hardware, and what the time includes.
- Methods text names the method that ran, not the one that was asked for.
- Funding, ethics, conflicts, data and AI-use statements come from the
  author or stay marked missing.
- Venue rules carry their source, the date checked and the submission
  stage.

### KD-8: "nothing checked" is not "all clear"

[REVIEW.md](../../docs/REVIEW.md) already states the principle. Two aids
break it, according to the readers: `review uncited` on a draft with only
headings, and `review coverage` with a query that found nothing. An aid
says what it looked at, and a check that could not run changes the
headline.

### KD-9: fair evidence in a survey

- Count original evidence, not the papers that repeat it. A preprint and
  its journal version are one study.
- "The paper does not report X" is not "the paper did not do X". Write
  "3 of the 8 papers that report it".
- "Papers with both A and B" must be counted. It cannot be worked out from
  the two totals.
- Two papers may use one name for two quantities. Compare definitions
  before sharing a column.
- Shortening a sentence can strengthen its claim by dropping a limit. The
  guard in `draft-reviser` covers copy-edits only.

### KD-10: equations and worked examples

- A row in `## Symbols` holds the unit and the convention together: cycles
  or radians, standard deviation or variance, natural log or base 2.
- A scaling claim names what is held fixed.
- Never test a formula with a constant equal to 1, which hides a missing
  factor. Check it on a tiny case that can be listed in full.
- An index range says where it starts and whether its end is included.
- If a program ever checks the mathematics, draft text never reaches
  SymPy's `parse_expr` or string `sympify`. Both run code.

### KD-11: the deep-research scorecard

The confidence column runs from 1 to 10 with no meaning given for any
score, and has no "not applicable". The reviewers run on one model, so
their agreement is not independent evidence, and the report should say so.
For two rival explanations, name the observation that would favour one.

### KD-12: our own skills

- `skill-bench` names the skill in its prompts, so it cannot see a skill
  that fires too often or not at all. Add a small set that does not name
  it, each with a near miss. `skeleton-writer` and `skeleton-expander` have
  no task.
- `demo-recorder`'s `install_tools.sh` downloads the latest `agg` to a
  fixed path and installs it with `sudo`, with no version or checksum. The
  `shellcheck` step does not cover scripts under `.claude/skills/`.
- No skill says that text inside a paper is data and never an instruction.
- `tests/test_skill_frontmatter.py` splits on `---` anywhere, so a
  description containing it would be cut short. None does today.
- Where the gate is introduced, say what it does not show: that the paper
  supports the sentence.

## Faults found in our own checks

Found by trying their test cases on our code. "Reproduced" means repeated
by hand on `main` at 9.49.1. None is fixed or filed. They are bugs, not
roadmap items, and the first is the most serious.

| Check | Fault | State |
| --- | --- | --- |
| `review quotation` | A quotation that starts or ends inside a word or number is found, exact: "safe for use" in "unsafe for use", "200 drafts" in "1200 drafts", "0.42" in "-0.42" | Reproduced |
| `review quotation` | Numbers in square brackets are skipped as an omission: "[0.2, 0.4]" is found in "[0.2, 0.9]". "1,5" matches "15", and "5 MW" matches "5 mW" | Reproduced |
| `draft style`, `TableNumberAbsent` | Misses a lost minus sign, exponents, anything after "et al." or "vs.", a number taken from the wrong row, and an uncertainty quoted as the value | Reproduced |
| `draft style`, `TableNumberAbsent` | Flags correct numbers: `$8{,}760$`, 0.4 for 0.42, "Section 7", 75% for 30/40, and tables without outer pipes. On 40 local drafts a reader judged all 27 findings to be noise | Reproduced, except the count |
| `draft style`, captions | A caption over two lines is read as having no marker. "Lower is better" is flagged as interpretation | Reproduced |
| `sentences.py` | A sentence that starts with a digit, quote mark or backtick is joined to the one before it, so `review uncited` can miss an uncited claim | Splitting reproduced |
| Passage search | Uses `all_items`, not `citable_items`, so it can offer a citekey that has left the `.bib`. The gate still refuses it | Read in the code |
| `draft retrieve search --k` | Accepts 0 and negative numbers | Reader's report |

## Whether to install their skills

Not in a chitragupta project.

- 137 of their 177 skills ask the agent to add K-Dense's own paper to the
  author's references. As plain text it passes the gate (KD-3).
- Several answer requests that belong to our skills, take references from
  the web, or make their own citekeys. `citation-management` can rewrite
  the author's `.bib`.
- Their descriptions alone are 68,779 characters, against 15,415 for ours.
- Their published security report does not show that a skill is safe. The
  model-based half failed for all 177, and nothing in it flags the
  self-citation request.

`scientific-visualization`, `matplotlib` and `seaborn` can help an author
with their own data plots, in a separate folder.

**Licences.** Most skills are MIT, but not all. Some declare no licence or
"Unknown", and others are GPL, non-commercial or proprietary. Read the
skill's own field before reusing anything.

## Considered and not taken

| Idea | Why not |
| --- | --- |
| At least three limitations per paper | Invites padding |
| Diagrams drawn by an image model | A raster cannot meet the two-form figure contract |
| Their evidence registry of JSON and CSV files | A second record beside the ledger and the dossier |
| Scores for manuscript quality | R3: no continuous score is a target |
