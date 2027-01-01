# Spelling and live checks implementation plan

Status: approved for building once reviewed; not built.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:executing-plans or superpowers:subagent-driven-development.
> Steps use checkbox (`- [ ]`) syntax.

**Goal:** `draft style` reports misspelt words, the webapp's editor
underlines them while the author types, and offers corrections.

**Architecture:** A new core package runs Vale's spelling rule under its own
config, filters it against known words, and suggests corrections with
SymSpell. `draft style` adds its findings to the ones it has. A read-only
route runs the typing checks on unsaved text.

**Tech stack:** Python, Vale 3, `symspellpy`, FastAPI, Vue 3, CodeMirror 6.

**Spec:** `plans/live-checks-spelling-design.md` (build order steps 1 to 3).

## Global constraints

- `DEVELOPER-AGENTS.md` and `docs/CODE-STANDARDS.md` bind: 25 statements a
  function, 250 code lines a module, comments only for binding constraints,
  none in tests, no issue numbers in `docs/` or skills.
- Core never prints or exits; CLI and webapp import core, never the reverse.
- Every new verb has a policy row, and a route with a parity case or a
  `NO_ROUTE` entry with its reason.
- Nothing is a gate. No check writes the draft.
- No fabricated citekey in any fixture or example.
- 100% line and branch coverage, Python and frontend. Initial JS at most
  170,000 bytes gzipped.
- MINOR version bump: the next free MINOR above `main` when the PR opens.
- Never run anything against the user's real project at `/workspace/content`
  or `/workspace/papers`; tests and smoke tests use temporary or sample
  projects.

## Review focus

1. A draft with non-ASCII words or curly apostrophes ("Kritzinger’s",
   "Gödel"): one finding at the right columns or none, never a shifted span.
2. Text changed while a typing run is in flight: the late answer is dropped.
3. Vale missing, or `symspellpy` failing to load: a message, no crash, and
   the browser's checker stays on.
4. A word list edited by hand (blank lines, `#` lines, mixed case, CRLF).
5. A LaTeX draft with `\url`, `\label`, `\ref`, `\texttt`,
   `\includegraphics`, `equation`, `align`, `\[..\]`, `$$..$$`: none of their
   contents flagged, columns unchanged.
6. The review agenda and the style hook never carry a spelling finding.
7. The live route writes nothing: no report, journal entry or snapshot.
8. `add-word` and `remove-word` ask for the person's confirmation every time.

## Names fixed here

- Rule id: `chitragupta.Spelling`, severity `warning`, repair `review`.
- Word list: `content/style/spelling.txt`, UTF-8, one word a line, `#`
  comments, matched case-insensitively, locked by `.spelling.lock` through
  `_versioned_json.locked` or its equivalent.
- Core package `chitragupta/core/draft/spelling/`: `words.py`, `mask.py`,
  `check.py`, `suggest.py`.
- `assets/vale/spelling.ini`: `BasedOnStyles = Vale`, `Vale.Terms = NO`,
  `Vale.Repetition = NO` (or only `Vale.Spelling = YES`), and the token and
  block ignores of `vale.ini` plus bare `@citekey`. `vale.ini` is not changed,
  and a project's
  `vale_config` does not affect spelling, so saved and typing runs agree.
- CLI verbs: `draft style suggest WORD [--draft PATH]`, `draft style words`,
  `draft style add-word WORD`, `draft style remove-word WORD`.
- Routes: the four verbs' routes under `/api/draft/style/`, and
  `POST /api/draft/style/live` `{draft, text}` (`WEBAPP_ONLY`, `EDITOR`).

## Task 1: Known words and the word list

**Files:** create `core/draft/spelling/{__init__,words}.py`; test
`tests/core/draft/spelling/test_words.py`.

**Produces:**
`read_words() -> list[str]`, `add_word(word: str) -> bool`,
`remove_word(word: str) -> bool` (False when nothing changed);
`known_words(draft: Path) -> frozenset[str]` (casefolded): the word list,
the dossier's glossary terms, and words of the ledger's author surnames and
titles. A trailing `'s` or `’s` never makes a known word unknown. Cached by
the sources' modification times, as it runs on every typing pause.

- [ ] Failing tests: add then read; duplicate add in another case returns
  False; hand-edited file (focus 4) keeps its comments through add and
  remove; a word with a space or empty raises `UsageRefused`; ledger words
  come from author and title fields only; no ledger and no dossier gives the
  word list alone.
- [ ] Implement, writing with `write_atomically` under `.spelling.lock`.
- [ ] Tests pass; commit.

## Task 2: The spelling check

**Files:** create `core/draft/spelling/{mask,check}.py`,
`assets/vale/spelling.ini`; modify `core/draft/style/check.py`,
`core/draft/style/_rules.py`, and every consumer of style findings that
feeds the review agenda or the style hook; tests beside each.

