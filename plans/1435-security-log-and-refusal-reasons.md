# Security log and precise refusal reasons

Status: **design, approved by the owner 2026-12-09; not built.** Issue
[#1435](https://github.com/prasadtalasila/chitragupta/issues/1435).

**Written for** whoever builds the two changes below. **Assumed:**
[docs/APPROVAL-MODEL.md](../docs/APPROVAL-MODEL.md) and
[docs/HARNESS.md](../docs/HARNESS.md). **Not covered here:** a yolo
mode, which waits for an audit of the log this plan adds.

## Why

A typical terminal session (843bc751, 2026-12-03, Claude Code in
`bypassPermissions`) had 26 calls refused and no card or prompt. About
18 were `scope_file` refusals of ordinary shell syntax: a word with a
`$`, backtick, brace or `~` (`echo cmp-exit $?`, `for d in …; do … $d`),
or a word naming the person's home, which sits above `~/.codex`. The
message named the webapp's files, so the agent could not tell what to
change and retried 11 variants. Five more were the hook crashing on
`ls content/drafts`; the exception's name was lost when the harness
truncated the message. Webapp agent sessions see the same. The owner
wants an audit trail of every approval request before deciding whether
to add a looser mode.

## Goals

1. A refusal names what the agent must change.
2. Every approval request, its answer and every hook failure is
   recorded where the agent can neither read nor change it.

## Non-goals

- No change to what is allowed, asked or denied. Each refused line in
  the session above stays refused; only its reason and message change.
- No yolo or auto mode. `mode` is recorded so a later one can be told
  apart.
- No redaction of command lines.

## Anti-goals

- A log the agent can rewrite, or read to learn what was refused.
- Logging that turns a verdict into another one, or that can make the
  hook miss its deadline.

## Approaches considered

- **Log at `logs/security.jsonl` in the project.** `logs/` already holds
  `pipeline.log` and is gitignored, but the log would need a new
  always-denied write, a static deny rule in `init`'s profiles, and
  reads would only ask. Rejected by the owner.
- **Log in the webapp runtime folder, beside `open.html`.** Chosen. The
  folder is already in `core/policy/private.py`, so every harness's
  reads, writes and lines that reach it are refused in every scope, and
  it is outside the project, so no sync or commit carries it.
- **Log through the harness's own transcript.** Rejected: three formats,
  and Codex and OpenCode keep theirs in directories the policy already
  hides.

## Part 1: refusal reasons

`reach.names_above` answers one boolean for two causes, and `_refused`
maps both to `scope_file`. Split them:

| Reason | When | Message (gist) |
| --- | --- | --- |
| `expansion` | a word still holds a `$`, backtick, brace or `~` after a leading home is replaced (`homes.unexpanded`) | "It holds `<word>`, which the shell would expand, so the policy cannot tell what it reaches. Write the value out." |
| `above_private` | a word resolves to a directory at or above a private one | "`<word>` contains folders the agent may not reach. Name a path below it, such as `content`." |
| `scope_file` | unchanged: the line names a private directory, the scope variable, `CODEX_HOME` or the OpenCode password | unchanged |

- The message names the first offending word, cut to 80 characters.
  It never names a private directory.
- The word that names the scope variable itself stays `scope_file`;
  `homes.names_variable` runs first, as now.
- `cards.Reason` and every table keyed on it gain the two codes; the
  terminal answer and the webapp's refusal event carry them unchanged.
- `docs/APPROVAL-MODEL.md` lists the two reasons.

## Part 2: the security log

**Where:** `security.jsonl` in the project's runtime folder,
`webapp_runtime.folder(root)`. The hook creates the folder (`0700`)
and file (`0600`) when either is missing, as the server does.
`chitragupta webapp --json` and `chitragupta doctor` print its path.

**Format:** JSON Lines, one object per event, version `v: 1`, UTC
timestamps with milliseconds. Every event has `v`, `ts`, `event` and
`id`, the harness's tool-call id (Claude Code's `tool_use_id`, Codex's
`call_id`, OpenCode's `callID`), which joins a call's events.

`decision`, written for every verdict `decide` gives:

```json
{"v":1,"ts":"2026-12-09T10:31:02.114Z","event":"decision","id":"toolu_01Ab",
 "surface":"terminal","harness":"claude","session":"843bc751",
 "mode":"strict","scope":"read","cwd":"content",
 "call":{"tool":"Bash","line":"cmp a b; echo cmp-exit $?","truncated":false},
 "verdict":"deny","reason":"expansion","row":null,
 "offered":[],"message":"Refused: …","ms":11}
```

- `call` holds `line` for a command, `path` for a file tool, and
  `paths` for a request of several calls. A value over 4 KiB is cut and
  `truncated` is true.
- `offered` lists the card's answers; empty for allow and deny, and in
  the terminal, whose prompt is the harness's own.

`answer`, webapp only, written where `_approval.answered` runs:

```json
{"v":1,"ts":"…","event":"answer","id":"toolu_01Ab","answer":"once","by":"person"}
```

`answer` is `once`, `draft`, `conversation`, `deny` or `closed` (a
closed tab, crash or error, which the webapp already counts as Deny).

`ran`, from a post-tool hook where the harness has one, so a terminal
*ask* followed by `ran` reads as approved and one without as declined:

```json
{"v":1,"ts":"…","event":"ran","id":"toolu_01Ab"}
```

`hook_failed`, written by the hook's failure path before it exits 2,
with the traceback:

```json
{"v":1,"ts":"…","event":"hook_failed","harness":"claude","error":"TimeoutError",
 "traceback":"…","ms":5003}
```

**Writing:**

- One `write` of one line through an `O_APPEND` descriptor, so parallel
  hook processes never interleave. A failure to log is swallowed: the
  verdict stands.
- The deadline's own failure is logged from the timer thread. Logging is
  one local append with no retry, so it adds no wait of its own.
- One writer per call: inside a webapp session the server logs, and the
  terminal hook, which only steps aside there, does not.

## Left to the builder

- Rotation: suggested at 10 MB, to `security.1.jsonl`, keeping one.
- `ran` is Claude Code's alone: only there does the terminal hook
  answer *ask* and leave the person's answer unseen. Codex and OpenCode
  terminals pass or deny, so their `decision` is the whole story.
- The exact message wording, within the gist above and house style.

## Still open

- Item 3's cause. The log's `hook_failed` event records the next crash;
  the session's own transcript may already hold its name.

## Implementation

Built natively in one branch, `1435-security-log`, one commit per task;
MINOR bump to 9.5.0 and a release, the owner's call (2026-12-09).

### Task 1: refusal reasons

- `reach.blocked_word(line, layout) -> tuple[Reason, str] | None`: the
  first offending word in line order. `expansion` for
  `homes.unexpanded`; `above_private` when a hidden directory is
  strictly below the resolved word; `scope_file` when the word *is* a
  hidden directory or cannot resolve. `names_above` becomes
  `oversized(line) or blocked_word(...) is not None`.
- `decide._refused` uses it; `_deny(reason, word="")` fills `{word}` in
  `cards.MESSAGES` through `cards.shown_word(word)` (80 characters).
- `cards.Reason` gains both codes; `python -m scripts.gen_schemas`
  regenerates `agent-event.schema.json`.
- Tests in `tests/core/policy/test_refusal_reasons.py`: `echo cmp-exit
  $?` -> `expansion` naming `$?`; `for d in a; do ls $d; done` ->
  `expansion`; `ls /home/<person>` -> `above_private`; `cat
  ~/.codex/auth.json` stays `scope_file`; a 200-character expansion is
  cut to 80. Existing tests expecting `scope_file` for those shapes move.

### Task 2: the log writer

- `chitragupta/core/security_log.py`: `LOG_FILE = "security.jsonl"`,
  `ROTATED = "security.1.jsonl"`, `ROTATE_AT = 10 * 1024 * 1024`,
  `MAX_FIELD = 4096`; `path(root) -> Path`; `write(root, event) -> None`
  (adds `v`, `ts`, creates the folder `0700` and the file `0600`,
  rotates, one `os.write`, swallows `OSError`); `call(actions, tool) ->
  dict`.
- `webapp_runtime.FILES` gains `LOG_FILE`, so `webapp --json` lists it.
- Tests in `tests/core/test_security_log.py`: modes, one line per event,
  truncation flag, rotation, a read-only folder raises nothing.

### Task 3: terminal events

- `terminal.Answer` gains `reason: str | None = None`, set from
  `decide_all`.
- `core/terminal_hook.decide` writes `decision` with `surface:
  "terminal"` unless `terminal.in_webapp`; `id` is the payload's
  `tool_use_id`, `call_id` or `call`; `session` its `session_id` or
  `session`. The OpenCode plugin sends `call` and `session` from
  `callID` and `sessionID`.
- `cli/terminal_hook.main` accepts `ran claude --root <dir>`, writes
  `ran` and exits 0 whatever happens; its failure path and deadline
  write `hook_failed` with the traceback when a root is known.
- `terminal_profile` adds a Claude `PostToolUse` entry running the `ran`
  form; `ours()` already recognises it.

### Task 4: webapp events

- `Approvals._judge` writes `decision` with `surface: "webapp"` and the
  adapter's `harness` and `session_id`; `answer` writes `answer`;
  `_withdrawn` and `_settle_all` write `answer: "closed"`.

### Task 5: docs and version

- `docs/APPROVAL-MODEL.md`: the two reasons, and a "Security log"
  section with the format. `pyproject.toml` 9.5.0.
