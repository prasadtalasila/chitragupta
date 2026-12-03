<!-- markdownlint-disable MD013 -->

# #1393 Writing standards: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Carry the structure and sentence rules of four scientific-writing
references into the standards, `draft style`, `review quotation`, the
dossier and the drafting skills, without adding a gate.

**Architecture:** Prose rules are original Vale rules in
`assets/vale/styles/chitragupta/` plus a few `style_*.py` checks in
`PYTHON_CHECKS`; their `repair` tier comes from `style_rules.with_repair`.
Prose quotations join `review quotation` as a second universe. The
author's argument fields live as empty bullets in `scope.md`, read by one
dossier helper.

**Tech Stack:** Python 3 (uv, pytest, 100% line+branch coverage), Vale
(`/usr/local/bin/vale`), Markdown docs.

**Spec:** [plans/1393-writing-standards-design.md](1393-writing-standards-design.md)
(its appendix is the issue's rule tables; the design's body overrides
the appendix).

## Global Constraints

- No new gate. Every new finding is advisory.
- No citekey is generated, guessed or rewritten, in code, docs or tests.
  Test fixtures use citekeys already present in `tests/fixtures/`.
- No text from the four references is committed; phrase lists are
  hand-written.
- `edit` rules: Vale `level: warning`; `review` rules: `level:
  suggestion`. Every `.yml` message names `WRITING-STANDARDS.md §N`.
- Vendored files under `assets/vale/styles/{ai-tells,proselint,Journals,PLOS,Microsoft}/`
  stay byte-identical.
- Overlap: the existing rule wins (`SHADOWED_BY[new] = (existing, ...)`),
  except `Microsoft.Wordiness` is shadowed by `chitragupta.WordyPhrases`.
- Tests carry no comments; code comments only for a critical constraint.
- No issue or PR numbers in skill files.
- Line and branch coverage 100%: `uv run --frozen pytest -n auto
  --cov=chitragupta --cov-branch --cov-fail-under=100`.
- In this worktree `config.toml` is a copy of `config.toml.example`
  (untracked); keep it.
- Version: one MINOR bump on the PR (next MINOR above `main`'s
  `pyproject.toml` version at PR time, 7.9.0 if `main` is still 7.8.x).

## Review Focus

