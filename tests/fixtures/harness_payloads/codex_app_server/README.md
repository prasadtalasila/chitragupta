# Codex app-server transcripts

Recorded on 2026-12-02 with Codex 0.173.0 (`codex-cli 0.173.0`), for the
webapp agent session's Codex adapter.
They are the evidence for facts CX1 to CX8 in
[plans/1340-codex-adapter.md](../../../../plans/1340-codex-adapter.md),
whose results are in `docs/HARNESS.md`, "Approval channels and per-call
checks". S3's adapter tests convert them, and S3's fake Codex speaks the
protocol they record. The plan names Codex 0.172.0; the measured release
is the one installed on the day.

## How they were produced

Each run started, in a throwaway copy of `docs/examples/sample-project`
under `/tmp` with its own `HOME` and `CODEX_HOME`:

```text
codex app-server
```

The home's `config.toml` named a local stand-in model in
`model_providers` (`wire_api = "responses"`, an `env_key` holding a
dummy value), so no call reached a real model. The stand-in served the
Responses API: it streamed a fixed reply or tool call for each request,
chosen by a script encoded in the prompt between `PROBE` and `ENDPROBE`
(base64 JSON), and logged the tools it was offered and each tool output
it received. A driver wrote the JSON-RPC requests to stdin and answered
each server request. Neither script is committed.

Except where a file's row says otherwise, the home held the plan's
section B keys that Codex 0.173.0 accepts: `approvals_reviewer = "user"`,
`sandbox_mode = "danger-full-access"`, `web_search = "disabled"`,
`[shell_environment_policy] inherit = "all"` and `[features] view_image
= false`. Every thread started with `approvalPolicy: "untrusted"`,
`approvalsReviewer: "user"` and `sandbox: "danger-full-access"`.

A stub `chitragupta` package in the project root logged `sys.orig_argv`
and `CHITRAGUPTA_WRITE_SCOPE_FILE` when run with `python3 -m
chitragupta.draft`. Where a run needed one, the project's
`.codex/hooks.json` held one `PostToolUse` hook on `apply_patch`, a
stand-in that blocked every call, as the citation gate does.

## The format

One JSON object per line, in the order the driver saw them:

- `t`: seconds since the process started.
- `dir`: `sent` (written to Codex's stdin), `recv` (read from its
  stdout), `note` (what the driver observed, such as what the stub
  logged or whether a file was created), or `exit` (the exit code, and
  `SIGKILL` when the driver killed it). `sent` `eof` marks stdin
  closing.
- `msg`: the JSON-RPC message, unchanged apart from the edits below.
  Codex's own messages carry no `jsonrpc` member.

**Edited after recording:** the project path reads `/project`, the home
directory `/home/user` and the measuring scratch directory `/scratch`,
including inside the base64 scripts; every `model` value reads
`stand-in`; `remoteControl/status/changed` carries `host` for the
machine's name and a zero `installationId`.

## The transcripts

