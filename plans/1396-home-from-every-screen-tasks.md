# A way back home from every screen: tasks (#1396)

**Spec:** [1396-home-from-every-screen.md](1396-home-from-every-screen.md),
approved by the owner on 2026-12-03. One branch
(`1396-home-from-every-screen`), one PR, a PATCH bump from 7.8.1 to
7.8.2. Webapp only: `frontend/` and its docs.

Each task starts with a failing vitest, then the change.

1. **The top bar's name links home.** `TopBar.vue`: `chitragupta`
   becomes a `RouterLink` to `/` named "Home", keeping `font-semibold`
   with no colour, underlined on hover only, `inline-flex` so the
   narrow tier's 44px rule applies. Test: the link's name, `href` and
   class on a wide and a narrow bar, and a click from the explorer
   reaching `/`.
2. **Every breadcrumb starts with Home.** `BreadcrumbNav.vue`: the
   explorer's and the reader's crumbs gain a leading
   `{ label: "Home", to: "/" }`; earlier crumbs are muted
   (`text-muted-foreground`), the current one `font-medium`. The draft
   crumb's label is left for #1397. Test: the four screens' crumb text,
   the Home link's `href`, and the classes.
3. **`Ctrl+Shift+0` goes home.** A `home` row in `SHORTCUTS` after
   `Ctrl+Shift+3` (`code: "Digit0"`, `ctrl`, `shift`), handled in
   `AppShell.vue` with `router.push("/")`. Test: the table, `match` on
   both platforms, and the shortcut from the explorer and the reader.
4. **End to end.** `frontend/e2e/home.test.ts` on a copy of the sample
   project: bind a draft and stream a reply, then go home by the name
   from the reader, by the breadcrumb from the explorer, by
   `Ctrl+Shift+0` from the draft and book screens, and at 375px by the
   name with a 44px target; the conversation, the prompt box's
   reply and the bound draft survive each; `axe-core` on the landing at
   1440 and 375px in both themes.
5. **Docs and version.** The e2e file list in `DEVELOPER-AGENTS.md` and
   `frontend/e2e/README.md`, the shortcut facts in the README, and
   `pyproject.toml` at 7.8.2.
