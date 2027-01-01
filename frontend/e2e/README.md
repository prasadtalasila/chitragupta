# The webapp's end-to-end test

Seventy-two files, each starting its own `chitragupta webapp` and its own
headless browser through `harness.ts`, and ten more that skip unless run
by hand (below): `pdf-facts.test.ts` and the nine
`docs-*screenshots.test.ts`. One more, `server-life.test.ts`, starts
no webapp: it checks, on small Node processes, that `server-life.ts`
kills a server that ignores SIGTERM and stops waiting for a URL that
never comes.

| File | What it drives |
| --- | --- |
| `app.test.ts` | the top bar, the token, the licence notices, the style nonce, `axe-core` finding a seeded violation |
| `shell.test.ts` | the four widths on a draft's Outline step (its steps, the step and the Agent pane), each pane scrolling on its own, the steps drawer at 1024px closed by `Esc`, `Ctrl+Shift+1/2/3` and `Esc` from a text box, the resize handles and the steps collapsed to their icon form by `Enter` and kept after a reload, landmarks, 44px targets, reduced motion, `axe-core` in both themes, the step kept at its minimum after a drag of the Agent's handle with the steps yielding to their icon form after a reload, and saved widths too wide for the window fitted beside the step |
| `agent.test.ts` | a streamed reply, Stop and `Ctrl+.`, `Ctrl+Enter`, `↑`, the stream across the four widths with `Esc` pressed, a reload, a stream broken twice mid-reply and the reply shown whole and once, New conversation, offline |
| `card.test.ts` | the approval card: focus, `inert`, `Tab`, `Esc` and `Enter`, a reload, each answer, a sign-off, two requests at once ("1 of 2"), `Ctrl+Shift+3`, Stop |
| `theme.test.ts` | the theme button changing what is drawn on every press on a dark system, and the light theme staying light in a Chrome that darkens pages (both Chrome only) |
| `help.test.ts` | the Help sheet opened at the current screen's section, still at its top once the pictures have loaded, and the full contents under All help, its pages and links, `F1` and `Ctrl+/` from the prompt box, `axe-core` |
| `search.test.ts` | the top bar's box on the sample project's papers: `Ctrl+K` from the prompt box, `Esc` closing the popup, emptying the box and leaving it, `Enter` showing every match in Find with no ranking request while typing, a query sent to the Query page and the box back on Find, `axe-core` with each popup open at 1440 and 375px |
| `search-bar.test.ts` | on a copy of the sample project, one box on Home at 390, 1024 and 1440px; on a phone the bar under Home's heading without the focus, its suggestions whole and in reach at three sizes and over a topic's details, a paper and a query chosen by touch, the icon hiding and showing it with its text, and each of the seven screens opening it from the Agent tab by the icon and by `Ctrl+K`; the caret kept across tiers |
| `marks.test.ts` | the marks in a paper opened from a query: counted in the Paper pane and absent from the Agent's, `F3` and `Shift+F3` stepping with the live region naming each, `Esc` clearing them and staying in the paper, `axe-core` in both themes and at 375px |
| `query.test.ts` | the Query page on a copy of the sample project: the whole Corpus menu shown at 1440×900 with the console open, the Semantic switch off with its reason, a query run and restored by a reload, a ticked passage summarised in one click, the query saved with its summary and shown after a reload, sent to a section whose `outline.md` is read back, run again and deleted, `axe-core` in both themes at 1440 and 375px |
| `paper.test.ts` | the reader's Paper pane on the sample project's papers: a Docling paper, a paper read page by page, the empty, error, loading and offline states, lines of 65 to 85 characters, the windowed list's heights and focus, Ask agent by mouse and by `Ctrl+Enter` and the prompt sent as typed, `axe-core` in both themes, and the cost of a 20,300-passage paper (P2) on a second server |
| `paper-figures.test.ts` | a paper with a figure and an equation: the image and the MathML shown within the page's CSP, the figure scaled to the pane at two widths, and `axe-core` |
| `draft.test.ts` | the agent's grant on a copy of the sample project: the Agent pane's header reading only, a draft handed to the agent from its toolbar and its passing gate, the header naming it with the gate's mark and a link to it, the grant moved to another draft only after a confirmation naming both (`axe-core` while it is open), a failing gate shown open with the header's mark and Send to the agent filling the prompt box, Take back from the toolbar's menu, an unlisted draft bound from a card's For this draft and the edit it allows, a rollback from the toolbar's menu (`axe-core` while its dialog is open) and Tell the agent, neither sending anything, and the toolbar on the Draft tab at 375px, on 44px targets |
| `workspace.test.ts` | the draft workspace on a copy of the sample project's survey: the draft opened in Read, its citations chips titled from the ledger and no `style` attribute, Gate's command and result in the console and the citekey it does not know marked in Read, a click in Read and then **Edit here** opening Edit (its editor at least 400px tall and above the open console at 1440×900, the card panel's header in the card column) and a save shown in Read, Side by side at 1440px, as tabs at 1024px and left out at 375px, `Ctrl+Shift+E` switching Read and Edit (over Firefox's own binding in the Firefox run) and `Esc` going back to Read, `axe-core` on Read at 1440 and 375px and on Edit in both themes |
| `edit-here.test.ts` | **Edit here** in Read on a copy of the sample project, by mouse at 1440px and by touch at 390px, in Markdown and in LaTeX: the paragraph pressed marked, the button level with it, whole, on top and at least 44px on the phone, with no horizontal scroll, and Edit opened at its line the first time and after; beside a heading's ⋯ with neither the ⋯ nor the heading's words covered; its paragraph kept as the cards come and go and the window changes; nothing marked by a drag, a swipe or (in Chrome) a long press, or on a citekey; a double-click that does no more than a click; cleared by a scroll; the toolbar's **Edit** at the first line in view by touch and at the editor's own place by mouse; `axe-core` in both themes |
| `screen-sizes.test.ts` | the sample project at 320, 390, 1024 and 1920px: New draft in view above the tree, the four steps of its window whole and apart at 360 and 390px and with text at 200 %, with no sideways scroll, a draft opened from Home on its text, the phone's one-row toolbar with 44px targets and its ⋯ menu, a paragraph of about 80 characters a line beside a table at its full width |
| `top-bar.test.ts` | the top bar on a copy of the sample project under a title of 100 characters, at fifteen widths from 320 to 1920px: no control over another or outside the bar, the placeholder whole, the genre whole while the title is cut; and at 900px with Query chosen, on a paper reached by a long search, and while the server is away; and the second skip link, to the Agent pane |
| `draft-held.test.ts` | a draft handed to the agent on a copy of the sample project: Side by side going to Read with Edit off and the reason in text, a change on disk shown with the reader's place kept, at 1440, 1024 and 390px with `axe-core`, Take back; no toolbar shown until the steps say which tools there are; a second tab, and one whose duplicate took its conversation over, held to Read and given Edit back; the question that saves first, and `steering.md` and `sections.md` held as well |
| `draft-title.test.ts` | the heading above a draft on a copy of the sample project at 1440, 1024 and 390px: hidden where the draft shows its own title, its row gone and the toolbar at the top, the way back to the Usage results kept, the file name shown above a draft with no title, and `axe-core` in each |
| `result-line.test.ts` | the line under the draft's toolbar on a copy of the sample project: the missing citation named as the draft opens with the console folded, Show it going there in Read, a check's result said without opening the console and Command opening it at that run, and one short row on a phone |
| `leave.test.ts` | the browser's leave-page prompt on a copy of the sample project's survey: none on a reload with nothing unsaved or after a save, one while Edit holds unsaved text, and one while that text waits behind Read; `page-checks.ts` answers every such prompt by leaving, as a person who confirms would, and counts it |
| `sources.test.ts` | the Edit view's Source cards on a copy of the sample project's survey with three papers seeded and its filed reports aged (`refiled`), so the cards re-check as they do in CI: a weak or no-support card opened, accepted in one click so it leaves the list and the acceptance record holds it, then the "Accepted" message's Undo bringing it back and emptying the record; and the cards panel widened by its handle in Edit and in Read, each card level with its line, its width kept over a narrow window and a reload; and a card out of view reached with `Tab` in each view, the text scrolled so the focused control shows |
| `citekey.test.ts` | opening a paper from its citekey on a copy of the sample project, with three papers' passages planted by `citekey-kit.ts`: Shift+click in Read view, in Edit view and in a LaTeX draft, and `Enter` in Read view with the cards hidden, each at its own sentence's passage, with the focus given back by `Esc` and no preview a second after; two sentences of one paragraph previewing their own passages, with `axe-core` while the preview is open; a citation matched only to a whole page opened at that page, in view; the same passage after a line typed above it and not saved; a preview reading "Not checked yet." while no report is filed, and the passage once the first check ends, the pointer still; words selected in Read and in Edit view, whose bar and the preview leave each other alone; and at 390px a tap showing the preview whole in the window, its button opening the paper |
| `uncited.test.ts` | the Uncited cards on a copy of the sample project's survey with all five papers seeded: the bare sentence at line 16 beside the Sources and Style chips, Find a source listing only ledger keys, Accept once the filed report is current writing the acceptance record and its Undo emptying it, and Edit here from Read view switching to Edit with the sentence selected |
| `verbatim.test.ts` | the Verbatim cards on a copy of the sample project's survey with three papers seeded and, by `verbatim-plant.ts`, given the sentences the survey copies: the copied passage at line 7 beside its line, a cited restatement shown by the Cited filter, See source on the copied words, its first focus off Accept so that `Enter` pressed twice accepts nothing, and `Esc` giving focus back, Accept re-filing a report that lacks the passage and Undo emptying the record, each card level with its line while the panel is dragged, `axe-core` in both themes with the Filters menu closed and open, Quote it changing the buffer alone and the save taking the card away, and Read view's Rephrase selecting the passage in Edit |
| `feedback.test.ts` | feedback on one section on a copy of the sample project's survey: the form filling the agent's prompt, a stand-in agent writing the handoff file and running the real `review feedback` with an approval for each, the checked comments beside the text and the one naming an unknown citekey nowhere, Accept changing the buffer alone, the Save crediting the agent's run, and no comment after a reload |
| `rewrite.test.ts` | rewriting selected words on a copy of the sample project, with a stand-in agent: Tighten from the bar, the reply beside its sentence with both word counts and a follow-up that folds the first, the file unchanged until the Save, the Save crediting the agent only with the new words and logging the action in `revisions.md`, an accepted reply undone getting no line, a long accepted reply saved with no line wider than its paragraph had, no card after a reload, part of a sentence in a LaTeX draft, and `axe-core` on the card |
| `cards-bar.test.ts` | the selection bar and the cards on a copy of the sample project's survey: every action in one row and ⋯ at 1440, 1024 and 375px, the selected words marked in forced colours (Chrome only), a card folded once its sentence is edited and back after a save that leaves the flaw, a card hidden with nothing written and Show bringing it back, and both buttons 44px on a phone |
| `preferences.test.ts` | style preferences on a copy of the sample project's survey: the question after a word is dismissed five times over two drafts, Yes taking its cards and underlines away with the draft's file unchanged, Remove bringing them back after a reload, and a fix a Save carries recorded in the dossier |
| `skeleton.test.ts` | a textbook chapter created as a skeleton first on a copy of the sample project, its points put on disk as the skill leaves them: Hand to agent naming `skeleton-writer`; Content saying the full draft is not written and never showing the points; a point reworded and one cut in the Skeleton step, saved, and the counts in the strip and the menu; the rewording settled into `skeleton-settled.json`; Expand to a full draft pressed twice and in a second tab leaving one `skeleton-edited` snapshot and the unsent request in each prompt box; a pick dropped from `outline.md` at once and from the draft with the save; a heading taken from the draft and then from the outline in the Outline step; the approved points kept read only at `expanding` and after the stamp, Revise… filling a `draft-reviser` request, and the rollback; `axe-core` on each screen, on two of them at 375 and 1440px in both themes |
| `carry.test.ts` | carrying a section between drafts on a copy of the sample project: the Carry button beside its heading and on the narrow tier, the target and gap chosen, the review of what travels, the carried section with Undo, the Carries step, an Edit-mode selection, and a book's chapters |
| `usage.test.ts` | a Usage answer's links on a copy of the sample project: a citation opened with its chip marked, and the way back to the same answer |
| `codex.test.ts` | the server run with `--agent codex`: a card answered Once, then the command's result, and the header's resume command |
| `opencode.test.ts` | the same with `--agent opencode` |
| `explorer.test.ts` | Corpus › Search and quick-find on the sample project's papers: a search in each field, a sort by a header and its reverse with `aria-sort`, thirty held `↓` asking for nothing, `Enter` opening the details in the popup and Back closing it, `Ctrl+K` and a title opening R1, an author's papers, the details in the popup at 1024 and 375px (`axe-core` there) with Back, `axe-core` on the grid and the popup in both themes, and the Collection select kept inside the results column at 1440 and 1024px with a 200-character collection name |
| `corpus.test.ts` | the corpus screen on a copy of the sample project with all five papers seeded: its menu (a `nav`, no Registry) through every view, each with its heading and `aria-current`; `#/commands/doctor` sent to Health › Doctor, whose check prints `chitragupta doctor` in the console; any other `#/commands` link sent home; a plain sync started from Maintain › Sync and enrich, its options in words, its result shown in the view and its command in the console; the folded menu opened whole at 1440px by its arrow, an icon and its handle (`axe-core` on it folded); a group's icon opening only that group's views in a sheet at 1024px (`axe-core` on it); the View tab opened first at 375px, the menu in the Corpus tab on 44px targets; `axe-core` on Search, Ledger, Sync and Doctor in both themes at 1440, 1024 and 375px, with no horizontal scroll |
| `landing.test.ts` | the landing on a copy of the sample project: its three layouts at 1440, 1024 and 375px (the genre cards only at 1440; Continue one tree, with a ⋯ menu on each row from 900px), at least 45 characters of each draft's name at nine widths from 320 to 1920px, the status bar's last sync and drift count against the routes' payloads on all four screens (along the bottom, and above the tabs at 375px), Health, Book asking first with its folder and sending nothing on Cancel, and Sync enabled, the Survey card's dialog creating a draft through its confirmation and opening its page unbound, with the step strip, then Hand to agent binding it and filling the prompt box without sending, a document with no dossier sent from the draft screen to the landing with a notice, `axe-core` in both themes |
| `reader.test.ts` | R1 on the sample project's papers: search, filter, sort by year, scroll, select, `Enter` and the full page from the details, two moves in the list, then each way back (← Results, ⤢ Table, the breadcrumb, Back, `Esc`) restoring the query, filter, sort, scroll and the last paper opened, with focus on the table; thirty held `↓` in the list loading one paper; a reload keeping the list; the drawer with Prev and Next at 1024px; the full-screen reader and ← at 375px; `axe-core` in both themes |
| `authors.test.ts` | Read view on a draft by two people and an agent: each author's text shown in a colour of its own and taken off again |
| `tint-author.test.ts` | Read on the same draft, by touch at 390px: a tinted word, a heading or a block taller than the screen naming who wrote it, inside the screen, on top and clear of **Edit here** wherever the paragraph stands; closed by a tap elsewhere, a scroll and `Esc`, which leaves the paragraph marked; closed too as the text is hidden and as a citekey's preview opens; the same by a mouse click; nothing at the end of a swipe or (in Chrome) a long press; a tapped citekey's preview instead, with no keyboard hint in Read or in Edit; `axe-core` in both themes |
| `book.test.ts` | the book on a copy of the sample project's `twin-basics`: its three layouts at 1440, 1024 and 375px, each stage drawn as `spec status --pipeline --json` reports it, the Chapters stage's table grouped by part and its rows and buttons drawn as `unit status --json` reports them with no path in it, Gate all printing in the paper with no dialog, an accepted chapter's Open overlay with `axe-core` and Esc, Write… filling the agent's prompt from the unit contract and sending nothing, Accept selected disabled for chapters that cannot be accepted, the Assemble stage stating what must hold with a link to the stage that fixes each and Assemble… off with its reason, its fold of registry commands with Check run from it, the book filled in, and printed to the console, and, on a second copy with its chapters written and accepted, Assemble… run through its dialog (the author named there for that build only, the PDF unticked) and what the page shows compared with `draft book status --json`, with the outline unchanged, the Outline stage reading `spec.md` and its diff from the core and printing an align check in the paper, Sign the outline ready, a stop's panel in a bottom sheet at 375px with 44px targets (the Chapters table too), `axe-core` at the three widths in both themes and on the sheet, and the project unchanged after the session |
| `changes.test.ts` | a book chapter's **Changes since the last snapshot** on a copy of the sample project: Versions opening with the newest version's diff shown, its address without the request, and a reload not running it again |
| `versions.test.ts` | a draft's Versions on a copy of the sample project: a snapshot taken in the dialog, a second one refused while nothing has changed with its revision pass still started, an edit saved, Diff counting the changed words, Back up… on the snapshot, its file downloaded byte for byte in both browsers, then the draft's file deleted and brought back by Home's Restore from a file… with the downloaded archive, as it was at the snapshot; an upload cancelled part way, which the page drops before the server has any of it, with the focus back on its button; two files dropped on the dialog refused and one taken, up to the confirmation; nothing that scrolls sideways, and `axe-core` in both themes, at 1440 and 390px with a change report open and in each of the five dialogs |
| `checks-authorship.test.ts` | Checks › Authorship on a draft by two people and an agent: the table of authors `review results --json` gives, Declare author with its confirmation filing the report again and putting the focus back on its button, a run's form keeping the focus on its own button, an old review page address opening its check with Back at the page before, one paper's findings and the whole report narrowed to it, a report no check makes read whole, and axe at three widths in both themes |
| `checks.test.ts` | Review › Checks on a copy of the sample project: an old step's link opening its check with the sentence and findings `review results --json` gives, Run filing Authorship's report, Verbatim's Locate… under More, Show in draft landing on the finding with unsaved text kept in the editor and Back returning to the check, "older than the draft" after the draft changes, the list then one check at 390px with the browser's Back going to the list, and axe at three widths in both themes, also with the pointer on a step |
| `style.test.ts` | Review › Style on a copy of the sample project with all five papers seeded: a check's findings, one fixed in the draft's file, one dismissed and restored, one shown at its line; Papers to write like chosen as a mix of a collection and papers, each counted once, and measured; the agent's patterns, notes and clashes, and a line that cannot be read; the picker opened with the present choice and left by `Esc`; the agent's prompt filled once the draft is handed over; the same picker in a new draft; and `axe-core` at 1440, 1024 and 390px |
| `steps.test.ts` | the draft's step menu on a copy of the sample project's survey: its three layouts at 1440, 1024 and 375px, the guided groups and each mapped step's mark as `dossier status --steps --json` reports it, + Add a step in Advanced ticking a Dossier step (its group appearing), unticking a guided one and Reset to guided, the ticks kept in the browser, a search finding a step by its command, Versions as the one Backup step in Guided and Advanced, opened by an old step's link and found by that step's name, a step a link names shown though not ticked and its read printed to the console, Gate from the toolbar in the console, a group's icon opening its steps in a sheet at 1024px and focus back on that icon when it closes, 44px targets at 375px, `axe-core` at the three widths, on the sheet and on the palette in both themes, and the project unchanged after the session |
| `screens.test.ts` | the landing, Corpus › Search, the reader and a draft's Outline step: each screen's resize handles by keyboard, the Agent one width on every screen after a resize and after a reload, no horizontal scroll at 375px, a drag past a neighbour's minimum taking nothing from the pane beyond it, and the same with the Outline step's four panels and three handles, a mouse drag of each handle on the Outline step, the corpus screen and the reader past the flexible pane's minimum leaving every pane beyond the handle's neighbours drawn and stored as it was, after a reload too, and a pane dragged to its outer edge by its own handle still collapsing; and the dossier page's files, file and Agent at 1440px, its strip at 1024px and Files, File and Agent tabs at 375px |
| `outputs.test.ts` | the draft's writes on a copy of the sample project with all five papers seeded: Evidence sidecar writing its file, listed and opened read-only below its form, the static mount answering `404` for it, its Download saved byte for byte with no CSP refusal (V3, Chrome only, through `Browser.setDownloadBehavior`), Render answering with its PDF or the core's refusal (the gate, or no pandoc or LuaLaTeX, as on CI), Report's Rerun the agenda showing the filed report and drawing Recheck once an agenda is filed, `axe-core` with a result open in both themes at 1440 and 375px |
| `jobs.test.ts` | Sync on a copy of the sample project with all five papers seeded and a slow stand-in `pdftotext`: the re-parse confirmation at 375 and 1440px with focus on Cancel, Cancel and `Esc` sending nothing, Confirm and start sending the confirmed option (read back from the server's job), a real re-parse's progress in the status bar on the landing and Corpus › Search at 1440 and 375px, the same job after a reload, the ledger read again when it ends, every option off while it runs, the time of the last sync in the status bar and the result on the page once it ends, `axe-core` on the dialog and on the page |
| `home.test.ts` | the way home on a copy of the sample project, with a draft bound and a reply streamed: from Corpus › Search, the reader, the draft and the book by the top bar's name, the place switcher's Home and `Ctrl+Shift+0`, the same Agent pane, conversation and bound draft after each; the breadcrumb starting after the place; the place switcher naming the place at each of eight addresses at 1440, 1024 and 375px and reaching Activity, with `axe-core` there; the switcher a 44px target going home at 375px, where the name is left out; no top-bar control over another or outside the bar at 320, 375 and 390px; `axe-core` on the reader in both themes at 1440 and 375px |
| `authored.test.ts` | a person's own writes on a copy of the sample project with all five papers seeded: the survey's Outline step, with no `outline.md`, writing one from the draft's headings through its confirmation; a pick from Retrieval's One paper beside Prepare › Outline (a paper found by the chooser, a passage's Pick naming the cursor section) landing in `outline.md` at once, the section's count rising, a toast saying where and the console line; the paragraph search under Search all papers, opened by an old link to Retrieval (`unit=passage`, the overview paper given a paragraph sidecar by `--paragraphs`) run with no dialog, a paragraph's Pick filing it at once, and Add to the section's queries asking first and landing the query in `outline.md`; a pick from the reader through its draft selector, starting on "Choose a draft", Pick disabled with "Choose a draft first" and then "Choose a section in the outline first"; `axe-core` on the reader's split and the Outline step, Retrieval closed and open, at 1440, 1024 and 375px in both themes; the reader's split as Paper \| Outline tabs at 1024 and 375px with no horizontal scroll and no header control over the paper's title; Versions' Take a snapshot… asking first with focus on Cancel, its label typed in the dialog, and one taken only on its button, `axe-core` on the dialog; the draft editor (CodeMirror) opened from the toolbar's Edit in the draft's pane with its runtime styles under the page's style nonce and no CSP refusal (E1), the browser's spell checker on (E4), and a save whose failing gate's citekey shows at its line |
| `notes-upkeep.test.ts` | Figures, Working notes and Upkeep on a copy of the sample project: a draft with no figure and its first one drawn from a scaffold; the figures of a draft with one placed, one not and one missing, a picture made by Look and the layout check filed, where LaTeX is installed; the figure conventions switched on and read; the kept evidence whole and for one section; unsaved steering notes kept while `sections.md` is written from the draft; and each upkeep job with nothing to do and with something, pruning and renaming on disk after their confirmations. No serious axe violation, no sideways scroll at 1440, 1024 and 390, and 44px targets at 390 |
| `outline-retrieval.test.ts` | Retrieval beside the outline on a copy of the sample project with all five papers seeded: a search ticked for the dossier's log asking first and landing in `retrieval.md`, its results shown; and Retrieval closed and opened by its button with the paper's place and the results kept, the focus on the button and then in the pane, and no history entry; and at 1024 and 390px one of the two at a time, with no tabs of the page's own, and the outline shown when Outline is chosen in the Steps menu |
| `references.test.ts` | the language and the references on a copy of the sample project: an old Language link opening Scope, one chosen from the list confirmed and shown there and in `scope.md`, a tag set elsewhere kept in the list and shown again on Cancel, and one confirmed after the window crossed to a phone's width shown; References… last in Content's menu, starting at the draft's own heading, its confirmation following what is typed, and one reference section on disk after; words typed while that write runs kept, with the choice for a file changed on disk |
| `unavailable-reasons.test.ts` | why a button is off, on a copy of the sample project: on a phone, Retrieval's one line above the paragraphs saying why Pick is off, in view; and at 1440, 1024 and 390px, the draft toolbar still one row once an unsaved edit turns Revise… off, its reason in the row or in the ⋯ menu; and in Read at 1440 and 390px, the types off there named under the cards' capsules and in the Filters menu, the header within its 320px column. Each with no serious axe violation in either theme and no horizontal scroll |
| `touch.test.ts` | what a finger does on a copy of the sample project, on a touch screen (`hasTouch`) at 390 and 1024px: a topic group opened and closed from its popup; an unavailable Pick dimmed, its reason in view above it before and after a tap that does nothing; the toolbar's **Edit** opening section 3 while it is read; **Edit here**; who wrote a tinted word, and a citekey's preview with no keyboard hint; and each pane handle's menu at 1024px |
| `outline-folds.test.ts` | an outline with a pick whose paper the ledger does not hold, on a copy of the sample project: its picks folded at first and opened from their count in Sections, Read and Edit, "Not in the ledger" beside the missing paper's citekey, a section folded from its heading in Read and from the gutter in Edit, `outline.md` unchanged after it all, and `axe-core` and no horizontal scroll in each view at 1440 and 375px in both themes |
| `topics.test.ts` | the corpus screen's Topics views on a copy of the sample project with all five papers seeded: cytoscape's canvas drawn under `style-src 'self'` with no `<style>` of its own and no CSP refusal, the Groups cut kept between Table and Graph from the menu both ways and in the URL, two topics pinned in the table and Why no edge asked in Path with the core's sentence, the pins kept on the graph, Disagreements asking for the grid on opening, `#/topics` and `#/topics/graph` sent to the Table and the Graph with their query, `axe-core` on all four views in both themes at 1440, 1024 and 375px, `axe-core` in both themes and no sideways scroll at 1440, 1024 and 390px with the Corpus menu, Groups, a topic's details, its papers and one of them read open in turn |
| `papers-popup.test.ts` | Find and All papers with the details in the popup, by mouse at 1440px and by touch at 1024 and 390px: a row opening them, scrolling by key, each way of closing with one history entry gone and the focus back on the list, a title opening its paper, Open full page and its two ways back, a title in a new tab, a link to a paper the list lacks saying so or reading the paper it names, the table's scroll offset kept, and no sideways scroll down to a 380px pane |
| `popup.test.ts` | the details popup of Topics and Citations, by touch at 390 and 1024px and by mouse at 1440px: a node or a row opens it and the focus goes into it, the chosen node is never under it, it stays put while the view behind scrolls and covers neither the heading nor the view bar, Page Down scrolls it, ✕, `Esc` and a press on the view behind each close it with the focus back and the graph unmoved, a group opens and closes from it, a double press leaves it open, one that closes it chooses nothing behind, a click on its title keeps the focus in it, and it is kept when a side pane folds and the window changes tier |
| `popup-paper.test.ts` | a paper read in the details popup, from Topics by touch at 1024px and from Citations by mouse at 1440px: it fills the view and keeps the pane's width while the Agent handle is dragged and as the window changes; **‹ Details**, `Esc` and Back return to its details with the graph unmoved; a reload opens it again; a double press acts once; **Open full page** goes on where the popup stood; and that a button pressed before the paper has loaded stays in its place, in the popup and on the full page, at four window sizes |
| `topic-popup.test.ts` | what a topic's popup offers, by touch at 390 and 1024px and by mouse at 1440px: its papers, and one read and left with the list where it was; Look around at 1 and 2 steps; Open in table and Open in graph, the topic marked and in view each time; and a path's evidence read over the path, left with it as it was |
| `citations-popup.test.ts` | the same for a cited paper: Open paper, Cites and cited by, and Open in table and in graph, with the filter kept |
| `handle-menu.test.ts` | the menu a click on a pane's or the cards' handle opens, by mouse and by touch at 1440px, and inside the screen at 900, 1024 and 1440px: Reset width, Hide pane, Show pane, Make narrow and Hide cards; nothing after a drag; a drag right after a click moving the pane; the focus back on the handle; `axe-core` in both themes |
| `ask-topics.test.ts` | Ask about topics on a copy of the sample project: two topics chosen by keyboard and answered on the page with the console left shut; the other five questions answered by the real core; the overview saved as Markdown and offered; the Nodes filter carried over from Topics, said and taken off; `axe-core`, no horizontal scroll and nothing cut off at 1440, 1024, 390 and 320px |
| `citations.test.ts` | the corpus screen's Citations views on a copy of the sample project: without `papers/citation-network.gexf` the message after one request, and the network on Check again once the file is there; cytoscape under `style-src 'self'` with no `<style>` of its own and no CSP refusal; the same papers in the Table and the Graph for no filter, `cited_by_count:10..` and each preset; every paper's place, read from the canvas's `_cyreg.cy`, the same before, during and after a filter; a double-click that does no more than a click; Open on a corpus paper over the graph, closed by `Esc` and by ✕ with nothing moved and the focus back on Open; the filter, the paper, the zoom, the pan and the places kept over a visit to the Table; the graph fitted on a phone after a paper chosen in the table; an attribute added to the file giving a control and a column; `axe-core` on both views in both themes at 1440 and 390px, and no horizontal scroll |
| `profiles.test.ts` | Profiles › Readers › Cards on a copy of the sample project: the samples as `profile card list` gives them, one copied under a new name and a name in use refused, a term added in Sections and a word in Markdown and the file on disk then the one a person would have written, a text that does not parse kept in Markdown with its line, New card… filling the agent's box and sending nothing, a card deleted once asked, `axe-core` in both themes at 1440 and 375px, and at 375px 44px targets and no horizontal scroll on the list, the copy form and both editors |
| `reader-cards.test.ts` | a draft read as a card's reader on a copy of the sample project, with a stand-in agent that writes `reader.json` and runs the real `review reader`: Run… on Checks handing the draft over and filling the request once when pressed twice, nothing sent, the counts and findings shown there with no reload and the one naming an unknown citekey nowhere, the findings on the agenda with Dismiss and the card's name, Reader knows this and Dismiss beside the draft taking them off it, Dismiss on the agenda settling the card beside the draft and its Undo bringing it back, that line and its focused Undo in view after the last finding of a long list is dismissed at 1440 and 375px or accepted at 1440px, `axe-core` in both themes at 1440 and 375px on Checks, Report and the cards, and at 375px 44px targets and no horizontal scroll, and a changed card named as the reason the report is out of date |

The first page goes to `#/drafts/notes?step=outline`,
the Outline step whose steps, step and Agent pane the earlier files
drive (the harness gives `notes.md` a dossier, since the draft screen
sends a document with none to the landing, and the file itself, which
Read shows) (the retired `#/workspace` now redirects), once the router
has finished its first navigation
(it ignores a changed fragment before then); `launch({ start: "" })`
stays on the landing, as `app.test.ts` and `screens.test.ts` do.

`tests/webapp/agent/fake_claude.py` stands in for `claude` on the
server's `PATH`; in `codex.test.ts` `tests/webapp/agent/fake_codex.py`
stands in for `codex`, and in `opencode.test.ts`
`tests/webapp/agent/fake_opencode.py` stands in for `opencode serve`.
The webapp chooses OpenCode only with a real `rg` on `PATH`
(`bash scripts/install_full_pipeline.sh ripgrep`, or the `ripgrep`
package), though the fake never runs it. A prompt that is a JSON list
of steps tells the fake what to do: text in timed chunks, a tool call
that asks (with `run` to run the approved command), or, for Claude
Code, `together`, a list of calls that all wait for their answers at
once. No real model
runs and nothing is written outside a scratch directory: the server's
`CODEX_HOME` and its four XDG directories point into it, so the
webapp's Codex and OpenCode homes are never built under `~/.codex` or
`~/.local/share/opencode`.

`paper.test.ts` passes `launch()` the sample keys to seed, as `papers`:
`tests/webapp/seed_reader_project.py` writes their ledger rows and
files into the scratch project before the server starts, one paper per
rung of the passage ladder, and a stand-in `pdftotext` on the server's
`PATH` prints 800 short pages for the paper on the last rung, so the
test reads the same on every host and has a long list to scroll.
`sample_dt_sync_2023` is left out, so asking for it is the error state.
`search.test.ts` and `marks.test.ts` seed all five,
and the seed
files three of them in two collections, `twins` and
`twins.operations`.
A test that asks for an error status on purpose adds it to
`app.expected`, and the harness does not report it.

`seriousViolations()` stops every transition and animation while
`axe-core` runs, through a constructed stylesheet the page's CSP allows,
and names each violation's nodes: a colour caught mid-transition failed
`color-contrast` on a loaded runner. The tests in a file share
one page, so `search.test.ts` clears the box before each test, and one
failure stays in its own test.

`draft.test.ts` passes `launch()` `sample: true`, which copies
`docs/examples/sample-project` into the scratch project, its
`config.toml` included, and seeds three of its papers, so
`staleness-tutorial.md` passes the gate and `survey.md`, which cites the
two papers left out, fails it. The drafts it edits and rolls back are
that copy's.

## Running it

From `frontend/`, after `npm run build`:

| Browser | Install once | Run |
| --- | --- | --- |
| Chrome | `npm run e2e:browser` | `CHITRAGUPTA_PYTHON=../.venv-full/bin/python npm run e2e` |
| Firefox | `npm run e2e:firefox:browser` | `CHITRAGUPTA_PYTHON=../.venv-full/bin/python npm run e2e:firefox` |

Each install puts the build that `e2e/chrome-version` or
`e2e/firefox-version` pins into the gitignored `.cache/puppeteer/`.
`CHROME_PATH` and `FIREFOX_PATH` override the pinned browser. Chrome is
driven over the DevTools protocol and Firefox over WebDriver BiDi, both
through `puppeteer-core`. CI's `e2e` job runs Chrome
only, so run Firefox here before a pull request that changes the webapp.

In Firefox the whole suite runs except the checks that need the DevTools
protocol, each marked `it.skipIf(FIREFOX)`: an emulated colour scheme or
`prefers-reduced-motion`, a long press, the finger's reach of a handle,
a held response and a saved download. Puppeteer's `hasTouch` does not
make Firefox a touch screen to the page, so `touch.test.ts` checks that
in Chrome only; its taps are touches in both.
The harness accepts each browser's
name for the session stream's deliberate abort on a reload
(`net::ERR_ABORTED` in Chrome, `NS_BINDING_ABORTED` in Firefox).
Firefox also aborts every other request a page still has in flight
when a reload or navigation leaves it, such as Corpus › Search's list
or collections, and reports each abort just before or just after the
navigation's own request. The harness accepts such an abort only when
it is reported back to back with that navigation request, or after it
for a request the old page sent. Firefox can announce such a request
only after the navigation's own request; one announced before that
request is answered is the old page's too, since the new page cannot
have asked for anything yet. An abort the page makes itself is
still a failure, and `app.test.ts` checks both cases.

`docs-screenshots.test.ts`, `docs-new-draft-screenshots.test.ts`,
`docs-authorship-screenshots.test.ts`, `docs-topics-screenshots.test.ts`,
`docs-citations-screenshots.test.ts`, `docs-query-screenshots.test.ts`,
`docs-citekey-screenshots.test.ts`, `docs-guides-screenshots.test.ts`,
`docs-skeleton-screenshots.test.ts` and `docs-profiles-screenshots.test.ts`
retake the documentation's screenshots, `docs/images/web/` and
`docs/images/discovery/`, on copies of the sample project. All ten are
skipped unless `E2E_DOCS_SHOTS` is set:

```sh
E2E_DOCS_SHOTS=1 CHITRAGUPTA_PYTHON=../.venv-full/bin/python \
  npx vitest run --config vitest.e2e.config.ts e2e/docs-
```

They compress each picture with `pngquant` when that is on `PATH`.
Look at every picture before committing it.
The `docs-updater` skill, `.claude/skills/docs-updater/`, runs them all
with its `scripts/retake.sh`, puts back the pictures where only the
version number changed, and lists the rest.

## Browser facts

Measured on 2026-12-02 with chrome-headless-shell 158.0.8127.88 and
Firefox 161.0.1, at initial JS 103,086 bytes gzipped.

| # | Fact | Chrome | Firefox | Safari |
| --- | --- | --- | --- | --- |
| R1 | `Ctrl+Shift+1/2/3`, `Ctrl+/`, `Ctrl+.` and `F1` reach the capture-phase listener in a focused `<textarea>`, and `preventDefault` stops the browser's own action | holds (`shell`, `agent`, `card`, `help`) | holds, with no browser-specific code (same files) | by hand, below |
| R1a | `Ctrl+Shift+0` reaches the capture-phase listener in a focused `<textarea>` and goes home | holds (`home`) | holds, with no browser-specific code (`home`) | by hand, below |
| R2 | `Esc` (and in Safari `Cmd+.`) during a slow reply does not end the `fetch` stream | `Esc` holds (`agent`) | `Esc` holds (`agent`) | by hand, below |
| R3 | Reka's resize handle moves with `← →` and keeps `aria-valuenow`; its own `Enter` collapses only the panel before it, so `PaneHandle` handles `Enter` | holds (`shell`, vitest) | `← →` and `Enter` hold (`shell`) | not checked |
| R4 | `<Teleport defer>` with a changing `to` keeps the Agent pane's element and instance across tiers | holds (`shell`, `agent`, vitest) | holds (`shell`, `agent`) | not checked |
| R5 | `axe-core` run through `page.evaluate` raises no `securitypolicyviolation` | holds | holds | not checked |
| R6 | the Help folder's size | 5,986,006 bytes in 169 files; the build capped it at 7,000,000, raised to 7,500,000 by `plans/1423-draft-workspace.md` (7,416,687 bytes in 239 files on 2026-12-07) | | |
| R7 | the initial JS | 103,086 bytes gzipped; `npm run size` fails above 170,000 | | |

The Paper pane's facts (P1 to P6 of `plans/1337-paper-pane.md`),
measured on the same builds:

| # | Fact | Chrome | Firefox |
| --- | --- | --- | --- |
| P1 | `@tanstack/vue-virtual` sets each passage's position through Vue's `:style`, which raises no `securitypolicyviolation` | holds (`paper`) | holds (`paper`) |
| P2 | the longest paper's cost: 20,300 passages, 3.1 million characters (`seed_reader_project.py --long`) | 4,197,954 bytes in one answer, 256 ms to answer, 434 ms to the first passage painted; budget 5,000,000 bytes, 2 s and 4 s | 4,197,954 bytes, 249 ms, 441 ms |
| P3 | characters on the longest rendered line of a passage, in both themes, at `--reader-measure: 160ch` (76 at the earlier `62ch`) | 121 at 1440px, where the pane is narrower than the measure; 198 at 3840px, where the measure (1,281px) binds | 121 at 1440px; 197 at 3840px (1,280px) |
| P4 | rendered passages never overlap after 1440 → 1024px and a handle drag | holds (`paper`) | holds (`paper`) |
| P5 | the focused passage survives fifty screens of scrolling, and `↓` continues from it | holds (`paper`) | holds (`paper`) |
| P6 | the initial JS | 103,785 bytes gzipped with Ask agent; the reader and its list load on first open (15.5 KB) | |

The draft scope's page (S4 of `plans/1339-draft-scope.md`), measured on
2026-12-02 with chrome-headless-shell 157.0.8103.78 (S1 on 2026-12-03):

| # | Fact | Chrome |
| --- | --- | --- |
| S1 | the initial JS | 108,530 bytes gzipped when measured, with the top-bar draft selector then on the page. `plans/1423-draft-workspace.md` removed the selector: the Agent pane's header names the draft the agent writes, and the draft's own toolbar hands it over, so this figure no longer describes the page |
| S2 | `axe-core` with the selector's menu open | no longer applies: the top-bar draft selector and its menu went with `plans/1423-draft-workspace.md` |
| S3 | `axe-core` with the rollback dialog open | no serious violation (`draft`) |

The Corpus pane's facts (C1 and C6 of `plans/1338-corpus-pane.md`;
C7 for S3):

| # | Fact | Chrome | Firefox |
| --- | --- | --- | --- |
| C1 | the ledger list's route time and bytes at 638 rows | not measured: the owner's corpus is not on this host, and the sample project holds five papers | |
| C6 | `axe-core` on the listbox with `aria-activedescendant`, in both themes | holds (`corpus`) | holds (`corpus`) |
| C7 | the initial JS after S3 | 113,185 bytes gzipped; the list and the collection combobox load once there is a list to show | |

The search's facts (C2, C4, C5 and C7 for S4), measured on 2026-12-03
with the same builds:

| # | Fact | Chrome | Firefox |
| --- | --- | --- | --- |
| C2 | search time cold and warm, and bytes, with `k` = every parsed paper and `chars=300` | on the sample project only (four parsed papers), the builder timed in-process: 5.1 ms cold, 1.1 ms warm at the 90th percentile of ten queries run three times, at most 1,485 bytes. The owner's corpus is not on this host, so the 1 s budget is not yet tested at 638 rows | |
| C4 | `Ctrl+K` reaches the capture listener in a focused `<textarea>`, and `preventDefault` stops the browser's own action | holds (`search`) | holds (`search`) |
| C5 | `Esc` in an `<input type="search">` does not clear it natively before the chain runs: the first `Esc` clears the search with focus left in the box, the second leaves it | holds (`search`) | holds (`search`) |
| C7 | the initial JS after S4 | 114,583 bytes gzipped, with the search box, its store and the search's validator | |

The marks' facts (C3, C4, C6 and C7 for S5), measured on 2026-12-03
with the same builds:

| # | Fact | Chrome | Firefox |
| --- | --- | --- | --- |
| C3 | marking time, in vitest (`search-matches.test.ts`), best of three: the largest paper's size (20,297 passages, 3.1 million characters) for three terms; one streamed delta in a 200-item conversation | 6.6 ms and 0.07 ms in node, 10.3 ms and 0.10 ms under coverage; budgets 50 ms and 2 ms. The paper is matched with a realistic density (a term in one passage of ten); six marks in every passage took 58 ms, all of it in recording the marks | |
| C4 | `F3` and `Shift+F3` reach the capture listener with focus in the search box, and `preventDefault` stops the browser's own find-next | holds (`marks`) | holds (`marks`) |
| C6 | `axe-core` on the marks and the current mark (`--mark`, `--mark-current`), in both themes and at 375px | holds (`marks`) | holds (`marks`) |
| C7 | the initial JS after S5 | 117,133 bytes gzipped, with the marks, the counts and stepping | |

**P3 depends on the font.** `ch` is the width of `0`, and prose runs
narrower, so `160ch` holds about 198 characters in the host's
sans-serif (Noto Sans), as `80ch` held 101. The token is a cap, not a
width: at 1440px the pane is narrower than it, so the line fills the
pane. The test therefore checks widths, not characters: at 1440px the
text fills the room its passage gives it and stays inside the pane, and
at 3840px its width is the measure. A host whose default sans-serif is
wider or narrower, such as a CI runner's, passes the same way.
**A known gap in `Ctrl+/`.** The shortcut matches the key `/`. On a
layout where `/` needs `Shift` (German, French and others), the keys
pressed send another character with `Shift` held, so the list does not
open from the keyboard. It still opens from the Help sheet's "Keyboard
shortcuts" button. The browser runs above use a US layout and do not
show it.

The regenerable outputs' facts (V1 to V4 and R1 of
`plans/1270-regenerable-outputs.md`), measured on 2026-12-04.
Authored content's facts (`plans/1272-authored-content.md`), measured on
2026-12-05 with chrome-headless-shell 158.0.8127.88 and Firefox 161.0.1:

