# 🎓 Beginner's tutorial

Status: **tutorial.**

In this tutorial you use the webapp on a small sample project: five short
made-up papers and a few finished drafts about digital twins. You read the
papers in, ask them a question, check a citation, edit a chapter and undo
the edit. It takes about 20 minutes.

Nothing here touches your own papers. The coding agent is needed only for
the optional step 9.

## 🔧 Before you start

You need:

- **chitragupta**, installed with `pip install chitragupta-cli`
  ([PACKAGING.md](../PACKAGING.md) has the details).
- **`pdftotext`**, which reads the PDFs. `chitragupta doctor` says
  whether you have it.
- **One coding agent**: Claude Code, Codex or OpenCode. The webapp does
  not start without one, even if you never send it a message.
- **Git**, to fetch the sample project.

## 📥 1. Get the sample project

1. In a terminal, copy the sample project into a folder of your own:

    ```console
    git clone --depth 1 https://github.com/prasadtalasila/chitragupta
    cp -r chitragupta/docs/examples/sample-project my-first-project
    cd my-first-project
    ```

2. Start the webapp. Use `codex` or `opencode` in place of `claude` if
   that is the agent you have:

    ```console
    chitragupta webapp --agent claude
    ```

Your browser opens on **Home**. If it does not, open the link that the
terminal prints. Leave the terminal running until you finish.

## 👀 2. Look around

![Home: the Start a draft cards on the left, and the Continue tree on the
right, each draft with its drift and stale marks and a ⋯
menu](../images/web/home-desktop.png)

- **Start a draft** has a card for each kind of document. In a window
  under about 1340px the cards are behind **+ New draft**.
- **Continue** lists the drafts that exist. The sample project has four,
  and a small book.
- The **Agent** pane is on the right, and the **Console** along the
  bottom.

Press `F1` at any time for help, and `Esc` to close it.
[User interface](USER-INTERFACE.md) names every part.

## 🔄 3. Read the papers in

The papers are PDFs in `papers/`. chitragupta has to read them before it
can search or check anything.

1. Press **Sync** in the status bar, at the bottom right. The **Sync and
   enrich** page opens.
2. Leave both boxes under **Sync** clear, and press **Start sync**.
3. Wait a few seconds for "Parsed 5, skipped 0, failed 0, no PDF 0,
   stale 0." The status bar now says when the last sync was.

The console shows the command that ran, `chitragupta corpus sync`. Every
button does this, so you can always see what happened.

> **Tip:** Run Sync again whenever you add papers. It reads only what is
> new or changed.

## 🔎 4. Ask your papers a question

1. Press **Query** in the menu on the left. (From another page, press
   **Corpus** in the top bar first.)
2. Type `stale data operator trust` and press `Enter`.

    ![The Query page: the words "stale data operator trust", three papers
    found, and the first paper's passages with those words
    marked](../images/web/tutorial-query-desktop.png)

    Three papers answer, each with the passages that match and your
    words marked. This is a search and not an agent: every line comes
    from a paper.

3. Click the first paper's title to read it. Press `F3` to go to the next
   marked word.

> **Note:** The page says that these passages cannot be picked. Picking
> needs numbered passages, which **Enrich**, on the page of step 3, adds. You
> do not need it here.

## 📖 5. Open a draft and check its citations

1. Press **Home**. Under **Continue › Textbook chapter**, press
   **⋯** beside *Chapter 3: Staleness, and Why a Twin Must Know Its Own
   Age*, then **Open the draft**.
2. Read the first lines. The grey labels, such as
   `sample_dt_factory_2022`, are **citekeys**: each names a paper in the
   library.
3. Press **Check citations** above the text. In a narrow window it is in
   the **⋯** menu.

A line under the buttons says "All 4 citations are in your corpus.", and
the button gets a ✓. This check, the **citation gate**, makes sure that
every citekey belongs to a paper you have and that its PDF was read. It
is the one check a draft must pass.

![The chapter in Read with its toolbar, the steps on the left, and the
check's result under the toolbar](../images/web/draft-read-desktop.png)

## 🔖 6. Look behind a citation

The gate says that a paper exists. It cannot say that the paper supports
the sentence, so that check is yours.

1. In section 3.1, rest the pointer on `sample_dt_factory_2022`, or tap
   it on a touch screen. A preview names the paper and the page that fits
   the sentence best.
2. Press **Open paper** in the preview. The paper opens at that page, under
   the sentence that cites it.

    ![The cited paper open over the chapter: the sentence that cites it on
    top, and page 2 of the paper below, marked as the matched
    page](../images/web/tutorial-source-desktop.png)

3. Compare the two. Does the page say what the sentence claims?
4. Press `Esc` to go back.

## ✏ 7. Change the draft, safely

Keep a copy first, so that you can go back to it:

1. In the steps on the left, under **Backup**, press **Versions**, then
   **Take a snapshot…**.
2. Type `before my edit` as the label, and press **Take a snapshot**.

Now make a change:

1. Under **Draft**, press **Content**, then press **Edit** above the text.
2. Click at the end of line 8, after "no value at all.". Type a space, then
   `You need no programming for this.`
3. Press **Save**.

    ![The chapter in Edit after the save: the new sentence at the end of line
    8, "All 4 citations are in your corpus." above the text, and the cards on the
    right](../images/web/tutorial-edit-desktop.png)

The line above the text says "All 4 citations are in your corpus."
Saving checks the citations for you. The webapp also took a snapshot of
its own, because the file was last written outside it.

The **cards** beside the text are suggestions: a source worth checking, a
word worth changing, or a term one kind of reader may not know. None of
them stops you. Press **Read** to see your
sentence in place.

## ⏪ 8. Undo it

1. Under **Backup**, press **Versions**. The list has your snapshot,
   *before my edit*, and the webapp's own above it.
2. On the row *before my edit*, press **Roll back…**.
3. A dialog lists each file it will write. Press **Roll back** in it.
4. Under **Draft**, press **Content**. Your sentence is gone.

You lost nothing: before it rolled back, the webapp kept the edited
chapter as another version.

## 🤖 9. Ask the agent (optional)

This step sends the chapter to your coding agent and uses its allowance.

1. On the chapter's toolbar, press **Hand to agent**. The Agent pane now
   names the chapter as the one draft it may write. You can read the
   chapter meanwhile, but not edit it.
2. Under **Message the agent**, type `Shorten section 3.1 to three
   sentences and keep both citations.`
3. Press **Send**, and watch the steps go by. If a card asks for
   permission, read what it wants to do and answer it.
4. When it finishes, read the section again and press **Check
   citations**.
5. Press **Agent writes ▾**, then **Take back**. The agent can no longer
   write the chapter, and you can edit it again.

If you do not like the result, roll back as in step 8.

## 🎉 Next steps

You read papers in, searched them, checked a citation, edited a draft and
undid the edit. To stop the webapp, press `Ctrl+C` in the terminal. You
can delete `my-first-project` whenever you like.

- [Quickstart](QUICKSTART.md): start a project with your own papers.
- [Write a draft](WRITING-A-DRAFT.md): go from an idea to a finished
  document.
- [Review a draft](REVIEW.md): the other checks, and what each one means.
- [Webapp cheat sheet](CHEATSHEET.md): find the button for a task.
