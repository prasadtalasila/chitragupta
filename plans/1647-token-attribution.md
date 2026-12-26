# Token attribution: start lines and subagent marks

Status: **built** for issue #1647.

**Written for** whoever changes `core/tokens/` next.
**Assumed** the token log as `docs/CLI.md` describes it.
**Not covered here:** a `draft tokens start` command, a `SubagentStop`
checkpoint, start lines for webapp turns.
[1659-token-log-gaps-design.md](1659-token-log-gaps-design.md) builds the
webapp's start lines and says why the other two were dropped.

## The problem, measured

`tokens mark` records the session's running total, and `show` gave a mark
everything since the session's previous mark. On the session the issue
describes, re-read from its own transcripts:

| Mark | Charged | Session since the skill's `dossier init` | The subagent's own transcript at the mark |
| --- | ---: | ---: | ---: |
| skeleton-writer | 90,867,065 | 456,017 | 577,287 |
| skeleton-expander | 12,420,757 | 10,463,140 | 1,178,901 |

A start line alone fixes the first; only the subagent's own figure fixes
the second.

## Decisions

- **Start lines come from commands skills already run first**
  (`dossier init`, `dossier mark-revision`, `dossier stage` saving the
  author's skeleton), through `mark_run`'s start phase, so no skill
  changes. Not on a webapp turn (1659 added those), not in a webapp
  agent's shell, not outside a session. A failure is a note.
- **The caller is found, never guessed.** Claude Code writes a shell
  call to the transcript before running it, so the caller is the one
  transcript with an unanswered `Bash` or `PowerShell` call whose command
  holds the draft's file name. OpenCode: the one child session with a
  `running` bash part. Zero or two matches, the main agent's own call, an
  unreadable `meta.json`, or a caller transcript whose size moved during
  the read leave the line session-wide (`agent: null`).
- **Count rather than drop** (the owner's rule): every uncertain case is
  session-wide, which can only overstate a figure.
- **A main agent's mark stays session-wide**, so a skill's own subagents
  count toward its draft. A subagent caller counts its descendants at any
  depth, and when several transcripts of one family are running a command
  naming the draft, the outermost is the caller.
- **Lines keep `usage` as the session total** and add `agent` and `own`,
  so an older release reading a new log treats `start` as a checkpoint
  and ignores the rest.
- **A subagent's charge comes out of the session's own chunks**, the open
  interval first and then the chunks closed since that subagent's
  previous line, latest first, never below zero.
- **The work after the session's last mark** goes to that draft only up to
  the next checkpoint. Old logs can therefore show less on a draft.
- **`includes_earlier`** flags a mark whose interval began with the session.

## Known limits

- When a subagent's run spans a main-agent mark, its share is taken latest
  first, which is exact only if the open interval covers its work since
  that mark.
- A subagent's figure stops at its mark (`≥`): its closing reply is not in
  it.
- A live OpenCode child session was not tried on a real run.
- Codex subagents were undercounted here: a launcher's thread total leaves
  them out. [1659-token-log-gaps-design.md](1659-token-log-gaps-design.md)
  measured that and counts them.
- A launched subagent's spend after its launcher's mark goes to the next
  mark that covers it, or to no draft.