**Produces:**
`mask(text: str, latex: bool) -> str` (same length and line breaks). For
LaTeX it is `style.latex.for_vale(text)` followed by patterns for the other
commands' arguments and display maths, applied with the same `_blank_in`
(which keeps a line's first column as `.`). The Markdown reference list is
left to the `BlockIgnores` copied from `vale.ini`, which already matches the
"Further reading", numbered and underlined heading forms;
`findings(text: str, draft: Path) -> list[dict]`, shaped like `run_vale`'s
(`Check`, `Match`, `Line`, `Span`, `Message`, `Severity`), so `group()`
takes them; `SPELLING_RULE = "chitragupta.Spelling"`.

- [ ] Failing tests: LaTeX per focus 5, length and newlines unchanged;
  the reference list under `## References` and `## Further reading` gives no
  finding.
- [ ] Failing tests for `findings`, against real Vale (skip where absent, as
  the style tests do): "We recieve teh data." gives `recieve`, `teh`; code,
  math, URLs, `[@key]`, quoted material give nothing; a listed word gives
  nothing; focus 1.
- [ ] Failing tests in `check()`: spelling findings appear with columns and
  an occurrence id, can be dismissed and restored, `repair == "review"`;
  the agenda and the style hook do not carry them; without Vale,
  `vale_error` says so once; if the spelling run alone fails, spelling
  dismissals are not listed as lapsed.
- [ ] Filter by rule name in
      `core/review/agenda/_items_findings.py::prose_items`
  and `.claude/hooks/style_check_hook.py::_entry_lines` (the hook runs the CLI
  as a subprocess). Check `core/draft/book/_scans.py::_counted` and leave
  spelling out of its counts too, with a test for each. Skill pages are not
  edited; the PR asks the owner about `prose-check.md`.
- [ ] Implement. Exceptions and quote dropping reuse `style_exceptions` and
  `style_quotes`. Commit.

## Task 3: Suggestions

**Files:** create `core/draft/spelling/suggest.py`; modify `pyproject.toml`
(base dependency `symspellpy`), `uv.lock`; test `test_suggest.py`. First
check `editdistpy` has wheels for Python 3.14 on Linux, Windows and macOS.

**Produces:**
`suggest(word: str, draft: Path | None = None, limit: int = 5) -> list[str]`.

- [ ] Failing tests: `contoller` gives `controller` first; a listed word
  `cosimulation` is offered for `cosimulaton`; no suggestion is one the
  check would flag (en-GB draft gets no en-US form); the typed word's
  leading capital is kept; a word with no candidate gives `[]`.
- [ ] Implement: SymSpell on its packaged frequency list (edit distance 2),
  loaded once per process; add known words; drop candidates that `findings`
  or the draft's dialect rules would flag. Commit.

## Task 4: CLI verbs, policy, routes, check table

**Files:** first a forced split: `core/policy/rows.py` is at 250 code lines,
so move `rows_of`, `base_row`, `holds` and `matching` to a sibling module and
say in the PR that the split was forced. Then modify `cli/draft/style.py`,
`core/policy/rows.py` (and `display.py`; check `guard.py` and
`terminal_rows.STYLE_VERBS` for the new WORD argument),
`webapp/_routes/draft_reads.py`, `style_authored.py`; create
`core/checks_table.py` and the live route module; `assets/schemas/` by
`python -m scripts.gen_schemas`; parity cases in `tests/feature-parity/`.

**Produces:**
`checks_table.CHECKS: dict[str, Check]` with
`Check(timing: Literal["typing","save","demand"], cost:
Literal["quick","slow"], default: bool)`
(the cost strings the worker-pool queue uses; keys are the names the save
plan lists);
`build_style_live(draft: str, text: str) -> LivePayload` where
`LivePayload = {draft, findings: list[Finding], warnings: list[str]}` and
`Finding = {id, check, rule, severity, message, match, line, column, end_line,
end_column, fix}` with `line`, `column`, `end_line`, `end_column` and `fix`
`NotRequired` (columns and `fix` as `Occurrence`'s). A finding with `line` and
no columns marks the whole line; one with no `line` has a card only. It runs
every `typing` check, applies dismissals and preferences as `draft style`
does, and writes nothing.

- [ ] Failing tests: the table's keys are `review.AIDS` plus `style` and
  `spelling`, with the design's timings; `build_style_live` ids equal the
  ids `draft style` gives for the same saved text; dismissed occurrences are
  left out; text over the draft-text bound is refused; a draft outside
  `content/drafts` is refused.
- [ ] Rows: `suggest`, `words` read and project-wide (not `draft=True`);
  `add-word`, `remove-word` person's confirmation (`_HUMAN`). Read routes for
  the reads, authored routes for
  the writes, parity cases for all four.
- [ ] Implement; census, schema and parity tests pass. Commit.

## Task 5: The editor

**Files:** modify `frontend/src/editor/{codemirror,DraftEditor}`,
`editor/findings.ts`, `cards/style/{run,context}.ts`,
`cards/style/{StyleQuick,StyleDetail}.vue`, `api/draftText.ts`; tests beside
each; `frontend/e2e/style.test.ts`.

**Produces:** `getStyleLive(draft, text)`; `Editor.replaceRule(rule,
findings)` (other rules' spans keep their mapped places);
`Editor.setSpelling(on: boolean, lang: string)`.

- [ ] Failing vitest: a change starts one live run after 1,000 ms idle, never
  two at once; a late answer for changed text is dropped (focus 2); saved
  style findings of other rules keep their underlines; a failed run leaves
  the browser's checker on and says why once (focus 3).
- [ ] Failing vitest for the card of a spelling finding: up to five
  suggestions, fetched on open; picking one replaces only that span, as an
  undoable edit; "Add to dictionary" then rechecks; Dismiss is disabled
  while the text is unsaved.
- [ ] Browser checker off once a spelling result has arrived, `lang` set to
  the draft's language. Dossier-file editors are unchanged.
- [ ] Implement; `npm test`, typecheck, lint, build, size; e2e: type a
  misspelling, see the underline without saving, pick the correction. Commit.

## Task 6: Docs and version

- [ ] Sweep per `DEVELOPER-AGENTS.md` step 4: CLI, features, writing
  standards, webapp and security pages, Help pages
  (`frontend/src/help/pages.ts`), `assets/vale/README.md`.
- [ ] Version bump, `uv lock --check`, `bash scripts/check_local.sh`, full
  pytest with coverage, Firefox e2e. Commit.