| # | Fact | Chrome | Firefox |
| --- | --- | --- | --- |
| E1 | CodeMirror 6's runtime styles, given the page's style nonce through `EditorView.cspNonce`, raise no `securitypolicyviolation` | holds (`authored`): a `<style>` carrying the nonce holds its rules, and the page logs no CSP refusal | holds (`authored`) |
| E2 | the editor's chunk, loaded only when Edit opens it | 185,145 bytes gzipped (CodeMirror with the Markdown mode, whose nested HTML, CSS and JavaScript modes it imports, `stex` and the lint extension); initial JS 135,004 bytes, under the 150,000 budget | |
| E3 | the largest draft as JSON against the 1 MiB cap | not measured: the owner's project is not on this host; the sample's largest draft is a few KiB. A larger save meets the middleware's `413` | |
| E4 | the browser's spell checker is on in the editor | the content element carries `spellcheck="true"` (`authored`); the underline itself is the browser's, checked by eye | the same; Safari by hand, below |
| P1 | the longest quotable passage, so a pick line's length is known | not measured on the owner's corpus, which is not on this host; on the papers `tests/webapp/_papers.py` seeds, the longest quotable passage is 437 characters folded to one line | |

`pdf-facts.test.ts` measures V1, V2 and V4; it needs a browser with a
PDF viewer and a host with LuaLaTeX, so CI skips it. Run it with
`E2E_PDF_FACTS=1 CHROME_PATH=<Chrome for Testing> npm run e2e -- e2e/pdf-facts.test.ts`,
or with `E2E_BROWSER=firefox` for the pinned Firefox; `E2E_PDF_SHOTS=<dir>`
saves the screenshots.

