# 🪝 Hooks: what runs automatically, and what is allowed to block

Status: **implemented.**

Hooks are how a check stops depending on somebody remembering to run it.
[ARCHITECTURE.md](ARCHITECTURE.md) states the reason under "The citation
rule is enforced, not requested": the citation gate runs once because
the skill's prose says to, and once because the harness does it
regardless. This page is about that second run, for anyone adding a hook
or changing `.claude/settings.json`.

Five hooks live in `.claude/hooks/`, and Claude Code, Codex and OpenCode
launch the same scripts ([HARNESS.md](HARNESS.md)). What the checks
themselves do is elsewhere: the citation gate in
[AGENTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/AGENTS.md),
the prose checker in [WRITING-STANDARDS.md](WRITING-STANDARDS.md) §9 and
[HOUSE-STYLE.md](HOUSE-STYLE.md).

## 🔑 The rule that decides everything

> **A hook fails loud or fails silent, and which one it is follows from
> what it protects, never from what is convenient.**

The two failure modes are not symmetric, and the wrong one is invisible.
`citation_gate_hook.py` is the only automatic enforcement of the rule
[CLAUDE.md](../CLAUDE.md) opens with. A gate that stops running does not
announce itself: the hook file is still there, the settings file still
lists it, the tests still pass, and drafts land ungated. That is worse
than having no gate, because the absence is *believed to be a presence*.

A session-context injection has the opposite shape: if it fails, the
session is slightly less informed, so crashing it would be the larger
harm. Exiting 0 silently when a hook cannot start is right for that kind
of hook, and may never be applied to the citation gate.

## 🧩 The two classes

Classify a hook once, when proposing it, and every later question is
already answered:

