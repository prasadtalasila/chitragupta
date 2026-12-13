# 🗺 Outline and retrieval in the webapp

**Terminal twin:** [Writing process](../WRITING-PROCESS.md), Phase 2's
outline and retrieval steps.

Status: **how-to.**

**Written for** an author who wants to set a draft's structure and
choose its evidence by hand, before or while the agent writes.
**Assumed:** a draft with a dossier ([Write a draft](WRITING-A-DRAFT.md))
and a synced corpus. **Not covered here:** the `outline.md` format,
which is [DOSSIER.md](../DOSSIER.md#outlinemd-the-humans-own-structure-declared-instead-of-guessed),
and how the search ranks, which is [RETRIEVAL.md](../RETRIEVAL.md).

## 🗺 Step 1: declare your own structure

In a terminal, `draft dossier init --outline` writes `outline.md` with
the dossier. In the webapp the skill makes the dossier first, so the
outline may not exist yet:

1. Open **Prepare › Outline**. With no `outline.md`, it links to
   **Prepare › Skeleton**.
2. On Skeleton, confirm to run `draft dossier skeleton`. It writes an
   outline from the draft's headings, and never over an existing one.

Prepare › Outline then splits the pane: a paper on the left, the
outline on the right. For each section, the outline shows its brief,
claims, queries and picks, and the problems `draft dossier outline`
reports. A pick whose citekey the ledger does not hold is marked "Not
in the ledger".

The outline's header has its own Read, Edit and Side by side. You edit
`outline.md` like any other dossier file, and it is checked again after
each save.

Click a section to make it the cursor (`?section=` in the address).
Every Pick files into the cursor section.

## 📌 Step 2: pick passages from a paper

1. On **Prepare › Outline**, find a paper by citekey, author or title.
2. Press **Pick → *section*** on a passage. It files at once: a toast
   says where, the console shows `draft dossier pick`, and the outline
   reloads with the pick counted.

![Prepare › Outline: a paper's passages on the left, the outline on the
right with its cursor section showing one pick, and the console showing
the draft dossier pick command](../images/web/outline-desktop.png)

## 🔎 Step 3: search the corpus for a section

**Prepare › Retrieval**, under Advanced, runs `draft retrieve search`
over paragraphs, with no confirmation.

1. Type in the **Query** box, or choose one of the cursor section's
   queries.
2. Each paragraph found shows its paper, page and text, with **Pick**,
   **Read the paper** and **Evidence**.
3. If the query is new to the section, **Add to *section*'s queries**
   appears beside the box. After a confirmation it writes the query
   into `outline.md`, where the skill will run it word for word.

![Prepare › Retrieval: a search for "digital twin simulation" with
paragraph results, each with Pick, Read the paper and Evidence, Add to
queries beside the box, and the outline on the
right](../images/web/retrieval-desktop.png)

## ⏸ When the outline has unsaved edits

Pick and Add are disabled while the outline has unsaved edits, and Pick
also while no section is chosen; each shows the reason. With unsaved
edits, the outline's sections and Retrieval say "Save or discard the
outline first" beside **Discard outline changes**. That asks first,
drops the edits without writing `outline.md`, and enables Pick and Add
again.

Where two halves of 380px do not fit, the split becomes tabs: Paper |
Outline on Prepare › Outline, Passages | Outline on Retrieval.

![Prepare › Outline with unsaved outline edits: "Save or discard the
outline first" and Discard outline changes above the outline, and a
passage's Pick button disabled with that reason as its
tooltip](../images/web/outline-discard-desktop.png)

## 📖 Picking from the reader

A paper opened from the Corpus screen goes to the reader,
`#/paper/<citekey>`. Its header holds a draft selector, which starts on
the last draft opened, or on "Choose a draft". Choose a draft and one
of its sections, and each passage's Pick files into that section, as
on Prepare › Outline.

![The reader: the results list on the left, a paper's passages beside
the chosen draft's outline, and the draft selector in the paper's
header](../images/web/reader-desktop.png)

## ✍ Step 4: ask for the draft

With the outline settled, ask the agent for the draft, as
[Write a draft](WRITING-A-DRAFT.md#-step-4-hand-it-to-the-agent) says. The
skill runs the sections' queries word for word instead of writing its
own.
