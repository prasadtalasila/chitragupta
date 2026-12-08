# TB-4 Check yourself blocks: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Textbook chapters close each section that introduces a glossary term with a boxed **Check yourself** multiple-choice block, and `draft style` reports a section that lacks one.

**Architecture:** The block is a pandoc fenced div `::: {.check}`. A Lua filter turns it into a `checkbox` tcolorbox environment for LaTeX-bound writers only; the environment lives in `assets/latex/chitragupta-check.tex`, wired like `chitragupta-floats.tex` (header for a standalone render, copied beside a fragment, `\input` by the book skeleton). A new `style_check_blocks.py` adds the `SectionNoCheck` advisory; the skill gains one step and one reference file.

**Tech Stack:** Python 3, pandoc 3 Lua filters, LuaLaTeX + tcolorbox (texlive-latex-extra), pytest.

**Spec:** `plans/tb-4-check-yourself.md` (read it first; decisions 1-7 are fixed).

## Global Constraints

- Branch `1132-check-yourself`, one PR for issue #1132, closing it; version `9.1.0` -> `9.2.0` (one MINOR for the issue) in `pyproject.toml`, then `uv lock`.
- No AI co-author trailers on commits; no issue or PR numbers inside skill files.
- Comments and docstrings only for critical constraints; none in tests (house style).
- `SectionNoCheck` never gates: `repair="review"`, and `draft gate` is untouched.
- No change to `scope.md`, the dossier, `docs/WRITE-A-*.md`, the webapp, or the md-to-md render path.
- Coverage stays at `fail_under = 100`; a real LuaLaTeX compile test is `@pytest.mark.slow`.
- The three skill copies stay in step: `.claude/skills/textbook-chapter-writer/SKILL.md`, `.agents/skills/textbook-chapter-writer/SKILL.md`, `.opencode/skills/textbook-chapter-writer-opencode/SKILL.md`.
- Before pushing: `bash scripts/check_local.sh` passes (worktree needs `cp config.toml.example config.toml`).

## Review Focus

1. **A `::: {.check}` block inside a fenced code example** (a chapter teaching Markdown) must not count as a block nor be boxed -> Task 1 and Task 3 tests.
2. **A glossary term written with different case or as a plural** ("Digital twins" for **Digital twin**) still counts as its first appearance -> Task 3 test.
3. **A block that runs across a PDF page break** must split, not overflow -> `breakable` in Task 1; the slow compile test uses a block long enough to cross a page.
4. **A `###` subsection inside a `##` section**: the block may close the `##` section after its subsections, and a term first used in a `###` belongs to its `##` -> Task 3 test.
5. **The div written as `::: check` (no braces)** is the same block to pandoc and must be to the style check -> Task 3 test.

---

### Task 1: Boxed render (filter, LaTeX environment, render wiring)

**Files:**
- Create: `assets/latex/chitragupta-check.tex`, `assets/pandoc/check_blocks.lua`, `chitragupta/core/draft/render_output/_check_blocks.py`
- Modify: `chitragupta/core/draft/render_output/_pandoc.py` (`_pandoc_command`, next to the `_floats.preamble_args` call near line 193 and the filter list), `chitragupta/core/draft/render_output/__init__.py` (pass the new flag, as `_has_code_block(draft_text)` is passed near line 276)
- Test: `tests/core/draft/test_render_output_check_blocks.py`

**Interfaces:**
- Produces: `_check_blocks.NAME = "chitragupta-check"`; `_check_blocks.FILTER: Path`; `_check_blocks.path() -> Path`; `_check_blocks.has_check_block(text: str) -> bool`; `_check_blocks.preamble_args(output_format: str, fragment: bool, has_block: bool, out_dir: Path) -> list[str]`. `_pandoc_command` gains keyword `has_check_block: bool = False`.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_check_div_is_found():
    assert _check_blocks.has_check_block("x\n\n::: {.check}\n**Check yourself.** Q?\n:::\n")
    assert _check_blocks.has_check_block("::: check\nQ?\n:::\n")

