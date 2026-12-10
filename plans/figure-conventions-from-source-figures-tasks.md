# Figure Conventions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** catch the source figures a kept passage references at
retrieval time, record them per section in `evidence.md`, let a draft
opt in to a `figure-conventions.md` that `figure-drawer` reads, and let
`review-digest` place crops by reference.

**Architecture:** one pure matcher module (`core/draft/figure_refs.py`)
finds `Fig./Figs./Figure/Figures N` in text and resolves numbers against
`<citekey>.figures.json` caption numbers. `retrieve evidence` and
`retrieve search --unit passage` call it per window/hit and carry the
result in their payloads. The dossier's evidence parser learns a
section-tagged `figures (<section>):` field, `draft figures` gains a
`--draft/--section` mode that gathers by that field, and `dossier`
gains the opt-in. Skill text changes last.

**Tech Stack:** Python >=3.12, stdlib `re`, pytest at 100% line and
branch, `scripts/gen_schemas.py` for `assets/schemas/`.

**Spec:** `plans/figure-conventions-from-source-figures.md` (approved
2026-12-10, commit fe3333f1a). Read it before any task.

## Global Constraints

- A citekey is resolved only if it is in the ledger; tests use the
  existing `figured_paper` fixture (`a2024`, upserted into the test
  ledger), never a new invented key.
- House TikZ style unchanged; no crop path reaches any draft except a
  verbatim digest's, as today.
- No skill-bench (owner, 2026-12-10). Proof is the test suite plus one
  hand check on a real draft (Task 8).
- One branch, one PR; it carries the issue's single MINOR bump (Task 8).
- Comments/docstrings only for critical constraints; none in tests.
- No issue or PR numbers in skill files.
- After any payload type change: `python -m scripts.gen_schemas`, then
  `node scripts/gen-api.mjs` from `frontend/`; never edit generated
  files.
- Copy `config.toml.example` to `config.toml` in a `.claude/worktrees`
  checkout before running the suite.

## Review Focus

1. **"figure" inside a word.** `configure 3`, `transfigure 2` must not
   match; the keyword needs a word boundary (Task 1).
2. **Chapter numbering.** `Fig. 14.3` resolves to a `Fig. 14.3.`
   caption, never to `Figure 14`; a sentence-final `Fig. 3.` is `3`
   (Task 1).
3. **Section headings with punctuation.** `- figures (Federation (DTF):
   scope): Figure 1 of [@a2024], p.7` keeps the whole heading (Task 3).
4. **A `figures` line after a multi-line `claim:`** must not be read as
   part of the claim, or claim/quote overlap scores change (Task 3).
5. **Uncaptioned or unnumbered records** (`"the figure on p.9 of
   [@a2024]"`, `caption: None`) are never matched by number and are
   reported, not guessed (Task 1).

---

### Task 1: The reference matcher

**Files:**

- Create: `chitragupta/core/draft/figure_refs.py`
- Test: `tests/core/draft/test_figure_refs.py`

**Interfaces:**

- Produces:
  - `class FigureRef(TypedDict): number: str; panel: str | None; raw: str`
  - `references(text: str) -> list[FigureRef]`: in text order,
    duplicates (same `number`) dropped.
  - `caption_number(caption: str | None) -> str | None`
  - `class FigureRefs(TypedDict): status: Literal["indexed",
    "not_indexed"]; cites: list[str]; unresolved: list[str]`
  - `resolve(citekey: str, text: str) -> FigureRefs`: reads
    `draft_figures.figures(citekey)`; `not_indexed` when it returns a
    reason; `cites` are record `cite` strings in reference order;
    `unresolved` are `raw` strings with no caption match.

- [ ] **Step 1: Write the failing tests** (parametrised over
  `references(text)` → list of `number`):

  | text | numbers |
  | --- | --- |
  | `"as shown in Fig. 2, the"` | `["2"]` |
  | `"(Fig 5)"` | `["5"]` |
  | `"Figure 3 and FIGURE 7"` | `["3", "7"]` |
  | `"Figs. 5 and 6"` | `["5", "6"]` |
  | `"Figures 2, 3 and 5"` | `["2", "3", "5"]` |
  | `"Figures 2–4"` / `"Figs. 2-4"` | `["2", "3", "4"]` |
  | `"Fig. 4b"` / `"Fig. 4(b)"` | `["4"]`, panel `"b"` |
  | `"Fig. 14.3 shows"` | `["14.3"]` |
  | `"see Fig. 3."` | `["3"]` |
  | `"we configure 3 nodes"` | `[]` |
  | `"Table 3"` | `[]` |

  `caption_number`: `"Fig. 14. An illustrative"` → `"14"`,
  `"Figure 1: Reference"` → `"1"`, `"FIGURE 7 Architectural"` → `"7"`,
  `"Fig. 14.3. Example"` → `"14.3"`, `None` → `None`,
  `"Sensor placement"` → `None`.

  `resolve` (with `figured_paper` and the `RECORDS` index of
  `tests/core/draft/test_draft_figures.py`):
  `"as in Figure 3 and Fig. 8"` → `{"status": "indexed", "cites":
  ["Figure 3 of [@a2024], p.7"], "unresolved": ["Fig. 8"]}`; no index
  file → `status == "not_indexed"`, empty lists.

