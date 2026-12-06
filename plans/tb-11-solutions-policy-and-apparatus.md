# TB-11: one solutions policy per book, and chapter apparatus across units

Status: **designed, unbuilt.** Written 2026-12-05, for
[issue 1139](https://github.com/prasadtalasila/chitragupta/issues/1139),
part of [epic 1128](https://github.com/prasadtalasila/chitragupta/issues/1128).

**Written for** whoever builds TB-11. **It assumes**
[docs/WRITE-A-BOOK.md](../docs/WRITE-A-BOOK.md) for the registries and
the book track's two sign-offs, `.claude/skills/book-assembler/SKILL.md`
for the assembly steps, [tb-10-book-glossary.md](tb-10-book-glossary.md)
for the generated-page pattern this copies, and [SOUL.md](../SOUL.md)
for why `registry check` reports and never blocks.

**Not covered here:** the self-check blocks the issue lists. TB-4
([#1132](https://github.com/prasadtalasila/chitragupta/issues/1132)) is
open and has not fixed the block's shape. When it does, its PR adds one
entry to `REQUIRED` (Task 2) and one fixture. A `.tex` textbook unit is
also out of scope: `textbook-chapter-writer` writes Markdown only, so a
`.tex` unit is skipped by the apparatus check.

## What the issue assumed, and what is on disk

1. **`### Solutions and hints` is named nowhere in the repository.** It
   comes from the digital-twins chapters in `chitragupta-drafts`. The
   skill's step 6 only says "say whether you give solutions or hints".
   Task 5 names the subsection in the skill, so the checks have
   something written down to match.
2. **Apparatus headings vary.** The docs use `## Learning objectives`,
   `**Learning Objectives**` under Before You Start, and
   `## Summary and where to go next`. Matching is therefore by heading
   prefix and ignores case (Decision 6).
3. **The gate does not follow `\input`.** If text is moved into
   `solutions.tex`, `draft gate book.tex` never reads it. That is why
   Decision 8 exists.
4. **A unit's genre is already recorded.**
   `dossier.recorded_genre(dossier_dir)` reads `scope.md`'s `- genre:`.
   The value for this genre is `textbook-chapter`.

## Decisions

Taken with the user on 2026-12-05 (1–5a), or by this plan (6–9).

| # | Question | Decision |
| --- | --- | --- |
| 1 | Self-check blocks (TB-4) | **Not in TB-11.** TB-4's PR adds them to `REQUIRED` |
| 2 | Under `back-matter`, report units that keep `### Solutions and hints`? | **No.** Units always write solutions at the chapter end. The policy changes only the assembly |
| 3 | Where the solutions page goes | Reserved outline id `{#solutions}`, a `###` chapter of `{#back}`, placed **directly before `{#index}`** (last in `{#back}` when there is no index) |
| 4 | Spec line | `- solutions: chapter-end \| back-matter \| none` under the `#` title, next to `- author:`. **No line means `back-matter`** (the default). Under `none` the subsection is optional and **hidden** when present. Under `chapter-end`/`back-matter` it is required where there are exercises |
| 5 | Bad spec states | `spec.parse` problems: an unknown value; `back-matter` (stated or by default) with no `{#solutions}` page, **so an outline from before this is refused until the page is added and re-signed** (user, 2026-12-05); `{#solutions}` under another value; `{#solutions}` out of place (Decision 3) |
| 5a | Skeleton | `spec init` writes `- solutions: back-matter` and `### Solutions to selected exercises {#solutions}` directly before `### Index {#index}` (user, 2026-12-05) |
| 6 | What counts as each piece of apparatus | Any heading (`#`–`####`), case-insensitive, outside fences, whose text starts with: `learning objectives` or `objectives` → objectives; `summary` → summary; `exercises` → exercises; `solutions` or `hints` → solutions. A bold-led `**Learning Objectives**` line counts as a heading for objectives |
| 7 | Solutions span | A heading starting `solutions`/`hints` **inside `## Exercises` of a `textbook-chapter` unit**, to the next heading of the same or a higher level. Anywhere else, or in another genre, it is prose and always prints, because the no-line default hides solutions |
| 8 | A citekey inside a solutions span under `back-matter` | `registry build --solutions` **refuses** (kind `solutions`), as the glossary does under TB-10 Decision 9, so the gate never needs to read `solutions.tex` |
| 9 | How the move happens | `registry build --solutions <path>` writes the page, and `render --fragment --omit-solutions` drops the span from each textbook fragment unless the policy is `chapter-end`. Both use one Python matcher (`apparatus.py`). A Lua filter would be a second copy of the matcher, so there is none: render strips the span in a Python pre-pass |

## Findings (`registry check`, exit 0)

Only accepted units whose genre is `textbook-chapter` and whose
`spec.matter()` is neither front nor back. Kind `apparatus`:

| Condition | Message |
| --- | --- |
| A `REQUIRED` piece is missing | `<unit> has no <piece> heading; every textbook chapter in this book has one` |
| policy `chapter-end` or `back-matter`, exercises present, no span | `<unit> has Exercises but no Solutions and hints; the book's policy is <policy>` |

---

## Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give a book one solutions policy that `registry check`
enforces per textbook unit, report missing chapter apparatus, and
collect solutions into a back-matter page.

**Architecture:** A new stdlib-only `core/draft/apparatus.py` finds
headings and the solutions span in a unit's Markdown. `spec` parses the
policy and the reserved `{#solutions}` page. `registry` turns both into
findings and writes `solutions.tex`. `render` strips the span from a
fragment. The skill and docs name the subsection.

**Tech Stack:** Python 3 stdlib, pandoc through the existing
`markdown_to_latex`, pytest.

**Spec:** issue #1139 plus the Decisions table above.

## Global Constraints

- No citekey is written, generated or rewritten. Fixtures use the
  test suite's existing fixture `.bib` and ledger keys only (CLAUDE.md).
- `registry check` exits 0 whatever it finds. Only `build --solutions`
  refuses (Decision 8).
- One branch and one PR for the issue, with one MINOR bump on it
  (memory: one PR per issue).
- Skill edits: no issue or PR numbers in skill files, and bench the
  edit with `skill-bench` before merging.
- Comments and docstrings only for critical constraints, none in tests.
- In a `.claude/worktrees` checkout, copy `config.toml.example` to
  `config.toml` before running tests.

## Review Focus

1. A `## Exercises` or `## Summary` inside a fenced code block (an
   example in a worked example) must not count as apparatus. Test in
   Task 1.
2. A unit with a solutions span at the very end of the file, with no
   heading after it. The span runs to end of file. Test in Task 1.
3. `back-matter` where no unit has a span. No page is written
   (`written: False`), and the assembler leaves the page out without
   comment. Test in Task 3.
4. A book with no `- solutions:` line is `back-matter`: refused without
   `{#solutions}`, and reported like a stated `back-matter` with it. Test
   in Task 2.
5. Front- or back-matter units such as the preface are never reported,
   even when their dossier says `textbook-chapter`. Test in Task 2.

---

### Task 1: `apparatus.py`, the matcher

**Files:**

- Create: `chitragupta/core/draft/apparatus.py`
- Test: `tests/core/draft/test_apparatus.py`

**Interfaces:**

- Produces:
  - `OBJECTIVES, SUMMARY, EXERCISES, SOLUTIONS: str`, with the values
    `"objectives"`, `"summary"`, `"exercises"`, `"solutions"`
  - `pieces(text: str) -> set[str]`: which of the four the text has
    (Decision 6)
  - `solutions_span(text: str) -> tuple[int, int] | None`: the
    0-based line range `[start, end)` (Decision 7)
  - `without_solutions(text: str) -> str`
  - `solutions_body(text: str) -> str | None`: the span minus its
    heading line

Find fences with `dossier._sections._prose_lines`, as `spec` does.

- [ ] **Step 1: Write the failing tests**

```python
def test_pieces_reads_the_docs_variants():
    text = "**Learning Objectives**\n\n## Exercises\n\n### Solutions and hints\n\n## Summary and where to go next\n"
    assert pieces(text) == {OBJECTIVES, EXERCISES, SOLUTIONS, SUMMARY}

def test_fenced_heading_is_not_apparatus():
    assert pieces("```\n## Exercises\n```\n") == set()

def test_span_stops_at_same_level_heading():
    text = "## Exercises\n\nE1\n\n### Hints\n\nh\n\n### Further\n\n## Summary\n"
    assert solutions_span(text) == (4, 7)

def test_span_at_end_of_file_runs_to_end():
    text = "## Exercises\n\n### Solutions and hints\n\ns1\n"
    assert solutions_span(text) == (2, 4)
    assert without_solutions(text) == "## Exercises\n\n"
    assert solutions_body(text).strip() == "s1"
```

- [ ] **Step 2:** Run `python -m pytest tests/core/draft/test_apparatus.py -q`.
      Expected: FAIL (ImportError).
- [ ] **Step 3:** Implement the five names above.
- [ ] **Step 4:** Run the same command. Expected: 4 passed.
- [ ] **Step 5: Commit** `Find a textbook unit's apparatus and its solutions
      span`

### Task 2: spec policy, the reserved page, and the `registry check` findings

**Files:**

- Modify: `chitragupta/core/draft/spec/_matter.py`: `SOLUTIONS_PAGE =
  "solutions"`, `POLICIES = ("chapter-end", "back-matter", "none")`,
  `solutions(title_lines) -> str | None` (the same shape as `author()`), and
  placement rules in `_misplaced_id`/`problems`
- Modify: `chitragupta/core/draft/spec/__init__.py`: `parse()` returns
  `"solutions"` and adds the Decision 5 problems
- Modify: `chitragupta/core/draft/spec/_template.py`: the Decision 5a line
  and page, and a comment line naming the three values
- Create: `chitragupta/core/draft/registry/_apparatus.py`: `REQUIRED =
  (OBJECTIVES, SUMMARY, EXERCISES)`, `read_unit(unit_id, draft, entry, built)`,
  `findings(built, policy) -> list[tuple[str, str]]`
- Modify: `chitragupta/core/draft/registry/__init__.py`: `build()` adds
  `built["apparatus"]` (rows `{"unit", "pieces", "has_solutions",
  "solutions_citekeys"}`) and `built["solutions_policy"]`; `findings()` appends
  `_apparatus.findings`
- Test: `tests/core/draft/test_spec_matter.py`,
  `tests/core/draft/test_registry_apparatus.py`

**Interfaces:**

- Consumes: Task 1's `pieces`, `solutions_body`; `dossier.recorded_genre`,
  `dossier.dossier_dir`
- Produces: `parse(text)["solutions"]: str | None`; `spec.SOLUTIONS_PAGE`;
  `built["apparatus"]`, `built["solutions_policy"]`

Read `solutions_policy` from `spec.parse` of the book's spec text. A
unit with no dossier (`DossierError`) or a `.tex` draft gets no row.
`solutions_citekeys` comes from `extract_citekeys_from_line` over the
span, and Task 3 uses it.

- [ ] **Step 1: Write the failing spec tests**: `- solutions: sometimes` → a
      problem naming the three values; `back-matter` with no `{#solutions}` → a
      problem; `{#solutions}` with no policy → a problem; `{#solutions}` after
      `{#index}` or outside `{#back}` → a problem; `back-matter` with
      `{#solutions}` directly before `{#index}` → `problems == []` and
      `parsed["solutions"] == "back-matter"`.
- [ ] **Step 2: Write the failing registry tests** on a two-unit fixture book
      (accepted ch-2 and ch-3, both with `- genre: textbook-chapter`):
  - ch-3 without `## Summary` → `("apparatus", "ch-3 has no summary heading;
    ...")`
  - policy `none`, ch-2 with a span → no solutions finding
  - policy `back-matter`, ch-2 with a span and ch-3 without → one finding, for
    ch-3 (Decision 2)
  - no policy line, ch-2 with a span → no solutions findings, apparatus
    findings still present
  - a `## Solutions to X` heading outside `## Exercises` → no span (Task 1
    test too)
  - a preface unit (`{#front}`) with genre `textbook-chapter` → no finding
- [ ] **Step 3:** Run `python -m pytest tests/core/draft/test_spec_matter.py
      tests/core/draft/test_registry_apparatus.py -q`. Expected: FAIL.
- [ ] **Step 4:** Implement.
- [ ] **Step 5:** Run Step 3's command, then `python -m pytest tests/core/draft
      -q`. Expected: all pass. `test_registry.py` may pin the keys of
      `build()`'s dict; update that pin.
- [ ] **Step 6: Commit** `Read a book's solutions policy and report textbook
      chapters that break it or lack apparatus`

### Task 3: `registry build --solutions <path>`

**Files:**

- Modify: `chitragupta/core/draft/registry/_pages.py`: `solutions_page(built,
  convert) -> str | None`
- Modify: `chitragupta/core/draft/registry/_commands.py`: `Option("solutions",
  "--solutions", kind="path")`; a `PageEntry` with `what="solutions"`; refuse
  with `RegistryProblems` (kind `solutions`) before writing when any row under
  `back-matter` has `solutions_citekeys`, or when the policy is not
  `back-matter`
- Modify: `chitragupta/cli/draft/registry.py`, only if it lists the options
  explicitly
- Test: `tests/core/draft/test_registry_pages_book.py`, which holds the issue's
  two-unit book test

**Interfaces:**

- Consumes: `built["apparatus"]`, `built["solutions_policy"]`,
  `markdown_to_latex`, `_math.load_mapping`
- Produces: `solutions.tex`. One `\section*{\Cref{<unit-id>}: <unit title>}` per
  unit with a span, in outline order, followed by the body converted with that
  unit's `math.md` mapping. Returns `None` when there are no spans (Review Focus
  3)

- [ ] **Step 1: Write the failing tests**:
  - On the two-unit book under `back-matter`, the page holds two `\section*` in
    order ch-2 then ch-3, each with its own text.
  - A span holding a fixture citekey → `RegistryProblems`, and no file written.
  - No spans → `pages == [{"target": ..., "what": "solutions", "written":
    False}]`.
- [ ] **Step 2:** Run `python -m pytest
      tests/core/draft/test_registry_pages_book.py -q -k solutions`. Expected:
      FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run Step 2's command. Expected: pass.
- [ ] **Step 5: Commit** `Collect each textbook chapter's solutions into the
      book's back matter`

### Task 4: `render --fragment --omit-solutions`

**Files:**

- Modify: `chitragupta/core/draft/render.py` (`Option("omit_solutions",
  "--omit-solutions", kind="flag")`, passed down) and
  `chitragupta/core/draft/render_output/__init__.py`/`_pandoc.py`: when set,
  pandoc reads `without_solutions(text)` from stdin or a temp file **next to the
  source**, so `math.md` and dossier lookups by path still work. Valid only with
  `--fragment`; otherwise refuse with the existing usage error
- Test: `tests/core/draft/test_render_output.py`

**Interfaces:**

- Consumes: Task 1's `without_solutions`

- [ ] **Step 1: Write the failing test**: a fragment of a unit with `###
      Solutions and hints` rendered with `omit_solutions=True` contains the
      exercise text and none of the solution text. Without the flag, it contains
      both.
- [ ] **Step 2:** Run `python -m pytest tests/core/draft/test_render_output.py
      -q -k solutions`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run Step 2's command. Expected: pass.
- [ ] **Step 5: Commit** `Leave a chapter's solutions out of its fragment when
      the book prints them at the back`

### Task 5: skills, docs, version

**Files:**

- Modify: `.claude/skills/textbook-chapter-writer/SKILL.md` step 6: solutions or
  hints go in a `### Solutions and hints` subsection under `## Exercises`
  (optional when the book's spec says `none` or has no line)
- Modify: `.claude/skills/book-assembler/SKILL.md`: step 3 adds `--solutions
  content/rendered/<book>/solutions.tex` (only with `{#solutions}`); step 4 adds
  `--omit-solutions` for every textbook chapter unless the spec says
  `chapter-end`
- Modify: `.claude/skills/book-assembler/references/latex-conventions.md` §3: a
  row `### … {#solutions}` → `\input{solutions}`, when step 3 wrote it
- Docs: `docs/book/SOLUTIONS.md` (new) and its links in `docs/book/OUTLINE.md`,
  `BACK-MATTER.md`, `REGISTRIES.md`, `ASSEMBLE.md` and `mkdocs.yml` are
  already written (2026-12-05); check them against what was built. Add
  `### Solutions and hints` to `docs/WRITE-A-TEXTBOOK-CHAPTER.md`'s example
  skeleton (a fix the code change requires)
- Modify: the version (MINOR) and the changelog, per DEVELOPER-AGENTS.md's
  shipping cycle

- [ ] **Step 1:** Make the edits.
- [ ] **Step 2:** Run the full local checks from DEVELOPER-AGENTS.md ("Before
      claiming a task complete"), including markdownlint and
      `tests/test_docs_pins.py`. Expected: all green.
- [ ] **Step 3:** Run `skill-bench` on `textbook-chapter-writer` and
      `book-assembler`, 3 runs before and 3 after on Claude Code. Expected: no
      drop in gate passes or in the commands executed.
- [ ] **Step 4: Commit** `Name the solutions subsection in the textbook skill,
      and teach the assembler the solutions policy`

## After the merge

The digital-twins book's outline in `chitragupta-drafts` stops parsing
(no line means `back-matter`, which needs `{#solutions}`). Add
`### Solutions to selected exercises {#solutions}` directly before
`{#index}`, re-sign, then run `registry check`: that one commit is the
issue's Example, checked on real chapters.

## Amendments from review

Decided with the user on 2026-12-06, after the whole-branch review:

- **Resolved references on the Solutions page.** `render --fragment
  --omit-solutions` splits the chapter after substitution and writes the
  solutions alone as `<unit>.solutions.tex`; `solutions.tex` holds only
  headings and an `\input` of each, so figure, table and equation
  references resolve to the book's one label.
- **No stale pages.** Each generator rewrites its file or, with nothing
  to show, removes last run's copy: `glossary.tex`, `notation.tex`,
  `solutions.tex` and each `<unit>.solutions.tex`. Wiping
  `content/rendered/<book>/` was rejected: it also holds chapter
  previews the pipeline status reads, and the last good `book.pdf`.
