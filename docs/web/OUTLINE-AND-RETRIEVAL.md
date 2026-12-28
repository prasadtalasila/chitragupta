# 🗺 Outline and retrieval in the webapp

**Terminal twin:** [Writing process](../WRITING-PROCESS.md), Phase 2's
outline and retrieval steps.

Status: **how-to.**

Set a draft's structure and choose its evidence by hand, before or while
the agent writes. This page assumes a draft with a dossier ([Write a
draft](WRITING-A-DRAFT.md)) and a synced corpus;
[DOSSIER.md](../DOSSIER.md#outlinemd-the-humans-own-structure-declared-instead-of-guessed)
has the `outline.md` format and [RETRIEVAL.md](../RETRIEVAL.md) how the
search ranks.

## 🗺 Step 1: declare your own structure

The new-draft dialog's **4 Outline** writes `outline.md` with the
dossier. For a draft without one:

1. Open **Prepare › Outline**, and press **Start from the draft's
   headings**, or **Start empty** for an outline with no sections yet.
2. Confirm. Neither changes the draft, and neither writes over an outline
   that exists.

Prepare › Outline then shows the outline over the whole width. For each
section, it shows the brief, claims, queries and how many picks it has,
and above them the problems `draft dossier outline` reports.

The buttons above it are **⫼ Side by side**, **Read**, **Edit** and
**Sections**, with **Retrieval** at the right. You edit `outline.md` like
any other dossier file, and it is checked again after each save. While the
draft is [handed to the agent](DRAFT-ITERATION.md#-while-the-agent-holds-the-draft),
Edit and Side by side are off, and the outline is read only.

**Retrieval** opens a pane beside the outline, where you find the passages
for it. The same button closes the pane. What you typed in the outline,
your search and the paper you had open stay as they were. Where the two do
not fit side by side, Retrieval covers the outline, and the button brings
the outline back.

Picks start folded, so the sections stay in view:

- Click the count, such as **10 picks**, to show or hide them. This works
  in Sections, Read and Edit.
- The arrow beside a heading folds the whole section, in Read and Edit.
  In Edit, `Ctrl+Shift+[` and `Ctrl+Shift+]` (`Cmd+Alt+[` and `Cmd+Alt+]`
  on a Mac) fold and unfold at the cursor.
- The count says how many picks name a paper no draft may cite: one your
  corpus does not hold, has not parsed, or that has left your `.bib`.
  Each of those has "Not a parsed paper in your corpus" beside its
  citekey. In Edit that label is not part of the text, and is never
  saved.
- A `picks:` line typed by hand needs a blank line before it to fold in
  Read.

Folding never changes `outline.md`, and is not remembered: the picks are
folded again when you next open the outline.

In **Sections**, click a section to make it the cursor. Every Pick files
into the cursor section.

### 🔀 When a heading differs from the draft

Queries and picks belong to a section by its heading, so a heading you
rename in one file only cuts them off. **This heading differs from the
draft** then shows under that section, with both headings and three
choices:

- **Use the draft's heading** changes `outline.md`, after a confirmation,
  and keeps the section's brief, claims, queries and picks.
- **Use the outline's heading** changes the draft, in the editor only. It
  opens the draft in Edit with the change unsaved, so press **Save**.
- **Leave both** folds the note to one line. This browser remembers it
  until either heading changes.

The first two wait while the outline has unsaved edits.

## 📌 Step 2: pick passages from a paper

1. On **Prepare › Outline**, press **Retrieval**, then **One paper**.
2. Find a paper by citekey, author or title, and press its name. **Change
   paper** goes back to the search.
3. Press **Pick → *section*** on a passage. It files at once: a toast
   says where, the console's bar shows `draft dossier pick`, and the
   outline counts the pick.

![Prepare › Outline: the outline on the left with its cursor section
showing one pick, a paper's passages in the Retrieval pane on the right, a
toast saying where the pick was filed, and the console's bar with the
command](../images/web/outline-desktop.png)

## 🔎 Step 3: search the corpus for a section

**Search all papers**, the Retrieval pane's first tab, runs `draft
retrieve search` over paragraphs, with no confirmation.

1. Type in the **Query** box, or choose one of the cursor section's
   queries, and press **Search**.
2. Each paragraph found shows its paper, page and text, with **Pick**,
   **Read the paper** and **Evidence**, which shows the passages of that
   paper that fit the query.
3. If the query is new to the section, **Add to *section*'s queries**
   writes it into `outline.md` after a confirmation, where the skill
   will run it word for word.

A search is not logged unless you tick **Record this search in the
dossier's log**. The search, and any evidence you then open, is written
to `retrieval.md`, and each asks you first. The line under the box says
what the log and `evidence.md` hold so far.

**More** holds the other options of the two commands, such as how many
results to show, and whole papers instead of paragraphs.

![Prepare › Outline with Retrieval open: the outline on the left, and on
the right a search for "digital twin simulation" with one paragraph found,
its Pick, Read the paper and Evidence buttons, and Add to queries below
the box](../images/web/retrieval-desktop.png)

A search made before there was a draft can come here too: **Send to
section** on the [Query page](QUERY.md#-step-4-send-it-to-a-draft) adds
its query and passages to a section in one go. **Open outline**, in the
message that follows, shows them with Retrieval open.

To log evidence for a citekey you type yourself, use `draft retrieve
evidence --citekey <key> --log <draft>` in a terminal.

## ⏸ When the outline has unsaved edits

Pick and Add wait while the outline has unsaved edits, and Pick also
while no section is chosen. The reason stands beside the button, or once
above the paragraphs that a search found. Save the outline, or
press **Discard outline changes**, which asks first and drops the edits.

![Prepare › Outline with unsaved outline edits: "Save or discard the
outline first" and Discard outline changes above the outline, and a
passage's Pick button dimmed with that reason beside
it](../images/web/outline-discard-desktop.png)

## 📖 Picking from the reader

**Open full page**, above a paper opened from the Corpus screen, goes to
the reader, `#/paper/<citekey>`. A title on the Query page and a match
in the search box go there at once. **Pick into**, in the paper's
header, starts on the last draft opened, or on "Choose a draft". Choose
a draft and one of its sections, and each passage's Pick files into that
section.

![The reader: the results list on the left, a paper's passages beside
the chosen draft's outline, and the Pick into selector in the paper's
header](../images/web/reader-desktop.png)

## 📎 The paper's PDF

**Text | PDF**, beside the title of any open paper, switches between the
parsed text and the PDF itself. The PDF opens at the page you were
reading. From a [card's See source](DRAFT-ITERATION.md) it opens at the
cited passage, with an outline around it.

Select text in the PDF to copy it, or to use the two buttons above it:

- **Pick**, beside an outline, files the whole passage your selection is
  in, exactly as Pick does in the text.
- **Ask agent** adds that passage to the prompt.

Both stay greyed out until your selection is inside one passage, and the
line under them says why:

| It says | Because |
| --- | --- |
| Select text in the PDF first | nothing is selected |
| Select text inside one paragraph | the selection crosses into another passage |
| This text is not in the parsed paper: copy only | the parser left these words out, as it does page headings and captions, or put them in a passage that starts on another page |
| This page has no selectable text | the page is a scan |
| The PDF changed since the last sync: copy only | its pages may not match the text. **Sync** reads it again |

**PDF** is greyed out, with the reason, when the paper has no PDF or its
file has moved. `chitragupta corpus pdf <citekey>` prints where the file
is.

## ✍ Step 4: ask for the draft

With the outline settled, ask the agent for the draft, as [Write a
draft](WRITING-A-DRAFT.md#-step-4-hand-it-to-the-agent) says. The skill
runs the sections' queries word for word instead of writing its own.
