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
the clone. This page was then checked twice against all 63 notes, read in
full, the second time with the 63 summaries and by a separate reader.

- `notes/NN.md`: one file per batch, with `path:line` for every finding.
- `summaries/NN.md`: each reader's own closing report on its batch, with
  what it judged strongest.
- [SUGGESTIONS.md](SUGGESTIONS.md): the ideas taken from the batches, in the
  order they were found, with the batch number in brackets. It repeats
  itself, and smaller ideas are only in the notes. This page is the merged
  version, and where the two differ this page is right.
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
  (`chitragupta/core/draft/retrieve.py`). `corpus ledger --status no_pdf`
  lists papers that are known but unreadable, and no skill mentions it.
- **What the search did.** "It finished" and "it looked at everything" are
  two answers. A filter applied after a cut-off searches only the rows
  fetched, and a failed search is not an empty one.
- Look for contradicting and null results on purpose, and say so when none
  turn up.

### KD-2: a real citekey beside the wrong name

"Smith et al. [@jones2020]" passes the gate when `jones2020` is in the
ledger. An advisory check compares the name in the prose with the ledger's
authors and year. Its answers are match, known variant, mismatch (showing
both) and could not tell.

A DOI in the `.bib` can point at another paper in the same way. Comparing
titles and years needs the DOI's own record, which chitragupta does not
fetch. A lookup that fails is "could not tell", never "wrong".

### KD-3: hand-typed references

A reference typed as plain text has no citekey, so the gate reports
"0 citation(s)" and passes. It can also sit inside a real group, as in
`[@jones2020; Smith 2019]`.

`review uncited` already catches part of this: in a survey, thesis chapter
or deep-research report it lists "Smith et al. (2020) show ..." as an
uncited sentence. It says nothing when a real citekey shares the sentence,
in a research paper (whose uncited prose counts as ordinary), or about a
typed reference list. Those three are what to add, as an advisory finding.
The gate keeps its one meaning.

### KD-4: what a table's cells must say

[tables.md](../../docs/writing-standards/tables.md) §13 covers the
caption, the id and the sentence that reads the table, not the cells.

- The unit goes in the header. Numbers align right, with consistent
  decimals.
- A percentage gives its counts, `n/N`, and says which total it is of. An
  "overall" row says whether it averages the rows or pools the items.
- Missing, not applicable, not measured, undefined, capped and zero are
  different cells. A share of nothing (0 of 0) is undefined, not 0%.
- A ± says what it is: SD, SE, a confidence interval, or an uncertainty
  with its factor. A difference says which was subtracted from which.
- Round the uncertainty first, then the value to the same decimal place.
- A breakdown cut to its largest rows has an "other (k items)" row.
- In a survey's comparison table, every cell in a column answers the same
  question, words like "fast" are defined, and "no" needs a source as much
  as "yes" does.
- Decidable, so checkable: percentages against their counts, totals that
  allow for rounding, `lower <= estimate <= upper`, one value printed in
  two units, `a ± b` with unequal decimals, a ± that nothing explains, and
  a 10th to 90th percentile range called 90%. Categories that overlap, and
  running totals, must be excluded from a totals check.

### KD-5: a manifest that backs up a number