def test_a_check_div_inside_a_code_fence_is_not_found():
    assert not _check_blocks.has_check_block("```markdown\n::: {.check}\nQ\n:::\n```\n")

def test_a_standalone_latex_render_gets_the_header(tmp_path):
    assert _check_blocks.preamble_args("pdf", False, True, tmp_path) == ["--include-in-header", str(_check_blocks.path())]

def test_no_block_or_a_non_latex_writer_gets_nothing(tmp_path):
    assert _check_blocks.preamble_args("pdf", False, False, tmp_path) == []
    assert _check_blocks.preamble_args("html", False, True, tmp_path) == []

def test_a_fragment_with_a_block_gets_a_copy_beside_it(tmp_path):
    assert _check_blocks.preamble_args("tex", True, True, tmp_path) == []
    assert (tmp_path / "chitragupta-check.tex").read_text() == _check_blocks.path().read_text()

@needs_pandoc
def test_the_filter_boxes_latex_and_leaves_html_alone(tmp_path):
    # run pandoc -t latex / -t html with --lua-filter _check_blocks.FILTER on a draft holding one block
    assert "\\begin{checkbox}" in latex and "\\end{checkbox}" in latex
    assert '<div class="check">' in html and "checkbox" not in html

@pytest.mark.slow
def test_a_long_block_compiles_and_breaks_across_pages(tmp_path):
    # render_output.render(<draft with a 60-line block>, "pdf"); assert the pdf exists and has >= 2 pages
```

- [ ] **Step 2: Run** `pytest tests/core/draft/test_render_output_check_blocks.py -v` -> FAIL (module missing).
- [ ] **Step 3: Implement.** `chitragupta-check.tex`: `\usepackage[most]{tcolorbox}` (nothing in the repo loads it yet) and `\newtcolorbox{checkbox}{breakable, ...}` with a thin dark frame and light fill that stays legible in greyscale (spec decision 5). `check_blocks.lua`: a `Div` whose classes include `check` becomes `RawBlock('latex','\\begin{checkbox}')` + its content + `\\end{checkbox}` when `FORMAT` matches `latex` (pdf goes through latex), else unchanged; it does not add or rewrite the lead-in or answer label (the source must read right without the filter). `has_check_block` scans with `dossier._sections._prose_lines` for `^:::+\s*(\{[^}]*\.check\b[^}]*\}|check)\s*$`. `preamble_args` mirrors `_floats.preamble_args` (copy + `events.note("[check] chitragupta-check.tex copied beside the fragment -- ... \\input{chitragupta-check} in the assembling document's preamble")`). In `_pandoc_command` add the filter unconditionally (after `breakable_inline_code.lua`) and `cmd += _check_blocks.preamble_args(output_format, fragment, has_check_block, out_path.parent)` after the `_floats` line.
- [ ] **Step 4: Run** the test file plus `pytest tests/core/draft -k "render_output" -q` -> PASS; `pytest -m slow tests/core/draft/test_render_output_check_blocks.py` -> PASS.
- [ ] **Step 5: Commit** `Draw a Check yourself block as a box in LaTeX-bound renders`.

### Task 2: The book loads the box

**Files:**
- Modify: `.claude/skills/book-assembler/assets/book-skeleton.tex` (after `\input{chitragupta-floats}`), `.claude/skills/book-assembler/references/latex-conventions.md` (a "Check yourself boxes" subsection beside the floats one, quoting the `[check]` note from Task 1), and the `.agents` / `.opencode` copies of both if they exist
- Test: `tests/test_skill_book_assembly.py`

**Interfaces:**
- Consumes: `_check_blocks.NAME` and the `[check]` note text from Task 1.

- [ ] **Step 1: Write the failing test** `test_the_skeleton_inputs_the_check_box`: the skeleton contains `\input{chitragupta-check}` after `\input{chitragupta-floats}`, and `latex-conventions.md` contains `\input{chitragupta-check}`.
- [ ] **Step 2: Run** it -> FAIL.
- [ ] **Step 3: Implement** the two edits; the skeleton line carries `% only if a unit printed the [check] note; latex-conventions.md, "Check yourself boxes"`.
- [ ] **Step 4: Run** `pytest tests/test_skill_book_assembly.py tests/test_skill_harness_copies.py -q` -> PASS.
- [ ] **Step 5: Commit** `Load the Check yourself box in an assembled book`.

### Task 3: `SectionNoCheck` in `draft style`

**Files:**
- Create: `chitragupta/core/draft/style_check_blocks.py`
- Modify: `chitragupta/core/draft/style_rules.py` (import + add to `PYTHON_CHECKS`), `chitragupta/core/draft/registry/_apparatus.py` (replace the `REQUIRED` comment with: `# Self-checks are reported per section by draft style, not here.`), `docs/CLI.md` (row after `KeyTermsAbsent`), `docs/WRITING-STANDARDS.md` (row in the table near line 351), `docs/DOSSIER.md` (beside the `KeyTermsAbsent` sentence near line 121)
- Test: `tests/core/draft/test_style_check_blocks.py`