1. A deletion repair at sentence start ("It is important to note that
   the twin…") must leave a capitalised sentence: the repair test for
   `Metadiscourse`, `EvaluativeOpener`, `DefectMarkers` covers the
   sentence-initial case (Task 2).
2. A rule inside a quotation, a code span, a citation key or a LaTeX
   command must not fire: one exemption-fixture line per new rule family
   in `tests/fixtures/style/exemptions.md` (Task 2, Task 3).
3. `AdverbHyphen` on "only-child", "family-run", "early-stage": no
   finding (Task 2).
4. A `scope.md` with a malformed argument bullet (e.g. `- key_terms: a,
   b` on one line) reads as the value given or empty, never raises
   (Task 5).
5. A prose quotation in a sentence with two citekeys where one has only
   `pdftotext` text: verdict follows the design's combination rule, and
   one error never yields two agenda items (Task 7).

---

### Task 1: Standards text and vendored messages (S1)

**Files:**

- Modify: `docs/WRITING-STANDARDS.md` (§4 108-171, §6 186-200, §9 table 243-330)
- Modify: `docs/writing-standards/figures.md` (§10), `docs/writing-standards/tables.md` (§13)
- Modify: `docs/INSPIRATION.md`
- Modify: `chitragupta/core/draft/style_vendored.py`
- Modify: `assets/vale/styles/chitragupta/Strawman.yml`
- Test: `tests/core/draft/test_style_vendored.py`

**Interfaces:**

- Produces: `style_vendored.MESSAGES: dict[str, str]`, applied wherever
  the section suffix is appended today, before the suffix.

- [ ] **Step 1: Failing tests** in `test_style_vendored.py`:
  `test_every_message_override_is_a_vendored_rule` (`set(MESSAGES) <=
  set(SECTIONS)`), `test_the_overrides_cover_the_three_frequency_habits`
  (`set(MESSAGES) == {"ai-tells.NegatedPair", "ai-tells.PseudoCleft",
  "ai-tells.ConclusionMarkers"}`), and
  `test_an_overridden_finding_carries_the_new_message_and_its_section`:
  a raw NegatedPair alert passed through the module's existing
  message-rewriting function comes out with `MESSAGES[...]` followed by
  the §4 suffix, and none of the three messages contains "never" or
  "Avoid".
- [ ] **Step 2:** run `uv run --frozen pytest tests/core/draft/test_style_vendored.py -q`; expect 3 failures.
- [ ] **Step 3:** add `MESSAGES` and apply it. NegatedPair/PseudoCleft
  messages say the construction is fine once and a fault when repeated
  in a passage; ConclusionMarkers says a closing restatement is
  expected and the fault is one that adds nothing.
- [ ] **Step 4:** edit `Strawman.yml`'s message: an objection no reader
  holds is cut; answering a real, strong objection is required.
- [ ] **Step 5:** rewrite the docs per the design's S1 bullet list. §9:
  add the four-part `edit` test above the table (condition 4: "a rule
  whose right form depends on a venue choice is not `edit`"); replace
  the "Short sentences" row with "Main clause early | §4 | no: length
  is a score | not checked"; replace the "Active voice" and "Each
  paragraph leads with its point" rows to match the new §4 wording.
  INSPIRATION.md: one entry per reference, bibliographic line plus what
  was taken; no quotation.
- [ ] **Step 6:** run the test file and `npx --no-install markdownlint-cli2 docs/WRITING-STANDARDS.md docs/writing-standards/*.md docs/INSPIRATION.md`; expect pass, 0 issues.
- [ ] **Step 7:** commit `Rewrite §4 and §6 around old-before-new, and stop the habit rules reading as bans`.

### Task 2: Automatic fixes (B1, 13 rules)

**Files:**

- Create: `assets/vale/styles/chitragupta/{EmptyAmplifiers,Metadiscourse,EvaluativeOpener,Redundancy,WordyPhrases,LightVerbs,RangeWords,EtcAfterExample,AdverbHyphen,DecadeApostrophe,ComprisedOf,InlineListColon}.yml`
- Modify: `assets/vale/styles/chitragupta/DefectMarkers.yml` (add "undoubtedly", "there is no question that")
- Modify: `docs/WRITING-STANDARDS.md` §2 marker sentence (the test reads it) and §9 rows
- Modify: `assets/vale/README.md` (one row per rule)
- Modify: `chitragupta/core/draft/style_vendored.py` (`SHADOWED_BY["Microsoft.Wordiness"]` gains `"chitragupta.WordyPhrases"`, plus any overlap the probe test reports, existing rule winning)
- Create: `tests/core/draft/test_style_house_fixes.py`
- Modify: `tests/fixtures/style/exemptions.md`

**Interfaces:**

- Produces (test helper, in `test_style_house_fixes.py`):
  `repair(text: str, alert: dict) -> str` applying the rule's documented
  repair: Vale `action: replace` → first suggestion; `action: remove` →
  delete the span plus one adjacent space, then upper-case the next
  letter if the deletion left it sentence-initial.

Rule shapes: `substitution` with `action: replace` for swaps
(`Redundancy`, `WordyPhrases`, `LightVerbs`, `ComprisedOf`, `RangeWords`
via `raw` capture groups, `DecadeApostrophe`, `AdverbHyphen`);
`existence` with `action: remove` for deletions (`EmptyAmplifiers`,
`Metadiscourse`, `EvaluativeOpener`, `EtcAfterExample`,
`InlineListColon`, the two new `DefectMarkers` tokens). `WordyPhrases`
maps "with the exception of" → "except for". `AdverbHyphen` excludes
family-, early-, only-, friendly-, supply-, holy-, July-, and relies on
`content/style_exceptions.toml` suppression that already exists.

- [ ] **Step 1: Failing tests**, parametrised over a table of
  `(rule, before, after)` cases, at least one per rule plus the
  sentence-initial deletion for `Metadiscourse`, `EvaluativeOpener`,
  `DefectMarkers`: `test_the_repair_gives_the_documented_text`
  (`repair(before, alert) == after`),
  `test_the_repaired_text_no_longer_matches` (real Vale on `after` has
  no alert for `rule`), `test_a_second_repair_changes_nothing` (no alert
  on `after`, so `after` is a fixed point). And
  `test_excluded_forms_do_not_match`: "note that x" (Metadiscourse),
  "Surprisingly," (EvaluativeOpener), "set up" (Redundancy), "an
  only-child process", "family-run", "early-stage" (AdverbHyphen),
  "45-50 ms" with no from/between (RangeWords), a colon before a
  newline (InlineListColon), "remainder" (WordyPhrases). Each
  test class is `skipif` no Vale, as in `test_style_check.py`.
- [ ] **Step 2:** run the new file; expect failures (rules absent).
- [ ] **Step 3:** write the 12 `.yml` files and the `DefectMarkers` tokens.
- [ ] **Step 4:** add the §2, §9 and README rows; add exemption lines.
- [ ] **Step 5:** run `tests/core/draft/` (includes
  `test_style_assets_match_the_standard.py` and the vendored overlap
  probe); fix any undecided overlap by `SHADOWED_BY` (existing wins).
- [ ] **Step 6:** commit `Add thirteen automatic prose fixes whose one repair cannot change a claim`.

### Task 3: Findings for a person (B2)

**Files:**

- Create: `assets/vale/styles/chitragupta/{Amplifiers,Qualifiers,AttributedMetadiscourse,GenericOpening,OpinionMarkers,EffectSize,DashOveruse,BlockListColon,VagueGap,LightVerbsGeneric,LongWord,Agentless,TrailingHedge,DoubleNegative,ObservedAtEnd,ChainedWhich,SentenceNumeral,PositionalRef,Exclamation}.yml`
- Create: `chitragupta/core/draft/style_argument.py` (the three that need more than a line pattern)
- Modify: `chitragupta/core/draft/style_rules.py` (`_ALWAYS_REVIEW`, `PYTHON_CHECKS`)
- Modify: `docs/WRITING-STANDARDS.md` §9, `assets/vale/README.md`
- Create: `tests/core/draft/test_style_house_review.py`, `tests/core/draft/test_style_argument.py`

**Interfaces:**

- Produces: `style_argument.findings(draft: Path) -> list[dict]` with
  rules `chitragupta.ResearchNarrative` ("First, we searched…" then a
  "Then we…" sentence; skipped when the dossier genre is `tutorial`),
  `chitragupta.CitationAsSubject` (a paragraph with two or more
  sentences that open with `\citet{` or `Name et al. (YYYY)`),
  `chitragupta.WeakEnding` (the B2 phrases, last `##`-level section
  only). All `repair="review"` via `style_elements.finding`.

- [ ] **Step 1: Failing tests:** for each Vale rule, one positive and
  one excluded case through real Vale (`test_<rule>_reports` /
  `test_<rule>_leaves`), e.g. Qualifiers reports "somewhat faster" and
  leaves "rather than"; Amplifiers leaves "highly parallel" only if
  the exclusion list names it (else record as a false-positive class in
  Task 4); DoubleNegative reports "not unlike" and the excluded case is
  a code span. `test_every_new_review_rule_is_always_review`: each new
  rule name is in `style_rules._ALWAYS_REVIEW` and `with_repair` gives
  `"review"`. For `style_argument`: one positive, one negative per rule,
  plus `test_research_narrative_is_silent_in_a_tutorial`.
- [ ] **Step 2:** run; expect failures.
- [ ] **Step 3:** write the rules and `style_argument.py`; register both.
- [ ] **Step 4:** decide `EffectSize`: run the probe; if every
  `EffectSize` hit is also a `Journals.Significant` hit, delete the
  rule and note it in the README; else shadow it by `Journals.Significant`.
- [ ] **Step 5:** README and §9 rows; run `tests/core/draft/`; pass.
- [ ] **Step 6:** commit `Report the phrases the four references condemn whose repair needs a person`.

### Task 4: Calibration

**Files:**

- Modify: `assets/vale/README.md` (a "Calibration, 2026-12" table)
- Modify: any B1 `.yml` that must move to `review` (then its tests move
  from Task 2's file to Task 3's, and the rule joins `_ALWAYS_REVIEW`)

- [ ] **Step 1:** in the scratchpad (never committed), run `vale
  --config=assets/vale/vale.ini --output=JSON --filter='.Name matches
  "chitragupta\\.(<new rules>)"'` over the Markdown under
  `/workspace/content/docling/` and `/workspace/content/drafts/`; count
  hits per rule; sample 30 hits per rule and classify the false
  positives.
- [ ] **Step 2:** add exclusions that remove a false-positive class
  where the rule's exclusion list allows; rerun.
- [ ] **Step 3:** a B1 rule with a remaining false-positive class moves
  to B2 (design rule). Update tests and §9.
- [ ] **Step 4:** record per rule: corpus hits, draft hits, false-positive
  classes (described, never quoted). Run `tests/core/draft/`; pass.
- [ ] **Step 5:** commit `Record each new prose rule's hits and false positives on corpus text`.

### Task 5: Argument fields and the key-term check

**Files:**

- Create: `chitragupta/core/draft/dossier/_argument.py`
- Modify: `chitragupta/core/draft/dossier/_create.py` (`_scope` template)
- Modify: `chitragupta/core/draft/dossier/__init__.py` (export)
- Create: `chitragupta/core/draft/style_key_terms.py`; register in `PYTHON_CHECKS`
- Test: `tests/core/draft/dossier/test_argument.py` (or the dossier test dir in use), `tests/core/draft/test_style_key_terms.py`

**Interfaces:**

- Produces:
  `Objection(text: str, section: str)` and
  `ArgumentFields(condition: str | None, consequence: str | None,
  question: str | None, key_terms: tuple[str, ...], objections:
  tuple[Objection, ...])`, frozen dataclasses;
  `argument_fields(draft: Path) -> ArgumentFields` (all empty when no
  dossier, no `scope.md`, or a bullet with no value; never raises on a
  malformed value: a one-line `key_terms: a, b` splits on commas; an
  objection without ` -> ` has `section=""`).
- Produces: `style_key_terms.findings(draft: Path) -> list[dict]`, rule
  `chitragupta.KeyTermsAbsent`, `repair="review"`, one per `##`-or-deeper
  body section (excluding References/Bibliography and a final
  Glossary) containing none of `key_terms` (case-insensitive,
  whole-word); `[]` when `key_terms` is empty.

`_scope` appends, after the existing bullets:
`- problem.condition:`, `- problem.consequence:`, `- question:`,
`- key_terms:`, `- objections:` (empty values).

- [ ] **Step 1: Failing tests:** `test_init_writes_the_five_empty_fields`;
  `test_empty_fields_read_as_empty`; `test_filled_fields_are_returned`
  (indented sub-bullets for `key_terms` and `objections`, objection
  `- latency hides drift -> Limits`); `test_a_comma_list_on_one_line_is_split`;
  `test_an_old_scope_without_the_bullets_reads_as_empty`;
  `test_no_dossier_reads_as_empty`; key terms:
  `test_a_section_using_no_key_term_is_reported`,
  `test_no_key_terms_means_no_findings`,
  `test_references_section_is_not_reported`; and
  `test_the_glossary_parser_ignores_the_new_bullets`.
- [ ] **Step 2:** run; expect failures.
- [ ] **Step 3:** implement; register the check; §9 row; DOSSIER.md
  scope.md description gains the five bullets ("yours; no skill writes
  them; empty means skipped").
- [ ] **Step 4:** run `tests/core/draft/`; pass.
- [ ] **Step 5:** commit `Give scope.md five empty argument fields the author fills, and report a section that uses none of the key terms`.

### Task 6: Table numbers and interpreting captions

**Files:**

- Modify: `chitragupta/core/draft/style_tables.py`, `chitragupta/core/draft/style_figures.py`
- Create: `chitragupta/core/draft/style_captions.py` (shared evaluative-word list and the caption check)
- Test: `tests/core/draft/test_style_tables.py`, `tests/core/draft/test_style_figures.py`

**Interfaces:**

- Produces: rules `chitragupta.TableNumberAbsent` (in `style_tables.RULES`)
  and `chitragupta.CaptionInterprets` (both modules), `repair="review"`.
- `style_captions.EVALUATIVE = ("shows that", "demonstrates",
  "outperforms", "better", "clearly", "significant")`;
  `style_captions.interprets(caption: str) -> str | None` returns the
  first evaluative phrase found, whole-word, case-insensitive.
- Number normalisation `_number_key(token: str) -> str`: strip `,` thousands
  separators and a trailing `%`, drop trailing zeros after a decimal
  point, add a leading `0` before a bare `.`; "0.50", ".5", "0.5" all
  give "0.5", and "50%" and "50" both give "50".

- [ ] **Step 1: Failing tests:** `test_a_number_absent_from_the_table_is_reported`;
  `test_a_number_present_in_another_form_passes` (".5" vs "0.50");
  `test_a_sentence_without_a_tableref_is_not_checked`;
  `test_years_and_section_numbers_in_the_sentence_are_ignored` (four-digit
  integers 1900-2099 and `§N` skipped);
  `test_an_interpreting_caption_is_reported` (table and figure);
  `test_a_descriptive_caption_passes`.
- [ ] **Step 2:** run; expect failures.
- [ ] **Step 3:** implement; §9 rows (§13 and §10).
- [ ] **Step 4:** run `tests/core/draft/`; pass.
- [ ] **Step 5:** commit `Report a table sentence whose number is not in its table, and a caption that interprets`.

### Task 7: Prose quotations in `review quotation`

**Files:**

- Create: `chitragupta/core/review/_quotation_prose.py`
- Modify: `chitragupta/core/review/quotation.py`, `_quotation_render.py`
- Modify: `chitragupta/core/review/_quotation_match.py` (`Checked.origin`)
- Modify: `chitragupta/core/review/agenda/_items_findings.py` (`misquoted_items` summary names the origin)
- Modify: `assets/schemas/review/quotation.schema.json` (and `agenda` if its item detail changes); regenerate any generated front-end types the repo's check requires
- Modify: `docs/REVIEW.md` (`review quotation` paragraph)
- Test: `tests/core/review/test_quotation_prose.py`, existing quotation and agenda tests

**Interfaces:**

- Produces: `Checked.origin: str = "dossier"`; prose checks set `"prose"`.
- Produces: `_quotation_prose.prose_quotes(text: str, latex: bool) ->
  list[tuple[str, tuple[str, ...]]]`: each (quotation, cited keys) for a
  double-quoted or ``` ``…'' ``` span of ≥ 4 words in a sentence (or a
  block quotation whose paragraph or introducing sentence) that cites
  ≥ 1 key, using `quote_spans.double_quoted` and
  `references.used_citekeys`.
- Produces: `_quotation_prose.combine(checks: list[Checked]) -> Checked`:
  `found` if any found; else `absent` if any absent; else
  `unverifiable`; the returned `Checked` keeps the deciding key.
- `QuotationReport` gains `prose_universe: str` with values
  `("no-prose-quotes", "checked", "digest")`; `QuotationQuote` and
  `QuotationFinding` gain `origin: str`. `build_report` checks prose
  quotations even when there is no dossier (universe `no-dossier` then
  applies to the dossier universe only); a prose quote equal after
  normalising whitespace and quote marks to a dossier `quote:` of one
  of its keys is dropped; genre `digest` sets `prose_universe="digest"`
  and checks none.

- [ ] **Step 1: Failing tests:** `test_a_prose_quotation_found_in_its_source`;
  `test_a_prose_quotation_that_drops_not_is_absent` (source has "is not
  stable", draft quotes "is stable"); `test_an_ellipsis_and_brackets_are_allowed`;
  `test_a_short_scare_quote_is_skipped` (3 words);
  `test_a_quote_in_a_sentence_without_a_citation_is_skipped`;
  `test_two_keys_found_in_either_is_found`;
  `test_unverifiable_and_absent_combine_to_absent`;
  `test_a_prose_quote_equal_to_a_dossier_quote_is_checked_once`;
  `test_a_digest_is_not_checked_for_prose_quotations`;
  `test_a_draft_without_a_dossier_still_checks_prose`;
  `test_agenda_names_a_prose_misquote_as_prose`. Use the ledger and
  citekeys of the existing quotation test fixtures.
- [ ] **Step 2:** run; expect failures.
- [ ] **Step 3:** implement; update the schema, `REVIEW.md` and the
  render (a "Prose quotations" heading after the dossier quotes).
- [ ] **Step 4:** run `tests/core/review tests/cli/review` and the schema
  tests; pass.
- [ ] **Step 5:** commit `Check the draft's own quotations against the sources they cite`.

### Task 8: Argument structure in genres, skills and dossier (S5)

**Files:**

- Modify: `docs/writing-standards/genres/{survey,thesis-chapter,deep-research,textbook-chapter,tutorial}.md` and each skill's `references/` copy (follow whatever sync test exists)
- Modify: `.claude/skills/{survey-writer,thesis-chapter-writer,deep-research}/SKILL.md`
- Modify: `.claude/skills/review-digest/SKILL.md` (one line: no `## Arc`, no survey framing)
- Modify: `.claude/skills-common/references/genre-steps.md` §2 (author-first order; the five fields)
- Modify: `docs/DOSSIER.md` (`## Arc` is the skill's; placed before `## Glossary`)
- Test: `tests/core/draft/dossier/` glossary/stamp test with an `## Arc` section

- [ ] **Step 1: Failing test:** `test_an_arc_section_before_the_glossary_leaves_the_glossary_and_stamp_intact`
  (`scope.md` with `## Arc` then `## Glossary`; glossary entries
  unchanged; `dossier stamp` still writes its digest).
- [ ] **Step 2:** run; fix only if it fails.
- [ ] **Step 3:** genre files per design S5; skills: step 0 reads the
  five fields after `dossier init` (skip each empty one), the outline
  step writes `## Arc` (four labelled paragraphs, before `##
  Glossary`), the reread checks Opening, Challenge and Resolution alone
  carry the key points. Respect each skill's size-cap row in
  `tests/test_skill_size.py`; if one grows past it, record the reason
  in the cap row.
- [ ] **Step 4:** run `tests/test_skill_*.py tests/core/draft/` and markdownlint on the changed `.md`; pass.
- [ ] **Step 5:** commit `Ask surveys, thesis chapters and reports for a framed problem, a specific gap and a sharper ending`.

### Task 9: Counts, version, PR, release

- [ ] **Step 1:** grep for counts and lists this branch moved (number of
  house rules, "eight aids" untouched, `PYTHON_CHECKS` mentions in
  `docs/ARCHITECTURE.md`, `docs/FEATURES.md`, `docs/CLI.md`); fix stale ones.
- [ ] **Step 2:** bump `pyproject.toml` to the next MINOR; `uv lock` if
  the lock records the version.
- [ ] **Step 3:** full suite with coverage (Global Constraints command);
  `scripts/check_local.sh`; OpenCodeReview delegate-review over the
  branch; act on findings.
- [ ] **Step 4:** push, open the PR (template headings; "Schema changes"
  line for `quotation.schema.json`), wait for green CI, merge with
  `scripts/merge_pr.py`.
- [ ] **Step 5:** tag `vX.Y.0` on `main` per DEVELOPER-AGENTS.md, and
  write the GitHub Release body from `.github/RELEASE_TEMPLATE.md`,
  including "take a fresh agenda baseline after upgrading".
