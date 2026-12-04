# 1405: an agenda's pdf fails on a prose finding that quotes a wrapped span

Status: **built** in the PR closing #1405 (8.3.1). Built as written,
except the cut to 80 characters adds no ellipsis, as before. The
sample project's agenda reports still show the old summary form until
they are next regenerated. Written 2026-12-04 for issue #1405.
Scope decided by the owner the same day: every agenda summary that
embeds draft text, not only the prose class.

**Written for** whoever fixes #1405. **Assumed:** `main` at e0c9e2b98
(7.10.0); built on da2d825b7 (8.3.0). **Not covered here:** escaping
in reports other than the agenda
(`review digest`, `review quotation`), and making `render_output` itself
treat report text differently from draft text.

## Cause

`prose_items` (`chitragupta/core/review/agenda/_items_findings.py:109`)
builds the summary with `{finding.get('match')!r}`. `repr()` turns a
real line break in Vale's `Match` into the two characters `\n`, and
non-printing characters into `\xa0`, `​` and the like.
`render_markdown` writes the summary into a list line as is, and
`review.write()` renders the `.md` through `render_output.render`, whose
markdown reader keeps pandoc's `raw_tex` extension (drafts need it). So
`'a\nlarger'` reaches LaTeX as the control sequence `\nlarger`.
Checked with pandoc 3.1.11.1: `'a\nlarger'` and `'x\xa0y'` pass through as
raw TeX. The same text inside a code span comes out as
`\texttt{...\textbackslash{}nlarger...}`.

`write()` then catches the `CalledProcessError`, prints `WARNING: skipped
pdf` and leaves an earlier run's `.pdf` beside the new `.md`.

## Fix

1. **Make the matched text inert.** In `prose_items`, replace `!r` with a
   small helper that collapses every whitespace run to one space
   (`" ".join(match.split())`) and wraps the result in a code span. The
   fence is one backtick longer than the longest backtick run in the text,
   with a space of padding when the text starts or ends with a backtick
   (CommonMark's rule). The summary reads
   ``ai-tells.ContrastiveFormulas: `a larger drop between doses, …` (1x)``.
   - `item_id` still hashes the raw `rule\x00match` and `span` stays
     Vale's raw `Match`. Ids, baselines and accepted records do not move.
     Only the display text changes.
   - The `.json` payload's `summary` changes the same way. Nothing parses
     it: `_accept.py` copies it into the record, and `agenda-reviser`
     reads `span`.
   - **Every summary that embeds draft text uses the same helper** (owner,
     2026-12-04): `unsupported_claim_items` (`claim[:80]`),
     `claim_support_items` (`claim[:80]`), `uncited_claim_items`
     (`sentence[:80]`) and `misquoted_items` (the quoted span). Truncate
     after collapsing whitespace, so 80 characters means 80 shown. A claim
     holding `\cite{k}` then prints as code instead of reaching LaTeX.
2. **Do not leave a stale render.** In `review.write()`, when a format is
   skipped, unlink that format's previous output (`md_path.with_suffix`
   of `.tex`/`.pdf`) if it exists, and add `; removed the earlier <fmt>`
   to the WARNING. A `.pdf` beside the `.md` is then always from this run.
   The exit code stays 0: a missing pandoc or LuaLaTeX is the documented
   reason a format is skipped, and the `.md` and `.json` are the record.

## Tests (TDD, `tests/core/review/`)

- `test_review_agenda.py`: a style finding whose `match` holds `\n`,
  `\xa0` and a backtick gives a summary with no backslash, one space where
  the break was, and a code span the text cannot close. Its `id` equals
  the id computed from the raw match (pins identity).
- Same file, one case per other class (claim, claim-support, uncited,
  misquoted): text with a line break and `\cite{k}` comes out on one line
  inside a code span, and the item's `id` is unchanged.
- Same file, end to end through `render_markdown` then `pandoc -f markdown
  -t latex` (skip without pandoc): no `\n` control sequence in the output.
- `test_review.py`: `write()` with a stub render that raises for `pdf`
  removes an existing `<stem>.<aid>.pdf` and notes it. A successful render
  leaves the file alone.
- Update the one fixture that pins the old `'AI' (1x)` form only if it is
  built through `prose_items`. The two at lines 1402 and 1440 build `Item`
  directly and stay as they are.

## Shipping

One branch (`1405-agenda-span-pdf`), one PR, PATCH bump at merge time.
The number goes by merge order, since #1270 (7.11.0) is in flight. Docs: the
"skipped format" behaviour is stated wherever `review` documents its
outputs: `docs/PLAGIARISM.md:75` says a skipped PDF is silent. Grep
`docs/` for other mentions and update those lines only.

## Collision check (2026-12-04)

None of the in-flight branches touches `core/review/agenda/` or
`core/review/__init__.py`: `1181-style-from-examples`, `wa-1270`,
`wf-1272`, `1332-terminal-policy` (#1406), `1335-harness-approval-facts`,
`1386-paper-short-passages`. #1181's spec says "no agenda code changes".
The #1270 webapp calls `review agenda` and keeps `write()`'s
signature and exit code, so step 2 does not change what it sees.
