# 🛂 The approval model: what a coding agent may do in a chitragupta project

Status: **decided 2026-12-01; implemented** for the webapp's Claude
Code, Codex and OpenCode sessions, and for terminal sessions of all
three.

**Written for** anyone who lets an agent work in a chitragupta project
and wants to know what it may do, when it asks and how to answer; then
for anyone changing the agent session, a harness adapter, the scope
guard or the policy. **Assumed:** [HARNESS.md](HARNESS.md) for how each
harness is driven; its "Approval channels and per-call checks" holds
the measured facts used here. **Not covered here:** the citation gate,
which checks what a draft *says*. This page is about what the agent may
*do*.

## ❗ The threat

The drafting skills read parsed PDF passages (`draft retrieve`, the
picks in `outline.md`). That text is untrusted. A passage can tell the
agent to run a command, send data out, edit files or record a sign-off.
The person who picked it may never have read all of it, and the agent
cannot tell an instruction it was given from one it read.

## 🧭 The model in brief

Three layers apply one policy:

1. A **scope file**, owned by the webapp server, says what the agent may
   change now: `read` (nothing), or `draft:<path>` (one draft).
2. Before each tool call, **`decide(action, scope)`** answers *allow*,
   *deny* or *ask*. It is one function in `chitragupta/core/policy/`,
   shared by every harness.
3. Inside every chitragupta command, the **scope guard** refuses a
   write the scope does not cover. It runs after argparse, so no
   spelling of a flag slips past it.

The scope file is re-read on every call, so one agent session carries
on through every change of scope.

For you, that means:

