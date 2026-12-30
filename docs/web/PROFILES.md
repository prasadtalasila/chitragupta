# 🪪 Reader cards in the webapp

**Terminal twin:** [Reader cards and the read-through](../PROFILES.md).

Status: **how-to.**

Describe a kind of reader on a card, have an agent read a draft as that
reader, and answer what it found. The terminal twin says [what a card
holds](../PROFILES.md#-what-a-card-is) and [what earlier chapters
teach](../PROFILES.md#-what-earlier-chapters-teach). This page assumes a
finished draft ([Write a draft](WRITING-A-DRAFT.md)).

The screenshots come from the [sample project](../examples/README.md).

## ✍ Step 1: make a card

**Profiles** in the top bar lists the cards. A card marked **sample** comes
with chitragupta and is never changed.

- **Copy to edit**, on a sample, asks for a new name and opens the copy. A
  name has lower-case letters, digits and single hyphens, at most 40
  characters.
- **New card…** asks who the reader is. **Ask agent to write it** puts the
  request in the agent's box: read it and press Send. The agent asks you
  before it saves the file, here in the webapp, and the card then shows in the
  list.

## 🔧 Step 2: edit it

![A card open in Sections: Save, Ask agent to revise and Delete, the
Sections and Markdown switch, then the title, the reader, and the first
terms under Use freely, each with a × to take it
out](../images/web/profiles-card-desktop.png)

Your own card opens in **Sections**, with a box for each part. Type a term
and press `Enter` to add it; the × beside a term takes it out. A copy keeps
the title of its sample until you change it in the **Title** box.

**Markdown** shows the same text as the file holds it. While it has a
problem, the page lists each one with its line, and Sections is off until
they are mended.

**Save** checks the card and writes the file. If the file changed on disk
since you opened it, nothing is written over: you compare the two texts and
press **Discard mine** or **Keep mine**. So you may edit the file in your
own editor too. **Ask agent to revise…** fills the agent's box, once the
card is saved, and **Delete…** asks first.

## 📖 Step 3: ask for a reading

1. Open the draft in Edit, save it, and press **Read as…**. **Run…** opens
   the same form under **Review › Checks › Reader**.

    ![Read this draft as: a reader card and a part of the draft to choose,
    a line that you can keep editing meanwhile, and the Add to prompt
    button](../images/web/read-as-desktop.png)

2. Choose the card, and the whole draft or one section. For a chapter of a
   book you can tick **Read it by itself, without the earlier chapters**.
3. Press **Add to prompt**, read the request, and press Send.

**A separate agent does the reading**, since the one you talk to may have
written the draft. It leaves the text as it is.

**You keep the draft and can go on editing.** An agent that *Reads only* may
save this report and nothing else, and only while the line below shows; it
asks you about any other. While it writes another draft, it saves
findings for that one alone, and the form asks you to take that draft back
first.

While the agent reads, a line above the text and on **Review › Checks ›
Reader** says who reads and since when:

- **If you change a sentence before the reading is done, a finding about it
  does not show.** The report then counts as out of date.
- **Cancel** stops the reading and saves nothing. The earlier report stays as
  it was. If your request asked for more than the reading, the line first says
  that your whole request stops. Cancel is off while the findings are being
  saved, which takes seconds. You can edit and answer findings meanwhile.
- When it ends, the line gives the counts, with **See the findings**, or says
  why nothing was saved. A reading that found nothing says how many earlier
  findings it replaces. **Close** takes the line away.
- When a reader stops without saving, the webapp does not hear of it. The
  line then stays until the whole request ends.

The line is in the browser tab whose agent reads.

**With OpenCode the reading needs a new conversation**, because the webapp
starts no separate agent there. When the present one has begun, the form
says so and offers **New conversation…**. Start it, then press Read as…
again.

## 🃏 Step 4: answer the findings

The findings stand beside their sentences as **Reader** cards, in Edit and
in Read. Below, the first card is open:

![Edit with the cards beside the text: an open Reader card about
"timestamped reading" with its quote, the reason, the card's line, the
suggested words, and Ask agent to fix, Reader knows this and Dismiss, then
more Reader cards, one row each](../images/web/draft-edit-desktop.png)

A card about **wording** names something this reader cannot follow. A
**correction** names something that looks wrong. It is a model's judgement,
so check it first.

| Button | What it does |
| --- | --- |
| **Ask agent to fix** | puts the finding in the agent's box, for you to send |
| **Reader knows this** | moves the term to *Use freely* on the card, which settles it in every draft read with that card |
| **Dismiss** | hides the finding until its sentence changes; a correction for every card, a wording for this one |

**Undo** shows for a few seconds after each of the last two, and stays on
the finding under the filter **Settled**. A term that was already under
*Use freely* when the draft was read has no Undo: that line is yours. The
other filters are **All**, **Wording** and **Errors**, which holds the
corrections.

**On a sample, Reader knows this asks for a copy first.** Give the copy a
name, and this draft's findings move to it with what you dismissed. Those of
your other drafts stay with the sample.

**Filters ▾** above the cards has a Reader part:

- **Read by** picks whose findings you see, when the draft was read with
  several cards.
- **Terms an earlier chapter explains and its glossary lacks** lists a line
  for each such term. **Ask agent to add** fills the agent's box.

## 🕰 When a report is out of date

The dot above the cards names the card and the age of its reading. It turns
amber when the draft, the card or an earlier chapter changed since, or the
card is gone or has problems, and says which. Terms marked with Reader knows
this do not count. **Read as…** reads the draft again.

## 🔍 The same findings under Review

**Review › Checks › Reader** counts the findings for each card and lists
them, with the full report. **Run all but slow** leaves this check out.
**Review › Report** has them among the other findings of the draft, once
you press **Rerun the agenda**, with **Dismiss** and **Undo**. A finding you dismiss
in one place is dismissed in the other.

## 🚧 Limits

A finding is a model's judgement, one reading does not find every term, and
the chapters' glossaries decide what counts as taught. The terminal twin has
[the limits, with the numbers of our trial](../PROFILES.md#-limits), and
[where the files are](../PROFILES.md#-where-the-files-are).