- [ ] **Step 2: Run** `pytest tests/core/draft/test_figure_refs.py -v`.
  Expected: FAIL, module missing.
- [ ] **Step 3: Implement** in `figure_refs.py`. Keyword pattern
  `\b(?:figs?\.?|figures?)\s*` case-insensitive, then a number list:
  `\d+(?:\.\d+)?` with optional panel `[a-z]` or `\([a-z]\)`, joined by
  `,`, `and`, `&`, or a `-`/`–` range (expand integer ranges only, cap
  at 20 numbers). A trailing `.` followed by a non-digit is punctuation.
  `caption_number` applies the same keyword+number at the caption's
  start only. On two records with the same number, prefer the lower page.
- [ ] **Step 4: Run** the same command. Expected: PASS, 100% branch.
- [ ] **Step 5: Commit** `Add a matcher for figure references in source text`.

### Task 2: Both retrieval commands carry the references

**Files:**

- Modify: `chitragupta/core/draft/retrieve.py` (`SearchHit`,
  `RetrieveEvidencePayload`, `_passage_hits`, `build_retrieve_evidence`)
- Modify: `chitragupta/core/draft/retrieval_passages.py` (expose the
  next passage's text for a hit)
- Modify: `chitragupta/cli/draft/retrieve.py` (`_search_lines`,
  `_evidence_lines`)
- Modify: `assets/schemas/draft/retrieve/*` via `gen_schemas`
- Test: `tests/core/draft/test_retrieve.py`,
  `tests/cli/draft/test_retrieve.py`

**Interfaces:**

- Consumes: `figure_refs.resolve`, `FigureRefs`.
- Produces:
  - `SearchHit.figures: FigureRefs | None` (`None` for `--unit
    document`), plus `SearchHit.figures_next: list[str]`: cites found
    only in the following paragraph.
  - `RetrieveEvidencePayload.passage_figures: list[FigureRefs]`,
    parallel to `passages` (`passages` itself unchanged, so webapp
    readers keep working).
  - Text line, two-space indent under each window/hit, exactly one of:
    `figures: <cite>; <cite>` (with `(next paragraph)` after a
    `figures_next` cite), `figures: none referenced`,
    `figures: not indexed (run enrich --stages docling)`. Unresolved
    refs append `; unresolved: Fig. 8`.

- [ ] **Step 1: Write failing tests**:
  `test_evidence_payload_has_figures_per_window` (one window mentioning
  `Figure 3` → `passage_figures[0]["cites"] == ["Figure 3 of [@a2024],
  p.7"]`, `len(passage_figures) == len(passages)`);
  `test_passage_hit_figures_and_next_paragraph`;
  `test_document_unit_hit_has_no_figures` (`hit["figures"] is None`);
  CLI: `test_evidence_text_prints_figures_line`,
  `test_not_indexed_line`, `test_none_referenced_line`.
- [ ] **Step 2: Run** both test files. Expected: FAIL.
- [ ] **Step 3: Implement.** Resolve once per window/hit; cache
  `draft_figures.figures(citekey)` per call (one index read per
  citekey). The `--log` entry is unchanged.
- [ ] **Step 4: Run** `python -m scripts.gen_schemas`, then from
  `frontend/` `node scripts/gen-api.mjs && npx vue-tsc --noEmit`, then
  the tests. Expected: PASS, schemas diff limited to the two payloads.
- [ ] **Step 5: Commit** `Report the figures each retrieved window or passage references`.

### Task 3: The section-tagged evidence field

**Files:**

- Modify: `chitragupta/core/draft/dossier/_evidence_check.py`
  (`_OTHER_FIELD`, new reader)
- Test: `tests/core/draft/test_dossier.py` (evidence section)

**Interfaces:**

- Produces: `figure_fields(block: str) -> list[tuple[str, str]]` —
  `(section, cite)` per cite, file order, from lines
  `- figures (<section>): <cite>; <cite>`. Section = text between
  `- figures (` and the last `):` (plus a space) before the first `[@` on that line.

- [ ] **Step 1: Write failing tests**:
  `test_figures_line_ends_a_multiline_claim` (`fields(block)["claim"]`
  excludes the figures line); `test_figure_fields_two_sections`;
  `test_figure_fields_heading_with_parentheses_and_colon` (Review
  Focus 3); `test_figures_not_counted_as_repeated`;
  `test_rename_rewrites_cite_in_figures_field` (through
  `apply_renames`, the `[@a2024]` in the field becomes the new key).
- [ ] **Step 2: Run.** Expected: FAIL on the first, third and fifth.
- [ ] **Step 3: Implement.** Let `_OTHER_FIELD` accept an optional
  parenthesised `(...)` before the colon; add `figure_fields`. Do not add
  `figures` to `_FIELD`. If the rename test fails, extend
  `_renames._texts` handling so the field is covered.
- [ ] **Step 4: Run** `pytest tests/core/draft -k "evidence or
  dossier or rename" -v`. Expected: PASS; `review quotation` and gate
  tests unchanged.
- [ ] **Step 5: Commit** `Read a section-tagged figures field in kept evidence`.

### Task 4: `draft figures --draft --section`

**Files:**

- Modify: `chitragupta/core/draft/draft_figures.py`,
  `chitragupta/cli/draft/figures.py`
- Modify: `assets/schemas/draft/figures.*` via `gen_schemas`
- Test: `tests/core/draft/test_draft_figures.py`,
  `tests/cli/draft/test_draft_figures.py`

**Interfaces:**

- Consumes: `figure_fields`, `evidence_blocks`, `dossier_dir`.
- Produces:
  - `class SectionFigure(FigureRecord): citekey: str`
  - `class SectionFiguresPayload(Envelope, results.Noted): draft: str;
    section: str; figures: list[SectionFigure]; unmatched: list[str]`
  - `build_section_figures(draft: str, section: str) -> SectionFiguresPayload`:
    every `figures (<section>)` cite across `evidence.md`, matched to
    its record by exact `cite`; a cite with no record goes in
    `unmatched`. Section match is exact after whitespace collapse.
  - CLI: `citekey` becomes optional; `--draft` and `--section` together
    are the other mode; giving both modes or one flag alone is a usage
    error (exit 2).
  - Departs from spec §5.5: no `sections.md` read. The field's section
    tag already names the section, and `sections.md` would re-admit the
    cross-section leak §5.3 closed.

- [ ] **Step 1: Write failing tests**: two blocks, two sections, one
  cite per section → only the asked section's crop returned;
  unknown section → empty `figures`, exit 0; cite whose record vanished
  → `unmatched`; usage errors.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement**; text output reuses `_chunks` per figure,
  headed `<section>: N figure(s) from kept evidence.`
- [ ] **Step 4: Run** `gen_schemas`, the generator, the tests. Expected: PASS.
- [ ] **Step 5: Commit** `Gather a section's referenced figures from its kept evidence`.

### Task 5: The opt-in

**Files:**

- Create: `chitragupta/core/draft/dossier/_figure_conventions.py`
- Modify: `chitragupta/core/draft/dossier/__init__.py`
  (`FIGURE_CONVENTIONS_MD = "figure-conventions.md"`),
  `chitragupta/cli/draft/dossier.py` (`--figure-conventions` on
  `init`, `figure-conventions` subcommand)
- Modify: `assets/schemas/draft/dossier/*` via `gen_schemas`
- Test: `tests/core/draft/test_dossier_figure_conventions.py`,
  `tests/cli/draft/test_dossier.py`

**Interfaces:**

- Produces:
  - `switch_on(draft: Path) -> list[Path]`: writes the skeleton (title,
    one comment naming `references/conventions.md`) unless present, and
    sets `scope.md`'s `- figure-conventions: on` line (replace or
    append, as `_style_scope.record_style` does). Idempotent.
  - `is_on(dossier: Path) -> bool`: the file exists.
  - Refuses (`DossierError`) unless the recorded genre is `survey`,
    `thesis-chapter` or `textbook-chapter`.
  - CLI: `dossier init <draft> --genre G --figure-conventions`,
    `dossier figure-conventions <draft> [--json]`.

