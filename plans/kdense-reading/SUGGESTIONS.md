<!-- markdownlint-disable -->

# Ideas from the K-Dense reading, in the order found

Status: **working notes.** The merged list is [README.md](README.md), and
where the two differ that page is right. Sections 0 to 7 come from batches
1 to 13; the rounds after them are tagged with their batch number. Smaller
ideas are only in the notes.

## 0. Start here: the strongest ideas from both rounds
1. A results manifest that proves a number: command, inputs, commit, settings actually used, n and its unit,
   what +/- covers, and whether the value is measured, simulated, predicted or assumed.
2. A number check with three answers: match, mismatch, could not compare. It accepts correct rounding,
   recomputes percentages and totals, and compares n with the rows in the file.
3. Honest gaps: "not found within the documented search", with its queries and how many results were read.
   A failed, capped or filtered search is not "nothing found".
4. Honest results: how many versions were tried, all runs in the average, 0/N rather than 0, and
   "best of those tested" rather than "optimal".
5. Table cells that keep missing, not applicable, undefined, capped and zero apart.
6. A report of hand-typed references, which our gate cannot see.
Sections 1-7 are the first round; the second round is the list at the end. Where they overlap, the later entry is sharper.

## 1. Paper writer (#1178, with fields for `paper.md`, the manifest and `artefact.md`)
- Match both ways: every research question has a result, every result is used or named as left out.
- One quantity has one value, unit and n in the abstract, text, tables and figures.
- Accept a number correctly rounded from the result file. The plan's exact-copy rule would flag it.
- Derived numbers (mean, speed-up) name their inputs, formula and rounding.
- Label analyses planned, exploratory or descriptive. Report null results and failed runs by cause.
- "No effect" or "equivalent" needs an interval or a stated margin.
- Results hold the author's own data; a citation there is worth reporting.
- Declarations (funding, ethics, conflicts, data, AI use) come from the author or stay marked missing.
- Evidence fits the contribution type; a theory or resource paper need not be a benchmark paper.
- `paper.md`: submission stage, anonymity, what the page limit counts, source and date of venue rules.
- Manifest: what each +/- means, n and the independent unit, baseline, seed and versions, checksum.
- PDF check before submission: page count, embedded fonts, image resolution at placed size.
- Later, a separate skill for replying to reviewers: concern, response, evidence, location, limit left.

## 2. Tables (`docs/writing-standards/tables.md` section 13)
- Unit in the header; numbers right-aligned; consistent decimals; horizontal rules only.
- Percentages as n/N (%), with the denominator stated. A program can recompute them, and totals.
- Missing, not applicable, not assessed and zero are different, and an empty cell is explained.
- Survey comparison cells: yes, partial, no, unknown, not applicable. No evidence never means "no".
- Notes define every symbol.

## 3. Data plots (FIGURE-ROADMAP Part VII)
- Bars start at zero; a cut line axis is disclosed; log axes are labelled and excluded points counted.
- The caption names SD, SE or CI, and n. Lines do not bridge missing data.
- Panels meant for comparison share limits. Aligned panels, not dual axes. Line style as well as colour.
- Each plot records source file, transformations and exclusions. Numbers are read by code, not retyped.
- Part XI: the ASCII twin is not good alt text; write a sentence.

## 4. Diagrams
- Say what an arrow asserts: order, association or cause. Never draw a proposed link as established.
- Otherwise our figure-drawer is ahead: theirs is a generated PNG.

## 5. Equations
- Optional: unit column in `## Symbols`, then a dimension check; substitute a solution back.
- Never pass draft text to SymPy's `parse_expr` or string `sympify`: both execute code.
- Round the uncertainty first, then the value to the same place. Say what +/- means.

## 6. All drafts, not only papers
- Gaps: "not found within the documented search", never "no prior work". Flag "first to" with no search stated.
- Search for null and contradicting results on purpose; say when none turn up.
- A preprint and its journal version are one study; report a draft citing both.
- Conflicting numbers: compare definitions first; never average unlike quantities.
- Report a hand-typed reference. Tested 2026-12-25: a plain-text reference passes the gate with
  "0 citation(s)"; the same work as a citekey fails.

## 7. Fix to make now
- `docs/INSPIRATION.md` says their claim hash is never recomputed. `audit_claims.py` now does so.

## Installing their skills
Do not install them in a chitragupta project. 137 of 177 SKILL.md files ask the agent to add
K-Dense's own arXiv paper to the author's references, and the gate cannot see that as plain text.
- Usable in a separate folder, for the author's own plots: scientific-visualization, matplotlib, seaborn.
  scientific-visualization's raster width check always passes, so do not rely on it.
