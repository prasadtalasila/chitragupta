# Which page owns which fact

Each fact has one owner. Correct it there; elsewhere, link to it.

| A change to | Check |
| --- | --- |
| a command, a flag, an exit code, a message | `docs/CLI.md`; `docs/CLI-CHEATSHEET.md` if the command is on it |
| a screen, a pane, a menu, a mark | `docs/web/USER-INTERFACE.md`, then the task page in `docs/web/`; `docs/web/CHEATSHEET.md` |
| a keyboard shortcut | `docs/web/KEYBOARD-SHORTCUTS.md`, from `frontend/src/keys/shortcuts.ts` |
| the first steps in the webapp | `docs/web/TUTORIAL.md`, `docs/web/QUICKSTART.md` |
| a setting | `docs/CONFIG.md`, `config.toml.example` |
| a review aid | `docs/REVIEW.md`, then the aid's own page |
| a skill | `docs/GENRE.md`, `docs/HARNESS.md`, `README.md` |
| a file in a dossier | `docs/DOSSIER.md` |
| installing | `docs/PACKAGING.md`, `docs/WINDOWS.md`, `DOCKER.md` |
| a new page | `mkdocs.yml`'s `nav:` and `docs/INDEX.md` |

The CLI pages and the webapp pages each stand alone and never link to
each other, so they say some things twice on purpose. When one changes,
read the page for the same task in the other category of `mkdocs.yml`.

## Counts that move

A new item changes a number somewhere else. Grep for the old number as a
digit and as a word:

- commands and modes: `docs/CLI.md`, `docs/APPROVAL-MODEL.md`,
  `docs/CODE-STANDARDS.md`
- review aids: `docs/REVIEW.md`, `docs/ARCHITECTURE.md`,
  `docs/FEATURES.md`, `AGENTS.md`
- skills: `docs/GENRE.md`, `docs/INDEX.md`, `DEVELOPER.md`
- diagrams: the table in `docs/DIAGRAMS.md`
- end-to-end test files: `frontend/e2e/README.md`

Several are pinned by a test and several are not, so a green suite does
not prove a count.
