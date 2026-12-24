# 🤖 LLMs and coding agents

Status: **how-to.**

This page is about which coding agent, and which model, to draft with.
chitragupta itself calls no language model: the agent reads a skill, drives
the model, and runs the pipeline's commands. The citekey rule
([SOUL.md](../SOUL.md)) is the same on every agent; they differ in how early
they catch a broken key.

## 🛡 The three checks

Every agent gets the same three checks, all of them calls to one gate
([HARNESS.md](HARNESS.md) has the design):

1. **Self-check.** Each skill tells the model to run `chitragupta draft
   gate` on its draft and fix what it reports. The model can skip it.
2. **Mandatory check.** On Claude Code, Codex and OpenCode, a hook or
   plugin runs the gate after every write the agent makes to a draft
   through its own file tools, and hands a refusal back to the model as
   the tool's result. A write through the shell bypasses it on every
   agent.
3. **Last check.** `chitragupta draft render` runs the gate before it
   writes any format, so a draft with an unknown key never becomes a
   document, whatever the agent.

## 🧰 Setting up a project for each agent

Install the package (`pip install chitragupta-cli`;
[PACKAGING.md](PACKAGING.md) has the other routes), then run
`chitragupta init my-project`, which writes every agent's files into the
one project:

| Agent | What `init` writes for it |
| --- | --- |
| Claude Code | `.claude/`: the skills with their reference files, the hook scripts and `settings.json`, which wires the hooks to `Write` and `Edit` |
| Codex | `.codex/hooks.json`, which runs the same hook scripts on `apply_patch`, and Codex's copy of each skill's `SKILL.md` in `.agents/skills/` |
| OpenCode | `.opencode/`: a plugin that runs the gate after `write`, `edit` and `apply_patch`, OpenCode's copy of each skill's `SKILL.md`, and `opencode.json` |
| Continue | nothing; see below |

`.claude/` is written for every agent and must be kept: it holds the hook
scripts and the only copy of each skill's reference files, which the
other `SKILL.md` copies read by path.

Each agent's config also gets chitragupta's **terminal policy**, which
decides what the agent may run and write. It refuses the commands that
are yours to run, whatever you answer: `corpus sync`, `enrich`, `init`,
`install` and `webapp` ([APPROVAL-MODEL.md](APPROVAL-MODEL.md) has the
rest). Where a config already exists, `init` asks before adding the
hooks and the policy, and keeps your own entries. The policy records the project's path
and the Python that ran `init`, so run `init` again after you move
either.

After scaffolding, put your `.bib` export and PDFs in `papers/`, run
`chitragupta corpus sync`, and run `chitragupta doctor`, which reports a
hook launcher that cannot start and a policy that names another project
or Python.

You can use the agent in its own terminal, as below, or in the webapp's
Agent pane: `chitragupta webapp --agent claude` (or `codex`, 0.173.0 or
later, or `opencode`, 1.19.6 or later, with ripgrep). The skills and the
checks are the same; the webapp binds the agent to one draft at a time
and shows each approval as a card
([web/WRITING-A-DRAFT.md](web/WRITING-A-DRAFT.md)).

### Claude Code

Start `claude` in the project and ask for a draft in ordinary words, or
for a skill by name. The hooks fire with nothing further to set up.
[AGENTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/AGENTS.md)
is the drafting contract; Claude Code reaches it through `CLAUDE.md`.

### Codex

Start `codex` in the project. It reads the same skills from
`.agents/skills/`, and `AGENTS.md` itself.

You have to trust the project's hooks, or neither the mandatory check
nor the terminal policy runs. On the first start Codex shows "Hooks need
review": choose "Trust all and continue". `/hooks` lists them later.
Trust is recorded against each hook's hash, so a hook that changes, for
example after you upgrade chitragupta and run `init` again, needs
trusting again. An untrusted hook fails silently; `chitragupta doctor`
reports one, and `chitragupta draft gate` warns when no hook has checked
a draft since it last changed.

