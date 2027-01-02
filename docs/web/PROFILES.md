# 🪪 Reader cards in the webapp

Status: **how-to.**

Describe a kind of reader on a card, have an agent write a draft for
that reader or read one as them, and answer what it found. A card lists
the terms its reader uses freely, needs a reminder of or needs
explained, and what such readers often have wrong. In a book, the terms
in the earlier chapters' glossaries count as known. A reading needs a
finished draft ([Write a draft](WRITING-A-DRAFT.md)).

A card is optional: a draft can be read as the reader its own Scope describes.
For that, go to [Step 3](#-step-3-ask-for-a-reading). Make a card when several
drafts share a reader, or when it matters which terms are explained.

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

## 🖊 Write a draft for a card

**In a new draft**, choose **Advanced**, then **Reader card** under **2 Reader
& scope**. **Who is the reader?** below it takes text of your own. The card says
which terms the reader knows; your text adds what is special to this draft.
Simple asks for the text alone.

**In a draft you have**, open **Prepare › Scope**. The **Reader card** list is
above the text:

- Choose a card, or **No card** to take it off. The webapp shows the change to
  the file and asks first. Save your own edits before you choose.
- **Open the card ▸** goes to it, and a count says how many words you have
  marked as known for it.
- A card that was deleted or has problems reads **(cannot be used)**. Choose
  another, or No card.

**Draft › Content** then names the reader above the text, as in
**Reader: ECE + ME ▸ Scope**, which opens Scope.

The card changes no text by itself: the agent follows it from its next
request on. It uses the terms the reader knows freely, reminds or
explains the others, and puts the reader's wrong beliefs right. With no
card, it writes for the reader that `## Reader` in Scope describes.

## 📖 Step 3: ask for a reading

1. Open the draft in Edit, save it, and press **Read as…**. **Run…** opens
   the same form under **Review › Checks › Reader**.

    ![Read this draft as: This draft's reader, with the start of its
    description, and a part of the draft to choose, a line that you can keep
    editing meanwhile, and the Add to prompt
    button](../images/web/read-as-desktop.png)

2. Choose the reader, and the whole draft or one section. The list starts on
   the card the draft is written for, marked **(this draft's card)**. With no
   such card, it starts on the reader of the last reading. **This draft's
   reader** is whom **Prepare › Scope** describes under `## Reader`; it is the
   first choice when there is neither, and is missing when Scope describes
   nobody.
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
  why nothing was saved. It also says how many open findings of the last
  reading were not found again. **Close** takes the line away.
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
| **Reader knows this** | adds the term to the words this draft's reader knows, in one click and without changing the card, a sample or yours |
| **Dismiss** | hides the finding until its sentence changes; a correction for every card, a wording for this one |

**Undo** shows for a few seconds after each of the last two, and stays on
the finding under the filter **Settled**. The other filters are **All**,
**Wording** and **Errors**, which holds the corrections.

**In a book, a word is known from the chapter where you marked it, onwards.**
In a later chapter its finding is settled and says where it is known since:

![A settled Reader card in a later chapter: the term, "Known since" with the
title of the earlier chapter, the quote and the reason, and the button Remove
it there](../images/web/reader-known-since-desktop.png)

**Remove it there** takes the word off in that earlier chapter, after one
question that names it. The finding is then open again here, and in every
other chapter after that one.

- **A finding says when the reader knows the word in another sense.** It stays
  open until you mark it too.
- **A marked finding stays under Settled** when a later reading does not find it
  again, so you can still take the word off.
- **A word marked in another tab or a terminal** shows here within half a minute,
  or as soon as you come back to the window.
- **While the agent writes the draft**, a word is neither marked nor taken off,
  and the page says why.
- **The words are lines in Prepare › Scope**, and you can edit them there. When
  you have unsaved changes in Scope and mark a word, your text stays, and Scope
  offers both versions.

A word marked in a chapter of a book counts for that chapter and every
later one, for that card. A word under *Use freely* on a card counts for
every draft read with it.

**Filters ▾** above the cards has a Reader part:

- **Read by** picks whose findings you see, when the draft was read with
  several cards.
- **Terms an earlier chapter explains and its glossary lacks** lists a line
  for each such term. **Ask agent to add** fills the agent's box.

## 🕰 When a report is out of date

The dot above the cards names the card and the age of its reading. It turns
amber when the draft, the card, the reader in Scope or an earlier chapter
changed since, or the card is gone or has problems, and says which.
Terms marked with Reader knows this do not count. **Read as…** reads the draft again.

## 🔍 The same findings under Review

**Review › Checks › Reader** counts the findings for each card and lists
them, with the full report. **Run all but slow** leaves this check out.
**Review › Report** has them among the other findings of the draft, with
**Dismiss** and **Undo**, and files the agenda again by itself when what is open
changed. A finding you answer in one place is answered in the others.

## 🚧 Limits

A finding is a model's judgement, one reading does not find every term,
and the chapters' glossaries decide what counts as taught. Let one
reading of a draft finish before you start the next, or the findings of
one can be lost. In our trial, 23 of 38 corrections and 110 of 135
wordings were right, as judged by a model. Your cards are in
`content/profiles/readers/cards/`, and a reading's report is
`<draft>.reader.md` under `content/review/`.
