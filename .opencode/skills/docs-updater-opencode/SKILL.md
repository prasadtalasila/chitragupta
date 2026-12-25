---
name: docs-updater-opencode
description: Brings chitragupta's documentation up to date with the code, for this repository's developers -- finds the user-facing commits since the last release, checks the page that documents each against the code, retakes every webapp screenshot on a copy of docs/examples/sample-project, re-renders the diagrams, and runs the docs' own checks. Triggers when a developer asks to update, refresh or audit the docs, to retake or refresh the screenshots, or to check the docs after a feature. Writes no draft and cites nothing. Not for the demo recording, which is demo-recorder's. Developer-only -- no wheel, release zip or `chitragupta init` project carries it.
tags: [developer, documentation, screenshots]
metadata:
  audience: developer
---

# docs-updater

A developer tool. You are changing this repository, so
`DEVELOPER-AGENTS.md` governs the session, not `AGENTS.md`. Paths in
this skill are from the project root. The `audience: developer` line
above keeps this skill and its `scripts/` out of every distribution
(see `chitragupta/core/developer_skills.py`). Keep that line.

If the developer asked only for the screenshots, do steps 1, 4, 5 and 7.

## Rules

- **The code is right and the page is wrong**, until you find the code
  is faulty. Then report the fault and leave the page.
- **Check a claim by running it.** Read `--help`, run the command on a
  copy of `docs/examples/sample-project`, or open the screen. Never
  correct a page from memory or from another page.
- **Change what is false or missing, nothing else.** No rewording.
- **A page that a skill reads is an instruction.** On such a page,
  correct only the wrong fact, and name the page in the PR. This lists
  them:

  ```bash
  grep -rhoE 'docs/[A-Za-z/-]+\.md' .claude/skills .claude/skills-common \
    .claude/agents | sort -u
  ```

- **Leave the `docs/WRITE-A-*.md` guides alone.** Report what is stale in
  them, and let the developer decide.
- Never invent a citekey, in a page or in a picture. The sample project
  has five.
- No issue or PR number in a page.

## Steps

1. **Set up.** Work in a branch off `main`, in a checkout with
   `config.toml` (`cp config.toml.example config.toml`) and `npm ci` run
   in `frontend/`. *Done when* `git status` is clean.
2. **List what changed.** Start from the ref the developer names, or
   from the newest release:

   ```bash
   since=$(git describe --tags --abbrev=0 --match 'v*.0' origin/main)
   git log --first-parent --format='%h %s' "$since"..origin/main
   ```

   Read each commit's message and diff, and mark it user-facing or not:
   a command, a flag, a message, a screen, a key, a setting, a file
   chitragupta writes. *Done when* every commit is marked.
3. **Check the pages.** For each user-facing change, find every page that
   states it (grep for the command, the button's label and any count it
   moved), and compare the page with the code. Read
   `.claude/skills/docs-updater/references/pages.md` first: it says which
   page owns which kind of fact, and which counts move. Correct what is
   wrong, and write down the commit, the page and what you did. *Done
   when* every user-facing commit has a page that is right, corrected, or
   reported.
4. **Retake the screenshots.**

   ```bash
   CHITRAGUPTA_PYTHON=$PWD/.venv-full/bin/python \
     bash .claude/skills/docs-updater/scripts/retake.sh
   ```

   It stops if a picture has no test that takes it or no page that shows
   it, builds the webapp, retakes every picture, puts back those that
   differ only in the top bar's version number, and lists the rest with
   how much of each changed. An argument such as `guides` retakes one
   test's pictures. A test that fails here has met a screen that no longer
   works as the docs say: find out which of the two is wrong.
   *Done when* it exits 0.
5. **Look at every picture it lists**, beside the old one (`git show
   HEAD:<picture>`). Under about 0.05% is usually a clock or a date; undo
   it with `git checkout HEAD -- <picture>`, unless a label changed. For
   the rest, check that nothing is cut off, that no host path or home
   folder shows, and that the alt text and the text beside the picture
   still describe it. *Done when* each listed picture is kept, undone or
   its page corrected.
   A new screen needs a picture only where words are not enough. Read
   `.claude/skills/docs-updater/references/pictures.md` to add one, and
   for the few made by hand.
6. **Render the diagrams.** `python3 scripts/render_diagrams.py --sync`
   copies each `mermaid` block of the pages to `docs/diagrams/`. Render
   the ones `git status` then shows, as
   `.claude/skills/docs-updater/references/pictures.md` says. *Done when*
   each changed `.mmd` has a new `.svg` and `.pdf`.
7. **Check.** Run each line on its own:

   ```bash
   markdownlint-cli2 "docs/**/*.md" "*.md" "!docs/examples/*/content"
   mkdocs build --strict -d /tmp/chitragupta-site
   python -m pytest -q -n 8 tests -k "doc or docs or shortcut or cheatsheet or diagram"
   (cd frontend && npm run build)
   ```

   The last fails when the Help bundle passes its cap: use fewer or
   smaller pictures, and do not raise the cap without asking. *Done when*
   all four pass.
8. **Ship it** as a PATCH, by `DEVELOPER-AGENTS.md`'s cycle. In the PR,
   list the commits read, the pages corrected, the pictures that really
   changed, and what you found and left: faults in the code, stale
   `WRITE-A-*` guides, pictures made by hand that need a person.

`docs/images/demo.gif` is not part of this. If the features it shows have
changed, say so, and offer the `demo-recorder-opencode` skill.
