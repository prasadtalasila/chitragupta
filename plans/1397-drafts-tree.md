# Drafts as genre ▸ folder ▸ draft, by title, and only drafts with a dossier (#1397)

Status: **design; written 2026-12-03, approved by the owner on 2026-12-03**

**Written for** whoever implements #1397, in one branch and one PR, and
for the owner, whose decisions of 2026-12-03 are recorded below as
theirs.

**Assumed:**

- WA-1 (#1261) is closed, and `main` is at `7f2148b9a` or later.
  `draft dossier list` carries `name`, `draft_missing`, `draft`, `genre`
  and `modified` per dossier (#1342). `draft dossier status --steps`
  returns `StepsEntry` (`known`, `reason`, …) (#1343).
- Every registered verb has `assets/schemas/<group>/<verb>.schema.json`,
  a generated TypeScript type and a standalone validator under
  `frontend/src/api/generated/` (#1275, #1276). A payload change is a
  schema change, regenerated with the existing generator, never by hand.
- The browser computes no domain state (#1274): it groups and sorts what
  the core sends, but never derives a folder or a title from a path.
  `BreadcrumbNav.draftCrumbs` breaks this today (it strips the path to a
  file stem); this plan removes that.

**Not covered here:** the home link and breadcrumbs, which are
[#1396](1396-home-from-every-screen.md). #1397 rewrites the draft crumb's
label (below) but not its "Home" prefix.

**Wireframes:** `wireframes/proposals/drafts-tree-1397.png`,
`draft-selector-1397.png` and `draft-name-1397.png` on the
`issue-assets/webapp-layout` branch (`a2dd43a6e`). The orange numbered
markers are annotations, not design.

## Intent

An author with many drafts finds one by its kind and the shelf it sits
on, sees it by its title rather than its path, and is never shown a
document as a draft unless it has a dossier. Today the top-bar selector
lists `content/drafts/topic/survey.md`, the landing's Drafts tab is a
flat list, and `/#/draft/content/drafts/notes.md` opens a draft screen
for a file with no dossier.

## Decisions

The owner's, 2026-12-03:

1. **Genre ▸ folder ▸ draft.** The top level is the dossier's genre, by
   its display label; the level below mirrors the folders under
   `content/drafts/`; then each draft. A folder appears under every
   genre that has a draft in it. A draft whose dossier records no genre
   sits under "No genre recorded".
2. **Naming.** The top level is called "genre" and the level below
   "folder". Neither is called a collection, which means a corpus
   collection (`cg-collections`, #1211, #1252).
3. **A draft is shown by its title**, in the selector (and, as the
   builder's reading below, in the landing tree too). The title is the
   draft's first heading; the file name is the fallback.
4. **One shared tree on reka-ui's Tree** (option 1 of three). The
   selector stops being a dropdown menu and opens a popover holding the
   same tree.
5. **At 900–1199px the landing shows a "+ New" button instead of the
   genre cards**, as it already does below 900px. It opens the same
   "New draft" sheet of genre cards.
6. **The wireframes' layout at 1440px and 375px is accepted as drawn.**
7. **The draft breadcrumb reads Home ▸ genre ▸ draft title.**
8. **A PATCH version** for this issue, separate from #1396's ("two fix
   versions").

## Approaches considered

| | Approach | Trade-off | Chosen |
| --- | --- | --- | --- |
| 1 | One `DraftTree.vue` on reka-ui's `TreeRoot`/`TreeItem`, used by the Drafts tab and by the selector, which becomes a popover | The full treeview keyboard pattern (arrows, Home/End, expand/collapse, type-ahead) and its ARIA come from the library; the selector is rebuilt | **Yes** |
| 2 | A hand-built tree on `lib/roving.ts` | No new primitive, but the keyboard pattern, ARIA and type-ahead are ours to write and to cover at 100% | No |
| 3 | Keep the selector's dropdown menu with one submenu per genre | Smallest selector change, but not the same tree: folders become a third menu level, submenus are poor on touch and in the phone menu sheet | No |

## The core: two additive fields on `DossierEntry`

`chitragupta/core/draft/dossier/__init__.py`'s `_entry` gains:

- **`folders: list[str]`**: the dossier's `name` minus its last segment,
  split on `/`. A dossier at `topic/sub/x` gives `["topic", "sub"]`; one
  directly under the dossiers root gives `[]`. Taken from the dossier
  name rather than the draft path so it is defined even when the draft
  is missing; the two mirror each other by construction (`find_draft`).
- **`title: str | None`**: `None` when the draft is missing. Otherwise
  the draft's first heading, else the draft's file stem, so the browser
  never falls back on its own:
  - Markdown: the first ATX level-1 heading (`# …`) outside a fenced
    code block, after any YAML front matter.
  - LaTeX: the first `\chapter{…}` or `\section{…}` (starred or not,
    with or without a `[short]` argument), its argument as written,
    trimmed. Nested braces are honoured; other LaTeX inside it is left
    as is.
  - Only the head of the file is read; the cap is the builder's call
    (the first heading in every draft in this repository is within its
    first five lines).

`assets/schemas/draft/dossier/list.schema.json` and the generated type
and validator are regenerated. The PR lists both fields as an additive
schema change. `draft dossier list`'s text output is unchanged.

## The core: two additive fields on `StepsEntry`

`StepsEntry` gains **`title: str | None`**, computed as above, so the
draft screen can name its draft on a deep link or reload without
fetching the dossier list. It also gains **`dossier_missing: bool`**,
true exactly when
`_reason` would return "No dossier for this draft." `known` already goes
false for three different reasons, and the page must not match on the
reason's wording. The `dossier status` schema is regenerated and the
field listed in the PR.

## The webapp

### `DraftTree.vue` (new, `frontend/src/landing/`)

- Props: the dossier entries (drafts only, `draft !== null`), optionally
  the book entries, and a `mode`: `"open"` (the landing) or `"choose"`
  (the selector).
- Builds the tree from `genre`, `folders` and `title` only. Order: genres
  in `genres.json` order; then any other recorded genre (for example
  `research-paper`, which the core knows and `genres.json` lacks, or free
  text from `scope.md`) as its own group labelled by `genreLabel()`,
  alphabetical; then "Book"; then "No genre recorded". Folders
  alphabetical; drafts newest `modified` first. Each genre shows a count.
- The "Book" group has no folders: `BookEntry` carries only `book`,
  `title` and `state`. Books sit directly under it, by `title` (else
  `book`), alphabetical, each with its `state` as secondary text.
- Each draft row: the title as the label; the file name (from
  `draft_relpath`'s last segment, which the core already sends as
  `draft`) and the age as secondary text; the row's `title` attribute is
  the full path. Below 900px the secondary line is dropped and rows are
  44px.
- Groups are collapsible. Below 900px every group starts collapsed
  except the one holding the most recently modified draft; at 900px and
  up every group starts open. Expansion state is not persisted.
- `"open"` mode: activating a draft does what Continue does today (opens
  `ConfirmBind`); activating a book opens `/book/<book>`. No step chip:
  `DossierEntry` has no current step, and adding one is outside #1397.
  The wireframes' chips ("3 Outline") are not built here.
- `"choose"` mode: no books (a book binds nothing), no chips; activating
  a draft binds it.

`ContinueList.vue`'s Drafts tab renders `DraftTree` in place of its
`DraftRow`/`BookRow` list. `DraftRow.vue` and `BookRow.vue` are removed
if nothing else uses them.

### The selector (`shell/DraftSelector.vue`)

- A reka-ui `Popover` (added as a shadcn-vue component under
  `components/ui/popover/`, like the others) replaces the
  `DropdownMenu`.
- Inside: "No draft: reading only" as the first row, the
  `DraftTree` in `"choose"` mode, then "Roll back…" when a draft is
  bound. The rollback dialog must still open only after the popover has
  closed, so focus is not pulled out of the dialog (the reason
  `menuClosed` exists today).
- The trigger shows the bound draft's title, truncated, with the gate
  mark it shows today. To have the title before the popover is ever
  opened, the selector loads the dossier list whenever the binding
  changes to a draft, as well as on open. If the bound draft is not in
  the list, the trigger shows its file name; the list never adds it.
- In the narrow menu sheet (`MenuSheet.vue`) the same component renders,
  with 44px rows.

### Titles elsewhere

Where a page names an existing draft, it uses the core's title (the
steps entry's on the draft screen, the dossier list's elsewhere), with
the path as secondary text: the draft breadcrumb
(`"Home ▸ <genre label> ▸ <title>"`, owner 2026-12-03; the genre crumb
is not a link), `ConfirmBind`'s dialog title, and
`BindBanner`. Where a person is choosing a file name (the new-draft
dialog), the path stays.

### A document with no dossier

- `DraftStepsScreen.vue`: when the steps entry says
  `dossier_missing`, `router.replace("/")` and leave a one-line notice
  on the landing: "`<file>` is not a draft: it has no dossier. Start it
  from a card to create one." The notice is dismissable and shown once.
- The selector lists only dossier drafts (it already reads the dossier
  list; the "append the bound draft" branch goes).

### The landing at 900–1199px

`LandingScreen.vue` shows `GenreCards` only at the wide tier, and the
"+ New" button (today narrow-only) at the medium and narrow tiers. The
button opens the existing "New draft" sheet.

## Constraints

- No citekey is generated, guessed or rewritten (SOUL.md). Nothing here
  touches one.
- No new check is promoted into a gate.
- The 150 KB initial-JS budget: `DraftTree` and the popover load with
  the selector, which is already async; the landing loads them with its
  own chunk.
- #1396 lands first; #1397 rebases onto it. Both touch
  `BreadcrumbNav.draftCrumbs`: #1396 the "Home" prefix, #1397 the label.
- One branch and one PR for the issue, a PATCH version bump, and Python
  and vitest coverage stay at 100%.

## Calls made in writing this up (not the owner's)

- No step chip in the tree (above).
- Genres outside `genres.json` get their own group rather than going
  under "No genre recorded".
- `title` on `StepsEntry` too, and the selector loading the list when a
  draft is bound.
- Books sorted by title, with no folder level.
- #1396 before #1397.

## Left to the builder

- How many lines of a draft the core reads for its title.
- Whether the tree's model is built in a small pure module
  (`landing/tree.ts`) or in the component, as long as it is covered.
- The notice's mechanism (a field on the shell store is the obvious
  one).

## Success criteria

The issue's, plus the owner's additions:

- The landing's Drafts tab and the selector show genre ▸ folder ▸
  draft, the folders matching `content/drafts/`, each draft by its
  title.
- `folders` and `title` on `DossierEntry`, and `title` and
  `dossier_missing` on `StepsEntry`, come from the core's JSON and
  are listed in the PR as additive schema changes.
- A document with no dossier is never listed and never opens the draft
  screen, shown by a test.
- The tree is keyboard-navigable; axe-core finds no serious or critical
  violation; 44px targets below 900px.
- At 900–1199px the landing shows "+ New" and no genre cards.
- vitest at 100% line and branch; Python coverage at 100%.
