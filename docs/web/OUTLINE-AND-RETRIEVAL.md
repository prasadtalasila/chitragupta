# 🗺 Outline and retrieval in the webapp

**Terminal twin:** [Writing process](../WRITING-PROCESS.md), Phase 2's
outline and retrieval steps.

Status: **how-to.**

**Written for** an author who wants to declare a draft's structure and
choose its evidence by hand before, or while, the agent writes.
**Assumed:** a draft with a dossier ([Write a draft](WRITING-A-DRAFT.md))
and a synced corpus. **Not covered here:** the `outline.md` format,
which is [DOSSIER.md](../DOSSIER.md#outlinemd-the-humans-own-structure-declared-instead-of-guessed),
and how the search ranks, which is [RETRIEVAL.md](../RETRIEVAL.md).

## 🗺 Step 1: declare your own structure

In a terminal, `draft dossier init --outline` writes `outline.md` with
the dossier. In the webapp the dossier comes first, from the skill, and
**Prepare › Outline** offers a link to **Prepare › Skeleton** when there
is no `outline.md` yet. Skeleton runs `draft dossier skeleton` after a
confirmation: an outline from the draft's headings, never over an
existing one.

Prepare › Outline then splits the pane: the outline on the right, a
paper on the left. The outline shows each section's brief, claims,
queries and picks, and the problems `draft dossier outline` reports. A
pick whose citekey the ledger does not hold is marked "Not in the
ledger". The outline's own Read, Edit and Side by side sit in its
header, so `outline.md` is edited like any other dossier file and
checked again after each save.

Clicking a section makes it the cursor (`?section=` in the address), and
every Pick files into that section.

## 📌 Step 2: pick passages from a paper

On **Prepare › Outline**, find a paper by citekey, author or title,
then pick from its passages. Each passage's **Pick → *section*** files
it at once: a toast says where, the console shows `draft dossier pick`,
and the outline reloads with the pick counted.

![Prepare › Outline: a paper's passages on the left, the outline on the
right with its cursor section showing one pick, and the console showing
the draft dossier pick command](../images/web/outline-desktop.png)

## 🔎 Step 3: search the corpus for a section

**Prepare › Retrieval**, under Advanced, runs `draft retrieve search`
over paragraphs. The **Query** box offers the cursor section's queries,
or takes another. Each paragraph found shows its paper, page and text,
with **Pick**, **Read the paper** and **Evidence**. Searching asks for
no confirmation.

**Add to *section*'s queries** shows while the box holds a query the
section does not declare; it asks first, then writes the query into
`outline.md`, where the skill will run it verbatim.

![Prepare › Retrieval: a search for "digital twin simulation" with
paragraph results, each with Pick, Read the paper and Evidence, Add to
queries beside the box, and the outline on the
right](../images/web/retrieval-desktop.png)

## ⏸ When the outline has unsaved edits

Pick is disabled, with the reason, while the outline has unsaved edits
or no section is chosen. With unsaved edits, the outline's sections and
Retrieval say "Save or discard the outline first" beside **Discard
outline changes**, which asks first, drops the edits and enables Pick
and Add again; `outline.md` is not written. Where two halves of 380px do
not fit, the split becomes the tabs Paper | Outline.

![Prepare › Outline with unsaved outline edits: "Save or discard the
outline first" and Discard outline changes above the outline, and a
passage's Pick button disabled with that reason as its
tooltip](../images/web/outline-discard-desktop.png)

## 📖 Picking from the reader

Opening a paper from the Corpus screen goes to the reader,
`#/paper/<citekey>`, whose header holds a draft selector. It starts on
the last draft opened, or "Choose a draft". Once a draft and one of its
sections are chosen, each passage's Pick files into that section, as on
Prepare › Outline.

![The reader: the results list on the left, a paper's passages beside
the chosen draft's outline, and the draft selector in the paper's
header](../images/web/reader-desktop.png)

## ✍ Step 4: ask for the draft

With the outline settled, ask the agent for the draft, as
[Write a draft](WRITING-A-DRAFT.md#-step-4-ask-for-the-draft) says. The
skill runs the sections' queries verbatim instead of inventing its own.
