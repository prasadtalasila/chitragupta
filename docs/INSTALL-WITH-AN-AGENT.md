# 🤖 Install with a coding agent

Status: **how-to.**

**Written for** someone with no chitragupta yet who would rather let a
coding agent do the install. **Assumed:** an agent that runs shell
commands, such as Claude Code, Codex or OpenCode, and Python 3.12 or
newer on the machine. **Not covered here:** installing by hand, which
[the README's Quickstart](../README.md#-quickstart) and
[PACKAGING.md](PACKAGING.md) cover; and a chat assistant without a shell,
which cannot run the steps.

## 📥 Give the agent the prompt

Either:

- [Download the install prompt](install-prompt.txt) and paste it into the
  agent, or
- paste this one line, which reads the current prompt from the
  documentation site:

  ```text
  Read https://prasad.talasila.in/chitragupta/docs/install-prompt.txt and follow it.
  ```

Start the agent in the folder you want the project to go under, or name
the folder when it asks.

## 🗺 What the agent does

1. Checks the OS, Python, `apt-get`, `sudo`, a GPU and free disk space,
   and reports them.
2. Picks the project folder: the one you name, or `./chitragupta-project`.
3. Asks which optional features you want, with what it found next to
   each: `os-deps` (TeX Live, Pandoc, poppler, ripgrep), `enrich` (topic
   discovery and embeddings, several GB) and `images` (the ai-images
   skill, a GPU and a 15 GB model). If you do not answer, it installs
   none of them.
4. Creates `.venv-full` and runs `pip install chitragupta-cli`, which
   already carries the webapp.
5. Runs `chitragupta install <feature>` for each one you picked.
6. Runs `chitragupta init`, then `chitragupta doctor`, and explains what
   `doctor` found.
7. Gives you the command that opens the webapp.

It stops at the first failed command and shows you the output instead of
working around it. A step that needs `sudo` with a password comes back to
you as a command to run in your own terminal.

## 🌐 Why you start the webapp yourself

Once `chitragupta init` has run, the project's terminal policy reserves
`chitragupta install`, `init` and `webapp` for a person and refuses them
to an agent ([LLM-AGENTS.md](LLM-AGENTS.md)). That is why the agent runs
every `chitragupta install` step before `init`, and why its last step is
a command for you:

```bash
cd <project folder>
source .venv-full/bin/activate
chitragupta webapp --agent claude   # or codex, opencode
```

[Quickstart in the webapp](web/QUICKSTART.md) takes it from there.