| # | Fact | Chrome | Firefox |
| --- | --- | --- | --- |
| V1 | a rendered PDF opened in a new top-level tab from a blob URL shows in the browser's viewer, with no CSP refusal on the page and no download | holds: Chrome for Testing 157.0.8103.78 in new headless mode, the PDF viewer drawing both pages of `staleness-tutorial.pdf`. chrome-headless-shell, the test's default, has no PDF viewer and is not counted | holds: Firefox 161.0.1, pdf.js drawing the same pages |
| V2 | the tab opens when `window.open` follows the `fetch` (0 and 1 s delay) | holds in both runs; headless browsers may enforce popup blocking less strictly than a person's, so Safari's check by hand covers it too | holds in both runs |
| V3 | the blob download raises no CSP refusal, and the saved file equals the one on disk | holds (`outputs`, `survey.evidence.md`) | holds (`versions`, a backup file); `outputs` leaves its own check out, which uses CDP's `Browser.setDownloadBehavior` |
| V4 | an `<iframe>` of a blob URL, an `<object>` and an `<embed>` are each refused by the page's CSP (`frame-src`, `object-src`, `object-src`); an `<iframe>` of the `/api/` URL raises no page violation but cannot carry the token and meets the response's `frame-ancestors 'none'` | holds | holds |
| R1 | a PDF render's time, and a `GET /api/paper` queued behind it on the one core thread | `survey.md` 7.3 s, the read waiting 6.8 s; `staleness-chapter.md` 7.6 s and 7.1 s. Above the 5 s the plan names, so reported to the owner for the process pool built later; nothing changed here. The owner's largest draft is not on this host | |