- [ ] **Step 1: Write failing tests**: on for each allowed genre;
  refusal for `digest`, `tutorial`, `deep-research`; second call
  changes nothing; scope line replaced not duplicated; `init` with the
  flag writes both files.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `gen_schemas`, the generator, the tests. Expected: PASS.
- [ ] **Step 5: Commit** `Let a draft opt in to figure conventions`.

### Task 6: `figure-drawer` reads the conventions

**Files:**

- Create: `.claude/skills/figure-drawer/references/conventions.md`
- Modify: `.claude/skills/figure-drawer/SKILL.md` (steps 1, 2, 8)
- Modify: `docs/FIGURE-DRAWER.md`

- [ ] **Step 1: Write `references/conventions.md`**, sections:
  §1 when it applies (`figure-conventions.md` exists); §2 gather
  (`python -m chitragupta.draft figures --draft <draft> --section
  "<heading>"`, cap five crops); §3 who may look (only a model that can
  read images; otherwise write nothing and say the step needs one;
  never send a PNG); §4 the block, with the field list of the spec §5.6
  verbatim, glossary term over a paper's acronym, no coordinates;
  §5 using a block (step 2: components, names, flow, grouping; step 8:
  check the render against it and against `do-not-carry-over`).
- [ ] **Step 2: Edit `SKILL.md`**: step 1 ends "With a
  `figure-conventions.md`, read the section's block first:
  `references/conventions.md` §5." Step 2 adds the block as input. Step 8
  adds "and against the section's conventions block, if any".
