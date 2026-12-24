# Style preferences in two skills, 2026-12-24

Does a model run `draft preferences list` where a skill now asks for it,
does anything else change, and does it follow a wording it is told?

`survey-writer` and `draft-reviser`, Tier 2, `--skill-only`,
`--no-terminal-policy`, 3 runs an arm. Before is 9.43.1 and after is
9.44.0, each on its own non-editable install. Claude Code 2.1.323
(`sonnet`) ran one draft at a time with none of the operator's plugins or
hooks. Codex 0.159.3 and OpenCode 1.18.34 used Qwen3.6-35B-A3B Q4_K_M on
llama.cpp `b11321`, one `llama-server` per A40, driver 595.58.03.

| File | What it holds |
| --- | --- |
| `before.json`, `after.json` | the 18 rows an arm that `--compare` read |
| `wording.json` | the 9 rows of the wording test |

## The step is run

| Lists the preferences | `survey-writer` | `draft-reviser`, first wording | `draft-reviser`, as shipped |
| --- | ---: | ---: | ---: |
| Claude Code | 3 of 3 | 2 of 2 | 3 of 3 |
| OpenCode | 3 of 3 | 0 of 3 | 3 of 3 |
| Codex | 3 of 3 | 0 of 3 | 0 of 3 |

The first wording put the command after a paragraph that opens with a
condition on `style.md`. It now stands in the code block that marks the
revision, which OpenCode always runs. Codex with this model also skips
that block's first command, so the placing does not help it.

All 36 drafts passed the gate. `--compare` gives Claude Code a pass on
`draft-reviser` and *inconclusive* on `survey-writer`, for one row: `draft
dossier status`, 2 of 3 before and 0 of 3 after. That skill asks for it
only when the draft has an outline, and the task has none. In the wording
test, with the same skill text, it ran in 2 of 3.

## The wording is followed by Claude Code only

Both words were saved as preferences before the run: write “whereas”, not
“while”, and “since”, not “because”. Uses per draft, quotations left out:

| | while | whereas | because | since |
| --- | ---: | ---: | ---: | ---: |
| Claude Code, nothing saved (7 drafts) | 3.1 | 0.1 | 2.3 | 0.7 |
| Claude Code, saved (3) | 0.7 | 2.0 | 0.3 | 2.3 |
| Codex, nothing saved (6) | 3.0 | 0.3 | 3.2 | 0.2 |
| Codex, saved (3) | 1.7 | 0.3 | 2.0 | 0.0 |
| OpenCode, nothing saved (6) | 2.7 | 0.2 | 3.3 | 0.0 |
| OpenCode, saved (3) | 1.7 | 0.0 | 3.0 | 0.0 |

Claude Code's two remaining uses of “while” mean “during”, and its one
“because” follows “only”, where the other word would not fit. The local
model lists the preferences (5 of 6 runs) and does not apply them.

## What was left out

A third Claude Code round stopped at the account's usage limit, and was
replaced by a fresh one in both arms. The two words are not from a real
rule: they were chosen because nearly every draft uses them. A real one
comes from a rule `draft style` still reports, which these runs do not
measure.