Codex's sandbox needs unprivileged user namespaces; without them every
sandboxed command fails with `bwrap: No permissions to create new
namespace`. Behind llama.cpp's server the mandatory check never fires,
because the server drops the `apply_patch` tool and the model writes
through the shell instead. [LOCAL-MODELS.md](LOCAL-MODELS.md) has the
details and [`examples/codex/`](examples/codex/README.md) a full run.

### OpenCode

Start `opencode` in the project. OpenCode's skills carry an `-opencode`
suffix (`survey-writer-opencode` and so on), because OpenCode also reads
`.claude/skills/` and `.agents/skills/` and would otherwise pick among
same-named copies at random. `.opencode/opencode.json` hides the
unsuffixed names, so keep that file when you add your own settings;
`doctor` reports a deny list that is incomplete.

The plugin needs no trust step. For a local model, add an
`@ai-sdk/openai-compatible` provider, as
[`examples/opencode/`](examples/opencode/README.md) does. In some
containers OpenCode stalls before its first model call;
[HARNESS.md](HARNESS.md) has the workaround.

### Continue

`chitragupta init` writes nothing for Continue. Its CLI reads
`.claude/skills/` and `AGENTS.md`, so a project gives it the skills, but
it has no mandatory check: Continue CLI 1.5.47 loads the hooks in
`.claude/settings.json` and never runs them on a tool call. Only the
self-check and render apply.

## 📊 What was observed

| Agent and model | Self-check | Mandatory check | Last check | Evidence |
| --- | --- | --- | --- | --- |
| Claude Code, Anthropic models | asked | **enforced** on `Write` and `Edit` | enforced | the reference setup: [HOOKS.md](HOOKS.md) |
| Codex, OpenAI models | asked | **enforced** on `apply_patch`, once the hooks are trusted | enforced | a scripted stand-in model: [HARNESS.md](HARNESS.md) |
| Codex, Qwen3.6-35B-A3B on llama.cpp | ran and passed, warned that no hook had checked the draft | **never fired** | enforced | one survey: [LOCAL-MODELS.md](LOCAL-MODELS.md), [`examples/codex/`](examples/codex/README.md) |
| OpenCode, Qwen3.6-35B-A3B on llama.cpp | ran and passed | **enforced**, and refused one write | enforced | one survey: [LOCAL-MODELS.md](LOCAL-MODELS.md), [`examples/opencode/`](examples/opencode/README.md) |
| Continue CLI 1.5.47, Qwen3.6-35B-A3B on llama.cpp | asked | **never fires** | enforced | one write probe: [LOCAL-MODELS.md](LOCAL-MODELS.md) |

"Asked" means the skill tells the model to run the check and nothing
makes it. "Enforced" means the model cannot get past the check. Each
local-model row is a single run on one model over five sample papers.

In both recorded local-model surveys the final draft cited only keys in
the ledger. What differs is when a bad key is caught: with the mandatory
check, at the write that put it there; without it, only if the model runs
the gate itself, or at render.

The warning that no hook checked a draft is easy to miss, and on Codex
the model read past it both times. It also fires after `chitragupta draft
references` rewrites a draft the hook already checked.

How closely a model follows a skill varies from run to run: one Codex
run wrote the dossier files itself instead of running `dossier init`, and
both OpenCode runs played down the verbatim scan's findings. None of
these lapses touched a citekey, and the dossier shows all of them.

A local model needs a large context window: the largest prompts were
about 30,000 tokens on Codex and 44,000 on OpenCode, so a 32k window
overflows within the first few retrievals.

## 🧭 Choosing an agent and a model

Use an agent whose mandatory check fires with your model: Claude Code,
Codex with an OpenAI model and trusted hooks, or OpenCode. For a local
model, OpenCode is the one with a recorded run in which it fired; give
the model at least a 64k window.

With Codex behind llama.cpp, or Continue, run `chitragupta draft gate`
yourself before trusting a draft, and take its "no automatic gate has
checked" warning seriously.

Whatever the agent, read the dossier. It records what the model searched
for and what it kept, which is where a model that skipped steps shows
it.
