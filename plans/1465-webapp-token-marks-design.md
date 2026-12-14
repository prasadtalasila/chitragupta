# Webapp agent runs mark their draft in the token log

Status: **design approved 2026-12-14.** Written 2026-12-14 for issue
#1465, on branch `1465-webapp-token-marks` (from `main` at 4e249ae6).

**Written for** whoever plans and builds #1465. **Assumed:** #1460's
token log as shipped in 9.14.0 ([docs/TOKENS.md](../docs/TOKENS.md),
`chitragupta/core/tokens/`), the webapp agent pane
(`chitragupta/webapp/agent/session.py`, `draft_binding.py`).

## Why

A webapp agent run that ends without a skill's closing
`draft tokens mark` (a free-form question about a draft, an interrupted
run, a skill that failed before its last step) shows as unattributed in
`tokens show`. The webapp knows the harness, the session id and the
draft bound to the tab, so it can name the draft itself.

## Owner decisions (2026-12-14)

1. The webapp marks a run itself when the run ends with a draft bound.
   A run with no draft bound stays unattributed.
2. The agent pane calls the core directly. No `POST
   /api/draft/tokens/mark` route: a person never clicks "mark", and a
   route would let anything that can reach the API attribute tokens to
   any draft. Feature-parity row 109 moves from `POSTPONED` to a
   recorded no-route reason (`CLI_ONLY`).

## Approaches considered

- **Core call from the agent pane at each turn end** (chosen). Each
  turn's tokens go to the draft bound at that turn's end, matching how
  `tokens show` already assigns everything before a mark to that mark.
- **A route the frontend calls when a run ends.** Rejected by decision 2.
- **Mark once when the tab's session closes.** Loses attribution when
  the draft binding changes between turns, and a crash or killed server
  never reaches the close.

## Design

- **When:** on the agent stream's `turn_end`, and on a fatal `error`,
  when `binder.state()` names a draft. Interrupted turns end with
  `turn_end`, so they are covered.
- **What it writes:** one `kind: "mark"` line, `skill: null`, the same
  shape `build_tokens_mark` writes, through `_log.append`.
- **No double mark (my call):** skip the webapp mark when a mark for the
  same session was written during the turn. The webapp records the size
  of `content/tokens.jsonl` when the turn starts and, at its end, reads
  only the lines after that offset. The skill's closing mark has then
  attributed the turn, and the few tokens after it are added to that
  mark's chunk by the existing attribution (`_attribute._session`).
  Without this, every skill run would show an extra near-empty row.
  "The session's latest line is a mark" is not enough: under a harness
  whose hooks write no checkpoints, the previous turn's webapp mark
  would be the latest line and every later turn would be skipped.
- **Where the harness log is (constraint):** the webapp runs Codex under
  its own `CODEX_HOME` and OpenCode under its own `XDG_DATA_HOME`
  (`codex_home.py`, `opencode_home.py`). The lookup must use the
  environment the webapp gave the harness, not the webapp process's
  `os.environ`, or Codex and OpenCode marks find no log. `_session.named`
  takes the environment as a parameter, not `os.environ`.
- **Never blocks or fails a run:** the mark runs off the event loop
  (the core executor), after the `turn_end` event is published. Any
  failure is logged at warning level and dropped. The person sees
  nothing in the agent pane.
- **Core entry point:** a function in `chitragupta.core.tokens` taking
  harness, session id, draft path, environment and project root. The
  CLI's `draft tokens mark` is unchanged (keeps #1468's terminal-policy
  tests and the skills' closing steps out of this PR).
- **Parity:** row 109 becomes `NoRoute("CLI_ONLY", "a harness session
  runs it, and the webapp marks its own agent runs at each turn end")`.
  The census's `POSTPONED` count goes to 0. The parity doc's row and
  `docs/TOKENS.md`, `docs/web/README.md`, `docs/FEATURES.md` say that
  webapp runs with a bound draft are attributed.

## Goals, non-goals

- Goal: a webapp run with a bound draft is attributed to that draft in
  `tokens show` and the Tokens screens, for all three harnesses.
- Non-goal: attributing runs with no bound draft; the hook preflight and
  chained-command policy (#1468); any money or pricing.
- Anti-goal: a new way for the agent or a browser request to write a
  mark for an arbitrary draft.

## Left to the builder

- Whether the webapp's Claude Code, Codex and OpenCode runs already get
  checkpoint lines from the project hooks; the mark works either way,
  but the docs should say what happens.
- Test layout.

## Release

One PR, one MINOR bump (new behaviour). Merge on green CI; a release
waits for the owner's say-so.