## Safari, by hand on a Mac

Safari runs only on macOS and is not automated here. Run this check
before a change to the shortcut table merges, and record the result and
the Safari version (Safari, About Safari) in the PR.

1. From a checkout with the webapp's Python dependencies installed, make
   the stand-in agent the `claude` on `PATH`:

   ```sh
   mkdir -p /tmp/fake-bin
   printf '#!/bin/sh\nexec "%s" "%s" "$@"\n' "$(command -v python3)" \
     "$PWD/tests/webapp/agent/fake_claude.py" > /tmp/fake-bin/claude
   chmod +x /tmp/fake-bin/claude
   ```

2. In a scratch project directory holding a copy of
   `config.toml.example` as `config.toml`, start the server with
   `PATH=/tmp/fake-bin:$PATH PYTHONPATH=<checkout> CHITRAGUPTA_PROJECT=$PWD
   python3 -m chitragupta webapp --no-browser --agent claude`, and open
   the URL it prints in Safari.
3. At each of four window widths, about 1440, 1024, 768 and 375px
   (Develop, Enter Responsive Design Mode, for the narrow two), with the
   cursor in the prompt box:
   - `Ctrl+Shift+1`, `Ctrl+Shift+2` and `Ctrl+Shift+3` focus the
     draft's steps, its step and the Agent pane, or switch the bottom tab below
     900px. Safari takes no screenshot: the pane keys use `Ctrl`, not
     `Cmd`.
   - `Ctrl+Shift+0` goes to the home screen from Corpus › Search, a
     paper and a draft, with the conversation still in the Agent pane.
   - ``Ctrl+Shift+` `` (backquote) folds the console under the work
     column and opens it again; Safari does not take it.
   - `F1` (with `fn` on a laptop keyboard) opens Help, and `Esc` closes
     it with focus back in the prompt box.
   - `Cmd+/` opens the shortcut list, which names `Cmd`, not `Ctrl`.
   - `Cmd+K` focuses the search box, opening it under the heading
     below 900px; Safari's own action for it does not run. With text
     typed, `Esc` clears the search and keeps focus in the box, and a
     second `Esc` returns focus to the prompt box, or below 900px, where
     the prompt box is hidden, to the open screen's heading.
4. Paste `[{"text": "A reply slow enough to press keys during it.",
   "chunks": 40, "delay": 0.2}]` into the prompt box and send it with
   `Cmd+Enter`. While it streams, press `Esc`, then `Cmd+.`:
   - after `Esc` the reply keeps arriving (R2);
   - `Cmd+.` stops the turn and the pane says "Stopped", and the page
     itself stays connected (Safari treats `Cmd+.` as cancel, R2).
5. Paste `[{"tool": "Bash", "input": {"command": "ls"}, "run": 1}]` and
   send it. The approval card takes focus; `Tab` cycles its three
   buttons; `Esc` and `Enter` on the card answer nothing; `Once` runs
   the command.
6. Stop the server. From the checkout, seed one paper into the scratch
   project with `CHITRAGUPTA_PROJECT=<scratch project>
   python3 -m tests.webapp.seed_reader_project sample_dt_overview_2024`,
   start the server again and open `#/paper/sample_dt_overview_2024`
   after the token in the address. At about 1440 and 375px:
   - `Tab` to the list of passages and `↓` to the third; `Cmd+Enter`
     puts "From sample_dt_overview_2024, page 2 (passage 3 of 4,
     docling):" and the quoted table into the prompt box, which takes
     focus with the caret at its end (below 900px, on the Agent tab);
   - clicking a passage and then its Ask agent button adds that passage
     after a blank line, and `Cmd+Enter` in the prompt box sends both;
   - with VoiceOver on, each ask is announced as "Passage added to the
     prompt".
   - click a passage, then type `asset` in the search box: `F3` (with
     `fn` on a laptop keyboard) and `Enter` go to the next of the
     paper's seven marks, `Shift+F3` and `Shift+Enter` to the previous
     one, with focus left in the box and Safari's own find-next not
     opening; `Esc` removes every mark and count.