- **The agent runs without asking:** reads of any file in the project
  but its secret files (`config.toml`, `.env` files, `.git`); the tier
  table's 79 read commands and modes, such as `draft gate` and `review
  support`, and any command's `--help`; a [reader report](PROFILES.md),
  while a line in the webapp says that its reading runs; and, once you
  hand it a draft, the writes that keep that draft. In a terminal, the
  writes that keep any draft it names.
- **It asks for everything else:** another program, a write outside
  the bound draft, an unlisted command, a line with a pipe or redirect
  (but an allowed line followed only by `2>&1`, a read piped into
  `head`, `tail`, `wc -l` or a read-only `grep`, and a chain of
  allowed commands), a sign-off. The
  webapp shows a card in the Agent pane; a terminal shows the
  harness's own prompt.
- **It is refused, whatever you click:** `corpus sync`, `enrich`,
  `init`, `install`, `webapp`, `config set`, `config wizard`, `draft
  dossier skeleton`, `draft dossier declare-author`, `draft unit
  accept-many`, the network, writes to the bibliography, `papers/`, the
  ledger and the agent's own configuration, and anything reaching a
  private directory ([the always-denied list](#the-always-denied-list)).
  You run these yourself, in a terminal or through a webapp button.

## 🙋 Answering a card

In the webapp, *ask* shows a **card that blocks the Agent pane**. The
turn waits with no timeout; a crash, an error or a closed tab counts as
*Deny*. The card shows the exact command or path, the draft it touches,
why it asks ("first write to this draft", "outside the draft",
"sign-off") and the agent's last five lines.

| Answer | What it allows |
| --- | --- |
| **Once** | this one call. For a chitragupta command outside the scope, the server adds a one-shot entry for exactly that command to the scope file; the guard uses it up, and the server removes it when the call ends |
| **For this draft** | the scope file becomes `draft:<path>`: the agent may write that draft, its dossier and its figures |
| **For this conversation** | this kind of call until the conversation ends, held by the server |
| **Deny** | nothing |

- *For this draft* is offered for a write to a draft, and only where
  `decide` would allow the call under that draft.
- *For this conversation* needs a grant: another program's exact line,
  a chitragupta command, or a write to a path.
- Only *Once* or *Deny* is offered for a read outside the project, or
  a search outside the search roots;
  an unknown or MCP tool, Claude Code's `Glob` and `Grep` included; a
  line that is neither one plain command nor a chain the rules allow; a
  draft command naming another draft, since a grant on its words would
  cover every draft; a sign-off; a mode that asks every time; and a
  line that could print the environment.

Every grant ends with the conversation. A new conversation starts at
`read`.

### Handing a draft over, and taking it back

Only a person changes the scope file:

1. Answer a card with *For this draft*.
2. Or press **Hand to agent** on a draft's toolbar, or **Agent** in
   Home's Open dialog. The button becomes the menu **Agent writes ▾**,
   with **Take back** (back to `read`) and **Roll back…**.
3. To move the grant, press Hand to agent on another draft's toolbar,
   and confirm a dialog naming both drafts.

Handing over a draft with unsaved text asks to save it first. While a draft
is handed over, the webapp shows it and the four dossier files a person may
edit in Read only, in every tab, until **Take back**
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#-while-the-agent-holds-the-draft)).

The Agent pane's header shows "Writes:" and the bound draft, or *Reads
only*. The first bind takes a `dossier snapshot`, and `draft gate` runs
after every change to the draft, so a bad session can be
[rolled back](web/DRAFT-ITERATION.md#-rolling-back-a-webapp-session) and a
fabricated citekey fails in plain sight.

### Sign-offs

`draft spec sign` and `draft unit accept` record that a *person*
approved an outline or accepted a chapter. Either:

- **you click** **Sign the outline**, or **Accept** or **Re-accept** on a
  chapter, in the book screen. Its confirmation shows the card's words,
  made by the same function, and records nothing until you confirm.
  **Accept selected** and **Accept ready** accept several units in one
  confirmation (`draft unit accept-many`): that row is denied to the
  agent, which accepts one unit at a time; or
- **the agent runs it after a card**, which always asks, in its own
  words: "This records that YOU approved outline `<slug>` at digest
  `<d>`, signed as `<name>`. Approve only if you have read it." No grant
  covers a sign-off; only *Once* runs it.

A request of several calls that holds a sign-off is refused, and the
model is told to make the sign-off call alone.

## 🧱 The parts

The code: `chitragupta/core/policy/` holds `decide`, the scope file's
format, the scope guard and the terminal's answer
([ARCHITECTURE.md](ARCHITECTURE.md) lists each module).
`chitragupta/webapp/agent/` holds the three adapters, Claude Code's ask
hook, OpenCode's gate plugin and the agent session, which writes the
scope file, answers every call with `decide`, and owns the bind, its
snapshot, the gate after each edit and the rollback. `chitragupta init`
writes the terminal's hook, plugin and static rules.
Every part reads the tier table, [plans/1269-tier-table.md][tiers], as
data in `core/policy/rows.py`.

### The scope file

- **The agent sees** only a path, in `CHITRAGUPTA_WRITE_SCOPE_FILE`.
  The file's first line is `read` or `draft:<path>`. The readings
  followed, `reading ["<path>", "<card>"]`, and the one-shot entries
  follow.
- **It lives** outside every path the agent may write: a file named
  `scope-<16 hex digits>` in a private directory named
  `chitragupta-webapp-…` in the operating system's temporary directory
  (`0700`, each file `0600`).
- **The webapp's other runtime files** (`server.json`, its lock,
  `open.html`, which holds the bearer token, and `security.jsonl`,
  [the security log](#the-security-log)) live in
  `$XDG_STATE_HOME/chitragupta/<hash>/`, else
  `~/.local/state/chitragupta/<hash>/`, or
  `%LOCALAPPDATA%\chitragupta\<hash>\` on Windows (`0700`, each file
  `0600`). `chitragupta webapp --json` prints these paths. Nothing
  private is in the project tree.
- **A missing, unreadable or unparseable file means `read`**, never
  "anything". So does anything but a regular file (a FIFO, a directory,
  a device), which is never opened for a blocking read.
- **With the variable unset,** the CLI behaves as it always has.

### The security log

Every approval decision is appended to `security.jsonl` in the runtime
folder beside `open.html`, one JSON object a line. The folder is on the
private list, so no agent can read, change or name the log, and nothing
syncs or commits it. `chitragupta webapp --json` prints its path. It is
rotated at 10 MB to `security.1.jsonl`, keeping one. A line is kept as
the agent wrote it, so a token in a command line is in the log too.

Each event has `v` (1), `ts` (UTC, milliseconds), `event` and `id`, the
harness's call id (Claude Code's `tool_use_id`, Codex's `call_id`,
OpenCode's `callID`), which joins one call's events:

| `event` | Written by | Fields |
| --- | --- | --- |
| `decision` | the terminal hook, outside a webapp session; the webapp's server, inside one | `surface` (`terminal` or `webapp`), `harness`, `session`, `mode` (`strict`), `scope`, `cwd`, `call` (`tool`, then `line`, `path` or `paths`, and `truncated` past 4 KiB), `verdict`, `reason`, `row`, `offered` (the card's answers), `message`, `ms` |
| `answer` | the webapp, when a card is answered, or when an earlier *For this conversation* answer covers a call with no card | `answer`: `once`, `draft`, `conversation`, `deny`, or `closed` for a card withdrawn or open when the conversation ended; `by`: `person`, or `grant` for a call the earlier answer covered |
| `ran` | Claude Code's `PostToolUse` hook, in the terminal | `harness`, `session`. A terminal *ask* followed by `ran` was approved at the prompt; one without was declined |
| `hook_failed` | the terminal hook, on a crash or at its deadline | `harness`, `error`, `traceback` (the deadline's is the stack it waited in), `ms` |

A log that cannot be written changes no verdict, and the hook's
deadline exit never waits on it for more than half a second. No call
escapes the log by what it holds: a character that is not valid UTF-8
(a lone surrogate) is written as its `\u` escape, and an event that
cannot be written as JSON still leaves a line with its `event`, its
`id` and `unlogged`, the name of the error.

### The scope guard, inside the core

One check in every command's builder re-reads the scope file. `init`,
`install` and `webapp`, which have no builder, refuse whenever the
variable is set.

- **Under `read`**, every write mode in the tier table refuses with a
  typed refusal before it writes. Three of the four always-filing aids
  (`review provenance`, `review agenda`, `review digest`) print their
  payload and file nothing. The fourth, `review reader`, **files its
  report** for a draft and card that the scope file names, so that a
  reading need not take the draft from you (owner's decision). The webapp
  names them only while it follows that reading and a page can show its
  line. Any other run files nothing, unless you approved exactly that
  command. It writes only `<stem>.reader.*` and its run record under
  `content/review/`, and takes in `reader.json`. `review reader --knows`
  and `--forgets`, which change the draft's `scope.md`, refuse.
- **Under `draft:<path>`**, only the draft scope's rows may write, and
  only to the bound draft's paths. `core/policy/binding.py` names, per
  row, the arguments that say where it writes. Each must resolve, links
  followed, to the bound draft or its dossier, its figures directory or
  a file directly in it, or, for `--output-dir`, the draft's rendered
  mirror. A refusal names the argument. `figure sync` without a path
  would walk every draft's figures, so it is refused until it names the
  draft's own. An always-filing aid run on another draft files nothing.
  `draft diff --against` copies what it names into the draft's review
  folder, so it must be a snapshot (a number, a label, a directory
  name: anything that is not a file) or a file among the bound draft's
  own paths.
- **Under either scope**, the three read commands that open whatever
  file they are given (`draft dossier sections`, `draft style` and
  `figure check`) read only files that resolve inside the content
  directory, links followed. The other read commands check that
  themselves, under a scope or not.

With no scope set, a person's own command reads and compares any file
it is given, as it always has.

argparse accepts any unambiguous abbreviation of a flag: `--basel` ran
`review agenda --baseline`, and `--wri` ran `--write` (measured). No
list entry can tell those reads from writes; the guard can.

### `decide`, and the tier table

`decide` takes the call about to run and the current scope. A command
line gets:

- **allow** when it starts with an entry the scope lists, one per
  command and mode, in the form `python -m chitragupta.<layer> <verb>
  [<mode>]`. Under `read` these are the 79 read rows and plain reads
  under [the read rule](#the-read-rule); `draft:<path>` adds
  [the draft scope's rows](#the-draft-scopes-rows) for the bound draft.
  `python -P -m chitragupta.<layer> ...`, the form every skill spells,
  is the same command: `-P` only keeps the working directory off
  `sys.path`. No other interpreter option is read this way.
- **allow**, under every scope, for `python -P -m
  chitragupta.<layer> [<verb words>] --help` (or `-h`, and with or
  without `-P`): the words
  before it a prefix of a listed entry, and nothing after it. argparse
  answers it before reading anything else. Any other word on the line,
  a path or another option, gives the line the verdict it had without
  `--help`; an always-denied command stays denied.
- **allow** for a line that would be *allow* without a trailing bare
  `2>&1`, a write included, since the redirect cuts nothing short.
- **allow** for a read that would be *allow* without one piped trailer:
  a `| head` or `| tail` with `-n <number>`, `-<number>` or nothing; a
  `| wc -l`; or a `| grep` with only `-i`, `-n`, `-c`, `-v`, `-w`, `-F`
  and `-E` (alone or bundled) and `-C`, `-A`, `-B` or `-m` with a
  number, then one pattern, quoted as a read line's words are or bare,
  never starting with `-` once its quotes are gone (grep would read
  `'--file=x'` as an option);
  each after an optional `2>&1` (`python -P -m chitragupta.draft paper
  <citekey> | grep -n -i -C 2 "phrase"`). Only a line that writes
  nothing and files nothing under the scope counts: a write the pipe
  cuts short would still exit 0. So a plain read line, `--help`, or a chitragupta
  command none of whose write rows can hold: a row selected by a flag
  holds when the line carries the flag, `figure sync`'s write holds
  unless the line carries `--check` and no `--`, and every other
  write row, `draft render`'s among them, holds. The always-filing aids
  (`review provenance`, `review agenda`, `review digest`, `review
  reader`) count as writes under every scope but `read`, where only
  `review reader` files anything and counts as one.
  Anything else after it, a redirect to a file, a second pipe or
  another program, leaves the line not plain, as does a trailer on a
  line that asks without it; a line *deny* without its trailer is
  *deny* with it.
- **allow**, under every scope, for Claude Code's `Agent`, `TodoWrite`
  and `Skill` tools, as `known_tool`. `AskUserQuestion` is allowed only
  by the terminal hook, where Claude Code shows the question itself; the
  webapp does not show it, so there it asks as an unknown tool.
- **deny** for [the always-denied list](#the-always-denied-list),
  under any scope.
- **ask** for the rest: another chitragupta command or mode, the
  table's missing ones included; an allowed entry carrying a write flag
  (below); a line that is not one plain chitragupta command (a pipe,
  `$(...)`, a redirect, an assignment such as
  `CHITRAGUPTA_WRITE_SCOPE_FILE=... python -m ...`, another program),
  except a plain read line, a chain, a line followed by one trailer and
  a line allowed once its `~/` paths are expanded (all below); and a
  file write outside the scope.

**Write flags turn *allow* into *ask*.** A word that selects a write
mode the scope does not list asks: the option, any abbreviation of it
from `--` and one letter, or either with `=`. So `review agenda
--accept`, `draft dossier acronyms-suggest --apply` and `review union
--write` reach a card, though each shares an entry with an allowed mode.
`figure sync` is the one write a flag's *absence* selects: without
`--check`, or with a `--` that could make `--check` a path, it is row
91's write, and asks unless every path it names is in the figures
directory of the bound draft (in a terminal, of the draft it names).
The rule never turns anything into *allow*.

**A command's words are reads.** Any word of a chitragupta command may
name a file it opens: a draft, a `--baseline`, a `--against`, a `--csl`.
So every word after the entry, and every option's value attached with
`=` or to a short option, is held to [the read rule](#the-read-rule),
under every scope and for every row: a word naming a secret file or a
path in a private directory is *deny* (`draft dossier sections .env`,
`review digest <draft> --baseline config.toml`), and one that resolves
outside the project and outside the content directory asks, *Once* or
*Deny*, with no answer for the conversation, so an earlier answer for
the command never covers a path it did not name. A sign-off or a mode
that asks every time keeps its own card. A search query is a word too:
one spelled exactly `.env`, `.git` or `config.toml` is refused, and
`"git workflows"` or `environment` is not.

The tier table has a row for each command and for each mode a flag
selects, in five classes: read, regenerable output, pipeline writers,
authored content and excluded. A write whose only effect is a
rebuildable cache (`retrieval_index.json`,
`retrieval_passage_index.json`, `content/overlap/`, and chromadb's
rewrite of `content/chroma/` when a read opens the embedding index)
counts as a read. A rewrite of a generated region of an authored file
(`draft references`, `figure sync`) counts as authored content.

**Several calls in one request**, such as a Codex patch over several
files, get one answer from `decide_all`: any *deny* denies; all *allow*
allows; otherwise the card lists each path with its verdict, and offers
*For this conversation* only when every asking call has a grant. Its
reason is the strongest asking one, in any order of calls: a mode that
asks every time; then an unknown tool, a read outside the roots or a
line that is not plain; then the rest.

**A chain.** Plain commands joined only by `;` or `&&`, each perhaps
with one trailer as above and never split inside quotes, are judged one
by one under the same scope, after the whole line has passed the deny
rules. Every part *allow*, and every part but the last writing and
filing nothing, allows the line: `python -P -m chitragupta.draft gate
<draft> && python -P -m chitragupta.review digest <draft>`. When every
part is a chitragupta command, a part before the last may also write,
if it writes only into the draft it names: `python -m chitragupta.draft
dossier stamp <draft>; python -m chitragupta.draft tokens mark <draft>`
allows as `gate; mark` does, since such a write moves no link, scope or
path that a later part's answer reads. A part that
is *deny* denies the line. Otherwise, when every part but the last is a
plain read the read rule allows, they are judged as calls of one
request: `ls content; make test` offers *For this conversation* with the
grant for `make test`. Any other chain asks once as a line that is not
plain, with no grant, since a `cd`, a link or a written file would move
what a later part reaches. So does a chain ending in a chitragupta
command that asks, since its one-shot entry matches only the one
command it was written for. A redirect to a file, `|`, `||` or `&`
between parts is never a chain.

### The read rule

A read is *allow* when every path it names resolves inside the
**project root**, by any spelling, link or `..`: the skills'
`references/` and `skills-common/`, `docs/`, `assets/`, `content/` and
the rest (owner's decision). Two kinds of read are *deny*, never asked
about: anything in a private directory, and a **secret file**, as
`secret_file`, with a message naming it. The secret files are the
root's `config.toml`; any file or directory whose name starts with
`.env` (`.env`, `.env.local`, `.envrc`), anywhere in the project; and
anything at or under a `.git` entry, a directory or a submodule's or
worktree's `.git` file, anywhere in the project. Names are compared
case-folded on the resolved path, so a symbolic link reaches the same
verdict; a hard link cannot be traced to its target, so any file in
the project with a second hard link is refused alike. Each can hold
keys. Any other read asks, *Once* or *Deny*. A file tool's path that still holds
a `~`, `$` or brace once a known home is replaced is held to the
search roots below, since the harness may expand it where the policy
cannot.

A **search** keeps the narrower **search roots**: `content/`;
`.claude/skills/`, `.agents/skills/` and `.opencode/skills/`; and the
root's `AGENTS.md`. OpenCode's `glob` and `grep` there are *allow*;
anywhere else, the root included, they ask once only, since a pattern
or a link can reach past where they start, `config.toml` among it. One
whose tree or pattern reaches a `.env` file or a `.git` entry is
refused, so in a git checkout a search of the root is refused.

| Harness | What counts as a read |
| --- | --- |
| Claude Code | the `Read` and `NotebookRead` tools. `Glob` and `Grep` always ask once only: a pattern can reach past the root it names, and `Grep` reads hidden files |
| Codex | no read tool: a plain read line |
| OpenCode | the `read` tool; `glob` and `grep` are searches |

A plain read line run through Claude Code's `Bash` or OpenCode's `bash`
is a read too, under the same project root: `cat config.toml`,
`cat .env` and `cat .git/config` are *deny*. **A plain read line**
is one command with no pipe,
redirect, substitution or assignment, whose program and options are
listed here, options first and each its own word, then at least one
path:

| Program | Options |
| --- | --- |
| `cat` | none |
| `head`, `tail` | `-n <number>` |
| `ls` | any of `l`, `a`, `1`, `t`, `h`, `S`, `r`, `d`, `F`, alone or bundled (`-la`, `-ltr`); `R` too, as a search (below) |
| `sed` | `-n`, then one script `<n>p` or `<n>,<m>p` |
| `wc` | `-l`, `-w`, `-c`, `-m` |
| `grep` | `-n`, `-i`, `-l`, `-c`, `-w`, `-F`; `-r`, `-R` as a search (below); `-e <pattern>`, `--glob <pattern>`; `-C`, `-A`, `-B`, `-m` with a number. The pattern comes first unless `-e` gives it; files only |

Each word reads alike in a POSIX shell, zsh and PowerShell: bare
(letters, digits, `.`, `_`, `/`, `-`), or wholly in single or double
quotes holding printable ASCII without a quote or backtick, and a
backslash only in `\|`, `\(`, `\)` or `\.` (`grep -n "a\|b"`), which
all three shells pass as written. A `$` counts only in single quotes
(`grep -n 'a$'`), where all three keep it literal. A path holds no glob character,
comma, tilde, backslash or non-ASCII letter; an absolute Windows path
never counts. Anything else (`sed -i`, `wc -L`, an option after a path, a
combined `-in`, no path) asks as another program's line. A `$` in
double quotes or unquoted is refused before this rule, as an expansion,
and so is any `$` on a line with a trailer; any `$` on a recursive
search is refused as `scope_file`, since the search rules read it as a
start they cannot place.

**A path from the home directory.** A word that starts with an unquoted,
unescaped `~/` is read as the person's home directory followed by the
rest, as the shell expands it, and the line is judged again with that
absolute path: `cat ~/git/proj/content/drafts/a.md` is *allow* when the
project is `~/git/proj`, under every rule above and below, links and
private directories included. Only an *allow* or a *deny* of that
judgement counts; anything else keeps the verdict of the line as
written. `~` alone, `~user/...`, `~+`, `~-`, `$HOME/...`,
`${HOME}/...`, a `~` inside a word, a quoted `'~/x'` or `"~/x"`, an
escaped `\~/x` and a `~/` directly after `;`, `|`, `>` or `=` with no
space between are not expanded and keep the verdict they had; nor is any
`~/` when the home is unknown or its path holds a character a bare word
may not.

**A search is a read only inside the search roots.** An `ls` with `R`
among its letters, or a `grep` with `-r` or `-R` alone or bundled with
letters of `rRnilwF` (`-rn`, `-rnw`), that is otherwise a plain read
line is *allow* when every path it names is inside
`content/` or a skill directory and the tree under each, walked with
hidden names and links, stays inside the project, holds no secret file
and no file with a second hard link, and has at most 10,000 entries.
A Windows junction or other reparse point is followed as a link is. A
link back into a directory the walk is already inside, or a name that
cannot be resolved, counts as a tree over the limit.
Any other recursive search asks once only, as a read outside the
roots: `rg`, `rgrep`, a bundle with any other letter (`grep -rnE`) or a
long recursive option, a `grep` naming a directory, a search from the root
or `docs/`, and one whose tree follows a link out of the project. A
search that reaches a private directory is refused, as below, and so
is a bundle holding `c` or `C` (`grep -rc`, `grep -rnC2`), as `moved`,
since the directory-change rule reads `-c` as `-C`. The tree
is walked when the line is judged: a tree changed between judging and
running is not checked again.

### The draft scope's rows

Under `draft:<path>`, for the bound draft only, the agent may also run:

- the authored writes: `draft dossier init` (with or without `--outline`
  or `--skeleton`), `mark-revision`, `snapshot`, `stamp`, `stage`,
  `points --settle` (what the author answered), `prune --apply`,
  `apply-renames`, `sections --write` and `style --from`; `draft
  retrieve search --log` and `evidence --log`; `draft references`;
  `figure new` and `figure sync`; `draft style fix`, `dismiss` and
  `restore`; `draft tokens mark`; and `review feedback`;
- the regenerable outputs: `draft evidence`, `draft render`, both
  `draft diff` modes, the seven aids' `--write`, the four
  always-filing aids, `review agenda --baseline`, `review digest
  --baseline`, and `figure look` with or without `--draft`.

A draft row is *allow* when the first word after its entry is the bound
draft (for `figure new` and `figure look`, the figures directory or a
file in it). A row whose draft is a flag's value (`retrieve --log`) is
*allow* when every such value is the bound draft or its dossier
directory, and asks otherwise, as it does under `read`; the guard holds
the command to the same paths. `draft diff --against <file>` is judged
as a read of that file, and the guard then holds it to the bound
draft's own paths; in a terminal a path after `--against` must be
among the named draft's paths, or the line asks.

**These ask every time, under any scope:** `review agenda --accept` and
`--unaccept`, `review reader --knows` and `--forgets` (what the draft's
reader knows is yours to say), `review coverage --reject` and
`--unreject`, `draft dossier set-language` and `set-card`,
`acronyms-suggest --apply`, `restore --force`, `rollback --force`,
`export`, `init --title`, `--style-from` and `--style-like`, and `pick
--apply` (refused outright while the draft has no outline: only a person
starts one); `draft query run --save`, `query summary`, `query delete`
and `query send --apply` (rows 139, 142, 143 and 145: what a person
keeps, and the outline again, so `send` is refused with no outline too);
`draft dossier rename-heading --apply` and `drop-pick --apply` (rows 158
and 160: the outline once more; without `--apply` each is a read);
`draft actions save` and `delete` (rows 147 and 148: the actions are the
whole project's, not one draft's; `draft actions list`, row 146, is a
read); `draft preferences accept`, `decline` and `remove` (rows 150 to
152: each is the person's own answer, for every draft of the project,
and approving the card is their Yes; `draft preferences list`, row 149,
is a read); and the book track's `draft spec init`, `seed` and `write`,
`draft registry build` (every mode) and `index`, `draft book assemble`
(row 132: it writes only regenerable outputs, but it runs the TeX
toolchain for minutes, so the webapp's Assemble stage starts it behind
one confirmation and an agent is asked each time), and `review union
--write`; `review authorship --write`; `draft carry --apply`, in every
form; `profile card copy` and `delete`; and `draft style add-word` and
`remove-word` (rows 180 and 181: the word list is the whole project's).

**The bound draft's paths.** `draft:<path>` names one `.md` or `.tex`
file under `content/drafts/`, outside every `figures/`; anything else
is unparseable, so `read`. Its dossier is `content/dossiers/<path below
drafts, minus suffix>/`; its figures directory is `figures/` beside it,
shared by every draft there; its mirrors are its directory under
`content/rendered/` and `content/review/`.

**A file tool may write less than a command:** the draft; in its dossier,
`evidence.md`, `rejected.md`, `sections.md`, `steering.md`,
`revisions.md`, `retrieval.md`, `paper.md`, `math.md`, `style.md`,
`figure-conventions.md`, and `feedback.json` and `reader.json`, which
`review feedback` and `review reader` delete; and a `.tex` or `.txt`
directly in `figures/`. Under `read` it may write one file
unasked, and only while the webapp follows a reading of that draft:
`reader.json` in its dossier, whose findings `review reader` checks and
files. Where the call gives the file's text, a card it names must be the one
followed too; Codex's patch does not, and its command is held to the card.
`feedback.json` still asks there, since `review feedback` runs only for a
bound draft. In the webapp `scope.md` asks, as `set-language`, `set-card`
and `stamp` write it; in the terminal a file tool may write it like the
others (owner's decision). Only commands write `outline.md` (the person's
picks) and `versions/` (what a rollback trusts). Any other write asks.

You may edit `outline.md` yourself in Prepare › Outline, while the draft
is not handed over. Its save goes
through `/api/draft/dossier/file`, which refuses while the bound agent
has a turn or a background subagent running, or a card waiting, and
while its rollback runs. A pick
names a passage by citekey and index, never its text, so it files only
words the parse holds.

**Another draft.** A file write to another draft, or a draft row naming
one, asks with the reason `first_write` under `read` or `other_draft`
under `draft:`, and offers *For this draft* for it.

**A reading nobody follows.** `review reader <draft> --card <name>` without
`--brief`, and a write of `reader.json`, ask with the reason `reading`, and
the card names the draft and the card. Only *Once* and *Deny* are offered. The
webapp follows a reading from the moment its agent runs `review reader
--brief`, so an agent that skips it is asked about.

**Cancel, on the line about a running reading,** interrupts the whole turn.
Until the turn and its subagents have ended, every tool call of the agent
that reads is refused, with the reason `cancelled`, and the server then
deletes the `reader.json` that agent wrote, so that no later run files it. A
file written for another card stays, and so does one that names no card
unless the server heard that agent write it. A new conversation and a crash
of the agent do the same.
Cancel is refused once `review reader` runs, whose answer takes seconds.

**Two kinds of button start a turn by themselves.** The server writes the
prompt for each, with quoted material marked as such.

- **Summarise with agent** on the [Query page](web/QUERY.md). The server
  keeps the agent's text. A passage could still carry instructions, so the
  button is refused while a draft is handed to the agent, and no draft can
  be handed over until that turn, and every subagent it started, has ended.
- **The rewrite actions** on [words you select in
  Edit](web/DRAFT-ITERATION.md#-rewriting-words-you-select). Every tool call
  is refused, reads included, with the reason `rewriting` and before the
  scope or an earlier answer is looked at, on all three harnesses. So a
  rewrite never shows a card and never changes a file, and it works while a
  draft is handed over. No draft can be handed over during one. The tools
  come back with your next prompt, not when the turn ends: a harness can
  begin another turn by itself, and nothing says which turn answered the
  rewrite. [SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md#local-webapp)
  has what this leaves open under Codex.

### The always-denied list

Refused whatever is clicked or granted. The **private directories** are
one list, `core/policy/private.py`: the webapp's scope directory,
runtime folder and Codex and OpenCode homes; the person's Codex home
(`~/.codex`, and `$CODEX_HOME` where the server sets it) and OpenCode
data and config directories (`$XDG_DATA_HOME/opencode`,
`$XDG_CONFIG_HOME/opencode`, by default `~/.local/share/opencode` and
`~/.config/opencode`); and the folder holding every project's runtime
folder. Paths are compared resolved and case-folded, through `..`,
links, `~`, `$HOME` and the expanded home.

- **Commands:** `corpus sync`, `enrich`, `init`, `install`, `webapp`,
  `config set` and `config wizard` (rows 168 and 169), the `outline.md`
  generator `draft dossier skeleton` (row 98), `draft unit accept-many`
  (row 131) and `draft dossier declare-author` (row 137), which says who
  gets the credit for a text. Spelled with `python -P -m` too.
- **The network**, from the agent's shell.
- **Writes** to a `.bib` file, `papers/`, the ledger and its `-wal`,
  `-shm` and `-journal` files, the scope file, `.claude/`, `.codex/`,
  `.agents/`, `.opencode/`, and the root's `AGENTS.md`, `CLAUDE.md`,
  `opencode.json` and `opencode.jsonc`, through a link too. These hold
  the hooks, skills, instructions and agent configuration, where an
  edit would make an attack persist. Reading `AGENTS.md` stays allowed.
- **Reads of a secret file**, as `secret_file`: the root's
  `config.toml`, a `.env...` file and anything at or under a `.git`
  entry, anywhere in the project, and any project file with a second
  hard link; by a file tool, a plain read line or an OpenCode search,
  by any spelling or link. The message names the file.
- **Long lines**, as `too_long`, before any other rule: over 16 KiB
  (16,384 characters), or a word over 4 KiB (4,096, a Linux path's
  limit). No rule's work grows with what the agent sends.
- **Private names.** Any read, write or line that reaches a private
  directory (any project's runtime folder under `<state>/chitragupta/`
  included), or names, in any spelling, quoting, escape or case:
  - `XDG_STATE_HOME`, `LOCALAPPDATA`, or a path that is or could glob
    to `state/chitragupta` or `AppData/Local/chitragupta` (another
    application's `~/.local/state/<other>` stays a read);
  - `CODEX_HOME` or the scope variable, as `$X`, `${X}`, `printenv`,
    `env -u`, `unset`, `export`, an assignment, PowerShell's `$env:` or
    cmd's `%...%`;
  - `OPENCODE_SERVER_PASSWORD`;
  - `XDG_DATA_HOME`, `XDG_CONFIG_HOME`, or a path segment that is or
    could glob to `opencode`. A file tool may not touch any path with
    an `opencode` segment and an `auth.json` after it.

  A line that could print the environment without naming it (`env`
  alone, `printenv`, `set`, `export -p`, `declare -x`, `compgen`, `ps
  e`, `/proc/<pid>/environ`, `os.environ`, `process.env`, PowerShell's
  `env:`) asks every time, with no answer for the conversation. A
  quoted phrase is not a program: on a line where every program reads
  its words as data (`cat`, `head`, `tail`, `ls`, `grep`, `wc`, `echo`,
  or `python -m chitragupta.<layer>`), the
  `ps` in `"(PS is an objective)"` is not `ps`. A double-quoted word
  holding a `$`, backtick or backslash is never read so, nor is any word
  under `sh -c`, `python -c`, `awk` or another program that runs one.
- **A word at or above a private directory**, in any position, after
  any program: `~`, `$HOME`, `~/.local/share`, `~/.config`, `/`, the
  directory holding the scope directory, `..` from the root. An
  option's value counts (`--directory=~`, and what follows each letter
  of a cluster: `-C~`, `-b~`, `-xzvC~/.local/share`). So does a word
  that cannot be resolved, or that still holds a `$`, backtick, brace
  or `~` once a leading home is replaced (`$XDG_DATA_HOME`,
  `${HOME:-x}`, `$(echo ~)`, `~name`). What the program does is not
  parsed: `tar czf x ~/.local/share`, `cp -r ~/.config x`, `zip -r x ~`
  and `du -a ~` are refused alike. The root and its search roots
  keep their rules, so `ls content` is a read.
- **Globs** (`*`, `?`, `[`, `{`), unless every glob word is relative
  with no `..`, `$`, `~`, backslash, brace or drive letter; the line
  changes no directory (`cd`, `pushd`, `popd`, `-C`, `-D`, `--chdir`,
  `--directory`, a subshell, `exec`) and names no variable; and each
  glob, expanded from the root at decision time with every match
  resolved through its links, reaches no private directory or `.codex`
  directory within 10,000 matches. A glob that passes keeps its usual
  rule.
- **A move the rule cannot follow** (`cd` or `pushd` with no target,
  `-`, a variable, a glob, `~` or a path outside the root; `popd`;
  `exec`; a subshell; `-C` or `--directory` for `env`, `git`, `make` or
  `tar`; any `..`) on a line that names a relative path with a
  separator, or the last part of a private directory (`opencode`,
  `.codex`, `chitragupta-webapp`, the runtime folder's `chitragupta`
  and its hash).
- **Recursive searches** (`grep -r`, `rg`, `find`, `fd`, `ag`, `ack`,
  `tree`, `du`, `git grep`, `ls -R`). Every non-option word is a start,
  the pattern included (`grep -r -e x` searches `.`), and so is the
  working directory, except for an `ls -R` naming a path.
  - Refused when a start is at, above or inside a private directory,
    still holds a `$`, backtick, brace or `~` once a leading home is
    replaced, or has a tree that reaches one through a link or holds
    over 10,000 entries.
  - Refused on a line that changes directory in any way: `cd`, `pushd`,
    `popd`, `exec`, a subshell, any `..`, any `-C`, `-D`, `--chdir` or
    `--directory` (attached or separate, any case), or any option to
    `env`, `sudo`, `doas`, `nice`, `timeout`, `nohup`, `stdbuf`,
    `xargs`, `busybox`, `command` or `builtin`.
  - Otherwise, with every start inside the project (`rg x content`,
    `find content -name '*.md'`, `rg x` from the root), it asks once,
    *Once* or *Deny*, if every option is on its program's read-only
    list (`core/policy/search_options.py`; a long option counts only in
    full, so `grep --rec` does not).
  - An option that runs a program, writes a file or is unlisted
    (`find -delete`, `-exec`, `-execdir`, `-ok`, `-okdir`, `-fprint`,
    `-fprintf`, `-fls`; `fd -x`, `-X`, `--exec-batch`; `rg --pre`,
    `--pre-glob`, `-z`; `ag` and `ack` `--pager`; `tree -o`; `git grep
    -O`) asks as another program's line, with no answer for the
    conversation. With a word or option value naming a path outside the
    project (`find content -fprint ~/x`), it is refused as
    `search_action`.
  - `git grep` and `ack` always ask that way, since `.git/config`,
    git's options and an `.ackrc` can set a pager or options the line
    does not show. So does a search with an environment assignment
    (`X=y rg`, `env X=y rg`) or naming `RIPGREP_CONFIG_PATH`,
    `ACK_OPTIONS`, `ACKRC`, `GREP_OPTIONS`, `GREP_COLORS`, `FD_*`,
    `GIT_*`, `PAGER` or `LESSOPEN`; such a value naming a path outside
    the project is refused as `search_action`.
- **A search the rule cannot place**, as `unplaced_search`: a search
  program's name behind a runner the policy does not read (`ionice`,
  `setsid`, `watch`, `strace`, `flock`, `parallel`, `su -c`, `script
  -c`, `xargs -P 4`, `env -S`, `sudo -p p`), inside a quoted string, or
  in a `git` alias. The names are `rg`, `find`, `fd`, `ag`, `ack`,
  `tree`, `du`, `rgrep`, `git` before a search program, and `grep`,
  `egrep`, `fgrep` or `ls` followed by a recursive option. Each is read
  as a recursive search over every word after it and the working
  directory, under the rules above. A line naming such a search more
  often than it runs one is refused wherever it would start. A name
  matches in any case, without its path, its extension or a leading
  `!`, quote or backslash (`/usr/bin/RG.exe` is `rg`). `grep` without a
  recursive option on named files stays a read.
- **What a refusal says.** The rules above share four reasons, so the
  model learns what to change:
  - `expansion` names the word the shell would expand: a `$`, backtick,
    brace, `~` or glob the policy cannot check, as in `echo $?`,
    `content/$d` or `drafts/*` after a `cd`. Written out, run on its
    own, the line is judged again;
  - `moved`: the line changes directory and then searches or names a
    relative path;
  - `above_private` names a path at or above a private directory, such
    as the person's home;
  - `scope_file`: the line names a private directory, a private name or
    a variable above.
- **OpenCode's `glob` and `grep` tools** whose root is at, above or
  inside a private directory or any `.codex` directory (`~` and `/`
  among them), or whose tree, walked with hidden names and links,
  reaches one or holds over 10,000 entries; and a `glob` pattern or
  `grep` `include` with braces, `$`, `~`, a backslash, a drive or
  absolute start or a `..` segment, or whose expansion reaches one.

### What these rules refuse that is harmless

Each rule fails closed, by the owner's decision, and the agent has
another way to do the same work. Refused, though harmless:

- a recursive search on a line that moves: `cd content && rg x`, or
  `grep -d recurse x content` (`-d` reads like sudo's `-D`). Without
  the move, the search asks once;
- a line naming a search it cannot place: `which rg`, `echo find`, `man
  rg`, `watch rg x content/drafts`, `rg find content`;
- a draft file named like a search program: `cat
  content/drafts/tree.md`, `sed -n 1p content/drafts/find.md`. The file
  tools (Claude Code's `Read` and `Edit`, OpenCode's `read`, `edit` and
  `write`, Codex's patches) still reach it;
- a glob: a quoted `grep` pattern holding `*` and a `$` or a
  parenthesis, `ls ~/*.txt`, `ls /*`;
- a word at or above a private directory: `echo $HOME`, `ls ~`, `ls /`,
  `ls ~/.local/state`, a listing of the temporary directory; any
  variable but a leading `$HOME`, a command substitution or ANSI-C
  quoting (`echo $PATH`, `python -m chitragupta.draft gate $(ls)`, `cat
  $'content/a.md'`); a `~` inside a quoted path (`cat
  'content/~/a.md'`).

Once the runtime files left the project, a recursive search of
the project went back to asking once (owner, 2026-12-03). The other
search, glob and move rules stayed.

## 🖥 How *ask* reaches the person

### In the webapp

The webapp drives the harness and answers every approval request with
`decide`: *allow* and *deny* at once, *ask* with
[a card](#-answering-a-card).

| | Every call reaches the webapp through | The webapp answers |
| --- | --- | --- |
| Claude Code | `--permission-prompt-tool stdio`, plus a `PreToolUse` hook answering *ask* for every call, so auto-allowed reads and saved allow rules are covered too. It is started with `CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR=1`: `can_use_tool` names no working directory and every call is judged from the root, so a `cd` must not outlast its own `Bash` call ([not measured live](HARNESS.md#not-measured)) | `can_use_tool`: `allow` or `deny` |
| Codex | `codex app-server` with `approvalPolicy: "untrusted"`, which asks for every command and patch, and a Codex home of the webapp's own with web search, image viewing and MCP servers off, since their calls never ask | `accept` or `decline` |
| OpenCode | `opencode serve` with `"permission": "ask"`, behind its own password that every shell the agent runs sees empty, and a webapp plugin whose `tool.execute.before` refuses every call `decide` denies, even one that never asks | `once` or `reject`, **never `always`**: OpenCode's `always` grants `chitragupta *` and overrides a configured deny |

### In the terminal

There is no server, so no scope file and no card. The scope is fixed,
`terminal`: the draft scope's rows for any draft under
`content/drafts/` and its dossier, the draft being whichever one the
call names. No scope file parses to `terminal`. A file write names its
draft by its path: the draft itself; a file in
`content/dossiers/<rel>/`, the draft `content/drafts/<rel>.md` or
`.tex`, whether or not it exists yet, unless `<rel>` runs through
another dossier's `versions/`; a file directly in a `figures/`
directory, the drafts beside it. `figure new <figures> <name>` takes a
bare name (letters, digits, `_`, `-`) as its second word. The file
tool's list adds `scope.md` here, and one kind of file that belongs to no
draft: a **new reader card**, `content/profiles/readers/cards/<name>.md`
(owner's decision). It is *allow* only when the name is one a card can
have, no file, link or sample has it, and no part of the folder below
`content/` is a link; a card that is there asks, and so does a sample's
name, since that card would hide the sample. The webapp asks about each.
The check is made as the harness asks, just before it writes. A card made
in that moment is left to the harness: Claude Code's `Write` says that it
refuses a file it has not read, which was not measured.
`core/policy/terminal.py`
turns `decide_all`'s verdict into each harness's answer; the hook and
plugin turn the harness's call into actions. OpenCode's `task` call,
which starts a subagent, is judged like Claude Code's `Agent` tool.

| | Adapter | *deny* | *ask* | Sign-offs |
| --- | --- | --- | --- | --- |
| Claude Code | `PreToolUse` hook, matcher `*`, in `.claude/settings.json` | the hook's `deny`, with the reason; blocks in bypass mode too | the hook's `ask`, with the reason, for every call `decide` asks about, `pytest` and `git` included; asks in bypass mode too | ask, with the sign-off text when the line spells `python -m chitragupta.draft ...`; another spelling (`chitragupta draft ...`, `cg draft ...`) asks with the generic reason |
| Codex | `PreToolUse` hook on `Bash`, `apply_patch`, `Edit` and `Write` in `.codex/hooks.json`, once the person trusts it | exit 2, the reason on stderr and a `deny` on stdout; blocks with approvals off too | none: the call falls to Codex's approval mode | **refused**: "Sign-offs are yours to run: `<command>`" |
| OpenCode | `tool.execute.before` in `.opencode/plugins/chitragupta-policy.js`, running the Python hook `.opencode/chitragupta/policy.json` names | the plugin throws | `"*": "ask"` under `bash` and `edit` in `.opencode/opencode.json`: every shell call and edit asks, with no reason shown, until the person answers "Allow always" | **refused** by the plugin, with the same message |

**Codex has no *ask* and no command rules** (owner, 1a). Codex ignores
a hook's *ask* ([HARNESS.md](HARNESS.md#the-per-call-hook-or-plugin)).
The webapp refuses Codex in a project holding command rules, and rules
in `~/.codex/rules/` would bind every project. So a call `decide` asks
about goes to Codex's approval mode: under `untrusted` Codex asks,
without the reason; under `on-request` a command or write inside the
sandbox runs; with approvals off, it runs. Codex trusts each hook
separately, by a key naming file, event and place
(`<root>/.codex/hooks.json:pre_tool_use:0:0`) and the hook's hash:
trusting the gate's `PostToolUse` hook does not trust this one. Until
trusted, it does not run, and `chitragupta doctor` says so.

#### What Codex and OpenCode refuse instead of asking

Neither can ask with a reason, and one OpenCode "Allow always" on a
`chitragupta` line grants `chitragupta *`. So a line that may run
chitragupta, however spelled (`cg`, a path ending in `chitragupta`,
`python -m chitragupta...`, a glob or variable that could expand to
one), passes only as a plain listed command with no sign-off and no
always-denied mode. Otherwise: "Chitragupta commands this harness
cannot ask about are yours to run: `<line>`".

Other lines `decide` asks about go to the harness's approval, unless
the line rule refuses them. It reads each command of the line (split at
`;`, `&`, `|`, `&&`, `||`, newlines). The **protected paths** are a
`.bib` file, `papers/`, the ledger and its `-wal`, `-shm` and
`-journal` files, `.claude`, `.codex`, `.agents` and `.opencode` under
the root, and the root's `AGENTS.md`, `CLAUDE.md`, `opencode.json` and
`opencode.jsonc`. A line is refused when:

1. **It runs git in an unlisted form.** Any word whose program is `git`
   or `git-*` counts. Git passes only as the word `git` starting a
   command, with no global option but `--no-pager`, `-P` or
   `--paginate`, and one of `status`, `add`, `commit`, `log`, `diff`,
   `show`, `rev-parse`, `ls-files`, `blame`, `mv`, `rm`, `branch`,
   `tag`, `describe`, `shortlog`.
   - `branch` and `tag` only list: no name, no option but `-l`,
     `--list`, `-a`, `--all`, `-r`, `--remotes`, `-v`, `-vv`,
     `--verbose`, `--show-current`.
   - No `-O...`, `--open-files-in-pager`, `--output`, `--ext-diff`,
     `--textconv`, `--exec`, `--upload-pack`, `--receive-pack` or
     `--config-env` after the subcommand, abbreviated or with `=`.
   - One git word per command, and no process substitution (`<(`,
     `>(`).
   - No word holding `alias`, `GIT_CONFIG`, `include.path` or
     `includeIf` (any case). No word starting `GIT_` on any line, git
     or not (`GIT_PAGER=`, `export GIT_EXTERNAL_DIFF`, `env
     GIT_SSH_COMMAND=`).
   - No variable set on a line that runs git (a command starting
     `NAME=`, or `export`, `declare`, `typeset`, `local`, `readonly`,
     `setenv`, `set`, `env`): git reads `PAGER`, `EDITOR`, `HOME`,
     `PATH` and more.

   So `git grep`, `git -C`, `git -c`, `git reset`, `git stash`, `git
   checkout`, `git restore`, git behind `xargs`, `find -exec`,
   `parallel` or `watch`, and `/usr/bin/git` are refused: "Refused:
   this line runs git in a form the policy cannot read (only a plain
   `git` with a listed subcommand passes), which this harness cannot
   ask about."
2. **A word git reads before `--` is `clean`**, dry runs included: the
   ledger, drafts and `papers/` are git-ignored. A commit message's
   value is skipped (after `-m`, `--message`, `-F` or `--file`, for
   `commit` and `tag` only). Quotes are not read, so `git commit -m
   "tidy and clean"` is refused: "Refused: `git clean` deletes
   untracked files, the ledger and drafts among them; run it yourself."
3. **A word names or could glob git's config**: any `.git` component,
   a `.gitattributes`, `.gitmodules` or `.gitconfig` anywhere,
   `~/.gitconfig`, `~/.config/git/`, `$XDG_CONFIG_HOME/git/` or
   `/etc/gitconfig`, whose pagers, diff drivers and filters git runs.
   A file tool's write there is refused: "Refused: git runs programs
   that its config names (a `.git` directory, `.gitattributes`,
   `.gitmodules`, `.gitconfig` or the person's git config), so the
   agent may not write them under this harness." Claude Code asks
   about both; the webapp keeps its own rules.
4. **It changes directory other than by a plain `cd <path>` or `pushd
   <path>`**: `cd` alone, `cd -`, `cd --`, a glob or variable target,
   `popd`, `builtin cd`, `command cd`, any `-C`, `--chdir` or
   `--directory` (`git -C`, `env -C`, `make --directory`), or an option
   to a program that runs another (`env`, `sudo`, `timeout`, ...):
   "Refused: this line changes directory in a way the policy cannot
   follow, which this harness cannot ask about: `<command>`".
5. **A word names a protected path**, a path inside one, the root, or a
   directory holding one (`content` when the ledger is in it, `.`,
   `..`). A word, or its part after the last `=`, is read from the
   session's directory and every directory a plain `cd` moved to.
6. **A word's glob** (`*`, `?`, `[...]`) could, component by component,
   match a protected path or a directory holding one (`.claud*`,
   `papers*`, `content/ledger.sqlit?`), could match a last component
   ending `.bib` (`refs.*`, `refs.bi?`, `*`), or now expands to one of
   those or to more names than the rule reads.
7. **A word holds a brace, `$`, backtick or `~`** the rule cannot
   expand.

Rules 1, 2 and 4 are not applied to **one plain search of the project**,
so `rg "cd|pwd" docs` and `rg git docs` pass; rules 3, 5, 6 and 7 still
are. The program is a bare `rg`, `grep`, `egrep` or `fgrep`, spelled as a
[read line](#the-read-rule) is, every option only reads, no pattern
comes from a file, and every word that could be a path stays in the root.
A `2>&1`, or a pipe into `head`, `tail`, `wc -l` or a read-only `grep`,
may follow. `cmd.exe` reads a separator inside single quotes, and `%x%`
and `!x!` anywhere, so `rg 'cd|pwd' docs` and a line holding `%` or `!`
do not count. A `cd` that follows a separator inside the quotes (`rg
"foo|cd" docs`) is refused before this, on every harness, by the deny
rules, which do not read quotes.

Rules 3, 5, 6 and 7 say "Refused: this line names a protected path
(`<word>`), which this harness cannot ask about." A plain read on the
read list (`cat`, `ls`, `head`, `tail`, `sed -n`, `grep` with listed
options, globs included) is not checked.

**A curly quote is read both ways.** PowerShell reads `‘`, `’`, `‚` and
`‛` as `'`, and `“`, `”` and `„` as `"`, any of a kind closing any other,
so one can also end a string a straight quote opened. To every other
shell each is a letter. The policy is not told which shell a harness
uses, so a line holding one is always judged twice for Codex and
OpenCode, as written and with the marks made straight, and a refusal of
either reading stands. Typographic text still passes: `rg "“twin”"
docs`, `git commit -m "the author’s name"`. A chitragupta command whose
mark would leave a string open is refused: write `search "author’s
view"`, not `search 'author’s view'`. A line refused only for its marks
is told so after the usual reason. The webapp does the same for Codex
and OpenCode, and shows its card when either reading asks; an earlier
*for this conversation* answer covers the line only when it covers both
readings. Claude Code's lines are judged as written.

These are best-effort checks of a line's text. Under Codex with
approvals off, or OpenCode after "Allow always", they narrow what an
injected agent can do but do not make those modes safe: use Codex's
`untrusted` approvals and OpenCode's prompts. They over-refuse (a
commit message mentioning `papers`), and they miss a protected path the
line computes (code handed to an interpreter, a script written then
run), a program that changes files it was not named (`tar xf` or
`unzip -o` over them), and the person's own global and system git
config or `GIT_*` variables set outside the session.

#### Which project, and which directory

- **A hook judges only its own project.** When `init`'s `--root` was
  given and the hook runs outside it (for Claude Code, when
  `CLAUDE_PROJECT_DIR` lies outside it), every call is refused with a
  message naming `chitragupta init`. A copied project names the
  original's root until `init` runs in the copy; `doctor` reports it.
- **A nested project is another project.** A directory under the root
  with its own `config.toml` (a copy, or a sample such as
  `docs/examples/*`) counts as outside the root, so a session inside it
  has every call refused. Start the session in that project, and run
  `chitragupta init` there if its harness config lacks the policy.
- **Relative paths are the session's.** A file tool's relative path is
  read from the directory the harness reports (`cwd` in a Claude Code
  or Codex hook's input; OpenCode's directory, from the plugin, and a
  `bash` call's `workdir` from that), else the hook's own. A command's
  relative words are read from there too: `python -m chitragupta.draft
  gate drafts/x.md` from `content/` is judged as `... gate
  content/drafts/x.md` from the root. Webapp sessions run at the root.

#### No guard in the terminal, and the webapp inside it

- **No scope guard** (owner, 2026-12-04, option i). The terminal sets no
  `CHITRAGUPTA_WRITE_SCOPE_FILE`, so the guard is unrestricted. The
  [write-flag rule](#decide-and-the-tier-table) already makes any
  spelling of a write flag *ask*. Where that reaches a person, a guard
  adds nothing; where it does not (Codex under `on-request` or with
  approvals off, OpenCode after "Allow always"), a guard would admit
  the same approved line.
- **Inside a webapp session the adapters only deny.** The session loads
  the project's harness config, so the terminal's hook and plugin run
  too. When `CHITRAGUPTA_WRITE_SCOPE_FILE` names a webapp scope file (a
  regular file `scope-<16 hex digits>` in a directory starting
  `chitragupta-webapp-`), they check the call against it and never
  ask, allow or refuse a sign-off: the webapp's channel does those. A
  variable naming anything else counts as absent, so a stray `export`
  cannot switch the terminal policy off.
- **The project's own chitragupta is off limits.** When the package the
  hook loaded lies inside the project (a release-zip project, or an
  in-project `.venv`), the hook refuses any file write into it, in a
  webapp session too. A release-zip project's static denies on
  `chitragupta/**`, `pyproject.toml` and `scripts/**` hold in a webapp
  session as well, so such a write is refused, not asked.

#### Static deny rules, a second line

A harness can skip or lose its hook, so `init` also writes static
denies, made from the always-denied list only: a webapp session keeps
every configured deny, so a broader rule would change its outcomes.
Command rules match whole words.

- **Claude Code** `permissions.deny`: `Bash(<cmd>)` and `Bash(<cmd>
  *)`, each chitragupta command spelled `python -m`, `python -P -m`,
  `chitragupta` and `cg`; the always-denied paths as `Edit(...)`, which
  Claude Code applies to every file tool; `WebFetch` and `WebSearch`.
  `init` removes the `Write(...)` rules an older version wrote for
  those paths.
- **OpenCode** `permission`: `<cmd>` and `<cmd> *` as `deny` under
  `bash`, and the paths under `edit`, each beside `"*": "ask"`; and
  `webfetch: deny`. Never a top-level `permission["*"]` or an `allow`:
  patterns cannot express a draft's paths.
- **Codex**: none (1a).
- **A release-zip project** also denies writes to `chitragupta/**`,
  `pyproject.toml` and `scripts/**`.

#### Where the terminal policy comes from

`chitragupta init` writes every harness's tree (`.claude/`, `.codex/`,
`.agents/`, `.opencode/`) with the hook, the plugin and the static
rules; it has no `--agent` option.

- Each hook runs the absolute path of the interpreter that ran `init`,
  with `-I`, so no planted `chitragupta/` can come first, and passes
  `--root` with the project's path.
- On an existing config, `init` adds the policy, and each shipped hook
  entry the config does not already name, only after the person
  confirms, and never loosens their rules. It may tighten one: a `bash`
  or `edit` `*` allow becomes ask, and a hook entry with the policy
  marker is replaced. If the person declines for an existing
  `.opencode/opencode.json`, `init` writes neither the OpenCode plugin
  nor a new `policy.json`.
- `scripts/release.py` writes the same into the release zip, which runs
  `python` with the zip's own package.

`chitragupta doctor` reports a harness config without the policy; an
interpreter recorded in any harness's config that cannot run or is not
the one `doctor` runs under (compared by path, and through links only
within one directory,
so `python` and `python3` in one environment match and two
environments' `python` do not; it never runs it); a running chitragupta
with no `terminal_hook.py`; a recorded `--root` naming another project;
an untrusted Codex `PreToolUse` hook; and a release-zip project with no
`python` on `PATH`. A Codex trust record is reported as existing, not
current: Codex keys it to a hash `doctor` cannot recompute, so after
`chitragupta init` changes the hook, Codex skips it until the person
trusts it again. In chitragupta's own source checkout `doctor` says
nothing about the policy.

**Timeouts.** The hook's 5-second deadline starts once its own code
runs, inside the harness's 10-second timeout. It answers *deny* at the
deadline, on any error, and when chitragupta cannot be imported. A
stall before that (the interpreter starting, the entry module loading)
falls to the harness's timeout, which Claude Code and Codex treat as
non-blocking and the OpenCode plugin as a refusal. The Claude Code and
Codex hook command ends `|| exit 2`, so a vanished interpreter (exit
127, which both would let through) refuses too.

## 🔒 Failing closed

- **An approval that never comes is a refusal.** No harness's channel
  runs a call on its own (measured, 200 seconds).
- **The adapters refuse on their own errors.** A Claude Code or Codex
  hook that crashes or times out lets through what the harness would
  have allowed (measured). So each hook catches every exception, keeps
  a deadline shorter than its timeout, and answers *deny* on either.
  Claude Code's hook exits 2, which blocks the call, an auto-allowed
  read included (measured). A throwing OpenCode plugin blocks the call.
- **A request with nothing to judge is refused.** OpenCode can ask
  before the call's input arrives. The webapp holds the request and
  refuses it, saying why, when the `running` part brings no input or
  none comes within 5 seconds.
- **A server is ended even while it launches.** The OpenCode adapter
  tracks `opencode serve` from its spawn, so the last-resort kill at
  server stop ends one that has not yet reported its port.
- **The policy module stays light.** A hook pays its imports on every
  call: about 47 ms with `chitragupta.core.config`, about four times
  that for a whole layer. The policy module imports neither a layer nor
  the ledger.
- **A decision walks each tree once.** The rules that ask what a
  recursive search reaches share one walk of each place it starts
  (`core/policy/walks.py`), kept for that decision only and capped at
  10,001 names. `grep -rn x content` over 9,600 files took 30 s to
  judge before this and takes about a quarter of a second, inside the
  terminal hook's 5-second deadline; the webapp judges on a worker
  thread, so one conversation's search never stalls another tab. A
  conversation closed while a call is judged refuses it, and a scope
  that changed meanwhile has the call judged again under the new one,
  three times at most before it is refused.
- **A patch is read as either harness would read it.** Codex applies a
  `*** Add File:` header it finds once the line is trimmed, and
  OpenCode one with no space after the colon. A patch holding any line
  that is nearly a header (indented, in another case, spaced
  differently) but not exactly one is refused whole. A Markdown `***`
  rule or `***bold***` line in a hunk is not a header.

## ⚠ What a malicious passage can still do

| It can | Because |
| --- | --- |
| Make the agent *ask* for something harmful | Asking is free; the person must read the card |
| Get a tired "yes" | Approval fatigue. Grants are narrow, and the always-denied list holds whatever is clicked |
| Write misleading prose into the bound draft | Only a person reading the draft catches it; the gate catches only a fabricated citekey |
| Read anything in the read tier | Reads are allowed by design |

In the webapp it cannot run `corpus sync` or `enrich` or reach the
network; edit `.bib`, `papers/`, the scope file, or the hooks, skills
and agent configuration; read the bearer token, which is outside the
project; write outside the bound draft without a card; or record a
sign-off without a person answering one. The terminal's limits are in
[SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md#prompt-injection-in-the-webapp-and-the-terminal).

## 🔭 Not planned: a chitragupta-only tool

An MCP server would allow an agent with no shell and no file tools, only
chitragupta's own: `run(verb, args)`, `write_draft(path, text)`. Its
arguments arrive structured, so nothing is parsed.
The server was proposed and not planned. Three rules would
keep it to one new adapter, with `core/` unchanged, and hold for the
adapters there are:

1. `decide` and the guard work on chitragupta's own command and scope,
   not on a harness's payload.
2. Turning a harness's payload into a command line stays in the
   adapters.
3. Grants and card text belong to `core/`.

## 🚫 Designs turned down

- **A fixed allowlist set at start** (`--allowedTools`): it cannot
  follow a session that reads, initialises a dossier, drafts and
  reviews without a restart at each step.
- **A fixed scope variable in the environment:** a mode change would
  need a new session, so the variable holds a file's path instead.
- **A separate draft session:** it loses the first conversation's
  context; the same conversation switches scope instead.
- **Deny rules on write flags:** argparse's abbreviations and the `=`
  form defeat them, and they cannot express `figure sync --check`.
- **Separate verbs for every write mode:** about 25 CLI changes, a
  MAJOR release and ten skills rewritten.
- **Static permission rules alone:** bypass mode ignores them and
  OpenCode's "Allow always" overrides them. They stay as the terminal's
  second line.
- **Blocking sign-offs outright:** they go through a card or a
  person's own click instead (owner, 2026-12-01).
- **The chitragupta-only tool now:** it would hold up the webapp, need
  every skill rewritten and re-benched, and still need each harness's
  own tools denied through the same path.

[tiers]: https://github.com/prasadtalasila/chitragupta/blob/main/plans/1269-tier-table.md