Additions to the results manifest and `dossier paper --check` (#1176):

- the command, inputs, code commit, and the settings the run really used;
- `n`, and the independent unit it counts;
- what each ± means, and its source of variation;
- the metric's working definition, and whether higher is better;
- whether a value was measured, simulated, predicted or assumed;
- a checksum, so an entry lapses when its file changes;
- which runs entered an average, and which failed. A planned run with no
  output is a failed run, so the planned list is compared with the file.

`artefact.md` needs a place for a **calculated** number. A mean, a ratio or
a speed-up is in no result file, so its block names the inputs, the formula
and the rounding. The plan has only `source:`, `value:` and `claim:`.

The check reports a result file that is empty as well as one that is
missing, and template text left inside a field. Every required field
accepts "does not apply, because ...", so nobody invents a value to pass.
An unknown or repeated field is reported, not ignored.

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
  and figures. A stated `n` matches the items counted in the result file,
  when both count the same thing.
- When two numbers differ by 60, 100 or 1000, name the likely unit slip.
- A tolerance has a written reason and is never widened to pass a
  mismatch. Ids and counts have none.
- A source's own table may not add up. Say by how much, apart from the
  author's own mistakes.
- Report an artefact id with no block, and a block that no section uses.
- Every rule here and in KD-4 has two tests: an input that must trigger it,
  and a near miss that must not. Several of K-Dense's own checks can never
  fire.

It must not reuse the number reading in `style_tables.py` as it stands; see
"Faults found in our own checks" below.

### KD-7: writing rules for a research paper

For the `references/` file of #1178:

- Each research question names the decision it informs, has a result, and
  is answered by name. No result is left out without saying so.
- The abstract is written last, and every number in it is in the body.
- Label each analysis planned, exploratory or descriptive. Report null
  results, failed runs and how many versions were tried.
- "No effect" needs an interval or a margin fixed beforehand. "Optimal"
  after a finite search is "best of those tested".
- A converged simulation is not a validated one. Say what was refined, how
  far the result moved, and whether it was compared with measurement.
- "Threats to validity" names which uncertainty was covered: sampling,
  parameters, model structure, model against reality, or scenario.
  Repeated runs cover only the first. Each mitigation says what shows that
  it worked.
- A speed-up needs equal answers, the hardware, and what the time includes.
  "3%" says whether it is relative or in percentage points.
- A comparison with a published score needs the same data split, metric
  direction, tuning and compute. A test set used to choose the winner is no
  longer held out.
- Runs count only if they are independent. Show that a new seed changes the
  run, and do not count replies served from a cache.
- An example or case study says why it was chosen.
- Methods text names the method that ran, not the one that was asked for.
  "We applied X's rule" lists the criteria that were run. If changing an
  input that ought to matter moves nothing, the step did not run.
- Funding, ethics, conflicts, data and AI-use statements come from the
  author or stay marked missing.
- Venue rules carry their source, the date checked, the submission stage,
  the anonymity rule and what the page limit counts.
- Simulation papers have a reporting guideline of their own, STRESS. The
  guidelines in K-Dense's lists are nearly all medical.

### KD-8: "nothing checked" is not "all clear"

[REVIEW.md](../../docs/REVIEW.md) already states the principle. Three aids
break it, as their code shows. `review uncited` on a draft with only
headings says "Every claim-bearing sentence in this draft carries a
citation". `review synthesis` on a draft that cites nothing says so, then
adds "Every unit that cites at all cites more than one source".
`review coverage` gives one percentage and names neither a query that found
nothing nor the papers that had no text to search. `review quotation` does
it right, with a line that keeps "nothing to check" apart from "clean". An
aid says what it looked at, and a check that could not run changes the
headline.

### KD-9: fair evidence in a survey

- Count original evidence, not the papers that repeat it. A preprint and
  its journal version are one study.
- "The paper does not report X" is not "the paper did not do X". Write
  "3 of the 8 papers that report it".
- "Papers with both A and B" must be counted. It cannot be worked out from
  the two totals.
- Two papers may use one name for two quantities. Compare definitions
  before sharing a column. Scores normalised to different baselines cannot
  share one either.
- Follow a claim to the paper that made it. A citation of a citation is not
  a second source.
- Keep limitations the authors state apart from those the draft infers.
- Report a draft that cites a paper `corpus citations` marks as retracted,
  or both a preprint and its published version. The version cited is the
  version that was read.
- Shortening a sentence can strengthen its claim by dropping a limit. The
  guard in `draft-reviser` covers copy-edits only.

### KD-10: equations and worked examples

- A row in `## Symbols` holds the unit and the convention together: cycles
  or radians, standard deviation or variance, natural log or base 2, a
  fraction by mass or by volume.
- A scaling claim names what is held fixed. A Fourier transform states its
  sign and normalisation, and a sum over pairs says whether each pair
  counts once or twice.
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
`notes/49.md` lists seven errors that recur across fields, a ready
checklist for the methodology reviewer.

### KD-12: our own skills

- `skill-bench` names the skill in its prompts, so it cannot see a skill
  that fires too often or not at all. Add a small set that does not name
  it, each with a near miss. A task that passes with and without the skill
  measures nothing, and a run must not be able to read the expected
  answers. `skeleton-writer` and `skeleton-expander` have no task.
- `demo-recorder`'s `install_tools.sh` downloads the latest `agg` to a
  fixed path and installs it with `sudo`, with no version or checksum. The
  `shellcheck` step does not cover scripts under `.claude/skills/`.
- `ai-images` installs an extra without asking, and its `pip` route has no
  version.
- `draft-reviser/references/acronyms.md` names a file by a path that does
  not work from the project root. The path test reads only `SKILL.md`.
- No skill says that text inside a paper is data and never an instruction.
- `tests/test_skill_frontmatter.py` splits on `---` anywhere, so a
  description containing it would be cut short. None does today.
- Where the gate is introduced, say what it does not show: that the paper
  supports the sentence.

### KD-13: check the finished PDF

A read-only check before submission: every font embedded, the page count
against the venue's limit, image resolution at the size it is placed, and
titles that BibTeX lower-cased ("LLM" printed as "llm"), and references
with no year, for which BibTeX only warns. For an anonymous paper it also
looks for names and paths in the PDF's metadata. A missing tool gives "not
checked", never a pass.

### Later: a reply to reviewers

A skill of its own, after the paper writer. It starts from the venue's
rules for a response. Each entry has the concern, the response, the
evidence, the change with its place in the paper, and what is still open.
A program can check that the place exists.

## Faults found in our own checks

Found by trying their test cases on our code. "Reproduced" means repeated
by hand on `main` at 9.49.1. None is fixed or filed. They are bugs, not
roadmap items, and the first is the most serious.

| Check | Fault | State |
| --- | --- | --- |
| `review quotation` | A quotation that starts or ends inside a word or number is found, exact: "safe for use" in "unsafe for use", "200 drafts" in "1200 drafts", "0.42" in "-0.42" | Reproduced |
| `review quotation` | Numbers in square brackets are skipped as an omission: "[0.2, 0.4]" is found in "[0.2, 0.9]". "1,5" matches "15", and "5 MW" matches "5 mW" | Reproduced |
| `draft style`, `TableNumberAbsent` | Misses a lost minus sign, exponents, anything after "et al." or "vs.", a number taken from the wrong row, and an uncertainty quoted as the value | Reproduced |
| `draft style`, `TableNumberAbsent` | Flags correct numbers: `$8{,}760$`, 0.4 for 0.42, "Section 7", 75% for 30/40, and tables without outer pipes. On 40 local drafts a reader judged none of its 27 findings to be a wrong number | Reproduced, except the count |
| `draft style`, captions | A caption over two lines is read as having no marker. "Lower is better" is flagged as interpretation | Reproduced |
| `review quotation` | A quotation is skipped, and not counted, when an abbreviation stands between it and its citekey: `"..." (cf. [@a])` | Reproduced. A reader found no case in 1,488 local quotations |
| `sentences.py` | A sentence that starts with a digit, quote mark, emphasis or backtick is joined to the one before it, so `review uncited` can miss an uncited claim | Splitting reproduced. A reader counted 127 such sentences in 40 local drafts |
| `review coverage` | Searches the whole corpus with `k` of 5, whatever collection and `k` the query was logged with | Read in the code |
| Figure references | "Supplementary Figure 2" and "Figure 2 of Smith et al." are read as the paper's own Figure 2 | Reproduced |
| Passage search | Uses `all_items`, not `citable_items`, so it can offer a citekey that has left the `.bib`. The gate still refuses it | Read in the code |
| `draft retrieve search --k` | Accepts 0 and negative numbers. With 0 the log shows "results 0", like a real empty search | Read in the code |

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