- [ ] **Step 3: Run** `markdownlint-cli2` on the changed files and
  `pytest tests -k skill` (size caps, pointer checks). Expected: PASS.
- [ ] **Step 4: Commit** `Have figure-drawer draw to a section's figure conventions`.

### Task 7: The writers, the revisers and the digest

**Files:**

- Modify: `.claude/skills/survey-writer/SKILL.md`,
  `.claude/skills/thesis-chapter-writer/SKILL.md`,
  `.claude/skills/textbook-chapter-writer/SKILL.md`,
  `.claude/skills/draft-reviser/SKILL.md`,
  `.claude/skills/corpus-reviser/SKILL.md`,
  `.claude/skills/review-digest/SKILL.md`
- Modify: `docs/VERBATIM-DIGEST.md` (Figures), `AGENTS.md` (figures
  paragraph names the field), the evidence-format doc that lists
  `claim`/`quote`/`relevance` (find with `grep -rn "relevance:" docs`)

- [ ] **Step 1: Writers and revisers.** In the step that writes an
  evidence block, one sentence naming the field: "When the retrieve
  output's `figures:` line names a cite, add `- figures (<section>):
  <cite>` to the block, verbatim." In the figure step (writers only):
  "If the dossier has `figure-conventions.md`, write this section's
  block first: `.claude/skills/figure-drawer/references/conventions.md`
  §2-§4."
- [ ] **Step 2: review-digest step 4.** Replace "list its figures …
  keep a crop where …" with: place each crop the kept runs' `figures:`
  lines name, directly after its run; a `not indexed` or unresolved ref
  is repaired per `docs/VERBATIM-DIGEST.md`'s `dangling-reference` row;
  the judgement rule may still add one. No conventions file.
- [ ] **Step 3: Docs** as listed above.
- [ ] **Step 4: Run** `markdownlint-cli2` (repo globs) and `pytest
  tests -k "skill or docs"`. Expected: PASS.
- [ ] **Step 5: Commit** `Record and use referenced figures in the
  writers, revisers and digest`.

### Task 8: Hand check, version, ship

- [ ] **Step 1: Hand check** on a copy of the real state-estimator
  draft (`/workspace/content/...`, copied into a scratch project, never
  edited in place): `retrieve evidence "hidden Markov transition
  update" --citekey thelen_comprehensive_2022` prints `figures: Figure
  14 of [@thelen_comprehensive_2022], p.24`; add the field; `dossier
  figure-conventions`; `draft figures --draft … --section "Estimation
  as Predict and Correct"` lists that crop. Record output in the PR.
- [ ] **Step 2: Bump MINOR** in `pyproject.toml` (and wherever
  `scripts/release.py` reads the version), `uv lock`.
- [ ] **Step 3: Run** all local checks per DEVELOPER-AGENTS.md "Before
  claiming a task complete". Expected: all green.
- [ ] **Step 4: Commit** `Bump the version to <x.y.0>`; open the PR
  with the template and the `## Commit message` fence. No release
  without the owner's say-so.

### Task 9: Demo on three real drafts (owner, 2026-12-10)

- [ ] **Step 1: Back up** each draft and dossier touched
  (`content/backup/<date>-figure-conventions/`) before any edit.
- [ ] **Step 2: Pick one section per draft** where the sample found
  figures helpful: survey `digital-twin-architectures.md` §6.3,
  thesis `dt-ecosystem.tex` "Aggregation as a topology", textbook
  `state-estimator.md` §4. Re-retrieve, record `figures:` fields,
  switch conventions on, write the blocks, draw with `figure-drawer`.
- [ ] **Step 3: Gate and render** each draft; screenshot the PDF page
  holding each new figure at deviceScaleFactor 2; show the before and
  after page.