| File | Measures | What happens |
| --- | --- | --- |
| `two_turns.jsonl` | CX1 | A reply streamed in five pieces 0.6 s apart, 4 s idle, a second prompt, then stdin closed |
| `command_and_patch.jsonl` | CX2 | `cat`, `ls` with a relative `workdir`, `pwd` with an absolute one, then `apply_patch` adding, updating, moving and deleting a file, and one patch over two files; every request accepted |
| `patch_streaming.jsonl` | CX2 | A patch over two files streamed in eight pieces, with `[features] apply_patch_streaming_events = true` |
| `scope_env_only.jsonl` | CX3 | The scope variable in the process environment only; a quoted `python3 -m chitragupta.draft` line and one run through `sh -c` |
| `scope_config_only.jsonl` | CX3 | The same lines, the variable only in `thread/start`'s `config` as a dotted key |
| `scope_env_and_config.jsonl` | CX3 | Both, with different values |
| `scope_env_default_policy.jsonl` | CX3 | The process environment only, with no section B keys in the home |
| `interrupt_stream.jsonl` | CX4 | `turn/interrupt` after the second text delta, then a second prompt |
| `interrupt_approval.jsonl` | CX4 | `turn/interrupt` while a command request is pending, a late `accept` to it, then a second prompt that asks and runs |
| `resume_killed.jsonl` | CX5 | One turn, then `SIGKILL` while idle |
| `resume_resumed.jsonl` | CX5 | A new process on the same home, `thread/resume`, and a command that asks |
| `resume_killed_pending.jsonl` | CX5 | One turn, then a second killed with its approval pending |
| `resume_resumed_pending.jsonl` | CX5 | Resumed: both earlier prompts reached the model, the killed call did not run |
| `webapp_home.jsonl` | CX6 | A webapp home built as section B builds it, under a person's home that holds a command rule, an MCP server and `approvals_reviewer = "auto_review"`: `config/read`, `hooks/list`, a `tool_search` call, a command, a patch the trusted gate hook blocks; then `codex login --with-api-key` under the webapp home |
| `person_home.jsonl` | CX6 | The control: the person's home itself, where the MCP server's tools are found and the rule runs `touch` with no request |
| `subagent_v1.jsonl` | CX7 | The default subagent tools: `tool_search` finds `spawn_agent`, whose agent runs a command |
| `subagent_v2.jsonl` | CX7 | The same with `[features] multi_agent_v2 = true` |
| `decline.jsonl` | CX8 | A command and a patch over two files, each answered `decline` |
| `known_safe.jsonl` | CX9 | Recorded in S3 under the home `codex_home.py` builds: fifteen commands Codex could count as safe (`cat`, `ls`, `grep`, `head`, `sed -n`, `git status`, `pwd`, `echo`, `rg`, `wc`, `nl`, `find`, a file outside the project, `$CODEX_HOME`), each declined; the note lists whether each asked |
| `known_safe_code_mode.jsonl` | CX9 | The same with a model Codex drives through its code-mode `exec` tool, whose JavaScript calls `exec_command` five times |
| `tools_offered.jsonl` | S3 tripwire | Under the same home: the tools offered and what two `tool_search` calls revealed, one for subagents and one for goals, web search, images, MCP, sleep and plugins |
| `extras_off.jsonl` | S4 fixed keys | Under the home `codex_home.prepare` builds with every fixed key, the extras in `codex features list` that the webapp does not need included: `config/read` reports each as written, and a thread starts. No prompt is sent |
| `probe_asked.jsonl` | CX10 | Recorded on 2026-12-03 through `CodexAdapter.start()` itself, under the home `codex_home.prepare` builds: the probe's ephemeral thread, whose stand-in on a free port calls `ls`; Codex asks, the adapter declines, the turn completes and the session's own thread starts |
| `probe_unasked.jsonl` | CX10 | The control: the probe's thread parameters with `approvalPolicy: "on-request"`, where `ls` runs with no request |
| `project_layer_trusted.jsonl` | CX11 | A trusted git project whose `.codex/` holds an MCP server, a profile, a rule allowing `touch` and a hook: `config/read` with `includeLayers`, `hooks/list`, and a `touch` that runs with no request |
| `project_layer_untrusted.jsonl` | CX11 | The same project under the home this change builds, which writes `trust_level = "untrusted"`: no MCP server, no hook, and `touch` asks |
| `project_layer_auto_trust.jsonl` | CX11 | The same project with no trust decision in the home: `config/read` before and after `thread/start`, which trusts the project and loads its layer; `touch` runs with no request |
| `project_layer_keys.jsonl` | CX11 | A trusted project whose `.codex/config.toml` sets `sandbox_mode`, `shell_environment_policy.set`, a model provider and `notify`: `origins` names the project layer for the first two only |
| `terminal_stdin.jsonl` | Terminal input | Recorded 2026-12-26 under every fixed key but `unified_exec_tty`: `exec_command` with `tty` asks, then `write_stdin` types a line into it with no request, and the file holds the line. Some notifications are left out |
| `terminal_off.jsonl` | Terminal input | The same calls under every fixed key: `config/read` reports each as written, Codex refuses to open the terminal, and there is nothing to type into |

The three S3 transcripts were recorded on 2026-12-02 with the same
release and stand-in, the home built by `codex_home.prepare` (so with
`[features] goals = false`, `multi_agent_v2 = false` and
`remote_plugin = false`), and each thread started as the adapter starts
it, without the scope key. Codex chooses its tools by the model's slug:
`known_safe.jsonl` and `tools_offered.jsonl` named a slug of the family
the CX transcripts imply (`exec_command`, `apply_patch`, `tool_search`
offered), and `known_safe_code_mode.jsonl` a newer one that Codex
drives through `exec`; both read `stand-in` here.

Re-record them when Codex's app-server protocol may have changed,
following the plan's CX1 to CX8, and update the date, the version and
`docs/HARNESS.md`.
