# The Markdown math sentence, 2026-12-08

The `--skill-only` Tier 2 arm of the five skills PR #1430 edited
(deep-research, review-digest, survey-writer, textbook-chapter-writer,
tutorial-writer), on Claude Code (`sonnet`), Codex 0.159.3 and
OpenCode 1.18.34. The two local harnesses ran
`Qwen3.6-35B-A3B-UD-Q4_K_M.gguf` with its `mmproj-F16.gguf` on
llama.cpp `b11321` (CUDA): one `llama-server` on each of three A40s
(driver 595.58.03), `-c 131072 -np 1`. Timeout 1,500 s.

| File | Arm | Rows |
| --- | --- | --- |
| `before.json` | the skills and package at `387bd334a` (6.179.1), the last benched commit | 30 Claude Code (6 a skill), 15 Codex, 15 OpenCode |
| `after.json` | the skills and package of PR #1430's head (`097b6b741`, 9.3.0), scaffolded with `--no-terminal-policy` | the same |
| `after-policy-on.json` | the same head, scaffolded with the terminal policy `chitragupta init` adds | 15 a harness, 3 a skill |
| `compare.txt` | `--compare before.json after.json` | verdict: pass (exit 0) |

**One commit an arm.** Each arm's `--source` was a detached worktree at
its commit, and its commands ran on a non-editable install of that
commit in a venv outside every checkout, with no `PYTHONPATH`. The
6.179.1 venv carries `bibtexparser` 1.4.4, which that version requires.
Every row ran the bench script of `097b6b741`, apart from the before
arm's first three runs and the policy-on rows, which ran
`24b6e0084`'s. The two differ only by `--no-terminal-policy`.

**Why the policy is off in `after.json`.** Since 8.0.0 `init` adds a
`PreToolUse` hook and deny rules to every harness's config. In a run
nobody can answer, an ask becomes a refusal: reads of
`.claude/skills-common/`, writes to the dossier `draft dossier init` just
made, and `draft --help`. `after-policy-on.json` shows the effect. Claude
Code's deep-research ended in about 45 s with no draft, OpenCode passed
no gate in 15 runs, and Codex timed out in 11 of 15 (issue #1433).
`387bd334a` has no policy, so only the policy-off arm measures the skill
text.

**Claude Code runs 4 to 6.** The first 3 against 3 was inconclusive,
so 3 more ran on each arm. Seven of those runs ended on the account's
5-hour usage limit (3 in the before arm and 4 in the after arm, all in
the batch's third run). They were rerun after the limit reset and
recorded as run 6. No recorded transcript ends on the limit.

| Harness | Gate passed, before -> after | Timed out or raised | Verdict |
| --- | ---: | ---: | --- |
| Claude Code | 30/30 -> 30/30 | 0 -> 0 | pass on every skill |
| Codex | 15/15 -> 14/15 | 1 -> 1 | inconclusive (advisory) |
| OpenCode | 14/15 -> 14/15 | 4 -> 2 | inconclusive (advisory) |