7. Seed all five papers the same way (no key names them all), start the
   server again and open `#/corpus/search?q=twin&sort=year` at about
   1440px:
   - `Tab` to the table, `↓` to a row and `Enter`: the paper's details
     open in a popup, and `Esc` closes it with focus back on the table;
   - `Enter` again, then **Open paper** and **Open full page**: the
     paper opens beside its results list; `↓` twice in the list opens
     the paper two rows on after a short rest;
   - `Alt+←` (Option+←) and Safari's Back each return to the table
     with the search, the year sort, the scroll and the last paper
     opened selected, and focus on the table;
   - open a paper again, click into its text, and press `Esc`: the same
     return; with focus in the list's search box the first `Esc` only
     leaves the box;
   - `Cmd+K`, type `fac`, `↓` and `Enter` open the factory paper; with
     the popup open the first `Esc` closes it and leaves the text.
8. Open `#/drafts/notes` at about 1440 and 1024px:
   `Ctrl+Shift+1` focuses the step menu (at 1024px in its sheet),
   `Ctrl+Shift+2` the step and `Ctrl+Shift+3` the Agent. Open a group's
   sheet from the icon strip at 1024px and close it with `Esc`: focus is
   back on that icon (Y5). At 375px, `↑ ↓ Home End` move along the step
   menu and the book's subway.
