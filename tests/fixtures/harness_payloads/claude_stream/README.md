# Claude Code stream-json transcripts

Recorded on 2026-12-02 with Claude Code 2.1.323, for the webapp agent
session ([issue 1335](https://github.com/prasadtalasila/chitragupta/issues/1335))
and its draft scope
([issue 1339](https://github.com/prasadtalasila/chitragupta/issues/1339)).
They are the evidence for facts M1 to M8 in
[plans/1335-agent-session.md](../../../../plans/1335-agent-session.md)
and D1 to D3 in
[plans/1339-draft-scope.md](../../../../plans/1339-draft-scope.md),
whose results are in `docs/HARNESS.md`, "Approval channels and per-call
checks". S4's adapter tests convert them, and S4's fake Claude Code
speaks the protocol they record.

## How they were produced

Each run started, in a throwaway project under `/tmp` with its own
`HOME` and `CLAUDE_CONFIG_DIR`:

```text
claude -p --input-format stream-json --output-format stream-json
  --verbose --include-partial-messages --permission-prompt-tool stdio
  --permission-mode default --model stand-in [--settings <file>] [--resume <id>]
```

`ANTHROPIC_BASE_URL` pointed at a local stand-in model, and
`ANTHROPIC_API_KEY` held a dummy value, so no call reached a real model.
The stand-in streamed a fixed reply or tool call for each request,
chosen by a script encoded in the prompt between `PROBE` and `ENDPROBE`
(base64 JSON), and logged each request it received. A driver wrote the
`initialize` control request and the prompts to stdin and answered each
`can_use_tool` request. Neither script is committed.

Where a run needed one, the `--settings` file held one `PreToolUse`
hook, matcher `*`, running a prototype of the plan's `_ask_hook.py`
with `python -I -S`. It prints the *ask* decision, and exits 2 on an
exception or after a 5-second internal deadline. The project's own
hooks, where present, were a stand-in that answered *allow* to every
`PreToolUse` call except one carrying `GATEBLOCK` (*deny*), and blocked
every `PostToolUse` call on `Write` or `Edit`, as the citation gate
does. A stub `chitragupta` package in the project root logged
`sys.orig_argv` and `CHITRAGUPTA_WRITE_SCOPE_FILE` when run with
`python -m chitragupta.draft`.

The D1 to D3 runs used no `--settings` file and no stub. Their project
was a copy of `docs/examples/sample-project` scaffolded by `chitragupta
init`, with its ledger synced, so the project's real hooks ran: the
citation gate among them, with `chitragupta` importable. One D3 run
added `--include-hook-events`. The driver allowed every
`can_use_tool` request, and in D2 it appended a line to a draft between
turns, or while a request waited, as a rollback would rewrite it.

## The format

One JSON object per line, in the order the driver saw them:

- `t`: seconds since the process started.
- `dir`: `sent` (written to Claude Code's stdin), `recv` (read from its
  stdout), `note` (what the driver observed, such as which hooks ran or
  whether a file was created), or `exit` (the exit code, and `SIGKILL`
  when the driver killed it). `sent` `eof` marks stdin closing.
- `msg`: the message, unchanged apart from the edits below.

**Edited after recording:** the project path reads `/project`, the home
directory `/home/user`, the run's scope directory `/scope` and the
measuring scratch directory `/scratch`, including inside the
base64 scripts; the random token the D3 runs cited as a key absent
from the ledger reads `<citekey>`; in the
`initialize` response, `commands` keeps only each
name, and `models` and each agent's `model` are dropped.

## The transcripts

| File | Measures | What happens |
| --- | --- | --- |
| `two_turns.jsonl` | M1, M2 | A reply streamed in five pieces 0.6 s apart, 4 s idle, a second prompt, then stdin closed |
| `init_before_prompt.jsonl` | M2 | `initialize`, 5 s with no prompt, then one prompt: `system`/`init` waits for the prompt |
| `interrupt_stream.jsonl` | M3 | An `interrupt` after the second text delta, then a second prompt |
| `interrupt_approval.jsonl` | M3 | An `interrupt` while a `can_use_tool` request is pending, a late *allow* to it, then a second prompt that asks and runs |
| `resume_killed.jsonl` | M4 | One turn, then `SIGKILL` while idle |
| `resume_resumed.jsonl` | M4 | The same project restarted with `--resume`: the first turn's prompt reached the model |
| `resume_killed_pending.jsonl` | M4 | One turn, then a second killed with its approval pending |
| `resume_resumed_pending.jsonl` | M4 | Restarted with `--resume`: the first turn survived, the killed one did not |
| `settings_hook_untrusted.jsonl` | M5 | `--settings` ask hook beside the project's allow hook and gate, every tool type, a subagent's call; workspace untrusted |
| `settings_hook_trusted.jsonl` | M5 | The same, with the workspace trusted |
| `hook_exit2_raise.jsonl` | M6 | The ask hook raising: a read, `ls`, `touch` and `Write`, each blocked |
| `hook_exit2_deadline.jsonl` | M6 | The ask hook reaching its 5-second deadline: the same four calls, each blocked |
| `command_line_and_env.jsonl` | M7, M8 | A line with its own `CHITRAGUPTA_WRITE_SCOPE_FILE=` prefix, an `export`, a quoted line, and a subagent's line, each answered 3 s late |
| `subagent_edit.jsonl` | D1 | An `Agent` call whose subagent reads a draft and `Edit`s it; the subagent's results arrive after the parent's `result`, then a turn starts on its own |
| `stale_write.jsonl` | D2 | Two drafts read, then rewritten on disk between turns: a whole-file `Write` to one is refused, an `Edit` to the other applies; then the same with the rewrite while each request waits |
| `gate_hook_blocks.jsonl` | D3 | An `Edit` adding a citekey absent from the ledger: the gate hook blocks, and the stream shows only a successful tool result |
| `gate_hook_blocks_hook_events.jsonl` | D3 | The same with `--include-hook-events`: a `hook_response` carries the gate's block |

Re-record them when Claude Code's stream-json protocol may have changed,
following the plans' M1 to M8 and D1 to D3, and update the date, the version and
`docs/HARNESS.md`.
