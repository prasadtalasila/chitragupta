# Measured: what a full Docling parse of the bib corpus costs

A dated record, oldest first. Host throughout: 4x NVIDIA A40 46GB, driver
555.42.02, CUDA 12.5, 96 logical CPUs of which this container is allowed
48 (`Cpus_allowed_list: 0-23,48-71`). docling 2.117.0, torch 2.7.1+cu126.

Raw per-run data is in `results/<date>-<tag>/`. Reproduce with the
commands in [README.md](README.md).

## Which sections are current

**Read this before quoting a number.** Nothing here is deleted when a
later run overturns it -- being able to see which conclusions were wrong,
and what corrected them, is the point of the directory (see
[PARALLELISM-PLAN.md](PARALLELISM-PLAN.md)'s method). But that only works
if it is obvious which is which, so:

| Section | Standing | |
|---|---|---|
| 2026-08-02 baseline (["Wall clock"](#wall-clock), ["The GPU is not the bottleneck"](#the-gpu-is-not-the-bottleneck)) | **Superseded** | Extrapolated from a 16-PDF sample; understated the serial baseline by 41% |
| [2026-08-02: OCR costs more than the GPU saves](#2026-08-02-ocr-costs-more-than-the-gpu-saves) | **Partly superseded** | The 2.46x is a *serial sample* figure. Measured: 2.08x serial, up to 4.79x parallel. Its qualitative finding -- what OCR recovers, and in how few documents -- still stands and is not measured anywhere else |
| [2026-08-02: the converter rebuild](#2026-08-02-the-converter-rebuild), [spreading workers across the four A40s](#2026-08-02-spreading-workers-across-the-four-a40s) | Current | Superseded only in absolute wall clock, not in ratio |
| [Per-worker startup](#per-worker-startup-where-the-10s-goes-and-how-much-of-it-is-shareable) | Current | |
| [2026-08-04: the full-corpus sweep](#2026-08-04-the-full-corpus-sweep) | **Current** | The first whole-corpus measurement; corrected everything above it |
| [2026-08-04b: repeats](#2026-08-04b-repeats-and-where-the-time-goes) | **Current** | Overturned the 32-vs-48 "knee" from the single-run sweep |
| [2026-08-07: does the quotable passage survive a re-parse?](#2026-08-07-does-the-quotable-passage-survive-a-re-parse) | **Current** | Corrected "same-configuration runs reproduce exactly", which had been asserted in three documents |
| [2026-08-08: what a drift sweep costs](#2026-08-08-what-a-drift-sweep-costs) | **Current** | The first measurement of `dossier status --all`, on the real corpus |
| [2026-08-10: `overlap` and `scan` -- what the fingerprint index (#110) and the whole-draft scan (#111) actually buy](#2026-08-10-overlap-and-scan----what-the-fingerprint-index-110-and-the-whole-draft-scan-111-actually-buy) | **Partly superseded** | Its cold/warm figures still stand -- re-measured at 26.8s after #131 bumped the tokenizer version, which was expected to make them stale and did not. Its claim that `scan`'s findings are the input a gating decision would be tuned against is what the 2026-08-13 section actually tests |
| [2026-08-13: what an `overlap_gate` would block, and how much of it would be wrong (#130)](#2026-08-13-what-an-overlap_gate-would-block-and-how-much-of-it-would-be-wrong-130) | **Current** | The first false-positive measurement of the gate #130 proposes, over a real 15-chapter book. Found References masking broken for book-numbered headings (72x the gateable population) and no threshold with a true positive at any width |
| [2026-08-13b: does a gram's corpus document frequency separate boilerplate from reuse?](#2026-08-13b-does-a-grams-corpus-document-frequency-separate-boilerplate-from-reuse) | **Current** | Follows the section above, which found the discriminating feature and quantified it only partly. Measured at gram rather than finding granularity it explains 12 of 14, against that section's 8 |
| [2026-08-13: does the skip-gram tier (#133) catch what the exact tier misses?](#2026-08-13-does-the-skip-gram-tier-133-catch-what-the-exact-tier-misses) | **Current, capability arm only** | Confirms the every-Nth-word design works synthetically. Its "precision arm: not run" half is superseded by the section below, which ran it |
| [2026-08-14: tier 2's first real precision number, and the two bugs that had to be fixed to get it (#180)](#2026-08-14-tier-2s-first-real-precision-number-and-the-two-bugs-that-had-to-be-fixed-to-get-it-180) | **Current** | The precision arm the section above could not run. Two mechanical bugs accounted for 163 of 190 raw findings; on the 27 that survive, precision is 2/27 and both true positives are passages the exact tier already reports |
| [2026-08-15: does the embedding tier (#134/#164) catch what neither deterministic tier can?](#2026-08-15-does-the-embedding-tier-134164-catch-what-neither-deterministic-tier-can) | **Partly superseded** | Tier 3's first measurement. Establishes that a *sentence* is the wrong comparison unit in this corpus -- the one hand-verified organic pair scores 0.55 as a sentence against 0.59-0.61 of same-paper noise, and 0.71 windowed -- and that both organic pairs #134 names are reported. Its capability arm is a graded fixture and its two organic pairs are the ones #134 names in prose; its precision arm reports a 162-finding population and **no precision number** -- none of it is labelled. Its severity-mix figure (151 `long`/7 `short`/4 `quoted`) was flagged as stale after #189 changed how `quoted` is computed; the [2026-08-16 section](#2026-08-16-which-drop-in-embedding-model-does-tier-3-overlap-detection-see-the-most-with) re-ran the same model and corpus and found 146/7/9 -- that is the current mix |
| [2026-08-15b: the recall question, asked by reading](#2026-08-15b-the-recall-question-asked-by-reading----how-much-organic-paraphrase-does-each-tier-see) | **Current** | The only recall measurement here, and the one #134's plan assumed existed: 48 claims judged by reading each against the source it cites. 22 are close paraphrase; tier 3 is the only tier firing on 8 of them, against skip-gram's 2-of-59 measured the same way before tier 3 existed. Re-derives, by a committed script, what the 2026-08-14 session produced and did not commit |
| [2026-08-16: which drop-in embedding model does tier-3 overlap detection see the most with?](#2026-08-16-which-drop-in-embedding-model-does-tier-3-overlap-detection-see-the-most-with) | **Current** | The first cross-model comparison. All three candidates catch all four graded-ladder rungs; organic recall over the same 22 close-paraphrase pairs ranges 11/22-13/22, with `all-mpnet-base-v2` (the shipped `config.toml.example` default) ahead by 2 pairs at a middling finding-volume cost. Not a precision measurement -- see its own "what this does not measure" |
| [2026-08-16: retrieval and reranking, against real drafting judgments](#2026-08-16-retrieval-and-reranking-against-real-drafting-judgments) | **Current** | Arm B of #194. A different question than the section above: not "which embedding model does tier 3 agree with most", but "which retrieval configuration finds the citekey a real drafting session cited", scored against 48 real (query, citekey) pairs. **BM25 outright wins** every row here, dense+rerank and the SPECTER2 cascade included |
| [2026-08-16: retrieval quality against what a drafting session actually logged](#2026-08-16-retrieval-quality-against-what-a-drafting-session-actually-logged) | **Current** | Same nine rows as the section above, a different ground truth: 96 real `search`-mode queries logged live by `retrieval.md` across all 15 chapters, scored against each chapter's real kept-citekey set rather than a reconstructed single-citekey pair. **BM25 still wins on nDCG@5**, but SPECTER2 standalone has the best recall@5 here, and reranking is not uniformly helpful -- it actively hurts `all-MiniLM-L6-v2`. Its nDCG numbers are **not comparable in magnitude** to the section above's -- see the section's own methodological note before quoting one against the other |
| [2026-08-16: retrieval quality with a ground truth no retrieval method built](#2026-08-16-retrieval-quality-with-a-ground-truth-no-retrieval-method-built) | **Current** | A fairness correction, not a third opinion: the two sections above both score against citekeys a session *kept after BM25 surfaced them* -- a paper dense retrieval found that BM25 never showed a human has no way to score as a hit. This section's ground truth comes from neither: 256 real bib entries' own author-assigned keywords, query = the keywords, correct answer = that entry itself. **BM25 still wins outright** (recall@5 0.80, nDCG@5 0.73, the highest of any row in any of these three sections) -- the strongest evidence yet that the win is real, not an artifact of who built the test. But the SPECTER2 cascade, the worst row in both sections above, is here the **second-best row overall**, beating every standalone dense/rerank row -- read as a property of this section's self-retrieval task favouring paper-level similarity, not a bug fixed in the cascade's own code, which is unchanged from the sections above |
| [2026-08-26: where a cross-encoder rerank sits, relative to the per-citekey cap](#2026-08-26-where-a-cross-encoder-rerank-sits-relative-to-the-per-citekey-cap) | **Current** | Planning input for #380 (roadmap B4), at the shipped pipeline's own shape -- chunks, cap 3, pool 20 -- which none of the three sections above measure (they collapse to one chunk per paper over a pool of 50, which is a cap of 1 applied after the rerank). **The cap position is strongly observable**: moving the rerank across the cap changes which papers survive on 217 of 256 queries, and #380's stated order is the better one. But reranking is a **wash for finding the right paper** (recall@5 identical at 156/256; the answer is lost 20x and gained 20x), it does **not** move `distinct@5` at all -- so B4 does not unblock #310 -- and **reranking BM25 does not help either**, which answers the open question the first of those sections left. All three findings were re-run against `ms-marco-MiniLM-L12-v2` and `BAAI/bge-reranker-base` and survive the change of reranker |
| [2026-08-26b: what cross-encoding the over-fetched passages costs](#2026-08-26b-what-cross-encoding-the-over-fetched-passages-costs) | **Current** | The cost half of #380, which the section above deliberately left unmeasured. At the shipped pool of 20 the cheapest reranker makes an `embed_index.search()` call **2.5x** more expensive on a GPU and **5.75x** on a CPU; `bge-reranker-base`, the quality winner above, costs a full **second per call on CPU**. Read beside that section's "recall@5 unchanged", this is what makes `rerank = false` the only defensible default |
| [2026-08-27: does claim-support checking (#C2) separate supported claims from unsupported ones on this corpus?](#2026-08-27-does-claim-support-checking-c2-separate-supported-claims-from-unsupported-ones-on-this-corpus) | **Current, qualitative only** | 71 real citations scored across four real drafts; a human read of the 20 lowest- and 20 highest-scored found the dominant failure at the low end is the wrong passage being matched, not genuine non-entailment. No `labels.json`/`--crosscheck` was run, so there is no separation statistic here, only the qualitative pattern and its examples |
| [2026-08-29: does stripping interrogatives recover the recall a question-form query loses (#453, roadmap E1)?](#2026-08-29-does-stripping-interrogatives-recover-the-recall-a-question-form-query-loses-453-roadmap-e1) | **Current** | Re-runs docs/CORPUS-SEARCH.md's own measurement against today's 256-row corpus (up from 208). Confirms the **provably inert on keyword queries** property (recall@5 and nDCG@5 both exactly unchanged) and finds **full** recovery for a `"what is X"`-form question here, not the partial recovery the original write-up found for a three-template mix -- read as a property of this narrower template, not a correction to the original finding |
| [2026-09-15: what a passage-level BM25 unit costs and buys (#769)](#2026-09-15-what-a-passage-level-bm25-unit-costs-and-buys-769) | **Current** | The unit change #769 asked for, scored on both arms above with passage hits collapsed to citekeys. **It loses recall** -- 0.8086 -> 0.6914 (keyword) and 0.8646 -> 0.7812 (live logs) -- because a document pools every paragraph's evidence into one score and a passage does not. What it buys is the evidence itself: hits cut mid-sentence fall from **99.8% to 16.4%**, every hit gains a page, and the returned text is the object that scored rather than a window chosen afterwards by an unrelated rule. Source diversity is **spent, not gained** (5.00 -> 3.72 of 5 at the shipped cap of 3), since the document unit is one-per-citekey by construction. Read as the case for an opt-in second unit, not for replacing the default |
| [2026-08-30: a full-suite re-run, and the three figures it moved](#2026-08-30-a-full-suite-re-run-and-the-three-figures-it-moved) | **Current** | Every script here re-run on 96 allowed CPUs against a 497-PDF corpus, so **no figure in it is like-for-like with the sections above**. Supersedes three: the 55m 30s serial baseline (now **42m 49s**), `scan`'s 26.8s cold corpus index (now **~62s**, because `scan` gained tiers 2 and 3 after that figure was taken), and the 16.5s converter cold start (now **free to rebuild per PDF**). The parallel efficiency curve is **unchanged**. Also finds the **OCR stage 33% slower** per corpus -- visible only serially, because at 12/24 workers the extra CPUs hide it |
| [The shipped embedding model is no longer the best-recall one](#the-shipped-embedding-model-is-no-longer-the-best-recall-one) | **Current, and it overturns a ranking above** | Organic recall is 14/15/16 of 22 for MiniLM-L6 / mpnet-base / multi-qa-mpnet, against the 2026-08-16 section's 11-13 with the **shipped default ahead**. The shipped default is now second. All three still catch 4/4 graded rungs. **Not a recommendation to change the default** -- one run, partly-resolving labels, and the winner also returns the most findings, with no precision measurement for any of them |
| [The corpus moved under every hand-authored label](#the-corpus-moved-under-every-hand-authored-label) | **Current, and it invalidates arms above** | Finding ids are built from parsed-passage offsets, and a re-parse moved them. Every arm scored against a committed `labels.json` is now scoring against a partial ground truth -- 4 stale in `overlap_gate`, 176 unlabelled in `overlap_df`, 18 stale in `skipgram`, and **41 of 48** in `retrieval_ground_truth`, which refuses to run rather than build a partial set. Arm B of #194 cannot be re-measured until a human re-judges its pairs |
| [Reproducibility: confirmed at power, and the rates reproduce](#reproducibility-confirmed-at-power-and-the-rates-reproduce) | **Superseded 2026-09-04** -- see the B2 row below, which re-ran the same three arms and found the multi-GPU rates roughly five-fold higher | The n=50 arm returned 0 differences and was discarded as underpowered, per this file's own ["Power, stated plainly"](#power-stated-plainly). Re-run at **n=300**, the instability reappears and reaches the passage **text**: 0.33% same-config multi-GPU against a recorded ~0.3%, 0.67% across-config against ~1.0%, and 0/300 on one GPU. docs/ARCHITECTURE.md's contract is confirmed, not merely unchallenged |
| [2026-09-04: would a figure-similarity tier (#659) catch a draft figure redrawn from a source's?](#2026-09-04-would-a-figure-similarity-tier-659-catch-a-draft-figure-redrawn-from-a-sources) | **Current** | The whole corpus's 6,541 indexed figure crops, two encoders (CLIP, SigLIP), four graded TikZ fixtures. A first pass's numbers were **retracted mid-benchmark** by a page-clipping bug in the TikZ-to-PNG renderer (see "A rendering bug retracted the first numbers" below) -- the figures quoted here are the corrected re-run. Pipeline is sound (identity control passes both encoders). **SigLIP** ranks a style-matched trace of a real corpus figure **1st of 6,541** and a differently-styled same-label redraw **5th**, both inside a realistic top-10 review list; **CLIP** is markedly weaker on the same fixtures (133rd, 182nd). Both encoders lose almost all of that signal once the redraw's labels are genericized (rank ~450, indistinguishable from the unrelated negative control) -- the signal is substantially anchored to preserved text content, not pure geometry. **Recommendation: a narrowly-scoped ship, SigLIP only, explicitly described as catching a label-preserving redraw and nothing past it** |
| [2026-09-04: the #610 benchmark run (B1-B14)](#2026-09-04-the-610-benchmark-run-b1-b14) | **Current** | Fourteen measurements the paper's Evaluation section needs, ten of them run. **Six A40s, not four**, and a parse that gained tables and formulae (#632), so no parallel or GPU figure in it is like-for-like with anything above |
| [2026-09-04 (B1): parse throughput, like-for-like at last](#2026-09-04-b1-parse-throughput-like-for-like-at-last) | **Current** | Closes B1. The serial baseline **reproduces** -- 2,533s against 2026-08-30's 2,569s -- and the efficiency curve is unchanged at 100%/94%/88%. OCR costs **3.09x** at 12 workers. Also finds every `sweep_sync.py` row exiting **rc=1 on a 497-of-497 clean parse** |
| [2026-09-04 (B2): reproducibility at n = 300, and it got worse](#2026-09-04-b2-reproducibility-at-n--300-and-it-got-worse) | **Current for its measurement, superseded on both conclusions** -- see B2d below | Multi-GPU same-config is **1.67%** against a recorded 0.33%, across-config **2.33%** against 0.67%, which this section read as roughly five-fold up. B2d shows why it cannot be: every arm here is a **single pair**, and eight pairs at one fixed configuration span 0 to 6 differing documents. Its two conclusions have since failed -- "single-GPU determinism holds (0 of 300)" is one clean pair rather than a property, and "the qualitative contract stands" is false, because that contract claimed single-GPU exactness. The *recommendation* survives and firms up: the paper should stop quoting a rate |
| [2026-09-07 (B2b): the single-GPU counterexample, and the pin that was missing](#2026-09-07-b2b-the-single-gpu-counterexample-and-the-pin-that-was-missing) | **Current as a post-mortem on a record, not as evidence about the parser** -- B2c below has the arm it asked for | Set up as the 4-GPU arm B2 needed to separate its confound, and it is not one: 85 of 300 documents disagree with B2's parse, span counts up in all 85 and down in none, and **all 85 contain `$$` decoded LaTeX against none of the other 215**. The harness pinned `PARSER_OCR` but not #655's `PARSER_FORMULAS`, so the arm inherited `formulas = true` from the host. What stands is a counterexample, not a rate: a **formulas-on** single-GPU pool disagreed with its own partner on one document's passage text. B2's confound is untouched. The missing pin, and a guard against the next one, are fixed in `repro_check.py` |
| [2026-09-08 (B2c): single-GPU parsing is not exact, measured under the pin](#2026-09-08-b2c-single-gpu-parsing-is-not-exact-measured-under-the-pin) | **Current as the contended half of a contrast** -- its interpretation is superseded by B2d below | The first run under the parse-config pin, and comparable where B2b was not: all 300 `.txt` byte-identical to B2's. Four same-config single-GPU pairs instead of one, and `qi_enabling_2021` came back **215 passages against 216** -- a real quotation change, the bibliography entry splitting mid-venue that is already documented for multi-GPU. **But another worktree's session was competing for the same card**, and B2d re-runs the identical matrix on an idle host with 0 of 1,200 at the text level, so this section's reading of it as a *default-configuration* finding does not hold. Its value now is as the contended arm: quiet gave 0, contended gave 1 |
| [2026-09-08b (B2d): the quiet-host arm, and what it does to every rate in this file](#2026-09-08b-b2d-the-quiet-host-arm-and-what-it-does-to-every-rate-in-this-file) | **Current, and it retracts a claim from B2c while undercutting every published rate** | The same matrix on a genuinely idle host, **zero integrity complaints**. Single-GPU: sidecar bytes move in all four pairs and one span *label* flips (`section_header`/`text` on a running header, one category away from `page_header` and silent deletion), but the quotable **passage text is stable at 0 of 1,200** -- so "reproduces exactly" is still false, and B2c's text-level flip is **retracted** as a default-configuration finding. The wider result: **eight pairs at one fixed 4-GPU configuration gave 0, 1, 3, 4, 4, 4, 5, 6**, and every earlier record ran `--repeat 2` -- one pair. So 0.33%/0.67%/1.67%/2.33% are single draws from that spread, #695's five-fold rise is not established, and the paper should stop quoting a rate rather than pick a new one |
| [2026-09-04 (B3): attempted, and not obtained](#2026-09-04-b3-attempted-and-not-obtained) | **Failed, recorded as such** | The uninterrupted *control* arm deadlocked in the process pool at 0% CPU and was killed after ten hours. No pool-rebuild claim may be drawn from it. B3 remains open |
| [2026-09-07 (B3): the rebuild arms, measured at last](#2026-09-07-b3-the-rebuild-arms-measured-at-last----and-the-watchdog-arm-switched-off) | **Rebuild numbers current; its watchdog claim corrected below** | Rebuild costs **1.90x** wall clock and loses **0** documents; the pool narrows `[3, 1]` and terminates. The 2026-09-04 diagnosis was wrong twice over -- the nesting was not the cause and the control arm was not the one hanging; every arm ran over *zero documents*. Its claim that the watchdog arm "still hangs" is the thing the row below corrects |
| [2026-09-08: the watchdog hang, root-caused and fixed -- still unmeasured](#2026-09-08-the-stall-watchdog-hang-root-caused-and-fixed----still-unmeasured) | **Current** | Identifies the actual mechanism (a call-order race in `terminate_workers`/`executor.shutdown`, not the pool or the nesting) and fixes it. `--with-stall-arm` should now terminate rather than hang -- confirmed with a faithful reproduction using the real pool machinery, not with a run of the arm itself, which needs docling and was not available on the host that diagnosed this. Cancellation latency therefore remains unmeasured; what changed is that it is now *measurable* |
| [2026-09-04 (B4): the converged topic set's stability](#2026-09-04-b4-the-converged-topic-sets-stability-and-where-the-instability-actually-lives) | **Current, and it reframes every stability number above** | Like-for-like emergent ARI is **0.73** (recorded 0.80); refitting UMAP too drops it to **0.44**, so **most of the instability is UMAP's, not HDBSCAN's**. The converged arm's 0.41 must not be quoted -- 98.4% of documents are in more than one topic, so its partition is constructed |
| [2026-09-07 (B4b): both stability arms](#2026-09-07-b4b-both-stability-arms-and-the-improvement-that-mostly-is-not-one) | **Current** | Every grid setting loses about half its apparent stability when UMAP is refitted as the stage does: `hdb` 0.56--0.82 against `full` 0.35--0.51. The recorded 0.14 -> 0.80 improvement is **0.35 -> 0.37** like-for-like -- no measured difference. And the shipped defaults are not the most stable setting: `(5, 5, 5, 3)` scores 0.51 against their 0.37 |
| [2026-09-07 (B4c): the converged set gets an honest number](#2026-09-07-b4c-the-converged-set-gets-an-honest-number-and-it-is-better-than-the-one-being-retracted) | **Current** | The converged topic set scores **omega 0.60** over 10 resamples. The retracted partition-ARI of 0.41 was *understating* it, not flattering it. Emergent whole-pipeline ARI is 0.4405, inside B4b's independent 0.35--0.51 range |
| [2026-09-04 (B7): what shape the topic graph is](#2026-09-04-b7-what-shape-the-topic-graph-is) | **Current** | Closes B7. Edge counts are threshold-sensitive (1,039/759/551 across p) but **average clustering barely moves** (0.44-0.48). Edge sets survive a 10% document bootstrap at Jaccard **0.88 / 0.83** |
| [2026-09-04 (B10): the reuse tiers](#2026-09-04-b10-the-reuse-tiers) | **Current** | **Closes the 13-vs-15 discrepancy: both were right.** Tier 3 fires on **15 of 22**; 13 is where it is the only tier firing. Tier 3 still has **no precision number** (182 findings, all unlabelled). Tier 2's population fell 27 -> 12 after #548, but its precision cannot be quoted -- 18 labels match no current finding |
| [2026-09-04 (B11): all ten aids, and `union` priced at last](#2026-09-04-b11-all-ten-aids-and-union-priced-at-last) | **Current, and it supersedes the 2026-08-27 costs** | **`union`: 135 ms**, closing its "has not been measured" caveat and confirming it sits in `uncited`'s class. **`support` has roughly doubled** (+65% to +95%) while `verbatim` moved +4-18%. Diagnosed 2026-09-07 as a corpus *re-segmentation* effect, not a code regression and not a larger corpus: `support` scores one entailment pair per quotable passage, `verbatim` one fetch per source |
| [2026-09-04 (B9): the claim-support rating instrument](#2026-09-04-b9-the-claim-support-rating-instrument-built-and-unlabelled) | **Built, deliberately unlabelled** | The blinded 150-item instrument is committed and **no statistic is computed**. Found the four example reports hold only 71 scored findings -- fewer than one stratum needs -- so B9 must draw from a book |
| [2026-09-04 (B14): the keyword pipeline reproduces](#2026-09-04-b14-the-keyword-pipeline-reproduces-on-a-fresh-corpus) | **Current** | Closes B14/#606. Two arms reproduce **exactly** (69.4%, 88.7%) and two are +0.6 pp, on a re-parsed corpus with the keyword file regenerated. The paper may quote them |
| [2026-09-04: B6 and B12 were not run, and why](#2026-09-04-b6-and-b12-were-not-run-and-why) | **Not run** | Both need hand-authored ground truth that #610 itself declines to have generated by a model. Neither is blocked on code |
| [2026-09-17 (#789): query-side acronym expansion](#2026-09-17-789-does-expanding-a-querys-acronyms-from-the-tier-1-vocabulary-find-papers-that-only-spell-the-term-out) | **Current** | Zero of 256 self-retrieval queries and zero of 96 live-logged ones contain a vendored acronym, so on the shipped vocabulary alone every arm is **bit-identical to the baseline** -- the measurement says the feature is worth what the user's own acronyms file is worth, and nothing more. On a derived set that rewrites each expansion phrase to its acronym (149 rows, 106 expanded), it works: recall@1 0.5660 -> 0.5943 and nDCG@5 0.6887 -> 0.7049 on the affected rows, **8 queries better against 2 worse**, recall@5 unmoved, and the mean query-term document frequency up 264 -> 292 -- the precision cost, paid and visible. A per-term weight was swept in the same run (0.25 / 0.5 / 1.0) and **declined**: full weight led on every figure, so the setting is a switch. The observed sets are inert for a structural reason, not a sampling one -- a keyword list or a logged query that uses an acronym nearly always spells it out too, and expansion never re-adds a typed word |
| [2026-09-15 (#762): field-weighted BM25](#2026-09-15-762-field-weighted-bm25----the-seam-lands-the-weights-do-not) | **Current** | Both BM25 ground truths, one arm at a time. **Not established, not declined** -- and the difference matters, because #770 adds two more fields to the same seam. Title weighting is weakly positive on both arms at 2.0 (nDCG +0.0025/+0.0029, no recall lost) but the live-logs gain is **one query in 96** and the two arms disagree in sign at 4.0 and 8.0, so no value is supported by both. Abstract weighting is the clean result: **recall unchanged at every weight** on the independent arm, a 1-to-4-query loss on the circular one, with the field populated for 318 of 642 items so it is not a coverage artefact -- which bears directly on #772. Every weight therefore ships at **1.0**, where the seam costs nothing. Measures no precision, and the 48-row drafting-pair truth again could not be run |
| [2026-09-09 (#693): capping `support`'s premises works, and the lexical ranker does not](#2026-09-09-693-capping-supports-premises-works-and-the-lexical-ranker-does-not) | **Current, and it rules out the fix #693 proposed** | The cap is as cheap as arithmetic promised -- **5.3x to 102x** fewer entailment pairs, 62s of scoring down to 4s -- and it changes the report at every k from 8 to 128. **Argmax agreement is 0.565 at k = 128** and 0.146 at k = 8: the lexical pre-ranker and the entailment model disagree about which passage supports a claim more often than they agree, which is this project's own provenance-is-not-enough argument reappearing as a cost constraint. The harm is **strongly-supported claims reading as unsupported** (0.995 -> 0.138), i.e. false alarms at the top of the agenda, and the two drafts disagree about which k is safe. `support_premise_topk` therefore ships **off** and no k here is defensible. Points at a *semantic* pre-rank, which `embed_index.search()` already has the machinery for. n = 2, the only two of the five drafts still on disk; measures self-consistency, never precision, which still needs #757 |
| [2026-09-17 (issue 786): does the cross-encoder need the source title?](#2026-09-17-issue-786-does-the-cross-encoder-need-the-source-title) | **Current; closes 786 as declined** | Pre-registered against `plans/786-title-augmented-rerank-input.md`, on the shipped pipeline's shape, with the ground-truth leak controlled for rather than assumed away. **Title-augmenting the reranker's input wins**: on 256 keyword queries recall@3 0.5508 -> 0.6133, nDCG@5 0.5118 -> 0.5860, the correct paper lost 1x and gained 21x, and the gain **survives the low-overlap stratum** (+3/+4 queries, nDCG +0.036) where a title-only reranker collapses. Confirmed on 96 real logged drafting queries and on a second reranker. Two things the issue does not mention: the unstratified gain is roughly double the real one, and `distinct@5` pays 3.684 -> 3.449. And **it is still not an argument for `rerank = true`** -- on the live logs, no reranker beats the reranked path, and the title only brings it back to level. The two failure modes 786 names are measured: the 512-token window never binds (133 -> 146 median tokens), and the within-document spread compresses 39% without collapsing to ties -- though on the live logs a **title-only** reranker is indistinguishable from title+snippet, so on real queries the document-level signal is most of what the cross-encoder is using. Arm B is still well short of BM25's 0.7695 / 0.8047 / 0.7321 on the same query set. **Declined despite clearing the bar**: the bar compared B to the reranker as it exists, but `rerank` is off by default, and against what actually ships the change is recall@5 +3 of 96 and nDCG +0.002 |
| [2026-11-22 (#1232): spelling correction](#2026-11-22-1232-spelling-correction-off-and-on) | **Current** | 95.75% of corrections pick the right word; recall@1 on typo'd queries 0.563 -> 0.591, back to the clean-query 0.587. 2 of 964 logged queries changed, one for the worse. 19% of `--y-prev` paragraphs would gain a mostly wrong correction, so that prose is never corrected. Ships off |
| [2026-12-10: retrieval window size against draft quality](#2026-12-10-retrieval-window-size-against-draft-quality) | **Current** | The first measurement of a draft against the window it was drafted from. 24 surveys, 5 arms, one run at a time under a clean Claude Code config, all gate-clean. The document-unit window size (250 to 2,000 characters) moves no quality measure in the direction a wider window predicts, and most of the logged dose never reached the model. The passage unit scores higher on claim support (mean 0.522 against 0.365-0.408; 58% "supported" against 42-47%), a lead only: the score is unvalidated (B9 unrated). An earlier record contaminated by the operator's hooks was discarded, and its single-source finding did not replicate. Defaults unchanged |

The user-facing summary of everything still standing is
[docs/PERFORMANCE.md](../docs/PERFORMANCE.md); the reproducibility
contract is
[docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md#-what-is-reproducible-and-what-is-not).

## The corpus

`papers/bibliography.bib` has 646 entries; 501 resolve to a PDF on disk
(94 `non_pdf_attachment`, 50 `no_file_field`, 1 `pdf_path_gone`).

| | |
|---|---|
| PDFs to parse | 501 |
| Total pages | 13,400 |
| Total bytes | 1.54 GB |
| Pages: median / mean | 16 / 26.7 |
| Pages: p90 / p95 / max | 39 / 63 / 675 |

A single 675-page document is 5% of all pages. Any scheduling that picks
it up last is bounded below by that one document.

## Wall clock

Sample: 16 PDFs at even page-rank intervals (943 pages), so the sample's
page mix mirrors the corpus's.

| Configuration | s/page | Full-corpus estimate |
|---|---|---|
| 1 process, 1 A40 | 0.43 | **1h 36m** (per-page), 1h 56m (per-doc fit) |
| 1 process, CPU only | 1.37 | 5h 05m (per-page), 5h 21m (per-doc fit) |

> **Superseded 2026-08-04.** These are *extrapolations from a 16-PDF
> sample*, and both models understate a real run. Measured directly, a
> serial full-corpus pass with OCR **on** takes 6941.4s (1h 56m) -- which
> the per-doc fit got right and the per-page model missed by 21%. With
> OCR **off** the measured figure is 3330.4s (55m 30s) against a per-page
> prediction of ~39m: **41% low**. See
> ["2026-08-04: the full-corpus sweep"](#2026-08-04-the-full-corpus-sweep).

Per-PDF cost ranged 0.11-1.52 s/page, so read those as a band of roughly
1.5-2 hours on GPU, not a point estimate.

## The GPU is not the bottleneck

Sampled with `nvidia-smi dmon` during the serial run, and confirmed
against a CPU-only run of the same PDFs:

- **GPU SM utilisation averaged ~7%** -- mostly 0%, spiking to 47%.
- **VRAM: 1.7 GB of 46 GB** (3.6%).
- **The process sat at ~300% CPU** -- 3 of the 48 allowed logical CPUs.
- **Like-for-like GPU vs CPU on the same 6 PDFs: 32.0s vs 57.4s = 1.79x.**

One Docling process leaves ~93% of one A40 idle and touches 6% of the
available CPU; three of the four GPUs are never addressed at all. The
work is CPU-bound -- PDF backend, layout post-processing, and OCR (which
runs on onnxruntime, on the CPU) -- with short GPU bursts for the layout
and table models.

That 1.79x is the entire benefit the GPU currently delivers, and it is
why this work pursued CPU-level parallelism first and GPU assignment
second.

## Three code facts behind the numbers

1. **`chitragupta/cli/corpus/sync.py`'s parse loop is serial** -- a plain
   `for ref in references:`. Its own comment names `ProcessPoolExecutor`
   as the deferred candidate and pre-commits to the right shape (ledger
   writes stay on the main thread). The reasons it gives for deferring
   hold for the `pdftotext` default and for routine incremental syncs;
   they do not hold for a bulk Docling run.

2. **`chitragupta/pdf_text.py:_extract_docling` builds `DocumentConverter()`
   inside the function** -- once per PDF. `initialized_pipelines` is an
   instance attribute, so every document re-initialises the models.
   Measured cold start for the first converter: **16.5s**.
   `chitragupta/core/corpus/enrich/docling_parse.py` calls `_build_converter()` inside
   `parse_doc`, with the same effect.

3. **`AcceleratorDevice.AUTO` resolves to `cuda:0`, always**
   (`decide_device("auto") == "cuda:0"`, verified directly). A bare
   `DocumentConverter()` does use a GPU with no configuration -- but
   every process that starts picks *the same* GPU. Using all four A40s
   requires explicit device assignment; it will not happen on its own.

A fourth fact, host-specific but a live trap for worker sizing:

4. **`os.cpu_count()` reports 96 here; only 48 are allowed.** Pool sizing
   must use `len(os.sched_getaffinity(0))`. Sizing off `cpu_count()`
   would oversubscribe 2x. This already bit the benchmark run: a
   `taskset -c 24-39` invocation failed outright with `Invalid argument`.

## 2026-08-02: parallel `sync`, and the ceiling it hit

Measured 2026-08-02 with the real `python -m chitragupta.corpus sync`, not the bench
harness: 60 bib PDFs (1,166 pages), `parser.backend = "docling"`, OCR off,
via `[parser].workers`.

| workers | wall clock | speedup | efficiency |
|---|---|---|---|
| 1 | 444.4s | 1.00x | -- |
| 4 | 123.4s | **3.60x** | 90% |
| 12 | 120.3s | 3.69x | 31% |

Four workers scale almost linearly. Twelve buy essentially nothing over
four, and `nvidia-smi dmon` during that run says exactly why:

```
# gpu    sm%          <- GPU 0 pinned at 100%, GPUs 1-3 idle throughout
    0    100
    1      0
    2      0
    3      0
```

**The bottleneck has moved.** Before this work the parse was CPU-bound
and one A40 idled at ~7%. Enough CPU parallelism to saturate that GPU
turns the same workload into a *single-GPU-bound* one -- while the other
three A40s are never addressed at all, because Docling's
`AcceleratorDevice.AUTO` resolves to `cuda:0` in every worker process
(fact 3 above).

That is the argument that produced per-worker GPU assignment: the four
GPUs stopped being redundant the moment document parallelism landed. A 60-document sample already saturates one card at 12
workers, so the full 501-document corpus will too.

On smaller batches the per-worker model load dominates instead: over 8
documents, 4 workers gave 1.90x and 8 workers gave none (34.6s / 18.3s /
19.3s). Each worker pays its own cold start, so parallelism is worth
having in proportion to how much work there is -- which is why the
resolved worker count is capped by the number of documents needing a
parse.

Correctness was checked, not assumed: `content/parsed/` after a 4-worker
run is byte-identical to the serial run's, and the ledger rows match.

## 2026-08-02: OCR costs more than the GPU saves

Measured 2026-08-02 on the same 16-PDF sample and the same GPU, with
`bench_docling.py --no-ocr`. Raw timings:
`results/2026-08-02-phase0/gpu_reused_noocr.jsonl`.

| | s/page | Full corpus |
|---|---|---|
| OCR on (Docling's default) | 0.431 | ~1h 36m |
| OCR off | 0.176 | **~39m** |

**2.46x**, from one setting -- more than the 1.79x the GPU is worth.

> **Superseded 2026-08-04.** 2.46x is a *serial 16-PDF sample* figure.
> Measured end to end on the full corpus, OCR costs **2.08x serially but
> 3.91x at 12 workers and 4.79x at 24** -- it is CPU-bound, so it
> competes with the parallelism. Quoting 2.46x for a parallel run
> understates it by roughly half.
Docling's OCR runs on the CPU (RapidOCR on onnxruntime), which is a large
part of why this pipeline is CPU-bound.

### It is not free, and the cost is easy to miss

Turning OCR off changed the extracted text of **8 of the 16** documents.
That is the number to design around, not the speedup.

OCR only runs on *bitmap* regions, so what it recovers is text that
exists in the PDF as an image rather than as characters. Diffing the two
outputs, that breaks down as:

- **Publisher furniture** -- `IEEEAccess`, `DTU Library`, logos. Noise;
  losing it is an improvement.
- **Figure sub-captions** -- e.g. "(a) The system context physical block
  diagram models the boundary of the system...". Borderline.
- **Real content, on a minority of documents.** `afrin_resource_2021`
  lost **10.1%** of its characters: two complete tables, a
  three-column comparison matrix and an abbreviations list, both embedded
  as images. `perno_implementation_2022` lost a paragraph of body prose
  set in a graphical text box.

So the default is `ocr = false` (2.46x on this serial sample -- 2.08x to
4.79x measured end to end depending on worker count, see below), but it
is a trade-off rather than a free win, and the
parse-quality guard will not catch a bad choice -- it looks for
run-together words, not for content that never arrived. A corpus of scans
needs `ocr = true`; so does one where tables-as-images matter more than
parse time.

## 2026-08-02: the converter rebuild

`DocumentConverter` cold start is **16.5s** on this host, and
`initialized_pipelines` is an instance attribute -- so the pre-0.12.0
`chitragupta/pdf_text.py`, which built one converter per PDF, paid a model reload
for every document in the corpus. Both `pdf_text.py` and
`enrich/docling_parse.py` now build one converter and reuse it, and
`parse_corpus` defers the build until a document actually needs parsing,
so a fully-cached re-run loads no models at all.

## 2026-08-02: spreading workers across the four A40s

Measured 2026-08-02 with the real `python -m chitragupta.corpus sync` over the **whole
501-PDF corpus** (13,400 pages), `docling`, OCR off, 12 workers. The A/B
is the same binary either way -- `CUDA_VISIBLE_DEVICES=0` confines every
worker to one card, which is exactly the pre-v1.1.0 behaviour, since
`AcceleratorDevice.AUTO` resolves to `cuda:0` in every process.

| | wall clock |
|---|---|
| 12 workers, one A40 (`AUTO`, i.e. before this change) | 528.0s |
| 12 workers, four A40s (round-robin) | **326.2s** |
| Speedup from using the other three cards | **1.62x** |

Against the ~39-minute serial baseline, the full corpus now parses in
**5m26s -- about 7x**.

### Corpus size decides whether this is worth anything

The same change measured on a 60-document subset showed **nothing**:
122.4s at 4 workers, 123.0s at 12, with all four GPUs busy and the CPU
~85% idle. Per-worker startup -- spawn, importing torch and docling, then
loading the models -- dominates at that size, and no amount of GPU
spreading helps. It only pays once there is enough work to amortise
twelve workers' startup, which the full corpus has and a 60-document
sample does not.

This is also why the earlier reading of the 12-worker plateau as
"GPU 0 is the bottleneck" was too simple. GPU 0 *was* pinned at 100%, but
freeing it did not speed up the 60-document run at all -- the plateau
there was startup, not contention. Both effects are real; they show up at
different scales.

### Output is not bit-reproducible under concurrency

Comparing the one-GPU and four-GPU runs over all 501 documents: **6 files
differ**, by 0 to 59 bytes out of ~100KB each (under 0.06%).

The differences are not device-dependent -- parsing the same document
explicitly on `cuda:0`, `cuda:1` and `cuda:2` gives byte-identical output
every time, and repeating a run at the same worker count reproduces
exactly. What varies is Docling's element grouping inside **dense
reference blocks** under heavy concurrency: the same words, split across
list elements or lines differently.

Nothing is lost, and retrieval tokenises on runs of `[a-z0-9]` rather
than on element or line boundaries, so this does not affect BM25 ranking.
(It does affect the passage sidecar, which was not measured until
[2026-08-07](#2026-08-07-does-the-quotable-passage-survive-a-re-parse).)

**Can it be turned off?** Not from Docling. Its `PdfPipelineOptions` has
no determinism, seed or reproducibility setting of any kind (checked
against 2.117.0's full field list), and `AcceleratorOptions` exposes only
`device`, `num_threads` and `cuda_use_flash_attention2`. The only lever
is below Docling, in torch: `torch.use_deterministic_algorithms(True)`
plus `cudnn.deterministic`, set inside each worker. That is not taken
here, for two reasons -- it costs throughput on exactly the models this
pipeline spends its time in, and it raises rather than degrades when an
op has no deterministic implementation, which would turn a cosmetic
difference into a hard failure. Revisit if bit-reproducible parses ever
become a requirement rather than a nicety.

It does mean `content/parsed/` should not be expected to be
byte-identical across runs at high worker counts -- v1.0.0's
"byte-identical to serial" observation was measured over 8 documents at 4
workers, where it holds, and does not generalise to 501 documents at 12.

## Per-worker startup: where the ~10s goes, and how much of it is shareable

Measured 2026-08-03 on the same host. The question this section answers
is the one the 60-document plateau above raised: workers were spending
about ten seconds each before producing anything, so what *is* that ten
seconds, and can a different multiprocessing start method share any of
it?

### The breakdown

One cold process, timed at each stage, parsing a small PDF twice (docling
2.117.0, OCR off, `cuda:0`, warm HuggingFace cache):

| Stage | Time |
|---|---|
| `import torch` | 1.16s |
| `import docling` (the 4 modules the converter needs) | 2.08s |
| `DocumentConverter(...)` construction | 0.13s |
| First `convert()` -- Docling loads its models here | 5.17s |
| **Total before the first parsed page** | **8.5s** |
| Second `convert()` of the same PDF, models warm | 0.33s |

So of the ~8.5s: **3.2s is importing Python modules and ~5.0s is loading
models.** Only the first is even a candidate for sharing between
processes -- `initialized_pipelines` lives on the converter instance, in
whichever process built it.

Two things that looked like they might be in that 5s, and are not:

- **CUDA context creation is almost none of it.** The same first
  `convert()` on `device="cpu"` takes 6.32s of which 2.24s is the parse
  itself, i.e. ~4.1s of model load; on `cuda:1` it is 5.24s of which
  0.42s is the parse, i.e. ~4.8s. The GPU adds ~0.7s over the CPU-side
  work of reading weights and building modules.
- **HuggingFace hub lookups are not it either.** `HF_HUB_OFFLINE=1`
  changed the first convert by 0.24s.

### Does `torch.cuda.device_count()` initialise CUDA in the parent?

**No -- and the code comment that said it did was wrong.** That claim was
the stated reason `sync` used `spawn`. Checked directly against torch
2.7.1: after `torch.cuda.device_count()` returns 4,
`torch.cuda.is_initialized()` is still `False`, and a child forked from
that parent allocates on `cuda:0` without complaint. torch routes device
counting through NVML precisely to keep that safe. Only *using* a device
in the parent breaks the child, and then it breaks loudly:

```
RuntimeError: Cannot re-initialize CUDA in forked subprocess.
```

`gpu_count()` now asks `nvidia-smi --list-gpus` instead, falling back to
torch only when the driver's own tool isn't on PATH. That is not because
the torch path was unsafe on this host -- it wasn't -- but because it
made safety depend on an implementation detail of one torch version, and
because it imported 1.2s and ~200MB of torch into a parent with no other
use for it. `CUDA_VISIBLE_DEVICES` has to be applied by hand on that
path: nvidia-smi ignores it, and torch does not.

### fork is still ruled out, for a different reason

Not CUDA -- sqlite. By the time `sync` builds its pool it holds two live
sqlite connections: the run lock (`BEGIN IMMEDIATE`, deliberately never
committed) and the ledger. SQLite's own documentation says not to carry
an open connection across `fork()`, and a forked worker finalising an
inherited connection on its way out would be rolling back a transaction
belonging to a process it is not.

Measurement removed the temptation anyway. Wall clock for N processes to
each build a converter and parse one PDF, charging any parent-side
prewarm to the total:

| Workers | spawn | fork | fork, parent pre-imports | forkserver | forkserver + preload |
|---|---|---|---|---|---|
| 4 | 11.26s | 9.68s | 9.70s | 10.39s | **9.55s** |
| 12 | 13.96s | 13.25s | 13.00s | 13.41s | **12.61s** |

forkserver with a preload list is the fastest at both sizes *and* is the
only one that inherits nothing from the parent -- its server is a fresh
interpreter, launched with `spawnv_passfds`, so workers get the preloaded
modules and no sqlite connections, no CUDA context, no file descriptors.

### The result that decided the design: a shared import is a wash

The obvious reading of the breakdown is "3.2s x N workers, shared once by
forkserver". That reading is wrong, and the real `sync` says so:

| 8 documents, 4 workers | median of 3 |
|---|---|
| spawn | 22.9s |
| forkserver, preload set at pool construction | 22.4s |

Workers import **concurrently**. On a host with CPUs to spare their
imports were already overlapped, so what forkserver takes out of N
children it puts back into the one parent that runs the preload -- and
the preload blocks pool construction. Net: nothing.

What *is* serial is the preload itself. Started before the parent reads
the bibliography rather than when the pool is built, it runs during the
~2.5s that read takes:

| | 4 live workers ready at |
|---|---|
| forkserver started when the pool is built | 6.90s |
| forkserver started before the bib read | **4.40s** |

`multiprocessing.forkserver.ensure_running()` returns in ~0.02s -- it
launches the server and does not wait for its imports -- so this costs
the caller nothing but the ordering.

### End to end, on the real `sync`

Medians of three runs each, fresh `content/` every time so every document
needs a parse. Rank-stratified subsets of the bib corpus, `docling`, OCR
off, on the four-A40 host. `workers = 1` takes the serial path, which has
no pool and therefore no start method.

| Documents | Workers | spawn | forkserver | Saving |
|---|---|---|---|---|
| 8 | 1 (serial) | 46.2s | -- | -- |
| 8 | 4 | 23.1s | **21.8s** | 1.3s (5.6%) |
| 8 | 8 | 22.9s | **20.7s** | 2.2s (9.6%) |
| 60 | 1 (serial) | 383.2s | -- | -- |
| 60 | 4 | 103.6s | **101.9s** | 1.7s (1.6%) |
| 60 | 12 | 80.8s | **78.8s** | 2.0s (2.5%) |

Run-to-run spread was 0.3-1.0s, so the effect clears the noise at every
point, and it is the *same* effect at every point: a roughly constant
1.3-2.2s off pool startup. What changes with corpus size is only how much
of the total that is -- 9.6% of an 8-document run, 2.5% of a 60-document
one, and it would be well under 1% of the full 501-PDF corpus.

**So this does not make a bulk parse meaningfully faster, and it was
never going to.** The startup breakdown said so before any of these runs:
3.2s per worker, shared once, against a parse measured in minutes. What
it does help is the case the earlier measurements kept running into --
a handful of documents, where startup *is* the run.

Correctness was checked rather than assumed: over 8 documents at 4
workers, `content/parsed/` is byte-identical between the two start
methods and the ledger rows match. Ctrl+C behaviour is unchanged --
exit 130, no orphaned processes, and the same
`resource_tracker: ... leaked semaphore` warning that `spawn` already
produced (a consequence of `os._exit` skipping interpreter shutdown, not
of the start method).


## 2026-08-04: the full-corpus sweep

Measured with the real `python -m chitragupta.corpus sync` over **all 501 PDFs** rather
than a sample, on the same machine (4x A40, 48 CPUs available of 96 host
logical CPUs), repository at `92c1420` (v2.1.0). Every run started from
an empty `CONTENT_DIR` and reported 501 parsed, 0 failed. Raw records:
`results/2026-08-04-full-corpus/sweep.jsonl` -- **wall clock only.** The
CPU-busy and GPU-utilisation figures quoted below came from separate
instrumented runs on the same machine and are *not* in that file; the
resource sampler was added to `sweep_sync.py` afterwards, so
`results/2026-08-04b-repeats/sweep.jsonl` is the first record set
carrying them. Treat the timings here as reproducible from the committed
data and the utilisation figures as reported, not evidenced.

Reproduce with `bench/sweep_sync.py`, which was written for exactly this
and did not exist when the earlier sections were measured.

### It corrected the baseline, which corrected everything downstream

| | |
|---|---|
| Serial, OCR off -- **measured** | **3330.4s (55m 30s)** |
| Serial, OCR off -- per-page extrapolation (what the docs quoted) | ~39m, **41% low** |
| Serial, OCR off -- per-doc fit | ~50m 32s, 9% low |

One wrong denominator propagated into every efficiency figure in this
repository. `bench/estimate.py` now leads with the per-doc model and says
plainly that both understate.

### Worker scaling

| Workers | Wall clock | Speedup | Efficiency | |
|---|---|---|---|---|
| 1 | 3330.4s | 1.00x | -- | |
| 4 | 799.2s | 4.17x | 104% | |
| 8 | 428.6s | 7.77x | 97% | |
| 12 | 310.2s | 10.74x | 89% | the most `worker_ceiling()` allows |
| 16 | 268.1s | 12.42x | 78% | |
| 24 | 237.6s | 14.02x | 58% | |
| **32** | **220.7s** | **15.09x** | 47% | single run; see 2026-08-04b |
| 48 | 226.3s | 14.72x | 31% | single run; see 2026-08-04b |

**The clamp is costing 1.41x.** `worker_ceiling()` caps at
`allowed_cpus // 4 = 12`; the optimum is near 32. Rows above 12 required
relaxing that constant and are not reachable with a stock checkout.

`[parser].workers = 16` resolves to 12 and takes 315.9s -- the clamp
working as documented.

### The `_CPUS_PER_DOCLING_WORKER = 4` model is wrong

CPU busy during these runs, against the 48 available:

| Run | CPUs busy | of the 48 allowed |
|---|---|---|
| 16 workers | 18.7 | 39% |
| 32 workers | 34.0 | 71% |
| 24 workers, OCR on | 44.6 | **93%** |

At 32 workers the CPU is still only 71% busy. The constant came from a
single "~300% CPU" observation of one process; the optimum implies a
divisor near **1.5**.

Confirmed independently: docling's own `num_threads` barely matters.

| threads (at 12 workers) | 1 | 2 | 4 (default) | 8 |
|---|---|---|---|---|
| wall clock | 305.3s | 304.3s | 310.2s | 305.6s |

**1.9% spread -- noise.** The hypothesis that `12 workers x 4 threads`
oversubscribes 48 CPUs is disproved, and it explains why more workers
help: the threads a worker is charged for are not doing much.

### GPUs

| Workers | 1 GPU | 2 GPUs | 4 GPUs | 1->2 | 2->4 |
|---|---|---|---|---|---|
| 12 | 518.4s | 339.7s | 310.2s | 1.53x | 1.10x |
| 24 | 535.8s | 298.6s | 237.6s | **1.79x** | 1.26x |

The second card is worth far more than the third and fourth, and matters
more at higher worker counts. At 24 workers, one GPU is *slower* than at
12 -- piling workers onto a single card is counterproductive.

These agree with the 2026-08-02 phase 2 figures (528.0s / 326.2s) to
within 2-5% on a rebuilt venv, which is the cross-check that the parallel
measurements were sound and only the *baseline* was wrong.

### OCR

| Workers | OCR off | OCR on | Cost |
|---|---|---|---|
| 1 | 3330.4s | 6941.4s | 2.08x |
| 12 | 310.2s | 1213.9s | 3.91x |
| 24 | 237.6s | 1139.0s | **4.79x** |

Speedup from 1 to 24 workers: **14.02x with OCR off, 6.09x with it on.**
OCR roughly halves how well the pipeline parallelises.

### Open, not glossed

- **The OCR optimum was not found** -- swept only to 24 workers, where it
  was still improving.
- **One machine, one corpus.** Any specific replacement divisor may not
  generalise, particularly to a CPU-only machine where the GPU is doing
  none of the work.

Two questions this section used to list were answered on 2026-08-04b,
below.

## 2026-08-04b: repeats, and where the time goes

The single-run sweep above left two questions. Three runs per point, with
`sweep_sync.py` timing each run's phases, settled both. Raw records:
`results/2026-08-04b-repeats/sweep.jsonl`.

| Workers | Runs (s) | Median | Spread |
|---|---|---|---|
| 24 | 234.6, 235.0, 235.8 | 235.0s | 1.2s |
| 32 | 222.8, 223.4, 309.6 | 223.4s | **86.8s** |
| 48 | 220.4, 221.4, 227.7 | 221.4s | 7.3s |

### The 32 -> 48 "reversal" was noise

Medians put 32 and 48 **0.9% apart** — while the spread *within* the
32-worker configuration alone is 86.8s. The single-run pass had 32 at
220.7s and 48 at 226.3s and read that as a knee; with repeats the
ordering flips.

**The curve plateaus past ~32; it does not turn back up.** Single runs
cannot resolve anything in that region, which is the argument for
`--repeat`.

### What flattens the curve: startup, plus the CPU filling up

Timing each run's phases separates the three candidates:

| Workers | Startup (to 1st document) | Tail (after last) | CPU busy |
|---|---|---|---|
| 24 | 18.6s — **7.9%** | 4.9s — 2.1% | 56% |
| 32 | 21.8s — **8.9%** | 5.9s — 2.6% | 70% |
| 48 | 28.5s — **12.7%** | 7.9s — 3.6% | 78% |

- **Startup is a growing tax, not a fixed one.** Every worker pays its
  own ~8.5s model load, so the cost of standing the pool up rises with
  the pool: 7.9% of the run at 24 workers, 12.7% at 48.
- **Startup is measured as time to the first completion**, so it
  includes the fastest document's parse and overstates pure startup. Its
  growth across worker counts does not: a single parse does not slow down
  because the pool got bigger.
- **The CPU is heading for saturation** — 56% to 78% host-wide across the same
  range. Earlier the 71% figure at 32 workers was read as "the CPU is not
  the limit"; against 56% at 24 and 78% at 48 it is clearly *becoming*
  one.
- **The long-document tail is not the story**: 5-8s throughout, under 4%.

Neither cost alone explains the plateau. Together they account for it,
and both worsen with every worker added — which is why past ~32 there is
nothing left to win by adding more.

## 2026-08-07: does the *quotable passage* survive a re-parse?

Measured with `bench/repro_check.py` on the same host as the sections
above, but with **48 CPUs pinned via `taskset -c 0-23,48-71`** to match
the `Cpus_allowed_list` those sections ran under -- the container now
permits 96, which would move `worker_ceiling()` from 12 to 24 and change
`docling_threads()` underneath the comparison. Workers held at 12
throughout; GPU count is the only varied axis, 1 against 4, the same pair
that produced ["Output is not bit-reproducible under
concurrency"](#output-is-not-bit-reproducible-under-concurrency) above.
Raw records: `results/2026-08-07-passage-repro/*.json`.

### The question that section left open

That finding compared `content/parsed/<citekey>.txt` and concluded the
differences were cosmetic, on the grounds that retrieval tokenises on
whitespace. True for BM25 -- but `chitragupta/core/draft/passages.py` writes **one passage
record per `dl_doc.texts` item**, and `PASSAGE_LABELS` contains
`list_item`, the element type that finding names. So the same variance
could be changing the exact span this pipeline would quote to a reviewer,
which is not cosmetic on a citation-grounding tool. Nobody had looked.

### What was run

Page-count outliers (Tukey, `Q3 + 1.5*IQR` = 49 pages) were excluded from
the n=50 and n=100 samples, then measured *separately* as their own arm:
they are the documents with the largest reference lists, so excluding
them without checking would have let the exclusion decide the result.

Each pair is compared at three levels -- file bytes, passage *spans*
(text, label, page) and passage *texts* alone -- because they do not
agree, and only the last one is a changed quotation.

| Arm | Docs | Pages | across `.txt` | across spans | across **texts** |
|---|---|---|---|---|---|
| n=50 trimmed | 50 | 848 | 0 | 0 | 0 |
| n=100 trimmed | 100 | 1683 | 1 | 1 | 1 |
| n=100 trimmed (independent repeat) | 100 | 1683 | 2 | 2 | 2 |
| outliers only | 36 | 5590 | 1 | 1 | **0** |

**Across-config, over 286 document comparisons: 4 differ in bytes
(1.4%), 4 in passage spans (1.4%), and 3 in passage *text* (1.0%).**
Consistent with the 6-of-501 (1.2%) above, so this replicates the
phenomenon rather than contradicting it. Both populations show it:
trimming was safe here, but only because the outlier arm was run.

The gap between spans and texts is the whole reason for measuring both.
Every difference in the outliers arm is a label or bounding-box change on
byte-identical text -- real instability in Docling's classification, but
**not** a changed quotation. Reporting the spans number as though it were
the text number would have overstated the finding by a third.

An earlier session on 2026-08-07, before the texts level existed, saw
6/286 bytes and 5/286 spans -- roughly twice this session's byte rate.
Two independent sessions differing about twofold at a ~1-2% base rate is
what a low-rate stochastic effect looks like, and is the same caveat as
["Power, stated plainly"](#power-stated-plainly) below. Only this
session's records are committed, because the earlier ones predate the
spans/texts split and cannot answer the question the table now asks.

### Correction: same-configuration runs do **not** reproduce exactly

The section above states that "repeating a run at the same worker count
reproduces exactly". That is false, and this is the measurement that
falsifies it: **5 of 572 same-configuration document-comparisons differ
in bytes (0.9%), 4 in passage spans (0.7%), and 2 in passage text
(0.3%)**. Every instance was at 4 GPUs; the single-GPU arm was clean in
all four samples, over 286 comparisons. A same-configuration run
therefore changes a quotable passage about once in every 300 documents --
rarer than the across-config case, and not zero.

So the axis is contention, not the *change* in contention -- a
multi-GPU run disagrees with itself. Across-config is still ~4x more
likely on text (1.0% vs 0.3%), so widening the concurrency delta does
raise the rate; it does not create the effect.

### Three mechanisms, and only one of them matters

Inspecting the kept bytes (`--keep`) separates cases that a byte-diff
would have reported identically. The excerpts below were captured from a
kept parse in the earlier session; **the committed records reproduce all
four documents independently, in the same three classes** -- which is
checkable without the bytes, since each record names the differing
citekeys at each of the three levels:

| Document | Mechanism | In the records |
|---|---|---|
| `frasheri_addressing_2023` | reference entry splits | in `texts_differ` |
| `noauthor_compilation_nodate` | two entries merge | in `texts_differ` |
| `delhibabu_synthesis_2023` | label flip, text identical | in `spans_differ`, **not** `texts_differ` |
| `zhang_digital-triplet_2024` | table regroups | in `txt_differ` only |

A fifth, `noauthor_mqtt_2018`, appeared in this session's outliers arm as
another label-only flip -- the same class, a document the earlier session
did not surface, which is what a ~1% rate over a small sample looks like.

**1. A reference entry splits or merges -- the quotation changes.** In
`frasheri_addressing_2023`, between two runs of an *identical*
configuration, one 279-character record became two:

```
- 'M. Grieves, J. Vickers, Digital twin: ... Transdisciplinary Perspectives on Co'   (279c)
+ 'M. Grieves, J. Vickers, Digital twin: ... Transdisciplinary Perspectives on Co'   (223c)
+ 'International Publishing Switzerland, 2017, pp. 85-113.'                           (55c)
```

Quoting the second version returns a reference truncated before its
publisher and page range. In `noauthor_compilation_nodate` the reverse
happened -- two records merged into one, splicing reference numbers 57
and 60 into a single passage. **This is the failure mode that matters:**
the text of a quotable passage genuinely differs between runs.

**2. A label flips inside `PASSAGE_LABELS` -- harmless, but only by
luck.** `delhibabu_synthesis_2023` kept all 540 records and identical
text; one line was classified `list_item` in the 1-GPU run and `text` in
the 4-GPU run. Both are in `PASSAGE_LABELS`, so the passage survives. A
flip *out* of that set -- to `footnote`, `caption`, `page_header` --
would delete a quotable passage outright. What makes this instance benign
is the membership of the set, not the flip.

**3. A table regroups -- the `.txt` moves, the sidecar does not.**
`zhang_digital-triplet_2024` differed in its markdown table's cell
wrapping across runs while its 184 passage records stayed byte-identical
in both text and label, because tables are not in `PASSAGE_LABELS`. This
is the one case where the older "cosmetic" reading is exactly right.

### What this means for the contract

`content/parsed/<citekey>.passages.json` is **not** reproducible under
docling, and not merely across configurations -- a multi-GPU run
disagrees with itself on the *text* of a passage at roughly 0.3% of
documents, and with a differently-configured run at roughly 1.0% (1.4%
if a label change counts). Neither `--reparse` nor a fresh clone is
guaranteed to reproduce a previously quoted span.

Unchanged by this: `pdftotext` output is byte-identical across runs, and
the ledger rows are stable except `last_synced`. See
[docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md) for the full artifact
table this feeds.

### Power, stated plainly

286 across-config comparisons at a ~1% rate is enough to establish that
the effect exists and reaches the passage layer. It is **not** enough to
put a tight interval on the rate, and a 0-of-50 arm is fully consistent
with a 2% rate rather than evidence of stability. The three mechanisms
are each observed once or twice; treat them as existence proofs of
distinct failure modes, not as a frequency distribution over them.

**And this section's own discipline was not applied to the repeat count
until 2026-09-08, which is how #695 came to report a five-fold rise that
is not there.** Everything above reasons about the *sample* size -- 50
documents against 300 -- and nothing about the number of
*same-configuration pairs*, which was one in every record until
`--repeat 5`. Eight pairs at a single fixed post-#632 4-GPU
configuration have since returned **0, 1, 3, 4, 4, 4, 5 and 6**
differing documents. Every published rate in this file (0.33%, 0.67%,
1.67%, 2.33%) is one draw from that spread, and #695's comparison is one
draw against another. See ["2026-09-08b
(B2d)"](#2026-09-08b-b2d-the-quiet-host-arm-and-what-it-does-to-every-rate-in-this-file).
The rule this adds: **`--repeat 2` establishes that a difference can
happen, and no count of documents rescues it for a rate.**

## 2026-08-08: what a drift sweep costs

`python3 -m chitragupta.dossier status --all` builds a BM25 index in memory and
throws it away, rather than calling `chitragupta.core.draft.retrieval.search()` -- which
would take a write connection to the ledger and rewrite
`content/retrieval_index.json` on every scan
([docs/DRAFT-ITERATION.md](../docs/DRAFT-ITERATION.md#-why-the-new-papers-are-not-found-with-search)).
That design was argued from the shape of the code and shipped with an
unmeasured claim attached: that a warm cache makes the scan nearly free
and a cold one costs one corpus tokenization *shared across every
dossier*. This is the stopwatch.

Host: the multi-GPU machine (48 allowed CPUs, 251 GB RAM), bare
`python3` 3.12.3, no GPU involved -- `chitragupta.core.draft.dossier` is stdlib-only, so
this needs no venv. Medians of 5 runs.

**These numbers predate a bug in the harness, and are on the right side
of it.** `bench_drift.py` narrows each row to `n` dossiers by overriding
`all_dossiers`, and #224 (2026-08-17) moved the name that override has to
reach when it split `chitragupta/dossier.py` into a package -- after
which every row measured the whole set, and the "dossiers swept" column
would have been fiction. This run is from 2026-08-08, nine days before
that, which its own varying-by-count numbers below confirm: a run through
the broken path prints the same figure three times. #294 fixed the
override and added the `self_check()` that would have caught it. Anything
measured with this script between those two dates should be re-run.

### The real corpus: 646 ledger rows, 47.4 MB of parsed text

`bench/bench_drift.py --real` copies this host's own
`content/ledger.sqlite` and tokenizes the real `content/parsed/*.txt`
behind it. The ledger is copied rather than opened in place because the
warm step calls the real `retrieval.search()`, which goes through
`ledger.connect()` -- a write connection that runs migrations. Timing a
scan against someone's corpus is fine; migrating it is not. Verified
byte-identical after the run.

4 logged queries per dossier:

| Dossiers swept | Cold (no index cache) | Warm (cache from a prior `search()`) |
|---|---|---|
| 1 | 2.032s | 0.218s |
| 10 | 2.036s | 0.257s |
| 50 | 2.227s | 0.436s |

**The claim holds, and this is the line that shows it.** Going from 1
dossier to 50 costs **+0.19s cold** -- about 4ms per additional dossier
against a 2.0s fixed cost. The tokenization is paid once for the sweep,
not once per dossier; had it been per-dossier, 50 dossiers would have
taken somewhere near 100s.

A warm cache is **5.1-9.3x** faster than a cold one, so "nearly free"
was fair for the warm case and optimistic for the cold one: 2.1s is not
free, it is just cheap enough to run after every sync.

Dossiers that logged no retrieval calls never build an index at all:
**0.040s for 50 dossiers**, which is the pure file-reading floor.

### Run-to-run spread, and why the marginal cost is still safe to quote

Three independent runs of the same configuration:

| | run 1 | run 2 | run 3 (the one above) | spread |
|---|---|---|---|---|
| cold, 1 dossier | 2.130s | 2.126s | 2.032s | 4.8% |
| cold, 50 dossiers | 2.364s | 2.368s | 2.227s | 6.4% |
| warm, 1 dossier | 0.218s | 0.221s | 0.218s | 1.4% |
| **paired delta, 1 -> 50 cold** | **+0.234s** | **+0.242s** | **+0.194s** | |

An earlier edition of this section quoted "about 0.5%" from the first two
runs and called the marginal cost "comfortably outside the noise". The
third run makes the first half of that wrong: cold time varies by
**~5-6%** between runs, which is ~0.1-0.14s -- the same order as the
0.19-0.24s delta being measured. Warm time is far steadier (1.4%),
because it is not dominated by re-reading and re-tokenizing 47 MB.

The conclusion survives, but only because of *how* the delta is measured.
The 1-vs-50 comparison is **paired**: both numbers come from the same
process, the same page-cache state and the same machine conditions,
seconds apart. All three runs independently produce a positive delta in a
narrow band (0.194-0.242s), which is the evidence -- not a subtraction
across separately-scheduled runs, which the 5% drift would swallow.

Quote the marginal cost from a single run's paired pair. Do not compute
it by differencing numbers from two different runs of this table.

### Synthetic corpora, as a scaling cross-check

`bench_drift.py` without `--real` generates a corpus of the same shape
(501 documents, median 16 pages at ~500 words, one 675-page book, Zipfian
vocabulary). Kept because it is the only way to vary corpus size, and
worth reading as a check on the generator: at a comparable document
count it lands within ~30% of the real corpus, which is close enough to
trust its *scaling* and not close enough to quote its absolute seconds.

| Corpus | Documents | Parsed text | Cold, 1 dossier | Cold, 50 |
|---|---|---|---|---|
| real | 646 | 47.4 MB | 2.032s | 2.227s |
| synthetic | 501 | 38.1 MB | 1.521s | 1.685s |
| synthetic | 2000 | 148.6 MB | 5.857s | 6.471s |

4.0x the documents costs 3.9x the cold time (1.521s -> 5.857s), so the
tokenization is linear in corpus size, as expected -- it reads every
parsed file once. The per-dossier marginal cost stays flat at every
size: +0.61s for 49 more dossiers at 2000 documents, ~12ms each.

### What this does not measure

- **A cold page cache.** Every run here re-read 38-149 MB that the OS
  had cached; the first sweep after a reboot pays disk for it too.
- **Another corpus's vocabulary.** One real corpus, on one topic. A
  corpus with a much larger vocabulary changes the index size, though not
  the shape of the result.
- **`--json`.** Serialization is a rounding error against tokenization
  and was not separated out.
- **Concurrency.** The scan is single-threaded and was measured on an
  otherwise-idle machine.

Reproduce:

```bash
python3 bench/bench_drift.py --dossiers 1 10 50 --repeats 5 \
    --out bench/results/<date>-drift/drift-501.json
```

## 2026-08-10: `overlap` and `scan` -- what the fingerprint index (#110) and the whole-draft scan (#111) actually buy

Both features shipped on an architectural argument (content-addressed
caching, a corpus-wide index) rather than a stopwatch. This measures both
against a real draft and this project's own real corpus, rather than the
tiny synthetic fixtures the unit test suite uses.

Host: the multi-GPU machine (48 allowed CPUs, 251 GB RAM), bare `python3`
3.13.5, no GPU involved -- `chitragupta.core.overlap_index` and `scripts/verbatim_check.py`
are stdlib-only. Corpus: this project's own `content/ledger.sqlite`, 497
parsed items. Draft: `bench/fixtures/cloud-computing-for-digital-twins.md`,
a genuine ~3,000-word chapter written for this measurement, citing 16 real
corpus papers.

### #110: the per-document fingerprint cache

`scripts/verbatim_check.py overlap` used to re-invoke `pdftotext -layout`
on the cited PDF and rebuild its n-gram dictionary from scratch on every
call. Measured against the 16 citekeys the draft actually cites, before
(commit 18f9f4b2, the parent of #110's merge) and after:

| | 16x `overlap` |
|---|---|
| before #110 (pdftotext subprocess, every call) | 2.379s |
| after #110, cold (.fpr cache built this run) | 0.477s (**5.0x**) |
| after #110, warm (.fpr cache from a prior run) | 0.081-0.087s (**27-29x**) |

The "before" figure is a one-time historical comparison, not something
`bench/bench_overlap.py` reproduces going forward -- the pre-#110
implementation no longer exists on `main`. Reproduce it by checking out
18f9f4b2 and timing `cmd_overlap` from `scripts/verbatim_check.py` there.

### #111: N invocations of `overlap` versus one `scan`

Before #111, the only way to approximate a whole-draft check was running
`overlap` once per citekey the draft cites -- and even that only ever
compares a paragraph against the one source it names. `scan` slides the
whole draft across the whole corpus index in one call, no citekey
argument.

`bench/bench_overlap.py --draft bench/fixtures/cloud-computing-for-digital-twins.md`,
against the real corpus, `CONTENT_DIR` pointed at this host's own
`content/`:

| | time |
|---|---|
| 16x `overlap` (warm .fpr caches, i.e. #110 already paid for) | 0.087s |
| 1x `scan`, cold corpus index (first `build_corpus_index()` ever, this host) | 27.2-27.5s |
| 1x `scan`, warm corpus index (unchanged corpus, second call) | 0.214-0.216s |

Read as a wall-clock number alone, this looks like a regression: 0.087s
for the thing #110 already made fast, versus 27s the first time anyone
runs `scan` on an unchanged 497-document corpus. That first cost is the
one-time price of merging every fingerprintable document's postings --
per-document fingerprinting is itself cached (`fingerprint_document`), so
a *second* corpus-wide build, even after every existing `overlap` call
has already populated the per-document `.fpr` cache, still pays the
merge-and-sort over ~millions of postings once. After that one-time
build, `scan` is 0.21s regardless of how many citekeys the draft cites --
the real comparison the "N invocations" framing invites is N *scan*-scale
checks against N separate `overlap` calls, and `scan` checks every
source in the corpus, not just N of them, in less time than 3 warm
`overlap` calls take.

**The number that matters is not the wall clock.** It's what each mode
can structurally see. `bench/fixtures/cloud-computing-for-digital-twins-planted-reuse.md`
is the same chapter with one added paragraph, verbatim from a real,
uncited corpus paper (`aguzzi_cloud_2020`, never mentioned anywhere else
in the draft):

```
16x overlap (one per cited source): surfaces the planted reuse? False
1x scan: surfaces the planted reuse? True
  [18 words, pdf p.1] aguzzi_cloud_2020 (tier=exact) [UNCITED SOURCE]
  [10 words, pdf p.2] aguzzi_cloud_2020 (tier=exact) [UNCITED SOURCE]
```

This is not a near-miss `overlap` could catch with a longer run or a
lower `--n` -- it is structural. `cmd_overlap(draft, citekey)` only ever
loads *that* `citekey`'s own fingerprint (`grams_for_citekey`); a source
never named in the 16 citekeys a reviewer would think to check is never
loaded at all, no matter how many times `overlap` is run. `scan` finds it
in the same 0.21s warm call as everything else, because it checks every
parsed source in the corpus against every word of the draft, not just the
sources the draft happens to cite.

### What this does not measure

- **A corpus larger than 497 documents.** The one-time `scan` build cost
  is expected to grow roughly linearly with corpus size (more documents
  to fingerprint and merge), matching `bench_drift.py`'s finding for the
  retrieval index's own cold cost -- not verified here.
- **`--gap`'s cost.** The gap-tolerant run merge is a constant-factor
  addition per diagonal group; not separated out from the rest of `scan`'s
  per-call cost.
- **Concurrency.** Both modes are single-threaded, measured on an
  otherwise-idle machine.
- **A cold page cache.** `content/ledger.sqlite` and 497 parsed text files
  were already OS-cached from prior runs on this host.

Reproduce:

```bash
CONTENT_DIR=/path/to/your/content python3 bench/bench_overlap.py \
    --draft bench/fixtures/cloud-computing-for-digital-twins.md \
    --out bench/results/<date>-overlap/overlap.json
```

## 2026-08-13: what an `overlap_gate` would block, and how much of it would be wrong (#130)

[#130](https://github.com/prasadtalasila/chitragupta/issues/130) asks
whether a long verbatim run should block a draft the way `python -m
chitragupta.draft gate` blocks an unresolvable citekey, and forbids guessing the
threshold: it is to be "tuned against real reports". This is the report.

Host: as above. Corpus: the same 497 parsed documents, `docling` backend,
no allowlist configured. Drafts: the 15 chapters of
`digital-twins-for-software-engineers` (178,077 words), restored from a
`content/` backup -- organic, LLM-written textbook prose grounded in this
corpus, with no planted reuse, which is what makes a false-positive rate
measurable at all. `bench/fixtures/` cannot serve: its reuse is planted,
so it is a true positive by construction.

### References masking decides the answer, and it was broken

`_mask_for_scan` blanks the draft's own bibliography before scanning,
because two documents citing the same paper share its title and venue
verbatim. `references.section_start` matched only single-level heading
numbers (`(?:\d+[.)]\s*)?`), so a book numbering its headings per chapter
-- `## 1.14 References` -- was never masked. All 15 chapters were
affected; the three non-book drafts, which write a bare `## References`,
were not.

| Arm | Findings | >= 15 words | Gateable |
|---|---|---|---|
| References masked (fixed) | 159 | 16 | 14 |
| References unmasked (as shipped) | 5,356 | 1,013 | 1,011 |
| References masked + allowlist | 146 | 3 | **1** |

**72x on the gateable population** (1,011 against 14; 63x on the long
bucket, 1,013 against 16), from one unanchored regex. Unmasked, chapter 1
alone produced 577 findings of which 97.7% sat in the reference list and
**100% of its long bucket** did. Every number below is from the masked
arm; the pattern is fixed in `chitragupta/core/draft/references.py`.

`section_start` is also what `references apply` splices on and what
`render_output` strips, and both act destructively on the index it
returns -- so the same miss applies to them. That is read off the shared
call, not measured here; neither path was exercised.

The third arm is #130's own qualifier: its gate is *allowlist-filtered*.
Five entries -- the ISO 23247 and VanDerHorn definitions and two lines of
Kritzinger's taxonomy, committed as `candidate_allowlist.toml` -- take
the gateable population from 14 to **1**, and that one is an attributed
quotation. The mechanism meant to make a gate tolerable empties it.

### No threshold blocks anything real

Sweeping the predicate `tier in {exact, skip-gram} and span_words >= T
and not (quoted and cites_source)` over the 14 gateable findings.

Terms, used throughout this section and in the record it is read from:

- **T** -- the candidate `GATE_THRESHOLD`, a run length in words. A
  finding blocks when its `span_words` reaches T.
- **tp** (*true positive*) -- a blocked finding that is genuine
  uncredited reuse, which a reviewer would require be fixed. Blocking it
  is the gate working.
- **fp** (*false positive*) -- a blocked finding no reviewer would act
  on: a canonical definition, a standard's own wording, an attributed
  quotation. Blocking it is the gate costing someone an edit for nothing.
- **precision** -- tp / (tp + fp) among what blocks at T. How much of
  what the gate stops is worth stopping.
- **missed_tp** -- true positives that stop blocking as T rises, i.e.
  *false negatives* (fn) introduced by the threshold. Precision alone
  always flatters a high threshold; this is the cost against it.
- **gateable** -- findings the predicate could ever act on, after the
  `quoted and cites_source` exemption and the tier restriction.

| T | blocked | tp | fp | precision | drafts blocked |
|---|---|---|---|---|---|
| 15 | 14 | 0 | 14 | 0.00 | 3 |
| 20 | 8 | 0 | 8 | 0.00 | 2 |
| 25 | 3 | 0 | 3 | 0.00 | 1 |
| 29 | 2 | 0 | 2 | 0.00 | 1 |
| 30 | 0 | 0 | 0 | -- | 0 |

**Zero true positives at every threshold.** Across 178,077 words of real
prose against the 497-document corpus it was written from, the exact
tier finds no uncredited verbatim reuse -- only canonical definitions and
attributed quotations. There is no `GATE_THRESHOLD` that blocks
something worth blocking; the choice is between blocking false positives
and blocking nothing. With the allowlist applied it is starker: one
gateable finding survives in the whole book, and it is a quotation in
quote marks with its source cited.

The 16 findings reduce to seven distinct passages, dominated by two:
ISO 23247's definition of a digital twin, and VanDerHorn & Mahadevan's
consolidated definition. Both are quoted *and attributed* by several
corpus papers, verified in the parsed text -- `paredis_family_2023` puts
the ISO sentence in quote marks and names the standard;
`thelen_comprehensive_2022` p.3 writes "VanDerHorn and Mahadevan (2021)
proposed ...". The draft does the same thing and cites one source for it.

That last point is the structural finding, and `cites_source` cannot fix
it: **a definition reproduced by N corpus papers can only be cited to
one, so the other N-1 report as `UNCITED SOURCE`.** Two findings show the
sharper form -- a Kritzinger taxonomy blockquote, correctly quoted and
correctly cited to `kritzinger_digital_2018`, matched against
`barbie_toward_2024`, which reproduces the same taxonomy. It is
`quoted=true, cites_source=false`, so `_bucket` keeps it in `long` and
#130's own exemption does **not** reach it. A correctly quoted,
correctly credited passage would block.

### Span length does not separate the two populations

The zeros above understate the problem, because they could be read as
"tune T higher". The gateable false positives, in words:

```
29, 29, 28, 24, 23, 20, 20, 20, 19, 17, 16, 15, 15, 15
```

The one true positive available anywhere in this repository -- the
planted `aguzzi_cloud_2020` lift below -- is **18 words**, inside that
range rather than beyond it. So `T <= 18` catches the genuine lift and
admits nine false positives longer than it, and `T >= 30` clears every
false positive and misses the genuine lift entirely. **No threshold
admits the true positive and excludes the false ones.**

That is the finding that bears directly on #130, whose premise is that a
generous span threshold makes the gate tolerable: on this evidence the
variable it asks to be tuned does not discriminate, so no amount of
tuning produces a usable gate.

One feature does partly discriminate, and it is not span. The two large
false-positive clusters are each matched by **4 distinct citekeys** --
many corpus papers carry the same sentence because it is a definition --
where the planted true positive matches exactly **1**. It explains 8 of
the 14, and no more: the remaining four passages match a single citekey
and look like the true positive on every feature recorded here.

### The detector is not blind

A precision of 0.00 could equally mean the scan sees nothing, so the same
build was run against the planted-reuse fixture and its control:

```
planted : 3 findings, 1 at >=15w -- 18w aguzzi_cloud_2020, UNCITED SOURCE
control : 1 finding,  0 at >=15w
```

The known true positive is found and the control stays clean, so the
zeros above are a measurement rather than an absence of one.
`bench_overlap_gate.py` also runs a `self_check()` on every invocation
and refuses to print a table when the index is empty or findings are
unlabelled, for the same reason.

### What this does not measure

- **Paraphrase.** The exact tier cannot see it, and
  [PLAGIARISM-DESIGN.md](../docs/PLAGIARISM-DESIGN.md) names literal paraphrase an
  LLM's default failure mode. "Zero true positives" means zero *verbatim*
  reuse, not no borrowed wording. This is the single largest caveat: the
  tier that would gate is the tier blind to the likeliest offence.
- **Thresholds below 15 words.** Labelling covered the report bucket and
  above, so the sweep cannot say whether a gate should fire lower.
- **Reuse from outside the corpus.** Every finding is against one of 497
  parsed documents; a lift from an unparsed source is invisible.
- **Whether a blocked draft is fixable.** The `long` runs counted here
  are exactly the class `overlap-reviser` refuses to rewrite unattended,
  referring the paraphrase-or-quote choice to a person.
- **Other genres.** One book, one topic, one author's voice.
- **Cross-page runs.** #131 merges runs across a source page break.
  *Zero* of all 159 findings has `end_page > page` -- weak evidence that
  the merge rarely fires on this corpus, and no evidence at all about
  that population's false-positive rate, which remains unmeasured.

One correction to [the 2026-08-10 section](#2026-08-10-overlap-and-scan----what-the-fingerprint-index-110-and-the-whole-draft-scan-111-actually-buy):
`_TOKENIZER_VERSION` went 1 -> 2 with #131, invalidating every `.fpr`, so
a cold build now re-fingerprints rather than re-merges. Measured here at
**26.8s** for 497 documents -- unchanged against the 27.2-27.5s recorded
there. The rebuild is not the dominant cost it was expected to be.

Reproduce:

```bash
python3 bench/bench_overlap_gate.py --tag <date>-overlap-gate \
    --drafts content/drafts/books/<book-slug>
```

The labels are an input, hand-authored and committed as
`results/<date>-overlap-gate/labels.json`; the script reports any
gateable finding it cannot find a label for. The detector check above is
a one-off, not a bench tool: copy the two `bench/fixtures/`
cloud-computing drafts under `content/drafts/` and scan each.

## 2026-08-13b: does a gram's corpus document frequency separate boilerplate from reuse?

Run: `bench/bench_overlap_df.py`, record in
`results/2026-08-13-overlap-df/overlap_df.json`. Same corpus as the
section above -- 497 documents, 6,534,874 distinct 8-grams, corpus key
`25e79db2...`, tokenizer version 2, docling backend.

[The section above](#2026-08-13-what-an-overlap_gate-would-block-and-how-much-of-it-would-be-wrong-130)
ends on an unfinished observation. Having shown that span length does not
separate the two populations, it notes that one feature partly does --
"the two large false-positive clusters are each matched by **4 distinct
citekeys** ... where the planted true positive matches exactly **1**" --
and then bounds it: "It explains 8 of the 14, and no more."

That count is at *finding* granularity: how many citekeys produced a
finding for this passage. The same idea measured one level down -- for
every 8-gram in the run, how many distinct corpus documents contain it,
read straight off `overlap_index.postings_for_gram` -- explains **12 of
the 14**. Nothing new is stored to get there. Document frequency is a
projection of the index #110 already built.

### The statistic, and two artefacts that force the choice

The number reported per finding is the **median** DF over the run's
8-grams. Not the minimum, for a reason that is measurable in the table
below: a gap-merged run contains draft grams present in no source at all,
and a run reconstructed across a source page break (#131) has one window
straddling the join that matches nothing. Both put a 0 or a 1 into a
profile whose every other gram sits at 4. `f0f4fd3982b7` is the visible
case -- min 0, median 1, max 1 -- and a minimum-based rule would read that
artefact as evidence.

A second trap is worth recording because it fails silently. The grams
must be read off the finding's `fragment`, never its `draft_text`:
`fragment` is the normalised, space-joined word stream the index is keyed
on, and `draft_text` is the draft as written, newlines and hyphenation
intact. Hashing `draft_text` returns an all-zero profile that reads
exactly like "this run appears in no corpus paper" -- for a run that
demonstrably matched one. `bench_overlap_df.py::self_check` asserts
against that shape on every invocation.

### What DF suppresses, and what it costs

`median_df >= D`, over the 14 gateable findings, with the planted
`aguzzi_cloud_2020` lift as the recall arm:

```
  D  suppressed   fp  unlab  remaining  tp_lost  of_tp
  1          14   14      0          0        1      1
  2          12   12      0          2        0      1
  3          11   11      0          3        0      1
  4           8    8      0          6        0      1
  5           0    0      0         14        0      1
```

`D = 1` is degenerate -- every matched gram is in at least one document
by construction -- and is swept to show that end rather than to start
after it. `D = 4` reproduces the earlier section's 8 exactly, which is
the arithmetic check that the two measurements are the same feature at
two granularities.

**The recall arm is one finding.** "0 of 1 true positive lost" is the
truthful phrasing of the `tp_lost` column and the only one this data
supports; it is not a false-negative rate. The book contains no genuine
uncredited reuse, which is why the control fixture exists at all -- over
the book alone every row above would report a flawless rule.

### DF measures what the labeller was seeing

Grouped by the hand-authored class from the section above:

| Class | Findings | median DF |
|---|---|---|
| `canonical-definition` | 4 | 3-4 |
| `third-party-echo` | 9 | 1-4 |
| `attributed-quotation` | 3 | 1 |

The first two classes are the ones whose rationale is "many corpus papers
reproduce this", and DF finds them. The third sits at exactly 1 and DF is
blind to it -- correctly, since an attributed quotation *is* verbatim from
a single source. That population is already exempt from #130's predicate
through `quoted and cites_source`, so the two mechanisms cover disjoint
classes rather than competing.

### What this does not measure

- **A threshold.** The evidence supports "DF is the discriminating
  feature, at gram granularity" and does not support shipping a specific
  `D`. As with `_CPUS_PER_DOCLING_WORKER` in
  [PARALLELISM.md](../docs/PARALLELISM.md#-roadmap), the target is a
  region, measured on one corpus and one book.
- **Recall, at any useful sample size.** One true positive, planted.
- **Paraphrase.** Unchanged from the section above and still the largest
  caveat: DF is computed over exact-tier findings, so a rule built on it
  inherits that tier's blindness.
- **Stability under corpus change.** `index.json`'s key is a sha256 over
  every document's own change-detection key, so every DF here moves when
  a paper is added or re-parsed. A DF-based suppression is deterministic
  *given a corpus state* -- weaker than `chitragupta.draft gate`'s guarantee, and
  the same shape as #128's per-host allowlist. #130 is where that is
  priced.
- **Whether DF beats the hand allowlist.** #128's candidate allowlist
  suppresses 13 of the 16 by hand; `D = 2` suppresses 12 of the 14
  gateable ones mechanically. The two sets are not compared here.

The book scanned is the one restored from
`content/backup/content-20260809.zip`. That tree differs from the one the
gate record above was written against only below the 15-word floor -- 160
findings against 159, with the churn confined to `short` severity. The
16-finding labelled population and its ids are identical, and the record
reports `unlabelled: 0`, so both sections score against the same ground
truth.

Reproduce:

```bash
python3 bench/bench_overlap_df.py --tag <date>-overlap-df \
    --drafts content/drafts/books/<book-slug>
```

Labels are shared with `bench_overlap_gate.py` rather than duplicated --
the same findings, the same hand-authored file.

## 2026-08-13: does the skip-gram tier (#133) catch what the exact tier misses?

Discussion #115 and docs/PLAGIARISM-DESIGN.md call for "start advisory, promote
with evidence" before the skip-gram tier is trusted with anything. This
is the first evidence, and only the easier half of it.

### Capability arm: synthetic every-Nth-word paraphrase

`bench_overlap_skipgram.py` swaps a synonym at a fixed stride across a
28-word source sentence and checks whether the skip-gram tier (`n=5`
stemmed content words) still matches it against the unedited source, at
strides 2 through 14:

```
stride  caught
     2     yes
     4     yes
     6     yes
     8     yes
    10     yes
    12     yes
    14     yes
```

Every even stride is caught, matching the design: an even-stride
substitution always lands on one fixed original-index parity (odd
indices for these strides, since each is `stride - 1` and `stride` is
even), so the untouched family's skip-grams survive intact regardless of
how sparse or dense the substitutions are. `self_check()` confirms the
sweep is not vacuously "caught everything": swapping *every* word
(stride 1) is asserted to fail, since neither family survives that.

This is the same property `tests/core/test_overlap_skipgram.py::TestGradedParaphraseDetection`
and `tests/core/review/test_feature_workflows.py::TestVerbatimScanEndToEnd::test_lightly_paraphrased_run_is_reported_by_the_skipgram_tier`
pin as tests -- this run is the sweep across strides rather than four
fixed cases, kept here as the reproducible record.

### Precision arm: not run

**Superseded 2026-08-14.** It was run once a corpus was synced, and what
it found is in
[the #180 section](#2026-08-14-tier-2s-first-real-precision-number-and-the-two-bugs-that-had-to-be-fixed-to-get-it-180).
The paragraph below stands as the caveat that turned out to be
warranted, not as a current statement of what is unmeasured.

The harder and more important question -- how many false positives the
skip-gram tier produces on real, organic prose, the same measurement
[2026-08-13's overlap-gate section](#2026-08-13-what-an-overlap_gate-would-block-and-how-much-of-it-would-be-wrong-130)
made for the exact tier -- **was not measured**. This environment has no
`papers/` and no synced `content/ledger.sqlite`, so `bench_overlap_skipgram.py --drafts`
was never run. Do not read the clean capability sweep above as evidence
about precision: a tier that never misses a synthetic word-swap can
still flag every shared canonical definition in a real corpus, the same
way the exact tier did before References masking was fixed.

**What this does not measure**, beyond the precision arm above: embedding-
level paraphrase (tier 3, #134, unbuilt) -- restatement in genuinely new
sentence structure rather than a word-for-word swap. See docs/PLAGIARISM-DESIGN.md.

Nor is **cold-build cost** measured. `scan` now builds two corpus
indices instead of one, and `overlap_skipgram.stem()` runs pure-Python
Porter stemming over every content word in every document. Tier 1's
cold build is a measured 26.8s/497 docs (see
["2026-08-13: what an overlap_gate would block"](#2026-08-13-what-an-overlap_gate-would-block-and-how-much-of-it-would-be-wrong-130));
tier 2's is unknown and plausibly a multiple of it, since stemming has
no C-extension equivalent to tier 1's hashing here. `bench_overlap.py`
is the natural place to extend with a tier-2 timing arm later -- not
done here, so the number stays absent rather than guessed.

Reproduce:

```bash
python3 bench/bench_overlap_skipgram.py --tag <date>-skipgram-capability

# Once a corpus is synced, the arm this section could not run:
python3 bench/bench_overlap_skipgram.py --tag <date>-skipgram \
    --drafts content/drafts/books/<book-slug>
```

The capability sweep's raw output is committed at
`results/2026-08-13-skipgram-capability/skipgram_capability.json`.

## 2026-08-14: tier 2's first real precision number, and the two bugs that had to be fixed to get it (#180)

The arm the section above could not run, run -- and it does not read as
a precision measurement of the design. Two mechanical defects accounted
for **163 of the 190 raw findings** the first real-corpus run produced,
and neither is tier 2's word-swap tolerance doing its job badly.

Same host, same corpus as the [DF section](#2026-08-13b-does-a-grams-corpus-document-frequency-separate-boilerplate-from-reuse):
642 ledger items, 497 parsed, docling backend, and the same 15-chapter
digital-twins book. Tier 2 at `n=5`, `min_run` at tier 1's default 8.

### What the raw run reported, and what was wrong with it

```
             findings   what they were
raw               190
  duplicates       65   the same (citekey, page, fragment) emitted again
unique            125
  numeric          98   two unrelated numeric tables colliding by chance
surviving          27
```

**Duplicate emission.** `_skipgram_tier_findings` groups postings by
`(citekey, diagonal)`, but a finding's id is `sha256(citekey, page,
fragment)` -- no diagonal in it. A source table whose values repeat puts
the *same* draft window at several `src_pos`, so it lands in several
diagonal groups, each of which merges to the same draft span against the
same source page. One id, appended once per group. The worst single
finding was emitted **15 times**. This also inflated this benchmark's
own arithmetic: `precision_run` sums labels over the raw list, so a
duplicated finding's label counted once per copy.

**Numeric chance collision.** `stem_filter` keeps a purely numeric token
unstemmed, on the reasoning that a shared figure is still shared
wording. That is right about "48.2 billion" and wrong about a bare `2`:
with the digits 0-9 an effective ~10-token vocabulary, and this tier
tolerating a substitution in the opposite family by construction, two
long enough numeric tables share a window by chance. The population was
concentrated exactly where that predicts -- the book's own worked
arithmetic against page-number runs in spec PDFs, a systematic-review
scoring grid repeating `0/0.5/1/1.5/2/2.5/3` down its rows
(`karabey_aksakalli_deployment_2021`, 32 raw findings of its own), and a
requirement-coverage matrix of small counts
(`muller_reconfiguration_2023`, 24). Both citekeys have **no** surviving
finding after the fix.

Fixed by requiring fewer than half of a skip-gram window's stems to be
bare numbers (`overlap_skipgram.MAX_NUMERIC_SHARE`), which is a rule
about a window's company rather than about a token -- `[a-z0-9]+`
tokenization splits `48.2` into `48` and `2`, so no token-level test can
tell one from the other in the first place.

### Precision on what survives: 2 of 27

```
skip-gram findings: 27  tp: 2  fp: 25  precision: 0.0741
```

Hand-labelled in `results/2026-08-14-skipgram-precision/labels.json`,
against the same rubric as
[the gate section's labels](#2026-08-13-what-an-overlap_gate-would-block-and-how-much-of-it-would-be-wrong-130):
`tp` is reuse a reviewer would require fixing. The 25 false positives
fall into three classes, two of them already named by that section:

| Class | n | |
|---|---|---|
| `third-party-echo` | 10 | The NASA "integrated multiphysics, multiscale, probabilistic simulation" definition and ISO 23247's "fit-for-purpose digital representation", each matched against every corpus paper that reproduces it |
| `stock-phrase-echo` | 12 | The field's ordinary phrasing in its ordinary order -- one draft sentence about predictive-maintenance literature reviews matched **nine** different papers on five stemmed content words |
| `attributed-quotation` | 3 | Quoted and cited. `quoted` read false on all three at the time of this run, because the skip-gram window straddles the opening quote mark -- a real gap in the flag, not in the labelling. Fixed in #189: `quoted` now reads the quote spans as overlap rather than containment, and all three demote to the `quoted` bucket. The `tp`/`fp` labels and the precision figure above are unaffected |

**The finding that matters is about the two true positives.** Both are
passages where the draft reproduces a source's wording without quote
marks while citing it, and **the exact tier already reports both**, at
14 and 11 matched words against tier 2's 5 and 6. So on this book tier 2
found nothing tier 1 had not already found. `scan_findings` drops a
skip-gram finding only when an exact finding fully *contains* it, and
neither of these is contained -- the skip-gram window starts a word or
two earlier -- which is why they survive as separate rows.

That is not evidence tier 2 cannot work; it is one book, whose reuse
happens to be verbatim rather than paraphrased, and a tier built for
paraphrase has nothing to catch there. It is evidence that **the bar
discussion #115 sets -- "promote with evidence" -- has not been met**,
and tier 2 stays advisory. The measurement that would move it is a draft
with known light-paraphrase reuse in it, which this corpus does not
contain.

### By-product: cold and warm cost

Not the timing arm ["the section above"](#2026-08-13-does-the-skip-gram-tier-133-catch-what-the-exact-tier-misses)
asks for, and not comparable to tier 1's isolated 26.8s, since `scan`
builds *both* corpus indices: **68s cold** (497 documents fingerprinted
for both tiers, plus the 15-chapter scan) and **6.5s warm**, on the same
host under other load. Read it as an upper bound on the pair, not as
tier 2's own number.

Reproduce:

```bash
python3 bench/bench_overlap_skipgram.py --tag 2026-08-14-skipgram-precision \
    --drafts content/drafts/books/<book-slug>
```

The pre-fix run is committed alongside it at
`results/2026-08-14-skipgram-precision-before/skipgram_precision.json`
-- 190 rows, unlabelled, kept so the 190 -> 125 -> 27 arithmetic above
can be re-derived rather than taken on trust. Reproducing *it* needs the
parent commit, since the fixes are in `chitragupta/`.

## 2026-08-14b: `chitragupta.draft style` on a real 178k-word book, and the four bugs measuring it exposed (#107)

Payload: `results/2026-08-14-style-precision/style_precision.json`.
Corpus: the fifteen chapters of
`content/drafts/books/digital-twins-for-software-engineers` plus its table
of contents -- **178,511 words**, all sixteen files passing the citation
gate. Vale 3.9.1, rules as vendored at `assets/vale/`.

This is the run the plan on #107 promised before the checker shipped, and
it is the reason four things in `assets/vale/` are the way they are. Every
one was found by running against real drafts rather than fixtures.

### The dialect signal is decisive, which is the result that matters

| Checked as | Findings |
|---|---|
| `en-GB` | **5** |
| `en-US` | **400** |

An 80:1 ratio over 178k words. The book is en-GB and the checker says so
without being told -- none of the fifteen dossiers carries a `language:`
line, since all of them predate 5.12.0. That ratio is the evidence that
the rules and the exemptions are both working: a checker with sloppy
exemptions would report a few hundred either way.

### What it reports when no dialect is recorded

| Rule | Occurrences | Distinct |
|---|---|---|
| `Acronyms` | 337 | 101 |
| `Just` | 33 | 15 |
| `DefectMarkers` | 24 | 7 |

**`DefectMarkers` at 24 over 178k words is the headline for §2**: the
drafting skills are already honouring it. Zero uses of "obviously",
"simply" or "of course" in the whole book; the 24 are "clearly" twice and
"easy" the rest.

**`Acronyms` is noisy and is shipped at `suggestion` for that reason.**
101 distinct acronyms in a technical book, most of them domain vocabulary
(`FMI`, `FMU`, `OPC`, `AAS`, `MODBUS`) that the reader of *this* book
knows. The rule cannot tell those from a genuinely unexplained one without
the author's own vocabulary, which is #190. Until that lands, this rule is
a prompt rather than a finding, and the count above is what "noisy" means
in numbers.

### The four bugs this run exposed

1. **Collapsing was not optional.** "AI" appears 45 times unexpanded in
   one chapter. 337 occurrences reduce to 101 distinct findings; without
   that, the report is not read to the end.
2. **The references heading is not `## References`.** It is
   `## 3.13 References` -- a dotted section number. The exemption regex
   written from the docs matched neither, so the first run reported five
   dialect findings that were all cited paper titles. Fixing the pattern
   took `DialectGB` from 5 false positives to 0 on chapter 3.
3. **`[formats] tex = md` is load-bearing.** Without it Vale scans a
   `.tex` fragment as plain text and applies no `BlockIgnores` at all,
   reporting every word inside a `verbatim` block.
4. **Vale splits `BlockIgnores` on commas**, so `\n{2,}` fails to parse
   and Vale refuses to start. It has to be written `\n\n+`.

Bugs 2-4 are each pinned by a test in
`tests/core/draft/test_style_assets_match_the_standard.py`, because all three fail
*silently* -- as zero findings, which reads as a clean draft.

### Reproducing

```bash
python -m chitragupta.draft style --json \
  content/drafts/books/digital-twins-for-software-engineers/*.md
```

The dialect columns need the rules selected by hand, since the restored
dossiers record no `language:`:

```bash
vale --config=assets/vale/vale.ini --no-exit --output=line \
  --filter='.Name != "chitragupta.DialectUS" and .Name != "chitragupta.DialectIN"' \
  content/drafts/books/digital-twins-for-software-engineers/*.md
```

The book is restored from a content backup and is gitignored, so this run
is not reproducible from a fresh clone. That is the same limitation every
corpus-dependent entry in this file has.

## 2026-08-15: does the embedding tier (#134/#164) catch what neither deterministic tier can?

The question tier 3 was built to answer, asked twice: once against a
graded fixture built from one real corpus claim, and once against the
same 15-chapter book every overlap section above uses.

**Read the two arms differently.** The capability arm is a controlled
ladder and its result is clean. The precision arm is a hand-labelled
count over one book, and this section states up front what it is *not*:
it is not the 59-candidate organic-paraphrase dataset #134's
implementation plan names as tier 3's calibration ground truth. That
dataset was produced in a session that never committed it -- the issue
comment says so at the time ("labels and raw results are local to this
session (not yet committed to a branch)") -- and it is not recoverable.
Every number below is measured against what does exist: four constructed
gradings, and the two organic pairs the plan names in prose
(`singh_digital_2023` in chapter 1, `frasheri_addressing_2023` in
chapter 5).

### The measurement the tier turns on: sentences are the wrong unit

Before any of the arms, the thing that decides whether an embedding tier
can work in this corpus at all. Take the one organic close-paraphrase
pair #134's own plan names as the acceptance check -- chapter 1
restating `singh_digital_2023`'s "save their Return on Investment (ROI)
while adapting to modern technologies with minimal risk" as "protecting
return on investment while adopting modern technology with minimal risk
and investment" -- and score it with `all-mpnet-base-v2`:

| Unit | Cosine, true pair | Cosine, unrelated sentences *of the same paper* |
|---|---|---|
| Whole sentence | **0.55** | 0.59, 0.59, 0.61 |
| ~20-word window | **0.71** | 0.40, 0.39, 0.37 |

At sentence granularity the true pair scores *below* the topical noise
of the very paper it restates, and no threshold recovers it. The cause
is framing: "A case study of a small-to-medium roll-to-roll
label-printing manufacturer reports ..." is half the draft sentence and
is pure topic, so it dominates the vector and every sentence in a paper
about that manufacturer looks equally close.

This is the concrete, sentence-level form of the warning the
[2026-08-13b document-frequency section](#2026-08-13b-does-a-grams-corpus-document-frequency-separate-boilerplate-from-reuse)
records at corpus level: in a single-field corpus, topical similarity is
high by default, so a detector has to compare something smaller than a
topic. It is why `chitragupta/core/review/overlap_segments.py` windows both sides, and it is
the single change without which none of the results below happen.

It is also why `chitragupta/core/review/overlap_embed.report` ranks rather than thresholds.
Even windowed, no cutoff separates the classes: in that same section of
chapter 1 the true pair's window scores 0.62 against the source sentence
it restates while the *opening clause of the same draft sentence* scores
0.74 against that paper's own description of its case study. Both are
that sentence leaning on that paper. A ranking puts the sentence at the
top of its section either way; a threshold has to choose, and there is
nothing to choose between.

### Capability arm: a graded ladder, four rungs

`bench/fixtures/graded-paraphrase-of-singh-offload-2022.md` restates one
real claim from `singh_offload_2022` four times, each in its own cited
section, at four distances from the original.

```
               grade  caught by
            Verbatim  exact
   Word substitution  embedding
    Light paraphrase  embedding
 Genuine restatement  embedding
```

Two things in that table are worth more than the "yes" column.

**Tier 2 catches nothing on this ladder, including the rung it was built
for.** The word-substitution grade swaps words in place -- exactly the
perturbation `chitragupta/core/overlap_skipgram.py`'s odd/even family split is
designed to tolerate -- and skip-gram misses it, because substituting
words also *moved* them (a six-word phrase became five). That is the
finding #134's 2026-08-14 comment reached by controlled ablation,
reproduced here as a committed fixture: the determining factor is not
how much wording changed, it is whether word *position* changed, and
real paraphrase moves words by nature.

**The verbatim rung is caught by tier 1 and not double-reported.** Tier
3 aligns it too, and `scan_findings` drops that alignment because an
exact-tier finding overlaps it. That is the check that replaced #134's
proposed low-lexical-overlap ceiling -- and the replacement is not
cosmetic. A ceiling at 0.55 threw away the **strongest alignment in the
whole fixture** (0.83, the word-substitution rung), which no
deterministic tier caught. A ceiling guesses that high wording overlap
implies another tier found it; the dedup checks.

### The two organic pairs, on the real book

The plan's own "single most important manual check": run `scan` on a
chapter with a known organic miss and confirm tier 3 catches what tiers
1 and 2 did not.

| Pair | Chapter | Reported by tier 3 |
|---|---|---|
| `singh_digital_2023` | 1 | yes, score 0.192 |
| `frasheri_addressing_2023` | 5 | yes, score 0.229 |

Both are close paraphrases of a *cited* source -- restated too closely,
not lifted from an uncredited paper -- which is the shape #134's hand
read found the organic candidates overwhelmingly take, and the only
shape tier 3 can see: it compares a section against the citekeys that
section's dossier records, so reuse from a source a section never cited
remains tier 1 and tier 2's business alone.

Neither would have been reported under a draft-wide top-N. Chapter 1's
`singh_digital_2023` alignment is the strongest in *its own section* and
nowhere near the strongest in the chapter, which is why
`SECTION_LIMIT` ranks per section: alignment scores are not comparable
across sections, because a section whose sources are written in the
draft's own register scores higher throughout than one whose sources are
equations and tables.

### Precision arm: the population, and why there is no precision number yet

Over the same 15-chapter book, with a dossier regenerated for each
chapter (`dossier sections --citekeys --write`, since the restored
dossiers predate the current `sections.md` heading convention):

| | |
|---|---|
| Embedding findings | 162, across 15 chapters and 93 distinct citekeys |
| Reporting cap | 1 alignment per section, 5 shortlisted sources per section |
| Severity mix | 151 `long`, 7 `short`, 4 `quoted` (measured before #189 changed how `quoted` is computed; re-run on the [2026-08-16 section](#2026-08-16-which-drop-in-embedding-model-does-tier-3-overlap-detection-see-the-most-with), same model and corpus, which found the current mix: 146/7/9) |
| `UNCITED SOURCE` | 8 of 162 |
| Alignment score | min 0.005, median 0.157, max 0.608 |
| Median span | 20 words |
| Allowlist suppressed | 0 |
| **Labelled** | **0 of 162** |

**Precision is `None`, and the tool says so itself** -- its integrity
check reports "162 of 162 embedding finding(s) are unlabelled" rather
than printing a ratio over an empty label set. This is the same state
[the 2026-08-13 skip-gram section](#2026-08-13-does-the-skip-gram-tier-133-catch-what-the-exact-tier-misses)
shipped in ("precision arm: not run"), for the same reason: labelling is
a hand read of every finding against its source, and it has not been
done for this population.

What *is* labelled is the two organic pairs above, both reported. Those
are two points, not a precision estimate, and nothing here should be
quoted as one.

**What labelling this population would settle**, and nothing else will:
whether the 151 `long` findings are close restatement worth a reviewer's
time or the tier re-detecting the pipeline's own retrieval step -- the
failure mode
[the document-frequency section](#2026-08-13b-does-a-grams-corpus-document-frequency-separate-boilerplate-from-reuse)
predicts for any similarity-based tier over a single-field corpus, and
the one dossier-scoping narrows rather than removes. Until that read
happens, tier 3 stays exactly where tier 2 is: advisory, on discussion
#115's "start advisory, promote with evidence" discipline, with the
evidence still owed.

### Reproducing

```bash
.venv-full/bin/python bench/bench_overlap_embed.py --fixture --tag 2026-08-15-embed

.venv-full/bin/python bench/bench_overlap_embed.py --tag 2026-08-15-embed \
  --drafts content/drafts/books/digital-twins-for-software-engineers
```

The capability arm needs the `enrich` group, a built `content/chroma/`
and the Docling sidecars, but not the book. The precision arm needs the
book, which is restored from a content backup and is gitignored -- the
same limitation every corpus-dependent entry in this file has. Both
arms stage the fixture under `content/drafts/bench-embed/` with a
generated dossier and remove it again afterwards, because tier 3 will
not scan a draft that has no dossier.

## 2026-08-15b: the recall question, asked by reading -- how much organic paraphrase does each tier see?

Every other overlap section in this file starts from what a tier
*found*. This one starts from what a reader *finds by reading* and asks
how much of it a tier saw. The two have opposite failure modes, and a
tier that reports nothing scores perfect precision on all of them.

**This re-derives, by a method that is now a committed script, what
#134's 2026-08-14 session produced by hand and did not commit.** That
session's `candidates.md` -- 59 candidates, named in #134's
implementation plan as tier 3's primary validation dataset -- existed
only in its own context. It is not recoverable, and the numbers below are
not it. They are a fresh derivation from the same book, and they are
smaller and differently biased; `bench/bench_paraphrase_hunt.py` is the
method, so the next person needing this does not start from nothing.

### Population, and the cap

| | |
|---|---|
| Citations in the 15 chapters | 866 |
| With a readable cited source, and a claim rather than a pointer | 825 |
| Skipped: further-reading pointers, bare citekey lists, unreadable source | 41 |
| Shortlisted at lexical support >= 0.5 | 128 |
| **Judged by reading** | **48** |

The 80 shortlisted but unjudged, and the 697 below the shortlist, are
not evidence of anything and are not counted below. The cap is a reading
budget, stated rather than applied silently.

### What the 48 turned out to be

| Judgment | n |
|---|---|
| **close paraphrase** of the cited source | **22** |
| `no-match` -- retrieval surfaced no corresponding passage, so nothing could be judged | 13 |
| `no` -- independent statement, or ordinary attribution of a finding | 8 |
| `quoted` -- borrowed wording inside quote marks, cited | 3 |
| `third-party-echo` -- shared wording belongs to a third party both cite (NASA's definition, the FMI standard) | 2 |

### Which tiers see the 22

| Caught by | n | share |
|---|---|---|
| `embedding` **alone** | **8** | 36% |
| `embedding` + `exact` | 5 | 23% |
| `exact` + `skip-gram` | 2 | 9% |
| `exact` alone | 1 | 5% |
| **nothing** | **6** | 27% |

**Tier 3 fires on 13 of 22, and is the only tier firing on 8.** Set that
against the same question asked before tier 3 existed: the 2026-08-14
hand read found skip-gram's unique contribution to be **2 of 59**, and
58% caught by neither tier. Both numbers move in the direction the tier
was built for -- the never-caught share falls from 58% to 27%, and the
new tier's unique contribution is an order of magnitude above the tier
it follows.

Cross-checking is at `(citekey, chapter)` granularity -- "did the scanner
find *something* for that citekey in that chapter" -- which is the
granularity the 2026-08-14 read used, so the two are comparable.

### The bias, and why 22 is a floor

Candidates are found by retrieving passages **within the cited document
only** -- the citekey already says which paper, so there is no
cross-document search and nothing here embeds anything. That is what
keeps the dataset independent of the tier it measures: build the
candidate list with the same similarity tier 3 uses and "tier 3 catches
N% of candidates" measures nothing.

The retrieval within that document is lexical, and that is the cost. For
a **genuine restatement** -- exactly the class tier 3 exists for -- the
top passages of the right paper may not include the one actually
restated, and the pair reads as `no-match` rather than as a candidate.
13 of 48 landed there. So 22 is a floor on the close paraphrase in these
48, the true share of `embedding`-only catches is probably higher rather
than lower, and no number here should be quoted as an estimate of how
much paraphrase the book contains.

### Reproducing

```bash
.venv-full/bin/python bench/bench_paraphrase_hunt.py --extract \
  --drafts content/drafts/books/digital-twins-for-software-engineers \
  --tag 2026-08-15-organic-paraphrase-hunt

# judge the pairs it writes, into labels.json, then:

.venv-full/bin/python bench/bench_paraphrase_hunt.py --crosscheck \
  --drafts content/drafts/books/digital-twins-for-software-engineers \
  --tag 2026-08-15-organic-paraphrase-hunt
```

The book is restored from `content/backup/`'s archive, which was written
by **chitragupta 3.12.0**. One thing has to be ported before any of this
runs: `sections.md` recorded section names as `1.1 / Subsection` paths
then and records the heading verbatim now, so every dossier needs
`python -m chitragupta.draft dossier sections <chapter> --citekeys --write`
first. Without it tier 3 matches no section and reports itself
unavailable -- correctly, but the run measures nothing. Everything else
in those dossiers reads unchanged, and `dossier status` confirms the
corpus digest still matches.

`candidates.md` -- the same 48 rows with the quoted draft/source pairs --
is written beside `labels.json` and is **not committed**: `bench/`'s
recorded-field rule keeps draft and source prose out of `bench/results/`,
and that file is nothing else. The script regenerates it.

## 2026-08-16: which drop-in embedding model does tier-3 overlap detection see the most with?

The two sections above measure tier 3 with one model,
`all-mpnet-base-v2`. `docs/CONFIG.md` documents three models as safe,
symmetric drop-ins for `embed_index.py`'s un-prefixed `encode()` call
(`all-MiniLM-L6-v2`, `all-mpnet-base-v2`, `multi-qa-mpnet-base-dot-v1`);
this asks whether the choice matters. `bench/bench_embed_model_compare.py`
drives `bench_overlap_embed.py` (capability + precision arms) and
`bench_paraphrase_hunt.py --crosscheck` (the 22-pair organic recall
question from 2026-08-15b) once per candidate, unmodified, via the
`EMBEDDING_MODEL` environment variable -- neither script is touched, this
is an orchestrator. SPECTER2 is not a candidate here: it embeds a whole
paper's title+abstract, and all four graded-ladder rungs below restate
the *same* paper's *same* claim, so there is nothing for it to
discriminate with (see the script's own docstring and the design spec's
Arm A section).

Host: as the sections above. `all-MiniLM-L6-v2` and `all-mpnet-base-v2`
already had a built `content/chroma/` collection on this host;
`multi-qa-mpnet-base-dot-v1` did not, so its run paid a fresh embed of
the whole corpus. Measured wall clock for the full three-model sweep,
`time`'d end to end: **29m10.838s** (398m3.689s user, 21m22.982s sys --
`torch`'s intra-op threading across the run). Read off each model's
output-directory timestamp, the three legs took roughly 4m37s
(MiniLM), 8m35s (mpnet-base), and 15m59s (multi-qa-mpnet, the one that
built a collection from scratch) -- so reproducing this on a host where
all three collections already exist should cost a small fraction of
29 minutes, not the whole figure.

### The comparison table

Printed by `main()`, and written to
`bench/results/2026-08-16-model-compare/comparison.json`:

| model | embedding findings | organic recall | grades caught |
|---|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | 157 | 11/22 | 4/4 |
| `sentence-transformers/all-mpnet-base-v2` | 162 | 13/22 | 4/4 |
| `sentence-transformers/multi-qa-mpnet-base-dot-v1` | 163 | 11/22 | 4/4 |

**All three candidates catch all four graded-ladder rungs**, and catch
them the same way: `Verbatim` by the exact tier, `Word substitution`/
`Light paraphrase`/`Genuine restatement` by the embedding tier, in every
one of the three per-model `embed_capability.json` records. The
2026-08-15 finding that tier 2 catches nothing on this ladder --
including the word-substitution rung it was built for -- and that the
verbatim rung is caught by tier 1 and correctly not double-reported by
tier 3, both hold for all three candidates, not only the shipped
default. Nothing about *which* embedding model runs changes what the
deterministic tiers see; that was never in question, but it is now
checked rather than assumed.

**`all-mpnet-base-v2` has the best organic recall of the three (13/22)
at a middling finding-volume cost (162, between MiniLM's 157 and
multi-qa-mpnet's 163).** That is a description of what was measured, not
a recommendation to change `EMBEDDING_MODEL`'s shipped default -- the
design spec is explicit that this benchmark produces a recommendation in
this file, not a config change, and one 15-chapter book is not enough
corpus to retire that constraint on.

### Precision arm: the same population question, three times

| model | findings | distinct citekeys | severity: long/short/quoted | `UNCITED SOURCE` | score min/median/max | median span |
|---|---|---|---|---|---|---|
| `all-MiniLM-L6-v2` | 157 | 88 | 142/7/8 | 13 | 0.000/0.165/0.569 | 20 |
| `all-mpnet-base-v2` | 162 | 93 | 146/7/9 | 8 | 0.005/0.157/0.608 | 20 |
| `multi-qa-mpnet-base-dot-v1` | 163 | 92 | 142/14/7 | 28 | 0.006/0.150/0.542 | 20 |

None of these three populations is hand-labelled -- `precision` is
`null` in every `embed_precision.json`, and each one's own integrity
check reports "N of N embedding finding(s) are unlabelled", same as
2026-08-15's baseline. **The `all-mpnet-base-v2` row above reproduces
that baseline run exactly** on every axis it reported -- 162 findings,
93 citekeys, score range 0.005-0.608, 8 `UNCITED SOURCE` -- confirming
the collection and the model are unchanged since. The one figure that
moved is the severity mix: 2026-08-15 reported 151 `long`/7 `short`/4
`quoted`, flagged at the time as measured before #189 changed how
`quoted` is computed, with "a re-run is needed to know the current mix".
This run is that re-run: **146 `long`/7 `short`/9 `quoted`** is the
current mix for `all-mpnet-base-v2`, and the open item 2026-08-15 left
is closed.

`multi-qa-mpnet-base-dot-v1` stands out on `UNCITED SOURCE` -- 28 of 163
(17%), against 8/162 (5%) for mpnet-base and 13/157 (8%) for MiniLM.
Whether that is the model surfacing genuine uncited reuse the other two
miss, or reporting weaker section-to-source alignment as `UNCITED
SOURCE` more often, is exactly the question labelling would answer and
this run does not.

### Organic recall: the same 22 pairs, three models

The 22 close-paraphrase pairs are 2026-08-15b's judged-by-reading
ground truth, copied per model (`ORGANIC_LABELS`) before each
`--crosscheck` run so one model's tier assignments never overwrite
another's.

**10 of the 22 pairs are caught by all three models**, regardless of
which one runs. Each model also catches a small number the other two
miss entirely:

| Model | Unique catch (not seen by either other model) |
|---|---|
| `all-MiniLM-L6-v2` | `mertens_continuous_2024` (chapter 14) |
| `all-mpnet-base-v2` | `hugues_twinops_2022` (ch. 6), `esterle_autonomous_2024-1` (ch. 2), `rasheed_digital_2020` (ch. 4) |
| `multi-qa-mpnet-base-dot-v1` | `alskaif_evolution_2025` (ch. 1) |

10 common + each model's unique catches accounts for all three
totals (10+1=11, 10+3=13, 10+1=11). `all-mpnet-base-v2`'s 3 unique
catches is why its 13/22 leads the other two, not a difference in the
shared 10.

### What this does not measure

- **Precision.** `embedding_findings` (157/162/163) is a volume proxy,
  not `tp`/`fp` -- none of the three models' 482 combined findings are
  hand-labelled, and that labelling is out of scope here, same as the
  2026-08-15 baseline it extends. A model that reports more findings is
  not shown to be more *right*; it is shown to fire on more sections.
- **A recommendation to change the default.** See above: the design
  spec scopes this benchmark to a recommendation recorded in this file,
  not a `config.toml.example`/`chitragupta/core/config.py` change.
- **`EMBEDDING_MODEL`'s other consumers.** Only the overlap-scan path
  (`embed_index.py`'s symmetric, un-prefixed `encode()`, feeding
  `overlap_embed.py`) is exercised. `chitragupta/core/corpus/enrich/topic_model.py` reads
  the same setting for its own embedding cache; that path is untouched
  by this sweep. `chitragupta/core/draft/retrieval.py`'s search is unaffected either way --
  it is BM25, not embedding-based.
- **A second corpus or a second book.** One 15-chapter book, one bib
  corpus, one host. Whether the ranking (mpnet-base > MiniLM ~
  multi-qa-mpnet on organic recall) holds on different prose is not
  tested.
- **Cost beyond the one-time embed.** The 29m10.838s figure is
  dominated by `multi-qa-mpnet-base-dot-v1` building a `content/chroma/`
  collection from nothing; a host that already has all three built would
  see mostly the capability- and precision-arm cost, not this total.

### Reproducing

```bash
.venv-full/bin/python bench/bench_embed_model_compare.py \
    --tag 2026-08-16-model-compare
```

Needs the `enrich` Poetry group (`chromadb`, `sentence-transformers`,
torch), the restored 15-chapter book under
`content/drafts/books/digital-twins-for-software-engineers` (gitignored,
from a content backup -- see 2026-08-15's reproduction note), and
`bench/results/2026-08-15-organic-paraphrase-hunt/labels.json` on disk
(`self_check()` refuses to run without it -- it is the hand-labelled
ground truth `bench_paraphrase_hunt.py --crosscheck` needs, and is
committed). Building a Chroma collection for a model that does not
already have one is the expensive part; budget the time this section
measured, not the "few minutes" a single fresh embed alone costs.

## 2026-08-16: retrieval and reranking, against real drafting judgments

Arm B of #194, and a different question than the section above. That
section asked which embedding model tier-3 *overlap detection* agrees
with most on a graded paraphrase ladder. This one asks which retrieval
configuration -- bare BM25, a dense drop-in alone, a dense drop-in
reranked by a cross-encoder, SPECTER2 standalone, or a SPECTER2-shortlist
cascade -- actually finds the citekey a real drafting session cited, for
a real query.

### The ground truth

`bench_retrieval_ground_truth.py` (Task 1) recovers 48 real `(query,
citekey)` pairs by joining `bench_paraphrase_hunt.py`'s committed
judgments (`bench/results/2026-08-15-organic-paraphrase-hunt/labels.json`)
back onto claim text freshly re-extracted from the restored 15-chapter
book -- the query is a real drafted sentence, the citekey is the real
paper it cites in the book. **All 48 of 48 labelled rows resolved** on
the `(chapter, line, citekey)` join, with zero unresolved ids. A second,
independent check went further than the join itself: `labels.json`'s
carried-over `lexical_support` field was cross-checked against the top
lexical score re-derived from a second fresh extraction, for all 48 rows
-- **0 mismatches**, confirming the recovered `query` text is the exact
text the judgments were made against, not merely a coordinate-matching
row.

All 48 rows are valid ground truth regardless of judgment -- judgment
describes how closely the claim restates the cited *passage*, which has
no bearing on whether the citekey is the paper that claim actually cites
(it is, in every row). The 48 break down as 22 `paraphrase`, 13
`no-match`, 8 `no`, 3 `quoted`, 2 `third-party-echo`.

### What ran, and what it cost

Host: as the sections above. All three drop-in models'
`content/chroma/` collections (40,741 chunks each) already existed --
built by Arm A's own sweep -- so this run needed no fresh whole-corpus
dense re-embed. The cascade's full-corpus SPECTER2 proximity-adapter
cache (one vector per ledger citekey, 642 of 642) was likewise already
fully populated, by Task 5's own cascade smoke test -- `embed_paper()`
computes vectors for every citekey it is asked about up front regardless
of how many ground-truth queries call it, so that smoke test's 3-row
sample paid the same full-corpus pass this real 48-query run would have
otherwise paid. Reusing both caches is the caching design's intended
job, not a shortcut taken for this write-up -- but it does mean this
run's wall clock **excludes** the cost a first-ever run on a fresh host
would pay for both. The SPECTER2 cache carries a real limitation worth
flagging here, too: `embed_paper()` keys it by citekey alone -- no model
id, adapter name, or text hash, unlike `build_index()`'s own
`text_hash`-keyed cache -- so it will keep serving a stale vector after
a re-parse or corpus re-sync changes a paper's title or recovered
abstract. A future reader relying on cache reuse should delete
`bench/results/specter2_paper_cache.json` by hand after either event,
not assume it is safe to keep.

Measured wall clock, `time`'d end to end:

```bash
time /workspace/.venv-full/bin/python bench/bench_retrieval_compare.py \
    --ground-truth bench/results/2026-08-16-retrieval-ground-truth/ground_truth.json \
    --tag 2026-08-16-retrieval-compare
```

**9m51.879s** (7m44.845s user, 0m42.657s sys) -- against Arm A's own
29m10.838s for its three-model sweep, cheaper as expected since nothing
here paid a from-scratch Chroma build. Read off each dense-worker
subprocess's output-file mtime: roughly 2m14s for `all-MiniLM-L6-v2`,
2m22s for `all-mpnet-base-v2`, 2m21s for `multi-qa-mpnet-base-dot-v1`
(each leg runs 48 queries through that model's own Chroma collection,
then reranks the pooled 50 hits with `cross-encoder/ms-marco-MiniLM-L6-v2`),
and the remaining ~2m40s split between the corpus-restricted SPECTER2
standalone row (fast -- its 41-citekey pool's vectors were already
cached) and the cascade leg (48 SPECTER2-shortlisted Chroma queries, each
reranked the same way).

### The comparison table

Printed by `main()`, and written to
`bench/results/2026-08-16-retrieval-compare/comparison.json`:

| row | n | recall@5 | nDCG@5 |
|---|---|---|---|
| BM25 (`chitragupta/core/draft/retrieval.py`) | 48 | **0.7708** | **0.6641** |
| dense-only: `all-MiniLM-L6-v2` | 48 | 0.5208 | 0.4407 |
| dense+rerank: `all-MiniLM-L6-v2` | 48 | 0.5208 | 0.4420 |
| dense-only: `all-mpnet-base-v2` | 48 | 0.5417 | 0.4664 |
| dense+rerank: `all-mpnet-base-v2` | 48 | 0.6042 | 0.4918 |
| dense-only: `multi-qa-mpnet-base-dot-v1` | 48 | 0.5833 | 0.4956 |
| dense+rerank: `multi-qa-mpnet-base-dot-v1` | 48 | 0.6458 | 0.5467 |
| SPECTER2 (adhoc_query + proximity) | 48 | 0.4792 | 0.4132 |
| cascade: SPECTER2 shortlist(50) -> `multi-qa-mpnet-base-dot-v1` +rerank | 48 | 0.4375 | 0.3912 |

All nine rows scored all 48 of 48 ground-truth queries -- `n_missing` is
0 throughout `comparison.json`; no row's average is over a partial
population.

**Four different candidate-pool sizes sit under the same table columns,
and only BM25 ranks over the whole ledger.** BM25 ranks over all 642
ledger entries (`chitragupta/core/draft/retrieval.py`'s corpus-wide index indexes every
item's title whether or not it has parsed text -- see
`embed_index.search()`'s own docstring: a bib entry whose PDF is missing
or failed to parse is searchable by title there even though it never
entered a Chroma collection). The three dense-only/dense+rerank rows
rank over the 40,741 chunks in the full Chroma collections, but those
chunks span only **497** distinct citekeys, not 642 -- the other 145
ledger entries have no parsed text to embed, so they were never
chunked. `specter2_row()` (Task 4's own documented, deliberate
simplification) ranks only the ground truth's own 41-citekey set (the
48 rows share some citekeys) -- roughly 12x fewer candidate papers than
the dense rows' 497, roughly 15.7x fewer than BM25's 642, trivially
easier to find the right answer in by construction. **The cascade is
narrower still**: `_cascade_worker()` restricts its Chroma query to
`where={"citekey": {"$in": shortlist}}`, so it searches at most the 50
papers SPECTER2's own shortlist selected -- a pool the same order of
size as SPECTER2 standalone's, not the 497-citekey pool the plain
dense/rerank rows see. That SPECTER2 standalone still loses to every
corpus-wide row despite its much smaller haystack is, if anything, a
stronger statement about it than the raw number alone conveys -- and
the cascade losing *worse*, on a comparably narrow pool that a stronger
paper-level pre-filter (SPECTER2, not chance) chose, only sharpens the
finding below: the pre-filter itself is where the cascade loses ground,
not the reranking after it.

### What this measures, stated plainly

**BM25 wins outright, by a real margin.** recall@5 0.7708 against the
best dense/rerank row's 0.6458 (+0.125), nDCG@5 0.6641 against 0.5467
(+0.1174). This is not a close call decided by rounding. It is exactly
the question [docs/RETRIEVAL.md](../docs/RETRIEVAL.md) already poses in
prose -- "On a small, vocabulary-consistent corpus, BM25 is usually
enough -- which is why it stays the default" -- now checked against 48
real judged queries on this repository's own corpus rather than asserted
from general reasoning. The measurement agrees with the prose. Nothing
in this run argues for changing `EMBEDDING_MODEL`'s default or for
routing retrieval through a dense/rerank/cascade path in place of BM25;
if anything, it is evidence that BM25 already is the right default *for
this corpus*, not a gap this benchmark's more elaborate rows needed to
close.

**Reranking is not a uniform win across the three dense models.** It
helps `multi-qa-mpnet-base-dot-v1` meaningfully (nDCG 0.4956 ->
0.5467, +0.0511) and `all-mpnet-base-v2` meaningfully (0.4664 -> 0.4918,
+0.0254), but is close to a wash for `all-MiniLM-L6-v2` (0.4407 ->
0.4420, +0.0013) -- within noise at n=48. The cross-encoder's value
tracks how good the first-pass pool already was, not a fixed uplift a
caller can assume applies to any dense model.

**`multi-qa-mpnet-base-dot-v1` is the best-performing dense/rerank
combination**, both alone (nDCG 0.4956, ahead of the other two
dense-only rows) and reranked (nDCG 0.5467, the best of any non-BM25
row). It is the one drop-in [docs/CONFIG.md](../docs/CONFIG.md) already
describes as "trained specifically on short-query-vs-long-passage
retrieval -- the closest match to what `search()` actually does"; this
run is the first real measurement that bears that description out
rather than asserting it.

**SPECTER2 standalone underperforms every dense drop-in** -- nDCG 0.4132,
below even the weakest dense-*only* row (`all-MiniLM-L6-v2` at 0.4407),
despite ranking over a pool of roughly 12x fewer candidate papers than
the dense rows' 497 (15.7x fewer than BM25's 642 -- see the
comparability note above). This is the mismatch
[docs/CONFIG.md](../docs/CONFIG.md)'s "Not without a code change first"
section already names: SPECTER2 answers "which papers are alike", not
"which chunk answers this query". But this run cannot cleanly isolate
that mechanism from a second, real confound it does not control for:
per the committed SPECTER2 paper cache
(`bench/results/specter2_paper_cache.json`), 510 of the 642 cached
papers (79%) were encoded title-only -- `abstract_for()` found no
"Abstract" section for them -- and within the 41-paper gold pool this
row actually ranks, 31 of 41 (76%) were likewise title-only. A model
whose document side is mostly a bare title cannot be expected to
distinguish "which chunk answers this query" even in principle, so this
run is real evidence that SPECTER2 underperforms on this corpus, not
clean evidence for *why*: the model-card mismatch and the title-only
coverage gap are both live explanations, and nothing here separates
them.

**The cascade underperforms its own base model, and is the single
worst-scoring row in the table.** `multi-qa-mpnet-base-dot-v1`'s own
dense+rerank row alone scores nDCG 0.5467; restricting that same model
to a SPECTER2 paper-level top-50 shortlist first *drops* it to 0.3912
(-0.1555 nDCG, -0.2083 recall@5) -- lower even than SPECTER2 standalone's
own 0.4132. The mechanism is a hard pre-filter: when the correct paper
does not land in SPECTER2's own top-50 for a query, no amount of
downstream Chroma search or cross-encoder reranking can recover it --
the answer was removed from contention before the winning model ever
saw it. Part of that pre-filter's cost is structural, not purely a
question of SPECTER2's ranking quality: `_cascade_worker()` builds its
shortlist by ranking all 642 ledger citekeys, but 145 of those have zero
chunks in any Chroma collection (no parsed text to embed), so in
expectation roughly 11 of every 50-paper shortlist are papers the
dense/rerank stage could return nothing for regardless of how SPECTER2
ranked them. "Cascading models" is the option #194
explicitly asked this benchmark to allow for; measured here, it does
not help. This is a real negative result, not a tuning miss to soften:
the shortlist stage's false negatives cost more than its shortlisting
saves.

**No change to `docs/CONFIG.md` follows from this run.** The brief
scoped a `docs/CONFIG.md` edit to whether SPECTER2's numbers are "worth
documenting as an option" -- they are not: SPECTER2 standalone loses to
every drop-in, and the cascade loses to the drop-in it shortlists for,
so nothing measured here contradicts or extends
`docs/CONFIG.md`'s existing "Not without a code change first" framing.
That section already correctly says SPECTER2 answers a different
question than this pipeline's retrieval needs; this run confirms that
by measurement rather than revising it.

### What this does not measure

- **Per-query cost of the cross-encoder and SPECTER2 stages, at this
  corpus's real query volume.** The wall-clock figures above are
  aggregate, over 48 queries at once; no row reports a per-query
  latency, and a caller weighing whether reranking is affordable in an
  interactive drafting session has no number here to check against.
- **The cascade's shortlist size was fixed at 50, not swept.** A larger
  shortlist would put more of the correct-paper false negatives back
  into contention -- at a proportionally larger per-query Chroma-query
  and rerank cost -- and might change whether the cascade's underlying
  mechanism (described above) still dominates at, say, 100 or 200. This
  run says nothing about where that trade-off turns around, only that
  50 loses badly.
- **A recommendation to change `EMBEDDING_MODEL`'s default.** BM25
  winning this comparison is not evidence to touch
  `config.toml.example`'s embedding-model setting -- `search()` (BM25)
  and `embed_index.search()` (dense) are two different code paths a
  caller chooses between; this benchmark did not touch which one any
  genre skill calls by default.
- **A second corpus or a second book.** One 15-chapter book, 48 queries
  drawn from real drafting sessions against it, one bib corpus, one
  host. Whether BM25's win margin holds on a larger or more
  vocabulary-diverse corpus -- the exact axis
  [docs/RETRIEVAL.md](../docs/RETRIEVAL.md) names as where embeddings
  earn their cost -- is not tested here.
- **A `BM25 + rerank` row.** No such row exists here -- not a scope
  deviation, the plan never asked for one -- but BM25 is the winning row
  and reranking measurably helps two of the three dense models, so
  whether reranking BM25's own top-K would beat everything in this table
  is a real, untested combination.
- **Precision beyond recall@5/nDCG@5.** Every row is scored only against
  whether the *known-cited* paper appears in the top 5; no row is
  checked for whether its other top-5 hits would have been reasonable
  citations too (a plausible substitute paper counted as a "miss" here
  the same as an irrelevant one).

### Reproducing

```bash
# Task 1: recover the 48-pair ground truth (needs the restored book;
# not committed -- see bench_retrieval_ground_truth.py's own docstring).
/workspace/.venv-full/bin/python bench/bench_retrieval_ground_truth.py \
    --drafts content/drafts/books/digital-twins-for-software-engineers \
    --tag 2026-08-16-retrieval-ground-truth

# Task 3: exercise the SPECTER2 encoder seam on its own (self_check()
# only -- embed_paper()/embed_query() are called by the sweep itself).
/workspace/.venv-full/bin/python bench/embed_models.py

# Task 6: the real sweep -- all nine rows, all 48 queries.
/workspace/.venv-full/bin/python bench/bench_retrieval_compare.py \
    --ground-truth bench/results/2026-08-16-retrieval-ground-truth/ground_truth.json \
    --tag 2026-08-16-retrieval-compare
```

Needs the `enrich` Poetry group (`chromadb`, `sentence-transformers`,
`transformers`, `adapters`, torch) and the restored 15-chapter book (see
2026-08-15's reproduction note for the restore step). A host with none
of the three Chroma collections built, and no SPECTER2 paper-vector
cache yet, should budget for Arm A's whole-corpus dense-embed cost
*and* one whole-corpus SPECTER2 `embed_paper()` pass on top of the
9m51.879s measured here -- this run paid neither, because both were
already built by earlier tasks in this same plan.

## 2026-08-16: retrieval quality against what a drafting session actually logged

The section above answers "which retrieval configuration finds the
citekey a real drafting session cited" from ground truth *reconstructed*
after the fact -- a claim's text re-extracted from the restored book,
joined back onto a committed judgment. This section asks the same
question a different way: from what `chitragupta.core.draft.retrieval`/`embed_index`
actually *logged* while the session ran, no reconstruction, no
book-restore-and-rejoin risk. Same nine rows, same scoring
(`bench_retrieval_live_logs.py` imports `recall_at_k`/`ndcg_at_k`/
`collapse_to_citekeys`/`_venv_python` from `bench_retrieval_compare.py`
rather than reimplementing them), a different ground truth shape.

### The ground truth, and why it is coarser than the section above

Every restored chapter's `retrieval.md` logs the query text, the mode
(`search`/`evidence`), and how much the call asked for and got back --
never which citekeys a call returned. So there is no per-query
`(query, citekey)` pair available from these logs the way there was from
`bench_paraphrase_hunt.py`'s citation-claim extraction. What is
available: 96 real `search`-mode queries (`evidence`-mode excluded --
that mode fetches supporting text for a citekey the session already
chose, a different intent than "find the right paper"), each paired with
its *whole chapter's* real kept-citekey set from `evidence.md` -- 15 to
45 citekeys per chapter, median 26.

`evidence.md` turned out to use two different prose formats across this
book's 15 chapters -- a `| Citekey | Used for | Supporting content |`
table in 8, `## `citekey`` headings in the other 7 (an artefact of which
chitragupta version drafted which chapter; `docs/DRAFT-ITERATION.md`
documents the current heading convention, which only half the book
predates). Matching either structure directly is fragile against a third
format nobody has seen yet. Matching "a real citekey inside backticks,
validated against the live ledger" is not: every citekey in both formats
is backtick-quoted, and cross-checking each backtick token against
`content/ledger.sqlite`'s 642 real citekeys discards anything else that
happens to be backtick-quoted in the surrounding prose (a handful of
tokens per chapter, per a live count -- see `self_check()`'s own
assertion against chapter 9, independently reproducible).

### The comparison table

| row | recall@5 | nDCG@5 |
|---|---|---|
| BM25 (`chitragupta/core/draft/retrieval.py`) | 0.8542 | **0.4707** |
| dense-only: `all-MiniLM-L6-v2` | 0.8125 | 0.3499 |
| dense+rerank: `all-MiniLM-L6-v2` | 0.7292 | 0.3132 |
| dense-only: `all-mpnet-base-v2` | 0.8125 | 0.3286 |
| dense+rerank: `all-mpnet-base-v2` | 0.8021 | 0.3357 |
| dense-only: `multi-qa-mpnet-base-dot-v1` | 0.6458 | 0.2818 |
| dense+rerank: `multi-qa-mpnet-base-dot-v1` | 0.6979 | 0.2982 |
| SPECTER2 (adhoc_query + proximity) | **0.8854** | 0.3411 |
| cascade: SPECTER2 shortlist(50) -> `all-mpnet-base-v2` +rerank | 0.8125 | 0.3235 |

All nine rows scored all 96 of 96 real queries -- `n_missing` is 0
throughout `bench/results/2026-08-16-retrieval-live-logs/comparison.json`.
The cascade's winning dense+rerank model this run is `all-mpnet-base-v2`
(nDCG 0.3357, the best of the three) -- **not**
`multi-qa-mpnet-base-dot-v1`, the winner in the section above. The two
ground truths do not agree on which drop-in model reranking helps most,
which the next section reads as a real finding, not noise to average
away.

### Why these nDCG numbers are not comparable to the section above's

**This is the one number in this section a reader must not carry across
sections.** `ndcg_at_k`'s ideal (`IDCG`) is `min(len(relevant), k)` --
the best score the top `k` results could possibly earn. The section
above's ground truth has exactly one relevant citekey per query, so
`IDCG = 1` always: the ideal top-5 is "the right paper, ranked first,
anything after it." This section's relevant sets run 15-45 citekeys, so
`min(len(relevant), 5) = 5` for every one of the 96 queries: the ideal
top-5 here is "five *different* relevant citekeys, all correctly
predicted" -- a structurally harder bar, at the same `k`. An nDCG of
0.47 here and 0.66 there are not "worse" and "better" versions of the
same measurement; they come from different IDCG denominators by
construction. **Only rankings within this table's own nine rows are
meaningful**, not a cross-section comparison of the raw numbers.

recall@5 is comparable in *direction* but not in *difficulty*: with 15-45
relevant citekeys instead of 1, hitting *something* in top-5 is
mechanically easier here, which is most of why every row's recall@5 is
higher in this table than in the section above's.

### What this measures, stated plainly

**BM25 still wins on nDCG@5** (0.4707, ahead of every other row), the
same qualitative finding as the section above, now checked against a
second, independently-constructed ground truth rather than resting on
one. That agreement is worth more than either number alone: two
different ways of asking "does BM25 find what a real session needed"
reach the same answer.

**SPECTER2 standalone has the best recall@5 (0.8854), and this reads
differently than the section above's SPECTER2 result.** There, SPECTER2
underperformed every dense drop-in. Here, at chapter-level relevance
with 15-45 correct answers per query, SPECTER2's paper-level
whole-document similarity is a good match for "is this chapter's general
topic represented among the top-5" -- exactly the granularity a
paper-to-paper model is built for, and exactly the granularity this
ground truth's coarseness rewards. Its nDCG@5 (0.3411) is still below
BM25's, so it is not finding the *right* paper first any better than
that -- it is finding *a* topically-relevant paper more reliably. The
two sections' SPECTER2 results are not in tension; they are answering
"is this a good match for this corpus's retrieval, at chunk granularity"
(no) and "is this a good match at chapter-topic granularity" (better
than expected) with the same model, honestly.

**Reranking is not uniformly helpful, and for one model it actively
hurts.** `all-MiniLM-L6-v2`'s dense+rerank row scores *worse* than
dense-only on both metrics (recall 0.8125 -> 0.7292, nDCG 0.3499 ->
0.3132) -- the cross-encoder's re-ordering of the pooled 50 hits made
this ground truth's outcome worse, not better, for this model.
`all-mpnet-base-v2` gains modestly (nDCG 0.3286 -> 0.3357); `multi-qa-
mpnet-base-dot-v1` gains more (0.2818 -> 0.2982) but stays the weakest
dense row either way. The section above found reranking "close to a wash"
for MiniLM and a real gain for the other two; this section finds an
actual regression for MiniLM. Read together: reranking's value is not a
fixed property of a model, it depends on what the first-pass pool
already contained for a *particular* query set, and a caller cannot
assume a cross-encoder is a free win without checking on their own
queries.

**The cascade is unremarkable here**, unlike the section above's
sharpest finding. At 0.8125/0.3235 it sits within the pack of dense rows
rather than being the single worst row -- the hard-pre-filter mechanism
the section above identified (a correct paper missing SPECTER2's top-50
costs more than the shortlist saves) still applies, but a 15-45-citekey
relevant set is far more forgiving of losing any *one* correct paper to
the pre-filter than a single-citekey relevant set is. This does not
contradict the section above; it is the same mechanism, diluted by a
coarser ground truth that has room to absorb it.

### What this does not measure

- **Per-query relevance finer than "this chapter's whole kept-citekey
  set."** `retrieval.md` genuinely does not log which citekeys a call
  returned, so there is no way to check, from these logs alone, whether
  a specific query's top-5 contained the citekey that query's own call
  was actually *for* -- only whether it contained something the chapter
  eventually kept. A finer signal would need instrumenting `log_retrieval`
  to record result citekeys going forward; nothing here does that
  retroactively.
- **`evidence`-mode queries.** Excluded by design (see above) -- a
  second, smaller comparison scoring those against the same chapter-level
  ground truth is possible from the same restored data and was not run.
- **A recommendation to change `EMBEDDING_MODEL`'s default, or to
  restructure `evidence.md`'s two coexisting formats.** Neither follows
  from this measurement.
- **A second corpus, or a second book.** Same limitation as every section
  above it.

### Reproducing

```bash
.venv-full/bin/python bench/bench_retrieval_live_logs.py \
    --tag <date>-retrieval-live-logs
```

Needs the restored 15-chapter book (dossiers included -- `evidence.md`/
`retrieval.md`, not just the drafts) and the same `enrich` group as the
section above. This run reused all three Chroma collections and the
SPECTER2 paper-vector cache Arm A and the section above already built;
a host with neither should budget the same first-run costs documented
there.

## 2026-08-21: how deep does this corpus divide, and what can say a paper is in two topics?

Two questions from #287's topic work, on the same 497-document corpus and
the same cached document vectors: how many topics the corpus divides into
at each clustering setting, and which mechanism can honestly report a
paper as belonging to more than one of them.

Scripts: `bench_topic_depth.py`, `bench_topic_membership.py`.
Raw output: `results/2026-08-21-topic-depth/depth.json`,
`results/2026-08-21-topic-membership/membership.json`.

### Depth: the hardcoded settings were a ceiling, not a default

Until 6.9.0 the clustering parameters were computed by a formula that
saturated at `n_docs >= 20` -- `min(15, n-1)`, `min(5, max(2, n-2))`,
`max(2, min(10, n//2))` -- so a 497-document corpus was clustered with
the values written for a 20-document one, and a 5000-document corpus
would have been too. It was written as a small-corpus *correctness* fix
(UMAP's spectral initialisation fails when `n_neighbors >= n_samples`)
and only ever scaled down.

| n_neighbors | n_components | min_cluster_size | min_samples | topics | outliers | median size | topics/doc |
|---|---|---|---|---|---|---|---|
| `15` | `5` | `10` | `-` | 5 | 12% | 34 | 1.15 |
| `15` | `5` | `5` | `-` | 29 | 30% | 9 | 1.97 |
| `15` | `5` | `3` | `-` | 51 | 26% | 6 | 1.78 |
| `10` | `5` | `10` | `-` | 16 | 28% | 21 | 1.70 |
| `10` | `5` | `5` | `-` | 30 | 27% | 12 | 1.98 |
| `10` | `5` | `3` | `-` | 51 | 18% | 7 | 1.59 |
| `10` | `5` | `3` | `2` | 76 | 17% | 4 | 1.64 |
| `5` | `5` | `5` | `3` | 46 | 12% | 8 | 1.63 |
| `5` | `5` | `3` | `2` | 83 | 9% | 5 | 1.37 |
| `5` | `10` | `3` | `2` | 83 | 9% | 5 | 1.56 |

**`min_cluster_size` is the dominant lever**, and the shipped default
moves from 10 to 3 with `min_samples = 2` (the `10 / 5 / 3 / 2` row: 76
topics).

**The outlier share falls as topics get finer** -- 28% at
`min_cluster_size = 10` against 17% at the new default and 9% at the
finest setting swept. That is the finding that makes the old values a
defect rather than a preference: the coarse setting was *both*
under-clustering and discarding more of the corpus. A reader expecting
the usual granularity/coverage trade-off should note it does not appear
in this range.

**The `15 / 5 / 10` row is unstable and should not be quoted.** It
reports 5 topics with a median size of 34 here; an earlier ad-hoc sweep
of the same setting on the same corpus gave 13 topics at 27% outliers.
Nothing in the script is random -- `random_state=42` throughout -- so the
difference is upstream: that sweep predated `content_text()`, which now
removes reference lists before embedding. The lesson is the one Asta's
survey states and this file has no other instance of: **a topic model
that looks settled at one setting can move a long way on a preprocessing
change**, and none of these numbers should be treated as properties of
the corpus alone. Stability across runs and settings is measured by
nothing here; see #300.

### Membership: only one mechanism agrees with the clustering it describes

`assignments` gives one topic per document because that is all
`fit_transform` returns. Five candidates for the many-to-many view, at 76
topics:

| mechanism | topics/doc | plural | top-share | agreement | is-top |
|---|---|---|---|---|---|
| `approximate_distribution` (BERTopic's own) | 35.45 | 94% | 0.03 | 100% | 95% |
| centroid cosine, centred, embedding space | 5.03 | 92% | **0.12** | 100% | 98% |
| centroid cosine, reduced space | 9.55 | 99% | 0.04 | 100% | 99% |
| Gaussian mixture over the reduced space | 1.00 | 0% | 1.00 | 0% | 0% |
| **HDBSCAN soft clustering (shipped)** | **1.64** | 25% | **0.58** | 100% | 98% |

**top-share** is the mean share of a document's total weight taken by its
strongest topic; the uniform baseline at 76 topics is **0.01**, and a
mechanism near it is not saying anything. `approximate_distribution`
(0.03) and the reduced-space centroid rule (0.04) are close to that
floor: they assign 35 and 10 topics per document at almost equal weight,
which is a dense matrix wearing the shape of an answer. The Gaussian
mixture fails the opposite way, returning hard assignments.

That leaves HDBSCAN's own soft clustering, shipped, and the centred
centroid rule -- **and the honest reading is that the shipped choice is
the more confident one, not the more useful one.** At 1.64 topics per
document with only 25% of papers plural, it under-reports the
many-to-many structure the corpus is known to have (637 of 642 papers
under 95 hand-made Zotero collections). The centred centroid rule reports
5.03 at 92% plural while staying an order of magnitude above the uniform
floor. Changing to it is #298.

### Two corrections this section exists to record

**The first version of `bench_topic_membership.py` scored the winning
mechanism at 1% agreement.** It indexed HDBSCAN's *cluster* ids with
BERTopic's *topic* ids, and BERTopic renumbers topics by size -- cluster 0
was topic 6 on this run. The script now recovers the mapping from the
documents, each of which carries both. A benchmark that silently compares
the wrong columns looks exactly like a real negative result.

**An earlier ad-hoc measurement put centroid agreement at 30-45%.** That
was taken at 7 topics on a seeded run and does not hold at 76, where
every non-degenerate mechanism agrees 100%. Agreement discriminates in
the first regime and not the second. Quote this table, not that figure.

### What this does not measure

- **Stability.** Nothing here runs the same setting twice, and the
  `15 / 5 / 10` discrepancy above shows the numbers move under changes
  elsewhere in the pipeline. Asta's survey calls repeated resampling and
  stability checking standard practice for exactly this reason (#300).
- **Whether the topics are any good.** Every figure is a shape statistic.
  No coherence score, no topic-diversity measure, and no human judging
  whether the topics are nameable -- which is the check that would have
  caught `werner kritzinger, fraunhofer austria` being a top-three topic.
- **A second corpus or host.** One corpus, one host, one embedding model
  (`all-mpnet-base-v2`), same limitation as every section above.


## 2026-08-21b: does a topic set reproduce, and what is a paper actually about?

Two follow-ups to the section above, on the same corpus: whether a
clustering setting is *stable*, and which mechanism should say a document
belongs to more than one topic. Scripts `bench_topic_depth.py --repeats`
and `bench_topic_membership.py`; raw output under
`results/2026-08-21-topic-stability/`.

### Stability: the old default was barely repeatable

`--repeats` refits each setting on 90% bootstrap resamples and scores
agreement with the full fit by adjusted Rand index over the
document-to-topic assignment. 1.0 is an identical partition, 0.0 is
chance. HDBSCAN is deterministic given identical input, so resampling
rather than re-running is what makes the number mean anything.

| n_neighbors | min_cluster_size | min_samples | topics | outliers | stability |
|---|---|---|---|---|---|
| 15 | 10 | -- | 5 | 12% | **0.14** |
| 15 | 5 | -- | 29 | 30% | 0.72 |
| 10 | 10 | -- | 16 | 28% | 0.26 |
| 10 | 3 | -- | 51 | 18% | 0.79 |
| 10 | 3 | 2 | 76 | 17% | 0.71 |
| 5 | 5 | 3 | 46 | 12% | 0.66 |
| **5** | **3** | **2** | **83** | **9%** | **0.80** |
| 5 (n_components 10) | 3 | 2 | 83 | 9% | 0.82 |

**The coarse settings are not merely coarse -- they are unstable.** The
values hardcoded until 6.9.0 (`15`/`10`) score **0.14**: their partition
of the corpus barely survives dropping a tenth of it. That is a third
independent argument against them, after the topic count and the outlier
share, and it is the one that no amount of reading their output would
have revealed. A five-topic answer looks decisive; this says it is close
to arbitrary.

`topic_neighbors` moves from 10 to 5 on this table, which is better on
all three axes at once: 83 topics against 76, 9% of the corpus discarded
against 17%, stability 0.80 against 0.71.

`n_components = 10` scores marginally better again (0.82) but is not
configurable, and one run's 0.02 is not enough to justify making it so.

### Membership: what a paper is about, versus where it landed

Five mechanisms at 76 topics. **top-share** is the mean share of a
document's weight taken by its strongest topic; the uniform baseline is
**0.01**, and a mechanism near it is saying nothing.

| mechanism | topics/doc | plural | top-share | agreement |
|---|---|---|---|---|
| `approximate_distribution` | 35.45 | 94% | 0.03 | 100% |
| **centroid cosine, centred (now shipped)** | **5.03** | **92%** | **0.12** | 100% |
| centroid cosine, reduced space | 9.55 | 99% | 0.04 | 100% |
| Gaussian mixture | 1.00 | 0% | 1.00 | 0% |
| HDBSCAN soft (shipped before #298) | 1.64 | 25% | 0.58 | 100% |

The shipped choice changed from the last row to the second. HDBSCAN soft
clustering is the most *confident* mechanism here and the least useful:
it answers "which density region does this point occupy", and for a core
point that is nearly binary. On a library where 637 of 642 papers carry
hand-made Zotero collection labels across 95 collections, reporting 1.64
topics per paper with 25% plural is describing a plural corpus as
singular.

In the shipped configuration -- ratio 0.5, cap 8 -- that becomes **4.64
topics per paper with 92% plural**, and 1,809 memberships the single
topic id discards. The cap moved from 3 to 8 because at 3 it, rather than
the similarity, was deciding: 387 of 497 documents sat at exactly 3.

### What this still does not measure

- **Whether the topics are any good.** Every figure here is a shape or
  agreement statistic. No coherence score, no topic-diversity measure,
  and no human judging whether the topics are nameable.
- **Stability across corpus states.** `--repeats` resamples one corpus at
  one moment. The 2026-08-21 section records a setting moving from 13
  topics to 5 when preprocessing changed upstream; nothing here would
  have caught that.
- **A second corpus or host.** One corpus, one host, one embedding model.

## 2026-08-16: retrieval quality with a ground truth no retrieval method built

The two sections above both score against citekeys that reached
`evidence.md` because a real drafting session's `retrieval.md` shows
only one retrieval tool in use -- `chitragupta.core.draft.retrieval.search()` (BM25). A
paper dense retrieval or SPECTER2 would have surfaced but BM25 never
did was never shown to a human to judge, so it can never be scored as a
hit in either section above, independent of how good a citation it
would have been. Discussion #43's own follow-up comment names this
exactly: *"a retriever that finds what BM25 missed scores no better
without new judgements."* Both sections above inherited that bias
uncorrected.

This section sidesteps it rather than correcting for it after the fact.
The query for each of 256 bib entries is *that entry's own
author-assigned `keywords` field* (`bibliography.bib`, read via
`chitragupta.core.corpus.bib_reader.read_library()` -- the project's one sanctioned bib
parser; `keywords` is absent from `content/ledger.sqlite`, dropped by
the same "per-host noise" exclusion `chitragupta/core/corpus/ledger.py` applies to
`abstract`). The correct answer is the entry itself. No retrieval
method's search history decided that -- the paper's own author did,
once, independent of BM25, dense retrieval, SPECTER2, and the cascade
alike.

### The ground truth

285 of 646 bib entries carry a non-empty `keywords` field. Restricted to
the 256 that also have parsed text (`parsed_path IS NOT NULL` in the
ledger): dense retrieval and SPECTER2 structurally cannot find an
unparsed entry regardless of query quality, so including one would only
ever penalize those rows for a reason unrelated to what this section
measures. A real example, unmodified: entry `richstein_characterizing_2024`'s
query is its own keyword string, `"archetypes, design, digital twin,
structural health monitoring, structural mechanics, taxonomy,
lifecycle"`; the correct answer is `richstein_characterizing_2024`
itself. `self_check()` asserts this exact pair against the real ledger
before anything expensive runs, and separately asserts a *known
excluded* entry (`kapteyn_toward_nodate-1` -- has keywords, has no
parsed text) does not leak into the ground truth, since that filter is
the one this section's fairness argument rests on.

**One deliberate difference from the two sections above, made for the
same fairness reason the ground truth itself was chosen for:** this
section's `specter2_row()` ranks over the *whole* 642-entry ledger, not
just the ground truth's own citekeys the way the two sections above's
standalone SPECTER2 row does. `_cascade_worker()`'s shortlist stage was
already full-corpus in both earlier sections -- unchanged here -- so the
only thing this fixes is the standalone row's own pool size, to match
what BM25 and the cascade already search. Every row in this table
answers "did you find it among everything."

### The comparison table

| row | recall@5 | nDCG@5 |
|---|---|---|
| BM25 (`chitragupta/core/draft/retrieval.py`) | **0.8047** | **0.7314** |
| dense-only: `all-MiniLM-L6-v2` | 0.6367 | 0.5186 |
| dense+rerank: `all-MiniLM-L6-v2` | 0.6406 | 0.5354 |
| dense-only: `all-mpnet-base-v2` | 0.6367 | 0.5069 |
| dense+rerank: `all-mpnet-base-v2` | 0.6641 | 0.5592 |
| dense-only: `multi-qa-mpnet-base-dot-v1` | 0.3359 | 0.2646 |
| dense+rerank: `multi-qa-mpnet-base-dot-v1` | 0.4375 | 0.3462 |
| SPECTER2 (adhoc_query + proximity, full corpus) | 0.5195 | 0.4201 |
| cascade: SPECTER2 shortlist(50) -> `all-mpnet-base-v2` +rerank | 0.7109 | 0.6037 |

All nine rows scored all 256 of 256 queries -- `n_missing` is 0
throughout `bench/results/2026-08-16-retrieval-keyword-selfretrieval/comparison.json`.
The cascade's winning dense+rerank model this run is `all-mpnet-base-v2`
again (nDCG 0.5592, ahead of the other two), the same winner the live-log
section found and a different one than the reconstructed-ground-truth
section's `multi-qa-mpnet-base-dot-v1`.

### What this measures, stated plainly

**BM25 wins outright, and this is the strongest evidence for it of the
three sections.** recall@5 0.8047 and nDCG@5 0.7314 are both the highest
of any row in any of the three retrieval-quality sections in this file --
against a ground truth built with no retrieval method's fingerprints on
it, at more than twice the sample size of either earlier section (256
against 48 or 96). Three independently-constructed ground truths --
reconstructed claims, live session logs, and now author keywords -- all
find the same winner. That agreement, not any single number, is the
finding.

**`multi-qa-mpnet-base-dot-v1` is the *worst* dense-only row here**
(recall 0.3359, nDCG 0.2646), a reversal from the
reconstructed-ground-truth section, where it was the *best* dense/rerank
combination. The likely reason is query shape, not corpus coverage: that
model is trained specifically for short-query-vs-long-passage retrieval
(`docs/CONFIG.md` names this explicitly), and a comma-joined keyword list
is neither a short natural question nor a passage -- it is closer to
what BM25's term-overlap scoring was built for than to anything either
dense objective was trained against. `all-mpnet-base-v2`, the
general-purpose model with no retrieval-specific training assumption
about query shape, is the strongest dense-only row here (0.5069) for
the same likely reason, read in reverse.

**The SPECTER2 cascade reverses from the worst row in both sections
above to the second-best row here, and this is the section's most
surprising result.** At 0.7109/0.6037 it beats every standalone
dense/rerank row and closes roughly two-thirds of the earlier
gap to BM25 (recall@5: 0.71 against BM25's 0.80, versus 0.44/0.38 in the
two sections above). The cascade's own code did not change between
sections -- `_cascade_worker()`'s shortlist was already full-corpus
before this section existed. What changed is the task: SPECTER2 is a
paper-level similarity model, and this section's ground truth is
literally "find the paper whose own topic these keywords describe" --
close to the question SPECTER2 was trained to answer, and closer than
either earlier section's "find the specific passage that supports this
claim/query" framing. Read together with the section above's finding
that a hard pre-filter's false negatives can cost more than the
shortlist saves: that mechanism has not gone away here (SPECTER2
standalone, at 0.5195/0.4201, is still well below BM25 and below the
cascade's own base model's reranked score), but the pre-filter is
choosing from a stronger starting ranking on a task SPECTER2 is
comparatively good at, so what it excludes costs less than what it
gets right. **This is a hypothesis, not something this run isolates
directly** -- nothing here separates "the pre-filter's ranking quality
improved" from "the base model's own dense/rerank result had more room
to be helped" as the dominant cause, and both are plausible from the
numbers alone.

**No change to `docs/CONFIG.md` or `EMBEDDING_MODEL`'s default follows
from this section either**, for the same reasons the two sections above
already give.

### What this does not measure

- **Why the cascade reverses here**, beyond the hypothesis above --
  isolating "better pre-filter ranking" from "more headroom in the base
  model's score" would need running the cascade at several shortlist
  sizes and reading where the curve bends, which this run does not do
  (the section above already names shortlist-size sweeping as untested).
- **The 285 - 256 = 29 keyword-bearing entries this section drops** for
  having no parsed text. Their existence is a real, separate finding
  about the corpus (not every well-catalogued entry has a readable PDF)
  that this section does not chase further.
- **Whether `keywords` fields are representative of what a real query
  looks like.** They are short, comma-joined technical phrases an author
  or a reference manager assigned -- closer to index terms than to
  anything a drafting session or a reader would type. That is exactly
  what makes them a fair, retrieval-method-independent ground truth; it
  does not make them a realistic query distribution, and this section's
  numbers should not be read as "how retrieval performs for a typical
  user", only as "which method finds a paper from its own declared
  topic terms."
- **A second corpus, or a second book.** Same limitation as every
  section above it.

### Reproducing

```bash
.venv-full/bin/python bench/bench_retrieval_keyword_selfretrieval.py \
    --tag <date>-retrieval-keyword-selfretrieval
```

Needs `bibliography.bib` (already required for anything in this
repository), the synced ledger, and the same `enrich` group and warm
Chroma/SPECTER2 caches as the two sections above. No book restore
needed -- this section's ground truth comes entirely from the
bibliography and the ledger, not from any drafted content.

## 2026-08-18b: what `--collection` (#195) buys a real drafting run -- the `Lifecycle` replication

A second run of the design in
`bench/results/2026-08-18-collection-scope/`, against a different shelf
and a different chapter. The first run used `DT Platforms` (28 items)
and a platforms chapter; this one uses **`Lifecycle` (19 items)** and a
chapter on digital twin life cycle considerations. Same genre skill
(`textbook-chapter-writer`), same reader, same eleven-section skeleton,
same ten pre-registered queries at `--k 15 --chars 500`, same corpus
snapshot of 642 items.

Pre-registration, hashes and measurements:
`bench/results/2026-08-18-collection-scope-lifecycle/`. Everything that
follows was fixed before either arm ran, except where the addendum in
that pre-registration says otherwise.

**Provenance note.** The first run's `bench_collection_scope.py` and its
`measurements.json` exist only as uncommitted files in the main working
tree, and its `preregistration.md` only in a third worktree; none of it
is in any commit. The script here is a **parameterised rewrite** of that
one (`--topic`, `--arm-f`, `--arm-c`, `--collection`, `--hashes`,
`--session`), not a second copy. If you are landing the first run's
files, reconcile against this rather than adding a duplicate.

### The two arms

| | Arm F | Arm C |
|---|---|---|
| Retrieval | whole corpus, 642 items | `--collection "Lifecycle"`, 19 items |
| Runs | **first** | second |
| Draft | `…-full-corpus.md` | `…-life-cycle-considerations.md` |

Arm F runs first deliberately. Both arms ran inline in one session with
no subagents, so the second arm re-sends the first arm's context on
every turn and is structurally more expensive whatever it does. Any Arm
C saving measured here is therefore a **lower bound**.

The `Lifecycle` shelf's size was taken through
`bib_collections.matches()`, not by tallying exact path strings:
matching is prefix-by-segment, so a subcollection would fold into the
denominator. There are none; 19 is both counts.

### What the filter does not change: the payload

| | Arm F | Arm C |
|---|---|---|
| Queries logged | 10 | 10 |
| Retrieval payload | 73,837 chars | 73,765 chars |

**A 0.1 % difference, and that is the expected result rather than a null
one.** At a fixed `--k` the filter still returns `k` results; they are
just drawn from a smaller pool. `--collection` changes *which* papers
arrive in the drafting context, not how many characters do. Anyone
hoping the flag will cut retrieval cost at fixed `k` should stop here.
The first run measured the same thing (73,657 vs 73,848), so this is now
replicated.

### What the filter does change: selection

| | Arm F | Arm C |
|---|---|---|
| Distinct citekeys surfaced | 102 | 17 |
| Cited | 21 | 13 |
| **Selection ratio** | **0.206** | **0.765** |
| **Rejection ratio** | **0.794** | **0.235** |
| Shelf coverage | -- | 17/19 = 0.895 |

Arm F read and discarded 81 papers to keep 21. Arm C discarded 4 to keep
13. That is the feature working: the human's curation did the first
filtering pass, and the drafting run did not have to pay for it again in
judgement.

**Two cautions, both pre-registered.** Arm C's surfaced count is capped
at 19 by construction, so the ratios are comparable and the raw counts
are not. And at 19 items with `--k 15`, two queries very nearly exhaust
the shelf -- 89.5 % of it was surfaced -- so Arm C's denominator is close
to fixed while Arm F's kept growing per query. The gap is real; its
*size* is partly an artefact of a small shelf, and it was larger in this
run (0.206 → 0.765) than in the 28-item one (0.114 → 0.650) in the
direction that shelf size predicts.

### Index cost: none, and now demonstrated rather than asserted

`content/retrieval_index.json` and `content/ledger.sqlite` were md5'd at
three checkpoints -- before Arm F, between the arms, after Arm C:

| | before Arm F | between arms | after Arm C |
|---|---|---|---|
| index md5 | `1f83e471…` | `1f83e471…` | `1f83e471…` |
| ledger md5 | `d8b244c7…` | `d8b244c7…` | `d8b244c7…` |

Byte-identical throughout, at 14,134,003 bytes. `search()` scores
corpus-wide and filters the ranking, so the cache is shared by
construction and the collection-filtered arm never rebuilds it. **The
filter's index cost is zero.** The same three hashes also establish the
precondition for the replay below -- an unmoved ledger -- which the first
run could only assert.

### The papers, both ways

**Cited by both arms (4):** `kamburjan_declarative_2024`,
`noauthor_digital_2023`, `picone_harmonizing_2025`,
`tekinerdogan_systems_2020`.

**Surfaced by both (9):** the four above plus their duplicate keys, and
`liu_review_2021`, `michael_model-driven_2025`, `shangguan_triple_2022`.

Only 4 of the 30 distinct papers cited across the two arms are common to
both. The two chapters are grounded in substantially different
literature despite an identical brief and identical queries.

**What the shelf cost Arm C.** Eleven of Arm F's citations are papers
the shelf does not contain, and their absence is visible in the draft:
`anwer_developing_2025` (BOL/MOL/EOL -- Arm C has no product-life-cycle
vocabulary at all), `fitzgerald_digital_2024-1` (ISO 15288 retirement),
`honcak_mbse_2024` (a DT V-model spanning conception to
decommissioning), `grieves_digital_2017`, `milligan_infrastructure_nodate`
and `shao_use_2021` (commissioning), `pfeiffer_modeling_2024`,
`human_design_2023`, `mertens_continuous_2024` and `lehner_towards_2021`
(evolution), `thelen_comprehensive_2022-1` (retirement as an
optimisation).

**What the shelf bought Arm C.** Eight papers Arm F's whole-corpus
queries never surfaced at all: `michael_model-driven_2025`'s two-track
life-cycle figure and its bounded-purpose twin -- the single best source
either arm found for this chapter's central claim --
`frasheri_addressing_2023`, `lugaresi_digital_2025`,
`dittler_agent-based_2022`, `lu_evoclinical_2023`, `xu_pretrain_2024`,
plus two off-topic ones (`liu_novel_2019`, `xu_traversing_2023`).

That is the finding worth carrying forward. **The curated shelf is not a
subset of what the whole-corpus search finds.** BM25 over 642 items
buried papers that BM25 over 19 items ranked first, because a small pool
promotes documents that a large pool's competition suppresses. The two
arms are not "thorough" versus "cheap"; they surface genuinely different
material, and each misses something the other finds.

### Tokens

Opus 5 throughout -- **no mid-arm `/model` switch**, checked per window
against the transcript rather than assumed. This is the confound that
made the first run's arm-level totals uninterpretable, and it is absent
here.

| Window | Turns | Output tokens | Input tokens |
|---|---|---|---|
| Setup (orientation + pre-registration, shared) | 36 | 22,738 | 2,407,689 |
| Arm F -- retrieval + first draft | 18 | 31,257 | 2,593,402 |
| Arm F -- rewrite + pipeline (**quarantined**) | 19 | 40,816 | 4,085,555 |
| Arm F -- total | 36 | 71,820 | 6,499,160 |
| Arm C -- retrieval + draft + pipeline | 12 | 30,205 | 3,374,722 |

**Arm F's total is not comparable to Arm C's, and is not offered as
such.** A steering change arrived mid-run (the book supplied as a
reference could no longer be used as a content source), and Arm F paid
for a complete rewrite that Arm C never paid, because Arm C was drafted
once against the corrected brief. That window is quarantined, exactly as
extra queries are reported separately rather than folded into the
pre-registered ten.

The closest honest comparison is the first Arm F window against Arm C's:
**18 turns and 31,257 output tokens for retrieval plus one draft, versus
12 turns and 30,205 output tokens for retrieval plus one draft plus the
whole closing pipeline** -- gate, references, three renders, style check
and verbatim scan. Arm C did more, wrote more (9,742 words against
9,055), and did it in a third fewer turns, while carrying Arm F's entire
context.

Normalised by words actually drafted, **Arm F spent 3,569 output tokens
per 1,000 words against Arm C's 3,101.**

Arm F's denominator is 20,123 words, and it is worth showing because it
is easy to get wrong. Arm F emitted sections 1--6 **three** times -- the
original, a version rewritten under the first and stricter reading of
the steering, and the final one -- and sections 7--11 once, patched in
place afterwards rather than re-emitted. So the count is 5,421 (first
sections 1--6) + 3,634 (sections 7--11) + 5,534 (the discarded rewrite,
**estimated** from the final pass, which is parallel in structure and
the only recoverable proxy -- that text was overwritten in place) +
5,534 (final sections 1--6). Summing the two *assemblies* instead would
double-count sections 7--11.

One caveat on the figure itself: neither window is pure drafting output.
Both include gate, references, three renders, style and verbatim work.
This is therefore an upper bound on what drafting 1,000 words costs, not
a clean measure of it -- the turn-and-output comparison above carries the
finding with less to qualify.

Input tokens are dominated by cache reads of the other arm's context and
are not a fair arm-to-arm comparison in either direction.

### Verbatim overlap

`python -m chitragupta.review verbatim scan --json`, same tiers both times.
**All three tiers ran, including the embedding tier** -- the first run
could not run it, so this is strictly better evidence.

| | Arm F | Arm C |
|---|---|---|
| Findings | 37 | 31 |
| exact / skip-gram / embedding | 19 / 8 / 10 | 15 / 3 / 13 |
| Longest run | 40 words | 69 words |
| Tiers not run | none | none |

Neither arm is clean, and neither result is alarming on inspection: most
are close paraphrase of a source the sentence cites by name in the same
clause. Not all -- `barbie_toward_2024` matches in both arms and is cited
by neither, which is a stock-phrase collision rather than reuse, and is
the kind of finding that shows why a scan is a review aid and not a
verdict. They are nonetheless real findings and both
drafts would benefit from an `overlap-reviser` pass; a clean scan would
not have been a clean bill of health either.

The tier mix differs in a way worth noting. Arm C's findings skew to the
embedding tier and include a 69-word run, against Arm F's 40 -- Arm C
tracked its smaller source set more closely, which is what a narrow
shelf and repeated exposure to the same fifteen documents would predict.

### Draft-vs-draft overlap -- the confound, measured

Reported as a clearly-labelled extra, because the plain reading of
"overlap in both cases" is each arm against the corpus, above.

Between the two drafts: **6,176 shared 8-word runs, Jaccard 0.483, and a
longest shared run of 487 words.**

The 487-word run is not boilerplate and it is not concealed reuse: it is
**section 7's whole-of-life cost arithmetic together with the exercise
solutions that complete it** -- engineer-day tables, a break-even
derivation and its worked answer. None of that content depends on the
corpus, so neither arm had any reason to invent a second version of it,
and both were written by one session to one pre-registered skeleton.

Read the other way, a high Jaccard is the experiment's control working
rather than leaking. The skeleton, reader, word budget and queries were
pre-registered as identical, so the *only* thing that should differ
between the two chapters is the citation-grounded material -- and heavy
overlap in the arithmetic, tables and exercises is exactly what that
design predicts. The material that does differ is precisely the material
the retrieval arm touched.

**This number says nothing about the collection filter.** It says that
two chapters written to one skeleton in one session are not independent
documents, and it is the reason the corpus-facing scans above, not this,
are the headline. Two independent sessions would be needed to measure
draft-to-draft similarity attributable to the retrieval arm, and that
experiment was not run.

### What replicated, and what is new

Replicated from the 28-item run:

- Retrieval payload is unchanged by the filter (0.1 % here, 0.3 % there).
- Index cost is zero -- now shown by three hashes rather than one.
- Selection ratio rises sharply under the filter (0.11 → 0.65 there,
  0.21 → 0.76 here).
- Shelf saturation: coverage 71 % there, 89 % here, with the smaller
  shelf saturating harder as predicted.

New here:

- **A word budget and a per-1k-words normalisation**, which the first run
  lacked -- without it "fewer output tokens" cannot be told apart from
  "shorter chapter".
- **A clean token comparison with the model held fixed**, which the
  first run could not offer.
- **The embedding tier ran**, so the overlap numbers cover restatement
  and not only verbatim reuse.
- **The asymmetry finding**: the curated shelf surfaced 8 papers the
  whole-corpus arm never saw. Curation is not only a filter; it is a
  re-ranking that promotes material a larger pool suppresses.

### What this section does not measure

- **A large collection.** 19 items saturates hard. A shelf in the
  hundreds would show a smaller selection-ratio gap.
- **Whether either chapter is *better*.** This measures retrieval and
  citation behaviour, not prose quality or teaching effectiveness. The
  shelf demonstrably cost Arm C the end-of-life literature and
  demonstrably bought it the two-clock figure; which trade a reader
  prefers is not a number here.
- **Independent arms.** One session, one skeleton -- see the
  draft-vs-draft figure above.
- **An Arm F that was drafted once.** The rewrite is quarantined rather
  than absent, and a clean single-draft Arm F would be a better control.
- **Generalisation.** Two collections, two chapters, one corpus
  snapshot, one host.
- **Per-section adherence to the word budget.** The budget was
  pre-registered per section and only the *totals* were checked against
  it. Both chapters came in short of the 10,000-word target -- Arm F at
  9,168 and Arm C at 9,742 -- and no section-by-section comparison was
  made.
- **Independent figures.** Both drafts `\input` the same two figure
  files from the shared topic directory, so revising a figure for one
  arm silently changes the other arm's render.

### Reproducing

```bash
python bench/bench_collection_scope.py \
    --topic book-chapters/digital-twin-life-cycle-considerations \
    --arm-f digital-twin-life-cycle-considerations-full-corpus \
    --arm-c digital-twin-life-cycle-considerations \
    --collection Lifecycle \
    --preregistration bench/results/2026-08-18-collection-scope-lifecycle/preregistration.md \
    --hashes bench/results/2026-08-18-collection-scope-lifecycle/hashes.jsonl \
    --session ~/.claude/projects/<slug>/<session-id>.jsonl \
    --steering-at 2026-08-18T20:53:33.949Z \
    --arm-f-discarded-words 9055 \
    --out bench/results/2026-08-18-collection-scope-lifecycle/measurements.json
```

Stdlib only, no venv, no lock -- reads `content/ledger.sqlite` and
`content/retrieval_index.json` read-only and replays each dossier's own
logged queries through `chitragupta.core.draft.retrieval.search()`. `--session` and
`--steering-at` are optional; omit them and every non-token figure still
reproduces. The replay reproduces identically only while the ledger is
unmoved, which `--hashes` now checks and reports as `replay_sound`
rather than leaving to the reader.

## 2026-08-19: the same `--collection` question, with the arms actually isolated

The run above (`2026-08-18b`) wrote both arms **inline in one agent
session**, and its own draft-vs-draft figure convicted it: Jaccard
**0.483**, longest shared run **487 words**. I reported that as "the
control working". That was too generous. A 487-word contiguous shared
passage is contamination whatever the skeleton says, and two of the six
measurements — tokens and draft-vs-draft overlap — were measuring the
session rather than the retrieval scope.

This run fixes the process. Each arm is written by a **separate subagent
with an empty context window**, given the task specification and its own
retrieval scope and *nothing else*: no scope statement, no section
skeleton, no query list, no prose, and no knowledge that the other arm
exists. The two were dispatched **in parallel**.

Pre-registration, predictions, hashes, run notes and measurements:
`bench/results/2026-08-19-collection-scope-lifecycle-isolated/`.

### What had to be given up to get isolation

The previous run pre-registered a shared section skeleton and a shared
ten-query list, so the arms differed in exactly one variable. **That is
impossible here**, because handing both agents a skeleton and a query
list is precisely the context being eliminated. Each agent therefore
formulated its own queries — Arm F issued 14, Arm C 9 — and derived its
own structure.

So the two runs measure different things, and both are worth having:

- **2026-08-18b** — what the filter does to retrieval, holding the
  drafting plan constant. One variable, polluted process.
- **2026-08-19** — what the filter does to a *real drafting run*, plan
  included. Honest process, more than one variable.

**Retrieval payload totals are consequently not comparable in this run**
and must be read per query.

### The five pre-registered predictions, scored

| # | Prediction | Outcome |
|---|---|---|
| 1 | Draft-vs-draft Jaccard falls well below 0.483 | **Confirmed.** 0.483 → **0.0006**; longest shared run 487 → **17 words** |
| 2 | Payload stays near-parity *per query* | **Confirmed.** 7,400 chars/query (F) vs 7,375 (C) |
| 3 | Index cost stays zero | **Confirmed.** Three identical hashes, `replay_sound: true` |
| 4 | Arm C's selection ratio stays far above Arm F's | **Confirmed.** 0.305 vs 0.889 |
| 5 | Arm C surfaces papers Arm F does not | **Confirmed, and strengthened.** 10 papers, found with *different* queries than the run that first showed 8 |

Prediction 1 is the one that mattered: **the pollution was real, and it
was the session, not the design.** Two agents writing to no shared
skeleton produced essentially disjoint prose — 16 shared 8-grams out of
~11,600 and ~13,800.

### The numbers

| | Arm F (whole corpus) | Arm C (`Lifecycle`) |
|---|---|---|
| Queries issued | 14 | 9 |
| Retrieval payload | 103,603 chars | 66,372 chars |
| Payload per query | 7,400 | 7,375 |
| Words drafted | 11,529 | 13,558 |
| Distinct citekeys surfaced | 154 | 18 |
| Cited | 47 | 16 |
| **Selection / rejection** | **0.305 / 0.695** | **0.889 / 0.111** |
| Shelf coverage | — | 18/19 = 0.947 |
| Turns | 101 | 102 |
| Output tokens | 41,573 | 55,985 |
| Output tokens / 1k words | 3,606 | **4,129** |
| Verbatim findings | 21 (all embedding) | 19 (all embedding) |
| Longest verbatim run | 50 words | 62 words |
| Tiers not run | none | none |

**The token result reverses.** In the inline run Arm C looked cheaper
per 1,000 words (3,101 vs 3,569). With isolated pools it is **dearer**
(4,129 vs 3,606). The inline figure was an artefact: the collection arm
ran second and had the whole-corpus arm's finished chapter in context to
adapt from. Removing that removes the saving. **On this evidence
`--collection` does not reduce drafting cost — it changes what the
draft is made of.**

**Only 2 papers are cited by both arms** (`frasheri_addressing_2023`,
`kamburjan_declarative_2024`), out of 61 distinct papers cited across
the two. With independent queries the two chapters are grounded in
almost entirely disjoint literature.

**The asymmetry finding replicates under harder conditions.** Ten papers
Arm C surfaced were never surfaced by Arm F — and this time the two arms
did not even share a query list, so the effect is not an artefact of one
set of query strings. BM25 over 642 items buries what BM25 over 19 items
ranks first.

**Arm C exhausted its shelf.** 18 of 19 items surfaced, 16 of them
cited — the agent's own report says it cited "every distinct work in the
collection". At that point the selection ratio is measuring shelf size,
not judgement, and the honest reading is that a 19-item shelf is too
small for `--k 15` to discriminate at all.

### Two measurement bugs found by running this

**1. `docs/TOKENS.md`'s dedup recipe undercounts subagent transcripts by
5x.** The documented recipe dedups on `requestId` and keeps the first
entry. Streaming writes several entries per request and their `usage`
objects are *partial* — only the last is final. Measured on Arm F's
transcript: 219 usage entries over 101 request ids, 70 with more than
one entry, of which **26 genuinely differ**; first-per-id summed to
8,259 output tokens against a true **41,573**.

The fix is to take the **maximum** per request id, which is safe because
every usage field is monotonic within a request. `_pool_usage` now does
this.

Scope of the damage, checked rather than assumed: the **main session**
transcript has 132 duplicated request ids but **zero** where the entries
differ, so first-per-id and max-per-id agree exactly and every figure in
the `2026-08-18b` section above is unaffected. The bug bites subagent
transcripts only — which no previous benchmark here had reason to read.

**2. A subagent's self-reported metrics drift from its own artefact.**
Arm F reported "54 distinct citekeys cited" and listed them. The draft
contains **47**. Seven listed keys (`fitzgerald_engineering_2024-1`,
`larsen_engineering_2024`, `lim_state---art_2020`,
`semeraro_digital_2021`, `shao_analysis_2023`, `shao_use_2021`,
`thelen_comprehensive_2022`) appear nowhere in it — all real ledger keys,
presumably dropped during the agent's four trimming passes without the
tally being updated.

Nothing unsound reached the draft: the gate reads the file, not the
summary, and passed on the real 47 keys and 76 instances. But **no
figure in this section is taken from an agent's report**; every one is
recomputed from disk. Any benchmark that trusts a drafting agent's own
count is measuring the agent's bookkeeping.

### A third finding, about the environment rather than the feature

`/workspace` sits at `b4b5cb0e`; this worktree at `12e6f367`, which
carries #247 and rewrites the figure contract. The two implement
**different** contracts, and the documented marker-only form silently
drops every figure under the older one — exit 0, no warning:

| Draft form | b4b5cb0e | 12e6f367 (#247) |
|---|---|---|
| Marker only + `.tex`/`.txt` (**documented**) | `\input`=0, ASCII=0 — **dropped** | `\input`=1, ASCII=1 |
| Marker + inline fence (pre-#247) | `\input`=1, ASCII=1 | `\input`=1, ASCII=**2** — duplicated |

Both arms ran under `b4b5cb0e` and both hit it; both worked around it by
inlining fences, which is why their drafts now satisfy the *old*
contract and would double-render under #247. The `2026-08-18b` drafts,
and the `digital-twin-platforms` drafts before them, were marker-only and
therefore **rendered without their figures entirely.** Not filed as an
issue: the newer contract is correct, the stale checkout is the fault.
The live hazard worth filing separately is that #247 does not warn about
the form it replaced.

### What this section does not measure

- **One variable.** Queries and structure both vary. See above.
- **Run-to-run variance.** One agent per arm, one run each. Nothing here
  separates the arm effect from ordinary variation in agent behaviour; a
  repeated arm would be needed and was not run.
- **A shelf large enough to discriminate.** 19 items, 94.7 % surfaced.
- **Chapter quality.** Both are long (11.5k and 13.6k words against a
  10k target) and neither has been read for teaching merit.
- **Equal pipeline conditions.** Both arms ran under the stale checkout,
  so the figure mechanics above apply to both — but that was luck, not
  control.

### Reproducing

```bash
python bench/bench_collection_scope.py \
    --topic book-chapters/digital-twin-life-cycle-considerations \
    --arm-f digital-twin-life-cycle-considerations-full-corpus \
    --arm-c digital-twin-life-cycle-considerations \
    --collection Lifecycle \
    --hashes bench/results/2026-08-19-collection-scope-lifecycle-isolated/hashes.jsonl \
    --arm-f-session <session>/subagents/agent-<f-id>.jsonl \
    --arm-c-session <session>/subagents/agent-<c-id>.jsonl \
    --out bench/results/2026-08-19-collection-scope-lifecycle-isolated/measurements.json
```

`--arm-f-session`/`--arm-c-session` are the isolated-arm form: one
transcript per agent, no windowing, no quarantine, no ordering caveat.

## 2026-08-19b: three conditions — scope narrow, search wide, or narrow then widen

The two runs above ask a binary question: search the whole library, or
search one curated shelf. Real practice has a third option that neither
measured — **scope narrow to draft, then widen deliberately once** — and
it is the option the tooling actually recommends, since `corpus-reviser`
exists precisely to re-search everything for a draft that already exists.

So the collection-scoped chapter was copied to a third file and put
through a whole-corpus revision pass with `corpus-reviser`, in its own
isolated agent, with the two earlier chapters declared off-limits. They
were verified byte-identical afterwards (11,529 and 13,558 words, 47 and
16 citekeys — matching the recorded measurements exactly).

Measurements: `bench/results/2026-08-19-collection-scope-lifecycle-isolated/measurements.json`.

### The three conditions

| | drafted against the whole corpus | drafted against the `Lifecycle` shelf | shelf-drafted, then revised against the whole corpus |
|---|---|---|---|
| Words | 11,529 | 13,558 | 14,114 |
| `search` calls | 14 | 9 | 23 (9 inherited + 14 in the pass) |
| `evidence` calls | 0 | 0 | 10 |
| Retrieval payload | 103,603 | 66,372 | 185,600 |
| Distinct citekeys surfaced | 154 | 18 | 152 |
| Cited | 47 | 16 | 24 |
| **Selection / rejection** | **0.31 / 0.69** | **0.89 / 0.11** | **0.16 / 0.84** |
| Turns | 101 | 102 | 65 |
| Output tokens | 41,573 | 55,985 | **9,689** |
| Verbatim findings | 21 (all embedding) | 19 (all embedding) | 19 (all embedding) |
| Tiers not run | none | none | none |

### What the revision pass actually did

It changed **9 citations out of 16**, and the direction is the
interesting part.

**Added 9.** Six of them — `anwer_developing_2025`,
`thelen_comprehensive_2022-1`, `niederer_scaling_2021`,
`zampetti_continuous_2023`, `alcaraz_digital_2022`,
`beaumont_towards_2025` — are papers the **whole-corpus draft also found
independently**. The widening pass rediscovered, on its own queries,
two-thirds of what the shelf had been hiding. Three more
(`alskaif_evolution_2025`, `perno_implementation_2022`,
`semeraro_digital_2021`) were found by *neither* of the first two
chapters.

**Dropped 1**, and it is the right one. `noauthor_digital_2023` is an
author-less `@misc` whose bibliography entry carries the corpus owner's
own note: *"potentially low quality non-peer reviewed. Find better
references."* Both earlier chapters leaned on it for the same
188-paper phase-distribution claim. The revision cut the claim rather
than re-homing it, and replaced the underlying point with two
peer-reviewed sources. Nothing in the pipeline flagged that paper —
`annote` is not read by the gate — so this was the reviser's judgement,
not a check firing.

It also corrected two **scope justifications** rather than the scope
itself: the draft had excluded security and standards on the grounds
that "the sources barely touch" them, which the wider corpus shows to be
false. The exclusions stayed — that would have been a scope change the
task forbade — but they now read as editorial choice rather than as a
claim about the literature. That distinction is the kind of thing only a
whole-corpus pass can surface, because the scoped draft had no way to
know it was wrong.

### Source convergence without prose convergence

Pairwise draft overlap, shared 8-word runs:

| Pair | Jaccard | Longest shared run |
|---|---|---|
| whole-corpus vs shelf-scoped | 0.0006 | 17 words |
| whole-corpus vs shelf-then-revised | 0.0006 | 17 words |
| shelf-scoped vs shelf-then-revised | 0.934 | 8,615 words |

The third row is high **by construction** — that draft is a copy of the
second that was then edited, so the figure measures how much the revision
changed (about 7 % of the text), not independence.

The first two rows are the finding. **The revision moved the draft's
sources toward the whole-corpus chapter without moving its prose at all**
— identical 0.0006 before and after. Six shared citations were added and
the shared wording did not budge. Retrieval scope determines what a
chapter is grounded in; it does not determine what a chapter says. Two
agents given the same sources still write different documents, and the
benchmark can only see the first half of that.

### Cost

The revision pass cost **9,689 output tokens over 65 turns** — 17 % of
what drafting the scoped chapter cost, and 23 % of the whole-corpus
chapter — to recover six of the shelf's nine misses and drop the weakest
source in the draft. As a repair, that is cheap.

As a *strategy* it is not, and the total says so plainly: scoped drafting
plus revision is 65,674 output tokens against 41,573 for drafting against
the whole corpus once. **Narrow-then-widen costs about 58 % more output
than simply searching wide from the start.** It buys a different
artefact — three sources neither other chapter found, and a
deliberately-recorded scope justification — not a cheaper one.

The retrieval payload tells the same story from the other side: 185,600
characters across the scoped draft and its revision, against 103,603 for
the whole-corpus draft. Scoping saves payload only until you widen; then
you pay for the shelf and the library both.

### The selection ratio inverts, and it is not a regression

0.89 → 0.16 looks alarming and is an artefact of the denominator.

The scoped draft cited 16 of the 18 papers it saw because a 19-item shelf
with `--k 15` shows you nearly everything it has. After widening, the
same draft has seen 152 distinct papers and cites 24 of them. Nothing got
worse: the numerator went **up** (16 → 24) while the denominator went up
nine-fold.

This is the clearest evidence in these three runs that **selection ratio
measures pool size, not judgement**, and should never be read as a
quality score on its own. It is only interpretable against a fixed pool.

### Method note: the log cannot tell you what it was scoped to

The revised draft's `retrieval.md` holds 23 `search` rows: 9 inherited
from the scoped draft and 14 from the widening pass. **Nothing in the log
distinguishes them** — it records the query, the `--k` and the payload
size, but not the collection (#254). Replaying it correctly needed the
split supplied from outside, as `--arm-r-inherited-scoped-rows 9`, on the
strength of knowing how the file was made.

That is provenance standing in for a missing column, and it only worked
here because this run created the copy itself. For any draft whose
history someone else made, the scope of its past retrieval is
unrecoverable. #254 is the fix.

### What this section does not measure

- **Whether the revised chapter is better.** It is better *sourced* — nine
  citation changes, all defensible on inspection. Nobody has read the
  three chapters for teaching quality, and the revised one is now 14,114
  words against a 10,000-word target, which is the worst overshoot of the
  three.
- **A second revision pass.** Diminishing returns are untested.
- **Revision of the whole-corpus draft.** The fourth cell of the design —
  wide-drafted then re-revised — was not run, so "the revision found six
  of the misses" is not separable from "a second pass finds more
  regardless of the first pass's scope".
- **Run-to-run variance.** One agent per condition, one run each.

## 2026-08-26: where a cross-encoder rerank sits, relative to the per-citekey cap

Planning input for #380 (roadmap B4), run before any of that issue's code
was designed. #380 says the interesting part is not the library call but
**where the rerank sits**: over-fetch, then rerank, then cap per citekey,
then truncate to `k` -- because reranking after the cap orders a list
whose composition the bi-encoder already decided. This section measures
whether that distinction is observable on real queries, and what
reranking buys at the shipped pipeline's own shape.

### Why the existing rows could not answer this

[The 2026-08-16 sections above](#2026-08-16-retrieval-and-reranking-against-real-drafting-judgments)
already score "a dense drop-in, alone and reranked", and they are not
being re-run or contradicted here. They cannot settle #380's question,
for a reason worth stating before anyone quotes them at it: those rows
pool 50 chunks, rerank, then `collapse_to_citekeys(...)[:5]`. Collapsing
the whole pool to distinct papers **is** a per-citekey cap of 1, applied
*after* the rerank, over a pool 2.5x deeper than the shipped one. The
shipped `embed_index.search()` returns **chunks**, caps at
`embed_max_passages_per_source` (3), and over-fetches `k * 4` = 20. A cap
of 1 over 50 and a cap of 3 over 20 can disagree about which document
survives, which is exactly what #380 asks about.

### The arms

`bench/bench_rerank_position.py`, five arms over one query set:

| Arm | Order |
| --- | --- |
| 1 dense-shipped | pool -> cap -> truncate (`embed_index.search()` today) |
| 2 dense +rerank **before** cap | pool -> rerank -> cap -> truncate (**#380's stated order**) |
| 3 dense +rerank **after** cap | pool -> cap -> truncate -> rerank (the order #380 rejects) |
| 4 bm25-shipped | `retrieval.search(k)` -- what the genre skills actually call |
| 5 bm25 over-fetch +rerank | `retrieval.search(k*4)` -> rerank -> `k` |

Arm 5 is the row the 2026-08-16 section's own "What this does not
measure" names as missing -- *"whether reranking BM25's own top-K would
beat everything in this table is a real, untested combination"*.

`cap_and_truncate` is `embed_index.search()`'s cap loop lifted out
verbatim, so the three dense arms differ *only* in where `rerank` is
applied; `assert_replication_matches_shipped` asserts on real queries
that arm 1 reproduces `embed_index.search()` exactly, so no arm can
quietly measure a reimplementation that drifted.

### The ground truth, and why this one

`bench_retrieval_keyword_selfretrieval.py`'s 256 pairs, imported rather
than rebuilt: query = a bib entry's own author-assigned `keywords`,
correct answer = that entry itself. Chosen over the 48-pair drafting
ground truth because it needs only `bibliography.bib` and the synced
ledger -- no restored book, no rejoin -- and because no retrieval method
built it. Host and corpus as the sections above: 642 ledger items, 497
parsed, `content/chroma/` at 40,741 chunks,
`sentence-transformers/all-mpnet-base-v2`, `k` = 5, cap = 3, reranker
`cross-encoder/ms-marco-MiniLM-L6-v2`.

### The table

| row | n | recall@3 | recall@5 | nDCG@5 | distinct@5 |
|---|---|---|---|---|---|
| 1 dense-shipped (pool -> cap -> k) | 256 | 0.5039 | 0.6094 | 0.4949 | 3.590 |
| 2 dense +rerank **before** cap (#380) | 256 | **0.5430** | 0.6094 | **0.5281** | 3.574 |
| 3 dense +rerank **after** cap | 256 | 0.5273 | 0.6094 | 0.4962 | 3.590 |
| 4 bm25-shipped (`retrieval.search`) | 256 | **0.7695** | **0.8047** | **0.7321** | **5.000** |
| 5 bm25 over-fetch +rerank -> k | 256 | 0.7500 | 0.7930 | 0.6886 | 5.000 |

`recall@3` and `distinct@5` are here because they, not `recall@5`, are
what #380's motivating claim is about -- "better-ordered passages mean
fewer passages are needed", and "fewer passages per source is what makes
multi-source units reachable". No existing row measures either.

### Is the cap position observable at all? Yes, and strongly

Arm 2 against arm 3: **217 of 256 queries (84.8%) return a different set
of papers**, and a further 20 differ only in order. So #380's concern is
not theoretical on this corpus -- moving the rerank across the cap
changes *which documents* survive on five queries in six.

**Arm 2 is also the better of the two orders**, which is the first thing
here that supports the issue as written: nDCG@5 0.5281 against 0.4962,
recall@3 139/256 against 135/256. The order #380 specifies is the one to
build, and now for a measured reason rather than only an argued one.

### But the churn is a wash for finding the right paper

Arm 1 against arm 2 is the same 217/256 set churn -- and **recall@5 is
bit-identical at 156/256**. The reason is not that the benchmark cannot
see the effect; it is that the effect cancels. The correct paper is
**lost 20 times and gained 20 times**. Reranking is genuinely swapping
right answers out and in, in equal number.

That distinction was worth spending a second run on, because an
unchanged recall beside an 85% set change has two readings that lead to
opposite plans -- the swaps traded evenly, or the churn never touched
the answer -- and only one of them is a finding. The pool-rank profile
confirms the metric has room to see it: the correct paper sits at
**median rank 2** in the 20-chunk pool, at rank 1 for only 92 of 256, in
the top 3 for 141, beyond rank 5 for 24, and **absent from the pool
entirely for 69 (27%)**. It is not a benchmark whose answer is always at
rank 1.

Where reranking does pay is shallower in the list: **recall@3 rises from
129/256 to 139/256, ten queries.** That is the one place "fewer passages
are needed" gets support, and it is modest.

The 27% absent figure sets a ceiling worth recording separately: dense
retrieval's best possible recall@5 here is 187/256 (0.7305) no matter
what reranks it, because the other 69 answers never enter the pool. The
shipped arm reaches 156. A deeper `_OVERFETCH_MULTIPLIER` is a different
lever than a reranker, and this section does not test it.

### `distinct@5` does not move, and that is the clearest result

3.590 -> 3.574 is **four slots across 256 queries**. Zero, not "slightly
worse".

It is worth seeing why this is structural rather than a near-miss. With
cap = 3 and `k` = 5, `distinct@5` can only lie in {2, 3, 4, 5}, and the
cap is what puts it there. Reranking reshuffles *within* the same cap
regime, so it cannot change source diversity; only
`embed_max_passages_per_source` or `k` can. **B4 therefore does not
unblock #310's multi-source units**, which is the compounding claim
#380 leads with. That conclusion does not depend on the lost/gained
question above.

### Reranking the retriever that actually wins does not help either

Arm 4 against arm 5 answers the 2026-08-16 section's own open question.
Stated as query counts, because the rate differences are small: recall@5
206 -> 203 (**three queries**), recall@3 197 -> 192 (**five queries**).
Those are too small to call a regression. The ordering metric is the
only clear signal, and it moves against reranking: **nDCG@5 0.7321 ->
0.6886**. The correct paper is lost 15 times and gained 12.

So: no improvement from reranking BM25, and the one metric with a clear
direction is negative.

BM25 also holds `distinct@5` at a perfect 5.000 by construction -- it is
one result per citekey (#305), so it has no cap-position question to
answer at all.

### Three rerankers, because one model is not a finding

Every number above is `cross-encoder/ms-marco-MiniLM-L6-v2`, trained on
MS MARCO web search rather than on scientific prose -- so "reranking is
a wash" was, on that run alone, entangled with "this reranker is out of
domain". `--rerank-model` exists to separate the two. Two more
candidates, same 256 queries, same arms:

Arm 2 (dense, reranked before the cap), against arm 1's un-reranked
baseline of recall@3 129/256, recall@5 156/256, nDCG@5 0.4949,
`distinct@5` 3.590:

| reranker | recall@3 | recall@5 | nDCG@5 | distinct@5 | lost / gained |
|---|---|---|---|---|---|
| *(none -- arm 1 baseline)* | 129 | 156 | 0.4949 | 3.590 | -- |
| `cross-encoder/ms-marco-MiniLM-L6-v2` | 139 | 156 | **0.5281** | 3.574 | 20 / 20 |
| `cross-encoder/ms-marco-MiniLM-L12-v2` | 138 | 152 | 0.5107 | 3.570 | 22 / 18 |
| `BAAI/bge-reranker-base` | **144** | **157** | 0.5175 | 3.531 | 16 / 17 |

**The confound is resolved, and the conclusion survives it.**
`bge-reranker-base` is a strong general-purpose reranker from a
different training lineage, and it moves recall@5 by **one query**, from
156 to 157. `ms-marco-MiniLM-L12-v2` -- the larger sibling of the
default -- moves it *down* four. Whatever reranking is doing here, no
reranker in this set makes the dense path find papers it was not already
finding.

**What all three do agree on** is the shallow-ordering gain: recall@3
rises for every one of them, by 9, 10 and 15 queries. That is the real
effect, and it is consistent across models.

**And none of them moves `distinct@5`** -- 3.590 -> 3.574, 3.570, 3.531.
All three drift very slightly *down*, none by enough to matter. The
structural argument above says why: the cap, not the ordering, sets
source diversity.

**Reranking BM25 gets worse the stronger the reranker is**, which is the
one pattern here worth flagging as odd rather than explaining. Arm 5's
nDCG@5: 0.6886 (L6), 0.6800 (L12), 0.6533 (bge), against arm 4's
un-reranked 0.7321; recall@5 203, 199, 196 against 206. With three
points this is a direction, not a law -- but the direction is that a
better cross-encoder damages BM25's ordering *more*, and no candidate
came close to leaving it alone. Whatever BM25 is ranking on for these
keyword queries, a cross-encoder over a 500-character window disagrees
with it, and is wrong to.

One architecture note, because `docs/CONFIG.md` warns about this family
for the *embedding* slot: `BAAI/bge-reranker-base` is
`XLMRobertaForSequenceClassification` with `num_labels=1`, scoring a
`(query, passage)` pair jointly in a single forward pass, exactly as
`ms-marco-MiniLM-L6-v2` (`BertForSequenceClassification`,
`num_labels=1`) does. CONFIG.md's `"query: "` / `"passage: "` prefix
warning is about bi-encoders, which encode the two sides independently
and need a role marker. It does **not** carry over to the reranker, and
no prefix was added for it here.

### What this does not measure

- **A second ground truth.** One query set, and a self-retrieval one:
  its task rewards paper-level similarity, the same property [the
  2026-08-16 keyword section](#2026-08-16-retrieval-quality-with-a-ground-truth-no-retrieval-method-built)
  already notes lifted the SPECTER2 cascade there. Direction, not
  magnitude, is what should be quoted from this table.
- **Arm 2 and arm 5 are not apples-to-apples.** Arm 5 hands the
  cross-encoder BM25's `_snippet()` output -- query-term-anchored
  windows -- while arm 2 hands it raw chunk prefixes (`doc[:500]`). The
  reranker is scoring differently-shaped text in the two arms. Compare
  each against its own un-reranked baseline; do not read arm 5 against
  arm 2.
- **Wall clock.** No arm is timed. A reranker's cost per query is a real
  input to whether it is affordable in a drafting loop, and it is not
  measured here.
- **A deeper pool, or a different cap.** `_OVERFETCH_MULTIPLIER` = 4 and
  cap = 3 throughout, both at their shipped values.
- **Precision.** As every retrieval section here: a plausible substitute
  paper in the top 5 counts as a miss, the same as an irrelevant one.

### Reproducing

```bash
CHITRAGUPTA_PROJECT=/workspace /workspace/.venv-full/bin/python \
    bench/bench_rerank_position.py --tag 2026-08-26-rerank-position

# The other two rerankers in the sweep above.
for m in cross-encoder/ms-marco-MiniLM-L12-v2 BAAI/bge-reranker-base; do
    CHITRAGUPTA_PROJECT=/workspace /workspace/.venv-full/bin/python \
        bench/bench_rerank_position.py --rerank-model "$m" \
        --tag "2026-08-26-rerank-position-$(basename "$m")"
done
```

Read-only against `content/`; writes only
`bench/results/<tag>/rerank_position.json`.

## 2026-08-26b: what cross-encoding the over-fetched passages costs

The section above measures whether reranking helps. It does not time
anything, and `plans/b4-cross-encoder-rerank.md` was blocked on cost: a
reranker runs inside a drafting loop, once per `search()` call, so
affordability is decided by *added latency per call*, not by the model's
size on disk.

`bench/bench_rerank_cost.py`. 20 real queries x up to 50 real passages
(500 chars each, the shipped `snippet_chars`), median of 3 passes after
an untimed warm-up. The baseline is the shipped `embed_index.search()`
path -- query encode plus Chroma query -- timed **in the same process on
the same device**, so both halves of every ratio come from one run.

| device | baseline `search()` |
|---|---|
| cuda | 12.4 ms/query |
| cpu | 44.2 ms/query |

Rerank cost, and what it does to a search call:

| device | reranker | pool 5 | pool 20 (shipped) | pool 50 |
|---|---|---|---|---|
| cuda | `ms-marco-MiniLM-L6-v2` | 5.7 ms (1.46x) | **18.9 ms (2.52x)** | 41.2 ms (4.31x) |
| cuda | `ms-marco-MiniLM-L12-v2` | 9.8 ms (1.78x) | 34.3 ms (3.76x) | 71.6 ms (6.75x) |
| cuda | `BAAI/bge-reranker-base` | 16.6 ms (2.33x) | 67.0 ms (6.39x) | 156.8 ms (13.61x) |
| cpu | `ms-marco-MiniLM-L6-v2` | 40.7 ms (1.92x) | **210.2 ms (5.75x)** | 513.9 ms (12.62x) |
| cpu | `ms-marco-MiniLM-L12-v2` | 100.5 ms (3.27x) | 401.7 ms (10.08x) | 856.3 ms (20.36x) |
| cpu | `BAAI/bge-reranker-base` | 170.2 ms (4.85x) | 1001.4 ms (23.64x) | 2202.1 ms (50.78x) |

Model construction, paid once per process by a lazy loader: 1.8-2.0 s
for either MiniLM, 2.6-3.5 s for `bge-reranker-base`.

**At the shipped pool of 20, the cheapest reranker makes a search call
2.5x more expensive on a GPU and 5.75x on a CPU.** Read that against
what the section above found it buys: recall@5 unchanged, `distinct@5`
unchanged, recall@3 up ten queries in 256. This is the number that turns
"default off" from a courtesy into the only defensible setting.

**The quality winner and the cost winner are not the same model, and the
gap is not small.** `bge-reranker-base` had the best recall@3 and
recall@5 above; here it is **3.5x** the cost of `ms-marco-MiniLM-L6-v2`
on a GPU and **4.8x** on a CPU. For five extra correct answers in 256, on
one document-level ground truth, that is not a trade this measurement
supports.

**CPU is where this decides itself.** The `enrich` extra installs torch
either way and nothing requires a GPU, so a laptop drafting session with
`bge-reranker-base` would pay **one full second per search call**, and
over 2 seconds if anyone widened the pool. A genre skill issues many
searches per draft.

**Pool depth is superlinear-ish in practice.** 5 -> 20 -> 50 costs
roughly 1x -> 3.3x -> 7.2x (cuda, L6), so "just over-fetch deeper so the
reranker has more to work with" -- the obvious response to the 27% of
correct papers that never enter the pool -- is the most expensive knob
here, not a free one.

### What this does not measure

- **Batching across queries.** Every timing scores one query's pairs per
  `predict()` call, which is what `search()` would do. A caller reranking
  many queries at once would amortise better, and no skill does.
- **Throughput under contention.** One process, one idle GPU. A parallel
  sync or a second session is not modelled.
- **Quantised or ONNX runtimes**, which are the standard answer to
  cross-encoder latency and would change every row here.
- **This host only.** One CPU, one GPU model. The ratios travel better
  than the absolute figures, which is why the ratio is the headline.

### Reproducing

```bash
CHITRAGUPTA_PROJECT=/workspace /workspace/.venv-full/bin/python \
    bench/bench_rerank_cost.py --tag 2026-08-26-rerank-cost
```

## 2026-08-27: does claim-support checking (#C2) separate supported claims from unsupported ones on this corpus?

Extraction ran 2026-08-26 (tag `2026-08-26-claim-support-measurement`,
below); the human read the shortlist and this section was written
2026-08-27 — same measurement, two dates, no second run.

`bench/bench_claim_support.py --extract`, run against the four real
drafts of `digital-twins-for-software-engineers`
(`survey.md`, `book-chapter.md`, `tutorial.md`, `deep-research.md`):
71 findings scored (of 73; one citekey, `talasila_composable_2025`, is
not yet in the ledger), score range 0.004-0.989, median 0.526. The 20
lowest-scored and 20 highest-scored are shortlisted into
`bench/results/2026-08-26-claim-support-measurement/candidates.md`
(gitignored — it carries claim text and source excerpts straight out of
the real drafts; regenerate with the command in that file's own header).

A human read all 40 shortlisted candidates against their matched
passage. **No structured per-id `labels.json` was produced and
`--crosscheck` was not run** — this section reports that qualitative
read, not a labelled separation statistic. Do not read a number into
this section; there isn't one to cite beyond the score range above.

The read: most of the 20 lowest-scored candidates look "unrelated"
rather than "contradicted" — but reading the actual matched passages
shows why. The dominant failure is retrieval, not entailment: the
passage-matching step frequently hands the scorer the wrong passage from
an otherwise-relevant paper, and the low score is doing exactly what it
should with the input it was given. Examples, verbatim from
`candidates.md`:

- `survey.md#f3c9b7cd2405` (score 0.014, citekey `kamburjan_greenhousedt_2024`):
  claim about GreenhouseDT's extensible architecture, matched passage is
  the two words "light sensor".
- `survey.md#fee1e7705e0e` (score 0.027, citekey `bhandal_conceptualising_2024`):
  claim about the Digital Twin Consortium's definition, matched passage
  is a paragraph about supply chains and COVID-19 shopping habits from
  the same paper's introduction.
- `survey.md#c06663bef58f` (score 0.028, citekey `bellavista_exploiting_2024`):
  claim about commercial platforms vs. research treating twins as
  orchestrated microservices, matched passage is the single word
  "Outpost".
- `book-chapter.md#c920f22c9b23` (score 0.103, citekey `gil_survey_2024`):
  claim about comparing open-source frameworks, matched passage is a
  bibliography entry (another paper's reference-list line).

Where the matched passage genuinely was the right one, separation was
clean: `survey.md#7074fe8f5cd9` (score 0.988, citekey
`kulik_security_2024`) matches a claim about twin traffic and attack
surface against a passage that says exactly that, almost verbatim.
`book-chapter.md#61a033a68a98` (score 0.967, citekey
`committee_on_foundational_research_gaps_and_future_directions_for_digital_twins_foundational_2024`)
matches a claim about bidirectional physical/virtual interaction against
a passage stating "the bidirectional interaction between the virtual and
the physical is central to the digital twin." The risk is not absent at
the high end either: the single highest-scored candidate
(`survey.md#70430a377482`, 0.989, citekey `barbie_toward_2024`) matches
a claim naming a specific CI-pipeline/smart-farming case study against a
passage about RAMI 4.0's "Business" layer — the same paper, the wrong
section, scored high on shared digital-twin vocabulary alone.

### What this does not measure

- **A precision or recall number for the scorer itself.** That needs a
  structured `labels.json` pass this run did not do — see above.
- **Whether the low-scored claims are actually supported somewhere else
  in their cited source.** Checking that would mean reading the whole
  paper for each of the 20, not just the matched passage; not done here.
- **Passage-matching's own precision**, independent of entailment. This
  section names the pattern from the 40 shortlisted candidates; it does
  not count how often it happens across all 71.

### Conclusion

This is not evidence the entailment scorer fails to discriminate — every
spot check where the matched passage was actually on-topic showed a
clean, wide separation between genuine support and not. The weak link
this run surfaces is upstream, in which passage gets handed to the
scorer, which is exactly the risk
[`docs/PLAGIARISM-DESIGN.md`](../docs/PLAGIARISM-DESIGN.md)'s tier 3
argument already names for wording overlap and
`chitragupta/core/review/_claim_support_render.py`'s own caveat paragraph
already states for this aid ("retrieval already selected these passages
by similarity"). The aid ships as designed — ranked, no verdict, no
threshold — per that same argument; this result does not change what it
should say, only confirms it with a real example. See
[`docs/REVIEW.md`](../docs/REVIEW.md)'s "Three limits worth knowing" for
the shipped wording.

## 2026-08-29: does stripping interrogatives recover the recall a question-form query loses (#453, roadmap E1)?

`bench_retrieval_keyword_selfretrieval.py` extended with
`wrapped_and_stripped_rows`, re-running the same 256-row keyword ground
truth (query = a bib entry's own author-assigned keywords, correct
answer = that entry) through four query forms, going around `search()`
for the first two rows since the fix now lives inside it -- these call
`_tokenize` directly to reproduce the pre-fix, unstripped path:

| Query form | n | recall@5 | nDCG@5 |
| --- | --- | --- | --- |
| keywords (baseline) | 256 | 0.8047 | 0.7321 |
| wrapped as a question (`"what is {query}"`) | 256 | 0.7773 | 0.7089 |
| question, interrogatives stripped | 256 | 0.8047 | 0.7321 |
| keywords, interrogatives stripped | 256 | 0.8047 | 0.7321 |

**The "provably inert on keyword queries" property holds exactly**:
the last row's recall@5 and nDCG@5 both equal the baseline row's, to
four decimal places -- confirmed on today's corpus (256 rows), not just
the 208-row corpus `docs/CORPUS-SEARCH.md`'s original write-up measured.

**Recovery is full here, not partial -- read that as a property of the
narrower template, not a correction.** The original write-up mixed
three templates (`"what is X"`, `"how does X work"`, `"why is X
important"`) and found 75% of the loss recovered at k=5. This run uses
only `"what is X"`, the mildest of the three -- it adds one
interrogative and one word (`is`) already in `_STOPWORDS`, where
`"how does X work"` adds two interrogatives plus the ordinary content
word `work`, which no stopword list reaches. Full recovery on the
mild template is consistent with the original finding, not in tension
with it: `docs/CORPUS-SEARCH.md`'s own conclusion -- *"a question is not
merely a keyword query with interrogatives attached; it carries generic
content words that compete for the ranking on their own"* -- still
stands, and this run does not re-measure the wordier templates that
finding rests on.

**What this still does not cover, carried forward rather than silently
dropped:** the wrapping templates are synthetic (real questions vary
more than any fixed template), and no claim-form regression (a query
phrased as an assertion rather than a question) has been run here
either. Both remain open.

Raw output: `results/2026-08-29-retrieval-interrogative-strip/`.

## 2026-08-30: a full-suite re-run, and the three figures it moved

Every script in `bench/` re-run on the multi-GPU machine against a
disposable copy of the real corpus. **Read the three caveats before any
number below**, because none of this is a like-for-like comparison with
the sections above:

- **96 allowed CPUs, not 48.** Every parse and rerank figure recorded
  above was measured with `Cpus_allowed_list: 0-23,48-71`. This container
  now sees all 96, so `worker_ceiling()` is 24 rather than 12, and CPU
  rerank rows are cheaper here for that reason alone.
- **497 PDFs, not 501.** 13,308 pages, 1.51 GB, from
  `papers/bibliography-groups.bib`. The library has drifted slightly.
- **OCR is on** in the `bench_docling.py` arms, following README's own
  command. The 3330s serial baseline above is OCR *off*.

### The corpus moved under every hand-authored label

`labels.json` files are keyed by a finding id built from parsed-passage
offsets. A re-parse moved those offsets, so **every arm scored against
hand labels is now scoring against a partial ground truth**:

| Arm | What it reported |
| --- | --- |
| `bench_overlap_gate.py` | 4 labels match no current finding |
| `bench_overlap_df.py` | 176 findings carry no label |
| `bench_overlap_skipgram.py --drafts` | 18 labels stale; 3 of 12 findings unlabelled |
| `bench_retrieval_ground_truth.py` | **refused to run** -- 41 of 48 rows did not resolve |

This is the corpus, not the drafts. `bench_retrieval_ground_truth.py`
was re-run against `content/backup/dtse-live-presnapshot-20260823/`, a
book state five days older than the live one, and produced a
**byte-identical** failure -- the same 41 ids. Two different book states,
one identical result, so the drafts are not what changed.

`bench_retrieval_ground_truth.py` refusing outright is the correct
behaviour and worth preserving: it will not build a partial ground truth
set. Arm B of #194 (the 48-pair comparison) cannot be re-measured until a
human re-judges those pairs.

### `scan`'s cold corpus index: 26.8s -> ~62s, and why that is not a regression

Three cold runs of `bench_overlap.py`, each redirecting `OVERLAP_DIR` to
a fresh tempdir:

| Measurement | 2026-08-13 | This run |
| --- | --- | --- |
| 16x `overlap`, warm cache | 0.087s | 0.083s |
| 1x `scan`, cold corpus index | 26.8s | 60.1 / 63.1 / 62s |
| 1x `scan`, warm corpus index | 0.214s | 0.346 / 0.410s |

**`overlap` is unchanged to three digits; only `scan` moved.** That is
what rules out a general performance regression -- `overlap` is the
single-source tier-1 path and would have moved too.

The explanation is the tier timeline. The 26.8s was measured in the
2026-08-13 `overlap_gate` section. Tier 2 (skip-gram, #133/#180) landed
2026-08-13/14 and tier 3 (embedding, #134/#164) on 2026-08-15 -- both
*after* that figure. Today's `scan` builds skip-gram postings alongside
the exact-tier fingerprints and evaluates three tiers where the recorded
run evaluated one. The old figure is superseded by feature addition, not
contradicted by a bug.

### The converter rebuild no longer costs anything

`bench_docling.py` over the 16-PDF sample, summing per-PDF timings so
process startup is excluded:

| Mode | Sum of per-PDF seconds |
| --- | --- |
| `reused` -- one converter for the run | 413.0 |
| `fresh` -- rebuild per PDF | 416.1 |

**0.7%.** The 2026-08-02 "converter rebuild" section puts
`DocumentConverter` cold start at 16.5s and notes `initialized_pipelines`
is an instance attribute, so a per-PDF converter "paid a model reload for
every document" -- which predicts about 264s of difference here, not 3.
`estimate.py` independently reports cold start at **8.57s** against that
16.5s, pointing the same way.

`--mode fresh` reproduces exactly the pre-0.12.0 behaviour, so this is
not a measurement artefact. On docling 2.117.0 the *first* build still
pays model load; subsequent rebuilds inside one process do not. **The
reuse code in `pdf_text.py` and `enrich/docling_parse.py` is not wrong
and should not be reverted** -- but 16.5s should no longer be quoted as a
per-document penalty.

### The shipped embedding model is no longer the best-recall one

`bench_embed_model_compare.py`, all three `docs/CONFIG.md` candidates,
scored over the same 22 organic close-paraphrase pairs:

| Model | Embedding findings | Organic recall | Graded rungs |
| --- | --- | --- | --- |
| `all-MiniLM-L6-v2` | 173 | 14/22 | 4/4 |
| `all-mpnet-base-v2` *(shipped default)* | 178 | 15/22 | 4/4 |
| `multi-qa-mpnet-base-dot-v1` | 181 | **16/22** | 4/4 |

**This overturns the [2026-08-16
section](#2026-08-16-which-drop-in-embedding-model-does-tier-3-overlap-detection-see-the-most-with)'s
ranking.** That section has recall at 11/22-13/22 "with `all-mpnet-base-v2`
(the shipped `config.toml.example` default) ahead by 2 pairs"; here every
model is 3 pairs better and the *order* has changed, with the shipped
default now second. All three still catch all four graded rungs, so the
capability finding is untouched.

**This is not a recommendation to change the default.** One run, on one
corpus, against labels whose ids only partly resolve (see above), and
`multi-qa-mpnet-base-dot-v1` also returns the most findings -- 181 against
178 -- so some of its extra recall may be volume rather than precision.
There is still no precision measurement for any of the three. What it
establishes is that the 2026-08-16 ranking should not be quoted as
current without re-running it.

A methodological note, because it caught this author out: a standalone
`bench_paraphrase_hunt.py --crosscheck` that omits `--embed-record` scores
the shipped default at 13/22 rather than 15/22. `bench_embed_model_compare.py`
supplies that flag; the standalone invocation does not, and its number is
the wrong one to quote.

### What re-measured cleanly

| Section | Recorded | This run |
| --- | --- | --- |
| rerank position (#380) | cap position changes 217 of 256 queries | **217/256** |
| rerank position | recall@5 identical at 156/256 | **156/256**, lost 20x gained 20x |
| retrieval, self-retrieval | BM25 recall@5 0.80, nDCG@5 0.73 | **0.8047 / 0.7321** |
| E1 interrogative-strip | provably inert on keyword queries | **bit-identical** |
| retrieval, live logs | BM25 wins nDCG@5; SPECTER2 best recall@5; rerank hurts MiniLM | all three hold |
| claim support (#C2) | 71 citations across 4 drafts | **71** |
| topic depth | outlier share 28% at the coarse setting | **28%** |

### Not re-run, and why

- **`bench_collection_scope.py`** -- needs `--arm-f-session`/`--arm-c-session`,
  Claude session transcripts from the 2026-08-18/19 two-arm run.
  `hashes.jsonl` and `preregistration.md` are committed; the transcripts
  are not.
- **`bench_claim_support.py --crosscheck`** -- no `labels.json` exists
  anywhere, as the 2026-08-27 section already records.
- **`bench_overlap_embed.py --drafts` precision arm** -- no labels for a
  new tag, matching the 2026-08-15 section's own "no precision number".

### One bug fixed to get here

`bench_paraphrase_hunt.py` called `vc._exact_tier_findings` and
`vc._skipgram_tier_findings`. `chitragupta.core.review.verbatim_check` was
refactored from a module into a package and those two functions now live
in `._exact` / `._skipgram`, which the package does not re-export -- so
the call raised `AttributeError` and took
`bench_embed_model_compare.py` down with it. Signatures were unchanged;
the fix is an import. `self_check()` cannot catch this class of rot: it
fabricates a difference in the script's own comparison logic, and this
was a binding to someone else's.

### The parse got ~21% faster, and the scaling shape did not change

Full corpus, 497 PDFs, OCR off, 4 GPUs, one run per configuration:

| Workers | This run | 2026-08-04 | Change | Efficiency now | Efficiency then |
| --- | --- | --- | --- | --- | --- |
| 1 | **2568.9s** | 3330.4s | -23% | 100% | 100% |
| 4 | **629.9s** | 799.2s | -21% | 102% | 104% |
| 8 | **336.6s** | 428.6s | -21% | 95% | 97% |
| 12 | **245.6s** | 310.2s | -21% | 87% | 89% |

**The serial baseline that corrected everything downstream is now 42m 49s,
not 55m 30s.** Speedup from 1 to 24 workers is 13.9x against the recorded
14.02x, and the efficiency curve tracks `estimate.py`'s hardcoded
`_MEASURED_EFFICIENCY` table to within 2 points at every measured worker
count -- so the capacity-planning model is still sound; only its base
rate moved.

Uniformity across all four arms is the signature of a per-document
speedup rather than a concurrency change, and the corpus is only 0.8%
smaller, so almost none of it is corpus drift.

**The improvement is CPU/model-load-side, not GPU-side**, on three
independent lines:

| Evidence | Reading |
| --- | --- |
| `--mode fresh` vs `reused`: 416.1s vs 413.0s | rebuilding a converter per PDF is now free |
| `estimate.py` cold start 8.57s vs a recorded 16.5s | model load costs about half |
| 12 workers on **1** GPU: 547.8s vs a recorded 518.4s | the gain *vanishes* when the card saturates |

That last row is the one worth keeping: it is the prediction the
explanation makes, and it is the only arm measured today that came out
slower than recorded.

### OCR: the parallel arms look faster, and the OCR stage is slower

| Workers | OCR off | OCR on | Cost now | Cost then |
| --- | --- | --- | --- | --- |
| **1** | **2568.9s** | **7371.3s** | **2.87x** | 2.08x |
| 12 | 244.6s | 745.9s | 3.05x | 3.91x |
| 24 | 184.5s | 628.1s | 3.40x | 4.79x |

**The serial row is the one that matters, and it was nearly not
measured.** At 12 and 24 workers OCR-on improved 39-45% where everything
else improved 21%, which reads as a win. Serially it is the opposite:
OCR-on is **6.2% slower** than recorded (7371.3s against 6941.4s) while
OCR-off on the same host is 22.9% *faster*.

Subtracting gives the OCR stage's own cost over the corpus: **4802.4s
today against 3611.0s recorded, +33.0%.** So the non-OCR parse got
faster and the OCR stage got substantially slower; at 12 and 24 workers
the extra CPUs (up to **80.6% of 96 cores**, against a recorded run
capped at 48) more than cover that, and the regression disappears behind
them. The serial arm uses 4.1% of 96 cores -- about 4 -- so it cannot
hide anything.

**Read the 39-45% parallel improvement as extra cores masking a slower
OCR stage, not as a speedup.** An earlier draft of this section had it as
"very likely the CPU count, not software" and stopped there; that was
half right, and the missing half inverts the sign. `rapidocr` is
resolving `PP-OCRv6_*` models on this host, where the recorded run
predates them -- the likely cause, not verified here.

The 24-worker rows are also the first reachable with a **stock**
checkout: `worker_ceiling()` is `allowed_cpus // 4`, so 24 here against
the 12 that forced the recorded run to relax the clamp.

### `estimate.py` still understates, by less than its docstring says

The serial OCR-on measurement above is the real check on the tool's own
prediction from a 16-PDF OCR-on sample:

| Model | Predicted | Measured | Error |
| --- | --- | --- | --- |
| per-doc | 1h 56m 55s | **2h 02m 51s** | **4.8% low** (docstring: 9%) |
| per-page | 1h 37m 14s | **2h 02m 51s** | **20.9% low** (docstring: 41%) |

**The docstring's guidance holds unchanged: read the per-doc figure and
treat it as a floor.** Both models still understate, in the same order,
and the per-page model is still the looser bound -- it is the ranking
that matters, and it survives. Each is a tighter floor than the recorded
run found, which is a property of this host rather than a fix.

A note on how this was nearly got wrong: before the serial arm existed,
the per-doc prediction was compared against the *recorded* 6941.4s and
appeared to land within 1%. That was an artefact of comparing a
prediction for this machine against a different machine's measurement.
The comparison only means anything against a same-host number, which is
what the row above is.

### Reproducibility: confirmed at power, and the rates reproduce

`repro_check.py --sample 50` returned **0 differences** on every
comparison, which is worth nothing: ["Power, stated
plainly"](#power-stated-plainly) says in advance that "a 0-of-50 arm is
fully consistent with a 2% rate rather than evidence of stability". At
~0.3% same-config, fifty documents predicts 0.17 differences. So the arm
was re-run at n=300, which is the order the recorded finding rests on:

| Comparison | n | docs | .txt | sidecar | spans | **texts** |
| --- | --- | --- | --- | --- | --- | --- |
| same-config, 1 GPU | 300 | 0 | 0 | 0 | 0 | **0** |
| same-config, 4 GPUs | 300 | 3 | 3 | 3 | **1** | **1** |
| across-config, 1 vs 4 GPUs | 300 | 2 | 2 | 2 | **2** | **2** |

**The instability reappears, reaches the passage text, and the rates
match.** Same-config multi-GPU text disagreement is 1/300 = **0.33%**
against a recorded "roughly 0.3%"; across-config is 2/300 = **0.67%**
against a recorded "roughly 1.0%". The 1-GPU arm is clean at 0/300 --
which is consistent with serial parsing never having been observed to
vary, and is not the same claim: this arm ran 12 workers on one card,
not one worker. **A single pair is also all this arm is, and so is
every other same-configuration figure in this section.** The 2026-09-08b
(B2d) section runs four pairs per configuration and finds 0 to 6
differing documents at one fixed 4-GPU setting, so read every rate here
as a single draw rather than as a measured rate -- including the two
"the rates match" numbers above, whose agreement with the recorded
values carries less than it appears to.

So [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md)'s contract and the
README's "not bit-reproducible with every parser" are **confirmed at
power**, not merely left standing.

The `--outliers-only` arm (36 documents above 49 pages, 155 pages/doc)
returned 0 differences on every comparison. **That is another
underpowered null and is not evidence that large documents are stable**
-- at 0.33%, 36 documents predicts 0.12 differences. It is reported
because it was run, not because it shows anything.

## 2026-09-03: where docling's figure-extraction memory goes, and what bounds it (#600, #585)

Not a `bench/` script: a purpose-built harness, because the quantity
under test is peak RSS of one document's parse and nothing in `bench/`
measures that. One document per process, peak RSS polled from
`/proc/<pid>/status` every 250 ms with a 120 GiB watchdog, docling
2.117.0, `do_ocr = false` (this host's real `config.toml`), 96 allowed
CPUs, 251 GB RAM, 6 CUDA devices.

`#585` proposed a memory ceiling on `[parser].workers`, sized off a
per-worker estimate. This exists because that fix could not be
sufficient -- the ceiling floors at one worker, and one worker parsing a
large enough figure-heavy document exceeds RAM at any width -- so the
question became where the memory actually goes.

### Arms

| arm | what it does |
| --- | --- |
| `off` | `generate_picture_images = False` -- the base cost of parsing at all |
| `native` | the behaviour before #600: docling extracts and holds every crop |
| `pdfium` | parse with images off, then render each picture's bbox with pypdfium2 one at a time, write it, release it |
| `window` | images on, converted in 8-page windows via `convert(page_range=...)` |

### Documents

| label | document | pages | max page | Σ page area × scale² @2.0 |
| --- | --- | --- | --- | --- |
| `small` | Zambrano et al. 2023 | 9 | 0.48 Mpt² | 0.1 GiB |
| `deck` | Omniverse Platform for OpenUSD -- the document in #585 | 99 | **4.67 Mpt²** | 5.2 GiB |
| `spec` | OMG SysML Specification 1.4 | 675 | 0.48 Mpt² | 3.7 GiB |

### Results

| doc | arm | scale | peak RSS | figure term | wall | figures | PNG out | curve |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| small | off | 2.0 | 1.75 GiB | -- | 10.0 s | 0 | -- | flat |
| small | native | 2.0 | 1.86 GiB | +0.11 | 10.5 s | 6 | 0.7 MiB | flat |
| small | pdfium | 2.0 | 1.79 GiB | +0.04 | 9.5 s | 6 | 0.7 MiB | flat |
| small | window | 2.0 | 1.79 GiB | +0.04 | 10.0 s | 6 | 0.7 MiB | flat |
| deck | off | 2.0 | 4.12 GiB | -- | 104.6 s | 0 | -- | peak @52%, 1.1x |
| deck | **native** | 2.0 | **13.07 GiB** | **+8.95** | 270.0 s | 280 | 163.3 MiB | **peak @99%, 2.5x** |
| deck | **pdfium** | 2.0 | **4.14 GiB** | **+0.02** | **158.9 s** | 280 | 160.1 MiB | peak @31%, 1.0x |
| deck | window | 2.0 | 6.66 GiB | +2.54 | 273.6 s | 280 | 163.3 MiB | peak @89%, 1.4x |
| deck | pdfium | 6.0 | 4.18 GiB | +0.06 | 439.5 s | 280 | 695.3 MiB | peak @79%, 1.1x |
| deck | **native** | 6.0 | **74.31 GiB** | +70.19 | 1019.3 s | **FAILED** | -- | **peak @100%, 3.7x** |
| deck | native (`cuda:0`) | 2.0 | 12.77 GiB | -- | 271.5 s | 280 | 163.3 MiB | peak @100%, 2.4x |
| deck | pdfium (`cuda:0`) | 2.0 | 4.08 GiB | -- | 158.7 s | 280 | 160.1 MiB | peak @31%, 1.0x |
| spec | off | 2.0 | 4.20 GiB | -- | 82.6 s | 0 | -- | peak @66%, 1.4x |
| spec | native | 2.0 | 9.13 GiB | +4.93 | 114.1 s | 126 | 13.6 MiB | peak @92%, 2.2x |
| spec | pdfium | 2.0 | 4.24 GiB | +0.04 | 93.8 s | 126 | 11.5 MiB | peak @62%, 1.3x |

`curve` is where in the run the peak landed, and mean RSS of the last
third over the first third -- both measured *after* the model-load ramp,
which every arm pays and which otherwise reports itself rather than the
parse.

### It is accumulation, and the curve is how you know

`page_batch_size = 4`, so page bitmaps in flight are ~224 MB at scale
2.0 -- nowhere near 9 GiB, which rules out the obvious explanation
before any arm is run. Every `native` run instead peaks at its **last
sample** (@99%, @100%, @92%): that is `save_as_markdown` writing out what
was held all along. The `pdfium` arm peaks a third of the way in and is
flat (1.0x). #585 reported "climbed with no plateau", and a no-plateau
curve is what an accumulator looks like where a bounded working set
flattens.

`chitragupta/core/corpus/enrich/_docling_figures.py`'s own comment already recorded the
mechanism, before this was measured: `pic.image.uri` is a `data:` URI
carrying the whole PNG base64-encoded, so each picture is retained twice
over -- PIL bitmap plus a string ~1.33x the PNG bytes.

### The numbers that decided the fix

- **450x less memory on the deck, 123x on the spec**, for the figure
  term: +8.95 GiB -> +0.02 GiB, and +4.93 GiB -> +0.04 GiB.
- **1.70x faster on the deck** (270.0 s -> 158.9 s), 1.21x on the spec.
  Docling renders a whole page at `images_scale` to crop from; rendering
  only the box skips it.
- **Bounded independently of the corpus**: document length (99 vs 675
  pages), page geometry (4.67 vs 0.48 Mpt²), scale (2.0 -> 6.0 moves the
  term +0.02 -> +0.06 GiB), accelerator (4.14 CPU / 4.08 `cuda:0`).
- **The images-off base plateaus with page count** -- 1.79 GiB at 9
  pages, 4.12 at 99, 4.20 at 675 -- so this bounds long documents too,
  not only image-dense ones.
- **Output is equivalent**: 160.1 MiB of PNG against 163.3 MiB, same 280
  files, mean absolute channel difference 4.41/255 (1.7%) across paired
  figures, sizes within 2 px, aspect ratios within 0.4%. That residual is
  anti-aliasing and crop-inset rounding.

### `docling_image_scale = 6.0` fails today, expensively

The `native` 6.0 arm spent 17 minutes and 74.31 GiB and then raised

```text
ValueError: Decoded image exceeds size limit of 20971520 bytes.
```

from `docling_core`'s `settings.max_image_decoded_size` (exactly 20 MiB,
per *decoded* image, via `ImageRef.pil_image`). It is reached by page
area x scale², which is why a 2880x1620pt slide trips it at 6.0 and an
A4 page never does. Raising the setting would be the wrong fix: the
74 GiB is spent *before* the guard fires, so it buys a successful parse
at 74 GiB rather than a cheap one. The `pdfium` arm never asks
`docling_core` to decode anything and completed the same document at the
same scale in 439 s at 4.18 GiB.

### Windowing was measured and rejected

`convert(page_range=...)` plus `DoclingDocument.concatenate()` is real,
and it does bound memory: 6.66 GiB against `native`'s 13.07. It was
rejected on two grounds, the first measured and the second structural:

- **It costs the full `native` wall time** (273.6 s vs `pdfium`'s
  158.9 s), because layout, table and OCR detection re-run per window.
- **Merging renumbers pages.** `<stem>.passages.json` carries page
  numbers into `chitragupta/core/review/citation_provenance.py` and the verbatim
  checker, so a mislocated quote on exactly the documents that were
  windowed would be invisible to `draft gate`.

It remains the only option that keeps full-fidelity figures on a
document whose *individual* crops exceed the decoded-size guard, which
is why it is recorded rather than merely dismissed.

### What did not reproduce

#585 reports ~29 GB per worker for the deck at scale 2.0. The closest
arm here measures **13.07 GiB** (14.0 GB), and the GPU is ruled out
(12.77 GiB on `cuda:0`). Two candidates are untested: the issue replayed
`_docling_pool.parse_one`, which also writes `passages.json` and
`figures.json`; and it sampled while 24 workers ran, where RSS counts
shared model pages in full per process. This changes the direction of
nothing above, but **#585's 29 GB is not a calibrated per-worker
number** and should not be used to size anything.

### Reproducing

The harness is not committed -- it is four throwaway scripts (`arm.py`,
`drive.py`, `fidelity.py`, `report.py`) and every number above is a
peak-RSS measurement of stock library behaviour, reproducible from the
description at the top of this entry. What *is* committed is the
regression protection: `tests/core/corpus/test_enrich_docling_crops.py` asserts each
crop is released before the next is rendered, and
`tests/core/corpus/test_enrich_real_libraries.py` checks the crop geometry against
the real pypdfium2 and a real docling `BoundingBox`, so the fake cannot
drift from the library unnoticed.

## 2026-09-03: do corpus-extracted keywords help `content/topics.toml` seeding find more of the corpus?

`content/topics.toml` is this corpus's hand-written seed list (28
phrases: "digital twin", "structural health monitoring", and the like).
`bench/extract_keywords.py` asks the corpus instead: TF-IDF over every
parsed document's full text, ranked by summed weight, top 40 kept after
dropping anything already in `content/topics.toml` and a small
reference-list noise set (`refhub`, `elsevier`, bare years -- see the
script's own docstring for what ranked there before the filter existed).
`bench/bench_keyword_seed_topics.py` then runs
`chitragupta/core/corpus/enrich/topic_seeding.py`'s own `assign()` three times over
the same 497 document embeddings -- topics.toml alone, keywords.toml
alone, and both combined -- and reports coverage (share of the corpus at
least one phrase reaches), redundancy (mean pairwise Jaccard of match
sets, phrases with zero matches excluded), and, for the combined arm,
what share of the corpus a keyword phrase reaches that no topics.toml
phrase in that same run also reaches.

| arm | phrases | coverage | redundancy |
|---|---|---|---|
| topics only | 28 | 69.4% | 0.041 |
| keywords only | 40 | 73.4% | 0.046 |
| combined | 68 | **88.9%** | 0.042 |

**Combining gains 19.5 points of coverage, and it is genuinely new
territory, not overlap counted twice**: the keyword-only-reached share
of the combined run is also 19.5%, i.e. every point of the gain is a
paper no topics.toml phrase would have surfaced on its own. Redundancy
barely moves (0.041 -> 0.042), so the keyword phrases are not simply
restating the hand-written ones at a finer grain -- they are naming
things the author's list did not, mostly implementation/method
vocabulary the corpus's own prose uses that a person curating a seed
list by hand does not reliably think to write down: `mqtt`, `devops`,
`aas` (asset administration shell), `cps`, `dt`/`dts`/`pt` (this
corpus's own digital/physical-twin shorthand), `predictive`, `testing`,
`validation`.

**What this does not show**: whether the *matches* under a keyword
phrase are individually good (no human read a sample), whether the
gain holds at a different `top` cut than 40, and whether the noise
filter generalizes past this corpus's own reference-manager artefacts
-- `REFERENCE_LIST_NOISE` was built the same empirically-measured way
`chitragupta/core/corpus/enrich/topic_labels.py`'s `CITATION_NOISE` was, by reading
what ranked before the filter existed, and a different corpus's PDF
extraction may leave different junk in the top 40.

Reproduce (needs the "enrich" Poetry group and a synced corpus with
parsed text). `extract_keywords.py` only lists to the terminal unless
`--write` is passed, so a `--top` sweep (below) never clobbers a real
`content/keywords.toml`:

```sh
CONTENT_DIR=/path/to/content .venv-full/bin/python \
    bench/extract_keywords.py --top 40
CONTENT_DIR=/path/to/content .venv-full/bin/python \
    bench/extract_keywords.py --top 40 --write
CONTENT_DIR=/path/to/content .venv-full/bin/python \
    bench/bench_keyword_seed_topics.py --tag <date>-keywords
```

### 2026-09-03b: does coverage keep climbing past `--top 40`, or plateau?

Same corpus, same `topics.toml`, `--top` swept from 10 to 260 (each
value's `keywords.toml` written to a scratch path, never to
`content/keywords.toml`):

| `--top` | keywords | combined coverage | gain over topics-only | redundancy |
|---|---|---|---|---|
| 10 | 10 | 79.9% | +10.5 | 0.038 |
| 20 | 20 | 82.9% | +13.5 | 0.039 |
| 30 | 30 | 86.1% | +16.7 | 0.040 |
| 40 | 40 | 88.9% | +19.5 | 0.042 |
| 60 | 60 | 93.4% | +23.9 | 0.042 |
| 80 | 80 | 95.2% | +25.8 | 0.042 |
| 120 | 120 | 97.2% | +27.8 | 0.043 |
| 160 | 160 | 97.4% | +28.0 | 0.045 |
| 200 | 200 | 98.2% | +28.8 | 0.046 |
| 260 | 260 | 98.4% | +29.0 | 0.047 |

**It plateaus, around `--top 80`-`120`.** Marginal gain per added
keyword falls steadily -- 1.05 points of coverage per phrase at
`--top 10`, 0.40 at `--top 40`, 0.05 at `--top 120`, 0.01 at `--top
260` -- and the last 140 keywords (120 -> 260) buy 1.2 more points of
coverage for nearly triple the phrase count, while redundancy (flat
through `--top 80`) creeps up alongside them. `--top 40`, the value the
section above used, sits well before the knee: it is a conservative
choice on this corpus, not a tuned one, and `--top 80`-`120` is where
this measurement would put the knob if coverage were the only
criterion. **Not measured here**: whether the extra keywords past the
knee are individually meaningful or just increasingly marginal
long-tail terms -- the plateau is a coverage/redundancy fact, not a
quality judgment.

### 2026-09-03c: TF-IDF over the whole paper, versus the paper's own declared "Keywords:"/"Index Terms" line

> **Confirmed against the shipped pipeline** -- see the 2026-09-03e
> entry below: the topics-only and declared-keywords-only coverage
> figures reproduce exactly through the real `extract-keywords` stage
> (#604/#605), the combined figure lands 0.4pp lower, and the shipped
> extractor's phrase tail differs from the scratch script's, as recorded
> there.

Most papers in this corpus declare their own keywords near the abstract
(IEEE's `Index Terms -X, Y, Z`, Elsevier's `Keywords: X · Y · Z`,
Springer sometimes with no punctuation at all between phrases). A small
throwaway extractor (not committed -- see "Reproducing" below) finds
that line by regex, splits it on whatever separator the paper's own
formatting uses, and keeps a phrase only if at least 2 papers declare
it. Compared against `bench/extract_keywords.py`'s TF-IDF-over-full-text
approach, both alone and combined with `content/topics.toml`:

| arm | phrases | coverage | redundancy |
|---|---|---|---|
| topics only | 28 | 69.4% | 0.041 |
| declared-keywords only | 156 | 97.6% | 0.040 |
| TF-IDF only (`--top 120`) | 120 | 96.0% | 0.045 |
| topics + declared-keywords | 184 | **98.6%** | 0.040 |
| topics + TF-IDF | 148 | 97.2% | 0.043 |
| topics + declared-keywords + TF-IDF | 285 | **99.8%** | 0.040 |

**Author-declared keywords beat TF-IDF on every axis measured here**:
higher coverage from fewer phrases (156 vs 120), and lower redundancy
(0.040 vs 0.045) -- despite a detectable declaration existing in only
262 of 497 papers (52.7%). That last number is itself the finding:
phrases sourced from half the corpus still generalize, via embedding
similarity, to match papers that never declared them at all. Stacking
all three sources reaches 99.8% coverage, the highest of any arm in
either this entry or the 2026-09-03/b entries above.

**Why TF-IDF still earns its place instead of being replaced outright**:

- **It runs on 100% of papers**, not the 52.7% with a detectable
  declaration -- a corpus of preprints or grey literature without a
  formal keywords section would leave the declared-keywords source
  with nothing at all.
- **The declared-keywords extractor is measurably more fragile.** Of the
  262 detected lines, 191 (73%) split cleanly on a real separator (a
  middle dot, semicolon or comma); the remaining 71 (27%) had no
  separator between phrases at all -- Docling had flattened
  "Digital Twin Internet of Things Augmented Reality" into one run of
  words -- and the fallback (split at a lowercase-to-uppercase word
  boundary) breaks real multi-word phrases apart (`"Digital"` /
  `"Twin"` rather than `"Digital Twin"`) as often as it gets them right.
  A second, sharper failure mode this entry's first draft actually hit:
  Docling occasionally flattens an entire PDF column into one line, so
  a real 6-word declaration was followed immediately by author
  affiliations and the full abstract with no line break -- reachable
  only by truncating the line to 300 characters and capping any single
  phrase at 60 before accepting it, both applied here.
- **The two sources are not measuring the same thing.** Declared
  keywords are the author's own summary and read better to a human
  browsing the graph; TF-IDF finds terms the corpus uses often but no
  author necessarily foregrounded, including exactly the
  implementation/method vocabulary the 2026-09-03 entry above singled
  out (`mqtt`, `devops`, `aas`). Neither subsumes the other, which is
  what the combined arm's coverage over either alone shows.

**What this does not show**: whether declared keywords, being sparser,
skew toward a different part of the corpus than TF-IDF does (a
topic-level breakdown, not just an aggregate coverage number, would be
needed to check that), and whether the 300-character/60-character
truncation constants generalize past this corpus's own observed PDF
flattening pattern.

Reproducing needs a throwaway line-splitting script (regex for
`^(?:index terms|keywords)`, then split on `·`/`|`/`;`/`,` in that
priority order, falling back to a lower-to-upper word-boundary split) --
not committed to `bench/`, since half its logic is a workaround for one
corpus's PDF-flattening quirks rather than a general measurement. If
this direction is pursued further, productionizing it as a `bench/`
script (or as a documented alternative source in the `extract-keywords`
enrich stage this section's 2026-09-03/b entries propose) is tracked as
follow-up work, not yet filed as an issue.

### 2026-09-03d: how much do the two keyword sources actually overlap?

> The declared-keywords side of this comparison is the scratch script's
> 156-phrase set; the shipped `extract-keywords` stage keeps 168 at the
> same `min_df` (2026-09-03e below). The overlap conclusion --
> complementary vocabularies, not redundant ones -- is unaffected; the
> exact Jaccard values are pinned to the scratch set.

The entry above measures each source's coverage of the corpus, which
says nothing about whether they cover it with the *same* vocabulary.
Exact-phrase Jaccard overlap between the 156-phrase declared-keywords
set and TF-IDF at each swept `--top` threshold:

| `--top` | TF-IDF phrases | shared phrases | Jaccard | % of TF-IDF | % of declared |
|---|---|---|---|---|---|
| 10 | 10 | 2 | 0.012 | 20.0% | 1.3% |
| 40 | 40 | 5 | 0.026 | 12.5% | 3.2% |
| 80 | 80 | 11 | 0.049 | 13.8% | 7.1% |
| 120 | 120 | 19 | **0.074** | 15.8% | 12.2% |
| 200 | 200 | 23 | 0.069 | 11.5% | 14.7% |
| 260 | 260 | 25 | 0.064 | 9.6% | 16.0% |

**Overlap is small everywhere and peaks around `--top 120`, then falls
as TF-IDF's added terms move further into its own long tail.** Checked
against a hyphen/whitespace-normalized comparison to rule out a
string-matching artefact (`"cyber-physical systems"` vs
`"cyber physical systems"`): normalizing barely moves the number (0.074
-> 0.078 at `--top 120`), so the low overlap is a real vocabulary
difference, not a formatting one.

**This is what the 2026-09-03/2026-09-03c entries' coverage numbers were
already implying, made explicit**: the two sources are largely
**complementary, not redundant**. What little they do agree on, at
`--top 120`, is almost entirely hard technology nouns a human author and
a frequency count would both independently flag: `aas`, `devops`,
`mqtt`, `docker`, `kubernetes`, `microservice(s)`, `containers`,
`testing`, `bim`, `standards`. Everywhere outside that intersection, each
source is naming something the other does not -- which is the mechanism
behind the 2026-09-03c entry's 99.8% three-source-combined coverage: it
is not the same finding counted three times, it is three mostly-disjoint
vocabularies whose union is close to complete.

**What this does not show**: whether the small overlap is stable across
a different corpus, or specific to how heavily this one skews toward
IEEE/Elsevier venues that both declare keywords formally and use
consistent technical nomenclature. Reproducing needs the same
not-committed line-splitting script the 2026-09-03c entry describes,
plus a plain set-Jaccard over its output against each
`bench/extract_keywords.py --top N` run.

### 2026-09-03e: the shipped `extract-keywords` pipeline, verified against the 2026-09-03c numbers

The 2026-09-03c/d entries were measured with a throwaway, not-committed
line-splitting script feeding `topic_seeding.assign()` directly. #604
and #605 have since shipped that design as the real `extract-keywords`
stage plus the seed-union in `stages.py`, so this entry re-runs the
comparison through `chitragupta enrich` itself -- the same 497
parsed documents (the 2026-09-01 content snapshot), the same
`content/topics.toml` 28-phrase hand list, coverage read off
`content/topic_seeds.json`'s own `unmatched` list (the identical
`assign()` defaults the bench arms used).

| arm (real pipeline) | phrases | coverage | 2026-09-03c benched |
|---|---|---|---|
| topics only | 28 | **69.4%** | 69.4% |
| declared keywords only, `keyword_top_n` uncapped | 168 | **97.6%** | 97.6% (156 phrases) |
| topics + keywords, uncapped | 184 | **98.2%** | 98.6% |
| topics + keywords, shipped defaults (`keyword_top_n = 40`) | 62 | **88.7%** | not benched |

**Confirmation, with two honest deviations to record.**

- **Detection and phrase-set tail differ from the scratch script.** The
  shipped stage detects a declaration in 253 of 497 documents against
  the scratch script's 262, and keeps 168 phrases at `min_df = 2`
  uncapped against 156. At `keyword_top_n = 40` the shipped output
  shares 34 of `content/topic_keywords.toml`'s 40 phrases; the shipped
  side of the difference (`digital twin`, `iot`, `cyber-physical
  systems`, `federation`, `simulation`, `structural health monitoring`)
  reads at least as well as the scratch side it displaced
  (`optimization`, `predictive maintenance`, `software architecture`,
  `survey`, `task offloading`, `twins` -- the last a fallback-split
  fragment). The scratch script was never committed, so the regex-level
  cause cannot be diffed; the shipped marker rule (line-opening match,
  Markdown decoration allowed) is the one under test from here on.
- **Combined coverage lands at 98.2%, not 98.6%** -- two documents. The
  keywords-only and topics-only arms both reproduce exactly, so the gap
  sits in which phrases survive the union's dedup plus the tail
  difference above, not in the union mechanism (which
  `tests/cli/test_enrich_script.py` pins directly).

The full sequence also closes #605's converge criterion on this corpus:
after a `bertopic` re-fit, `converge` reports 62 seed-named and 69
emergent topics with `uncovered: 0`, so `content/topic_set.json` -- and
therefore the topic graph, which reads only that file -- reflects the
union with no change to `topic_graph.py`.

Reproducing: run `chitragupta enrich --stages extract-keywords` (with
`KEYWORD_TOP_N` unset for the capped arm, `KEYWORD_TOP_N=100000` for the
uncapped one), toggle `content/seed_topics.toml` / `content/keywords.toml`
per arm, run `--stages seed-topics`, and read coverage as
`(n_docs - len(unmatched)) / n_docs` from `content/topic_seeds.json`.
No scratch script is needed any more, which was the point.

## 2026-09-04: does fusing BM25 with dense retrieval beat BM25 alone? (B5, #610; decides #617)

`bench/bench_retrieval_fusion.py` (new). Issue #617 asks whether reciprocal-
rank fusion (RRF) or a convex score combination of BM25 +
`sentence-transformers/all-MiniLM-L6-v2` beats BM25 alone, "built as an
opt-in route only if it wins somewhere." Both routes are collapsed to one
ranked *citekey* per route (`collapse_to_citekeys`, over a pool
`chitragupta.core.corpus.enrich.embed_index.search()` already caps per source) before
fusion, so #617's "per-source cap and cross-query deduplication hold after
fusion" holds by construction -- see the script's module docstring for why
that granularity, not chunk-level, is the only one either scoring metric
here reads. RRF reuses `chitragupta.core.corpus.discover._resolve.rrf_fuse`/`RRF_K`
directly rather than reimplementing the topic-discovery ladder's own
fusion. Swept at k in {3, 5, 10}; every row below is a percentage-point
change against the same row's BM25 baseline, one arm at a time (Ni et
al.'s protocol).

### Self-retrieval (256 keyword-query pairs)

| k | arm | n | recall | Δpp | nDCG | Δpp |
|---|---|---|---|---|---|---|
| 3 | BM25 | 256 | 0.7695 | -- | 0.7179 | -- |
| 3 | +RRF | 256 | 0.7148 | -5.47 | 0.6535 | -6.44 |
| 3 | +convex | 256 | 0.6680 | -10.15 | 0.5764 | -14.15 |
| 5 | BM25 | 256 | 0.8047 | -- | 0.7321 | -- |
| 5 | +RRF | 256 | 0.7500 | -5.47 | 0.6678 | -6.43 |
| 5 | +convex | 256 | 0.7383 | -6.64 | 0.6055 | -12.66 |
| 10 | BM25 | 256 | 0.8516 | -- | 0.7479 | -- |
| 10 | +RRF | 256 | 0.8164 | -3.52 | 0.6891 | -5.88 |
| 10 | +convex | 256 | 0.8242 | -2.74 | 0.6334 | -11.45 |

### Live-logged (96 real drafting-session queries, chapter-level relevant sets)

| k | arm | n | recall | Δpp | nDCG | Δpp |
|---|---|---|---|---|---|---|
| 3 | BM25 | 96 | 0.8438 | -- | 0.5385 | -- |
| 3 | +RRF | 96 | 0.8125 | -3.13 | 0.4891 | -4.94 |
| 3 | +convex | 96 | 0.6771 | -16.67 | 0.3907 | -14.78 |
| 5 | BM25 | 96 | 0.8646 | -- | 0.4729 | -- |
| 5 | +RRF | 96 | 0.8438 | -2.08 | 0.4241 | -4.88 |
| 5 | +convex | 96 | 0.8958 | +3.12 | 0.3698 | -10.31 |
| 10 | BM25 | 96 | 0.9479 | -- | 0.4058 | -- |
| 10 | +RRF | 96 | 0.9479 | 0.0 | 0.3628 | -4.30 |
| 10 | +convex | 96 | 0.9479 | 0.0 | 0.3422 | -6.36 |

**Decision: decline.** On both ground truths, at every k, RRF and convex
either lose to BM25 alone or -- at best -- tie it on recall (10/10 on
live-logged, both arms) while still losing on nDCG every single time.
Convex's one positive recall row (+3.12pp, live-logged k=5) does not
survive its own nDCG at the same k (-10.31pp): the fused ordering finds
the same or fewer relevant citekeys and ranks them worse when it does.
Neither arm wins anywhere on either ground truth, on either metric, at any
k -- not a small gain confined to one ground truth (the honest expectation
issue #617 itself states going in), a clean loss on both. No opt-in fusion
route is built; issue #617 closes as declined against this entry, joining
the overlap gate, reranking-BM25 and paper-level-cascade declines this
convention was built to record.

**The drafting-pair ground truth (48 claim/citekey pairs) could not be
run.** `bench_retrieval_ground_truth.py`'s `labels.json` judgments were
made against a book state no snapshot currently on disk reproduces: the
only `content/backup/` snapshot available (`20260901-content`) resolves
only 7 of 48 rows against a fresh extraction, and the script refuses a
partial ground truth by design (silently scoring against a subset would
misreport as clean). This is a gap in what content survives on this host
between benchmark runs, not a fusion result -- recorded here rather than
worked around, so a future run with a matching snapshot can fill it in
without re-deriving why it was missing.

**Query-shape addendum (part of B5, independent of fusion).** Added one
assertion-form template ("this paper's contribution is {keywords}") to
`bench_retrieval_keyword_selfretrieval.py`'s `forms` query-shape sweep,
re-measured on the same 256-row ground truth: recall@5 0.7148 / nDCG@5
0.6499, against the keyword baseline's 0.8047 / 0.7321 -- a real drop, not
a null result. The wrapping words ("this paper's contribution is") are not
fully absorbed by `_query_terms`' stopword filter the way "what is" is,
so BM25 scores against extra terms the correct document does not
necessarily contain. Recorded as a genuine finding about assertion-shaped
declared queries, not folded into the fusion decision above.

Reproducing:

```
cp /workspace/config.toml .   # worktree only; gitignored per-host data
CONTENT_DIR=/workspace/content BIB_FILE=/workspace/papers/bibliography-groups.bib \
  .venv-full/bin/python bench/bench_retrieval_fusion.py \
  --only self-retrieval --tag <tag>
CONTENT_DIR=/workspace/content BIB_FILE=/workspace/papers/bibliography-groups.bib \
  .venv-full/bin/python bench/bench_retrieval_fusion.py \
  --only live-logged --tag <tag>
```

Records: `bench/results/2026-09-04-retrieval-fusion-self/fusion.json`,
`bench/results/2026-09-04-retrieval-fusion-live/fusion.json`.

### 2026-09-04: would a figure-similarity tier (#659) catch a draft figure redrawn from a source's?

`bench/bench_figure_similarity.py`. Host: 1x NVIDIA A40 46GB (of 6 on
the box), CUDA 13.2, driver 595.58.03; `transformers` 4.57.6 (the floor
of the `>=4.57.6,<4.58.0` window `adapters` pins in `pyproject.toml`).
Corpus: `content/docling/*.figures.json`, 497 files, **6,541** indexed
figure crops on disk -- not the 8,769 the issue's own measurement of
`content/docling/` PNGs quoted; that count is every extracted picture,
this one is only those a real `.figures.json` still names (globbing
PNGs directly would also pick up whatever fell under the enrichment
layer's own junk floor and was never indexed, and would have no route to
the paper's own figure number -- #659's own checklist requires that
over a docling picture ordinal).

**Method, in the order a broken pipeline would be found first:**

1. **Identity control.** A real crop, decoded fresh a second time, must
   be its own nearest neighbour among all 6,541. **Passed for both
   encoders**: self-cosine 0.99999-1.0, self-rank 1. The pipeline itself
   is sound; anything below is a property of the signal, not a bug.
2. **The cross-paper false-positive floor**, masked two ways found
   necessary only by running the first draft of this script:
   - By **paper**, not citekey -- the ledger's own `title`, since 55 of
     642 ledger items (2026-09-04) share a title with another citekey
     (the same PDF attached to a bib entry twice, e.g.
     `abbiati_modelling_2024`/`-1`/`-2`).
   - By **exact byte content** as well. A first run at `--sample 200`
     pinned the floor's p90-p99 at cosine 1.0 even with paper-masking
     on; the cause was **95 groups of byte-identical crops that span
     different paper titles**, so both are now excluded
     (`_assign_content_groups`), alongside the paper mask.
   - **Even after both exclusions, the floor's tail still sits at
     cosine ~1.0** for both encoders (CLIP p95 0.9989, p99 1.0; SigLIP
     p95 0.9977, p99 1.0). Inspecting the actual top pairs behind that
     tail (not just their score) found the dominant cause is **the
     corpus itself double-counting one document**, not two authors
     independently drawing the same standard diagram: `fitzgerald_
     engineering_2024-1` is the whole edited book "Engineering Digital
     Twins", and `kulik_security_2024`, `frasheri_system_2024` and
     `esterle_autonomous_2024` (each with its own `-1` duplicate, see
     point 2's bullet above) are chapters *of that same book*, catalogued
     separately in `papers/bibliography.bib` with their own titles. Their
     shared figures carry byte-identical captions ("Fig. 13.4: Denial of
     Service attacks within a DT-enabled system" on both sides, for
     instance) but are not byte-identical PNGs -- rendered from two
     different source PDFs (the standalone chapter vs. the compiled
     book) at slightly different geometry, so `_assign_content_groups`'s
     exact-hash mask cannot catch it, and it reads as "two independent
     papers, cosine 1.0". **This is a corpus-cataloguing confound, not
     evidence about how similarly independent authors draw a diagram**,
     and this benchmark has no general way to detect "this citekey is a
     chapter reprint of that citekey" from title text alone -- so the
     honest position is that **the floor's true tail, with book/chapter
     duplication removed, is not established here**; treat the reported
     percentiles as an upper bound on the noise, not a clean measurement
     of it.
3. **Recall on a graded planted case.** Four citekey-free TikZ fixtures
   under `bench/fixtures/figure_similarity/`, redrawing
   `karabey_aksakalli_deployment_2021`'s Fig. 1 ("Conceptual model for
   microservices", a UML box-and-arrow class diagram -- chosen because
   it redraws simply, not because it is representative of every figure
   this corpus has). `source_rank` is on the fixture's own scale (rank
   among all 6,541 crops for that one query) and is **not comparable to
   the floor above** -- a rasterised TikZ figure and a PDF-rendered crop
   occupy different similarity bands regardless of content, confirmed by
   every fixture's own top-1 score sitting below the floor's p90. The
   comparable baseline is **chance**: with 6,541 crops, a uniformly
   random score lands at a median rank of ~3,271.

   | fixture | CLIP: source score / rank (of 6,541) | SigLIP: source score / rank |
   |---|---|---|
   | `faithful_trace.tex` (same boxes/labels/edges, source's own rounded pale-yellow UML style) | 0.860 / 133rd | 0.864 / **1st** |
   | `traced_redraw.tex` (same boxes/labels/edges, plain white-rectangle style) | 0.822 / 182nd | 0.817 / **5th** |
   | `relabelled_redraw.tex` (same topology, generic labels) | 0.830 / 264th | 0.709 / 447th |
   | `original_diagram.tex` (unrelated, same genre -- negative control) | 0.685 / 1,128th | 0.716 / 576th |
   | *(chance)* | -- / ~3,271 | -- / ~3,271 |

   **A rendering bug retracted the first numbers.** The TikZ-to-PNG
   wrapper originally used bare `\documentclass{article}`; a figure wider
   than that page's default text width does not just spill into the
   margin -- pdfium rasterises exactly the PDF's own MediaBox, so content
   past the page edge is **silently absent from the PNG**, not merely
   crowded. The first run's `traced_redraw`/`relabelled_redraw` fixtures
   (both ~16cm wide) were being scored with their three rightmost boxes
   missing borders and text, and reported CLIP/SigLIP ranks of
   127th/16th and 185th/397th -- numbers that looked like a measurement
   and were actually of a different, truncated figure. Fixed by wrapping
   every fixture in a fixed 40x30cm page (`_TEX_WRAP`) before rasterising,
   confirmed by re-rendering all four fixtures and checking every node
   is present. **The table above is the corrected re-run**; the retracted
   numbers are not reproducible and should not be quoted.
   `faithful_trace.tex` is new in this re-run, added because the first
   fixture set never tested a redraw matching the source's actual visual
   idiom (rounded corners, pale-yellow fill) rather than a generic plain
   rectangle.

   **This is the decision-relevant number, and it now points the other
   way.** SigLIP puts the style-matched trace **1st of 6,541** -- ahead
   of every other crop in the corpus, by a real margin (0.864 vs. the
   next-best 0.829, wider than the gap between any other two ranks in
   its own top-5) -- and the differently-styled-but-same-label
   `traced_redraw` **5th**, both comfortably inside a top-10 review list
   and far above chance (~3,271). CLIP is markedly weaker on the
   identical fixtures (133rd, 182nd) -- real signal, well above chance,
   but not inside any list a reviewer would actually work through.
   Genericizing the labels collapses SigLIP's signal almost to the
   negative control's level (447th vs. 576th, against 1st/5th for the
   label-preserving fixtures) -- most of what SigLIP is keying on is the
   source's own label content (or the ink volume it puts on the page;
   the two are not separated by this fixture design), not pure geometric
   structure. That is a real limitation, not a null result: it means
   this tier would catch the common case of a redraw that keeps the
   original's text (the "box-ified copy-paste" TIKZ-STYLE.md's own
   "Literal copying" bullet describes), and would not catch a redraw
   that also invents new labels.
4. **Encoder choice.** Both a CLIP-class (`clip-ViT-B-32` via
   `sentence-transformers`) and a SigLIP-class encoder
   (`google/siglip-base-patch16-224`, vision tower only -- see the bench
   script's own docstring for why `AutoProcessor` cannot be used
   directly under this project's dependency set) load and encode under
   the `transformers` pin. **SigLIP is the clear choice** on these
   fixtures -- 1st/5th against CLIP's 133rd/182nd on the two
   label-preserving cases -- though this is still two fixtures on one
   source figure, not a general encoder benchmark.
5. **The perceptual-hash prescreen** (8x8 average-hash, no new
   dependency) **cannot function as a screen at this resolution**: its
   cross-paper floor saturates at the maximum possible score (64/64) by
   the 90th percentile, for both encoders' crop sets alike (the hash
   does not depend on the encoder) -- meaning at least 10% of this
   corpus's crops have a bitwise-identical-or-near average-hash match to
   some unrelated paper's crop, purely from 64 bits being too coarse a
   fingerprint for line-art diagrams that are mostly white background.
6. **Cost.** Decoding all 6,541 crops: ~250-260s. Encoding: 239.5s (CLIP,
   36.6ms/crop) / 250.9s (SigLIP, 38.4ms/crop) on one A40. A one-time
   corpus index build costs under 9 minutes wall clock; a single
   draft-figure query against a built index is one encode call
   (~20-40ms) plus one matmul against ~6,500 vectors -- not the cost
   axis that would decide this.

**What this does not measure**, beyond what the bench script's own
docstring already says: it is two label-preserving fixtures on one
source figure, chosen because it redraws simply as boxes and arrows --
this corpus is mostly photographic and plot-heavy figures, which may
embed very differently and were not tested here. Whether "reacts to
label text" versus "reacts to ink volume" can be told apart needs a
fixture that varies one without the other, which none of the four here
do. The negative control is also not aspect-matched to the other three
-- `original_diagram` rasterises to a ~11:1 strip (a linear pipeline
layout), against ~1.8:1 for the other three (a hub-and-spoke layout);
both encoders resize to a square, so its low rank is partly an artefact
of that shape mismatch, not only of its unrelated content. This does not
weaken the headline finding -- SigLIP's rank-1 result is an absolute
statement (highest cosine of any of the 6,541 crops, by a real margin
over the next-best) that does not depend on the negative control at all
-- but the *ratio* between the positive and negative ranks should not be
read as a clean effect size.

**Recommendation: a narrowly-scoped ship.** Build the tier on SigLIP,
not CLIP, and describe it in `docs/PLAGIARISM.md`/`docs/TIKZ-STYLE.md`
for exactly what it was measured to do: surface, inside a realistic
top-10, a redrawn figure that keeps the source's own text labels --
common enough to be worth catching, and the literal case
TIKZ-STYLE.md's "Literal copying" bullet already names. It does **not**
extend to a redraw that also relabels its boxes; that case is
indistinguishable from organic same-genre noise here (rank ~450 of
6,541, the same neighbourhood as the unrelated negative control) and
remains entirely a human-judgement matter, exactly as it is today. Ship
it ranked and unbanded, per #659's own design and
[docs/PLAGIARISM-DESIGN.md](../docs/PLAGIARISM-DESIGN.md)'s precedent --
nothing measured here argues for a threshold, and the floor's true tail
(point 2 above) is not clean enough to tune one against regardless.
Before implementation: (a) re-verify the floor with a same-book/chapter
detection this benchmark did not attempt, since the current tail is
contaminated by corpus duplication and may be tighter than reported once
that is excluded; (b) test on a photographic or plot-style figure before
claiming the tier generalises past box-and-arrow diagrams.
[plans/659-figure-similarity-tier.md](../plans/659-figure-similarity-tier.md)
carries the file-structure plan for this, and its Outcome section
records this paragraph as the decision.

Reproducing: `.venv-full/bin/python bench/bench_figure_similarity.py
--tag <tag> --encoders clip,siglip` needs
`content/docling/*.figures.json` + crops on disk (the `enrich`
Poetry group's `docling_images` stage) and a working `pdflatex` +
`pypdfium2`; raw per-encoder records are in
`results/2026-09-04-figure-similarity/` (the `embeddings_*.npy` cache
beside them is gitignored dev-iteration state, not evidence).

## 2026-09-04: the #610 benchmark run (B1-B14)

Everything below was measured in one run on **2026-09-04**, at version
**6.68.0**, against a corpus synced fresh from `papers/bibliography-groups.bib`
in a clean worktree. It exists to answer
[#610](https://github.com/prasadtalasila/chitragupta/issues/610), which
lists fourteen measurements the paper's Evaluation section needs and does
not have.

**Read these three caveats before quoting any number in it.**

- **Six A40s, not four, and a newer driver.** Every section above this
  one was measured on `4x NVIDIA A40, driver 555.42.02`. This host has
  **six**, on driver **595.58.03**. Allowed CPUs are 96, the same as the
  2026-08-30 run and twice what everything before it used. Any parse,
  parallelism or GPU figure here is therefore **not like-for-like** with
  anything above.
- **A different parse.** [#632](https://github.com/prasadtalasila/chitragupta/issues/632)
  landed tables and decoded formulae as anchored passage units after the
  2026-08-30 run. Passage offsets moved again, which matters for every
  arm scored against a committed `labels.json` -- see the standing note
  the 2026-08-30 section already carries about that.
**B5 is not in this run.** It was measured independently while this run
was in flight and landed in #660 -- see
["does fusing BM25 with dense retrieval beat BM25 alone?"](#2026-09-04-does-fusing-bm25-with-dense-retrieval-beat-bm25-alone-b5-610-decides-617)
above, which declines the fusion route. This run reached the same
decline against the *shipped* embedding model rather than MiniLM-L6, and
that corroboration is recorded here rather than as a second script and a
second set of numbers saying the same thing.

- **The corpus.** 642 ledger items, **497 parsed** (13,230 pages), 145
  without a PDF attachment (50 no file field, 1 path gone, 94 non-PDF
  attachment). docling 2.117.0, torch 2.7.1+cu126, Python 3.13.5. The
  sync itself: **640.9s at 24 workers with OCR on**, 20.64 pages/s, 0
  failed.

### 2026-09-04 (B8): prompt economics, measured over 21 drafts instead of estimated over one

Two claims this project makes, both previously resting on a single
example, re-measured by `bench/bench_prompt_economics.py` over **every
draft that has a dossier** -- 21 of them, 5,375 to 18,061 words.
Characters throughout, converted at the four-characters-per-token
figure `docs/TOKENS.md` uses.

**The rewrite arm replaces an estimate with a measurement, and the
estimate was low.**

| words | sections | whole-file tokens | median section | ratio |
| ---: | ---: | ---: | ---: | ---: |
| 5,375 | 14 | 8,910 | 635 | 14.0x |
| 5,723 | 14 | 9,594 | 672 | 14.3x |
| 11,468 | 43 | 18,196 | 316 | 57.7x |
| 14,888 | 54 | 22,664 | 352 | 64.3x |
| 18,061 | 58 | 26,898 | 377 | 71.4x |

Across all 21: whole-file rewrite **median 18,196 tokens** (8,910 to
26,898), median section **316 tokens**, ratio **14.0x to 78.8x, median
58.1x**. The paper's "an estimated 4.6k-token whole-file rewrite" is
about **4x low** at the median of this set, and low against *every*
draft in it -- the estimate was taken on material shorter than anything
measured here.

**The dispatch arm does not reproduce, and the reason is not the
mechanism.** `docs/TOKENS.md` reports 15,660 characters of pasted
evidence against 901 characters of dispatch line -- **17.4x** -- from one
report, with a dossier "built from its own citations" for the
measurement. Over the 21 real dossiers:

| | |
| --- | --- |
| Sections examined | 899 |
| Sections that resolved to an evidence payload | **20** |
| Sections that cite sources with **no block in `evidence.md`** | **304** |
| Sections citing nothing (an honest zero on both sides) | 569 |
| Draft headings that are not a `sections.md` row | 6 |
| Drafts producing any payload at all | **2 of 21** |

On the two drafts that produce one, the ratio is **1.06x and 0.52x** --
that is, pasting is *cheaper* than the pointer on one of them. The
aggregate over all 21 is 15,776 characters pasted against 212,683
dispatched, **0.07x**.

**What this does and does not say.** It does *not* contradict the 17.4x:
that figure is reproducible on a dossier whose `evidence.md` carries a
block per citekey, and `chitragupta.draft dossier brief` does exactly
what it claims when one exists. What it says is that **no real dossier in
this project carries those blocks** -- 304 sections cite sources the
dossier never transcribed -- so the saving the dispatch pointer was
designed to deliver is, on this project's own material, unrealised. That
is a fact about how the dossiers were written, not a defect in
`brief`, and it is filed as its own issue rather than fixed here.

The zeros are classified rather than summed for exactly this reason: a
script that reported "0 characters pasted" without separating
*nothing to paste* from *nothing transcribed* would have read as a 100%
saving.

### 2026-09-04 (B1): parse throughput, like-for-like at last

`bench/sweep_sync.py`, whole corpus from an empty ledger per point, 6
GPUs, OCR off unless stated. 497 PDFs, 13,308 pages.

| workers | wall | speedup | efficiency | host CPU |
| ---: | ---: | ---: | ---: | ---: |
| 1 | **2,533.2s** (42m 13s) | 1.00x | 100% | 3.2% |
| 4 | 630.6s | 4.02x | 100% | 8.1% |
| 8 | 338.6s | 7.48x | 94% | 15.6% |
| 12 | **240.5s** (4m 01s) | 10.53x | 88% | 21.1% |

**The serial baseline reproduces.** 2,533s here against the 2026-08-30
run's 2,569s (42m 49s) -- 1.4% apart, on a different GPU count and a
parse that gained tables and formulae in between. The B1 gap #610 names
("no like-for-like re-run exists") is closed: the 55m 30s and 42m 49s
rows were different configurations, and this run confirms the later one
is the current cost.

**The efficiency curve is unchanged** -- 100%/94%/88% at 4/8/12, the same
shape every sweep since 2026-08-04 has found.

OCR on against off, at two worker counts:

| workers | OCR on | OCR off | ratio |
| ---: | ---: | ---: | ---: |
| 12 | 749.2s | 242.3s | **3.09x** |
| 24 | 636.8s | 167.7s | **3.80x** |

Going 12 -> 24 workers buys 1.18x with OCR on and 1.44x with it off: the
OCR stage is CPU-bound, so it is what stops the extra workers paying for
themselves.

Per-document, over the 16-PDF page-stratified sample (942 pages, images
on, converter reused):

| device | total | s/page |
| --- | ---: | ---: |
| 1 process, GPU | 372.8s | **0.396** |
| 1 process, CPU only | 987.3s | **1.048** |

CPU-only is **2.65x** the GPU cost per page here, against the 3.2x the
2026-08-02 sample reported -- the gap has narrowed, but the ordering and
the order of magnitude both hold.

**One thing to chase, not a throughput finding.** Every `sweep_sync.py`
row exited **rc=1 with `failed=0`**. That is the suspicious-sync guard
firing on the two documents whose word boundaries the parser lost
(`noauthor_about_nodate`, `noauthor_asset_nodate`), which the main sync
also warned about. A clean 497-of-497 parse that exits nonzero is
defensible as designed, but it means **no sweep row can be distinguished
from a failed one by exit code alone**, which is worth an issue.

### 2026-09-04 (B2): reproducibility at n = 300, and it got worse

`bench/repro_check.py --sample 300 --workers 12 --gpus 1,6 --repeat 2`.
300 documents, 5,025 pages, 36 page-count outliers excluded by the
Tukey fence, as the recorded run did.

| arm | documents differing (of 300) | rate | 2026-08-30 |
| --- | ---: | ---: | ---: |
| same configuration, 1 GPU | **0** | 0% | 0 of 300 |
| same configuration, 6 GPUs | **5** | **1.67%** | 0.33% |
| across configuration (1 vs 6 GPUs) | **7** | **2.33%** | 0.67% |

**Single-GPU determinism holds; multi-GPU non-determinism is up roughly
five-fold.** The qualitative contract in `docs/ARCHITECTURE.md` is
unchanged and still correct -- same configuration on one GPU reproduces
exactly, more than one GPU does not -- but the *rate* is no longer the
one the paper quotes. Two things changed together and this run cannot
separate them: the host went from 4 GPUs to 6, and #632 added tables and
decoded formulae as passage units, which are new material for a
floating-point difference to land in. Both the `.txt` and the passage
spans move, so this is not confined to the sidecar.

The wall clock either side: 1 GPU 196.9s/193.3s, 6 GPUs 111.8s/109.5s.

**The confound above is still unseparated, and the 2026-09-07 run does
not separate it.** That run was set up as the missing 4-GPU arm on the
current parse and turned out not to be on the same parse at all -- see
the B2b section below. Every number in this section stands: it is the
last repro record taken with formula decoding off, and its comparison
against 2026-08-30 is like-for-like.

### 2026-09-07 (B2b): the single-GPU counterexample, and the pin that was missing

`bench/repro_check.py --sample 300 --workers 12 --gpus 1,4 --repeat 2`
(record: `bench/results/2026-09-07-repro-300-gpu4/repro.json`). Same 300
citekeys as B2 and as 2026-08-30, drawn by the same rank sample.

| arm | `.txt` | sidecar bytes | spans | **texts** |
| --- | ---: | ---: | ---: | ---: |
| same configuration, 1 GPU | **1** | 5 | **1** | **1** |
| same configuration, 4 GPUs | 5 | 55 | 5 | **4** |
| across configuration (1 vs 4 GPUs) | 5 | 67 | 5 | **4** |

The single-GPU row is the point: `qi_enabling_2021` parsed to **217
passages on one run and 216 on the other**, at the same 12 workers on
the same one card, and the difference reaches the passage *text* -- the
level a reviewer is actually shown. Every earlier arm had that row at
zero.

**Read as a re-run of B2, this record is invalid, and the reason is a
defect in the harness rather than anything about the parser.** Two
things gave it away. The wall clock is ~8x B2's on the 1-GPU arm
(1577.2s/1611.6s against 196.9s/193.3s) and ~5.4x on the 4-GPU one, at
an identical sample and worker count. And of the 300 documents, **85
disagree with B2's single-GPU parse in `.txt`** -- not 1, 85 -- with the
span count rising in **all 85 and falling in none** (min +1, median +4,
max +74), while the remaining 215 are byte-identical in both `.txt` and
passage text. A monotone one-directional gain in 28% of a corpus is the
signature of a different parse, not of the run-to-run wobble this script
measures, which scatters both ways (217/216, 390/391, 507/506 in this
very record).

The prediction that identifies it: those 85 should be exactly the
documents that contain equations. They are. **All 85 contain `$$`
decoded LaTeX and none of the 215 does** -- so the cause is #655's
`[parser].formulas`, which reached this host's `config.toml` as
`formulas = true` on 2026-09-04 and turns
`<!-- formula-not-decoded -->` into the equation. `repro_check.py`
pinned `PARSER`, `PARSER_OCR`, `PARSER_WORKERS` and
`PARSER_STALL_TIMEOUT` per run precisely so an arm would not inherit the
host's parse settings, and a setting added after that block was written
was never added to it.

A second, independent problem, and it reaches every arm rather than one:
`g1-r1` started with **card 0 at 42% utilisation and 917 MiB held by a
foreign process** where `g1-r0` started idle, and `g4-r0` started with
431 MiB where `g4-r1` was idle. **All three of this record's pairs were
unevenly contended.** The harness captured that in `gpu_state_before`
from the beginning and nothing read it. Contention is the axis this
script varies, so no pair here ran under the same treatment on both
sides -- which is a second reason not to read the 4-GPU rows as B2's
numbers moving.

Replaying the check added here over the three committed records puts
2026-08-30 and 2026-09-04 clean on all six pairs and flags all three of
2026-09-07's, which is the discrimination it needs to be worth having.
2026-08-30 is the case that decided its design: card 0 held 1925 MiB in
**all four** of its arms, so an "was the host idle?" test would have
condemned the very record this section compares against. Identical
occupancy on both sides of a pair is a constant, and a constant is
controlled; what invalidates a pair is the occupancy arriving on one
side only.

**What survives.** The same-configuration comparison is internal to the
record -- both members ran formulas-on, both at 12 workers on one card
-- so the counterexample stands for the configuration it was taken in: a
**formulas-on** single-GPU pool is not exact. One document in one pair
is enough to refute "reproduces exactly" and nowhere near enough to
publish 0.33% as a single-GPU rate; #723 says so itself and is right to.

**And the narrowness of that turned out not to matter.** This section
first closed by saying the finding held only for a configuration the
contract does not describe, and asked for a formulas-off arm to settle
it. That arm was run the next day and is the B2c section below: the
default parse, on an idle host, at four times the pair count --
**single-GPU parsing is not exact there either.** So this record's
headline was right about the parser and wrong about its own standing,
which is a better outcome than the reverse and is not a reason to
soften what follows: the arm still could not have shown it, and reading
a valid conclusion off an invalid comparison is luck rather than
method.

**What does not survive.** #695 asks for a 4-GPU arm on the current
parse to separate the host's 4-to-6-card change from #632, and this is
not one. That confound is exactly where B2 left it.

**Fixed here, in the harness rather than in prose.** Parser settings
that decide what the parse *contains* now live in one
`PINNED_PARSER_ENV` block, `formulas` included, and every run records
what was pinned beside the resolved value of what was not.
`unpinned_parser_settings()` asks `chitragupta.core.config` which
`[parser].*` settings exist and refuses to run against one this module
has not classified, so the next such setting stops the matrix on its
first invocation instead of costing four arms and a record. Foreign GPU
load is now an integrity complaint rather than an unread field, raised
per *pair* on a difference between its members rather than per arm on
absolute occupancy. `sweep_sync.py` had the identical gap and is pinned
too; no published throughput row is affected, because its last run
predates the flip.

The pin was verified the way it can go vacuous: reading
`config.PARSER_FORMULAS` against a `config.toml` that really does set
`formulas = true`, both with the environment variable and without it.
Unset reads `True`, pinned reads `False`. Against a default
`config.toml` the same check passes while proving nothing.

### 2026-09-08 (B2c): single-GPU parsing is not exact, measured under the pin

`bench/repro_check.py --sample 300 --workers 12 --gpus 1,4 --repeat 5`
(record: `bench/results/2026-09-08-repro-300-pinned/repro.json`), the
first repro run under `PINNED_PARSER_ENV`. Same 300 citekeys as
2026-08-30, B2 and B2b. `--repeat 5` gives **four** same-configuration
pairs per GPU count against a common reference arm, rather than one.

**It is comparable, and that was checked before anything was read off
it.** All 300 documents' `.txt` are byte-identical to B2's single-GPU
run -- the test B2b failed at 215 of 300. Wall clock is back on the
pre-#655 baseline too: 192.8s against B2's 196.9s.

| same-configuration pair, 1 GPU | `.txt` | sidecar bytes | spans | **texts** |
| --- | ---: | ---: | ---: | ---: |
| `g1-r0`~`g1-r1` | 0 | 12 | 0 | **0** |
| `g1-r0`~`g1-r2` | **1** | 9 | **1** | **1** |
| `g1-r0`~`g1-r3` | 0 | 10 | 0 | **0** |
| `g1-r0`~`g1-r4` | 0 | 10 | 0 | **0** |

**`docs/ARCHITECTURE.md`'s single-GPU claim is refuted in the default
configuration.** `qi_enabling_2021` parsed to **215 passages in `g1-r0`
and 216 in `g1-r2`** -- 12 workers on one card, `ocr` and `formulas`
both off, on an idle host. One differing document in 1,200
document-comparisons: a counterexample, and far too little to publish
0.08% as a rate. Note also that the sidecar was not byte-stable in **any**
of the four pairs, though in three only the `bbox` floats moved.

**Which passage, and by what mechanism.** #723 asked whether the extra
span is real content or a boundary that moved. It is the boundary, and
it is the mechanism this file and the architecture doc already describe
for the multi-GPU case rather than a new one. A reference to Zaccaria et
al. is one `list_item` in `g1-r0` and two in `g1-r2`, split after
"Proceedings of ASME" and before "Turbo Expo 2018". `list_item` goes 77
to 78 and every other label count is identical; the concatenated text
differs by the single character at the join. **The hazard is the one
that matters here: a reviewer shown the first half alone is shown a
citation truncated mid-venue.**

**Why contention is not the explanation, stated carefully.** A foreign
tenant arrived on card 0 partway through the matrix -- `g1-r0` to
`g1-r2` sampled idle at their start, `g1-r3` at 67% and `g1-r4` at 100%,
and it was still there after the run ended with nothing of this
benchmark left running. `gpu_state_before` is a **start-only sample**,
and `g1-r2`'s wall clock (206.1s against 192.8s and 195.4s) rises in the
same direction as the arms that followed, so onset partway through
`g1-r2` cannot be excluded and this is not a clean "both members were
idle" pair. What does the work instead is the pattern: **`g1-r3` and
`g1-r4` ran under heavy, measured contention and both agreed with the
reference at 215.** The arm that flipped is the one least affected. Load
on the card manufacturing the flip does not fit that.

| same-configuration pair, 4 GPUs | `.txt` | spans | **texts** |
| --- | ---: | ---: | ---: |
| `g4-r0`~`g4-r1` | 4 | 4 | **3** |
| `g4-r0`~`g4-r2` | 5 | 5 | **5** |
| `g4-r0`~`g4-r3` | 5 | 5 | **4** |
| `g4-r0`~`g4-r4` | 7 | 7 | **4** |

**On #695, this narrows the confound without closing it.** At the GPU
count held to 4 and the parse post-#632, the same-configuration
text-level count averages **4 of 300 (1.33%)** against 2026-08-30's **1
of 300 (0.33%)** at the same 4 cards. The rise survives holding the GPU
count constant, which disfavours the host's 4-to-6-card change as the
cause and points at the parse. It is not proof: **`g4-r0` is the left
member of all four pairs and it started at 99% on card 0**, so every
4-GPU number here inherits a contended reference arm, against a
2026-08-30 baseline that had none. This arm swapped one confound for
another rather than removing it. The single-GPU half does not have that
problem -- `g1-r0` was idle, so all four 1-GPU pairs share an
uncontended reference -- which is why it is the stronger half of the
run.

**The complaint added in this cycle fired on this very run**, on the
four pairs whose members started under different load, which is what it
is for. Two of those four were the clean-result pairs, so it is not
merely restating the findings.

**Superseded on the interpretation, 2026-09-08b, and the contention this
section argued past turns out to matter.** The competing GPU work was
another worktree's session, not an outside tenant; once it finished, the
identical matrix was re-run on a genuinely idle host with **zero**
integrity complaints. Single-GPU passage *text* came back stable at 0 of
1,200 comparisons there, against the 1 here. So the argument above --
that the heavily-contended arms being clean rules contention out -- does
not survive: `g1-r2`'s elevated wall clock was the better signal, and
this section under-weighted it. The B2d section below has the quiet
numbers and what they do to every rate in this file. **This record still
stands as the contended arm of that contrast**, which is what makes the
comparison possible at all.

### 2026-09-08b (B2d): the quiet-host arm, and what it does to every rate in this file

`bench/repro_check.py --sample 300 --workers 12 --gpus 1,4 --repeat 5`
(record: `bench/results/2026-09-08b-repro-300-quiet/repro.json`), the
same command as B2c on the same 300 citekeys, run after the competing
worktree session finished. **Zero integrity complaints**: all ten arms
started idle and the wall clocks are tight (1 GPU 190.9-198.0s, 4 GPUs
109.9-111.2s), against B2c's 192.8-247.1s drift.

**Single-GPU, and it separates by level.** Four pairs, 1,200
document-comparisons, default parse:

| pair | `.txt` | sidecar bytes | spans | **texts** |
| --- | ---: | ---: | ---: | ---: |
| `g1-r0`~`g1-r1` | 0 | 6 | 0 | **0** |
| `g1-r0`~`g1-r2` | 0 | 6 | 0 | **0** |
| `g1-r0`~`g1-r3` | 0 | 6 | 0 | **0** |
| `g1-r0`~`g1-r4` | **1** | 10 | **1** | **0** |

So `docs/ARCHITECTURE.md`'s "reproduces exactly" is still false on one
GPU -- the sidecar moved in every pair and one span record flipped --
but **the quotable passage held still in all 1,200**. B2c's text-level
flip is not reproduced here, and **the claim that a quotable passage
moves on a single GPU in the default configuration is retracted.**

**The one span flip is a label, on the boundary that decides whether a
passage exists.** `singh_enabling_2024` came back with 405 spans in
both runs; index 16, the line "P. Singh et al.", is `section_header` in
one and `text` in the other, byte-identical, same page. Both are in
`PASSAGE_LABELS`, so nothing quotable changed. One category further --
`page_header`, which is *not* in `PASSAGE_LABELS` -- and the record
would have disappeared without trace. That is a running header the
classifier is genuinely unsure about, which is exactly where a flip
stops being cosmetic. `repro_check.py`'s docstring predicted this shape
from a cross-configuration observation; this is a same-configuration,
single-GPU instance of it.

**And the headline, which is about this file rather than about docling.**

| record | GPUs | pairs, text level |
| --- | ---: | --- |
| 2026-08-30, pre-#632 | 4 | `[1]` |
| 2026-09-04, post-#632 | 6 | `[5]` |
| 2026-09-08 (B2c), contended | 4 | `[3, 5, 4, 4]` |
| 2026-09-08b (B2d), quiet | 4 | `[0, 1, 6, 4]` |

**Eight pairs at one fixed post-#632 4-GPU configuration gave 0, 1, 3,
4, 4, 4, 5, and 6 differing documents.** Every record before today ran
`--repeat 2`, which is **one pair per configuration** -- so 0.33%,
0.67%, 1.67% and 2.33%, every rate this harness has ever published, is a
single draw from a distribution that spans nought to six. A baseline of
one pair reading 1 sits inside that range, and two of these eight pairs
read 1 or less.

**So #695's five-fold rise is not established, and the fix is not a
different number.** The comparison is one pair against one pair. This
file's own ["Power, stated plainly"](#power-stated-plainly) says as much
in advance about small counts; it had not been applied to the
same-configuration control itself. The recommendation to the paper
therefore firms up rather than changing: **stop quoting a rate.** The
qualitative contract -- more GPUs, less reproducible; one GPU is better
but not exact -- is what the evidence supports.

It also does not clear #632. Holding the card count at 4 the quiet mean
is 2.75 against the pre-#632 pair's 1, which is the direction #695
suspects, but a single pre-#632 pair cannot establish a baseline when
the per-pair spread is this wide. Settling it needs `--repeat 5` on a
pre-#632 checkout, not another post-#632 arm.

**One methodological note, because it recurred.** Three conclusions in
this cycle were drawn from a single observation and then revised: that
B2b's finding was confined to a formulas-on parse, that B2c's differing
pair was uncontended because both members sampled idle, and that a
quotable passage moves on one GPU by default. The common error is the
one the table above measures -- reading a rate off one pair. The pin and
`--repeat 5` are the two fixes, and they are the same fix twice: state
the configuration, then measure the variance before believing the mean.

### 2026-09-04 (B3): attempted, and not obtained

`bench/bench_pool_rebuild.py` is written, self-checks, and is committed.
It did not produce a measurement on this host: the **uninterrupted**
baseline arm -- the one that parses 12 documents with no worker kill
injected at all -- deadlocked in the process pool, sitting in `ep_poll`
at 0% CPU with its workers idle, and was killed after ten hours.

Recorded as a failure rather than dropped, because the shape matters: the
arm that hung is the *control*, so whatever this is, it is not the
injected kill and not the rebuild logic. The likely suspects are the
nested arrangement this script uses -- a `ProcessPoolExecutor` driven
from inside a `subprocess.run` child, against a throwaway `CONTENT_DIR`
-- rather than `_docling_pool.py` itself, which the real sync exercised
497 times in this same run without incident. **No claim about
pool-rebuild cost should be drawn from this section.** B3 remains open.

**Superseded 2026-09-07, and the diagnosis above is wrong on both
counts.** The nesting was not the cause, and the arm that hangs is not
the control. See the 2026-09-07 (B3) section below: every arm was
running over *zero documents*, because the throwaway `CONTENT_DIR` has
no ledger for `build_corpus()` to read. The rebuild arms work once that
is fixed. The watchdog arm hangs for a different, still-unfound reason.

### 2026-09-15: what a passage-level BM25 unit costs and buys (#769)

`chitragupta/core/draft/retrieval_passages.py` ranks the corpus layer's
reading-ordered paragraphs instead of whole documents, so that the object
that scored is the object handed back. Scored by
`bench/bench_retrieval_passage.py` against both ground truths above,
passage hits collapsed to citekeys with `collapse_to_citekeys` so
recall@5 means the same thing on both rows. Shipped defaults: cap 3,
floor 20. 497-document corpus, 47,355 indexed passages.

```bash
.venv-full/bin/python bench/bench_retrieval_passage.py \
    --tag 2026-09-15-retrieval-passage \
    --live-dossiers content/backup/20260901-content/dossiers/books/digital-twins-for-software-engineers
```

| arm | queries | recall@5 | nDCG@5 |
| --- | --- | --- | --- |
| keyword self-retrieval | 256 | 0.8086 -> **0.6914** | 0.7296 -> **0.5879** |
| live drafting logs | 96 | 0.8646 -> **0.7812** | 0.4729 -> **0.3261** |

**The recall loss is structural, not a tuning failure.** A document
pools every paragraph's evidence into one score; a passage stands alone.
A paper arguing the query diffusely across ten paragraphs loses to one
saying it once, emphatically, and collapsing back to citekeys afterwards
cannot recover what was never pooled. No cap or floor setting recovers
it: the floor sweep below moves recall by at most 6 points and never
past the document row.

| | document | passage, cap 3 |
| --- | --- | --- |
| hits beginning or ending mid-sentence | 99.8% / 99.8% | **16.4% / 13.5%** |
| hits carrying a page number | 0% / 0% | **100% / 100%** |
| distinct sources in top 5 | 5.00 / 5.00 | 3.72 / 4.16 |

(keyword arm / live-logs arm.) The first row is what the feature is for,
and it is measured the same way on both units rather than asserted of
either -- a document-unit snippet is a 500-character window, so it is cut
wherever 500 characters land.

**Source diversity is spent here, not gained.** The document unit is 5.00
of 5 *by construction* (one result per citekey), which no cap can beat.
At cap 1 the passage unit matches it and gives up its second-best
paragraph per source; at the shipped cap of 3 it recovers 3.72. So the
cap defends a property the smaller unit gave up.

**The token floor's default, swept at cap 3** (recall@5):

| floor | 1 | 10 | **20** | 40 |
| --- | --- | --- | --- | --- |
| keyword self-retrieval | **0.7539** | 0.7500 | 0.6914 | 0.7148 |
| live drafting logs | 0.7083 | 0.7500 | **0.7812** | 0.7708 |

The arms disagree, and the disagreement has the same cause as the one
[the reference cut ran into](#2026-08-16-retrieval-quality-with-a-ground-truth-no-retrieval-method-built):
the self-retrieval arm's query is *a paper's own author-assigned
keywords*, which is exactly the text that lands in short passages, so
that arm rewards admitting them. 20 is chosen on the live-logs arm,
whose queries are real drafting questions in prose, and the cost on the
other arm is recorded here rather than omitted.

**Cost per query**: 130 ms against the document unit's 34 ms (~3.8x),
same corpus, index warm.

**What this does not measure.** Whether a drafting session produces
better citations with one unit or the other -- that needs new human
judgements, and neither arm here can supply them (the fairness problem
the keyword arm was built for applies again). Nothing in this repository
switches unit on the strength of these numbers.

### 2026-09-07 (B4c): the converged set gets an honest number, and it is better than the one being retracted

`bench/bench_topic_converged_stability.py --repeats 10`, dropping 10% of
documents per resample and running the real stages each time. Baseline:
83 emergent topics, 129 converged, **98.0%** of documents in more than
one.

| arm | statistic | value |
| --- | --- | ---: |
| emergent, whole pipeline refit | adjusted Rand index | 0.4405 |
| converged | **omega index** | **0.6003** |
| converged | ARI over a constructed partition | 0.4021 *(do not quote)* |

**The retracted number was understating the converged set, not
flattering it.** Issue #697 says the 0.41 "should not be quoted" because
its partition is an artefact of a first-listed-topic rule at 98%
multi-membership -- correct, and the reason still holds. But the honest
statistic comes out at **0.60**, half again as high. The construction
rule was discarding real agreement: two runs that place a document in
overlapping-but-differently-ordered topic sets look like a disagreement
to a partition and like the agreement they are to omega.

**Why omega.** It is the standard generalisation of ARI to overlapping
clusterings: for each *pair* of documents it compares how many topics
the two share, chance-corrected the same way ARI is. It needs no
partition, and -- the property that matters as much here -- it is
label-free, so it survives topics being renamed between runs without a
matching step that would be one more arbitrary rule.
`bench_topic_converged_stability.py`'s self-check pins exactly that: on
two assignments differing only in their overlap, the partition ARI
scores 1.0 and omega scores 0.4.

**A cross-check worth noting.** The emergent arm here (0.4405, whole
pipeline refit) lands inside the 0.35--0.51 range B4b measures for the
same question on a different harness and a different document set (642
ledger items here against 497 with parsed text there). Two independent
implementations agreeing is the strongest evidence in either entry.

### 2026-09-07 (B4b): both stability arms, and the improvement that mostly is not one

`bench/bench_topic_depth.py --repeats 10`, 497 documents, the full grid.
`hdb` re-fits HDBSCAN on each 90% resample over a UMAP reduction fitted
once -- every stability figure this repository has published. `full`
re-fits UMAP per resample too, which is what the shipped stage does.

| n_nbr | n_cmp | mcs | ms | topics | outliers | topics/doc | hdb | full |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 15 | 5 | 10 | -- | 6 | 4% | 1.08 | 0.68 | 0.35 |
| 15 | 5 | 5 | -- | 26 | 32% | 2.05 | 0.76 | 0.39 |
| 15 | 5 | 3 | -- | 46 | 18% | 1.86 | 0.71 | 0.38 |
| 10 | 5 | 10 | -- | 13 | 20% | 1.55 | 0.56 | 0.35 |
| 10 | 5 | 5 | -- | 30 | 20% | 1.81 | 0.71 | 0.40 |
| 10 | 5 | 3 | -- | 57 | 16% | 1.48 | 0.65 | 0.35 |
| **10** | **5** | **3** | **2** | **79** | **13%** | **1.53** | **0.78** | **0.37** |
| 5 | 5 | 5 | 3 | 47 | 11% | 1.38 | 0.80 | **0.51** |
| 5 | 5 | 3 | 2 | 83 | 9% | 1.37 | 0.77 | 0.44 |
| 5 | 10 | 3 | 2 | 76 | 8% | 1.32 | 0.82 | 0.48 |

The shipped defaults are the bold row.

**The gap is the result.** `hdb` spans 0.56--0.82 across the grid;
`full` spans 0.35--0.51. Every setting loses roughly half its apparent
stability once UMAP is refitted, so most of the instability lives in the
dimensionality reduction and not in the clustering. That is issue #697's
claim, now measured across the whole grid rather than at one setting.

**Two things this says that #697 did not anticipate.**

First, **the 0.14 -> 0.80 improvement largely does not survive the
like-for-like measurement.** The old hardcoded settings score 0.35 on
`full` and the shipped defaults score 0.37 -- a difference with ten
resamples and no error bars, which is to say no measured difference at
all. The parameter change did buy something real, but it was topic
granularity (6 topics against 79) and outlier share, not stability. Note
also that the old settings score 0.68 on `hdb` here against the 0.14
recorded in #300: the corpus has changed since, so the two are not
comparable row for row -- the same trap the review-cost tables fell into
(see 2026-09-04 B11 and its 2026-09-07 correction).

Second, **the shipped defaults are not the most stable setting under the
arm that matches the stage.** `(10, 5, 3, 2)` scores 0.37 while
`(5, 5, 5, 3)` scores 0.51, `(5, 10, 3, 2)` 0.48 and `(5, 3, 2)` 0.44 --
all three `n_neighbors=5` rows beat all five `n_neighbors=10/15` rows,
which is a coherent signal rather than one lucky row: a smaller
neighbourhood makes UMAP less sensitive to which 10% of documents were
dropped. `(5, 10, 3, 2)` in particular has the best `hdb` (0.82), the
second-best `full` (0.48), the lowest outlier share (8%) and 76 topics
against the shipped 79 -- it is not obviously worse on any column here.

That is a defaults question, not a measurement one, and this entry does
not settle it: no claim is made about topic *quality*, which these
columns do not measure and which is the reason a default gets chosen.

### 2026-09-07 (B3): the rebuild arms, measured at last -- and the watchdog arm switched off

`bench/bench_pool_rebuild.py`, 6 documents through the real docling pool
at 3 workers, one run per arm.

| arm | docs | parsed | lost | pools built | seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| uninterrupted | 6 | 6 | 0 | 1 | 15.78 |
| worker-killed | 6 | 6 | 0 | 2 | 30.02 |

- **Rebuild overhead: 1.90x wall clock.** A SIGKILLed worker roughly
  doubles the run on this sample.
- **Documents lost to the kill: 0.** The rebuild rescued every document;
  nothing was dropped.
- **Pool narrowing converged: `[3, 1]`.** The pool was rebuilt once,
  from 3 workers to 1, and terminated rather than narrowing repeatedly.

**Read the 1.90x as an upper bound, not a corpus figure.** The baseline
is 15.78s over 6 small documents, so the rebuild's model reload is most
of what is being measured -- which is deliberate (that is the cost the
arm exists to price) but means the ratio would fall on a longer run
where parsing dominates. One run per arm, no repeats: this is a first
measurement, not a stable one.

**The stall watchdog is not measured, and the arm is now off by
default.** It does not terminate: given real documents *and* #726's
`terminate_workers` fix, it sat in `futex_wait_queue` for two hours
after the healthy documents were done. `--with-stall-arm` reproduces it.
So of #610's B3 questions this answers rebuild overhead, documents lost
and pool-narrowing convergence, and leaves cancellation latency open.
**Issue #698 stays open** for that arm.

What made the difference from the 2026-09-04 attempt: `_sample_docs`
reads the ledger from `CONTENT_DIR`, which the harness pointed at an
empty `mkdtemp`, so `build_corpus()` returned no rows and every arm ran
over zero documents. The throwaway directory is now seeded with the real
ledger -- and only the ledger, since `pdf_path` points under `papers/`,
so the arms still write every artefact into the tempdir and never into
the corpus they read.

### 2026-09-08: the stall watchdog hang, root-caused and fixed -- still unmeasured

The row above's "still hangs, given #726's `terminate_workers` fix" was
a correct observation pointed at the wrong layer. The actual mechanism:
`chitragupta/core/corpus/sync_pool.py`'s stall-timeout branch called
`executor.shutdown(wait=False, cancel_futures=True)` **before**
`pdf_text.terminate_workers(executor)`. `ProcessPoolExecutor.shutdown()`
sets `executor._processes = None` unconditionally -- even with
`wait=False` (CPython `concurrent/futures/process.py`, the block
dropping references "to reduce the risk of opening too many files") --
and `terminate_workers` reads that same attribute to find which OS
processes to signal. By the time it ran there was nothing left to kill:
the FIFO-blocked worker was never actually terminated, its death was
never observed by the executor's own manager thread, and that thread
then blocked in `mp.connection.wait()` forever waiting for a result that
would never arrive -- which is what hangs the interpreter's own atexit
join of it. `chitragupta/core/corpus/enrich/_docling_pool.py`'s and `sync_pool.py`'s
own `_drain_pool` KeyboardInterrupt handlers had the identical ordering
bug and are fixed alongside it.

Confirmed with a reproduction built from the real pieces -- the real
`chitragupta.core.corpus.pdf_text.docling_process_pool`, the real
`chitragupta.core.corpus.pdf_text.terminate_workers`, a real named FIFO opened by a
real worker process, no docling and no mocks -- instrumented with
`faulthandler` and a patched `wait_result_broken_or_wakeup` to pin the
exact three stuck frames (a worker sitting on `pipe_read`/`ep_poll`, the
manager thread in `mp.connection.wait()`, the main thread joining it in
`concurrent.futures.process._python_exit`). The old call order hung
every time; reordering the two calls resolved it every time, confirmed
by a red-then-green regression test
(`tests/cli/corpus/test_sync.py::TestStallWatchdog::test_terminate_workers_runs_before_shutdown_clears_the_processes`)
that fails on the old order and passes on the new one.

**What this does not do: run `arm_stall` itself and report a number.**
The host that diagnosed this has no docling installed, and a faithful
run needs it -- `arm_stall`'s worker is a separate interpreter, so the
reproduction above cannot be monkeypatched into standing in for a real
parse the way the rebuild arms' own tests do. So B3's stall-watchdog
cancellation latency is now **measurable, not measured**: `--with-stall-arm`
should terminate and report figures the next time this is run on a host
with the "enrich" group installed, rather than hang for hours. That run,
and the number it produces, is still owed.

### 2026-09-04 (B4): the converged topic set's stability, and where the instability actually lives

`bench/bench_topic_converged_stability.py`, 10 resamples dropping 10% of
documents, re-running the **real** stages (`run_topic_model` ->
`topic_seeding` -> `topic_converge`) per resample with their three
artefacts redirected to a throwaway directory.

| arm | mean ARI | range |
| --- | ---: | --- |
| emergent, whole pipeline refit | **0.4404** | 0.377 - 0.478 |
| converged, whole pipeline refit | **0.4066** | 0.325 - 0.549 |
| emergent, UMAP held fixed (`bench_topic_depth.py --repeats 10`) | **0.73** | -- |

**Read the third row against the historical 0.80 and the first row
against nothing.** `bench_topic_depth.py` fits UMAP once and refits only
HDBSCAN on each resample; this script refits *everything*, because that
is what the shipped stage does. On today's corpus the like-for-like
number is **0.73** against the recorded 0.80 -- a small decline on a
corpus that grew. The whole-pipeline number is **0.44**.

The difference between 0.73 and 0.44 is the finding: **most of the
instability is UMAP's, not HDBSCAN's.** A stability figure that holds the
dimensionality reduction fixed is measuring the easier half of the
question, and every stability number this project has published so far
does exactly that.

**The converged row needs its caveat read first.** `topic_set.json` is
multi-membership, so a partition has to be constructed before ARI is
defined, and this script takes each document's first listed topic. On
this corpus **98.4% of documents belong to more than one topic**, so that
partition is almost entirely constructed rather than observed. The 0.4066
is reported for completeness and **should not be quoted as the converged
set's stability**; the emergent rows are the ones with a real partition
underneath them. Baseline: 81 emergent topics, 127 converged.

### 2026-09-04 (B7): what shape the topic graph is

`bench/bench_topic_graph_shape.py`, over the 127-topic converged set.

| p | overlap edges | avg degree | avg clustering |
| ---: | ---: | ---: | ---: |
| 0.05 | 1,039 | 16.36 | 0.469 |
| 0.01 (shipped) | **759** | 11.95 | 0.460 |
| 0.001 | 551 | 8.68 | 0.478 |

| neighbours | semantic edges | avg degree | avg clustering |
| ---: | ---: | ---: | ---: |
| 3 | 105 | 1.65 | 0.456 |
| 5 (shipped) | **186** | 2.93 | 0.444 |
| 8 | 327 | 5.15 | 0.445 |

The shipped cell reproduces the stage's own output exactly (759 overlap,
186 semantic), which is the cross-check that says this script and the
stage agree about what an edge is.

**Average clustering barely moves** -- 0.44 to 0.48 across a p-value
sweep spanning two orders of magnitude and a neighbour count that triples
the semantic edge set. Edge *counts* are threshold-sensitive; the graph's
*shape* is not. These are the two metrics Xiang et al. report and this
repository did not have.

**The edge set survives a resample**, 20 bootstraps dropping 10% of
documents at the shipped setting:

| family | mean edge-set Jaccard | min |
| --- | ---: | ---: |
| overlap | **0.877** | 0.828 |
| semantic | **0.835** | 0.789 |

No edge family is an artefact of a handful of documents.

### 2026-09-04 (B10): the reuse tiers

**(i) The 13-vs-15 discrepancy is closed, and both numbers were right.**
`bench_paraphrase_hunt.py --crosscheck` with `--embed-record` attached,
over the 22 hand-judged close-paraphrase pairs:

| caught by | pairs |
| --- | ---: |
| embedding alone | 13 |
| embedding + exact | 2 |
| exact + skip-gram | 1 |
| **nothing** | **6** |

Tier 3 fires on **15 of 22**; 13 is the count where tier 3 is the *only*
tier that fires. The two recorded figures were answering different
questions. Quote **15/22** for "does tier 3 see it" and 13/22 for "does
tier 3 see what nothing else does".

**(ii) Tier 3 still has no precision number.** The precision arm returned
**182 findings, all 182 unlabelled**. The capability arm caught all four
graded rungs (verbatim by the exact tier, the other three by embedding),
so the tier works; what is missing is labels, and B9's instrument below
is what would supply them.

**(iii) Tier 2 after #548, and it is worse than recorded.** 12 skip-gram
findings over the 15-chapter book; 9 carry a label and **all 9 are false
positives -- precision 0.0**, against the 2/27 recorded on 2026-08-14.
**Do not quote 0.0 as tier 2's precision.** 18 of the committed labels
now match no current finding, so this is precision over the 9 that
happened to survive a re-parse, not over the tier's output. What can be
said without the labels: the finding *population* fell from 27 to 12,
which is consistent with #548's welded-word and stray-quote fixes
removing mechanical noise.

### 2026-09-04 (B11): all ten aids, and `union` priced at last

`bench/bench_review_cost.py`, the same five drafts as the 2026-08-27
table, median of 3 runs each through the real CLI at `--formats md`.
Milliseconds:

| words | dossier | prov | verbatim | cover | synth | figure | uncited | quote | agenda | support | all nine |
| ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,258 | no | 199 | 464 | 328 | 112 | 108 | 110 | 109 | 278 | 61,759 | **63,470** |
| 2,448 | no | 380 | 520 | 329 | 113 | 114 | 109 | 106 | 288 | 74,406 | **76,369** |
| 5,723 | yes | 159 | 21,375 | 339 | 110 | 494 | 118 | 107 | 557 | 34,968 | **58,230** |
| 10,003 | yes | 366 | 48,384 | 331 | 114 | 838 | 133 | 111 | 585 | 121,274 | **172,140** |
| 18,061 | yes | 310 | 42,088 | 333 | 113 | 644 | 146 | 110 | 642 | 88,107 | **132,496** |

**`union`: 135.2 ms** over the real 15-chapter `book.tex`, 3 clean runs.
That closes `docs/PERFORMANCE.md`'s "has not been measured" and confirms
the prediction it made: `union` is in `uncited`'s class, not
`verbatim`'s. It is the cheapest aid in the layer by two orders of
magnitude.

**`support` has roughly doubled**, on every draft, against 2026-08-27:

| words | support then | now | change |
| ---: | ---: | ---: | ---: |
| 1,258 | 33,464 | 61,759 | **+85%** |
| 2,448 | 40,832 | 74,406 | **+82%** |
| 5,723 | 21,160 | 34,968 | **+65%** |
| 10,003 | 62,292 | 121,274 | **+95%** |
| 18,061 | 45,902 | 88,107 | **+92%** |

`verbatim` moved only +4% to +18% over the same period. A review pass
over the largest draft now costs **2m 52s** against 1m 24s. Filed as
issue #693.

**Diagnosed 2026-09-07, and the reading above was wrong.** This entry
inferred from `verbatim`'s flat column that the cause was not a corpus
effect. It is one -- just not a corpus-*size* effect. `support` scores
one entailment pair per quotable passage of each cited source, while
`verbatim` fetches each source once, so a re-parse that segments the
same PDFs more finely moves one column and not the other. Over the two
of these five drafts that still exist, the pair count grew **1.67x** and
**1.49x** against the pre-2026-09-04 sidecars in
`content/backup/20260901-content/`, on a corpus unchanged at 497 parsed
documents and 145 without a PDF. That is a floor, not the whole effect:
the snapshot is 2026-09-01 and the baseline is 2026-08-27. No commit in
`chitragupta/core/review/` accounts for it -- #555 is a label lookup, and
#632's tables and formulae are under 1% of the premise units. See
`docs/PERFORMANCE.md`, "What `support`'s cost actually tracks".

Two columns are not comparable to the 2026-08-27 table by construction:
`coverage` requires a query and was run here with one fixed query
(`digital twin`) for every row, and `verbatim` is the `scan` mode.

### 2026-09-04 (B9): the claim-support rating instrument, built and unlabelled

`bench/bench_claim_support_labelling.py` builds B9's protocol -- five
score quintiles, 30 per stratum, three raters, order randomised across
strata, scores and strata withheld from the sheet -- and **computes no
statistic**, because no human has rated anything yet.

Building it surfaced a protocol problem worth recording: over the four
example reports the whole scored population is **71 findings**, fewer
than a *single* stratum needs. Drawing from the 15-chapter book instead
gives a pool of **862** and the full 30 x 5 = 150 item sample. Anyone
running B9 should draw from a book, not from the example reports.

Committed: `sheet.md` (rater-facing, blinded), `key.json` (the join
back), and one empty `ratings-<rater>.json` per rater. `--score` reports
Fleiss' kappa, pairwise Cohen's kappa, Spearman rho and the separation
medians once all three are filled; until then it names what is missing
and exits nonzero.

### 2026-09-04 (B14): the keyword pipeline reproduces on a fresh corpus

`bench/bench_keyword_pipeline.py`, the 2026-09-03e entry's four arms as
one command, coverage read off the stage's own `topic_seeds.json`.

| arm | phrases | coverage | 2026-09-03e | change |
| --- | ---: | ---: | ---: | ---: |
| topics only | 28 | **69.4%** | 69.4% | **0.0** |
| declared keywords only, uncapped | 168 | 98.2% | 97.6% | +0.6 pp |
| topics + keywords, uncapped | 184 | 98.8% | 98.2% | +0.6 pp |
| topics + keywords, shipped defaults | 62 | **88.7%** | 88.7% | **0.0** |

Two arms reproduce **exactly** and two are 0.6 pp higher, on a corpus
re-parsed under #632 with a keyword file the stage regenerated rather
than one carried over. #606's criterion is met: the shipped pipeline
reproduces the benchmarked coverage, so the paper may quote these.

### 2026-09-04: B6 and B12 were not run, and why

Both need a hand-authored ground truth that this run deliberately did not
generate:

- **B6** wants ~40 `(phrase, expected topic)` pairs stratified over the
  resolution ladder. `content/topic_gold.toml` holds the 5-phrase
  example. #610's own "Alternatives considered" declines generating that
  set with a model, and `docs/TOPIC-DISCOVERY.md` declines it separately;
  generating it here would inherit the corpus's vocabulary and measure
  the ladder against its own phrasing.
- **B12** wants >= 50 queries whose answer is provably outside the corpus
  and >= 50 whose answer is inside. Deciding "provably outside" for a
  646-entry library is the judgement the measurement rests on.

Both remain open, and neither is blocked on code.

### 2026-09-09 (#693): capping `support`'s premises works, and the lexical ranker does not

`bench/bench_support_topk.py`, sweeping
`claim_support.build_report`'s new `top_k` over the **two** 2026-08-27
drafts that still exist in `content/` -- the same two
`docs/PERFORMANCE.md`'s 2026-09-07 pair-count table used, and the same
two #693's diagnosis used. The other three rows
`bench_review_cost.DRAFTS` names are not on this content directory, so
this is n = 2, not n = 5. In-process, one loaded model shared by every
arm, `cross-encoder/nli-deberta-v3-base`.

**The cost half of #693 does not close here.** The mechanism is exactly
as cheap as the arithmetic promised, and it damages the report at every
k measured.

| draft | k | pairs | cut | scoring s | median delta | worst delta | argmax agreement | worst-20 kept |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| deep-research.md (1,258 w) | uncapped | 18,806 | 1x | 52.9 | 0 | 0 | 1.00 | 20/20 |
| | 128 | 2,944 | 6.4x | 17.8 | 0 | **-0.35** | 0.565 | 20/20 |
| | 64 | 1,472 | 12.8x | 12.9 | -0.031 | **-0.94** | 0.261 | 18/20 |
| | 32 | 736 | 25.6x | 9.4 | -0.031 | **-0.98** | 0.217 | 18/20 |
| | 16 | 368 | 51.1x | 4.8 | -0.097 | **-0.99** | 0.174 | 18/20 |
| | 8 | 184 | 102.2x | 2.5 | -0.099 | **-0.99** | 0.174 | 18/20 |
| survey.md (2,448 w) | uncapped | 27,952 | 1x | 62.2 | 0 | 0 | 1.00 | 20/20 |
| | 128 | 5,248 | 5.3x | 26.0 | 0 | **-0.86** | 0.585 | 18/20 |
| | 64 | 2,624 | 10.7x | 19.6 | -0.004 | **-0.94** | 0.439 | 18/20 |
| | 32 | 1,312 | 21.3x | 15.2 | -0.021 | **-0.98** | 0.317 | 14/20 |
| | 16 | 656 | 42.6x | 7.5 | -0.037 | **-0.98** | 0.195 | 15/20 |
| | 8 | 328 | 85.2x | 4.0 | -0.047 | **-0.98** | 0.146 | 14/20 |

**It reproduces, which is worth stating in this file.** The sweep was
run twice on the same host. Every pair count, score delta, argmax
agreement and reading-order figure below is **bit-identical** across the
two runs; the only cells that moved are three wall-clock seconds
(52.6/52.9, 25.9/26.0, 20.2/19.6). So unlike the parse-side records
above, nothing here is a single draw from a spread -- the entailment
scoring is deterministic on a quiet card, and only the timing column
needs reading as noisy. The table below is the second run, matching the
committed JSON.

**An incidental confirmation, and a stale table it exposes.** The
uncapped pair counts here are **18,806** and **27,952**, against the
**20,402** and **29,738** `docs/PERFORMANCE.md`'s 2026-09-07 table
records for the same two drafts on the same corpus -- **-7.8%** and
**-6.0%**. That is #722, which stopped scoring section headings as
premises and estimated it would cut "~7% of the pairs": measured here,
independently, at 7.8% and 6.0%. It also means that table's figures are
**pre-#722** (the run predates the merge that same day) and are now
about 7% high. Not corrected here -- this branch is not what made them
stale -- but a reader comparing a fresh pair count against them should
expect the gap. The `cut` column below is against *this* run's own
uncapped baseline, so it is unaffected.

Relatedly, "41 findings" here against that table's "43 citations" for
`survey.md` is not a third discrepancy: this script counts findings the
entailer actually **scored**, and two of that draft's citations resolve
to sources with no premise at all.

**Read the argmax column first, because it is the finding.** It is the
share of scored citations where the capped run reports the *same*
supporting passage as the uncapped one, and at k = 128 -- a cap that
still leaves 128 premises per citation -- it is already **0.565**. The
lexical pre-ranker and the entailment model disagree about which passage
supports a claim more often than they agree, and they go on disagreeing
all the way down: **0.146** at k = 8.

That is not a tuning failure, and no k fixes it. It is this project's
own founding claim about the two aids reappearing as a cost constraint:
`claim_support.py`'s docstring says provenance's lexical scorer is not
enough because "a paraphrase that subtly misstates a paper ... passes
provenance (the source remains topically related)", and
`docs/PLAGIARISM-DESIGN.md` says the same about tier 3's weak
discriminator. A premise selector built from that scorer inherits
exactly that weakness -- so using it to decide what the *entailment*
model may see hands the expensive model the wrong 128 passages.

**The median is a trap here; the tail is the result.** Half the findings
move by 0.03 or less at every k, which is what a summary statistic alone
would report as "the cap is nearly free". The distribution's other end
is where the harm is, and a second run over the same two drafts
characterised it: the harmed findings are **claims that scored as
strongly supported and now score as unsupported**, not weak claims
getting weaker.

| draft | k | moved < -0.1 | of those, scored >= 0.50 uncapped | steepest |
| --- | ---: | ---: | ---: | --- |
| deep-research.md | 128 | 4 of 23 | **0** of 10 | 0.358 -> 0.006 |
| deep-research.md | 64 | 10 of 23 | **5** of 10 | 0.992 -> 0.056 |
| survey.md | 128 | 7 of 41 | **5** of 17 | 0.995 -> 0.138 |
| survey.md | 64 | 13 of 41 | **9** of 17 | 0.949 -> 0.009 |

A claim reading 0.995 uncapped and 0.138 capped is not a slightly worse
answer. It is a well-supported citation promoted to the *top* of the
review agenda as the draft's worst finding -- a false alarm, in the aid
whose whole job is directing a reviewer's attention, and the failure
mode `docs/AUTO-IMPROVEMENT-RATIONALE.md` already refuses to let an
unattended reviser act on. At k = 64 more than half the strongly-scored
findings in either draft are affected: 5 of 10 and 9 of 17.

**And the two drafts disagree about which k is safe**, which is the
reason not to read a threshold off this table. At k = 128
`deep-research.md` harms **no** strongly-scored claim -- its four moved
findings all started below 0.36 -- while `survey.md` at the same k loses
5 of its 17. A k chosen on one draft is not a k that holds on the next
one, and n = 2 is nowhere near enough to find one that does.

`unchanged_scores` puts the same point differently. At k = 128, 10 of 23
and 20 of 41 findings keep their uncapped score exactly. At k = 16 and
below, **not one finding in either draft does** -- 0 of 23 and 0 of 41.
A capped report is a different report, not a cheaper copy of the same
one.

**Reading order survives better than the scores do**, which is the one
mildly encouraging column: 14 to 20 of the worst-scoring 20 findings
stay in the worst-20 set, and the two arms at k = 128 keep 20/20 and
18/20. That matters because this aid is
[ranked, never banded](../docs/REVIEW.md) -- `claim_support_items` puts
every scored finding on the agenda with no cutoff, worst-first, so the
order is the deliverable. But the order is never *identical* at any k on
either draft, and a reviewer reading a score of 0.04 beside a claim that
scored 0.99 uncapped is being told something false regardless of where
it sits in the list.

**Recommendation: leave `support_premise_topk` off, and do not pick a k
from this table.** The setting ships because the mechanism is worth
having and because the next experiment needs it, not because a value
here is defensible. `config.toml.example` ships `"off"`, every cost
figure in `docs/PERFORMANCE.md` remains an uncapped figure, and
`support` is still ~97% of a nine-aid pass on a dossier-less draft.

**What this rules out, and what it points at.** It rules out #693's
proposal as written -- "lexically pre-ranking premises and scoring only
the top-k" -- at every k from 8 to 128. It does not rule out a cap: it
rules out *that ranker*. The obvious candidate the lexical one just
eliminated is a semantic pre-rank, and the machinery already exists:
`chitragupta/core/corpus/enrich/embed_index.py`'s `search()` already retrieves
passages by embedding similarity with a per-citekey cap, which is the
same shape this needs. A bi-encoder pre-rank feeding the cross-encoder
is also the standard retrieve-then-rerank arrangement this repository
already measures elsewhere (2026-08-26b). Two cheaper options sit beside
it and neither was measured here: caching scores per `(citekey, claim)`
across drafts, and whether the premise set can be narrowed by *passage
label* rather than by rank, now that #719 has established the filter.

**What this cannot say.** Nothing here measures precision. Every column
compares a capped run to the *uncapped* run, so it can say a cap changes
the answer -- which it does -- and cannot say the uncapped answer was
right. B9's rating instrument is still committed and unlabelled (#757),
and the 2026-08-27 qualitative read found "the dominant failure at the
low end is the wrong passage being matched", which is a caution about
the baseline this whole table is measured against.

Committed: `bench/results/2026-09-09-support-topk/support_topk.json`,
per-arm pair counts, seconds and comparisons. The per-finding scores are
deliberately **not** in it -- they are claim-keyed material out of the
real drafts, the reason `bench_claim_support.py` gitignores its own
`candidates.md`.

## 2026-09-15 (#762): field-weighted BM25 -- the seam lands, the weights do not

Does weighting a query term higher when it appears in a paper's **title**
or **abstract** than in its body improve BM25 on this corpus? Issue #762
proposes it as the corpus layer's answer to "a short query naming a
subject should find the paper about that subject, not the paper that
mentions it in passing", and asks for a default that is measured rather
than inherited.

The weighted term frequency is a delta on the ordinary one, applied once
before BM25's saturation:

```
tf~ = tf_full + SUM over fields of (w_f - 1) * tf_f
```

Document length is deliberately left unweighted, where textbook BM25F
normalizes per field: weighting it would move `avgdl` the moment any
weight left 1.0, so "weight 1.0 changes nothing" would stop being true
and no arm below would have a baseline.

Both existing BM25 ground truths, same grid, one arm at a time (Ni et
al.'s protocol, as everywhere else here). No arm moves two fields at
once.

### Self-retrieval (256 author-keyword query pairs)

| arm | n | recall@5 | Δ | nDCG@5 | Δ |
|---|---|---|---|---|---|
| BM25 baseline (all weights 1.0) | 256 | 0.8086 | -- | 0.7150 | -- |
| title = 1.5 | 256 | 0.8086 | 0 queries | 0.7158 | +0.0008 |
| title = 2.0 | 256 | 0.8086 | 0 queries | 0.7175 | +0.0025 |
| title = 4.0 | 256 | 0.8008 | **-2 queries** | 0.7143 | -0.0007 |
| title = 8.0 | 256 | 0.8047 | **-1 query** | 0.7195 | +0.0045 |
| abstract = 1.5 | 256 | 0.8047 | **-1 query** | 0.7151 | +0.0001 |
| abstract = 2.0 | 256 | 0.7969 | **-3 queries** | 0.7141 | -0.0009 |
| abstract = 4.0 | 256 | 0.7930 | **-4 queries** | 0.7165 | +0.0015 |

### Live drafting logs (96 real `search`-mode queries, 15 chapters)

| arm | n | recall@5 | Δ | nDCG@5 | Δ |
|---|---|---|---|---|---|
| BM25 baseline (all weights 1.0) | 96 | 0.8646 | -- | 0.4526 | -- |
| title = 1.5 | 96 | 0.8750 | **+1 query** | 0.4555 | +0.0029 |
| title = 2.0 | 96 | 0.8750 | **+1 query** | 0.4555 | +0.0029 |
| title = 4.0 | 96 | 0.8750 | **+1 query** | 0.4566 | +0.0040 |
| title = 8.0 | 96 | 0.8750 | **+1 query** | 0.4588 | +0.0062 |
| abstract = 1.5 | 96 | 0.8646 | 0 queries | 0.4529 | +0.0003 |
| abstract = 2.0 | 96 | 0.8646 | 0 queries | 0.4517 | -0.0009 |
| abstract = 4.0 | 96 | 0.8646 | 0 queries | 0.4526 | 0 |

Deltas are stated in **queries** rather than percentage points, per this
file's own ["Power, stated plainly"](#power-stated-plainly): 1.04pp on 96
queries is one query, and this file has discarded a whole arm as
underpowered before.

**Decision: ship the seam, leave every weight at 1.0. Not established --
not declined.** The distinction matters, because issue #770 was about to
add two more fields to this same seam and should not read this as a dead
mechanism. *(Amended 2026-09-17: it did, and neither survived -- see
[that entry](#2026-09-17-770-do-figure-captions-and-table-cells-deserve-their-own-bm25-field).
The seam is still not a dead mechanism; the two fields it was asked for
are.)*

- **Title weighting is weakly positive and not reproducible across arms.**
  At `title = 2.0` both arms improve nDCG (+0.0025, +0.0029) and neither
  loses recall. But the live-logs gain is **one query in 96**, and the two
  arms disagree in sign at 4.0 and 8.0, where self-retrieval loses one and
  two queries while live-logs holds its single gain. No value is supported
  by both arms, so no value is defensible as a default.
- **Abstract weighting does nothing, and that is the clean result.** On
  the independent arm recall is **unchanged at every weight** and nDCG
  moves by less than 0.001 in both directions. On the self-retrieval arm
  it is a monotone loss, 1 to 4 queries. This is not a coverage artefact:
  the field is populated for **318 of 642** ledger items on this corpus,
  matching the figure #772 records for the same extraction.

**This bears on #772,** which proposes re-pointing the abstract field at
the *enrichment* layer's sidecar and whose own body allows that "closing
this unmerged is a legitimate outcome". The measurement adds the stronger
half of that argument: on this corpus the abstract field changes nothing
**even where it is fully populated**, so re-pointing where it is read
from buys nothing measurable. That issue should be read against this
table before anyone implements it.

**Why the seam ships anyway.** #762 is the smallest of five open
retrieval issues and three of the others consume its infrastructure
rather than its ranking: #770 (caption and table fields) states that "the
additive per-field scoring seam, the index schema that carries per-field
term frequencies, and the sweep harness all arrive with it" -- which held
exactly: that issue reused all three and needed nothing else, which is
what let it be answered in one sitting and declined -- #772 needs a
field to re-point, and #788 (the `k1`/`b` sweep) reuses this grid's
harness. At 1.0 the seam costs nothing -- `field_deltas()` returns an
empty list, so the ranker never reads a field count at all.

**What this does not measure.** Precision, at either arm. Both score
recall and nDCG against a relevant set, so a weight that surfaces a
*worse* paper in an empty slot is invisible. And the self-retrieval arm
is **structurally favourable to the abstract field** -- its query is a
paper's own author-assigned keywords, which an author routinely also
writes into the abstract -- which is why the live-logs arm is the one the
abstract conclusion above rests on. The 48-row drafting-pair ground truth
(`bench_retrieval_ground_truth.py`) was **not run**: its `labels.json`
resolves only 7 of 48 rows against the one snapshot on this host, as
recorded in the 2026-09-04 fusion entry, and the script refuses a partial
ground truth by design.

**The identity claim is a test, not a row here.** Both baseline rows run
the post-#762 code path with weights at 1.0, so their agreement with the
`BM25 (retrieval.py)` row is a determinism check rather than evidence
that 1.0 reproduces the *pre*-#762 ranking. What establishes that is
`tests/core/draft/test_retrieval_scoring.py::TestSearchHonoursTheWeights::test_weight_one_reproduces_the_unweighted_scores_exactly`,
which patches the field seam out entirely and compares scores exactly.
No figure here is comparable with the 2026-08-16 self-retrieval row
(0.80/0.73) either -- the corpus has moved since, and #768 changed what
counts as a document's text.

## 2026-09-15 (#787): does stemming BM25's tokens find papers the corpus names in another form?

`bench/bench_retrieval_stemming.py` (new). Issue #787 asks for the one
standard BM25 preprocessing step `chitragupta/core/draft/retrieval.py::_tokenize`
does not do: Porter-stem every token, on the document side and the query
side alike, so that a query for "digital twin" reaches a paper that says
"digital twins". The stemmer needed no dependency --
`chitragupta/core/porter_stemmer.py` has been vendored here since #133 for
`overlap_skipgram.py`, stdlib-only. Two arms, both written into the
script itself rather than imported, scored over both retrieval ground
truths this file already uses; every index is built in memory, so no arm
ever wrote `content/retrieval_index.json`.

**An arm is two tokenizers, not one, because the pipeline is.**
`_tokenize` scores a document and `_query_terms` scores a query -- the
latter additionally dropping interrogatives (#453) -- so each arm here
carries both rules and the arms differ in stemming and nothing else. The
first version of this script used the document rule for queries too,
which kept the "why" in "digital twin hype barriers cost why projects
fail" that `search()` drops: 6 of the 96 live-logged queries, enough to
report that set's unstemmed nDCG@5 as 0.4590. `self_check` now pins the
unstemmed arm's query rule against `retrieval._query_terms` directly, and
the corrected baseline agrees with the #762 entry above **to four decimal
places on both ground truths** (0.8646/0.4526 live-logged,
0.8086/0.7150 self-retrieval) -- two harnesses,
written independently, ranking the same corpus the same way.

**Precision is reported as rank quality, not as precision@k.** The
self-retrieval set has exactly one relevant document per query, so
precision@5 there *is* recall@5 / 5 and says nothing recall did not. What
over-merging costs is not a missing paper but junk above the right one,
so it shows up as recall@1, MRR@5 and nDCG@5 moving differently from
recall@5 -- and in the mean document frequency of a query's own terms,
which is the mechanism in one number: a term matching more documents has
less IDF to contribute.

**MRR@5, not MRR.** Every ranking is cut to five before it is scored, so
a correct answer at rank 9 scores zero exactly as one that was never
ranked does. That is reciprocal rank at a cutoff -- a smaller number than
full MRR over the whole ledger, and not comparable with one.

### Stemming on the live-logged set (96 real drafting-session queries)

| arm | recall@1 | recall@5 | MRR@5 | nDCG@5 | mean query-term DF |
|---|---|---|---|---|---|
| unstemmed | 0.5833 | 0.8646 | 0.7043 | 0.4526 | 251.0 |
| stemmed | 0.6042 | 0.8542 | 0.7113 | 0.4335 | 295.8 |

Per-query movement: 17 better / 15 worse / 64 unchanged.

**This set decides it, because the other one is biased toward the arm
that wins it.** A self-retrieval query is a paper's own `keywords` field
and the correct answer is that paper, whose text usually carries those
keyword strings verbatim -- so an exact surface match is favoured by
construction, which is precisely what the unstemmed arm does. The
live-logged set carries no such bias: a human typed each query into
`search` while writing a chapter, and the relevant set is the citekeys
that chapter actually kept. Neither the query nor the answer came out of
a tokenizer. (It has a bias of its own, named in `bench/README.md` --
those sessions only ever ran unstemmed BM25 -- but that one does not
favour either arm on *morphology*, which is the axis here.)

And on that set stemming wins nothing and moves in no consistent
direction: **recall@5 falls** by one query (82 of 96 against
83), recall@1 rises by two (58 against 56), MRR@5 rises by
0.0070, nDCG@5 falls 1.91pp, and 17 queries improve against
15 that worsen. That is a wash -- not the clean loss the biased set
reports, and not a gain either.

### Stemming on the self-retrieval set (256 author-keyword queries), swept by query width

| keywords | arm | recall@1 | recall@5 | MRR@5 | nDCG@5 | mean query-term DF |
|---|---|---|---|---|---|---|
| all | unstemmed | 0.6055 | 0.8086 | 0.6837 | 0.7150 | 276.7 |
| all | stemmed | 0.5820 | 0.7734 | 0.6660 | 0.6934 | 323.3 |
| 3 | unstemmed | 0.3203 | 0.5273 | 0.3969 | 0.4293 | 310.4 |
| 3 | stemmed | 0.3047 | 0.5078 | 0.3795 | 0.4114 | 357.6 |
| 2 | unstemmed | 0.1758 | 0.3945 | 0.2594 | 0.2933 | 324.1 |
| 2 | stemmed | 0.1641 | 0.3750 | 0.2386 | 0.2724 | 372.3 |
| 1 | unstemmed | 0.0781 | 0.1641 | 0.1094 | 0.1230 | 339.5 |
| 1 | stemmed | 0.0703 | 0.1680 | 0.1052 | 0.1208 | 383.7 |

Per-query movement, stemmed against unstemmed: 17 better / 34 worse
at the full width, 20/29 at three keywords, 21/36 at two,
8/11 at one.

**The width sweep is there because #787's own case is a short query.**
The issue argues stemming "matters most for ... a short query naming a
subject", since "with two or three query terms there is no redundancy to
absorb a missed match" -- so each row's keyword list was cut to its first
3, 2 and 1 keywords and re-scored against the same corpus and the same
correct answer. The prediction does not hold: the loss is there at every
width. The single positive cell in the table -- recall@5 at one keyword,
+0.39pp -- is **one query in 256** (43 correct answers found
against 42), and recall@1, MRR@5, nDCG@5 and the per-query count
all still fall at that same width.

**Decision: decline.** Neither ground truth shows a win. The unbiased one
is flat; the biased one loses at every query width, including the short
widths #787 predicted it would win. What the change would cost is not
flat: the index format changes (`_INDEX_SCHEMA_VERSION` has to bump --
again, and it would be the third bump in a single day: #768 took it to 2
at 12:45 and #762 to 3 at 22:47, both on 2026-09-15 -- so every cached
entry in every checkout re-tokenizes once), and snippet and `evidence` window selection need a
new stem-to-surface resolution step, because `_windows` anchors with
`str.find` against the document's raw text and `stem("sizing")` is
`"size"`, which such a document never contains. That is a real format
change and real machinery on both window call sites, bought with a wash.
Issue #787 closes as declined against this entry, joining the overlap
gate, reranking-BM25 and retrieval fusion (#617). One thing the decline
settles for free: #762, which landed hours before this entry, states its
success criterion as "setting the weight to 1.0 reproduces current
ranking exactly" -- a claim #787 would have made unsatisfiable by
changing the index underneath it.

**The mechanism, since it is the same on both ground truths.** Stemming
took the index vocabulary from 68,477 terms to
54,705, and the mean document frequency of a query's own terms
up ~17% on both (251.0 -> 295.8 live-logged;
276.7 -> 323.3 self-retrieval). That is the trade in one line:
fewer, broader terms, each contributing less IDF. `--overmerge` lists the
widest stem classes -- 54,705 classes in this corpus, of which
6,893 merge two or more surface forms -- and they are not all
merges a reader would accept: `organ` holds organic, organism and
organization; `author` holds author, authority and authorization; `activ`
holds activate and active; `gener` holds general, generality and
generalize. #787 predicted this ("Porter is aggressive in places ...
which can merge terms a reader would not consider related") and asked for
precision to be reported alongside recall for that reason.

**Three facts worth keeping for whoever re-attempts this**, all found by
a test or a cross-check rather than by reading, and all pinned in the
script so they survive with it. The stopword list, the 1-2 character
floor **and** `_INTERROGATIVES` must be applied to the *surface* form,
before stemming: `stem("this")` is `"thi"`, so a stopword list consulted
after stemming stops recognising it, and `stem("does")` is `"doe"`, so a
question-word set checked after stemming silently stops matching the one
auxiliary it was written to catch, handing "does" its high IDF back and
undoing #453 with nothing to show it. And an in-memory index must carry
`field_freqs` as well as `term_freqs` since #762, because
`retrieval_scoring.weighted_freq` reads a missing one as "this document's
title matched nothing" -- correct for `discover/_resolve.py`'s hand-built
entries, and silently wrong for a benchmark meant to track the shipped
scorer.

**What this does not rule out.** A narrower rule than Porter. Every row
above is one stemmer at full strength; a plural-only fold ("twins" ->
"twin", and nothing else) would buy the case #787 opens with while
merging none of the classes above, and was not measured here. Nor was a
query-side-only expansion, which #771 is already about and which changes
no index format at all.

Reproducing:

```
cp config.toml.example config.toml   # worktree only; gitignored per-host data
CONTENT_DIR=/workspace/content BIB_FILE=/workspace/papers/bibliography-groups.bib \
  BENCH_BOOK_DOSSIERS=/workspace/content/backup/20260901-content/dossiers/books/digital-twins-for-software-engineers \
  .venv-full/bin/python bench/bench_retrieval_stemming.py \
  --overmerge --tag <tag>
```

One invocation covers both ground truths. `BENCH_BOOK_DOSSIERS` is #762's
override and is not optional on this host, for the reason that entry
records: the book has left `content/dossiers/`, so the retrieval logs the
live-logged set is built from survive only in the `20260901-content`
snapshot, while `CONTENT_DIR` must still name the live ledger and parsed
text. Pointing `CONTENT_DIR` at the snapshot instead ranks a different
ledger -- each arm stays internally consistent, so the comparison holds,
but the absolute figures stop being comparable with the #762 entry. The
48-pair drafting ground truth is absent again here, for the reason the
2026-09-04 fusion entry gives: no snapshot on disk reproduces the book
state `labels.json` was judged against, and the script refuses a partial
set by design.

Record: `bench/results/2026-09-15-retrieval-stemming/stemming.json`.

## 2026-09-16 (#790): does lowering the two-character token floor make "AI" and "5G" rankable without costing precision?

`bench/bench_retrieval_token_floor.py` (new). `chitragupta/core/draft/retrieval.py::
_tokenize` kept a token only if it was longer than two characters, so
`AI`, `ML`, `DT`, `QA` and `5G` were in no document's term frequencies and
in no query's terms: a search for one of them returned empty, and
`short_query_terms` existed only to let the CLI *warn* that it would.
Four arms, all four written into the script rather than imported, scored
over author-keyword self-retrieval at four query widths; every index is
built in memory, so no arm ever wrote `content/retrieval_index.json`.

The arms are `floor 3` (as shipped), `floor 2` (what #790 asks for),
`floor 2 but refusing a newly admitted bare number`, and `floor 1` (which
#790 asked to have swept so the choice would be recorded rather than
asserted). The digit rule in the third arm stops at the shipped floor
deliberately: dropping every bare number would also delete `2024` and
`100`, which `floor 3` indexes today, and the arm would then differ from
the baseline in two things at once. An earlier run of this harness did
exactly that and reported 34 affected queries against `floor 2`'s 32,
which is how it was caught.

**The affected subset is the table to read, and the whole set is the
table that keeps it honest.** Only 32 of the 258 queries carry a 1-2
character content word at full width, so averaging the other 226 in
shrinks every difference roughly eightfold.

### Floor 2 against floor 3, on the queries whose own terms it changes

| width | affected | arm | recall@1 | recall@5 | MRR@5 | nDCG@5 |
|---|---|---|---|---|---|---|
| all | 32 | floor 3 | 0.5938 | 0.8438 | 0.6964 | 0.7335 |
| all | 32 | **floor 2** | **0.6875** | **0.9062** | **0.7812** | **0.8130** |
| 3 | 12 | floor 3 | 0.8333 | 0.8333 | 0.8333 | 0.8333 |
| 3 | 12 | **floor 2** | **0.9167** | **0.9167** | **0.9167** | **0.9167** |
| 2 | 8 | floor 3 | 0.3750 | 0.6250 | 0.5000 | 0.5327 |
| 2 | 8 | **floor 2** | **0.6250** | **0.8750** | **0.7125** | **0.7522** |
| 1 | 4 | floor 3 | 0.5000 | 0.7500 | 0.5833 | 0.6250 |
| 1 | 4 | **floor 2** | **0.7500** | 0.7500 | **0.7500** | **0.7500** |

Every cell improves or holds, at every width. Not one falls.

### The same change over all 258 queries

| width | arm | recall@1 | recall@5 | MRR@5 | nDCG@5 | mean query-term DF | vocabulary | mean doc tokens |
|---|---|---|---|---|---|---|---|---|
| all | floor 3 | 0.6240 | 0.8101 | 0.6971 | 0.7254 | 279.6 | 67,473 | 5,479.0 |
| all | floor 2 | 0.6240 | 0.8178 | 0.7030 | 0.7319 | 278.7 | 68,454 | 5,870.0 |
| all | floor 2, no bare numbers | 0.6318 | 0.8217 | 0.7076 | 0.7362 | 278.6 | 68,354 | 5,775.0 |
| all | floor 1 | 0.6240 | 0.8178 | 0.7023 | 0.7314 | 281.2 | 68,489 | 6,216.4 |
| 3 | floor 3 | 0.3295 | 0.5271 | 0.4035 | 0.4343 | 313.6 | | |
| 3 | floor 2 | 0.3372 | 0.5271 | 0.4096 | 0.4391 | 313.2 | | |
| 3 | floor 1 | 0.3333 | 0.5233 | 0.4057 | 0.4352 | 315.3 | | |
| 2 | floor 3 | 0.1822 | 0.3953 | 0.2636 | 0.2966 | 327.5 | | |
| 2 | floor 2 | 0.1899 | 0.4031 | 0.2696 | 0.3029 | 326.9 | | |
| 2 | floor 1 | 0.1899 | 0.4031 | 0.2695 | 0.3029 | 328.1 | | |
| 1 | floor 3 | 0.0775 | 0.1667 | 0.1094 | 0.1236 | 343.1 | | |
| 1 | floor 2 | 0.0814 | 0.1705 | 0.1127 | 0.1270 | 343.1 | | |
| 1 | floor 1 | 0.0853 | 0.1822 | 0.1175 | 0.1334 | 345.1 | | |

Per-query movement against floor 3, whole set first and the affected
subset in brackets:

| width | floor 2 | floor 2, no bare numbers | floor 1 |
|---|---|---|---|
| all | 7 better / 4 worse (6/1) | 8 / 2 (6/0) | 9 / 7 (7/3) |
| 3 | 7 / 2 (1/0) | 7 / 2 (1/0) | 8 / 5 (1/1) |
| 2 | 5 / 4 (4/0) | 6 / 3 (4/0) | 6 / 5 (4/0) |
| 1 | 2 / 0 (1/0) | 1 / 0 (1/0) | 6 / 0 (2/0) |

**The unaffected queries are not a control, and finding that out
corrected this harness twice.** A lowered floor admits tokens to every
*document*, so the mean document grows from 5,479 tokens to 5,870 — and
document length is BM25's normalization denominator, so a query that
never changed a term still ranks differently. The first version of
`per_query_movement` counted only the affected subset and called the rest
"unreachable". That produced a published contradiction in the same run:
the affected subset gained three queries at recall@1 while the whole set
stayed flat at 0.6240, which is arithmetically only possible if three
unaffected queries lost. They had. Both populations are counted now, and
`self_check` pins the whole-set count so the narrower version cannot come
back.

**Decision: adopt floor 2.** It improves or holds every cell of the
affected-subset table at every query width, is net positive over the
whole set at every width, and closes a limitation a user could see: the
CLI's own warning told them their query could not work. `floor 1` is
declined — it wins nothing `floor 2` had not already won (recall@5 lands
on the identical 0.8178 at full width, nDCG@5 slightly below), costs
another 5.9% in tokens per document, and churns twice as much (9 better
against 7 worse, where floor 2 is 7 against 4). The `no bare numbers`
variant is also declined, and this is the closest call here: it is
marginally the best row at full width and marginally the worst at one
keyword, which is one or two queries either way on 258 — not enough to
buy a second clause in a one-line tokenizer, and #790's own argument
against an allowlist ("IDF is the principled instrument") applies to a
digit as much as to a word.

**#790's premise did not survive the measurement; its conclusion did.**
The issue argued that short stopwords "are already excluded by
`_STOPWORDS` regardless of length, so the floor's entire remaining effect
is to discard short *content* words". On this corpus that is false:
`retrieval` imports the 19-word `_CORE_STOPWORDS`, not the wider list in
the same module, and the floor was the only thing keeping `or` (498
documents), `it` (497), `if` (443), `no` (438), `we` (431), `up` (417),
`so` and `do` out of the index. Lowering the floor admits every one of
them. That it costs nothing measurable is the issue's *other* argument
being right: a term appearing in 77% of the corpus earns a low IDF by
itself, and no word list had to be grown to handle it. `--admitted` is
what makes this checkable rather than asserted — 981 tokens enter at
floor 2 and 35 more at floor 1, 110 of them bare numbers, and the most
widespread are `1`, `3`, `or`, `2`, `it`, `4`, `s`, `6`, `5` and `e`.

**One ground truth, and it leans toward the change.** A self-retrieval
query is a paper's own `keywords` field, where an acronym appears as a
standalone token far more often than in the prose a person types, so the
set inflates how *often* the floor helps. What it does not obviously
inflate is the direction: unlike the stemming entry above — where the
bias was about surface form, the very axis being varied — a keyword list
favours a verbatim match equally at every token length. The
affected-subset counts are reported beside the means so a reader can
weigh that themselves. The independent live-logged set that decided #762
and #787 **could not be built on this host**: it needs a restored book's
own `retrieval.md` logs, gitignored per-host data, and neither
`content/dossiers/` nor any `content/backup/<date>-content/` snapshot
holds them here. So the confirmation those two entries had, this one does
not, and re-running `--only live-logged` on a host that has the snapshot
is worth doing before treating the magnitude as settled.

**What the change cost elsewhere.** Two schema versions, not one:
`retrieval_cache._INDEX_SCHEMA_VERSION` 3 -> 4 and
`retrieval_passages_cache._INDEX_SCHEMA_VERSION` 1 -> 2. They are
separate files with separate fingerprints, and both are tokenized by
`retrieval._tokenize`, so invalidating one says nothing about the other.
Both fingerprints watch the parsed *file* — size, mtime, ledger status —
which is byte-identical across this change, so nothing but the constants
will re-tokenize anything. That is the third time the rule for what a
parsed file's text counts as has moved under a fingerprint that only
watches the file (#768, #762, now this).

**A fix the change forced, in window selection rather than in the
tokenizer.** `retrieval._windows` chooses the snippet `search` shows and
the passage `evidence` returns, and it anchored on `str.find` -- a
substring search. At three characters that was a rare nuisance; at two it
is routine, since "ai" sits inside maintainer, said, detail, fair and
failed. Measured over the queries this change enables, before the fix,
**37 of 134** appearances of a two-character term in a returned snippet
were substring-only: the snippet did not contain the word the reader
searched for. Anchoring and scoring both match on a word boundary now,
which takes it to 18, and those are incidental rather than defects -- the
window is anchored on a real word match and the short string also happens
to occur somewhere in the same 500 characters.

**The boundary is the tokenizer's, and Python's `\b` is not it.** The
first version of the fix used `\b`, which is defined over
`[A-Za-z0-9_]` plus Unicode letters where `_tokenize` splits on
`[a-z0-9]+` alone. They disagree on an underscore and on an accented
letter: `_tokenize("ai_model")` is `["ai", "model"]`, so such a document
*ranks* on "ai" -- and under `\b` produced no window at all, falling
back to the paper's opening 500 characters with the searched-for word
nowhere in them, while `evidence` returned nothing for a document it had
just ranked. Worse than the substring match it replaced, for those
inputs. `(?<![a-z0-9])...(?![a-z0-9])` over the already-lowercased text
is the rule that actually matches the index, and
`tests/core/draft/test_retrieval.py::TestWindows` pins the underscore case. This is the class of
problem the #787 entry predicted a tokenizer change would hit ("snippet
and `evidence` window selection need a new ... resolution step, because
`_windows` anchors with `str.find`"), arriving from the floor rather than
from stemming. `_windows` shrank from 28 statements to 27, and its
`code-standards-register.toml` entry moved with it.

**A defect this closed for free.** `docs/CORPUS-SEARCH.md` recorded
`co-simulation` tokenizing to `simulation` alone, the `co` lost to the
floor, as a known defect beside the interrogative one. A document written
the same way yields both halves, so the query was offering one of the two
terms the document had. Floor 2 closes it, and
`tests/core/draft/test_retrieval.py::TestQueryTerms` now pins both behaviours in the
one case.

Reproducing:

```
cp config.toml.example config.toml   # worktree only; gitignored per-host data
CONTENT_DIR=/workspace/git/chitragupta/content \
  BIB_FILE=/workspace/git/chitragupta/papers/bibliography.bib \
  .venv-full/bin/python bench/bench_retrieval_token_floor.py \
  --only self-retrieval --admitted --tag <tag>
```

`--only self-retrieval` is not optional on this host, for the reason
given above. Where a book's dossiers are on disk, set
`BENCH_BOOK_DOSSIERS` (`bench_retrieval_live_logs.py`) and drop `--only`,
and one invocation covers both sets.

Record: `bench/results/2026-09-16-retrieval-token-floor/token_floor.json`.

## 2026-09-17 (#770): do figure captions and table cells deserve their own BM25 field?

Issue #770 proposes extending #762's field-weighted BM25 with two more
fields, `caption` and `table`, on the argument that "a caption is one or
two sentences naming exactly what a figure shows, and a table's cells are
the paper's measured claims in their most compressed form", both of them
diluted today by BM25's length normalization against a 5,000-word body.

**The `caption` half was not measured, because it cannot be built at the
seam the issue names.** The issue draws both fields from "the `caption`
and `table` labels in the corpus layer's passage sidecar".
`chitragupta/core/draft/_passage_records.py::PASSAGE_LABELS` is `{text, list_item,
section_header, title, formula}` — figure captions are deliberately kept
out, with the reason in that module ("running heads, page numbers and
figure captions are not prose a claim can be supported by"). Counted over
all 497 sidecars on this corpus: **zero caption records**. A `caption`
weight would have an empty universe on every document, on every corpus,
until that corpus-layer decision is reversed and 497 PDFs re-parsed —
which is not the "configuration change plus two more sweep arms" the
issue budgets. Nothing about this is a measurement problem, so nothing
below is about captions.

The nearest thing that does exist is already inside the `table` field: a
table record carries its own caption as its first line, prepended by
`passage_records`. So the arms below weight table captions, just not
figure captions.

**What `table` is, measured before weighting it.** 2,115 table records
across **330 of 642** indexed items, 248,475 indexed tokens — 6.5% of the
corpus's 3,837,476. The issue's own premise about length does not survive
contact with the records: a table record averages **219.3 words**, which
is *longer* than an abstract on this corpus (~173), because Docling's
markdown export carries the pipes and the repeated header text. The
"short, dense text averaged into a long body" argument is the argument
for weighting a caption, and there is no caption field.

Both BM25 ground truths, `FIELD_WEIGHT_GRID`'s `table` arms, one arm at a
time. **Both directions**, unlike title and abstract: the issue argues
for more weight, the counter-argument (cell text is fragmentary, pipes
are noise) argues for less, and `0.0` asks whether cell text should be
scored at all.

### Live drafting logs (96 real `search`-mode queries, 15 chapters)

| arm | n | recall@5 | Δ | nDCG@5 | Δ |
|---|---|---|---|---|---|
| BM25 baseline (all weights 1.0) | 96 | 0.8854 | -- | 0.4596 | -- |
| table = 0.0 | 96 | 0.8958 | **+1 query** | 0.4607 | +0.0011 |
| table = 0.5 | 96 | 0.8958 | **+1 query** | 0.4600 | +0.0004 |
| table = 1.5 | 96 | 0.8750 | **-1 query** | 0.4548 | -0.0048 |
| table = 2.0 | 96 | 0.8854 | 0 queries | 0.4516 | -0.0080 |
| table = 4.0 | 96 | 0.8750 | **-1 query** | 0.4387 | -0.0209 |

### Self-retrieval (256 author-keyword query pairs)

| arm | n | recall@5 | Δ | nDCG@5 | Δ |
|---|---|---|---|---|---|
| BM25 baseline (all weights 1.0) | 256 | 0.8164 | -- | 0.7220 | -- |
| table = 0.0 | 256 | 0.8164 | 0 queries | 0.7282 | +0.0062 |
| table = 0.5 | 256 | 0.8125 | **-1 query** | 0.7228 | +0.0008 |
| table = 1.5 | 256 | 0.8008 | **-4 queries** | 0.7133 | -0.0087 |
| table = 2.0 | 256 | 0.8047 | **-3 queries** | 0.7091 | -0.0129 |
| table = 4.0 | 256 | 0.7969 | **-5 queries** | 0.6864 | -0.0356 |

**The baselines moved since #762's entry** (0.8646/0.4526 on live logs
there, 0.8854/0.4596 here) because #790 lowered the token floor to two
characters in between. The rows above are contemporaneous with each
other; do not diff them against #762's table and read a regression.

**Decision: decline the field. Nothing in `chitragupta/` behaves
differently, and there is no `[retrieval].weight_table`.**

- **The issue's hypothesis is refuted, and this is the first field in
  this seam where both ground truths agree in sign at every weight.**
  #762 could not decide title or abstract because its two arms
  disagreed. Here they do not: every weight above 1.0 loses nDCG on
  both, monotonically, and costs recall on both (up to 5 queries in 256
  and 1 in 96 at `4.0`). A field whose two independent arms agree it
  hurts does not need a third arm to decline it.
- **The weak positive runs the other way, and is under-powered.** `0.0`
  and `0.5` are non-negative on both arms — but the whole gain is **+1
  query in 96** and **0 queries in 256**, which this file's own ["Power,
  stated plainly"](#power-stated-plainly) says is not a result. It is
  not adopted.
- **The `0.0` arm is also the arm the clamp distorts.** `weighted_freq`
  clamps a negative frequency to zero, and that can only fire *below*
  1.0, where the delta is negative. It is not rare for this field:
  a table's counts come from the sidecar's pipe-markdown and the full
  count from the flattened `.txt`, and the two disagree on **3.13% of
  (term, document) pairs and 4.77% of counts, concentrated in 17
  documents** — against 0.01% for the abstract field, which is the
  measure of how much rougher this field is. So `0.0` over-penalises
  those 17 documents rather than merely discounting them, which is one
  more reason not to read its +1 query as the field earning anything.

**What `table = 0.0` actually asks is a corpus-layer question, and it is
the follow-up worth having.** "Should a table's cell text be in BM25's
index at all" is a question about `retrieval._full_text` and the
reference cut beside it, not about a `[retrieval]` dial — a weight can
only discount cell text *after* it has already inflated the document
length that BM25 normalizes by, which is why the `0.0` arm cannot answer
it cleanly. Filed as the open question; not implemented here.

**None of this touches what the drafting layer is shown.** A table
already reaches a drafting skill by two paths that no weight is involved
in: `retrieval_tables.render_windows` widens a snippet window to the
whole table, header row included, when a hit lands inside one, and since
#769 `retrieve search --unit passage` ranks and returns table records
verbatim as quotable passages, where field weights are inert by design.
Declining the field leaves both exactly as they are.

**Reproducing.** `table` is installed into the scorer by
`bench_retrieval_compare.arm_table_field` for the length of a run, and
that function refuses to sweep unless the field is populated and the
weight seam demonstrably reaches `field_freqs` — the flat curve a stale
index or an unpatched scorer would publish is the failure it exists to
catch. It builds its own cold index under `bench/results/<tag>/`,
because an index cached before the field existed stays valid: the
fingerprint is a statement about the parsed file, which has not moved.

```
CONFIG_PATH=<config with [content].dir at the live corpus> \
BENCH_BOOK_DOSSIERS=content/backup/20260901-content/dossiers/books/digital-twins-for-software-engineers \
  python3 bench/bench_retrieval_live_logs.py \
  --only field-weights --field table --tag 2026-09-17-770-table-live

CONFIG_PATH=<the same> .venv-full/bin/python \
  bench/bench_retrieval_keyword_selfretrieval.py \
  --only field-weights --field table --tag 2026-09-17-770-table-self
```

`--field table` is what keeps those records about this entry.
`FIELD_WEIGHT_GRID` is shared, so an unrestricted sweep also re-measures
#762's title and abstract arms and commits their numbers here -- fresh
figures for fields this entry never discusses, and a measurement of the
abstract that #772 is still open over and nobody asked for. `grid_for`
restricts the arms; the baseline is always kept, since every row is read
against it.

Records: `bench/results/2026-09-17-770-table-live/comparison.json` and
`bench/results/2026-09-17-770-table-self/comparison.json`.
## 2026-09-17 (#789): does expanding a query's acronyms from the tier-1 vocabulary find papers that only spell the term out?

`bench/bench_retrieval_acronym_expansion.py` (new).
`chitragupta/core/draft/retrieval_expansion.py` adds an acronym's expansion to a
query's terms, so a query saying `DT` can reach a paper that writes
"digital twin" throughout and never abbreviates it. Expansion *adds
matches*, so #789 asks for precision beside recall and names closing
unmerged on a bad curve as a legitimate outcome.

**#789's premise moved before this ran; its case survived.** The issue
says `DT` "never reaches the ranker at all", which was true of the
three-character token floor and stopped being true when the
[2026-09-16 entry](#2026-09-16-790-does-lowering-the-two-character-token-floor-make-ai-and-5g-rankable-without-costing-precision)
lowered it to two. `DT` ranks now. What it ranks is documents that
literally write `DT` -- in a digital-twin corpus, a small minority of the
ones about digital twins -- which is the case this measures.

Two arms per vocabulary, off and on. The **vendored** vocabulary is
`assets/style/acronyms.toml`, five general-computing entries, and is what
ships. The **domain** one is eight acronyms read off the real 15-chapter
book's own glossary (`DT`, `PT`, `DM`, `DS`, `DES`, `RTF`, `ROM`, `UQ`),
standing in for the per-host `[style].acronyms` file this project cannot
ship and no benchmark can supply. Both are written into the script; the
vendored one is checked against the shipped file, so editing that file
fails the run rather than silently changing the arm. Nothing in
`chitragupta/` reads the domain table.

### The shipped vocabulary moves nothing, on either observed ground truth

| ground truth | queries | queries expanded | any figure moved? |
|---|---|---|---|
| self-retrieval (author keywords) | 256 | **0** | no |
| live-logged (real drafting queries) | 96 | **0** | no |

Not "a small gain": zero queries were expanded, so every vendored row is
the baseline's row to the last decimal. **What this measurement can say
about the shipped default is therefore narrow and worth stating
plainly:** turning expansion on costs nothing on a project that has
written no acronyms file, and buys nothing either. What it is worth is
what the user's own vocabulary is worth.

**The domain vocabulary is inert on those two sets as well**, and for a
structural reason rather than a sampling one. Of the 256 keyword queries,
9 contain `DT` -- and every one of them also contains "digital twin",
because that is how an author writes a keyword list ("Digital twin (DT),
DT modeling"). Expansion never re-adds a word the caller already typed,
deliberately, since the added copy would otherwise let an acronym file
re-weight a query the person wrote themselves. Same for the 96 logged
queries, where a person wrote "digital twin fidelity" rather than "DT
fidelity". So both observed sets say the same thing: **on real queries
from this corpus, this feature does nothing at all.**

### The derived set, which is the only one that can see the mechanism

`acronym-only`: the self-retrieval set with each domain expansion phrase
rewritten to its acronym ("Digital twin (DT), digital twin network" ->
"DT, DT network"). Same corpus, same correct answer, and the query
someone who works in acronyms would type. 149 of 256 rows are changed by
the rewrite and kept; 106 of those are expanded. **Derived, not
observed** -- evidence about the mechanism and its cost, never about how
often the situation arises.

On the 106 expanded rows:

| arm | recall@1 | recall@5 | MRR@5 | nDCG@5 | mean query-term DF |
|---|---|---|---|---|---|
| expansion off | 0.5660 | 0.7925 | 0.6539 | 0.6887 | 264.0 |
| **expansion on** | **0.5943** | 0.7925 | **0.6753** | **0.7049** | 292.1 |

Over all 149 rows: recall@1 0.5839 -> 0.6040, MRR@5 0.6740 -> 0.6893,
nDCG@5 0.7088 -> 0.7203, recall@5 unchanged at 0.8121, and **8 queries
better against 2 worse**.

Three things to read out of that:

- **The gain is in rank, not in reach.** recall@5 does not move at all --
  the added terms are mostly finding papers the query already reached and
  moving the right one up, which is what recall@1, MRR@5 and nDCG@5
  rising while recall@5 stands still means.
- **The precision cost is real and is paid where the issue predicted.**
  The mean document frequency of a query's own terms goes 264 -> 292:
  "digital" and "twin" are in far more of this corpus than `DT` is, so
  every expanded query is asking a vaguer question. It buys a better rank
  here; on a corpus where the expansion words are ambient it would not,
  which is what the switch is for.
- **Two queries get worse**, and they are the whole argument against
  on-by-default for a user whose corpus is not this one.

### The weight dial that was measured and declined

The setting was a float for one revision of this branch -- an added term
scoring at a configurable fraction of one the caller typed. The same run
swept it, over the same 149 rows:

| weight | recall@1 (affected) | nDCG@5 (affected) | better / worse (all) |
|---|---|---|---|
| 0.25 | 0.5755 | 0.6922 | 1 / 0 |
| 0.5 | 0.5849 | 0.6976 | 6 / 1 |
| **1.0** | **0.5943** | **0.7049** | **8 / 2** |

Monotone, with full weight ahead on every figure it moved. A dial whose
only supported setting is its maximum is not a dial, so
`[retrieval].acronym_expansion` became a boolean and
`retrieval_scoring.bm25_scores` lost the per-term weight table that
served it. The sub-weight arms left with it -- scoring them now would
need a weighted ranker `chitragupta/` no longer has, which is the
re-implementation every arm in that script is written to avoid. Their
figures are in
`results/2026-09-17-acronym-expansion/acronym_expansion_weight_sweep.json`
and are **not reproducible from the committed script**; that is the
honest cost of having simplified what ships, recorded rather than
papered over.

**The unaffected rows are a real control here, unlike in the token-floor
entry.** This change is query-side only: no document is re-tokenized and
no document length moves, and IDF is read from raw term frequencies, so a
query that gained no term cannot move by even a float. Every
better/worse count above is a subset of the expanded rows, and
`self_check` asserts that -- if it ever fails, the harness is building a
per-arm index and measuring something else.

**Decision: ship, on by default, with `content/acronyms.toml` scaffolded
by `chitragupta init`.** The mechanism does what #789 asked for and is
inert by construction when it is off. The measurement cannot justify the
*default* on its own -- the shipped vocabulary expands nothing here -- so
what justifies it is the vocabulary the user is now given somewhere to
write, and the switch they can turn off with the figures above to judge
by. Recorded as the deliberate call it is, not as a result this run
produced.

**What this does not measure.** Whether a real user's own vocabulary
looks like the stand-in (it is eight entries from one book, in one
field); what expansion does to a corpus whose expansion words are
ambient, which is the case the precision column warns about; whether it
helps a *dense* retriever, which has no such problem to begin with; and
the reverse direction -- a query saying "digital twin" still cannot reach
a document that only writes `DT`, because nothing here touches the index.
#789 records that as a separate question, and it is untouched.

Reproducing:

```
cp config.toml.example config.toml   # worktree only; gitignored per-host data
CONTENT_DIR=/workspace/content \
  BIB_FILE=/workspace/papers/bibliography.bib \
  BENCH_BOOK_DOSSIERS=/workspace/content/backup/20260901-content/dossiers/books/digital-twins-for-software-engineers \
  .venv-full/bin/python bench/bench_retrieval_acronym_expansion.py \
  --tag 2026-09-17-acronym-expansion
```

Records: `bench/results/2026-09-17-acronym-expansion/acronym_expansion.json`
(the two shipped arms) and `acronym_expansion_weight_sweep.json` beside it
(the declined dial).
## 2026-09-17 (issue 786): does the cross-encoder need the source title?

Issue 786 proposes giving the reranker `f"{title}\n\n{snippet}"` in place
of the bare `snippet`, on the input side only, and says outright that a
null or negative result closes it as a decline. It also names the two
ways it could lose -- the title dominating the within-document
comparison, and the title spending the reranker's input window -- and
asks for both to be measured rather than argued.
`plans/786-title-augmented-rerank-input.md` pre-registered the arms, the
ground-truth control and the bar **before** this run.

### The arms, and why arm C is here

`bench/bench_rerank_position.py --input-arms`, four rows over one set of
pools, so nothing but the scored text differs:

| Arm | Reranker input |
| --- | --- |
| 0 | *no reranker* -- `pool -> cap -> k`, which is what ships today |
| A | `snippet` -- the reranker as it exists, when `rerank = true` |
| B | `title` + blank line + `snippet` -- 786 as proposed |
| C | `title` alone, no passage |

Arm C is not a shipping candidate. It is the direct test of the
"titles dominate" objection: if B behaves like C, the passage has stopped
carrying the ranking. Arm 0 is here because `[enrich].rerank` is **off by
default**, so "does the title help arm A" is only half the question.

### Host, and one deviation worth reading first

642 ledger items, 497 parsed, `content/chroma/` at 40,741 chunks, `k` =
5, cap = 3, pool 20, reranker `cross-encoder/ms-marco-MiniLM-L6-v2`.

**The embedding model is `all-MiniLM-L6-v2`, not the `all-mpnet-base-v2`
of the 2026-08-26 sections above.** That is not a choice: the mpnet
collection on this host is empty and the MiniLM one holds the corpus, and
rebuilding 40,741 chunks to match a prior run is not something a
read-only benchmark may do. Every arm here shares one set of pools, so
the A/B/C comparison is internally valid; its **magnitudes are not
like-for-like with the 2026-08-26 table** and should not be quoted
against it.

### Ground truth, and the leak it would otherwise hide

Two, run separately. `bench_retrieval_keyword_selfretrieval.py`'s 256
pairs (query = a paper's own author-assigned keywords, answer = that
paper), and `bench_retrieval_live_logs.py`'s 96 real `search`-mode
queries logged by a drafting session, scored against each chapter's kept
citekeys.

The keyword set cannot be read unstratified for this question. Its query
*is* the paper's own metadata, and author keywords share vocabulary with
that paper's title -- so prepending the title hands the model something
close to a copy of the query for the correct document and nothing
comparable for its distractors. So each row's query terms are scored for
containment in the correct paper's title (via `retrieval._tokenize`, not
a second tokenizer), and the rows are split at the median, 0.29.

### Keyword self-retrieval, 256 queries

| row | recall@3 | recall@5 | nDCG@5 | distinct@5 |
|---|---|---|---|---|
| 0 no rerank (ships today) | 0.5469 | 0.5977 | 0.5033 | 3.738 |
| A snippet only | 0.5508 | 0.5938 | 0.5118 | 3.684 |
| B title + snippet | **0.6133** | **0.6719** | **0.5860** | 3.449 |
| C title only | 0.5430 | 0.6055 | 0.5314 | 3.203 |

Split at the median title overlap:

| row | high overlap (n=135) r@3 / r@5 / nDCG | low overlap (n=121) r@3 / r@5 / nDCG |
|---|---|---|
| 0 no rerank | 0.6370 / 0.6963 / 0.5975 | 0.4463 / 0.4876 / 0.3982 |
| A snippet only | 0.6444 / 0.6889 / 0.6004 | 0.4463 / 0.4876 / 0.4130 |
| B title + snippet | 0.7407 / 0.8074 / 0.7092 | **0.4711 / 0.5207 / 0.4486** |
| C title only | 0.7333 / 0.8148 / 0.7213 | 0.3306 / 0.3719 / 0.3196 |

**The leak is real and it is not the whole effect.** In the high-overlap
half B gains 13 recall@3 queries over A (87 -> 100 of 135) and arm C -- a *title-only*
reranker -- is as good as B, which is exactly what a leak looks like. In
the low-overlap half C collapses (0.3306 against A's 0.4463) while **B
still beats A on all three metrics**: recall@3 +3 queries, recall@5 +4,
nDCG@5 +0.036. A title prefix helps where the query is not a paraphrase
of the title, by less.

Against A, B loses the correct paper **1x and gains it 21x** over the
256, on 167 queries whose returned set changes at all. That asymmetry,
not the rate, is the finding: unlike every reranking comparison recorded
above, this one does not trade answers evenly.

### Real logged drafting queries, 96 of them

Chapter-level relevance, so nDCG magnitudes here are not comparable to
the table above -- the same caveat the 2026-08-16 live-logs section
carries.

| row | recall@3 | recall@5 | nDCG@5 | distinct@5 |
|---|---|---|---|---|
| 0 no rerank (ships today) | 0.6354 | 0.7083 | 0.2913 | 3.771 |
| A snippet only | 0.5833 | 0.6979 | 0.2651 | 3.979 |
| B title + snippet | 0.6354 | **0.7396** | **0.2935** | 3.781 |
| C title only | 0.6354 | 0.7500 | 0.2862 | 3.250 |

**B beats A here too** -- recall@3 +5 queries, recall@5 +4, and the
correct paper lost 2x against gained 6x. But read row 0: on real queries
**reranking at all costs 5 recall@3 queries**, and B's whole gain is
spent undoing that. Against shipping nothing, B is recall@5 +3 queries
and nDCG +0.002 -- a wash.

And read arm C, because it answers the domination question differently
here than the keyword table does. On these queries a reranker that
**never sees the passage** is indistinguishable from title+snippet:
recall@3 identical at 0.6354, recall@5 one query apart, and B against C
loses the answer 8x and gains it 9x. One query on n = 96 with
chapter-level relevance is not a win for C -- but it is not a win for the
passage either. On real logged queries the **document-level signal is
most of what the cross-encoder is using**, which is the sharpest form of
786's own concern 1 available here, and the keyword table's "the passage
still carries it" does not generalize to this ground truth.

So the honest statement of the advantage is narrower than the issue's:
**the title fixes a reranker that, on real drafting queries, is worse
than no reranker.** It does not make the rerank path worth turning on.

### Does the title dominate? Measured, and no -- but it does compress

Within-document score spread (max - min across one paper's chunks in the
pool) and how often the rerank leaves a paper's own chunks in the
bi-encoder's order, over 822 multi-chunk groups:

| arm | mean spread | order unchanged |
|---|---|---|
| A snippet only | 5.52 | 252 / 822 (30.7%) |
| B title + snippet | 3.36 | 259 / 822 (31.5%) |
| C title only | **0.00** | **822 / 822 (100%)** |

Arm C is the degenerate case the objection predicts, exactly: every chunk
of a paper scores identically, the stable sort keeps the bi-encoder's
order, and the cross-encoder has stopped being a passage ranker at all.
**B is not that.** It compresses the within-document spread by 39% while
reordering essentially as often as A does, and dropping the passage from
B costs 24 correct answers and gains 7 **on the keyword queries**. On
those, the passage still carries the within-document comparison, with
less headroom than before. On the live logs it does not -- see that
table's own arm C above -- so this is a ground-truth-dependent answer and
not one to quote without saying which.

The cost of that shows up where 786 does not look: `distinct@5` falls
**3.684 -> 3.449**, a quarter of a slot per query, and C falls further to
3.203. A title prefix makes the reranker agree with itself across a
paper's chunks, so more of a paper's chunks survive together. That is the
opposite direction from #310's multi-source units.

### The input-budget risk is retired with a number

| arm | median tokens | max | over the 512 limit |
|---|---|---|---|
| A snippet only | 133 | 431 | 0 of 5120 |
| B title + snippet | 146 | 438 | 0 of 5120 |

A 500-character snippet is ~133 tokens against a 512-token model, so the
window does not bind and nothing is displaced. 786's concern 2 does not
apply at the shipped `snippet_chars`. One exception: under
`BAAI/bge-reranker-base`'s tokenizer arm B crosses 512 on **4 of 5120**
pooled chunks, so the margin is real but thin, and a larger
`snippet_chars` would consume it.

Also: **0 of 5120 pooled chunks lack a usable title**, so the
missing-title fallback is a correctness requirement rather than a
measured effect on this corpus.

### A second reranker, because one model is not a finding

`BAAI/bge-reranker-base`, same 256 keyword queries, same pools:

| row | recall@3 | recall@5 | nDCG@5 | distinct@5 |
|---|---|---|---|---|
| 0 no rerank | 0.5469 | 0.5977 | 0.5033 | 3.738 |
| A snippet only | 0.5352 | 0.6172 | 0.4937 | 3.762 |
| B title + snippet | **0.5820** | **0.6445** | **0.5591** | 3.594 |
| C title only | 0.4844 | 0.5781 | 0.4696 | 3.328 |

B beats A again, in the low-overlap half as well (recall@3 0.4298 against
0.4050, nDCG@5 0.4026 against 0.3624), and the spread compression is the
same shape (0.352 -> 0.270 -> 0.000; this model's logits live on a much
narrower scale, which is the calibration point `_rerank.py`'s docstring
already makes). Two rerankers from different training lineages agree on
the direction.

### Verdict against the pre-registered bar -- cleared, and declined anyway

The bar was: an improvement in recall@3 or nDCG@5 that **survives the
low-overlap stratum**, with no collapse in within-document spread.
**Both hold, on two ground truths and two rerankers**, on the narrow
claim that 786 improves the reranker it changes -- with two things
against it that the issue does not mention: the gain is roughly halved
once the ground-truth leak is stratified out, and `distinct@5` pays about
a quarter of a slot.

**786 is nevertheless declined** (2026-09-17), and the reason is a defect
in the bar rather than in the numbers, which is worth recording in that
order. The bar compared B against **A**, the reranker as it exists. The
comparison that decides whether to ship is B against **arm 0**, what runs
today -- and `[enrich].rerank` is off by default, so arm 0 is not arm A.
Against arm 0 on real logged queries the change is recall@5 **+3 of 96**
and nDCG **+0.002**. The plan asked the wrong baseline of a path that is
opt-in, and pre-registering a bar does not make it the right question; it
makes the mismatch visible, which is the whole reason it was written down
first.

So the finding stands and the change does not ship: title augmentation
repairs a reranker nobody is running, at a measured cost to source
diversity. The arm is committed (`--input-arms`), so if
`rerank = true` ever becomes defensible on its own -- which
[the 2026-08-26b cost section](#2026-08-26b-what-cross-encoding-the-over-fetched-passages-costs)
argues against at 2.5x-5.75x a search call -- this is one command to
re-measure and a four-line change to build.

What this does **not** support is turning `rerank` on. Arm 0 still beats
arm A on the live logs, and B only brings the reranked path back to
level.

Nor does it make the dense path competitive. On this same 256-query set
the 2026-08-26 section's BM25 row is recall@3 0.7695, recall@5 0.8047,
nDCG@5 0.7321 -- and that row is the one cross-section number here that
*is* like-for-like, because BM25 never touches the Chroma collection this
run's embedding-model deviation is about. Arm B's 0.6133 / 0.6719 /
0.5860 remains well short of it.

Reproduce (the `EMBED_*`/`RERANK` pins matter -- this host's own
`config.toml` runs cap 5 and `rerank = true`, which would make the
replication assertion measure a different pipeline):

```bash
CHITRAGUPTA_PROJECT=/workspace EMBED_TOP_K=5 EMBED_MAX_PASSAGES_PER_SOURCE=3 \
  EMBED_OVERFETCH_MULTIPLIER=4 RERANK=false \
  EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2 \
  .venv-full/bin/python bench/bench_rerank_position.py \
  --input-arms --tag 2026-09-17-rerank-title-input
```

Add `--ground-truth live` with `BENCH_BOOK_DOSSIERS` pointed at a
snapshot that still has the chapters' `retrieval.md` for the second
table, and `--rerank-model BAAI/bge-reranker-base` for the last one.

Records: `bench/results/2026-09-17-rerank-title-input/`,
`-live/`, `-bge/`, each `rerank_title_input.json`.

## 2026-09-17 (#788): BM25's `k1` and `b`, swept -- and why neither default moved

`bench/bench_retrieval_bm25_params.py` (new). Issue #788 points at a
comment `chitragupta/core/draft/retrieval_scoring.py` had been carrying in as many
words: `k1 = 1.5` and `b = 0.75` were "the usual defaults, not tuned
against this corpus specifically". They are TREC-era ad-hoc retrieval
values, chosen on news and web documents. This corpus is neither -- 646
ledger items, 501 of them parsed, running from a four-page paper to a
whole book, which is the length spread `b` exists to handle and the place
an inherited value is least likely to be right.

`k1` sets how fast a term's frequency saturates: how much the ninth
mention of a word adds over the first. `b` sets how strongly a document's
score is normalized by its length, from 0 (not at all) to 1 (in full).
One parameter at a time, Ni et al.'s protocol as everywhere else here --
every row moves one with the other at its default, and there is no
interaction arm, because the question is whether either default is wrong
rather than where the joint optimum is.

**Measured twice, and the second run is the one in the tables.** The
first was taken before #790 lowered the token floor from three characters
to two. That change moves every document's token count, which is BM25's
length-normalization denominator, so it moves `avgdl` and therefore every
figure a `b` arm produces -- a sweep of the length parameter measured
against a superseded tokenizer is not a result about the shipped ranker.
Re-run on the merged tree, the **conclusions did not move**: the baseline
improved (recall@5 0.8101 -> 0.8178, nDCG@5 0.7254 -> 0.7319, consistent
with what #790 measured for itself), `k1` still peaks at 8.0 by the same
seven queries, and 0.75 is still `b`'s recall@5 peak. Worth stating as the
robustness check it accidentally became: the reading below survived a real
change to the tokenizer underneath it.

**Three k values, because these two parameters move rank more often than
they move discovery.** A paper pushed from rank 6 to rank 4 is invisible
at recall@5 alone. The tables below are read at k = 3, 5 and 10, and the
`b` arm is the reason that was worth doing: its two best rows are the two
where the three k values disagree with each other.

### One ground truth, and it is the one that cannot decide `k1`

This repository has two BM25 ground truths. Only the **self-retrieval**
set could be built on the measuring host: 258 bib entries with an
author-assigned `keywords` field and parsed text, where the query is a
paper's own keywords and the correct answer is that paper. The
**live-logged** set -- 96 real `search`-mode queries a human typed while
drafting -- is built from this book's dossiers, which are gitignored
per-host data; they are absent from this host and from every snapshot on
it, so the run reported the set missing by name and scored the other.
The 48-pair drafting ground truth was not run either, for the reason the
2026-09-04 fusion entry gives.

That matters more here than it would for most questions, because the
available set is **structurally favourable to a weak-saturation `k1`**.
Its query is a list of terms the correct paper's own text repeats, often
many times; turning `k1` up is precisely "let raw repetition count for
more", which on this ground truth is close to a direct proxy for "is this
the right paper". `bench_retrieval_stemming.py` names the same bias in
the same set from the other direction -- it favours exact surface match
-- and #762 leaned on the live-logged arm for exactly this reason.

258 rows rather than the 256 earlier entries quote: the bib export has
moved since, so no absolute figure below is comparable with the 2026-08-16
or #762 self-retrieval rows.

### `k1`, with `b` at 0.75 (258 author-keyword queries)

| arm | recall@3 | recall@5 | recall@10 | nDCG@5 | Δ nDCG@5 | better / worse (MRR@10) |
|---|---|---|---|---|---|---|
| baseline (k1 = 1.5, b = 0.75) | 0.7636 -- | 0.8178 -- | 0.8566 -- | 0.7319 | -- | -- |
| k1 = 0.0 | 0.3837 **-98 queries** | 0.4690 **-90 queries** | 0.5853 **-70 queries** | 0.3415 | -0.3904 | 5 / 161 |
| k1 = 0.3 | 0.7054 **-15 queries** | 0.7558 **-16 queries** | 0.8178 **-10 queries** | 0.6633 | -0.0686 | 4 / 43 |
| k1 = 0.6 | 0.7326 **-8 queries** | 0.7752 **-11 queries** | 0.8411 **-4 queries** | 0.6934 | -0.0385 | 2 / 31 |
| k1 = 0.9 | 0.7481 **-4 queries** | 0.7868 **-8 queries** | 0.8450 **-3 queries** | 0.7003 | -0.0316 | 2 / 30 |
| k1 = 1.2 | 0.7597 **-1 query** | 0.8023 **-4 queries** | 0.8605 **+1 query** | 0.7175 | -0.0144 | 1 / 12 |
| k1 = 2.0 | 0.7829 **+5 queries** | 0.8256 **+2 queries** | 0.8643 **+2 queries** | 0.7441 | +0.0122 | 16 / 3 |
| k1 = 3.0 | 0.7752 **+3 queries** | 0.8333 **+4 queries** | 0.8643 **+2 queries** | 0.7498 | +0.0179 | 22 / 11 |
| k1 = 5.0 | 0.7752 **+3 queries** | 0.8372 **+5 queries** | 0.8721 **+4 queries** | 0.7525 | +0.0206 | 26 / 13 |
| k1 = 8.0 | 0.7829 **+5 queries** | 0.8450 **+7 queries** | 0.8721 **+4 queries** | 0.7537 | +0.0218 | 28 / 15 |
| k1 = 12.0 | 0.7829 **+5 queries** | 0.8411 **+6 queries** | 0.8682 **+3 queries** | 0.7440 | +0.0121 | 25 / 21 |
| k1 = 20.0 | 0.7597 **-1 query** | 0.8178 0 queries | 0.8605 **+1 query** | 0.7308 | -0.0011 | 25 / 24 |

### `b`, with `k1` at 1.5 (the same 258 queries)

| arm | recall@3 | recall@5 | recall@10 | nDCG@5 | Δ nDCG@5 | better / worse (MRR@10) |
|---|---|---|---|---|---|---|
| baseline (k1 = 1.5, b = 0.75) | 0.7636 -- | 0.8178 -- | 0.8566 -- | 0.7319 | -- | -- |
| b = 0.0 | 0.5775 **-48 queries** | 0.6395 **-46 queries** | 0.7442 **-29 queries** | 0.4986 | -0.2333 | 11 / 123 |
| b = 0.25 | 0.6977 **-17 queries** | 0.7481 **-18 queries** | 0.8178 **-10 queries** | 0.6406 | -0.0913 | 15 / 66 |
| b = 0.5 | 0.7403 **-6 queries** | 0.7946 **-6 queries** | 0.8450 **-3 queries** | 0.6902 | -0.0417 | 13 / 43 |
| b = 0.625 | 0.7481 **-4 queries** | 0.8062 **-3 queries** | 0.8527 **-1 query** | 0.7049 | -0.0270 | 10 / 28 |
| b = 0.875 | 0.7636 0 queries | 0.8062 **-3 queries** | 0.8605 **+1 query** | 0.7344 | +0.0025 | 13 / 13 |
| b = 1.0 | 0.7674 **+1 query** | 0.8101 **-2 queries** | 0.8566 0 queries | 0.7358 | +0.0039 | 23 / 19 |

Deltas are stated in **queries** rather than percentage points, per this
file's own ["Power, stated plainly"](#power-stated-plainly): one query in
258 is 0.39pp, and a table of four-decimal recalls invites reading three
of those decimals as signal. The **better / worse** column is the count
of individual queries whose own correct answer moved up or down, by
reciprocal rank over the top 10 -- so a paper that moves from rank 11 to
rank 12 reads as unchanged, which is the same depth every other column in
the row is measured at. It is there because a mean can hide a swap: an
arm that promotes four papers and demotes four reports no movement at
all.

**Decision: ship both as settings, leave 1.5 and 0.75. Declined for `b`;
undecided for `k1`, and the two are not the same verdict.**

- **`b` has nothing better to offer, and the three k values are how you
  can tell.** The default sits at the recall@5 peak: every row below 0.75
  loses on all three k values and on nDCG, monotonically, and the two
  rows above it trade. `b = 0.875` is flat at k = 3, gives back 3 queries
  at k = 5 and buys 1 at k = 10; `b = 1.0` buys 1 at k = 3, gives back 2
  at k = 5 and is flat at k = 10. Both raise nDCG@5 by under 0.004. A
  parameter whose best candidate is positive at one cutoff and negative
  at another, on a 13-better/13-worse split, is a parameter with no
  better value -- and at nDCG@5 alone `b = 1.0` would have read as
  "+0.0039, adopt it". This is the arm that justifies the issue's own ask
  for three k values.
- **`k1` is a real, large, single-arm preference, and that is exactly why
  it is not adopted.** The curve rises from 1.5 to a peak at **8.0** --
  +7 queries at recall@5, +5 at k = 3, +4 at k = 10, +0.0218 nDCG@5, 28
  queries better against 15 worse -- then turns down through 12.0 and is
  back to the baseline by 20.0. It is a peak rather than a grid edge,
  which a first run stopping at 5.0 could not have said. But "let raw
  repetition count for more" is the one change this ground truth is built
  to reward, and the arm that would contradict it is the one this host
  cannot build. **Seven queries on the circular set is not evidence for a
  default.** #762 declined a weaker version of the same offer -- title
  weighting, positive on both arms -- for less reason than this.

**What changes in the code, therefore, is only that they are settings.**
`[retrieval].k1` and `[retrieval].b` are configurable, validated at load
(`k1` finite and at least 0, `b` inside [0, 1] -- outside it the
normalizer `1 - b + b * dl/avgdl` goes negative for a short document and
flips the sign of BM25's denominator), and ship at the values they had.
Both also govern the passage unit (#769), which shares this scorer.

**`PYTHONHASHSEED` is pinned at 0, and finding out why is a result.**
`bm25_scores` accumulates a document's score by iterating `set(terms)`,
and a set of strings iterates in a per-process randomized order, so the
last bits of a score move between runs and a near-tie can resolve either
way. Measured across four seeds: every arm above is identical to four
decimals **except `k1 = 0.0`**, which moved recall@3 over 0.380--0.411.
That is where it belongs -- `k1 = 0` collapses every non-zero frequency
to 1 and manufactures ties in bulk -- so no row anything rests on is
affected. It is nonetheless a real property of the shipped ranker, not of
this bench: `retrieval.search()` has it too, at the same scale. Left as
found rather than fixed here, because sorting the term set is a change to
scoring that #788 did not ask for.

**What this does not measure.** Precision, at any k -- every figure is
recall or nDCG against a relevant set, so a parameter that surfaces a
worse paper into an empty slot is invisible, the same gap #762 records.
The interaction between the two parameters, deliberately. And the whole
question on **real drafting queries**, which is not a limitation of the
method but of the host: the single thing that would close #788 properly
is re-running this script with `BENCH_BOOK_DOSSIERS` pointed at a
snapshot that still holds the book's retrieval logs, and reading the
`k1` table above against what that arm says.

Reproducing:

```
cp config.toml.example config.toml   # worktree only; gitignored per-host data
PYTHONHASHSEED=0 CONTENT_DIR=/workspace/content BIB_FILE=/workspace/papers/bibliography.bib \
  BENCH_BOOK_DOSSIERS=/workspace/content/backup/<date>-content/dossiers/books/digital-twins-for-software-engineers \
  .venv-full/bin/python bench/bench_retrieval_bm25_params.py --tag <tag>
```

`BENCH_BOOK_DOSSIERS` is #762's override and does nothing on a host
without such a snapshot, which is the case this run was in: the
live-logged arm is simply absent from the record rather than zeroed.
`--only self-retrieval` scores that set alone on a host that has both.

**The record carries the question set, and the first version of it did
not.** Neither ground truth here is a committed list: the self-retrieval
set is derived at run time from `papers/bibliography.bib`'s `keywords`
fields and the live-logged set from a book's dossiers, both of which are
gitignored per-host data. That data drifts -- the 2026-08-16 and #762
entries score **256** self-retrieval rows where this one scores **258**,
because the bib was re-exported in between. So a table of aggregates
alone is not reproducible: a later run asks a different set of questions
and has nothing to diff against. `bm25_params.json` therefore carries a
`queries` object, keyed by ground-truth name, holding every
`(key, query, relevant)` triple that was scored -- 258 of them here,
each one a bib entry's own author-assigned keywords paired with the
citekey that is the correct answer. `key` joins to the `better`/`worse`
lists in `movements`. The earlier entries in this file do **not** have
this and cannot be recovered; that is a real limit on re-checking them,
not a reason to doubt their direction.

**Writing the questions down immediately found a flaw in them, which is
the argument for having done it.** Of 258 rows, only **237 carry a
distinct query**, and the 38 rows in the overlap split two ways:

- **27 rows are 13 Zotero duplicate entries** -- `marosi_interoperable_2022`
  and `marosi_interoperable_2022-1` are one paper catalogued twice, with
  one `keywords` field between them. Self-retrieval scores each row
  against *its own* citekey, so whenever the ranker returns the twin the
  row counts as a miss no matter how good the retrieval was.
- **11 rows are 4 groups of genuinely different papers sharing a
  `keywords` field**, 7 of them on the arXiv category string
  `Computer Science - Software Engineering`. That is a subject
  classification, not a topical query, and no ranker can pick the
  intended one of five papers from it.

**What this does and does not do to the tables above.** It depresses the
absolute recall figures -- the real ceiling is below 1.0 by construction,
so 0.8178 understates how well the ranker does. It does **not** flip the
comparison, because every arm is scored on the identical rows, and the
`k1` and `b` conclusions are read from deltas rather than levels. It does
add noise to those deltas: a setting that reorders two near-identical
twins moves a row for a reason that has nothing to do with the setting,
and 6 rows of noise against a 7-query effect is not a comfortable ratio.
Treat the `k1 = 8` gain as weaker than its raw number, which is the same
direction the circularity argument above already pushes it. Filtering
duplicate entries and category-only keyword fields out of the ground
truth is the obvious next measurement, and it was not run here.

Record: `bench/results/2026-09-17-bm25-params/bm25_params.json`.

## 2026-09-17 (#772's neighbourhood): can a paper's abstract choose which passages a drafting session is shown?

`bench/bench_retrieval_abstract.py` (new). The one mechanism this
repository has for using an abstract in retrieval is
`[retrieval].weight_abstract` (#762), and it is measured to do nothing:
recall unchanged at every weight on the live-logged arm, a monotone loss
on the self-retrieval one, with the field populated for 318 of 642 items
so it is not a coverage artefact ([2026-09-15](#2026-09-15-762-field-weighted-bm25----the-seam-lands-the-weights-do-not)).

That arm weights an abstract's terms inside a *document*'s bag of words,
where a 173-word abstract is ~3% of a 5,500-token document and BM25's
saturation has flattened most of what it added. The **passage unit**
(#769) makes the question live again and changes it: there the ranked
object is one paragraph, so an abstract can act on *selection* -- which
paragraphs of which papers a drafting skill is handed -- rather than on a
document's score. Field weights are inert on that unit by construction,
so none of what follows is reachable by turning a `[retrieval]` dial.

Four mechanisms, each a different belief about what an abstract is for:

- **`prior`** -- the paper's abstract score fused into every one of its
  passages, min-max normalized within the query's pool and convex-combined
  at `lambda` (`bench_retrieval_fusion.py`'s calibration, reused). *The
  passage unit gave up too much pooling; an abstract is the cheapest way
  to put some back.*
- **`shortlist`** -- abstracts rank the papers, the top `N` are the only
  papers whose passages may be returned. *The abstract is a good filter
  and a poor scorer.*
- **`centrality`** -- a passage lifted by how much of its own vocabulary
  its own abstract shares, independent of the query. *A paragraph
  restating the paper's thesis is better evidence than one down a
  side-alley.*
- **`exclude-abstract`** -- passages that are themselves abstract text are
  dropped. *An abstract is a summary, and handing a drafting skill the
  summary when it asked for evidence is the failure, not the feature.*

All four collapse to citekeys before scoring, like every passage row here.
`abstract_share@5` is the share of returned passages that are the
abstract's own text -- carried beside recall and nDCG because it turns out
to be the row that explains the others.

### Before the four arms: can an abstract *replace* full text as the paper ranker?

Asked separately and first, because the four mechanisms below all
*modify* a ranking while this one *substitutes* for it -- and because it
is the shape a reader proposes immediately on seeing that abstracts are
cheap. An abstract index is 318 documents averaging 177 tokens; it builds
in about two seconds, so cost is not the question and a tier-1 answer
would carry to tier 3 unchanged. Quality is the question.

| subset | ranker | recall@5 | nDCG@5 |
|---|---|---|---|
| self-retrieval, all 256 | full-text BM25 (as shipped) | 0.8164 | 0.7220 |
| self-retrieval, all 256 | abstract-only, no fallback | 0.4453 | 0.3852 |
| self-retrieval, all 256 | abstract-first, full-text fallback | 0.4453 | 0.3852 |
| self-retrieval, answer has an abstract (145) | full-text BM25 (as shipped) | 0.7931 | 0.6961 |
| self-retrieval, answer has an abstract (145) | abstract-only, no fallback | 0.7862 | 0.6801 |
| self-retrieval, answer has an abstract (145) | abstract-first, full-text fallback | 0.7862 | 0.6801 |
| live logs, all 96 | full-text BM25 (as shipped) | 0.8854 | 0.4596 |
| live logs, all 96 | abstract-only, no fallback | 0.6979 | 0.2688 |
| live logs, all 96 | abstract-first, full-text fallback | 0.6979 | 0.2688 |

**The fallback tier is unreachable, and structurally rather than
weakly.** `abstract-first` ties `abstract-only` on every row because its
first tier is every paper that has an abstract -- 318 of 642 -- so the
second tier begins at rank 319 and no `k` a caller would ask for reaches
it. Demoting a paper instead of dropping it changes nothing at k=5. The
tie is an identity, not a null result, and `self_check` asserts it as one
so a genuinely broken fallback cannot hide behind the same two rows.
Making the fallback consultable means *interleaving* the two rankings by
score rather than stacking them, which needs per-query calibration: the
two routes have different `N`, different `avgdl` and different IDF, so
their raw scores are not comparable. That is a different arm and an
honest one; it is not this one.

**On the papers that have one, the abstract is very nearly a substitute
-- and that is the trap, not the finding.** Restricted to the 145
self-retrieval queries whose own correct answer has an abstract,
abstract-only loses **one query in 145** and 0.0160 nDCG against full
text, using ~3% of the document's tokens. As a compact representation
that is a genuinely strong number. But it is the arm whose query is the
paper's own author keywords, which authors also write into the abstract,
so it is the *most* favourable possible reading. On real drafting queries
the same substitution costs **18 queries in 96** and nearly halves nDCG.
The compactness is real; the substitutability is an artefact of how that
ground truth is built.

**So: not a substitute.** Which makes the four arms below the right
question after all -- if an abstract cannot replace the ranking, can it
improve one.

### Keyword self-retrieval (256 author-keyword queries)

56.64% of this arm's correct answers have an abstract at all.

| arm | recall@5 | Δ | nDCG@5 | abstract_share@5 |
|---|---|---|---|---|
| passage baseline (as shipped) | 0.6992 | -- | 0.5956 | 0.1023 |
| + abstract prior, lambda = 0.1 | 0.6914 | **-2 queries** | 0.5950 | 0.1344 |
| + abstract prior, lambda = 0.25 | 0.6680 | **-8 queries** | 0.5687 | 0.1953 |
| + abstract prior, lambda = 0.5 | 0.4453 | **-65 queries** | 0.3892 | 0.2797 |
| + abstract prior, lambda = 0.75 | 0.4062 | **-75 queries** | 0.3700 | 0.3023 |
| abstract shortlist, N = 10 | 0.4297 | **-69 queries** | 0.3723 | 0.2263 |
| abstract shortlist, N = 25 | 0.4258 | **-70 queries** | 0.3686 | 0.1872 |
| abstract shortlist, N = 50 | 0.4102 | **-74 queries** | 0.3570 | 0.1677 |
| abstract shortlist, N = 100 | 0.3945 | **-78 queries** | 0.3466 | 0.1521 |
| x abstract centrality, mu = 0.25 | 0.6992 | 0 queries | 0.6018 | 0.2047 |
| x abstract centrality, mu = 0.5 | 0.6875 | **-3 queries** | 0.5926 | 0.3555 |
| x abstract centrality, mu = 1.0 | 0.6328 | **-17 queries** | 0.5275 | 0.5625 |
| x abstract centrality, mu = 2.0 | 0.5195 | **-46 queries** | 0.4311 | 0.7633 |
| x abstract centrality, mu = 4.0 | 0.4453 | **-65 queries** | 0.3815 | 0.8477 |
| x abstract centrality, mu = 8.0 | 0.4336 | **-68 queries** | 0.3718 | 0.8805 |
| exclude abstract passages | 0.6641 | **-9 queries** | 0.5444 | 0 |

### Live drafting logs (96 real `search`-mode queries)

62.26% of this arm's correct answers have an abstract at all.

| arm | recall@5 | Δ | nDCG@5 | abstract_share@5 |
|---|---|---|---|---|
| passage baseline (as shipped) | 0.7604 | -- | 0.3248 | 0.0167 |
| + abstract prior, lambda = 0.1 | 0.7604 | 0 queries | 0.3271 | 0.0500 |
| + abstract prior, lambda = 0.25 | 0.7604 | 0 queries | 0.3388 | 0.0958 |
| + abstract prior, lambda = 0.5 | 0.6771 | **-8 queries** | 0.2539 | 0.2063 |
| + abstract prior, lambda = 0.75 | 0.5417 | **-21 queries** | 0.2013 | 0.2417 |
| abstract shortlist, N = 10 | 0.6979 | **-6 queries** | 0.2601 | 0.1375 |
| abstract shortlist, N = 25 | 0.7188 | **-4 queries** | 0.2683 | 0.0896 |
| abstract shortlist, N = 50 | 0.7292 | **-3 queries** | 0.2672 | 0.0563 |
| abstract shortlist, N = 100 | 0.7500 | **-1 query** | 0.2829 | 0.0479 |
| x abstract centrality, mu = 0.25 | 0.7604 | 0 queries | 0.3218 | 0.0833 |
| x abstract centrality, mu = 0.5 | 0.7708 | **+1 query** | 0.3272 | 0.1562 |
| x abstract centrality, mu = 1.0 | 0.7812 | **+2 queries** | 0.3404 | 0.3271 |
| x abstract centrality, mu = 2.0 | 0.7292 | **-3 queries** | 0.3028 | 0.5667 |
| x abstract centrality, mu = 4.0 | 0.7083 | **-5 queries** | 0.2791 | 0.7375 |
| x abstract centrality, mu = 8.0 | 0.6875 | **-7 queries** | 0.2844 | 0.8167 |
| exclude abstract passages | 0.7500 | **-1 query** | 0.3215 | 0 |

**Decision: decline all four. Nothing in `chitragupta/` behaves
differently; `retrieve search --unit passage` is unchanged.**

- **Not one arm is supported by both ground truths.** The only rows that
  gain anywhere are `centrality` at mu = 0.5 and 1.0 on the live-logs arm
  (+1 and +2 queries) -- and the same two settings cost **3 and 17
  queries** on self-retrieval. `prior` is flat on live logs at its best
  and loses 2 to 8 queries on self-retrieval at the same settings. This
  file's standing rule since #762 is that a value no arm contradicts is
  the bar; nothing here clears it.
- **The arm structurally favourable to abstracts is the one that says no
  loudest, and that is the finding.** Self-retrieval's query is the
  paper's own author-assigned keywords, which an author routinely also
  writes into the abstract -- the circularity #762's entry warns about,
  which should give every arm here a head start. Instead
  `centrality` at mu = 1.0 costs 17 queries there while gaining 2 on real
  drafting queries. An effect that reverses on the arm biased *toward* it
  is not a weak effect; it is a different effect than the one claimed.
- **Every gain is made of abstract text, and `abstract_share@5` is where
  to see it.** On the live-logs arm the best row, `centrality` at mu = 1.0,
  moves the share of returned passages that are abstract text from
  **1.67% to 32.71%**. Push the same dial further and the share reaches
  88% while recall falls off a cliff on both arms. So the mechanism is not
  "find the paper that argues this"; it is "return the summary instead of
  the paragraph", which is the one substitution the passage unit exists to
  prevent -- #769 exists so the text handed to a drafting skill is the
  text that scored, and a summary is not evidence for a claim.
- **`shortlist` is the clean decline.** It loses on both arms at every
  size, catastrophically on self-retrieval (-69 to -78 queries), for a
  structural reason the `reachable` figures state: only **56.64%** and
  **62.26%** of each ground truth's correct answers have a detectable
  abstract at all, so a shortlist built from abstracts cannot reach the
  rest. An abstract is not a filter on this corpus because it is not
  present often enough to be one.
- **`exclude-abstract` is declined too, and that is worth saying
  separately.** Dropping abstract passages costs 9 queries on
  self-retrieval and 1 on live logs. So abstract passages are pulling
  their weight as retrieval targets at the shipped settings -- they are
  1.67% and 10.23% of returned passages, and removing them loses real
  answers. The finding is not "keep abstracts out"; it is **leave the
  balance where BM25 put it**, and neither amplify nor suppress.

**What this says about #772.** That issue proposes re-pointing the
abstract *field* at the enrichment layer's sidecar. It is about where the
abstract is read from, and this entry is about what an abstract can do
once read -- but the two meet at the same place: #762 measured the field
as inert on the document unit, and this measures four ways of using the
same text on the passage unit and finds none that both arms support. A
better-sourced abstract feeding a mechanism that does not pay is still a
mechanism that does not pay. Anyone implementing #772 should have a
reason the re-pointing changes that, and the re-pointing also needs the
fingerprint change `retrieval_scoring.field_texts`' docstring names --
the corpus layer rewrites the `.txt` whenever it rewrites its own
sidecar, and the enrichment layer does not.

**Reproducing.** One BM25 pass per query, not one per arm: every arm is a
transform of the same two score dicts, so thirteen rows cost two passes.
`self_check` fabricates a difference each of the four mechanisms must
see -- an arm that silently does nothing publishes a row identical to the
baseline, and a table of thirteen ties reads as "the abstract does not
help" when it means "the harness never applied it".

```
CONFIG_PATH=<config with [content].dir at the live corpus> \
  .venv-full/bin/python bench/bench_retrieval_abstract.py \
  --tag 2026-09-17-abstract-passage-selection \
  --live-dossiers content/backup/20260901-content/dossiers/books/digital-twins-for-software-engineers
```

Record:
`bench/results/2026-09-17-abstract-passage-selection/abstract_passage_selection.json`.

## 2026-10-29 (#1054): the connector rules, benched before their thresholds were fixed

**The question.** `figure check`'s connector rules `c1` to `c7` measure
the lines TikZ drew (the probe hook, `core/review/figure_layout/_drawn.py`).
The v3 plan set starting thresholds and said to run them over the house
figures and the drafted ones first, because a rule that fires on sound
figures teaches an author to allow it rather than read it. This is that
run, and what it changed.

**The corpus.** 59 figures: the 49 under this host's `content/drafts/`
(a book, a tutorial, a thesis chapter), the 7 scaffolds and the 3
exemplars. 279 connectors (lines whose ends touch two different nodes),
and 244 stroked lines that are not (axes, plots, bus lines, self-loops),
which the rules do not check and the report counts.

**First run, at the plan's thresholds, and the last.** Findings per
rule, all 59 figures (scaffolds and exemplars in brackets):

| Rule | First run | After the rulings below |
| --- | --- | --- |
| `c1-orthogonal` | 32 (0) | 32 (0) |
| `c2-tag-clearance` | 30 (1) | 29 (1) |
| `c3-coincident` | 1 (1) | 0 (0) |
| `c4-attach` | 79 (17) | 10 (3) |
| `c5-transit` | 2 (0) | 0 (0) |
| `c6-tag-covered` | 7 (2) | 2 (2) |
| `c7-dangling-tip` | 12 (0) | 1 (0) |

**How a firing was judged.** Every firing on a scaffold or exemplar,
and every firing of `c3`, `c5` and `c7`, was read in the rendered figure,
with a sample of `c1`, `c2`, `c4` and `c6` in the drafts (13 figures in
all). A firing is a false positive when the figure is sound and the rule
misread it; each false-positive shape became a must-not-fire test before
the rule changed.

**`c2` must measure the text, not the node box.** Over the 101 tags on a
connector:

| Gap to the tag's own line | Node box | Text box |
| --- | --- | --- |
| under 0.1mm | 95 | 8 |
| 0.1 to 0.8mm | 0 | 19 |
| 0.8 to 3mm | 6 | 71 |
| over 3mm | 0 | 3 |

`above`, `left` and the rest anchor the node box on the line, so by the
box nearly every tag is "on" it. The house `cgtag` sets its text 1.0mm
from the line (measured), which TIKZ-STYLE.md describes as "about 1mm
clear", so the plan's 0.8mm lower bound stands. The 19 at 0.1 to 0.8mm
are figures' own filled `lbl` styles (`inner sep=1pt`), the "tag filled
over its line" TIKZ-STYLE.md rules out, and the 8 under 0.1mm sit on
their lines. Both are true positives.

**What changed, each from a false positive read in the figure:**

- **`c3` skips two connectors that share an end point.** `retrieval.tex`
  forks one trunk from the query into two routes; the reader follows it.
- **`c4` measures only a straight connector's end whose last piece meets
  its side square on, counts ends at one point once, skips zones, and is
  exempt where `c1` is.** 69 of its 79 findings were ends of diagonal or
  bent edges (the branching tree, the control loop's bends,
  `types-of-twins.tex`), which land off a midpoint by geometry and are
  `c1`'s finding or a `bend`'s construction; or ends on zone cards
  (`pctrl-blocks.tex`, `three-layers.tex`, 29mm "off").
- **`c4`'s lone-end tolerance is 1mm, not 0.5mm.** `c1` accepts a line up
  to 1mm off level, which then lands up to 1mm off one midpoint; six
  findings at 0.5 to 0.7mm were the two rules disagreeing.
- **`c5` ignores a node under 2mm in both dimensions, and an unframed
  zone.** `gain-as-fraction.tex` sets a dot on a number line on purpose.
- **`c6` ignores an unframed zone, and `c2` and `c6` skip a turned tag.**
  `data-flow-test.tex`'s tag runs past an undrawn `fit`, which hides
  nothing; `twin-pgm.tex`'s `sloped` tag measured square to the page is
  not where it was set. The hook reads each node's transform for this,
  and whether a frame was painted for it; a `fit` node's text box is its
  whole area, so text width cannot tell a group from a label.
- **`c7` reads only an arrow that leaves a node, and a tip lands within
  1mm.** Its 11 false positives were axes (`value-ladder.tex`,
  `two-time-advances.tex`), a two-headed dimension line
  (`four-timestamps.tex`) and arrows that stop just short of the axis
  they point at (`residual-doses.tex`, 0.6 to 1.0mm). The one left is the
  defect it was added for: `paper-twin-loop.tex`'s `reading` arrow, which
  stops 7.4mm beside the twin.

**What still fires, and whose it is.**

- `c1`, 32 on 15 drafted figures: straight diagonals between offset
  nodes, read in `three-layers.tex` and `twin-pgm.tex`. The two automata
  (`pump-markov-chain.tex`, `turbine-mode-machine.tex`) are 12 of them
  and are what `% cg-layout: state-machine` exempts once declared.
- `c4`, 10: `architecture.tex`'s `review.north` (6.0mm, visibly off) and
  `simulator-anatomy.tex`'s two ends bunched on one half are true
  positives; two ends 2.3mm off even spacing on a 50mm side
  (`three-digital-objects.tex`) are the rule as specified and arguable.
- `c6`, 2: `architecture.tex`'s `ledger` tag straddles two zone borders.
- On the scaffolds and exemplars, 6 findings remain: `control-loop.tex`'s
  `output` tag 0.6mm from its bend (a near-touch, though it is the house
  `cgtag`), and `architecture.tex`'s three `c4` and two `c6`. Clearing
  them is #1050's (1e) work, not this item's.

**Then `node-overlap`, over every drawn node, and house block v4.**
After the run above, `figure check`'s `node-overlap` was widened to every
node the probe drew, because `architecture.tex`'s zone titles (unnamed,
drawn by a macro) collided with nothing reporting it, and the house block
moved to one type size (v4). The last run, all 59 figures:

| Rule | Findings (house figures) |
| --- | --- |
| `c1-orthogonal` | 32 (0) |
| `c2-tag-clearance` | 29 (1) |
| `c3-coincident` | 0 (0) |
| `c4-attach` | 7 (0) |
| `c5-transit` | 0 (0) |
| `c6-tag-covered` | 2 (2) |
| `c7-dangling-tip` | 1 (0) |
| `node-overlap` | 21 (0) |

Its first run fired 16 times on the house figures, every one a step
badge, the 5.8mm disc `\cgstep` sets over a node's corner on purpose; a
round node under 7mm is now left out. Of the 21 left, all in drafted
figures, the ones read in the figure are real (`two-time-advances.tex`'s
panel title over `e1`, `simulator-anatomy.tex`'s `io` and `solver`) or
cramped (`rtf-regimes.tex`, `mock-vs-rig.tex`'s two panels), and
`three-windows.tex`'s sliding windows, drawn edge to edge, are arguable.
This last run is over the scaffolds and exemplars as #1083 (#1050)
redrew them, which cleared every `c4` on them and drew the tree with
orthogonal edges, so `c1` no longer exempts `branching-tree`. What still
fires on them is `control-loop.tex`'s `output` tag, 0.6mm from its bend
(`c2`), and `architecture.tex`'s `ledger` tag across two zone borders
(`c6`), the placement #1083 left for this bench.

**Reproducing.**

```bash
.venv-full/bin/python bench/bench_connector_rules.py \
  --drafts content/drafts \
  --json bench/results/2026-10-29-connector-rules/connector_rules.json
```

`self_check` plants one diagonal connector with a tag and checks that
the gap is measured both ways, that `tally` counts what it is given,
house figures apart, and that the histogram bands a value where the
rule's thresholds do. Record:
`bench/results/2026-10-29-connector-rules/connector_rules.json` (the last
run; figure paths are relative to `--drafts` or to the repository).

## 2026-10-29 (#1055): the contrast and wording rules, before they shipped

**The question.** `figure check`'s `k1-stroke` and `k2-text` hold a
figure's borders, connectors and text to WCAG 2's 3:1 and 4.5:1, and
the user ruled them objective everywhere, so a false positive costs an
author an allow. `w1` to `w3` are advisory and `w4` objective. Do they
fire on sound figures, and is the fix for what they find the one rename
their documentation gives?

**The corpus.** The same 59 figures as #1054's run: the 49 under this
host's `content/drafts/`, the 7 scaffolds and the 3 exemplars, compiled
once each through the probe, which now logs every path's paint and every
run of a node's glyphs.

**Findings, all 59 figures (scaffolds and exemplars in brackets).**

| Rule | Findings | Figures |
| --- | --- | --- |
| `k1-stroke` | 57 (0) | 24 |
| `k2-text` | 52 (0) | 25 |
| `w4-pictograph` | 0 (0) | 0 |
| `w1-case` | 0 (0) | 0 |
| `w2-tag` | 12 (0) | 10 |
| `w3-gloss` | 0 (0) | 0 |

37 of the 49 drafted figures have a `k1` or `k2` finding. Every one is a
plain hue drawn or written where its shade belongs, and every one
measures what the arithmetic says it must:

| Colour, on | Rule | Count | Ratio |
| --- | --- | --- | --- |
| `cgAux` on white | k1 | 57 (50 on white, 7 on a white fill) | 2.31:1 |
| `cgAccent` on white | k2 | 34 | 3.87:1 |
| `cgAux` on white | k2 | 13 | 2.31:1 |
| `cgAlt` on white | k2 | 5 | 3.42:1 |

These figures predate the house block's `Line` and `Text` shades (#1047)
and draw in the five-hue palette, so the fix in each case is the rename
the rule documents (`cgAuxLine`, `cgAccentText`). None of the `cgAccent`
text was large enough for WCAG's 3:1: the size is read from the glyphs,
and these labels are 12pt.

**What changed, each from a false positive read in a figure:**

- **A border drawn in its own fill's colour is not measured.** The first
  run reported every step badge (`cgbadge` draws and fills its disc in one
  `Text` shade) at 1.00:1: 16 findings on the exemplars, none real.
- **A colour written through a macro is shown by its hex code.**
  `rag-stages.tex` colours its stages from a `\foreach` variable, which the
  probe logged as `\c Text`; the colour itself was measured correctly.
- **A node TikZ named itself is shown by its centre.** An unnamed `fit`
  arrives as `tikz@f@1`.
- **A single letter is not a capitalised word.** `w2` first read `12 V`
  and `A+ and B-` as capitalised tags. The 12 left are tags of four
  words or more (`a register becomes a number`, eleven words in
  `four-timestamps.tex`) and one proper noun (`Euler, step 1 min`).
- **`w1` fired 8 times on `retrieval.tex`**, whose names were lower case
  (`vector store`). The exemplar now writes them in sentence case; its
  boxes have a fixed text width, so no measurement moved.

**Reproducing.**

```bash
.venv-full/bin/python bench/bench_contrast_wording.py \
  --drafts content/drafts \
  --json bench/results/2026-10-29-contrast-wording/contrast_wording.json
```

`self_check` plants findings in a draft and a scaffold and checks that
`tally` counts what it is given, house figures apart, and that a k1 or
k2 measurement is read back as its colour pair. Record:
`bench/results/2026-10-29-contrast-wording/contrast_wording.json`
(figure paths are relative to `--drafts` or to the repository).

## 2026-11-10 (#1183): Vale 3.9.1 to 3.26.0, over the shipped drafts

**The question.** `assets/vale/README.md` asks for the shipped drafts to be
re-run before the Vale pin moves, because a release can change how a
format is scoped and the exemptions are what move first. #1183 needs
Vale >= 3.22 (the Journals package does not load on 3.9.1: `E201: has
invalid keys: 'tests'`); 3.26.0 is the latest release.

**The corpus.** The 22 `.md` and `.tex` drafts under this host's
`content/drafts/` (the fifteen-chapter book and its table of contents, a
survey, a deep-research report, a thesis chapter, tutorials), checked
twice with `python -m chitragupta.draft style --json`, once as `en-GB`
and once as `en-US`, and once more with bare `vale --output=line` against
the vendored `vale.ini` with every rule enabled, to compare positions.

**Result: no finding gained or lost.** Keyed by draft, rule and message,
the two versions report the same set; `scripts/check_style_exemptions.sh`
still reports 0 findings in both fixtures. What moved:

| Change | Count | Read |
| --- | --- | --- |
| More occurrences of an existing finding | 7 | `DT` (47 to 49), `modelling` (9 to 10), `centre` (2 to 3), `MODBUS` (13 to 14), `ROI` (12 to 13); each is real prose 3.9.1 missed: inside a hyphenated compound (`plant-modelling`, `three-centre`, `standards-to-ROI`), a list item, or a `.tex` table row |
| An existing finding reported at a different place | 3 | 3.9.1 placed `visualisation` inside the citekey `[@bohlbro_visualisation_2024]` and 3.26.0 on the prose word after it; one `modeling` moved along its line the same way; `GET` moved from a fenced block to an inline code span, wrong in both versions (the finding predates this change) |

So `draft style`'s counts can rise slightly on an existing draft, and no
agenda item appears or disappears.

**Reproducing.** Run `draft style --json --language en-GB` (and `en-US`)
over the same files with each binary first on `PATH`, and compare
`(draft, rule, message)` sets and `count` values.

## 2026-11-20 (#1183, #1186): 32 third-party Vale rules and seven machine-prose rules, over two drafts and the sample project

**The question.** What `draft style` adds once the curated third-party
rules (proselint, ai-tells, Journals, Microsoft) and the seven
humanizer-derived house rules run beside the original six, and how much
of it is right. #1183 and #1186 measured the packages whole; this is the
selection as shipped, with overlapping findings reconciled.

**The corpus.** The two drafts #1183 measured, `thesis-chapter/dt-ecosystem.tex`
(8.7k words) and `survey/digital-twin-architectures.md` (15k words), on
this host's `content/drafts/`, and the five drafts of
`docs/examples/sample-project/`. One run of
`python -m chitragupta.draft style --json --language en-GB` over all
seven. Only counts and classes are recorded here: the two host drafts
are not in this repository.

**Choosing the rules.** A first run with #1183's whole candidate list
found two rules not worth their noise, `ai-tells.VerbTricolon` (70
findings, nearly all real three-item lists) and `Microsoft.Adverbs` (57:
"roughly", "deliberately", "separately"), and two made redundant by a
better rule, `proselint.Annotations` and `proselint.P-Value`. All four
were left out. A probe of every token of every rule file then found the
phrases two packages share; `assets/vale/README.md` has the table of
which rule wins.

**Result: 33 new occurrences (27 distinct findings).** 32 are in the
two host drafts and one in the sample project (its survey's "very");
its tutorial and chapters get none. Every one is `review`.

| Read | Occurrences | What |
| --- | --- | --- |
| Right | 7 | "very" (4), "Almost all" for "most" (2), a pseudo-cleft opening (1) |
| The author's call | 9 | a contrast of the form "X, not Y" (7 in the two drafts; five in one thesis chapter, which is itself the tell), "significant" in its ordinary sense where a reader may hear a statistic (2) |
| Wrong | 17 | inside an inline quotation of a source (9: `Wordiness` 5, `Significant` 3, `ContrastiveFormulas` 1); two acronyms side by side read as shouting (4: `Microsoft.Uppercase`, kept by decision); "all of them" and "all of which", which cannot lose the "of" (2); "entitled to conclude" read as a conclusion marker (1); a scope statement §3 asks for, read as a contrast (1) |

**What it says.** The largest class of wrong findings is not a rule's
fault: `vale.ini` exempts a block quotation but not a quotation inline
in a sentence, so a source's own wording is checked as the draft's. The
house rules rarely meet this, because their lists are short; the
third-party lists are long enough to.

**Follow-up, same day: inline quotations exempted.** Tried first as a
`TokenIgnores` pattern in `vale.ini`, the exemption lost three real
dialect findings outside any quote in the thesis chapter (a pattern
spanning lines moves Vale's positions), and, since it applies to every
rule, made `Acronyms` report 14 acronyms whose expansion sat inside a
quotation. Done instead after Vale runs (`chitragupta/core/draft/style_quotes.py`,
`Acronyms` exempt from it), the same seven drafts went from 89
occurrences (63 distinct findings) to 69 (51). Each removal was checked
by hand: 8 of the 9 wrong findings inside a quotation, and 12 findings
of other rules that were the source's wording too (9 American spellings
in the British-English survey, a "just", a "very", one acronym pair).
The ninth, a contrast whose match runs past the closing mark, stays;
part of it is the draft's.

**Second follow-up: what Vale never saw in a `.tex` draft.** The review
found the words between two ``` ``...'' ``` quotations in one paragraph read as a
Markdown code span. Probing for more, one defect marker planted on each
of the thesis chapter's 839 prose lines, Vale reported 636; one distinct
cliché per line gave 644 (the losses move between runs, because a
repeated identical match is reported once). Blanking the LaTeX citation,
math and command spans to equal-width spaces before Vale reads the text
(`chitragupta/core/draft/style_latex.py`), instead of leaving them to `vale.ini`'s
`TokenIgnores`, recovered all 839 and 840. On the drafts the chapter's
findings rose by four, all `Acronyms`, and each was checked: "DT" three
more times and "FIWARE" and "NIST" once, all in text Vale had not seen,
and an "FMI" finding gone whose expansion sat in hidden text. The same
probe on Markdown drafts lost nothing: every word planted outside the
References section was reported (106 of 106 on the survey, 68 of 68 and
53 of 53 on two sample-project drafts). A first count, published with
this entry, also planted words inside the References list, which
`vale.ini`'s `BlockIgnores` skips on purpose, and read those as losses.

**Reproducing.** Run the command above over the same files and compare
`(draft, rule, match)` sets; `tests/core/draft/test_style_vendored.py` holds the
overlap probe.

## 2026-11-22 (#1232): spelling correction, off and on

`bench_retrieval_spelling.py`, record in
`results/2026-11-22-spelling-correction/`. 497 parsed papers, 69,454
distinct words, 964 distinct logged queries. Acronym expansion off in
every arm.

**Accuracy.** Four synthetic typos of each 5+-letter query word the
corpus contains (5,596 typos of 1,399 words):

| Outcome | Typos |
| --- | --- |
| Corrected to the right word | 5,029 |
| Corrected to another word | 223 |
| No correction | 78 |
| Typo is itself a corpus word, so left alone | 121 |
| Typo under five letters, so left alone | 145 |

95.75% of corrections are right. Of the typos correction could act on,
it fixes 94.3%. Most wrong ones sit one slip from two real words
(`aeing`: `ageing` or `being`) or pick a neighbouring inflection
(`architecturl` -> `architecture`), which still searches the right topic.

**Cost.** Each process with correction on builds the vocabulary once:
0.28 s when the BM25 cache is current, 6.0 s with no cache at all (a
sync re-tokenizes only the papers it changed). After that, each
`query_terms` call with a 5+-letter word pays 26.6 ms, almost all of it
fingerprinting every parsed file to notice a sync. `retrieve` makes two
such calls per query.

**Harm.** 2 of 964 logged queries gained a correction, both on valid
words the corpus lacks: `disagrees` -> `disagree`, which brought one
relevant paper into the top five, and `tumbling` -> `stumbling`, which
put an unrelated paper first. The logs held no genuine typo.

**Recovery.** The keyword self-retrieval set with one typo per query
(254 queries; 201 that correction changed):

| | recall@1 | recall@5 | MRR@5 |
| --- | --- | --- | --- |
| No typo | 0.5866 | 0.8071 | 0.6741 |
| Typo, correction off | 0.5630 | 0.7795 | 0.6488 |
| Typo, correction on | 0.5906 | 0.8071 | 0.6760 |

Correction recovers everything the typo cost. Recall@1 ending above the
clean figure is one query in 254, within noise.

**`--y-prev` prose.** 300 paragraphs of this project's drafts, as
`retrieve search --y-prev` appends them: 56 would gain a correction
(mean 0.22, at most 3), and most would be wrong -- LaTeX commands
(`citep` -> `cited`) and valid words the corpus lacks (`earns` ->
`learns`). The same change therefore excludes `--y-prev` prose from
correction: it is ranked on, never corrected.

**Verdict.** It works when a query has a typo, and agent-written queries
almost never do. It ships off.

## 2026-12-10: retrieval window size against draft quality

`bench_snippet_length.py`, record in
`results/2026-12-10-snippet-length/` (per-run numbers only; the drafts
quote the papers and are kept out of this repository). Does the amount
of source text `draft retrieve` hands a drafting session change the draft
it writes? No earlier entry asks: every retrieval entry above stops at
recall, and [REJECTION.md](../docs/REJECTION.md) leaves "whether the
window sizes matter on a real corpus" open.

**Arms.** One checkout (9.8.0, `6ef8f8fca`) installed five times, each
copy with only `draft retrieve`'s defaults patched. No skill text
changes, so a model that follows the skill gets its arm's window:

| arm | `search --chars` | `evidence --chars` | unit | runs |
| --- | ---: | ---: | --- | ---: |
| s250 | 250 | 300 | document | 3 |
| **s500** (shipped) | 500 | 600 | document | 6 |
| s1000 | 1,000 | 1,200 | document | 6 |
| s2000 | 2,000 | 2,400 | document | 3 |
| passage | -- | 600 | passage | 6 |

**Task.** One survey-writer prompt on digital twin architectures
(reference architectures and ISO 23247, layer separation,
synchronisation, the reference-to-implementation gap), 1,500-2,000
words, no figure, whole corpus. Claude Code (`claude -p --model sonnet`),
terminal policy off, **one run at a time**, on the real corpus: 638
parsed papers, docling with passage sidecars. The sample project's five
papers cannot carry this question: a 2,000-character window there is
most of a paper. s500, s1000 and passage got six runs, the three
comparisons a first screen left open; s250 and s2000 got three.

**Two attempts were thrown away.**

- *Concurrent runs.* Run five at a time, models in different arms wrote
  the same scratch paths (`/tmp/pre.md`, `/tmp/chk.sh`, `/tmp/conf.txt`),
  so one arm could read another's output. This host refuses unprivileged
  user namespaces, so a private `/tmp` per run was not available. Every
  recorded run ran alone, and after each one the `/tmp` paths its own
  transcript names were moved into its run folder.
- *The operator's own Claude Code setup.* A first sequential record of 15
  runs loaded the operator's user-level SessionStart hooks, plugins and
  skills, which put style rules into every session and shaped the prose
  being measured. The record here runs each session under its own
  `CLAUDE_CONFIG_DIR` holding only the login, and the script records the
  init event's non-builtin plugins: none, in all 24 runs. The discarded
  record's headline (single-source paragraphs falling as the window
  grows) **did not replicate**. One run lost its login after one second
  and was rerun; the failed attempt is not counted.

**Scoring.** Every review aid on every draft, with one interpreter
(the s500 install) so that only the drafts differ: `support`,
`provenance`, `quotation`, `uncited`, `synthesis`, `verbatim scan`
(embedding tier included; the corpus's Chroma index copied into each
project for its scan), then `agenda` over their written reports. Plus
the draft's shape, its dossier, and an audit of the transcript.

### The dose mostly did not reach the model

| mean per run | s250 | s500 | s1000 | s2000 | passage |
| --- | ---: | ---: | ---: | ---: | ---: |
| search characters logged (`retrieval.md`) | 21,229 | 140,946 | 130,397 | 229,346 | 131,995 |
| search characters in tool results | 31,534 | 75,802 | 25,204 | 51,630 | 52,023 |
| evidence characters logged | 14,591 | 21,916 | 55,495 | 34,576 | 9,148 |
| evidence characters in tool results | 19,350 | 34,986 | 53,395 | 31,827 | 13,929 |
| retrieve calls cut by a pipe (`cut`, `head`, `sed`, ...) | 4.7 | 6 | 5.5 | 4.3 | 5 |

`retrieval.md`'s `chars` is what the command returned, not what the
model read. Models cut output in their own shell pipes (`| cut -c1-700`,
`| head -c 1800`), and in 20 of 24 runs Claude Code moved an over-long
tool result to a file and showed a 2 KB preview, which the model then
read from in parts (and sometimes more than once, which is how s250's
tool-result count exceeds its log). s2000 logged eleven times s250's
search text; the search text that reached the model differs by 1.6x, and
s1000 saw less than s250. Evidence, called once per paper, tracks the
arm up to s1000 (19k, 35k, 53k) and then falls at s2000 (32k), because
two of its three runs overrode the arm: run 2 passed `--chars 600` on 17
evidence calls, and run 3 asked for 1,500-1,800 characters with
`--windows`. s250 run 3 (`--chars 600,500`, `--windows 1`) and s500 run
1 (`--chars 700,650`) overrode theirs too. No run read `content/parsed/`
directly.

### Quality

| mean (min-max) | s250 | s500 | s1000 | s2000 | passage |
| --- | --- | --- | --- | --- | --- |
| gate failures | 0 | 0 | 0 | 0 | 0 |
| words | 2,343 (2,181-2,466) | 2,667 (2,162-3,170) | 2,326 (2,057-2,596) | 2,625 (2,162-3,090) | 2,479 (2,026-2,934) |
| papers kept | 21 (20-22) | 30.8 (20-42) | 21.2 (15-28) | 27.3 (14-43) | 26.2 (19-38) |
| papers rejected | 32.3 (27-36) | 27 (6-53) | 19 (6-39) | 15.7 (10-21) | 26.8 (14-56) |
| distinct citekeys cited | 21 (20-22) | 30.5 (20-42) | 21.2 (15-28) | 27 (14-42) | 26.2 (19-38) |
| `support` mean score | 0.408 (0.358-0.445) | 0.396 (0.31-0.498) | 0.365 (0.302-0.446) | 0.395 (0.35-0.441) | 0.522 (0.404-0.622) |
| `support` share below 0.5 | 0.595 (0.551-0.682) | 0.618 (0.508-0.72) | 0.654 (0.558-0.712) | 0.605 (0.549-0.656) | 0.477 (0.383-0.585) |
| `provenance` "supported", pooled | 47% (61/131) | 42% (144/346) | 46% (128/281) | 44% (67/151) | 58% (168/288) |
| quotes checked | 4 (3-6) | 3 (1-6) | 3.8 (2-5) | 9 (5-11) | 8.5 (0-31) |
| misquotes (`quotation` absent) | 0 | 0 | 0 | 0 | 1 (one run) |
| single-source paragraphs, % of units | 16.3 (7.7-31.2) | 12.9 (0-31.2) | 9.1 (0-17.6) | 17.6 (14.3-23.1) | 9.2 (0-18.2) |
| uncited sentences | 38.3 (37-39) | 35.2 (27-39) | 34.2 (21-43) | 41 (40-43) | 38.7 (32-48) |
| unquoted words in verbatim runs | 147 (112-174) | 346 (175-604) | 214 (103-377) | 133 (117-163) | 189 (105-339) |
| `agenda` unattended items | 4.3 (1-9) | 15.2 (10-23) | 5.3 (2-9) | 6 (0-15) | 4.5 (2-11) |
| cost, USD | 0.72 (0.66-0.83) | 1.15 (0.63-1.58) | 0.93 (0.73-1.50) | 1.15 (0.93-1.27) | 0.92 (0.58-1.56) |

What moved, read against the run-to-run ranges:

- **The passage unit scores higher on claim support.** Four of its six
  runs have a mean `support` above s500's best run (0.498), its median
  claim scores 0.555 against 0.111-0.205 for every document-unit arm,
  and `provenance` calls 58% of its citations supported against
  42-47%. It is also the only arm with a misquote (one, in one run).
  The score is **unvalidated** (below), so this is a lead, not a result.
- **s500, the shipped arm, has the most for a reviewer to look at.**
  Every s500 run leaves 10 or more `agenda` items unattended, against at
  most 9 in every s250 and s1000 run, and its unquoted verbatim words are
  the highest (346). Neither tracks the window: the arms on both sides
  of it are lower. Read as an outlier of this sample until something
  explains it.
- **s2000 and passage record more quotes** (9 and 8.5 a draft against
  3-4), but passage's mean is one run of 31; its other five record 0-14.

What did not move:

- **Single-source paragraphs.** Every arm's range overlaps every
  other's, and s2000, the widest window, has the highest mean. The
  discarded record's finding that wider windows cut single-source
  paragraphs is not supported.
- **Copying.** Unquoted verbatim words do not rise with the window
  (s2000 is the lowest). The worry that a model "tracks the sentences in
  front of it" ([RAG.md](../docs/RAG.md)) does not show at these sizes.
- **Rejections.** The discarded record had wider windows rejecting more
  papers; here s250 rejects the most.
- **Claim support across window sizes.** The four document-unit arms
  sit at 0.365-0.408 with overlapping ranges.
- Uncited sentences and draft length vary as much within an arm as
  between arms.

The `support` score is still **unvalidated**:
[B9](#2026-09-04-b9-the-claim-support-rating-instrument-built-and-unlabelled)'s
rater sheet has never been filled in, so its absolute level means
nothing yet and a difference between arms means less.

**Verdict.** On 24 runs, the window size a document-unit search hands a
drafting session does not measurably change the draft: no quality
measure separates s250, s1000 or s2000 from the shipped s500 in the
direction a wider window would predict, and much of the extra window
never reaches the model. The one lead is the passage unit's higher
claim-support score, which needs a validated score before it can move
a default. The defaults stay as they are. Next, in order:

1. **Rate the B9 sheet**, so `support` becomes a measured quantity.
2. **Then passage against s500 alone**, with enough runs to separate
   them on the validated score.
3. **Control the dose.** The arm's window reaches the model only where it
   is not piped or spilled to a file. A run told not to cut retrieval
   output, or a harness with no output spill, would measure the window
   rather than the model's own reading habits.

Reproduce: `prepare`, then `run-one` per arm and run, then `score` and
`report`; the commands are in the script's docstring.