9. On the same draft at about 1440px, in Read:
   - `Ctrl+Shift+E` opens Edit and again goes back to Read; Safari
     does not take it;
   - a click on a paragraph marks it, and **Edit here** beside it, or
     `Enter` on a focused paragraph, opens Edit at that line;
   - `Esc` in Edit with nothing unsaved goes back to Read.

Record each step as holds or fails, with the Safari version.

The landing, explorer and reader's facts (X1 to X7 of
`plans/1342-landing-explorer.md`), measured on 2026-12-03 with
chrome-headless-shell 158.0.8127.88 and Firefox 161.0.1:

| # | Fact | Chrome | Firefox |
| --- | --- | --- | --- |
| X1 | Reka 2.12's Splitter takes width from a panel that is not the handle's neighbour | it does: thirty `←` on the explorer's Agent handle at 1440px collapsed the details and then took the table from 739 to 420px. Reka also lays the whole group out afresh, from each panel's default size, whenever a panel's minimum changes, which drops a pointer drag in progress. Now no group has a third panel: the Agent sits beside the work column, and the side and flexible panes share a group inside it, so every handle has only its two neighbours. The work column's and the flexible pane's minimums are in px and read no saved width, so no drag changes them; the Agent's drag stops at the side pane's minimum beside the flexible pane's, and a side pane it narrows keeps its saved width, which only its own handle writes (`screens`) | holds (`screens`) |
| X2 | `axe-core` on the virtualised grid with `aria-activedescendant`, and on quick-find's popup with an active option | no serious violation in either theme (`explorer`) | holds (`explorer`) |
| X3 | `--find`, `--grouped` and `dossier status --all` times | on the sample project only (five papers, four dossiers), the builders timed in-process at the 90th percentile of ten runs: 0.37 ms, 0.36 ms and 6.6 ms. The owner's corpus is not on this host, so the budgets of 200 ms, 100 ms and 2 s are not yet tested at its size | |
| X4 | requests for a held `↓` through thirty rows of the table | none while the arrows move, and one `figures`, one `tldr show` and one paper once `Enter` opens the details (`explorer`); the sample project has five rows, so the last twenty-five presses hold the selection at the end | holds (`explorer`) |
| X4 | requests for thirty held `↓` in R1's list | one paper, opened after the rest by replace, and Back leaves R1 in one step (`reader`) | same |
| X5 | Back and `Alt+←` restore the explorer | Back holds, as do ← Results, ⤢ Table, the breadcrumb and `Esc` (`reader`). `Alt+←` is the browser's own shortcut, which Puppeteer's synthetic keys do not reach, so it joins the Safari check | Back and the four others hold (`reader`) |
| X6 | the restored `scrollTop` within one row of the saved one | holds at 1440 × 330px, the five sample papers' table scrolled to its end; a 5,000-row ledger would need 5,000 citekeys the sample does not have, so it is not generated | holds |
| X7 | the initial JS after S3 | 98,037 bytes gzipped, every screen loaded on first visit; the workspace's Corpus and Paper panes went with it | |
| X7 | the initial JS after S4 | 106,652 bytes gzipped, with the status bar every screen shows, its two stores and the drift report's validator; the landing loads on first visit (3.3 KB) and the new-draft dialog on first open | |
| X7 | the initial JS after S5 | 109,023 bytes gzipped, with quick-find on the top-bar box; the explorer loads on first visit (9.9 KB) | |
| X7 | the initial JS after S6 | 109,791 bytes gzipped, with R1's way back and the guard that selects the last paper opened; R1 loads on first visit | |