| | **Gate class** | **Advisory class** |
| --- | --- | --- |
| Members | `citation_gate_hook.py` | `session_start_hook.py`, `style_check_hook.py`, `code_standards_hook.py`, `token_hook.py` |
| What it protects | the citekey invariant | a recorded preference, or the operator's attention |
| May emit a blocking decision | yes, the only one that may | never |
| On its own internal failure | must be detectable | exit 0, say nothing |
| May be skipped by a config key | no | yes |
| May use conditional spawning (`if`) | no | yes |
| May run `async` | no | no, see [below](#-deliberately-not-done) |

Only one of these hooks is ever in the gate class.
[SOUL.md](../SOUL.md) (*"A gate `FAIL` is a failing test, not a lint
warning"*) and `DEVELOPER-AGENTS.md` both bar promoting any new check into
a gate beside `chitragupta/core/draft/citation_gate.py`. The gate compares
a citekey against the ledger, which is ground truth. Every other check
compares prose against something a human typed, which can be wrong, stale
or deliberately overridden, so blocking on it refuses a *correct* draft on
a *bad target*.

The operating formula: **invocation is enforced, conformance is not.** A
hook guarantees the findings reach the agent. Only the gate guarantees
anything about what the agent then does.

## 🗄 The registry

| Event | Matcher | Script | Class | Time limit |
| --- | --- | --- | --- | --- |
| `PostToolUse` | `Write\|Edit` | `citation_gate_hook.py` | gate | 30 s |
| `PostToolUse` | `Write\|Edit` | `style_check_hook.py` | advisory | 30 s |
| `PostToolUse` | `Write\|Edit` | `code_standards_hook.py` | advisory | 30 s |
| `SessionStart` | `startup\|clear` | `session_start_hook.py` | advisory | 30 s |
| `Stop` | -- | `token_hook.py` | advisory | 10 s |

Every script exits 0 in every one of its own outcomes; the gate's block
is a JSON decision on stdout.

- **`citation_gate_hook.py`** runs `python -m chitragupta.draft gate` on
  every draft the write changed: a `.md` or `.tex` file under
  `content/drafts/`. **It does not see a write made through the shell**
  or by a person's editor. A gate run by hand warns about a draft no hook
  has checked since it last changed, on a project set up for a harness,
  and `draft render` runs the gate itself.
- **`style_check_hook.py`** runs `python -m chitragupta.draft style` on
  the same drafts and hands the findings back. It is silent when there
  are none, and when `vale` is missing the findings that need it are
  missing too. It never reports spelling. A draft whose `scope.md`
  records no `language:` has no dialect rule run; the report says so
  only above other findings.
- **`code_standards_hook.py`** is the one hook that is not about a draft:
  it runs `scripts/code_standards.py` on a written `.py` file under
  `chitragupta/` or `scripts/`, and reports a function or module over its
  size limit. It does nothing in a scaffolded project.
- **`session_start_hook.py`** is [the preflight](#-the-session-preflight).
- **`token_hook.py`** appends the session's running token total to
  `content/tokens.jsonl` as a `checkpoint` line, for the last model calls
  a skill's `draft tokens mark` cannot see. A `Stop` hook's output can
  carry a decision, so it writes nothing to stdout or stderr.

**Codex** registers the gate, style, session-start and token hooks in
`.codex/hooks.json`, on `apply_patch|Edit|Write`. **OpenCode's** plugins
run the gate and style hooks after `write`, `edit`, `multiedit` and
`apply_patch`, and the token hook on `session.idle`; it has no preflight.
Neither runs the size hook.

**The terminal policy's guard is a second blocking hook**, which judges
what an agent may *do*, not what a draft says. It is not one of these
scripts: `chitragupta init` writes it into a scaffolded project's config,
and `scripts/release.py` into the release zip's, never this checkout's. On
Claude Code it is a `PreToolUse` hook on `*` and a `PostToolUse` one that
only logs that the call ran; on Codex, a `PreToolUse` hook on
`Bash|apply_patch|Edit|Write`; on OpenCode, a plugin
([APPROVAL-MODEL.md](APPROVAL-MODEL.md#in-the-terminal)).

**Separate entries on one matcher, not one dispatcher.** The
`PostToolUse` hooks are separate processes, for fault isolation: a defect
in a prose checker must not be able to weaken the citekey gate, and the
harness already merges several hooks' findings correctly (see [the
trials](#-what-is-measured-and-what-is-merely-documented)).

### 🛫 The session preflight

A hook that fails to start cannot report that it failed to start, and the
preflight is launched by the same interpreter name it vets. The launcher
check therefore lives in `chitragupta/core/hook_launchers.py`, and
`python -m chitragupta.draft gate`, which every genre skill runs, makes it
as well.

The preflight makes four checks, of which **only the first three are
faults**:

| Checked | How | Verdict |
| --- | --- | --- |
| Can each registered hook's launcher start, and import `chitragupta`? | each command in `.claude/settings.json` and `.codex/hooks.json` is looked up (a bare name on `PATH`'s absolute entries only) and unbraced placeholders are flagged. Each distinct launcher **whose bare name names a Python interpreter** then runs `-c "import chitragupta"`, and says which version it imports, both as found on `PATH` and, on POSIX, as found on the `PATH` that `$SHELL -lc` prints, which is how Codex starts a hook | fault, also when a version is not this project's |
| Does the `chitragupta` this hook imported have every name the hooks import from it (`HOOK_IMPORTS`)? | in the preflight's own interpreter: an older package there cannot run any newer check | fault |
| Does the gate still refuse a fabricated citekey? | run it in a throwaway tree | fault |
| Has the corpus been synced? | `python -m chitragupta.corpus ledger` | **stage**; a ledger that is there but cannot be read (its exit 3) is a fault |
| all four fine | -- | says nothing at all |

In the third check the alarm is the bad probe *passing*. Accepted
(exit 0) means the invariant is unenforced; a refusal counts only when
the fabricated key is in the output; anything else is reported as a gate
that could not run its self-test, with the exit code and output. A
fabricated citekey is absent from an empty ledger and a full one alike,
so the check needs no corpus.

**Why the launcher probe takes only a bare, Python-shaped name.** A
`bash` or `node` launcher would report a false fault every session. And
the settings file was found by walking up the working directory, so a
planted one could name an attacker's `/that/tree/python3`:
`chitragupta/core/programs.py` resolves the name against `PATH`'s absolute
entries only, because on Windows the current directory is searched first.
A path-qualified launcher keeps the existence check and forgoes the
probe.

Cost, measured when it started two subprocesses: **126 ms**, against
16 ms for a bare interpreter. It writes nothing under the user's `content/` and
reads no draft of theirs.

#### 💡 Why a pre-sync corpus is a stage and not a fault

A user who starts a session before the first `corpus sync` has done
nothing wrong. A preflight that called an empty ledger a failure would
fire on every first session and teach people to ignore the one channel
reserved for real faults. So it is reported as a position in the
sequence, with the command that advances it.

## 🪢 A second mechanism: git's own hooks

`git-hooks/pre-commit` runs `actionlint` over `.github/workflows/` when a
commit stages one, and `python -m chitragupta figure sync --check` over
any staged figure file (`assets/tikz/*.tex`,
`content/drafts/**/figures/*.tex`). It is a different mechanism:

| | `.claude/hooks/` | `git-hooks/` |
| --- | --- | --- |
| Fired by | the agent harness, on its file-write tools | git, on `commit`; not while a merge, cherry-pick, revert or rebase is in progress |
| Sees | what *this agent* wrote | every path into a commit: a human in an editor, another agent, `git apply`, `sed` |
| Installed by | `.claude/settings.json`, which ships and is scaffolded | `core.hooksPath`, set by `install_full_pipeline.sh dev-deps`, since it is per-clone config that cannot be committed |
| May block | only the citation gate | the workflow check, yes; the figure check, never |

**Why the workflow check may block.** The one-gate rule governs findings
that are a judgement about a draft. A workflow file either parses and
type-checks or it does not, and `ci.yml`'s lint job already fails on the
same check, so blocking only moves the verdict earlier. With no
`actionlint` on `PATH` it says that workflows were not checked and lets
the commit through. `git commit --no-verify` skips the whole hook.

**Why the figure check does not block.** A stale house figure-style block
still compiles and renders, and `figure sync` fixes it in one command.
Nothing in CI fails on a draft's figure, so blocking would make the hook
stricter than the build. (A stale scaffold under `assets/tikz/` does fail
CI, in `tests/core/figure/test_figure_sync.py` and
`tests/core/figure/test_tikz_scaffolds.py`.) The interpreter is
`CHITRAGUPTA_PYTHON`, else the checkout's `.venv/bin/python`, else
`python3`; when it cannot run the check, the hook says that figures were
not checked.

## 🏗 The shared design, in files

Three layers, with a rule about what may live in each.

```text
.claude/
├── settings.json               the launcher: one exec-form entry per hook
└── hooks/
    ├── *_hook.py               the five adapters
    ├── draft_target.py         shared: payload in, draft paths out
    ├── patch_paths.py          shared: the paths an apply_patch payload touches
    └── safe_path.py            shared: which `chitragupta` a child may import

chitragupta/core/
├── draft/citation_gate.py      what the gate hook shells out to
├── draft/style/check.py        what the style hook shells out to
├── launcher_configs.py         which harness configs hold launchers
├── hook_launchers.py           can the registered launchers start?
└── import_probe.py             ...can each import chitragupta, and which version?

scripts/code_standards.py       what the size hook shells out to
```

**Layer 1 holds the checks.** They are importable, tested, and know
nothing about hooks, harnesses or JSON envelopes. Each is reachable by
hand: `python -m chitragupta.draft <verb>`, or
`python3 scripts/code_standards.py`.

Two named exceptions. **`scripts/code_standards.py`** is developer
tooling, which `DEVELOPER-AGENTS.md` places in `scripts/`; in the package
it would ship inside what a drafting user installs.
**`hook_launchers.py`** (with `launcher_configs.py` and
`import_probe.py`) is the other: **layer 1 may read the launcher config,
never a payload or an envelope.** It has to be here because the preflight
cannot report its own interpreter missing and [the gate
can](#-the-session-preflight).

**Layer 2, `.claude/hooks/`, holds adapters.** An adapter reads a payload
on stdin, decides whether it is interested, shells out to layer 1, and
writes one JSON document. **An adapter contains no logic anyone could
want to run by hand**, which is what makes each check usable from a
skill, a terminal or CI without the hook, and why a skill that invoked
the hook would be [inverting the dependency](#-a-skill-that-runs-the-hook).

**Layer 3, `settings.json`, holds the launcher**, and nothing else. See
[the launcher contract](#-the-launcher-contract).

### 🔒 What the shared helper holds, and why sharing it is safe

`draft_target.py` answers *was this write a draft?* and nothing else:

- a relative `file_path` is resolved, not ignored: against the payload's
  `cwd` when it has one, else the repo root;
- the repo root comes from the hook's own on-disk location, never from the
  target path or the working directory;
- containment is tested with `is_relative_to` on resolved paths, not with a
  substring match on `/content/drafts/`;
- the suffix must be one this pipeline writes (`.md`, `.tex`);
- one patch can name several drafts, and all of them are returned.

What must not be shared is the failure of a *check*, and separate
processes guarantee that. What must be shared is the *definition of a
draft*, because two hooks disagreeing about which writes they cover is a
worse bug than either could have alone.

A hook is run by absolute path, so its own directory is first on
`sys.path` and `import draft_target` needs no path manipulation. It
therefore breaks under a plain `python -P` or `PYTHONSAFEPATH`;
`safe_path.py` sets the latter on a hook's *children* only, and Codex's
launcher adds the directory itself.

### 🛡 Which `chitragupta` a hook's child imports

A hook's child (`python -m chitragupta.draft ...` or `python -c "import
chitragupta"`) runs from the project root, and `-m` and `-c` put that
directory first on `sys.path`. A checkout relies on that. In a project
`chitragupta init` scaffolded, a committed `chitragupta/` or
`chitragupta.py` would shadow the installed package and run with the
user's privileges. So `safe_path.py` asks where `chitragupta` resolves
*without* the cwd entry: outside the root means installed, and every
child gets `PYTHONSAFEPATH=1`; inside the root or nowhere leaves the
launch as it was. `code_standards_hook.py` starts no scanner at all in
an installed project, since `init` scaffolds no `scripts/`. The import
probe and the preflight's own import make the same call from their side.

The pipeline's own commands go through no hook, so `chitragupta init`
writes its copies of skills, agents, `AGENTS.md` and `docs/` with
`python -P` before each `-m chitragupta...` and `-c` snippet
(`MODULE_FORM` in `chitragupta/core/init.py`). This page, docs/PACKAGING.md
and docs/CLI.md are copied unchanged. An improvised or hand-typed
command gets no `-P`. To refresh a project's copies, scaffold afresh
elsewhere and copy them over; `chitragupta init --force` in the project
itself also resets `config.toml` and `content/acronyms.toml`.

**What this cannot close:** an interpreter that finds no installed
`chitragupta` at all looks exactly like a checkout. The gate still fails
closed, and the preflight reports "no installed chitragupta visible to
`<python>`". A checkout whose venv also holds a non-editable
`chitragupta-cli` reads as an installed project, so its hooks run that
copy instead of the working tree; install the checkout editable, or not
at all. `chitragupta init` refuses to scaffold into a directory already
holding `chitragupta/` or `chitragupta.py`, with or without `--force`.

## 📜 The launcher contract

The launcher is the line in `.claude/settings.json` that starts the hook
process. CI never executes it, which is why it is the part most likely to
be wrong without anyone noticing.

**Use exec form.** A command hook runs as exec form when `args` is set,
passing each element as one argument and ignoring the shell entirely:

```json
{
  "type": "command",
  "command": "python",
  "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/citation_gate_hook.py"],
  "timeout": 30,
  "statusMessage": "Checking citekeys against the ledger..."
}
```

`tests/test_settings_launchers.py` asserts it of every entry.

**Brace every placeholder.** Claude Code substitutes
`${CLAUDE_PROJECT_DIR}` itself, into `command` and each `args` element.
The unbraced `$CLAUDE_PROJECT_DIR` relies on *the shell*, which on
Windows without Git Bash is `powershell`, where it expands to nothing.

**The interpreter name is `python`.** `python3` is generally absent on
Windows and `python` is often absent on Debian-family Linux, so the
choice rests on two findings:

- **A venv guarantees `python` everywhere and `python3` only on POSIX.**
  CPython 3.13's `venv/__init__.py` writes no `python3.exe` on Windows.
- **Every documented invocation here is `python -m chitragupta.*`.** So
  without `python`, nothing else works either, and the user finds out
  from the first command. Without `python3`, on Windows, only the gate
  would go quiet.

The launcher need not be the venv's interpreter: the gate is [tier
1](CLI.md#-which-interpreter) and runs under a bare one.
`install_full_pipeline.sh`'s opt-in `os-deps` stage installs
`python-is-python3` on Debian-family hosts, and `python-deps` reports what
`hook_launchers.py` finds. [WINDOWS.md](WINDOWS.md) has the other
platform's version of the question.

**A dead launcher is silent, so something else has to say so.** A hook
whose `command` does not resolve produces no error to the model and
nothing in a log (trial 4 below). `session_start_hook.py`,
`python -m chitragupta.draft gate` and `chitragupta doctor` report it.
`doctor` also reports a `.claude/settings.json` or `.codex/hooks.json`
that registers no citation-gate hook under `PostToolUse`, which is
silent in the same way; `chitragupta init` adds the entry, after asking.

**No polyglot launcher.** A file that is both a batch file and a shell
script fails outright under exec form. The hooks are `.py`, so the
Windows auto-detection that prepends `bash` to a command containing `.sh`
does not touch them; do not rename them defensively.

**Codex's launcher cannot be a relative path.** Codex runs a hook in the
session's working directory and sets no project-directory placeholder,
so `python .claude/hooks/<x>.py` fails to start from any subfolder
(measured). Each `.codex/hooks.json` line is a `python -P -c` one-liner
that walks up to the folder holding `.codex/hooks.json` and runs the
hook from there. `tests/test_settings_launchers.py` runs the real line
from two levels down.

## 📜 The output contract

**Stdout is one JSON document, or nothing at all.** A single stray
`print()` ahead of the JSON makes stdout unparseable, and the whole
payload is discarded in silence while the hook still exits 0 (trial 1).

**The advisory channel is `hookSpecificOutput.additionalContext`, and only
that.** Plain stdout on exit 0 goes to the debug log and never reaches
the model (trial 1b). Do not add another harness's field beside it:
Claude Code reads more than one without deduplicating, so the payload
arrives twice. One shape serves all three harnesses today; a branch for a
later one goes here, keyed on the harness.

**An advisory hook never emits a blocking decision.** The gate's shape is
`{"decision": "block", "reason": ...}` on stdout.

**Fail open on malformed stdin.** Invalid JSON, valid JSON that is not an
object, and a `tool_input` that is not a dict all mean *no file path was
given*; each returns 0 and does not raise. **The one exception:** a patch
that mentions a draft but whose file headers cannot be read blocks,
because failing open there is a silently inert gate.

**Use `sys.executable` for any subprocess**, never a bare `python` or
`python3`. A name that fails to resolve raises `FileNotFoundError`, which
exits non-zero *without* the block, so the draft lands ungated. Resolve
by name once, at the outermost edge. Where that lookup is this
repository's own code, as in `.opencode/chitragupta/gate.js`, it resolves
`python` on `PATH`'s absolute entries and spawns the absolute path, the
rule
[SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md)
gives for every launch.

**Finish inside the harness's timeout, or block.** A killed hook prints
nothing, which for the gate is a silent pass. So `citation_gate_hook.py`
stops itself first: a write whose drafts total over `MAX_GATED_LINES`
(100,000) is blocked as too large before any gate starts, and a gate
still running at `GATE_TIMEOUT` (20 s, leaving the import probe's 5 s) is
stopped and blocked. The gate is linear in draft length: about 3.5 s at
100k lines of real drafts, half of it the second reading a line-opening
comment gets.

**Tell "could not check" from "checked and failed".** The hook blocks on
any non-zero exit of the gate, and its reason says which it was:

| Gate exit | Meaning | The block says |
| --- | --- | --- |
| 1 | the draft fails: a citekey the ledger does not hold, or holds without a parsed PDF | fix the offending citekey(s) |
| 2 (`GATE_REFUSED_ITS_ARGUMENTS`) | a path names no file, such as the old name of a draft a patch moved | the gate's own line; nothing was checked |
| 3 (`GATE_COULD_NOT_RUN`) | the ledger is there but cannot be read, or there is no project | the gate's own diagnosis; nothing was checked |
| 1, and `sys.executable` cannot import `chitragupta` | the environment, usually a venv never activated | activate it; nothing was checked |

The hook does not import `chitragupta`, so it spells exit 3 itself, and a
test pins it to `EXIT_UNREADABLE` in
`chitragupta/core/corpus/ledger_refusals.py`.

## 📊 What is measured, and what is merely documented

Six trials against this repository's gate hook with a throwaway second
entry beside it, on Claude Code:

| Trial | Tool | Hook stdout | Outcome |
| --- | --- | --- | --- |
| 1 | `Write` | plain text **then** JSON | nothing arrived |
| 1a | `Edit` | JSON only | `additionalContext` arrived |
| 1b | `Edit` | plain text only | nothing arrived |
| 2 | `Edit` | JSON only, gate blocking in the same turn | **both** arrived |
| 3 | `Write` | JSON only | `additionalContext` arrived |
| 4 | `Write` | *never ran*: `command` not on PATH | nothing arrived |

A disk log showed the hook fired in the first five, so their nulls are
delivery failures; in trial 4 nothing was invoked, and from outside the
two look identical. Exec form with the braced placeholder was measured
the same way: the hook received the absolute path, and the gate still
blocked a fabricated citekey.

**Two things rest on measurement alone.** `additionalContext` is not
documented for `PostToolUse` specifically, and the gate's top-level
`{"decision": "block"}` on `PostToolUse` is attested nowhere. Trial 2
proves it works; `tests/test_citation_gate_hook.py` asserts only that the
shape is *emitted*, and nothing here re-checks that the harness *honours*
it. The Windows half of the `python` decision is likewise read off
CPython's `venv` module, not run on a Windows host without Git Bash.

## 🧪 Testing a hook

`.claude/hooks` is held to the same 100% line-and-branch bar as
`chitragupta/`. **A spawned process contributes no coverage**, so a hook
needs both halves:

| | subprocess tests | module tests |
| --- | --- | --- |
| Files | `test_citation_gate_hook.py`, `test_session_start_hook.py`, `test_style_check_hook.py`, `test_code_standards_hook.py`, `test_token_hook.py` | `test_hook_modules.py`, `test_code_standards_hook_modules.py`, `test_token_hook.py` |
| Run the hook as | the harness does | an imported module |
| Prove | the stdin/stdout contract | every branch |

A refactor that broke the stdin envelope would pass the module tests and
fail the subprocess ones. **Instrumenting the children instead is ruled
out**: `tests/test_citation_gate_hook.py`'s `_IS_COVERAGE_BOOTSTRAP`
documents how mixed statement and branch data kill the run at combine
time. A fixture that copies a hook elsewhere must copy its helpers too.

The tests worth having are the negative ones: a write outside
`content/drafts/` or with a non-gated suffix is ignored; each
malformed-stdin shape and a checker crash exit 0; an advisory hook never
emits a blocking decision; **stdout parses as JSON**; and every odd shape
a settings file can arrive in, since a raise there would silence the
whole preflight report.

**No test can start a hook the way the harness does.**
`tests/test_settings_launchers.py` narrows the gap: it reads the live
`.claude/settings.json` and asserts of every entry that it is exec form,
launches `python`, braces every placeholder, and names a script that
exists. Hook tests stay in pytest, where CI runs them, because ones kept
outside the suite rot.

## 🚫 Deliberately not done

- **A dispatcher process** for every `PostToolUse` check: it trades fault
  isolation for a merge problem the harness has already solved.
- **`async: true` on the style hook.** Findings that arrive after the
  agent has moved on defeat their purpose, and whether async output
  reaches the model at all is unprobed.
- **Conditional spawning (`if`) on the gate.** If an older harness skips a
  hook with a key it does not recognise, the gate is silently inert.
  Advisory hooks may use it. The gate may not. The in-script path check
  stays either way.
- **A `jq` dependency.** The hooks are standard-library only, and `jq` is
  not reliably present.
- **A per-hook enable/disable config, or a flag to skip the gate.** The
  gate must not be individually disableable, and a harness-level
  `disableAllHooks` already exists for anyone who needs the escape hatch.

### 🤖 A skill that runs the hook

**Invoking `style_check_hook.py` from a skill is an antipattern.** A skill
has no payload, so it would have to fabricate one and parse the envelope
back out: the dependency arrow backwards, coupled to an output format that
is measured rather than documented. Anything that wants the check calls
`python -m chitragupta.draft style` directly.

**A generic skill wrapping that command is the wrong shape too.** Skills
are matched on user intent, so routing the step through one would make
invocation discretionary again, and a wrapper round one deterministic
command costs a tool call and a context load to save nothing.

**The condition that would flip this:** if the step grows into a
multi-step judgement loop (read the findings, decide, edit, re-check,
log), it *is* a skill, as `agenda-reviser` is for the review agenda's
findings.
