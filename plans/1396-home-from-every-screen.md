# A way back to the webapp's home screen from every screen (#1396)

Status: **design; written 2026-12-03, approved by the owner on 2026-12-03**

**Outcome:** built in PR #1398 (7.8.2). One change on the way: the
name's accessible name is "chitragupta, Home", not "Home", because
axe-core's `label-content-name-mismatch` (WCAG 2.5.3) wants the visible
text in the name.

**Written for** whoever implements #1396 in one PR, released as a
PATCH version (owner, 2026-12-03: "two fix versions", one per issue).

**Assumed:** WA-1 (#1261) is closed: the landing, explorer, reader,
draft and book screens exist, with `TopBar.vue`, `BreadcrumbNav.vue` and
`keys/shortcuts.ts` as on `main` at `7f2148b9a`.

**Not covered here:** the drafts tree and the draft selector, which are
[#1397](1397-drafts-tree.md).

## Intent

From the explorer (`/#/corpus`) and the reader (`/#/paper/<key>`), the
only ways back to the landing are the browser's Back button or editing
the URL. An author who opened a paper should reach Home in one click or
one key, on every screen and at every width, without losing the
conversation or the bound draft.

## Goals

- The top bar's `chitragupta` name links to `/#/` on every screen, with
  the accessible name "Home". Below 900px, where there is no breadcrumb,
  it is a 44px target.
- Every breadcrumb starts with "Home": the explorer reads
  "Home ▸ Corpus", the reader "Home ▸ Corpus ▸ “query” ▸ title", the
  landing "Home" alone.
- `Ctrl+Shift+0` goes home. It is a row in `SHORTCUTS`, so the shortcut
  dialog and Help list it with no extra work.
- Going home keeps the Agent pane, its conversation and the bound draft
  (`AgentHost` is rendered once across screens; nothing here may
  re-mount it).

## Non-goals and anti-goals

- No side-nav: rejected for #1342 on 2026-11-30 (H2).
- No core change and no new route.
- **Anti-goal:** a home link that looks unlike the rest of the top bar.
  The owner rejected the first wireframe's underlined, orange name and
  crumbs on 2026-12-03 because their style did not match the page.

## Item style (owner, 2026-12-03)

As drawn in `wireframes/proposals/home-1396.png` on the
`issue-assets/webapp-layout` branch (`a2dd43a6e`):

- The name keeps its current look (`font-semibold`, no underline, no
  colour change). Hover and focus use the same affordances as the other
  top-bar controls (the focus ring every `IconButton` has; an underline
  on hover only).
- The breadcrumb keeps its current container. Earlier crumbs are links
  in muted text (`text-muted-foreground`), the current crumb is the
  normal text colour at `font-medium`, the `▸` separators stay muted and
  `aria-hidden`. No crumb is coloured or outlined.
- The orange numbered markers in the wireframes are annotations, not
  part of the design.

## Approaches

One sensible way: the name becomes a `RouterLink`, the two screen crumb
lists gain a leading `{ label: "Home", to: "/" }`, and a `home` action
joins the shortcut table. A side-nav was rejected in #1342; the
breadcrumb alone fails on a phone, where it is hidden.

## Left to the builder

- Whether the shortcut handler calls `router.push("/")` directly or
  through the existing action dispatch, following how `search` and
  `help` are wired.
- That `Ctrl+Shift+0` reaches the page on Linux, macOS and Windows
  browsers; if it does not, drop the shortcut and say so in the PR (the
  issue makes it conditional on fitting).

## Success criteria

The issue's, unchanged: one click or key reaches the landing from the
explorer, reader, draft and book screens; every breadcrumb starts with
Home; an end-to-end test shows the conversation and bound draft survive
going home; a 44px target at 375px and no serious or critical axe-core
violation; vitest at 100% line and branch; no citekey generated, guessed
or rewritten.