The draft steps' and book's facts (Y1 to Y5 of
`plans/1343-steps-rail-subway.md`), measured on 2026-12-03 with the
same two browsers:

| # | Fact | Chrome | Firefox |
| --- | --- | --- | --- |
| Y1 | `--steps` with the gate, and `--pipeline` on a 15-chapter book | on a copy of the sample project, synced, the builders timed in-process over ten runs: 4.2 ms for the survey's steps with its gate, and 4.0 ms for the pipeline of a signed fifteen-chapter outline. The owner's largest dossier and book are not on this host, so the budgets of 500 ms and 1 s are not yet tested at their size; the gate stays in `--steps` | |
| Y2 | Reka's Splitter with four panels and three handles keeps X1's neighbours rule | it does: four `→` on the Outline step's Corpus handle at 1440px widened the Corpus list by what the step lost, with the rail and the Agent unchanged (`screens`). Widened further by the keyboard, the rail yields to its icon form before the step would reach its minimum. A mouse drag past the step's minimum does take from the Corpus list and the rail, which X1's restore puts back, and the rail then yields to its icon form once the drag ends (`screens`) | holds (`screens`) |
| Y3 | `axe-core` on the nested rail, both icon forms, the rail's sheet and the book's bottom sheet | no serious violation at 1440, 1024 and 375px in either theme (`steps`, `book`) | holds (`steps`, `book`) |
| Y4 | the initial JS with the two screens lazy | 113,294 bytes gzipped after the draft steps, with the steps store the breadcrumb reads, and 113,599 after the book, whose store loads its validators on first use; both screens and their read validators load on first visit | |
| Y5 | focus back on the icon strip when the rail's sheet closes | holds (`steps`) | holds (`steps`); Safari in the written check |