**Interfaces:**
- Consumes: `apparatus.is_textbook(draft)`, `dossier.glossary_terms(draft) -> dict[str, str]`, `dossier._sections._prose_lines`, `style_key_terms._uses(body, terms)`, `style_elements.finding(...)`, `render_output._tables.line_of`, `_check_blocks.has_check_block` (Task 1).
- Produces: `style_check_blocks.RULES = {"section-no-check": "chitragupta.SectionNoCheck"}`; `style_check_blocks.findings(draft: Path) -> list[dict]`.

- [ ] **Step 1: Write the failing tests** (fixture: `dossier.init(path, "textbook-chapter")`, then write `scope.md`'s `## Glossary` with `- **Digital twin** -- ...` and `- **Shadow** -- ...`):

```python
def test_a_section_introducing_a_term_without_a_block_is_reported(...):
    (found,) = style_check_blocks.findings(draft)  # "## Twins" uses "digital twins", no block
    assert found["rule"] == "chitragupta.SectionNoCheck"
    assert found["match"] == "Twins" and found["repair"] == "review"
    assert "check-yourself.md" in found["message"]

def test_a_section_closing_with_a_block_is_not_reported(...): ...      # `::: {.check}` and `::: check` forms
def test_a_term_already_introduced_earlier_is_not_reported_again(...): ...
def test_apparatus_sections_neither_need_a_block_nor_introduce_terms(...):
    # term in "## Before You Start" and "## Summary"; the first body section using it is reported, the apparatus ones are not
def test_a_subsection_belongs_to_its_section(...):  # term first in a ### under ## Twins; block after the ###; no finding
def test_a_block_inside_a_code_fence_does_not_count(...): ...
def test_no_glossary_or_not_a_textbook_means_no_findings(...): ...  # survey dossier; .tex draft
def test_style_rules_runs_it(...): assert style_check_blocks.findings in style_rules.PYTHON_CHECKS
```

- [ ] **Step 2: Run** `pytest tests/core/draft/test_style_check_blocks.py -v` -> FAIL.
- [ ] **Step 3: Implement** `findings`: return `[]` unless `is_textbook` and the glossary is non-empty. Split the prose lines into `##` sections (level 2 exactly; `###`+ stay inside). Skip titles matching, case-insensitively after an optional number, `before you start|background|learning objectives|objectives|summary.*|exercises.*|glossary|references` (reuse `REFERENCE_TITLE`). Walk body sections in order with a `seen` set; a section whose body uses a glossary term not yet in `seen` (via `_uses`) and for which `has_check_block(body)` is false yields one finding at its heading line; then add its terms to `seen`. Message: `"the section '<title>' introduces <terms> and has no Check yourself block. Close it with one, or say why it needs none (.claude/skills/textbook-chapter-writer/references/check-yourself.md)."`
- [ ] **Step 4: Run** the new test file, `tests/core/draft/test_style_key_terms.py`, and `pytest tests/core/draft -k "style or apparatus" -q` -> PASS.
- [ ] **Step 5: Commit** `Report a textbook section that introduces a term with no Check yourself block`.

### Task 4: The skill step, its reference file, and the docs

**Files:**
- Create: `.claude/skills/textbook-chapter-writer/references/check-yourself.md` (and the copies the harness-copies test requires)
- Modify: the three `SKILL.md` copies; `chitragupta/core/draft/dossier/_steps_table.py` (`TEXTBOOK`); `tests/test_skill_size.py` (cap row, if the edit passes 16,500 bytes: raise it and prefix the reason with what the step adds); `docs/writing-standards/genres/textbook-chapter.md` (the block in the apparatus and in the reread list)
- Test: `tests/test_skill_textbook_check_yourself.py`

**Interfaces:**
- Consumes: the block source form from spec decision 5; `SectionNoCheck` from Task 3.

- [ ] **Step 1: Write the failing tests** (parametrised over the three copies, as `tests/test_skill_textbook_background.py` does):
  - the skill has `8. **Check yourself blocks.**`, names `references/check-yourself.md`, `::: {.check}` and `SectionNoCheck`, and ends the step with a `Done when` line;
  - the old step 8 (`**Close the loop.**`) is now 9, and the last step (`Stamp the draft fingerprint`) is 19;
  - the reference file holds the source form, the placement rule, the apparatus exclusions, the wrong-answer rule ("rebutted by a sentence in the same section", "never a joke"), "cites nothing", and credits Wilson's *Teaching Tech Together* and the Carpentries' *Lesson Development Training*;
  - `_steps_table.TEXTBOOK`'s step numbers all exist as numbered steps in the skill (extend the existing check in `tests/core/draft/test_dossier_steps_skills.py` if it does not already cover this).
- [ ] **Step 2: Run** them -> FAIL.
- [ ] **Step 3: Implement.** Insert step 8 after the figure step: write one block closing each `##` section that introduces a glossary term, reading `references/check-yourself.md` first; done when each such section ends in one or the agent has said why not, and `draft style` shows no unexplained `SectionNoCheck`. Renumber 8-18 to 9-19, including in-text references ("step 10", "step 12" and the like), in all three copies. Update `TEXTBOOK`: the `write` row covers `"5 6 7 8 9"`; every later number +1 (`map` 11, `reread` 10, `critique` 12, `gate` 13, `prose` "17 18", `references` 14, `render` 15, `steering` 16, `_tail("19")`).
- [ ] **Step 4: Run** `pytest tests/test_skill_*.py tests/core/draft/test_dossier_steps_skills.py -q` -> PASS.
- [ ] **Step 5: Commit** `Close each textbook section that introduces a term with a Check yourself block`.

### Task 5: Bench, version, ship

**Files:**
- Modify: `pyproject.toml` (`version = "9.2.0"`), `uv.lock`; `bench/results/<date>-tb4-check-yourself/` (bench rows)

- [ ] **Step 1: Bench the skill edit** with the `skill-bench` skill: textbook-chapter-writer Tier 2 task on Claude Code, 3 runs with `--source` pinned to a frozen worktree of `main` and 3 on this branch (6 and 6 only if inconclusive). Pass: the after runs still pass the gate and execute the same chitragupta commands, and at least 2 of 3 write a `::: {.check}` block. If it fails, tell the owner before going further.
- [ ] **Step 2: Bump** the version to `9.2.0`, run `uv lock`.
- [ ] **Step 3: Run** `bash scripts/check_local.sh` -> passes; then the full suite `.venv-full/bin/python -m pytest -n auto --cov --cov-report=term-missing` -> 100% coverage.
- [ ] **Step 4: Commit, push** `git push -u origin 1132-check-yourself`, and open one PR closing #1132 with the bench summary. Merge per the owner's standing rule once CI is green; ask before releasing.
