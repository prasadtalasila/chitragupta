# 🛂 The approval model: what a coding agent may do in a chitragupta project

Status: **design, decided 2026-12-01; not yet implemented.** It is
built by the webapp agent session
([issue 1335](https://github.com/prasadtalasila/chitragupta/issues/1335)),
its draft grant
([issue 1339](https://github.com/prasadtalasila/chitragupta/issues/1339))
and the terminal adapters
([issue 1332](https://github.com/prasadtalasila/chitragupta/issues/1332)).
The tier table it reads is
[issue 1269](https://github.com/prasadtalasila/chitragupta/issues/1269)'s.

**Written for** anyone building or changing the webapp's agent session,
a harness adapter, or the policy in `chitragupta/core/`. **Assumed:**
[HARNESS.md](HARNESS.md) for how each harness is driven, including its
section "Approval channels and per-call checks", which holds the
measured facts this page relies on. **Not covered here:** the citation
gate, which checks what a draft *says*; this page is about what the
agent may *do*.

## ❗ The threat

The drafting skills read parsed PDF passages (`draft retrieve`, picks in
`outline.md`). That text is untrusted: a passage can tell the agent to
run a command, send data out, edit files, or record a sign-off. A person
picking a passage for its claim may never read all of it. The agent
cannot tell an instruction it was given from one it read.

## 🧭 The model in one paragraph

Every tool call the agent makes is checked **before it runs** by one
function in `chitragupta/core/`:
`decide(action, grants) → allow | deny | ask`, with a reason and the
text a person sees when asked. Reads in the read tier are allowed.
Everything else asks, unless a person has already granted it. A short
list is refused whatever anyone answers. The webapp and the terminal
call the same function. Only how *ask* reaches the person differs: a
card in the webapp, the harness's own prompt in the terminal.

## 🧱 The parts

### The action

`decide` takes a **neutral action**, never a shell string:
`kind` (`command`, `read` or `write`), `verb`, `mode`, `args` and
`paths`. Each harness adapter turns its harness's payload into one,
whether that is a `Bash` command line, an `Edit`, an `apply_patch` or a
`read`. A command line that is not a single plain chitragupta command
(a pipe, `&&`, `$(...)`, a redirect, an unknown program) becomes *ask*.
It is never parsed generously.

### The tiers

Issue 1269's table puts every command and mode in one tier, by reading
its code path, not its help text. The tier decides the default answer:

| Tier | What it covers | Default |
| --- | --- | --- |
| 1 Read | Writes nothing, or only a cache any run rebuilds (the retrieval indexes, `content/overlap/`) | **allow** |
| 2 Regenerable output | Writes only what a rerun rebuilds | **ask** |
| 3 Pipeline writers | `corpus sync`, `enrich` | **deny** |
| 4 Authored content | Every other write, and anything that fits no tier cleanly | **ask** |

A command missing from the table asks. It never fails silently, and it
is never allowed by default. A write outside `content/` asks, whatever
the tier: `draft dossier export`, for example, writes to the current
directory by default.

### The always-denied list

Refused whatever is clicked or granted:

- `corpus sync`, `enrich`, `install`, `init`, `webapp`;
- network access from the agent's shell;
- writes to `.bib`, `papers/`, the ledger, the `outline.md` generator,
  `.claude/`, `.codex/`, `.agents/` and `.opencode/` (which hold the
  hooks, plugins and skills: an edit there would make an attack
  persist).

A person runs these themselves, in a terminal or through a webapp
button.

### Grants

A grant is a person's answer to an *ask*, never something the agent can
give itself. Three scopes:

- **once**: this call only;
- **for this draft**: the drafting set for one draft. That is:
  - writes under `content/drafts/<slug>*` and `content/dossiers/<slug>/`;
  - every tier-2 output about that draft: `draft render`,
    `draft evidence`, `draft diff`, and the `review` aids' reports
    (`--write`, `agenda`, `agenda --baseline`, `digest`);
  - `draft references`, which rewrites the draft's References section;
  - `draft retrieve ... --log` for its dossier;
  - the `draft dossier` modes `init`, `mark-revision`, `stamp`,
    `sections --write` and `snapshot`;
  - `figure new`;
- **for this conversation**: this kind of call, until the conversation
  ends.

Grants live in the webapp's session and end with the conversation. The
first *for this draft* grant takes a `dossier snapshot`, and `draft gate`
runs after every edit to the draft, so a bad session can be rolled back
and a fabricated citekey fails where it can be seen.

In the terminal there is no card, so the grant is fixed: the drafting
set for any draft under `content/drafts/` and `content/dossiers/`.

### Sign-offs

`draft spec sign` and `draft unit accept` record that a *person*
approved an outline or accepted a chapter. They always ask, with their
own text: "This records that YOU approved outline `<slug>` at digest
`<d>`, signed as `<name>`. Approve only if you have read it." No grant
covers them.

## 🖥 How *ask* reaches the person

### In the webapp

The webapp drives the harness and answers every approval request
itself, calling `decide`:

- *allow* and *deny* are answered at once.
- *ask* shows a **card that blocks the Agent pane**. The turn waits
  with **no timeout**. A crash, an error or a closed tab counts as
  *deny*.
- The card shows the exact command or path, the draft it touches, why
  it asks ("first write to this draft", "outside the draft",
  "sign-off"), and the agent's last few lines.

How each harness is made to send every call to the webapp:

| | Every call reaches the webapp through | The webapp answers |
| --- | --- | --- |
| Claude Code | `--permission-prompt-tool stdio`, plus a `PreToolUse` hook with no logic that answers *ask* for every call, so that auto-allowed reads and saved allow rules are covered too | `can_use_tool`: `allow` or `deny` |
| Codex | `codex app-server` with `approvalPolicy: "untrusted"`, which asks for every command and patch | `accept` or `decline` |
| OpenCode | `opencode serve` with `"permission": "ask"` | `once` or `reject`, **never `always`**: OpenCode's `always` grants `chitragupta *` and overrides a configured deny |

### In the terminal

There is no webapp, so each harness's hook or plugin calls `decide`, and
*ask* becomes the harness's own prompt:

| | *deny* | *ask* | Sign-offs |
| --- | --- | --- | --- |
| Claude Code | `PreToolUse` hook; blocks in bypass mode too | the hook's *ask*: the prompt shows the reason, Yes or No | asks, with the sign-off text |
| Codex | trusted `preToolUse` hook; blocks with approvals off too | command rules generated from `core/` with `decision = "prompt"` and the reason as `justification` (a hook's *ask* is ignored) | asks, with the sign-off text |
| OpenCode | `tool.execute.before` plugin, by throwing | `"ask"` permission patterns | **refused** by the plugin, with "Sign-offs are yours to run: `<command>`": the prompt cannot show the sign-off text, and one "Allow always" would open every `chitragupta` command |

**Generated static deny rules are a second line in the terminal**, made
from the same `core/` data: a `permissions.deny` block for Claude Code,
`forbidden` rules for Codex, and `deny` patterns for OpenCode. They are
there because a terminal hook can fail open (next section).

## 🔒 Failing closed

- **An approval that never comes is a refusal.** No harness's approval
  channel runs a call on its own (measured, 200 seconds).
- **The adapters refuse on their own error.** A Claude Code or Codex
  hook that crashes or times out lets through any call the harness would
  have allowed anyway (measured). So each hook catches every exception,
  keeps an internal deadline shorter than its configured timeout, and
  answers *deny* on either. An OpenCode plugin that throws blocks the
  call.
- **The policy module stays light.** A hook pays its imports on every
  call: about 47 ms with `chitragupta.core.config`, and four times that
  for a whole layer. The policy module imports neither a layer nor the
  ledger.

## ⚠ What a malicious passage can still do

| It can | Because |
| --- | --- |
| Make the agent *ask* for something harmful | Asking is free; the person must read the card |
| Get a tired "yes" | Approval fatigue; grants are narrow, and the always-denied list holds whatever is clicked |
| Write misleading prose into a granted draft | Only a person reading the draft catches it; the gate catches only a fabricated citekey |
| Read anything in the read tier | Reads are allowed by design |

It cannot run `corpus sync` or `enrich`, reach the network from the
agent's shell, edit `.bib`, `papers/` or the hooks and skills, write
outside a granted draft without a card, or record a sign-off without a
person answering one.

## 🔭 Later: a chitragupta-only tool

The next step, with
[issue 901](https://github.com/prasadtalasila/chitragupta/issues/901)'s
MCP server, is an agent with no shell and no file tools, only
chitragupta's own: `run(verb, args)`, `write_draft(path, text)`. Its
arguments arrive structured, so nothing has to be parsed. Three rules
keep that move to one new adapter, with `core/` unchanged: `decide`
takes neutral actions, shell parsing stays in the adapters, and grants
and card text belong to `core/`.

## 🚫 Designs turned down

- **A fixed allowlist set when the agent starts** (`--allowedTools`). It
  cannot follow a session that reads, then initialises a dossier, then
  drafts, then reviews. Each widening would mean a restart.
- **A separate draft session.** A second conversation loses the first's
  context. It is replaced by the *for this draft* grant.
- **Static permission rules alone, generated per harness.** Bypass mode
  ignores them, OpenCode's "Allow always" overrides them, and each
  harness's rule syntax would have to express path scopes. They stay
  only as the terminal's second line.
- **Blocking sign-offs outright.** Allowed through a card instead
  (owner, 2026-12-01). The card text says what is recorded, and no
  grant covers it.
- **Building the chitragupta-only tool now.** It would hold up the
  webapp, require every skill to be rewritten and re-benched, and still
  need each harness's own tools denied through the same path.
