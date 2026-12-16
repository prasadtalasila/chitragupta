# #1505 addendum: the card panel's header in the card column (V1)

Part of PR #1509. Wireframes: branch `issue-assets/webapp-layout`,
`wireframes/proposals/card-panel-height/variants/V1-*.png` (the owner chose
V1, 2026-12-16), with the column placement from `.../card-panel-height/C/`.

## Why

With four card types (Sources, Style, Coverage from #1508, Uncited from
#1505) the panel's header grew to four filter rows and three report lines
above the editor, about 220 px. At 1440×900 with the console open the
editor fell to its 256 px floor and overflowed its pane by 36 px, clipping
its last line, and three e2e tests that click the editor failed. Each new
card type would make it worse.

## Owner decisions

1. **The header moves into the card column**, above the cards, and stays
   there while the cards scroll. The editor starts right under Save. Under
   640 px (the drawer), the header heads the drawer.
2. **Type capsules.** One capsule per type, showing its name only. A click
   toggles the type on or off. On: filled in the type's tone. Off: outlined,
   grey, struck through; its cards are hidden and its filters and report
   are greyed and cannot be used. No checkboxes.
3. **No capsule's text is longer than 10 characters**, counts included. A
   count of 100 or more shows as `99+`.
4. **One menu, `Filters ▾ (n on)`**, holds one section per type: the type's
   capsule (the same toggle), its filter capsules with counts, and its
   report line with its Run button. The status dots and any live message
   (Undo, Add reason, a problem) stay outside the menu.
5. **Filter labels**, renamed to fit decision 3; "Done" means the same for
   every type (the author accepted, dismissed or rejected it):

   | Type | Filters |
   | --- | --- |
   | Sources | All · Weak · Absent · Check · Edited · Done |
   | Style | All · Errors · Warns · Hints · Done |
   | Coverage | Open · Done |
   | Uncited | Bare · Nearby · Done |

## Design

- **Column header, top to bottom:** `Cards · N`, `Filters ▾ (n on)` and
  `Hide ▸`; the row of type capsules; one status line of dots, one per type
  that is on and has a report (Sources' support, Coverage, Uncited), each
  with a short state ("Support 2 d", "Coverage stale", "Uncited
  checking…"); clicking a dot opens the menu at that type's section; then
  at most one line per live message from a type's header (today's
  "Accepted … · Undo", "Rejected … · Undo · Add reason", a type's problem).
- **The menu:** a popover anchored to `Filters ▾`, opening leftwards over
  the editor so its lines are not cut; Esc or a click outside closes it.
  Each section: capsule, filter capsules (the type's existing `multi` and
  `additive` rules unchanged), report line and Run button (the existing
  Run support… and Run coverage… confirmation dialogs). Uncited's line says
  "re-checks after each save" and has no button. Style says "Edit view
  only" and, in Read view, its capsule is disabled.
- **Widths:** the card column stays 320 px wide when the panel is at least
  640 px; the capsules wrap if they must. Under 640 px the same header heads
  the drawer, and `▾ Close` folds the drawer to the header's first two rows.
  The `inline` mode (filter rows shown at windows of 1440 px and more) is
  removed: the menu is the only place filters live, at every width.
- **Hidden strip:** unchanged (Hide ▸, the 30 px strip with per-type counts,
  dots beside line numbers, Ctrl+Shift+7).
- **Persistence:** the existing per-view state (`hidden`, `off`, `filter`)
  is reused unchanged, so a reader's saved choices survive.

## Non-goals

- Changing what any type's filter selects (only labels change).
- Changing a type's report or Run behaviour, dialogs or messages' wording,
  other than moving them.
- The hidden strip, the drawer's breakpoint, or card layout and grouping.

## Left to the builder

- How a type exposes its status dot, its report line and its live messages
  (today one `header` component per type does all three); split it the way
  the existing components make simplest.
- The type tone used for an on capsule (each type already has `tone`).
- Keyboard and screen-reader behaviour of the menu (follow the house's
  existing popovers).
