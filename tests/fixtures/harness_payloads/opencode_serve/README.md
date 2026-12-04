# OpenCode serve transcripts

Recorded on 2026-12-02 with OpenCode 1.19.6 (`opencode --version`), for
the webapp agent session's OpenCode adapter
([issue 1341](https://github.com/prasadtalasila/chitragupta/issues/1341)).
They are the evidence for facts OC1 to OC10 in
[plans/1341-opencode-adapter.md](../../../../plans/1341-opencode-adapter.md),
whose results are in `docs/HARNESS.md`, "Approval channels and per-call
checks". S4's adapter tests convert them, and S4's fake OpenCode speaks
the protocol they record.

## How they were produced

Each run started, in a throwaway copy of `docs/examples/sample-project`
under `/tmp`, scaffolded by `chitragupta init --agent opencode` (an
option since removed) and committed to a new git repository:

```text
opencode serve --port 0 --hostname 127.0.0.1 --print-logs --log-level INFO
```

The process had its own `HOME`, and `XDG_CONFIG_HOME`, `XDG_DATA_HOME`
and `XDG_STATE_HOME` pointing into a webapp home under that `HOME`, as
the plan's section B builds it: `config/opencode/opencode.json` held the
section's fixed keys (`"permission": {"*": "ask", "webfetch": "deny",
"websearch": "deny", "question": "deny"}`, `share`, `autoshare`,
`autoupdate`, `snapshot`, `formatter`, `lsp`, `mcp`, `instructions`)
and named a local stand-in model as a `provider`
(`@ai-sdk/openai-compatible`, an `{env:...}` key holding a dummy
value), so no call reached a real model. The environment also held a
random `OPENCODE_SERVER_PASSWORD`, `OPENCODE_DISABLE_AUTOUPDATE=1` and
`OPENCODE_DISABLE_MODELS_FETCH=1`. Every outbound connection went
through a proxy that allowed only `registry.npmjs.org`; OpenCode also
tried `github.com` once, to download `ripgrep`, which the proxy refused
(a system `rg` was installed instead). A first start with no proxy at
all, not kept here, waited as long as `first_start.jsonl` does.

The stand-in served the chat completions API: it streamed a fixed reply
or tool call for each request, chosen by a script encoded in the latest
user message between `PROBE` and `ENDPROBE` (base64 JSON; a `task`
child's script is nested inside its parent's), and logged the tools it
was offered, the skills listed to it and each tool result it received.
A driver called the server's HTTP routes with basic auth, read
`GET /event`, and answered each `permission.asked` with `once`, except
where a row below says otherwise. Each session was created with the
plan's section C ruleset: `{"permission": "*", "pattern": "*",
"action": "ask"}`, every `deny` of `GET /config`, then `deny` for
`webfetch`, `websearch`, `question` and every tool id outside the known
set. None of the scripts is committed.

A stub `chitragupta` package in the project root logged `sys.orig_argv`,
the scope variable, whether `OPENCODE_SERVER_PASSWORD` was set and how
long it was, the XDG variables and `platformdirs`' directories, when run
with `python3 -m chitragupta.draft`. Where a row says so, a prototype of
the plan's webapp plugin (section G) sat in the home's
`config/opencode/plugins/`: its `shell.env` set the scope variable,
emptied the password and set the XDG variables to the empty string, and
its `tool.execute.before` ran a prototype hook under `python3 -P` that
imported `chitragupta` and denied `corpus sync` and writes under
`papers/`.

## The format

One JSON object per line, in the order the driver saw them:

- `t`: seconds since the process started.
- `dir`: `sent` (an HTTP request: `method`, `path` and `body`), `recv`
  (its response: `method`, `path`, `status` and `body`), `event` (one
  event from `GET /event`, unchanged), `stdout` (a line OpenCode
  printed), `note` (what the driver observed, such as what the stub or
  the stand-in logged or whether a file was created), or `exit` (the
  exit code, and `SIGKILL` when the driver killed it).
- `msg`: the request, response, event or note. `server.heartbeat`
  events were not kept.

**Edited after recording:** the project path reads `/project`, the
person's home directory `/home/user` and the measuring scratch
directory `/scratch`, including inside the base64 scripts; every model
identifier and the provider's name read `stand-in`; the key variable's
name reads `STAND_IN_KEY`; the dummy keys and each run's server password
read `<redacted>` (the password never appears: the shell printed only
whether it was empty); `projectID` reads forty zeros. Both
`cost_*.jsonl` files keep only their `stdout`, `note` and `exit`
records.

## The transcripts

| File | Measures | What happens |
| --- | --- | --- |
| `two_turns.jsonl` | OC1 | A reply streamed in five pieces 0.6 s apart, 4 s idle, then a second prompt calling `bash`, `read` and `edit` |
| `tools.jsonl` | OC2 | `bash` with a relative, an absolute and an outside `workdir`; `read` outside the project; `glob` and `grep` with and without `path`; `write` inside and outside; a `webfetch` call; `todowrite`; `skill` for an allowed and a denied skill; three identical `bash` calls in one reply (`doom_loop`) |
| `apply_patch.jsonl` | OC2 | The model named as a GPT model, so `apply_patch` is offered: one patch adding, updating, moving and deleting a file, then one over two files |
| `rules_no_session_ruleset.jsonl` | OC3 | The control: a project config with `bash: allow`, a custom tool `probe` and a local MCP server, and a session with no ruleset |
| `rules_session_ruleset.jsonl` | OC3 | The same project with section C's ruleset |
| `rules_mcp_denied.jsonl` | OC3 | The same, with `{"permission": "fake_*", "action": "deny"}` added for the MCP server |
| `scope_env_only.jsonl` | OC4 | The scope variable in the process environment only, no plugin: a quoted stub line, the shell's environment, `sh -c`, an `export` and a later stub line |
| `scope_shell_env_only.jsonl` | OC4 | The same lines, the variable only from the plugin's `shell.env` |
| `scope_env_and_shell_env.jsonl` | OC4 | Both, with different values |
| `interrupt_stream.jsonl` | OC5 | `POST /session/{id}/abort` after the second text delta, then a second prompt |
| `interrupt_approval.jsonl` | OC5 | Abort while a `bash` request is pending, `GET /permission`, a late `once` to it, then a second prompt |
| `interrupt_child.jsonl` | OC5 | Abort while a `task` child's `bash` request is pending, the same late reply, then a second prompt |
| `resume_killed.jsonl` | OC6 | One turn, then a second killed (`SIGKILL`) with its approval pending |
| `resume_resumed.jsonl` | OC6 | A new process on the same home: `GET /session/{id}`, `PATCH` with the ruleset, `GET /api/permission/saved`, and a prompt that asks |
| `always_reply.jsonl` | OC6 | Two `bash` calls answered `always`, then `GET /api/permission/saved`, then `SIGKILL` |
| `always_restarted.jsonl` | OC6 | A new process on the same home and session: the saved list and a `bash` call |
| `subagent.jsonl` | OC7 | A `task` child that runs the stub and an `edit`, with the plugin's `shell.env` |
| `subagent_config_allow.jsonl` | OC7 | The same with `bash: allow` in the project's config |
| `first_start.jsonl` | OC8 | A new home and a new project, with the plugin: when `/global/health` and `GET /config` answer |
| `second_start.jsonl` | OC8 | The same home and project again, and a turn |
| `offline_start.jsonl` | OC8 | A new home and project with every connection refused |
| `offline_second_start.jsonl` | OC8 | The same offline again, and a turn |
| `plugins.jsonl` | OC9 | Both plugins: an `edit` to a draft, which a stand-in for the project's gate blocks, then a `corpus sync` line and a write under `papers/`, which the webapp plugin refuses |
| `cost_without_plugin.jsonl` | OC9 | Twenty `bash` calls with no webapp plugin: the turn's duration |
| `cost_with_plugin.jsonl` | OC9 | The same with the plugin and its hook: the turn's duration and each hook's time |
| `auth_link.jsonl` | OC9 | `opencode auth login` under the webapp home, whose `auth.json` is a symbolic link to the person's |
| `port_first.jsonl` | OC10 | A server with `--port 0`, and its health with and without the password |
| `port_second.jsonl` | OC10 | A second server while the first holds 4096, and a wrong password |

Re-record them when OpenCode's server protocol may have changed,
following the plan's OC1 to OC10, and update the date, the version and
`docs/HARNESS.md`.
