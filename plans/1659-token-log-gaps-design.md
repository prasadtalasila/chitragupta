# Token log: the last start lines, webapp turns and Codex subagents

Status: **built** 2026-12-26. For issue #1659.

**Written for** whoever builds or later changes `core/tokens/`.
**Assumed** [1647-token-attribution.md](1647-token-attribution.md) and the
token log as `docs/CLI.md` describes it.
**Not covered here:** a `draft tokens start` command, a `SubagentStop`
hook, any skill edit. All three were dropped; the reasons are below.

## Why

`draft tokens show` should charge a draft what was spent on it. Three
cases still get it wrong by more than the owner's 10% limit.

| Case | Error today |
| --- | --- |
| `book-assembler`, or an expansion resumed in a later session | the mark takes everything the session did before |
| A webapp turn on draft B after turns on no draft | B is charged those turns too: a 20-token turn after 500 gives 520 |
| A Codex skill that launches subagents | their spend is missing: 8,038 beside a parent's 30,892, and 9,291 beside 27,858 |

## Measured

- **Codex, codex-cli 0.173.0 on a local model.** The parent thread's
  `total_token_usage` is the sum of its own calls only. Each subagent has
  its own rollout, whose first `session_meta` row carries `id`,
  `parent_thread_id` and `session_id`, the root thread's id. A v2 subagent
  that copies its parent's history has the parent's `session_meta` as a
  second row, and its own total still starts at zero.
- **`SubagentStop`, Claude Code 2.1.323.** The hook ran before the
  subagent's closing reply was in its transcript, 2 times out of 2.
- **A subagent's spend after its mark** was 8.5% in the one real case on
  the measuring host.

## Approaches

| Approach | Trade-off |
| --- | --- |
| **A. Start lines from the commands the skills already run** (chosen) | No new command, policy row, schema or skill-bench run |
| B. A `draft tokens start` command each skill calls | Covers a person's own skills, but costs a skill edit in three harness copies, a policy row, a schema and a parity entry, for two gaps |
| C. A `SubagentStop` checkpoint for the closing reply | Misses the reply it is for, and the error is under 10% and already shown as `≥` |

## Design

1. **`book assemble` writes a start line** naming the book's `book.tex`,
   the path `book-assembler` marks. The file need not exist yet.
2. **`dossier stage <draft> expanding` on a draft already at `expanding`
   starts a run**, as the first call does.
3. **A repeated start is not written.** When the session's latest mark or
   start by the same caller is a start for the same draft, the new one is
   skipped. Otherwise a second `book assemble` would drop the first one's
   spend.
4. **The webapp writes a start line when a turn begins**, with the bound
   draft or null, unless the previous turn marked the draft bound now.
   That exception keeps a background subagent's spend between two turns
   on the draft it works for.
5. **A Codex reading covers the root thread and every thread whose
   `session_id` names it.** A command run in a subagent's thread logs under
   the root session, with the subagent as `agent` and its subtree as `own`,
   as Claude Code and OpenCode lines do.
6. **Each line says whether subagents are in its total** (`subagents`).
   The `†` stays only on a Codex mark without it: an older line, or a
   rollout too old to name its session.

## Known limits

- A conversation's first webapp turn keeps its `*`: the session has no id
  when the turn starts. The figure is right; the note is over-cautious.
- When the bound draft changes between turns, what a background subagent
  of the earlier turn spends after that turn's mark goes to no draft.
- When a later mark in the session names another draft, the closing reply
  after the earlier draft's mark goes to no draft: start A, mark A at 100,
  checkpoint 130, start B, mark B shows A at 100 and 30 `unattributed`.
- A Codex subagent whose rollout cannot be read for one reading, and can
  for the next, is counted twice across the two lines.
- A Codex rollout that names no session puts the `†` on every session
  whose day search meets it, since nothing says whose it is.
- A member rollout lying directly in `sessions/`, outside the day folders,
  is not found. codex-cli 0.173.0 wrote none there.

## Tried on real runs

- **Codex 0.173.0 on a local model**, behind a proxy that unpacked Codex's
  namespaced tools: 53,241 tokens in the root thread and 16,097 in its
  subagent gave a draft 69,338, with no `†`. A subagent's shell has its own
  `CODEX_THREAD_ID`, and Codex runs `SubagentStop`, not `Stop`, when one
  ends. A signed-in run was not tried.
- **The webapp with Claude Code**, two turns with no draft, two on one
  draft and one on another: 71,774 unattributed, 71,953 and 36,044. Without
  start lines the first draft would have had 143,727.
- **`book assemble`** twice in one session, then a mark: one start line,
  and 362,403 charged out of a 23.9 million session.
