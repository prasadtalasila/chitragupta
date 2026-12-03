# WA-1.2: the webapp shell, the Agent pane and the approval card (#1336)

Status: **design; written 2026-12-01, not yet approved**

Written on branch `1335-harness-approval-facts` (`edeaaab20`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the second of
thirteen plans written in sequence, and it builds on
[plans/1335-agent-session.md](1335-agent-session.md): its routes, its
tab key, its one stream per tab and its event shape are used here as
written there, and none is redefined.

**Written for** whoever implements #1336, one PR at a time, and for the
owner, whose answers of 2026-12-01 to the two questions are recorded at
the end.

**Assumed:** #1335 is merged with the routes of its section G and the
events of its section H; #1276 generates the TypeScript type of
`AgentEvent` into `frontend/src/api/generated/`. #1335's questions are
decided (owner, 2026-12-01): **Q2 (a)**, one stream per tab, carried by
`POST /api/agent/session`, with `POST /api/agent/prompt` answering
`202`; Q1 and Q3 change which calls ask, which the page does not need
to know. #1335's event shape carries the `prompt` kind this plan's Q2
asked for.

**Not covered here:** the Paper pane (#1337); the Corpus pane, the
top-bar search and its `Ctrl+K`, `F3` and `Esc`-clears behaviour
(#1338); wiring the draft selector and the *for this draft* answer
(#1339); the landing page, the explorer and pane widths on screens
other than this one (#1342); the draft-steps rail and the book subway
(#1343). Search opens with `Ctrl+K` (`Cmd+K` on macOS) only, and no
`/` shortcut exists (owner, 2026-12-01, #1338 Q1); this plan binds no
`/`.

## Intent

`chitragupta webapp` opens on a three-pane shell that works from 375px
to a wide desktop, by keyboard alone. Its Agent pane holds the
conversation #1335 runs: the reply streams in place, Stop and New
conversation work, and the session id is shown. When `decide` answers
*ask*, a card blocks the Agent pane until the person answers it, and
nothing on the page answers for them. The first pane proves #1274's
stack end to end under the unchanged CSP, so #1274 closes here.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **Stack**: Vue 3, Vite, shadcn-vue (Reka UI and Tailwind CSS), Vue
   Router with hash routes, Pinia (#1274, owner 2026-11-28 and
   2026-11-30, items 3 and 6).
2. **Three tiers by shell width**: ≥1200px three panes; 900–1199px
   Paper and Agent with Corpus in a drawer; <900px bottom tabs. Hidden
   views stay mounted (#1261, layout decision 2).
3. **Container queries** inside panes; `100dvh`, a fixed header, each
   pane scrolling on its own (#1261, decisions 3 and 4).
4. **Pane widths**: handles with accessible names, `← →` and `Enter`,
   double-click resets, minimums, one shared Agent width, px in
   `localStorage` converted to Reka's percentages (#1261, "Pane widths
   on every screen").
5. **Top bar**: draft selector, Connected / Offline, light / dark /
   system, a docs icon after the theme button opening a Help sheet of
   the shipped docs, converted at build time (#1261, decisions 9 and
   10; #1274, "Responsive requirements").
6. **Streaming** in place, auto-scroll only at the bottom, Jump to
   latest (#1261, decision 13); SSE over `fetch`, never `EventSource`
   or a WebSocket (`plans/1262-webapp-foundation.md`, "Streaming").
7. **The approval card** blocks the Agent pane, has no timeout, offers
   only *once* or *deny* for a sign-off, and is keyboard-operable and
   announced (#1336; `docs/APPROVAL-MODEL.md`, "In the webapp").
8. **Shortcuts**: #1261's table, modifier keys only, `Cmd` for `Ctrl` on
   macOS except `Ctrl+Shift+1/2/3`; checked in Chrome, Firefox and
   Safari (#1261, decision S2 and "Keyboard shortcuts").
9. **WCAG 2.2 AA**, 44px targets below 900px, `prefers-reduced-motion`,
   `axe-core` as an MPL-2.0 devDependency run through `page.evaluate`
   (#1261, decisions 6 to 8; #1274 item 5).
10. **≤150 KB gzipped initial JS**, checked in CI (#1274 item 7).
11. **Disabled actions** keep their accessible name and say only "Not
    yet available in the webapp"; nothing names an issue or a PR
    (#1261, owner 2026-12-01).
12. **Every WA-1 PR is a PATCH**; the MINOR goes on the PR that closes
    #1261 (#1261, owner 2026-12-01).

## The stack decision, recorded

\#1274's first checklist item asks for the decision to be recorded "in
the WA-1 plan". WA-1 is planned per sub-issue, and this is the
sub-issue that closes #1274, so it is recorded here.

- **Chosen:** a Vue 3 single-page app built by Vite into
  `assets/webapp/app/`, with shadcn-vue components copied into
  `frontend/src/components/ui/` (Reka UI for behaviour and ARIA,
  Tailwind compiled to one static stylesheet), Vue Router with hash
  history, and Pinia. The browser computes nothing from the domain: it
  reads payloads (#1275, #1276) and shows text the core wrote.
- **Rejected:** HTMX with Jinja2 partials (first recommended; superseded
  by the owner for the three-pane UX); vanilla UMD with Preact and htm
  (too much hand-written JS for about forty views); Python UI
  frameworks, NiceGUI, Reflex, Shiny, Panel and Gradio (each needs a
  WebSocket, most need `eval` or their own server; FastHTML uses
  session cookies); Streamlit (a WebSocket, its own server outside the
  middleware, cookie-based XSRF, a re-run-the-script model that suits
  neither a long-running agent nor a Stop button, and a looser CSP);
  enabling a WebSocket for a framework that needs one (the token could
  not travel in a header, handshakes are exempt from CORS, and a frame
  parser would sit before authentication). The reasons are #1274's and
  the owner's comment there.

## A. Component structure

Everything is under `frontend/src/`. Pure modules hold the logic, so
vitest reaches every branch without a browser; components wire them to
the DOM. Each file stays inside ESLint's C1 and C2 limits
(`frontend/eslint.config.js:18-19`: 25 statements, 250 lines).

| Path | Holds |
| --- | --- |
| `App.vue` | `AppShell` and the router view; replaces today's `<main>` wrapper (`App.vue:6-8`) |
| `shell/AppShell.vue` | skip link, `TopBar`, the tier layout, the three pane hosts, the shortcut listener |
| `shell/WideLayout.vue`, `MediumLayout.vue`, `NarrowLayout.vue` | one per tier: a Reka `SplitterGroup` of three panels; one of two plus the Corpus `Sheet`; `Tabs` with three triggers at the bottom |
| `shell/PaneHandle.vue` | the resize handle: accessible name, `Enter`, double-click |
| `shell/TopBar.vue` | brand, project name, `DraftSelector`, `ConnectionIndicator`, `ThemeToggle`, the docs button; on narrow, a menu `Sheet` holding the selector and the theme button |
| `shell/DraftSelector.vue`, `ConnectionIndicator.vue`, `ThemeToggle.vue` | one control each |
| `shell/HelpSheet.vue`, `HelpArticle.vue` | the Help sheet, loaded on first open |
| `shell/ShortcutDialog.vue` | the shortcut list, loaded on first open |
| `panes/CorpusPane.vue`, `PaperPane.vue` | placeholders: a heading and "Not yet available in the webapp." |
| `panes/AgentPane.vue` | header, conversation, card, prompt box; the pane's empty, loading, error and offline states |
| `agent/AgentHeader.vue` | title, session id with a copy button, the "waiting for you" badge, New conversation |
| `agent/ConversationList.vue`, `ConversationItem.vue` | the items, Jump to latest |
| `agent/PromptBox.vue` | the text box, Send, Stop, prompt recall |
| `agent/ApprovalCard.vue` | the card (G) |
| `agent/reduce.ts` | pure: `applyEvent(state, event)` |
| `api/client.ts` | `getJson` as today, plus `postJson` and `openStream`, all through one `request` |
| `api/agent.ts` | the five #1335 routes, typed with the generated `AgentEvent` |
| `lib/sse.ts` | pure: the SSE field parser |
| `lib/storage.ts` | `localStorage` and `sessionStorage` reads and writes that never throw, moved out of `client.ts:16-38` |
| `layout/tiers.ts`, `layout/sizes.ts` | pure: the tier of a width, and px to percentages |
| `keys/shortcuts.ts` | pure: the table and `match(event, platform)` |
| `composables/useShellWidth.ts`, `useStickToBottom.ts`, `useShortcuts.ts` | `ResizeObserver`, `IntersectionObserver`, the one `keydown` listener |
| `stores/*.ts` | the Pinia stores (B) |
| `components/ui/{resizable,tabs,sheet,dialog,tooltip}/` | shadcn-vue copies, each added in the slice whose view first uses it |

`views/StatusView.vue` and its test go: the project name and version
move to the top bar, from the same `GET /api/status`.

**Tooltip is a fifth component.** #1274 lists Resizable, Tabs, Sheet
and Dialog; #1336 requires a tooltip on every icon-only item. A
`title` attribute shows on hover only, never on keyboard focus, so it
fails that requirement; shadcn-vue's `Tooltip` (Reka) shows on both.

**Icons** come from `lucide-vue-next` (ISC, on the allowlist at
`vite.config.ts:9`), the library `components.json:12` already names,
imported one icon at a time.

## B. State: the Pinia stores

**Options.** (a) Pinia stores; (b) module-level `reactive` singletons;
(c) state in components, passed by props. **Chosen: (a)**, decided by
\#1274 item 6. It also settles the one hard requirement: the agent's
stream and conversation must outlive any component, so they belong to a
store, not to `AgentPane`.

| Store | State | Actions |
| --- | --- | --- |
| `connection` | `project`, `version`, `link` (`connecting`, `connected`, `offline`) | `loadStatus()`; `link` is set by `agent` |
| `agent` | `tab`, `session` (the last `session` event), `items`, `pending` (approval events in arrival order), `answering` (request ids in flight), `lastSeq`, `draftText`, `history`, `problem`, `superseded` | `attach()`, `send()`, `stop()`, `startNew()`, `answer(request, answer)`, `recall()` |
| `layout` | `tier`, `narrowTab`, `agentWidth` (px, shared), `sizes` and `collapsed` per screen | `setWidth()`, `resize()`, `toggle()`, `reset()` |
| `theme` | `mode` (`light`, `dark`, `system`) | `cycle()`; writes `data-theme` on `<html>` |
| `shell` | `helpOpen`, `helpDoc`, `shortcutsOpen`, `corpusDrawerOpen`, `menuOpen` | open and close |

`agent.items` is built only by `reduce.ts`'s `applyEvent`, one pure
function per event kind, so the reducer is tested event by event with
no DOM. Each store is tested with a real `createPinia()`; no
`@pinia/testing` dependency.

**What the reducer does with #1335's kinds:**

| `kind` | Effect |
| --- | --- |
| `session` | replaces `session`; a new `session_id` (after New conversation) clears `items` and `pending` |
| `prompt` | adds the user item for `turn` with `text`, unless the page already holds it |
| `text` | appends `delta` to the open text item for that `agent`, or opens one |
| `command` | adds a collapsed command item keyed by `call` |
| `result` | attaches `output`, `ok`, `truncated` to the command item with that `call` |
| `approval` | appends to `pending` unless its `request` is already there |
| `answered` | removes the request from `pending` and `answering`; adds a line ("You allowed this once", "You denied this") |
| `refusal` | adds a refusal item with `message` and `by` |
| `turn_end` | closes open text items; adds an end marker (`done`, `interrupted`, `error`) |
| `error` | adds an error item; `fatal` sets `problem` |
| `closed` | `superseded` sets `superseded`; `server_stopping` sets `link` to `offline` |

An event whose `seq` is at or below `lastSeq` is dropped, so a replay
after a reconnect adds nothing twice. A `session` event with a new
`session_id` resets `lastSeq` along with the items.

## C. The stream on the page

**The tab key.** On first load the page makes `crypto.randomUUID()`
(36 characters of hex and `-`, inside #1335's `[A-Za-z0-9-]{1,64}`) and
keeps it in `sessionStorage` as `chitragupta.agent.tab`. The page is a
secure context on `127.0.0.1`, so `randomUUID` exists. The last
`session_id` seen is kept as `chitragupta.agent.session` and sent as
`resume`; New conversation removes it.

**Attaching.** `agent.attach()` calls `openStream("/api/agent/session",
{tab, resume})`: a `fetch` `POST` with the bearer header, whose body is
read through `TextDecoderStream` and fed line by line to `lib/sse.ts`.
The parser handles `id:`, `event:`, multi-line `data:`, comment lines
(the 15-second keepalive) and a final unterminated block; it never
evaluates anything, and each `data` is `JSON.parse`d into the generated
`AgentEvent` type. `client.ts:57` says it holds the only `fetch` in the
app; `request()` keeps that true.

**Reconnecting.** When the stream ends or fails without a `closed`
event, `link` becomes `offline` and the store re-attaches after 1, 2, 4
and 8 seconds, then every 10 seconds. The first four tries fall inside
\#1335's 30-second grace, so a short drop keeps the process, and the
server's replay (the current turn and every pending approval) rebuilds
what the page missed. An answer of `401` or `403` stops retrying and
shows the no-token text `StatusView.vue:8-16` uses today.

**A duplicated tab.** #1335 sends `closed` (`superseded`) to the older
stream. That tab stops retrying and shows "This conversation is open in
another tab", with a button that makes a new tab key and attaches
afresh.

**After a reload** the page has only what the replay sends: the current
turn and the pending cards. Earlier turns are not shown; the agent
still has them in its context, and the pane says so above the first
item. The replay starts with the turn's `prompt` event (#1335 H, Q2),
so the current turn shows with the question it answers.

## D. The shell layout

**The tier** comes from `layout/tiers.ts`:

```ts
tierFor(width, corpusPx, agentPx): "wide" | "medium" | "narrow"
```

`wide` when `width ≥ 1200` and the Paper keeps its 380px minimum beside
both side panes and two handles; `medium` when `width ≥ 900` and the
Paper keeps 380px beside the Agent; `narrow` otherwise. The fixed
thresholds are #1261's decision 2; the extra test is its pane-width
rule 2 ("the side panes keep their widths until the reader reaches its
minimum, and then the screen moves to the next tier"). With the
defaults (Corpus 260px, Agent 380px) the thresholds govern; a person
who widens the Agent to 700px drops to two panes at 1340px.

*Superseded by #1385:* the tier is chosen from the panes' minimums, and
saved widths that do not fit beside the Paper's minimum are shrunk to
fit, so no saved width moves a pane into the drawer.

The width is the shell's own, from a `ResizeObserver` on `AppShell`'s
root, not a media query, as decision 3 asks. The tier is written as
`data-tier` on the shell, which the 44px rule and the tab bar's CSS
key on.

**Keeping the panes mounted across tiers.** Options considered:

- (a) Re-render the panes inside each tier's layout. Each change of
  tier unmounts them, losing the scroll position, the text box's
  selection and the focus.
- (b) One grid whose CSS changes by tier, with hand-written handles.
  Keeps the DOM, but drops Reka's `Splitter`, which #1261 names.
- (c) Render each pane once, in `AppShell`, inside `<Teleport defer
  :to="hostFor(pane, tier)">`; each tier's layout renders only empty
  host elements. When the target changes, Vue moves the pane's nodes
  and keeps its instance.

**Chosen: (c).** The hosts in the Corpus `Sheet` and in each `Tabs`
panel use Reka's `forceMount`, so they exist while closed and a pane
inside them stays mounted and `hidden`. The stream does not depend on
it either way, since it lives in the `agent` store (B). A vitest test
counts `AgentPane`'s mounts across `wide → medium → narrow → wide` and
expects one.

**Pane widths** (`layout/sizes.ts`, the `layout` store):

- Saved in `localStorage` as px: `chitragupta.layout.agent` (one value
  for every screen) and `chitragupta.layout.<screen>.<pane>` and
  `.collapsed` per screen. This screen's name is `workspace`.
- On every shell resize, the stored px become Reka percentages, so the
  side panes keep their width and the Paper takes the difference.
- Minimums: Corpus 200px, below which it snaps to a collapsed strip;
  Paper 380px, never collapsible; Agent 280px, below which it snaps to
  a strip that shows a dot while `session.state` is `running`.
- `PaneHandle` gives each `SplitterResizeHandle` its name ("Resize
  Corpus pane", "Resize Agent pane"), resets the default on
  double-click, and toggles collapse on `Enter` unless Reka already
  does (fact R3).

**Placeholders.** Corpus and Paper show their pane heading and "Not yet
available in the webapp." On medium, a Corpus button at the start of
the Paper pane's header opens the drawer; on narrow, the bottom tabs
are Corpus, Paper and Agent, and the active one is the route's `pane`
query (`/#/?pane=agent`), so a pane is linkable (decision 15).

**Where this screen lives.** This plan builds it at `/#/`. #1342 then
moves it, with its `?pane=` query, to `/#/workspace`, puts the landing
at `/#/` and gives each screen its own tabs below 900px (1342 A); #1343
retires `/#/workspace` with a redirect (1343 plan, "The workspace
retires").

## E. The top bar

- **Brand and project name**, from `GET /api/status`.
- **Draft selector.** Built here, wired by #1339. It shows the scope
  from the last `session` event: "No draft: reading only" for `read`,
  or the draft's path for `draft:<path>`. Its menu is not wired, so it
  is `aria-disabled="true"`, not `disabled`: it stays focusable, keeps
  its name ("Draft the conversation may write"), and its tooltip says
  "Not yet available in the webapp". A `disabled` button gets no
  pointer or focus events, so its tooltip could never show.
- **Connected / Offline**, from `connection.link`: a dot and a text
  label at every width (decision 9 asks for the label on phones too).
  `connecting` reads "Connecting".
- **Theme**, one button cycling light, dark and system, named for the
  current mode ("Theme: system"). The mode goes in `localStorage` as
  `chitragupta.theme` and onto `<html>` as `data-theme`, set in
  `main.ts` before mounting. `tokens.css:2` already uses `color-scheme:
  light dark` with `light-dark()`, so a rule per mode setting
  `color-scheme` switches every token; `base.css:4`'s `dark` variant
  becomes "`data-theme=dark`, or `system` under a dark preference".
  No style attribute is written.
- **Docs**, a `?` button after the theme button, opening the Help sheet
  (I).
- **Below 900px** the selector and the theme button move into a menu
  `Sheet` behind a ☰ button, as the phone wireframe shows; the
  indicator and the docs button stay.

Every icon-only button has an `aria-label` and a `Tooltip` with the
same words.

## F. The Agent pane

**Header**: "Agent", the session id (first eight characters, the whole
id in its tooltip and a "Copy session id" button), the "waiting for
you" badge while `pending` is not empty, and New conversation.

**New conversation** asks first, in a `Dialog`: "Start a new
conversation? The agent forgets this one, and any card waiting is
denied." It then calls `POST /api/agent/new`; the `session` event that
follows clears the pane. It is a button only (S2).

**The conversation.** Text is shown as plain text with `white-space:
pre-wrap`, never as HTML or Markdown: agent output can quote a parsed
passage, which is untrusted, and the ESLint rule `vue/no-v-html` is set
to `error` everywhere except `HelpArticle.vue` (I). A command item is a
`<details>` whose summary is the `subject` and whose body is the
result, with "(output truncated)" when `truncated`. A subagent's items
carry a "subagent" label. Refusals show `message`. Turn ends show
"Stopped" or "The turn ended with an error" when not `done`.

**Scrolling** (decision 13): `useStickToBottom` watches a sentinel
after the last item with an `IntersectionObserver`. While it is
visible, each update scrolls to the bottom; otherwise the update
leaves the scroll alone and shows Jump to latest. Scrolling uses
`behavior: "auto"` under `prefers-reduced-motion: reduce`.

**The prompt box**: a `<textarea>` labelled "Message the agent".
`Ctrl+Enter` (`Cmd+Enter` on macOS) sends; `Enter` is a new line. `↑`
in an empty box recalls the last prompt, kept in the store for the
tab's life. Send is disabled while a turn runs (the route would answer
`409`) or a card waits; Stop is shown while a turn runs and calls
`POST /api/agent/interrupt`. A `404` from the prompt route re-attaches
and sends once more.

**The four states:**

| State | When | Shows |
| --- | --- | --- |
| loading | `connecting` with no `session` yet | "Starting the agent…" |
| empty | `idle` with no items | what the agent can do, and that it asks before writing |
| error | `problem` set (a fatal `error`, a refused start) | the message and Try again (attach again) |
| offline | `link` is `offline` | "The server is not answering. Trying again…" over the last items |

## G. The approval card

**What it shows**, all from the `approval` event (#1335, H): a heading,
"Allow this command?" or, for `reason` `sign_off`, "Sign-off"; for a
sign-off, `card` (the core's text, such as "This records that YOU
approved outline …"); the `subject` in a `<pre>` that wraps and is
never truncated; "Draft" (`draft`, or "none: reading only"); "Why"
(`why`); the agent's `last_lines`. The page maps no reason to words of
its own beyond the heading: "Grants and card text belong to `core/`"
(`docs/APPROVAL-MODEL.md`, "Later", rule 3).

**Answers** are the buttons named in `answers`, in the order `once`,
`draft`, `conversation`, `deny`, labelled Once, For this draft, For
this conversation and Deny. Until #1339 adds `draft`, that button does
not appear; a sign-off gets `["once", "deny"]` from the server, so its
card cannot offer more. The page never adds an answer the event does
not list, and the route refuses one (`422`).

**Blocking.** Options considered:

- (a) A modal `Dialog` over the page. It blocks the Paper and Corpus
  too, and the person may need the paper to decide.
- (b) A card inside the Agent pane, with the rest of the pane `inert`.

**Chosen: (b)**, which is what "blocks the Agent pane" says and what
the wireframe draws: the card sits above the prompt box, and the
conversation, the prompt box and Send are `inert` and dimmed. `inert`
takes them out of the tab order, the pointer and the accessibility
tree at once. Stop and New conversation stay usable, because each
ends in a refusal: #1335 answers a pending request *deny* when the
turn is interrupted or the process stops (its G, and the `refusal`
event's `by` values).

**Focus.** The card is `role="alertdialog"` with `aria-labelledby` on
its heading and `aria-describedby` on the subject and the reason. It
sits in Reka's `FocusScope` with `loop` and without `trapped`: `Tab`
and `Shift+Tab` cycle within the card, and the person can still click
or press `Ctrl+Shift+1/2` to reach another pane, which a trapped scope
would pull back from. `Ctrl+Shift+3` while a card waits focuses the
card. Initial focus goes to the card itself (`tabindex="-1"`), never
to an answer, so a key pressed as the card appears answers nothing.
`Esc` does not answer and does not close the card. Neither does
`Ctrl+Enter`, which only sends from the prompt box. After an answer,
focus goes to the next card, or back to the prompt box.

**Announcement.** If focus is inside the Agent pane, or on `<body>`,
when the card appears, the page moves focus to it, and a screen reader
reads the alertdialog's name and description. If focus is in another
pane, the page does not take it: an assertive live region in the Agent
pane says "The agent is waiting for your answer: <heading>. Press
Ctrl+Shift+3 to answer." The badge's text is in a polite live region as
well, so it is announced on narrow screens where the pane is a
background tab. On narrow, the Agent tab trigger shows a dot and its
name gains "(waiting for you)".

**No timeout.** The page holds no timer for a card. A card leaves only
on an `answered` event for its request, or when a `session` event with
a new id clears the conversation. A failed `POST /api/agent/approval`
keeps the card and shows the error beside the buttons, which stay
usable; a `404` means the server already settled the request (a
closed stream, an interrupt), so the card is removed with "This request
was already settled". While an answer is in flight the buttons are
`aria-disabled`, so a double click sends one answer.

**Several pending.** A subagent can ask while another call waits. The
card shows the oldest, with "1 of 2"; the rest follow in order.

**After a reload** the replay re-sends every pending `approval` event,
so the card comes back unanswered.

## H. Keyboard shortcuts

`keys/shortcuts.ts` holds #1261's table as data, and `match(event,
platform)` returns the action or nothing. `useShortcuts` installs one
`keydown` listener on `window` in the capture phase, so a shortcut works
inside a text box, and calls `preventDefault` only for a match.

- **Keys by `event.code`** for the pane shortcuts (`Digit1` to
  `Digit3`), because `Shift+1` gives `!` on a US layout and other
  characters elsewhere; by `event.key` for the rest.
- **The platform** is macOS when `navigator.userAgentData?.platform`,
  or failing that `navigator.platform`, starts with `Mac`. There `Cmd`
  replaces `Ctrl`, except for `Ctrl+Shift+1/2/3`.
- **What this issue binds**: `Ctrl+Shift+1/2/3` (focus the pane, or
  switch the tab on narrow; Agent focuses the card when one waits,
  else the prompt box), `F1` (Help), `Ctrl+/` (shortcut list), `Esc`
  (close the open sheet or dialog, else leave a text box for its
  pane), `Ctrl+Enter` (send, in the prompt box), `Ctrl+.` (stop), `↑`
  in an empty prompt (recall), and `← →` and `Enter` on a handle
  (Reka and `PaneHandle`).
- **Not bound yet**: `Ctrl+K` and `F3`/`Shift+F3` belong to search
  (#1338). Until then they keep the browser's meaning, and the
  shortcut list shows them as "Not yet available in the webapp".
- **The shortcut list** is a `Dialog` rendering the same table, so the
  list and the bindings cannot disagree.

No single-character shortcut exists, so WCAG 2.1.4 needs no off switch.

## I. The Help sheet

**Options.** (a) An `<iframe>` of static help pages: the CSP's
`frame-ancestors 'none'` (`_middleware.py:15-16`) forbids framing, even
from the same origin. (b) A Markdown parser in the page: it adds the
parser's weight and renders at runtime. (c) Convert at build time, and
fetch one HTML fragment per page when it is opened. **Chosen: (c)**, as
\#1274 decided ("converted to static HTML at build time").

- **Which pages**: those in `mkdocs.yml`'s `nav` (line 127), the
  docs site's own list, read by a Vite plugin in
  `frontend/build/help-docs.ts` with the `yaml` package (ISC,
  devDependency; unknown tags kept as strings).
- **Conversion** with `markdown-it` (MIT, devDependency) and `html:
  false`, so raw HTML in a doc is escaped. A `mermaid` fence preceded
  by `<!-- diagram: <name> -->` becomes an `<img>` of
  `docs/diagrams/svg/<name>.svg`, the export that
  `scripts/render_diagrams.py` keeps in sync; an image is copied
  beside the fragments; a link to another nav page becomes an in-sheet
  link (`/#/?help=<slug>`); other links open in a new tab with
  `rel="noopener noreferrer"`. Table alignment becomes a class, since
  `markdown-it` writes it as a `style` attribute that `style-src
  'self'` refuses.
- **The build fails** on any fragment holding `style=`, `<script`, an
  `on…=` attribute or a `src` that is not relative, and when the help
  folder exceeds a size cap set from the first measurement (fact R6).
- **Output**: `assets/webapp/app/help/index.json` (titles and slugs)
  and `help/<slug>.html`, served by the existing static mount
  (`_app.py:24`). No route, no network, no CSP change.
- **Rendering**: `HelpArticle.vue` puts the fragment in with `v-html`.
  It is the only `v-html` in the app (ESLint allows it in that file
  alone), and its input is built from the repository's own docs and
  checked at build time, never from the agent, the ledger or a request.

## J. Accessibility and motion

- **Landmarks**: `<header>` for the top bar, `<main>` for the panes,
  each pane a `<section aria-labelledby>` on its heading, the bottom
  tabs a Reka `TabsList` (a `tablist`), labelled "Panes".
- **Skip link**: the first focusable element, "Skip to the Agent pane",
  visible on focus.
- **Visible focus**: the `outline-ring/50` base rule (`base.css:28`)
  raised to a 2px ring with offset, checked for contrast in both themes.
- **44px targets** below 900px: a `[data-tier=narrow]` rule giving
  buttons, links, tab triggers and inputs `min-height` and `min-width`
  of 44px (WCAG 2.5.8 asks for 24px; #1261 asks for 44).
- **Motion**: transitions and the sheet's slide use Tailwind's
  `motion-safe:` variant, so under `reduce` they do not run.
- **Contrast**: `axe-core` runs once per theme (L).

## K. The 150 KB budget

**The measure.** `build.manifest: true` in `vite.config.ts`;
`frontend/build/bundle-size.ts` reads the manifest, walks the entry's
static `imports` (not `dynamicImports`), gzips each chunk at level 9
with `node:zlib`, and fails above 150,000 bytes. It prints each chunk
and the total. The pure walk is tested in vitest, and `build/` joins
coverage's `include` (`vite.config.ts:74`), so it is held to 100%.
`npm run size` runs it; CI's `frontend` job runs it after the build
(`ci.yml:251-252`), and `scripts/check_local.sh` gains the same step
after line 154, since `tests/test_check_local.py` pins the pair.

**The plan for staying under it.** #1274 measured 47 KB: 35 KB entry,
12 KB status view. The rough adds, each to be measured in its slice's
PR:

| Part | Estimate (gzipped) |
| --- | --- |
| Today's entry (Vue, router, client) | 35 KB |
| Pinia | 3 KB |
| Reka parts (Splitter, Tabs, Dialog and Sheet, Tooltip with Floating UI, FocusScope) | 25–35 KB |
| Icons, one by one | 2 KB |
| Shell, stores, Agent pane, card, SSE, shortcuts | 15–20 KB |
| **Initial total** | **80–95 KB** |

What keeps it there:

- the Help sheet, the shortcut dialog, the New conversation dialog and
  the menu sheet load on first open (`defineAsyncComponent`);
- no Markdown parser, YAML parser or `axe-core` in the page: they are
  build- or test-time devDependencies, and the licence plugin
  (`vite.config.ts:41-58`) would fail a bundled MPL-2.0 `axe-core`;
- icons are imported by name, never the whole set;
- each slice's PR states the measured total, and a slice that moves it
  by more than 15 KB says why.

## L. The smoke test

`frontend/e2e/app.test.ts` keeps its harness (`startServer` at `:30`,
`watchedPage` at `:51`, which already fails on a CSP refusal, a console
error or a failed request) and gains:

- **A fake agent.** The server starts with `--agent claude` and a
  `PATH` whose first entry holds a `claude` script that runs
  `tests/webapp/agent/fake_claude.py` from #1335 S4 with
  `sys.executable`. This plan extends the fake with scenarios chosen by
  the prompt's text: a slow reply; a call that asks (`python -m
  chitragupta.draft dossier init content/drafts/x.md` under `read`); a
  sign-off (`python -m chitragupta.draft spec sign content/drafts/x
  --by "A Person"`); `ls`, which asks as `other_program` and, answered
  *once*, returns a result. No real model and no real write.
- **Viewports** 1440, 1024, 768 and 375px: the tier, the pane count,
  the drawer and the tabs; `scrollWidth ≤ clientWidth` on the page; and
  a reply that keeps streaming across each change, with the same text
  box content.
- **Keyboard**: handles move by `←` `→`, `Enter` collapses, and the
  size survives a reload; each shortcut from a focused text box.
- **The card**: it appears, the pane behind it is `inert`, `Tab`
  cycles inside it, it is still there after a minute's wait (vitest's
  fake timers carry the longer wait), a sign-off shows two buttons,
  *deny* produces a refusal and *once* a result.
- **States and checks**: the four Agent states (offline by stopping
  the fake mid-stream); landmarks, the skip link, a visible focus ring,
  44px boxes at 375px, and `reduce` motion via
  `page.emulateMediaFeatures`.
- **`axe-core`**, read from `node_modules/axe-core/axe.min.js` and run
  with `page.evaluate(source)` then `axe.run()`, in both themes and at
  1440 and 375px, with the card open; any `serious` or `critical`
  violation fails. No `addScriptTag`, which `script-src 'self'` would
  refuse.

## Facts to measure first

No new harness fact: the page relies only on #1335's events and routes,
whose harness facts that plan measures (its M1 to M8). The facts below
are about browsers and the component kit. Each is measured in the
slice that first relies on it, in the smoke test where it can be, and
recorded in the PR and in `frontend/e2e/README.md` (new).

| # | Fact | How |
| --- | --- | --- |
| R1 | `Ctrl+Shift+1/2/3`, `Ctrl+/`, `Ctrl+.` and `F1` reach a capture-phase listener in a focused `<textarea>`, and `preventDefault` stops the browser's own action (Help on `F1`) | the smoke test in Chrome; the same test in Firefox (S6); by hand in Safari (Q1) |
| R2 | `Esc` and `Cmd+.` do not end an open `fetch` stream in any of the three (older browsers aborted requests on `Esc`, and Safari treats `Cmd+.` as cancel) | press each during a slow reply and check the reply continues |
| R3 | Reka's `SplitterResizeHandle` supports `←` `→`, and whether it handles `Enter`; its `aria-valuenow` follows | vitest on the copied component; `PaneHandle` adds `Enter` if not |
| R4 | `<Teleport defer>` with a changing `to` keeps the instance, also into a `forceMount`ed `Sheet` and `TabsContent` | a mount counter in vitest, and the smoke test's streaming-across-tiers check |
| R5 | `axe` run through `page.evaluate` raises no `securitypolicyviolation` | the existing CSP listener in `watchedPage` |
| R6 | the Help folder's size, images and diagram SVGs included | the build prints it; the cap is set from it |
| R7 | the initial JS of each slice | `npm run size` |

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, every local check run,
and the docs each touches swept. Slices S1 and S2 need only #1276's
generator; S3 onward needs #1335 merged.

### S1. The budget check and `axe-core`

- **Scope and files:** `frontend/build/bundle-size.ts`,
  `vite.config.ts` (`manifest`, coverage `include`), `package.json`
  (`size`; `axe-core` pinned as a devDependency), `ci.yml`'s
  `frontend` job, `scripts/check_local.sh`; `e2e/app.test.ts` runs
  `axe` on today's status page; `THIRD-PARTY-NOTICES.md` gains
  "Development-only npm tools", saying `axe-core` is MPL-2.0 and never
  shipped; DEVELOPER-AGENTS.md's e2e paragraph (line 680) names the
  check.
- **Tests first:** the manifest walk counts static imports and skips
  dynamic ones, on a fixture manifest; it fails at 150,001 bytes. The
  `axe` step fails on a page with a seeded critical violation (a button
  with no name, in a test-only page), then passes on the real one.
- **Done:** "Initial JS stays at or under 150 KB gzipped, checked in
  CI"; "`axe-core` runs in the smoke test" for the page that exists;
  #1274's "`axe-core` is pinned … with its MPL-2.0 licence recorded".
- **Built on 2026-12-02 (no bump; the issue's one PR bumps).** Where it
  differs from K and L, and what S2 to S6 rely on:
  - **An entry beside the module.** `build/bundle-size.ts` holds the
    pure walk (`initialFiles`), the `report` and `check(outDir)`;
    `build/size.mjs` runs `check` on `assets/webapp/app/` and sets exit
    1 over the budget, as `scripts/gen-api.mjs` does for the codegen.
    `npm run size` runs it. Both are in coverage, ESLint's node globals
    and `tsconfig.json`.
  - **The manifest is built, not shipped.** Vite writes
    `.vite/manifest.json` inside `outDir` (Rollup refuses an emitted
    file outside it), a 466-byte list of chunk names that nothing reads
    at run time. **Changed in S4 (owner, 2026-12-02):** `release.py`'s
    `build_frontend` deletes `.vite/` after the build, so the release
    zip and the wheel and sdist that `release.yml` builds next leave it
    out (that workflow's check refuses one that carries it), and the
    middleware answers `404` to any path with a segment starting with
    `.`. Poetry cannot exclude it: an explicit `include` of `assets`
    cancels any `exclude` beneath it, so a local `uv build` outside a
    release still packs it.
  - **CI and `check_local.sh`** gain "Keep the initial JS within its
    gzipped budget" after "Build the frontend";
    `tests/test_check_local.py` passes unchanged, since it pins the
    pair, not a count.
  - **R5, measured:** `axe` evaluated with `page.evaluate(source)`
    raises no `securitypolicyviolation` under the unchanged CSP. The
    e2e test first runs it on a page made with `setContent` holding a
    button with no name and expects `button-name (critical)`, then
    expects no serious or critical violation on the status page.
  - **R7, measured:** 36,312 bytes gzipped, the entry chunk alone (the
    status view is a dynamic import).
  - The facts are recorded here; `frontend/e2e/README.md` is S6's.

### S2. The shell, the top bar and the pane widths

- **Scope and files:** Pinia (pinned, MIT) and `lucide-vue-next`
  (pinned, ISC); the `layout`, `theme`, `connection` and `shell`
  stores; `lib/storage.ts`; `layout/`; `keys/shortcuts.ts` with the
  pane shortcuts and `Esc`; `shell/` except Help and the shortcut list;
  the placeholder panes and an `AgentPane` that is an empty pane;
  Resizable, Tabs, Sheet and Tooltip; `App.vue`, `router.ts`,
  `main.ts`, `tokens.css`, `base.css`; `StatusView.vue` and its test
  removed; `eslint.config.js` (`vue/no-v-html`).
- **Tests first:** `tierFor` at each boundary and with a wide Agent;
  px to percentages and back; storage that throws; the theme cycle and
  `data-theme`; the mount count across tiers (R4); `PaneHandle`'s name,
  `Enter` and double-click (R3); the draft selector's text for `read`
  and `draft:<path>` and its tooltip; `match` for every row of the
  table on both platforms, including a `Shift+1` whose `key` is `!`;
  the smoke test at the four widths, no horizontal scroll, landmarks,
  skip link, 44px, reduced motion, `axe` in both themes.
- **Done:** the layout item except the stream; "Panes resize with the
  keyboard; each pane scrolls on its own; the shell uses `100dvh`"; the
  top-bar item except the docs button; #1274's "Pinia is a pinned
  dependency" and its 375px item.
- **Built on 2026-12-02 (no bump).** Where it differs from A to E, H, J
  and L, and what S3 to S6 rely on:
  - **Reka's drag cursor needs a style nonce.** Reka's Splitter sets
    its drag cursor by appending a `<style>` element on every hover of a
    handle, which `style-src 'self'` refuses (the e2e test caught it).
    S2 first redirected that import at build time to a module that set
    a data attribute. **Replaced in S4 (owner, 2026-12-02)** by
    \#1272's planned per-page style nonce, built here: the middleware
    picks `secrets.token_urlsafe(16)` for each load of `/` or
    `/index.html` and sends `style-src 'self' 'nonce-<n>'`; a page route
    (the census's only non-`/api/` routes besides the static mount)
    fills `<meta name="csp-nonce" content="__CSP_NONCE__">` with it and
    is `no-store`; `App.vue` reads it (`lib/nonce.ts`) and wraps the app
    in Reka's `ConfigProvider` with that `nonce`, which Reka's
    `useNonce` puts on the cursor's `<style>`. Static files keep the
    plain policy. The Vite plugin, `splitterCursor.ts`, its CSS and
    their tests are gone. The e2e test hovers and drags a handle with
    no `securitypolicyviolation` and the cursor `ew-resize`, and plants
    a `<style>` with no nonce and one with the previous load's, each
    refused. Never `'unsafe-inline'`.
  - **Pane widths in Reka's own px unit.** Reka 2.12 has `sizeUnit:
    "px"`: the side panes are px panels, Reka keeps them fixed when the
    group resizes, and the Paper (a % panel) takes the difference, which
    is what D's conversion was for. `layout/sizes.ts` keeps `toPercent`
    for the Paper's 380px minimum only; there is no px-from-% function.
  - **Collapse is read from the px Reka reports**, not from its
    `collapse` and `expand` events: its px conversion adds float error
    (a 40px strip reports 40.00000000032), so those events misfire on
    load. Below halfway between the strip and the minimum (Reka's own
    snap rule) is collapsed. Restoring resizes to the saved width, not
    Reka's last size. The strip is 40px with a "Show the … pane" button.
  - **R3, measured:** Reka moves a handle with `← →` (2% of the group a
    press, `keyboard-resize-by`), `Home` and `End`, and keeps
    `aria-valuenow`; its `Enter` collapses only the panel *before* the
    handle, which for the Agent's is the Paper. `PaneHandle`'s listener
    runs first and calls `preventDefault`, which Reka honours, so
    `Enter` toggles the side pane on both handles.
  - **R4, measured:** `<Teleport defer>` with a changing `to` keeps the
    pane's element and instance across `wide → medium → narrow → wide`
    (vitest and the e2e test compare the element, rather than count
    mounts). A host inside a sheet needs the sheet's portal rendered at
    once, so the `SheetContent` copy gained `keepMounted` (the portal's
    `forceMount`), and the root takes `unmount-on-hide="false"`, which
    keeps the content mounted and hidden; `forceMount` on the content
    would show it while closed. The tabs take `unmount-on-hide="false"`.
  - **Focus waits a frame.** Reka shows a tab or a sheet two ticks after
    its state changes, so a pane shortcut focuses the pane's section
    after `requestAnimationFrame`. A shortcut to a collapsed pane
    restores it first.
  - **No `narrowTab` in the store:** the route's `?pane=` is the only
    record, defaulting to Agent. `/` routes to `AppShell`, and `App.vue`
    is the `TooltipProvider` around the router view.
  - **The connection indicator follows `GET /api/status`** until S3
    drives it from the stream; the no-token text shows in the Agent
    pane, the only pane that needs the server.
  - **`Esc`** is left to an open sheet (not `preventDefault`ed, so Reka
    closes it); otherwise it moves focus from a text box to its pane.
  - **The draft selector's name** is a visually hidden "Draft the
    conversation may write:" followed by the shown text, so the visible
    words are inside the accessible name.
  - **`data-tier` is on `<html>` too**, so a sheet portalled to `<body>`
    gets the 44px targets. The focus ring is one unlayered
    `:focus-visible` rule, 2px of `--foreground` with an offset, which
    overrides the components' own outline utilities.
  - **The shadcn-vue copies** come from the new-york-v4 registry, with
    `@lucide/vue` read as `lucide-vue-next`. They import `reactiveOmit`
    from `@vueuse/core`, now a pinned dependency (MIT, the version Reka
    already bundles, so no added weight). The sheet keeps only its four
    parts used here; its transition and durations are `motion-safe:`.
    Its `animate-in` classes are inert, since no `tw-animate-css` is
    installed.
  - **R7, measured:** 87,961 bytes, up 51.6 KB from S1: Pinia, Reka's
    Splitter, Tabs, Dialog and Tooltip with Floating UI, the icons and
    the shell. The menu sheet loads on first open; Reka splits its
    tooltip content into a chunk of its own.
  - **The e2e test is three files**, for C2: `e2e/harness.ts`
    (`launch()` starts a server and a browser per file),
    `e2e/app.test.ts` and `e2e/shell.test.ts`. It does not yet type
    into a text box across tiers or stream a reply; both need S3.
  - **For S3 to S6:** `AgentPane.vue` is a placeholder; `DraftSelector`
    takes `scope` (default `read`); `match` takes a table, and a row
    with `primary` gets `Cmd` on macOS, which `Ctrl+Enter` and `Ctrl+.`
    need; a pane shortcut focuses `[data-pane]`, which S3 and S4 should
    send on to the prompt box or the card; `IconButton` gives an
    icon-only button its name and tooltip.

### S3. The Agent pane and its stream

- **Scope and files:** `lib/sse.ts`, `api/client.ts`, `api/agent.ts`,
  `agent/reduce.ts`, the `agent` store, `AgentPane.vue` and `agent/`
  except the card, `useStickToBottom`, Dialog (for New conversation);
  `Ctrl+Enter`, `Ctrl+.` and `↑` in the table; the connection indicator
  driven by the stream; the fake agent's scenarios in
  `tests/webapp/agent/fake_claude.py` and the `PATH` shim in the smoke
  test; `webapp/serve.py`, whose start-up output names the agent again
  ("Agent: Claude Code."). #1335 S4 printed that line, and it was
  hidden until this pane lands (owner, 2026-12-02); the line names
  the harness `harness.resolve` chose, and no issue or PR number.
- **Tests first:** `tests/webapp/test_webapp_serve.py` finds "Agent:
  Claude Code." in the start-up output; the parser on split chunks,
  multi-line `data`, comments, CRLF and a final unterminated block; the
  reducer for each kind, `prompt` included, and for a replayed `seq`;
  the store's attach, retry schedule, `401` stop, `superseded`, `404`
  re-attach, `409`; Jump to latest appearing only when scrolled up; the
  four states; the smoke test's streamed reply, Stop, New conversation
  and session id, and a reply that keeps streaming across the four
  widths (R2 in Chrome).
- **Done:** "A prompt sent from the page streams its reply in place;
  Stop interrupts; New conversation starts fresh; the session id is
  shown"; the stream half of the layout item; "Loading, error, empty
  and offline states exist for the Agent pane".
- **Built on 2026-12-02 (no bump).** Where it differs from B, C, F, H
  and L, and what S4 to S6 rely on:
  - **No named scenarios in the fake.** `fake_claude.py` already reads a
    prompt that is a JSON list of steps (text in timed chunks, a tool
    call, a call whose approved line it runs), so the e2e test sends
    such a list as the prompt's text, and S4 can do the same for the
    card's cases. The fake's `subprocess.run` gained `stdin=DEVNULL` and
    a timeout. `e2e/harness.ts` writes a `claude` that runs the fake with
    the configured interpreter, and exposes the server so a test can
    stop it.
  - **`seq`.** A `session` event never raises `lastSeq`, since a replay
    follows it with lower numbers. One that arrives at or below
    `lastSeq` comes from a new process, whose numbers start at 1, so
    `lastSeq` drops to it. A new `session_id` clears the items but does
    not reset `lastSeq`: New conversation keeps the same counter.
  - **What the server does not send.** `session` comes only on attach
    and New conversation, so `running` follows `prompt` and `turn_end`
    (or a fatal `error`); the session id arrives on `turn_end` and on
    the next attach. New conversation's `202` also clears the items, the
    problem and the stored id, since a renew before any prompt keeps
    `session_id` `null`.
  - **`approval` and `answered` change nothing yet** (`reduce.ts`), and
    `canSend` does not yet check for a waiting card; S4 adds both, with
    "the later `approval` for a request wins".
  - **The link** is the agent store's: the first event sets
    `connected`, a lost stream `offline`. `GET /api/status` names the
    project and version only. The no-token and refusal texts moved to
    `agent/problems.ts`; a `401`, `403`, missing token, a body of the
    wrong shape or another `4xx` stops retrying and shows the error
    state; `503`, no answer and a broken stream retry.
  - **Try again** starts a new conversation when the session exists (a
    fatal error leaves it refusing prompts), attaching first if the
    stream is gone, and attaches otherwise; a refusal shows beside it.
    **Superseded** offers "Start a new one in this tab": a new tab key,
    with the stored session id dropped, so it does not resume the other
    tab's conversation.
  - **Refused calls** (`409`, a second `404`, an interrupt or New
    conversation refused) show the route's `detail` under the prompt
    box, and the typed text stays.
  - **The header's session id** is one button: the first eight
    characters, named "Copy session id <those eight>", with the whole id
    in its tooltip; a status region says "Session id copied".
  - **The prompt box** has a visible label and a "Ctrl+Enter sends"
    hint ("Cmd" on macOS). A pane shortcut focuses the pane's
    `[data-pane-focus]` element if it has one, else the pane; S4 should
    put that attribute on the card while one waits. `agent/keys.ts`
    dispatches `send` and `recall` from the prompt box only, and `stop`
    from anywhere while a turn runs.
  - **`PaneSection`** gained `end` and `footer` slots, and its body is
    `[data-pane-body]`, the box `useStickToBottom` scrolls. The shell
    store gained `newConversationOpen`, counted in `anyOpen`.
  - **Also wired here:** the draft selector shows the stream's `scope`,
    and the collapsed Agent strip shows a dot while a turn runs.
  - **R2, measured in Chrome:** `Esc` in the prompt box during a slow
    reply does not end the stream. `Cmd+.` is left to Safari (S6, Q1).
  - **R7, measured:** 98,952 bytes, up 11.0 KB from S2: the store, the
    reducer, the SSE parser and the pane. The New conversation dialog
    loads on first open (1.6 KB).
  - **The e2e test** ignores the session stream's own
    `net::ERR_ABORTED` on a reload, and finds a focused pane by the
    focused element's pane. vitest installs an inert
    `IntersectionObserver` (`tests/setup.ts`), which jsdom lacks.

### S4. The approval card

- **Scope and files:** `agent/ApprovalCard.vue`, the store's `answer`
  and `pending`, the pane's `inert` wiring, the live regions, the
  narrow tab's waiting dot.
- **Tests first:** buttons equal `answers` in fixed order and never
  more; a sign-off shows `card` and two buttons; `inert` on the
  conversation and prompt box but not on Stop; initial focus on the
  card only when focus was in the pane; the live region otherwise;
  `Esc` and `Enter` on the card answer nothing; no timer
  (`vi.useFakeTimers`, advance a day, the card stays); a failed answer
  keeps the card, a `404` removes it, a double click posts once; two
  pending show "1 of 2"; the smoke test's card scenarios and `axe` with
  the card open.
- **Done:** "An *ask* shows the approval card, which blocks the Agent
  pane until answered, never answers itself on a timeout, offers only
  *once* or *deny* for a sign-off, and is operable by keyboard alone".

- **Built on 2026-12-02 (no bump).** Where it differs from B, F, G and
  L, and what S5 and S6 rely on:
  - **The page's style nonce came first** (owner, 2026-12-02): S2's
    note says how it replaced the cursor redirect, and #1272's plan
    reuses it. The Agent tab stays the default below 900px (owner,
    2026-12-02).
  - **The reducer holds the cards.** `pending` and `answering` are in
    `reduce.ts`'s `Conversation`: `approval` appends, or replaces in
    place the card with the same `request` (the later one wins, as
    after a `409`); `answered` removes it and its `answering` entry.
    A new `session_id` drops every card, and so does a `session` event
    from a new process (its `seq` at or below `lastSeq`): those cards
    went with the old process, and the new one replays any it holds.
  - **The answered line** reads the answer this page sent, since the
    event carries only the verdict: "You allowed this once.", "You
    allowed this for the rest of the conversation.", "You denied
    this.", or "Allowed." for an allow this page did not send. A deny
    the person did not send adds no line, because #1335 follows it with
    a `refusal` that says who refused.
  - **The store's `answer`** posts once per request (a second call
    while `answering` holds it does nothing), and the buttons stay
    `aria-disabled` until the `answered` event, not the `200`. A `404`
    removes the card and puts "This request was already settled." under
    the prompt box; any other refusal (`409`, `422`, no answer) frees
    the buttons and shows the route's `detail` beside them, for that
    card only. `waiting` is a getter, and `canSend` checks it.
  - **The card** (`agent/ApprovalCard.vue`, its words in
    `agent/card.ts`) shows `card` only for a sign-off, since for every
    other ask it equals `why`. All its buttons are `outline`: no answer
    is emphasised until #1339 decides For this draft's. It is keyed by
    the event's `seq`, so a `409`'s fresh card is a new element and
    focus returns to the card, never to the answer just pressed.
  - **Focus and Tab without `FocusScope`.** Reka's `FocusScope` with
    `loop` lets `Shift+Tab` from the card itself leave the card, and
    its mount focus would land on an answer; the card's own `keydown`
    wraps `Tab` from the last button and `Shift+Tab` from the first or
    from the card, and traps nothing. `agent/useCardFocus.ts` watches
    the first card's `seq`: focus on `<body>` or in the Agent pane
    goes to the card (or, after the last, to the prompt box); focus
    elsewhere stays, and the pane's assertive region says "The agent is
    waiting for your answer: Allow this command? Press Ctrl+Shift+3 to
    answer." The prompt box gives up `data-pane-focus` while a card
    waits, so `Ctrl+Shift+3` lands on the card.
  - **The polite region is the shell's**, outside the panes ("The agent
    is waiting for you."), since a region inside a background tab's
    hidden pane is not read. The header shows a "waiting for you"
    badge; the narrow Agent tab a dot and "(waiting for you)" in its
    name.
  - **`inert` is bound as `undefined`** when no card waits: where the
    element has no `inert` property (jsdom), Vue would write
    `inert="false"`, which is inert.
  - **The e2e test is a fourth file**, `e2e/card.test.ts`, driving the
    fake with JSON steps: `ls` and `pwd` with `run`, a sign-off line,
    a slow reply before a call. It checks focus on the card, the
    `inert` pane, `Tab` cycling, `Esc` and `Enter`, the card after a
    reload, `axe` with the card open (light at 1440px, dark at 375px),
    Once running the command, For this conversation covering the
    second call, a sign-off's two buttons and Deny, the announcement
    with focus in the Paper pane, `Ctrl+Shift+3`, and Stop settling a
    card. The fake waits on each call's answer, so two cards never
    wait at once; "1 of 2", the `409`, `422` and `404` and the day's
    wait under fake timers are vitest's.
  - **R7, measured:** 102,307 bytes, up 3.4 KB from S3: the card, the
    store's answer and Reka's `ConfigProvider`.
  - **For S5 and S6:** the shortcut list needs no new row (the card
    adds no shortcut); S6's Firefox run should include `card.test.ts`'s
    focus checks; #1339 adds `draft` to `card.ts`'s order and labels.

### S5. Help and the shortcut list

- **Scope and files:** `frontend/build/help-docs.ts` and its Vite
  plugin entry; `markdown-it` and `yaml` as devDependencies;
  `HelpSheet.vue`, `HelpArticle.vue`, `ShortcutDialog.vue`, the docs
  button; `F1` and `Ctrl+/`; `docs/SECURITY.md`, "Local webapp", gains
  one line on the Help sheet's one `v-html` and its build checks.
- **Tests first:** conversion of a fixture doc with a table, an
  aligned column, a mermaid fence with its diagram comment, an image,
  a nav link and an outside link; the build check failing on each of
  `style=`, `<script`, `onclick=` and an absolute `src`; the sheet
  loading a page, following an in-sheet link, and showing an error
  when a fragment is missing; the dialog listing every row of the
  table; the initial JS unchanged by the slice (both are lazy).
- **Done:** the docs-button half of the top-bar item; "`Ctrl+/` lists
  them".
- **Built on 2026-12-02 (no bump).** Where it differs from A, B, E, H
  and I, and what S6 relies on:
  - **The route is the Help sheet's record**, as `?pane=` is the
    narrow tab's: `?help=` absent is closed, empty is the contents, and
    a slug names a page (`composables/useHelp.ts`), so the in-sheet link
    `#/?help=<slug>` works when opened on its own. The shell store has
    no `helpOpen` or `helpDoc`; it gained `shortcutsOpen`, counted in
    `anyOpen`, and `Esc` from a text box also leaves an open Help sheet
    alone. `F1` closes the shortcut list and `Ctrl+/` closes Help, so
    only one modal is ever open. The contents carry a "Keyboard
    shortcuts" button, so the list is reachable by mouse too.
  - **Three build modules**, for C2: `build/help-nav.ts` reads
    `mkdocs.yml`'s nav with `yaml` (the Python tags stay strings) into
    the contents and the page list, slugging each path (`docs/` and
    `.md` dropped, lower case, `/` to `-`) and failing on two pages with
    one slug; `build/help-markdown.ts` converts and checks one page;
    `build/help-docs.ts` is the Vite plugin, which emits
    `help/index.json`, one `help/<slug>.html` per page and each image
    once, from `generateBundle` (builds only).
  - **Raw HTML keeps its text, not its markup.** `html: false` would
    print README's centred `<p>` and `<picture>` blocks as tags, so
    `markdown-it` parses raw HTML only to drop it: a block becomes a
    paragraph of its escaped text, an inline tag and any comment
    vanish. A `<!-- diagram: … -->` comment before a `mermaid` fence is
    read before it goes. Nothing raw reaches the page either way.
  - **Links and images.** A link to a nav page is in-sheet
    (`href="#/?help=<slug>"` with `data-help` and `data-at` for its
    heading); any other repository path goes to the file on GitHub at
    `main`, in a new tab (**changed in S6**, owner 2026-12-02: at the
    installed version's tag, `blob/v<version>/`, the version read from
    `pyproject.toml`'s `[project]` at build time); an outside image
    becomes a link to it, since `img-src` admits this server only; an
    image or link that climbs out of the repository fails the build.
    Headings get `id="help-<anchor>"` with GitHub's anchor rule, so all
    537 in-sheet anchors in today's docs land; the prefix keeps them
    clear of the page's own ids.
  - **Scrolling blocks take focus.** Every table sits in a
    `tabindex="0"` wrapper that scrolls sideways, and every code block
    is a `tabindex="0"` `<pre>`, because `axe-core` failed a wide table
    (`scrollable-region-focusable`, serious) at 375px.
  - **The check reads tags only.** `markdown-it` escapes text, so each
    literal `<` opens a tag; `problemsIn` fails a `script`, `style`,
    `iframe`, `object` or `embed` element, a `style` or `on…` attribute,
    and a `src` that is absolute, protocol-relative or has a scheme
    (`data:` included). Text that mentions them is not flagged.
  - **Built files are fetched without the token.** `client.ts`'s one
    `fetch` moved into `send`, which `request` wraps with the bearer
    header; `getAsset` (validated) and `getAssetText` read the static
    mount, which asks for none, so Help works on a page with no token.
    The contents are checked by `help/contents.ts`'s `isContents`, a
    hand-written guard: the index is the build's, not a core payload
    with a schema under `assets/schemas/`. A slug the contents do not
    hold is never fetched.
  - **The shortcut table lists what it does not bind.** A row with no
    `action` is shown and never matched: `Ctrl+K`, `↑ ↓ Home End Enter`
    and `F3 / Shift+F3` carry `pending` and show "Not yet available in
    the webapp" (the list-movement row too, since no list exists yet),
    and the resize handle's `← →` and `Enter`, which Reka and
    `PaneHandle` bind. `keysFor` shows `Cmd` for a `primary` row on
    macOS. `F1` is a bare `key: "F1"`; `Ctrl+/` is `key: "/"` with
    `primary`.
  - **The 44px rule skips the article's inline links** (WCAG 2.5.8
    exempts links in a sentence); the article's styles are unlayered
    rules in `base.css`, since Tailwind never sees the fragments, and
    images sit on white in both themes.
  - **R6, measured:** 5,985,303 bytes in 169 files: 94 fragments
    (about 2.0 MB), the PNGs they show (3.1 MB) and the diagram SVGs
    (0.86 MB). The cap is 7,000,000 bytes.
  - **R7, measured:** 103,086 bytes, up 0.8 KB from S4: the docs
    button and its icon, `useHelp`, the two keys' wiring and the new
    rows. The Help sheet (1.6 KB) and the shortcut list (0.75 KB) load
    on first open, so "unchanged" held for both components, not for the
    button that opens them.
  - **A page that answers late is dropped**: `HelpArticle` keeps only
    the fragment of the slug the route names when it arrives, so a slow
    page never replaces the one followed after it (found in the OCR
    review).
  - **The e2e test is a fifth file**, `e2e/help.test.ts`: the docs
    button, a page's diagram loaded under the policy, an in-sheet link,
    a wide table at 375px in the dark theme with `axe`, `F1` and `Esc`
    from the prompt box with focus returned, and `Ctrl+/` with `axe`.
  - **For S6:** Firefox should run `help.test.ts`'s `F1` and `Ctrl+/`
    checks (R1). `Ctrl+/` matches `key: "/"`, so a layout that types
    `/` with `Shift` (German, French) sends `Ctrl+Shift+7` or similar,
    which matches nothing; S6's browser runs will not show it, since
    they use a US layout.

### S6. Browsers, and closing #1336 and #1274

- **Scope and files:** `e2e:firefox` (Firefox through
  `@puppeteer/browsers` and `puppeteer-core`, already pinned in
  `package.json`) running the shortcut and stream checks, as a step in
  CI's `e2e` job; `frontend/e2e/README.md` with R1 to R7 and the Safari
  steps (Q1); DEVELOPER-AGENTS.md's e2e paragraph.
- **Tests first:** the shortcut checks of S2 to S5 run under Firefox
  and fail before any browser-specific fix.
- **Done:** "the pane shortcuts are verified in Chrome, Firefox and
  Safari"; "The shortcuts work from every context, text boxes
  included"; #1274's remaining items, checked one by one in the PR
  body. The PR closes #1336 and #1274.
- **Built on 2026-12-02 (no bump; the issue's one PR bumps).** Where it
  differs from L and the facts table, and what the PR relies on:
  - **The whole suite runs in Firefox**, not a chosen subset: the
    harness reads `E2E_BROWSER`, launches Firefox 161.0.1 (pinned in
    `e2e/firefox-version`, fetched by `npm run e2e:firefox:browser`)
    through `puppeteer-core` over WebDriver BiDi, and `npm run
    e2e:firefox` runs the five files. CI's `e2e` job runs it after the
    Chrome run, each browser cached in its own directory under
    `.cache/puppeteer/`. `FIREFOX_PATH` overrides the pin.
  - **The shortcut checks passed in Firefox on the first run**, so no
    browser-specific code was added to the page: `Ctrl+Shift+1/2/3`
    and `Esc` from a text box, `Ctrl+Enter`, `Ctrl+.`, `↑`, `F1` and
    `Ctrl+/` from the prompt box, the card's focus and `Tab`, and `Esc`
    during a slow reply (R1, R2). The first run failed elsewhere, on
    three things: Firefox asks for `/favicon.ico` and got `404`, so
    `index.html` names a `data:` icon, which `img-src` already admits
    (desktop Chrome asks too); Firefox names the session stream's
    deliberate abort `NS_BINDING_ABORTED`, which the harness now
    accepts beside Chrome's `net::ERR_ABORTED`; and Puppeteer emulates
    `prefers-reduced-motion` over CDP only, so that one check is
    skipped in Firefox and stays Chrome's.
  - **Two cards at once, end to end** (owner, 2026-12-02): the fake's
    `together` step asks for every call in it before it waits, takes
    the answers in any order, and an interrupt withdraws all of them
    (two adapter tests). `card.test.ts` shows "1 of 2", answers Once
    and then Deny, and sees one result run and one refused.
  - **`frontend/e2e/README.md`** holds the five files, how to run each
    browser, R1 to R7 per browser, and the Safari steps (Q1).
    DEVELOPER-AGENTS.md's e2e paragraph names the Firefox run and the
    Safari check.
  - **`Ctrl+/` on layouts where `/` needs `Shift`** (German, French)
    matches nothing, as S5 found. Recorded in the README, not fixed:
    the plan binds `key: "/"`, and the list still opens from the Help
    sheet's "Keyboard shortcuts" button. A fix is the owner's call.
  - **Safari is not yet checked**: Q1's hand check on a Mac is the
    owner's, with the result and version in the PR.
  - **Help links at the installed version** (owner, 2026-12-02): a
    link to a repository file outside the docs site's nav now points
    at `blob/v<version>/`, the version `build/help-docs.ts` reads from
    `pyproject.toml`'s `[project]` table, which is what the top bar
    shows; the build fails if that table names none. Links a doc writes
    out in full (129 to `blob/main/` in today's docs, against 72 the
    converter builds) were left as written; **changed in #1337**
    (owner, 2026-12-02): the built Help points those at
    `blob/v<version>/` too, and the files under `docs/` keep `main`.
  - **R7, measured:** 103,086 bytes, unchanged from S5.

## Versioning

Every slice is a PATCH, bumped from `main` when its PR opens. The PR
that closes #1336 and #1274 is a PATCH too: #1274 closes inside WA-1,
and the single MINOR, with the release and the unhiding of `chitragupta
webapp`, goes on the PR that closes #1261. No payload, route or CLI
output changes, so nothing here is a breaking change.

## Risks, and what the plan rules out

**Boundaries.**

- The page computes nothing from the domain: it shows the core's card
  text, reasons and verdicts and makes no policy choice. Removing a
  button the event does not list is display, not policy; the route
  still refuses an answer not offered.
- Only #1335's five `/api/agent/` routes and `/api/status` are called.
  No Python module changes except the fake agent under `tests/`; no
  layer, no `core/` import, nothing near the import-direction scan
  (`tests/test_import_direction_scan.py`).
- C1 and C2 hold for every new TypeScript and Vue file, the copied
  shadcn-vue components included (`docs/CODE-STANDARDS.md`;
  `eslint.config.js:18-19`).
- No new gate, and nothing reads, writes or shows a citekey of its own
  making; the fake agent's scenarios use `content/drafts/x.md` and no
  citekey.

**Ruled out:** `EventSource` and WebSockets; a cookie; any CSP
directive relaxed, an inline style or script, a CDN; `v-html` outside
`HelpArticle.vue`; Markdown rendering of agent output; a timer that
answers, dismisses or hides a card; an answer on `Esc`, `Enter` or a
default button; a single-character shortcut; a bundled `axe-core`.

**Risks.**

- **Approval fatigue.** A blue For this draft button invites a reflex
  click. The card never focuses an answer, shows the exact subject in
  full, and #1339 decides that button's emphasis.
- **Losing earlier turns on reload** (C): the pane says the agent
  still has its context; the current turn keeps its prompt (Q2).
- **Reka's internals** (the Splitter's keyboard, `forceMount`) can
  change between versions. The versions are pinned, and R3 and R4 are
  tests, not assumptions.
- **The Help folder grows the wheel.** The build caps it (R6). Slimming
  the wheel is tracked separately (#1261, decision 10).
- **A phone suspending the tab** past #1335's 30-second grace stops the
  process; the next prompt resumes the conversation by its id, and the
  page shows it as a fresh stream.

## Coverage

vitest stays at 100% line, branch, function and statement, per file
(`vite.config.ts:78`), over `src/` and now `build/`: the pure modules
(`sse.ts`, `reduce.ts`, `tiers.ts`, `sizes.ts`, `shortcuts.ts`,
`storage.ts`, `bundle-size.ts`, `help-docs.ts`) carry most branches;
component tests with `@vue/test-utils` carry the shell, the pane, the
card and each copied shadcn-vue component, as `tests/ui.test.ts` does
today. Python coverage is untouched: the only Python change is the
fake agent under `tests/`, which is not measured. The smoke test is
not counted toward either bar; it carries the browser facts.

## Questions for the owner

Both were answered by the owner on 2026-12-01.

### Q1. How Safari is checked

\#1261 asks for the pane shortcuts to be verified in Chrome, Firefox and
Safari. Chrome and Firefox run headless in CI (S6). Safari runs only on
macOS, and its automation (`safaridriver`) needs a Mac runner.

- **(a)** A written check in `frontend/e2e/README.md` (R1 and R2, on
  the four widths), run by hand on a Mac before S6 merges and again
  when the shortcut table changes, with the Safari version recorded in
  the PR.
- **(b)** A macOS CI job driving Safari through `safaridriver`: a paid
  runner and a second automation stack.
- **(c)** Playwright's WebKit build in CI. It is not Safari, and the
  shortcut handling under test is the browser shell's.

**Decided (owner, 2026-12-01): (a).** Safari is checked by hand on a
Mac, following the written check, and the result and the Safari version
are recorded in the PR.

### Q2. A reloaded page loses the current turn's prompt

\#1335's replay re-sent the current turn's events and every pending
approval, but no event carried the person's prompt, so after a reload
the reply showed without the question it answers.

- **(a)** Accept it: the pane says the agent keeps its context, and
  the person still sees every pending card.
- **(b)** Add a `prompt` kind (`text`, the turn number) to #1335's
  event shape, sent when the prompt route accepts a prompt and kept in
  the replay. It is additive and changes no other kind.

**Decided (owner, 2026-12-01): (b).** The `prompt` kind is added to
\#1335's event shape (its H, built and tested in its S5), additively,
and a reload replays the current turn's prompt. This plan's reducer
maps it to the user item (B, S3).