- Never here: citation-management (can rewrite citekeys and the .bib), research-lookup (makes a .bib with
  invented keys, sends the manuscript's question out), pyzotero (can create and delete Zotero items),
  literature-review and paper-lookup (web references), scientific-schematics, infographics and
  generate-image (paid, upload content), venue-templates (invented results table and citekeys).
- scientific-writing: compatible in spirit, but keeps a second evidence record and would bypass our gate.

## Second round: batches 14-26
Added as each batch is checked. The batch number is in brackets.
- Gaps: a search that failed or hit a quota is not "nothing found". Give the queries and how many results were read. [16]
- Survey tables: keep limitations the authors state apart from those we inferred. [16]
- Manifest: when the data was extracted, by what query, whether archived records are in; one missing-value token. [16]
- Data files: describe the columns beside the file. A time axis states what zero is. [16]
- Tutorials and artefact sections: say which examples were run, checked offline, or not tested. [16]
- Never install bgpt-paper-search here: it answers "literature review" from a paid remote service. [16]
- Paper writer: a test set used to pick the best version is no longer held out. Keep one untouched, or say so. [15]
- Paper writer: beside a best result, report how many candidates were tried, and average over all runs, not only the ones that worked. [15]
- Paper writer: two methods agreeing on the same data is not independent support. Split data by the independent unit. [15]
- Checks: a p-value never prints as 0; "scales linearly" needs more than R-squared. [15]
- Plots: heat maps and images state their scale and clip limits. [15]
- Equations: a dimension check cannot catch convention errors such as dB against dBW. Name the edition of a physical constant. [15]
- Never install autoskill here: it reads screen history and can add model-written skills beside ours. [15]
- Results table shape: criterion fixed beforehand, result, interval, met or not; then a list of deviations. [14]
- "+/-" names its source of variation (same seed, or different seeds or machines), not only SD, SE or CI. [14]
- Comparing with published scores: match split, metric direction, tuning and compute budget first. Also for survey tables. [14]
- A rank or percentile travels with its raw value. State the base of every log. [14]
- Table cells: a capped value prints as "at least the limit", not as exact. A total check allows for rounding. [14]
- An equivalence margin is fixed before the data are seen. [14, sharpens section 1]
- Checks: compare a stated n with the rows counted in the result file. Compare repeated values after unit conversion, within a stated tolerance. [17]
- Checks: question an implausible size as a warning ("over 10: is this really in seconds?"). [17]
- Checks: a crashed check says which steps may not have run. Every check needs a test that makes it fire. [17]
- Manifest: measured and assumed values are kept apart; a result adjusted by hand says so; a source that codes missing as 0 declares it. [17]
- `dossier paper --check`: choosing "other" makes a description required. [17]
- Text: "percent of the original" and "percent change" are different numbers. [17]
- Manifest and survey tables: `measures:` gives the working definition, since one name can cover several quantities. [18]
- Results: an event that never happened is "not reached" with a reason, never the end time of the run. [18]
- Results: a converged simulation is not a validated one. Say what was refined, how far the result moved, and whether it was compared with measurement. [18]
- Results: comparing version A on one machine with version B on another cannot be repaired in analysis. A condition-by-machine table shows it. [18]
- Results: settings are frozen on a pilot, never tuned per condition. [18]
- Surveys: write "n of the m papers that report it". Zero may mean nobody measured it. [18]
- Checks: refuse duplicate column headers in a data file. Record rounding rule, input checksums and dropped rows beside it. [18]
- bioservices is GPLv3: copy nothing from its scripts. [18]
- Paper writer: "reported according to <guideline>" needs a completed checklist behind it. [19]
- Paper writer: an LLM evaluation reports model version, prompts, settings and human review. [19]
- Paper writer: precision states the share of positives in the test set. A stub is never described as a feature. [19]
- Paper writer: a result measured on an older version is labelled so. The manifest records a real version, never "latest". [19]
- Paper writer: do NOT copy their "at least three limitations" rule; it invites padding. [19]
- Tables: a rate with a zero denominator is undefined, not 0. Denominator plus missing equals the group size. [19]
- Results: a mean of group means is weighted by count. A band of feasible values is not a confidence interval. Estimates outside their physical range are reported, not clipped. [19]
- `dossier paper --check`: leftover template text is an error with its location. [19]
- deep-research: several reviewers from one model agreeing is not independent evidence; say so in the report. [19]
- cobrapy is GPL-2.0: copy nothing. Never install consciousness-council here; it overlaps deep-research. [19]
- `dossier paper --check`: report a result file that is empty, a broken link or an unfetched pointer, not only a missing one. [20]
- Manifest: record the command, inputs and commit, and whether the code had unsaved changes. Say "reproducible" only after a rerun in a fresh environment. [20]
- Manifest: revised data gives its release, not only the date it was fetched. Say which gaps were filled and how. [20]
- Results: selection counts add up (found, removed per filter, final). Print 0/N, never a bare 0. [20]
- Results: a unit scale is applied once. A score is not a probability unless its maker says so. [20]
- Worked case for the derived-number check: their own bls.md example prints 0.2% where the figures give 0.54%. [20]
- Never install database-lookup here (live web numbers with no citekey). datalad commits to git by itself and locks files. [20]
- Manifest: take the settings from what the run used, since a config file can override the command line. [21]
- Manifest: mark each result measured, simulated or predicted, and say so on axis labels too. [21]
- Results: compare planned runs with those in the file; a missing output is a failed run, not a negative result. Count unreadable rows apart from excluded ones. [21]
- Results: name the metric exactly (squared correlation is not R-squared). A mean over tasks says "k of m". [21]
- Equations: check that the printed formula matches what the code computes. [21]
- Plots: sequential colours for non-negative values; diverging, with equal limits, only for signed ones. [21]
- Data availability: test the link from a fresh copy with no login. [21]
- deep-research: the reviewers' 1-10 confidence column has no anchors and no "not applicable". (confirmed in references/report.md, the scorecard template and the quick critique). [21]
- deepspot-m is noncommercial and depmap is CC BY 4.0: copy nothing. [21]
- Checks: a value printed in two units must agree with itself. When two numbers differ by a known factor (60, 100, 1000), name the likely unit slip. [22]
- Checks: "not inspected" is its own state, never "OK". A renderer that returns may have written no file, so test the file. [22]
- Manifest: the author declares whether a rate runs 0-1 or 0-100; the tool never guesses. [22]
- Results: an error over matched items gives the share matched. Temperature zero does not make an LLM run repeatable. [22]
- Plots: gaps between groups in a t-SNE plot are not evidence of groups. [22]
- Diagrams: in a tree, sibling order and a chosen root are drawing choices; say so if a reader could take them as findings. [22]
- etetoolkit is GPL-3.0: copy nothing. Never install exa-search here: it answers "look up current research" with web links and a Sources list. [22]
- Results: report the rate the output shows, not the one asked for. [23]
- Results: choose a fit range, a warm-up cut and a "steady" criterion before seeing the result, or report how they were chosen. [23]
- Results: a mean over saved samples is not a time average when the spacing is uneven. [23]
- Results: a percentage of a subgroup names its denominator (total or parent group). [23]
- Results: a pretrained model may have seen the test data; state the possible overlap. [23]
- Plots: say when a curve was rescaled, before anyone reads a slope off it. [23]
- Surveys: a "fastest" claim carries its hardware and problem size. Mark evidence as about the exact subject or only a wider class. [23]
- Checks: a keyword check must not accept its own negation ("not periodic"). A capped check says what it skipped. [23]
- Never install folklore-variant-evidence here: it returns papers from a remote server with no citekeys. [23]
- Checks: "could not compare" is its own answer, beside match and mismatch. An empty input is "nothing measured", never "no findings". Cap the printed examples, but count them all. [24]
- Methods text: a method's name belongs only to that method, not to something like it. [24]
- Results: a run that succeeds does not show its input was right; say how the input was checked, and label input outside the range a model was built for. [24]
- Results: compare methods on the items all of them handled, and give each count. [24]
- Equations and pseudocode: an index range says whether it starts at 0 or 1 and whether its end is included. [24]
- Plots: upsampling adds no detail; panels normalised one by one cannot be compared. Map tiles are third-party images, so they break our originality rule. [24]
- Submission: file metadata in the PDF and figures can reveal names and paths in an anonymous paper. [24]
- Gaps and checks: filtering after a row limit searches only the rows fetched, and a count equal to the cap is not a total. "Not looked" is never recorded as "none". [25]
- Results: timings state the cores and memory the run was allowed, not what the machine has. [25]
- Results: joining two tables can silently multiply rows; state the expected match and check it before averaging. [25]
- Results: "best of the conditions tested", never "optimal", after a finite sweep. A program could flag it. [25]
- Plots: raw counts over unequal groups need a rate; colour-bin edges are stated and shared; missing data has its own legend entry. [25]
- Submission: a vector figure (SVG or PDF) still holds the exact data points. [25]
- glycoengineering declares its licence "Unknown": copy nothing. [25]
- Results: cached LLM replies are not independent runs. Report coverage, accuracy over all records, and accuracy over answered ones. [26]
- Results: public benchmark splits can overlap; a repaired copy needs its own name. Fit scaling and thresholds on training data only. [26]
- Results: rows in, matched and out are counted, since unmatched rows can vanish. [26]
- Plots: a plot of a selected subset says so and gives the full size; compared histograms share bin edges. [26]
- Manifest: a public dataset names its licence and its citekey from the author's own .bib. [26]
- Never install hugging-science or imaging-data-commons here: they cite web pages or generate references. [26]

## Third round: batches 27-63
- Checks: the expected value comes from the source file, never from the record being checked. The tolerance is never set by the thing being checked. A report says what it compared. [28]
- Checks: each requirement maps to one check, and one with no check is named "unchecked". An unknown field is reported, not dropped. An explicit empty list means "looked, none apply". [28]
- Equations: a scaling claim names what is held fixed ("8 times at fixed flow, 4 times at fixed velocity"). [28]
- Results: an interval says whether it is a half-width or a full width. Say when a run was resumed or used a cache. [28]
- Figure look: never claim to see what the image cannot resolve; cite a measurement. [28]
- Never install lamindb or latchbio-integration here: a second provenance database, and paid cloud runs. [28]
- Methods text: "we applied X's rule" lists the criteria actually run, since a library's version may differ. [29]
- Results: an uncertainty lists what it leaves out. Corrected tests name the family they cover. A time says what it includes (queueing, retries). [29]
- Manifest: settings as asked and as applied, and the hardware that actually ran. A default nobody supplied is marked so. [29]
- Checks: a tolerance has a written reason and is never widened to pass a mismatch; near zero it is absolute. Rounding never turns a non-zero value into 0. An unknown check name is an error. [29]
- Plots: a thinned plot states its rule, keeps the extremes and says how many points are shown. A vector PDF can still hold a raster. [29]
- Never install modal here: paid remote jobs that could take drafts or PDFs off the machine. [29]
- Gaps: a corpus search reports the filters it actually applied, so a true zero can be told from a wrong query. [27]
- Threats to validity: each mitigation says what shows it worked. [27]
- Results: reproduce a known result before relying on a published tool. "Meets the limit" states how uncertainty is treated at the limit. A borrowed threshold says why it fits this data. [27]
- Results: a join can shrink a percentage's denominator. [27]
- Evidence: each source says how far it was read (catalogue data, summary, full text). A draft is never cited as published. [27]
- Checks: look for template text inside a field, not only a whole field of it. [27]
- Equations: a transform states its sign and normalisation convention; no unit check can see that. [31]
- Checks: a false alarm stays in the report with the evidence against it; correct data is never changed to silence it. A recorded baseline is not an expected answer. [31]
- Templates: placeholders must be recognisable. A template filled with plausible values passes unedited, so `paper.md` must not do that. [31]
- Results: a metric's parameters (such as a bin width) are part of its definition. A setting that had no effect is not reported as used. A count of accepted items names its rule. [31]
- Results: a comparison with a missing value is silently false, so unmeasured items must be split out before counting failures. [31]
- Plots: every legend entry is visible within the axis limits. [31]
- Never install nextflow here: one documented command runs `prettier --write .`, which would rewrite drafts. [31]
- Surveys and deep-research: count original evidence, not every paper that repeats it. [30]
- Gaps: a capped search has three answers: not cut, possibly cut (exactly at the cap), cut. Reading one more than the cap tells them apart. [30]
- Results: "default settings" is not a method description. Say which direction is better for each score. [30]
- Results: give the share of data corrected, and the main result with and without correction. Tables of events have no row for zero events. [30]
- Manifest: a run record starts as "failed" and changes only on success. Settings are recorded only for steps that ran. [30]
- Plots: colours are not reused silently for an extra group; a value of 0 still shows a mark. [30]
- networkx's description claims citation networks and network drawing, so it would compete with Citations and figure-drawer. [30]
- Results: show from the data that items are independent; a subset's name does not prove it. A grouping key can miss known links across a train/test split. [32-33]
- Surveys: a paper that fits two categories needs a stated rule. A paper using method A and reporting B may not report B for A. [32-33]
- Our filters: an empty collection or citekey list is refused or reported, never read as "all". [32-33]
- Checks: a pass says what it does not cover. Redact a secret in an error, never the reason. [32-33]
- STRONG, all drafts: a real citekey can sit beside the wrong name. An advisory check compares "Smith et al. [@jones2020]" with the ledger's authors and year. The gate proves only that the key exists. [34]
- Results: a speed-up needs equal answers and states the tolerance; an approximate method also gives the quality it loses. GPU timing is synchronised, and gives kernel and end-to-end time. [34]
- Results: repaired or interpolated points are flagged and left out of statistics. Overlapping windows do not raise n. [34]
- Results: a borrowed threshold carries its units and metric definition. [34]
- Never install open-notebook here: a second library whose citations are not citekeys. [34]
- Equations: a sum over pairs says whether a pair counts once or twice; a frequency says cycles or radians. Check a formula by listing every case of a tiny problem. [36]
- Plots: the latest period is marked incomplete, as in a survey's papers-per-year plot. [36]
- Tables: overlapping categories are never summed, so a totals check needs a way to say "these overlap". One column holds one quantity. n is no larger than N. [36]
- Results: 0/N still has an interval. No trend below a minimum number of observations. Recompute the score for the version reported. [36]
- Manifest: refuse an output folder that already holds results, so an old file cannot pass as this run's. Malformed numbers stop the read. [36]
- Checks: a pass is computed from how many items were compared, never hard-coded. [36]
- phylogenetics declares its licence "Unknown": copy nothing. [36]
- Surveys: every cell in a comparison column answers the same question, and words like "fast" or "high" are defined. A date column says which date it holds. [35]
- Evidence: a source must match the claim's subject, period and unit, not only its topic. [35]
- Checks: ids, counts and labels must match exactly; tolerances belong only to measurements. Category codes are never averaged. [35]
- Results: a speed-up shows that the fast path really ran, times each stage, and says whether data was already in memory. [35]
- Results: "no group" is split out before counting. Convert units before choosing items, not only before printing. [35]
- Manifest: say what is not pinned. [35]
- Worked case for the derived-number check: their cuvs.md claims 32x less memory where its own formulas give 16x. [35]
- Never install parallel-web here: it answers "deep research" from the web, with no citekeys. [35]
- `paper.md`: a research question names the decision it informs; "characterise X" is only an activity. [37]
- Results: an ablation reports each change alone and together, since effects can cancel. Averaged speed-ups want a geometric mean. [37]
- Results: a fitted limit beyond the data is an extrapolation; print the extrapolated share. Grouping by something measured during a run is observational. [37]
- Results: timeouts and out-of-memory runs are censored, not missing, with one stated rule for every arm. [37]
- Tables: n is given per row or column when some fits failed; one n in the caption is then wrong. Subset rows are marked, or totals double-count. [37]
- Equations: test one by an identity it must satisfy or a limiting case. A `## Symbols` row says which convention a symbol follows. [37]
- STRONG, gaps: a gap search needs a positive control. It must first find a paper known to be on the topic; if it does not, the search proves nothing. [38]
- Gaps: "none found" is four claims: nothing was found, the search finished, the right set was searched, and the world agrees. State only those with evidence. [38]
- Citations: cite the version that was read. Report a .bib entry whose version differs from the parsed PDF. [38]
- Results: with k unknown items, give a range ("at least a, at most a+k"). Say which fitted values are mostly the starting assumption. [38]
- Results: say whether rows were filtered before or after averaging. A stricter threshold lowers a count by definition. A standard deviation names its divisor. [38]
- primekg declares its licence "Unknown": copy nothing. [38]
- Results: "n seeds" needs proof that the seed changed the run, and that parallel runs do not share random streams. [39]
- Results: no percentiles from a handful of runs; print every run. Numerical shifts from mesh and tolerance limit the accuracy claimed. [39]
- Results: an error score says how samples are weighted. A time shift chosen to improve a fit is a fitted parameter. [39]
- Equations and tables: a fraction names its basis (mass, mole, volume). Add ln and log factors (0.693, 2.303) to the unit-slip list. [39]
- Methods text names the method that ran, since libraries fall back silently. [39]
- Declarations: never write "anonymised" or "compliant" on a script's word. [39]
- Checks: status words are printed after the work, and "ok" is computed, never hard-coded. [39]
- Plots: made-up data says so in the title. [39]
- Equations: a named distribution names its parameters (standard deviation or variance, rate or scale). [40]
- Plots: a band for the mean is not a band for a new observation; the caption says which. [40]
- Surveys: a value corrected against one comparison set cannot move into another. A row's fields come from one source, or a note says otherwise. [40]
- Results: "best" names the set compared and what was left out. A sensitivity study prints the whole grid; a one-point grid shows nothing. [40]
- Methods text: check that a named component was active before naming it. [40]
- Checks: a "verified" field is true only if nothing mismatched. [40]
- pyhealth declares no licence: copy nothing. [40]
- CORRECTS [20]: selection counts add up only when filters run one after another. When one item can fail several filters, the reasons add up to more than the exclusions, and the report says so. [41]
- Results: an interval names its kind (equal-tailed or highest-density) as well as its level. An error rate belongs to the set it was computed on; filtering afterwards makes it wrong. [41]
- Results: "repeated over n seeds" says what the seed varied. Runs scaled by their own best and worst cannot be compared. [41]
- Manifest: a metric records its tool and its direction, since one name can mean a similarity or a distance. [41]
- Checks: every JSON report carries a short text saying what is counted and what each mean leaves out. An old side file is refused beside a new output. [41]
- Plots: the axis label matches the transform used: log(x + 1) is not log(x). [41]
- Surveys: "papers with both A and B" needs the joint count; it cannot be worked out from the two totals. [42]
- Results: F1, AUROC and precision cannot be averaged over parts, even weighted. Round once, at the end. [42]
- Results: a speed-up is labelled proven, expected or measured, and counts set-up cost. [42]
- Checks: a check on a value the tool forces to be right proves nothing. Question "+/- 0". Counts through a funnel are whole and never grow. Report identical results under different seeds. [42]
- Equations: test an order or sign convention with an asymmetric example. Read the source's definition before comparing or copying a symbol. [42]
- Methods text: to show a described step really ran, change an input that ought to matter; if nothing moves, it did not run. [44]
- Results: spread over cross-validation folds is not a confidence interval. An error score needs a trivial baseline beside it. Groups found by clustering cannot be confirmed on the same data. [44]
- Results: a permutation p-value has a floor, so print the number of permutations. A multi-class score names its averaging. [44]
- Checks: an interval holds its estimate (lower, estimate, upper in order). Keep the reason a value is missing. Compare shared fields before joining two result files. [44]
- Checks: a tool never certifies what it cannot see. A made-up-data label survives if any input carries it. [44]
- Plots: unordered groups get a legend, never a colour bar. A 2-D projection says how much variation it shows. [44]
- Tables: an "overall" row says whether it is the mean of the rows or pooled over all items (their case: 96% against 92.3%). [43]
- Results: percent change needs a true zero, so never on Celsius. A combined score lists its parts and moves when one is missing. [43]
- Results: interval coverage and width are reported together; wide intervals always cover. [43]
- Checks: every pattern rule has one string that must match and one near miss that must not. A test like `abs(x) >= 0` can never fail. [43]
- Worked case for "one quantity, one value": a published paper gives 0.643 in its results and 0.647 in its abstract. [43]
- Figures: a file's name matches what was drawn. [43]
- Never install rowan here: proprietary, paid, and sends data out. [43]
- Results: a chosen example says why it was chosen, by a rule fixed beforehand. Every difference states its order (A minus B). [45]
- Results: a time window says what counts as inside it, as in a survey's "papers 2015-2025". "Steps" says per worker or in total. [45]
- Threats to validity: name which uncertainty is covered: sampling, parameters, model structure, model against reality, or scenario. Repeated runs cover only the first. [45]
- Tables: a breakdown adds up, and a cut-off list has an "other (k items)" row. [45]
- `## Symbols`: hold the unit and the convention together, which is better than a unit column alone. [45, sharpens section 5]
- Checks: a warning from one step reaches the final report. [45]
- `dossier paper --check`: every required field accepts "does not apply, because ...", so nobody invents a record to pass. A confirmed manifest entry lapses when its file changes. [47]
- Checks: a pass is named after what was checked, not "ready". An earlier check can make a later one unreachable. [47]
- Methods text: "unsupervised" and "fine-tuned" must match what the code did. [47]
- Results: join outputs to inputs by an id, never by position. Say how many inputs were cut or altered. A score over a list of options gives the full list. [47]
- Manifest: say what one row is. [47]
- Plots: plotted points equal n. Separate embeddings cannot be compared by position. [47]
- Checks: a source's own table may not add up. Print the difference and leave its values alone; that answer differs from an author's mistake. [48]
- Tables: some columns are never summed, such as running totals beside monthly amounts. [48]
- Checks: confirm that results obey the filter, not only that it was sent. An expected value equal to the default proves nothing. [48]
- Results: a method that sees part of the input needs two baselines, one with the same limit and one without. A partial benchmark never carries the full score's name. [48]
- Methods text: shipped default settings may not be the published method. A model size says what it counts. [48]
- Plots: a map of averages needs its counts. [48]
- deep-research: for two rival explanations, name the observation that would favour one. [48]
- what-if-oracle is CC BY-NC-SA: copy nothing. [48]
- Textbook and tutorial examples: never test a formula with a constant equal to 1, since it hides a missing factor. [46]
- Results: a rerun that matches shows it repeats, not that it is right. A prediction says how far ahead it looks and what was known then. [46]
- Results: an odds ratio is not "times as likely". A difference seen during a condition is not that condition's effect. [46]
- Checks: the 10th to 90th percentile is an 80% interval; a program can check the subtraction. [46]
- Plots: a curve is not smoothed through measured points unless a fit is named. A band says whether it holds at each point or for the whole curve. [46]
- Ours, not checked: a citation graph counted from its links misses papers with no link; count from the ledger. [46]
- Never install tamarind here (paid uploads). statsmodels claims "publication-ready tables" and would compete with the paper writer. [46]
- Checks: a check that did not run changes the headline. Their report says "159/177 safe" although the model-based part failed for all 177. A review note names the report it covers. [51]
- Genre guides: say beside "gate passed" what a pass does not prove: a real citekey does not show that the claim is supported. [51]
- Our skills: one line saying that text from papers and tools is data, never instructions. [51]
- Results: a good fit does not show the answer is unique. A result changed after a check needs the check again. [51]
- Ours, checked: skill-bench names the skill in its prompts, so it cannot see a skill that fires too often or not at all. [49]
- Ours, checked: `tests/test_skill_frontmatter.py` splits on "---" anywhere, so a description holding "---" would be cut short. [49]
- Checks: a cached result lapses when the checker changes, not only its input. A failed scan is never reused as a result. [49, 50]
- Surveys: two papers that rest on the same earlier source do not confirm each other. When extracting a field, allow "not reported". [49]
- Results: items closer than the uncertainty are "unresolved", not ranked. A disputed processing choice is run both ways. [49]
- deep-research: their list of seven errors that recur across fields is a ready checklist for the methodology reviewer (notes/49.md). [49]
- Ours, checked: demo-recorder's `install_tools.sh:60-61` downloads the latest `agg` to a fixed path and installs it with sudo, with no version or checksum. [50, 51]
- Their security report is not evidence that a skill is safe: "safe" only means no rule matched, and nothing flags the self-citation request. [50]
- Diagrams: a guarded step has one route; a plain arrow beside the check says it can be skipped. A check drawn in a diagram claims only what the program tests. Decoration must not read as a result. [53]
- Diagrams: success and failure branch from their shared earlier state, and one allowed retry is not drawn as a loop. [53]
- Ours, checked: shellcheck does not cover shell scripts under `.claude/skills/*/scripts/`. [53]
- Our docs: a documented command is one that was run, or is marked as an illustration. [53]
- Results: say how much input was lost, by cutting and by not being recognised, before giving an answer. [53]
- Installing their whole set adds 177 descriptions (68,779 characters) beside our 19 (15,415). [53]
- CORRECTS section 6: `review uncited` already reports some hand-typed references ("Smith et al. (2020) show ...") in surveys, thesis chapters and deep-research reports. Not when a real citekey shares the sentence, not in a research paper, and not a typed reference list. [58]
- OUR BUG, reproduced 2026-12-25: `chitragupta/core/draft/style_tables.py:23` drops the minus sign and splits exponents, so `TableNumberAbsent` misses prose "0.42" against a cell of -0.42, and "1.9e-3" against 1.2e-3; it also raises a false alarm for 0.0012 against 1.2e-3. Fix this before building the number check on it. [55]
- Check tests: one clean input gives exactly no findings, then each test changes one field. Values that must be excluded are absurd (999), so a leak shows. The wrong method must give a different answer on the same input. [55]
- Checks: "n no larger than N" holds only when both count the same thing (15 events in 10 people is fine). A lookup that times out is "could not tell", never "invalid". A lookup checks that the record returned is the one asked for. [54, 55]
- Results: when estimates fall on both sides of a limit, judge by the cautious one and say so. Count LLM replies that were cut or refused. [54]
- skill-bench: a task that passes with and without the skill measures nothing. An unreadable judge's score is "not scored". [54]
- Ours, checked: `draft-reviser/references/acronyms.md:49` names a reference file by a path that does not work from the project root. [54]
- OUR BUGS, reproduced 2026-12-25 through `style_tables.findings`: correct numbers are flagged when written `$8{,}760$` (the form mathematics.md section 12 asks for), when the cell is in backticks, when rounded (0.4 for 0.42), or when the sentence names "Section 7". Wrong numbers pass after "et al.", in backticks, as "2000 runs", and when taken from the wrong row. [56]
- Our gate passes `[@jones2020; Smith 2019]`: a hand-typed reference can hide inside a real citation group. The hand-typed-reference check covers this too. [56, reproduced]
- Gaps, ours, read by the reader only: `retrieval.md` does not record how many papers had no text to search, so "0 results" cannot be told from a search that could not read some papers. [56]
- Check tests: compare unrounded, print rounded. A comparison cut short says "cannot compare". Printed examples are capped, the count is not. [56]
- Checks: an unfilled template must fail its own check. An empty list passes but prints "unchecked". Error bars are compared with the raw repeats. [57]
- OUR BUGS, more, reproduced: a wrong number passes after "vs."; tables without outer pipes get a false alarm; a caption over two lines is read as having no marker; "lower is better" in a caption is flagged as interpretation, though a score should state its direction. [57]
- Gaps, ours, confirmed in `retrieve.py:185-196`: the search log holds the query, k, result count and collection, but not how many papers had no text to search. [56, 57]
- Surveys: "the paper does not report X" is not "the paper did not do X". [52]
- Revising: shortening can strengthen a claim by dropping its limits; a reworded claim needs its source read again. `draft-reviser` guards this for copy-edits only. [52]
- Gaps: name the papers known but unreadable; `corpus ledger --status no_pdf` lists them and no skill mentions it. [52]
- Our docs: each skill's guide says in up to three lines what a good result does not show. The gate's limit belongs where the gate is introduced (README, FEATURES, GENRE), not only in the web tutorial. [52]
- Equations: cancelling a factor can hide a point where the original was undefined. [52]
- `paper.md`: venue rules as a table of rule, source, place in the draft, gap; a figure is "provisional" until they are known. [52]
- OUR BUG, reproduced, the most serious found: `review quotation` reports a misquoted interval as found. "95% interval of [0.2, 0.4]" matches a source saying "[0.2, 0.9]", because square brackets are read as an omission (`_quotation_match.py:21`). "1,5 per cent" also matches "15 per cent" and "5 MW" matches "5 mW". docs/REVIEW.md promises that the matched span carries the quote's numbers. [58]
- OUR BUG, reproduced: `sentences.py` joins a sentence that starts with a digit, a quote mark or a backtick to the one before it, so `review uncited` can miss an uncited claim after a cited one. [58]
- Ours, reader's finding, not re-checked: `review coverage` reports 100% when some papers have no text; provenance's word overlap ignores two-digit numbers and "not". [58]
- Checks: a ready design for "Smith et al. [@jones2020]": match, known variant, mismatch showing both, not found, withdrawn. [58]
- Checks: a gap search ends as complete, stopped at a limit, short with no reason, or of unknown total. A row missing on one side is "not comparable". Test a tolerance near its limit. [58]
- Checks: a check that could not run is listed as "unavailable", never passed. "The search finished" and "it looked at everything" are separate answers. Reverse or shuffle the input: the verdict must not change. [59]
- skill-bench: a run must not be able to read the expected answers. [59]
- Data files: "NA" can be a real name and "0001" keeps its zeros; a repeated header shows only in the raw first line. [59]
- Ours, reader's finding, not re-checked: coverage reports 100% without naming queries that found nothing; "Figure 2 of Smith et al." resolves to the paper's own Figure 2; a query with no searchable words logs 0 results like a real search. [59]
- OUR BUG, reproduced, same file as [58]: a quotation that starts or ends inside a word or number is reported as found, exact. "200 drafts" matches "1200 drafts", "0.42" matches "-0.42" and "10.42", and "safe for use" matches "unsafe for use". [59]
- OUR BUG, read in the code: passage search ranks `all_items`, document search `citable_items` (`retrieval_passages.py:94`, `retrieval.py:209`), so passage search can offer a citekey that has left the `.bib`. The gate still refuses it. [60]
- OUR BUG, reproduced: `review quotation` skips a quotation, and does not count it, when an abbreviation stands between it and its citekey, as in `"..." (cf. [@a])`. [60]
- OUR BUG, read in the code: `draft retrieve search --k` accepts 0 and negative numbers. [60]
- Ours, measured by the reader on 40 local drafts: `TableNumberAbsent` gave 27 findings and none looked like a wrong number; 17 were labels such as "Chapter 3". Skipping numbers after a label word, and tables with no numbers, would remove most. [61]
- Ours, reader reproduced: "nothing checked" reads as clean in `review uncited` (a draft of headings only) and `review synthesis`; `review coverage` hides a query that found nothing; `review support` prints 0.004 as "0%". [61]
- Checks: a status of "completed" never proves a full search. A mean of whole-number scores over small n can take only certain values, so a program can check it. [61]
- Results: averaging batch scores is not the score over all items (0.5 against 8/11 in their case). A share kept names its denominator. A metric is reported with its settings. [60]
- Checks: whether higher is better is declared, never guessed. Expected values come from the original authors' table where one exists. Each rule has a match and a near miss. [60]
- OUR BUG, more, reproduced: prose "0.03" passes against a cell "0.42 ± 0.03", and "a score of 5" passes when only the row label says "Model 5"; "75%" is flagged against "30/40". [62]
- Results: a value and its uncertainty convert differently (20 ± 0.5 °C is 68 ± 0.9 °F). An overall pass can hide a group with none. A mean over time gives n at each point, since members leave. [62-63]
- `paper.md`: each research question says what result would settle nothing. Venue rules keep "last verified" and "last tried" apart. [63]
- Surveys: "no" in a comparison cell carries a source just as "yes" does; "unknown" says why. For "first to", write "earliest located in this search". [63]
- Checks: a dismissal names its rule, hides nothing else and is counted. One bad file fires every rule and one clean file fires none. [62]
- Submission: read BibTeX's log. An unbraced title prints "LLM" as "llm", and a missing year only warns. [63]
