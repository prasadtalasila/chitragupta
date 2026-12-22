# 🛠 Retrofitting a book drafted before this track

Status: **workflow**, part of [Write a book](../WRITE-A-BOOK.md).

A book whose chapters already exist, in one directory under
`content/drafts/`, can be brought under the track without rewriting a
word. You derive the outline from the book:

1. Take the parts, and the order of their chapters, from the table of
   contents the book already has.
2. Take each chapter's title from that chapter's own `#` heading, not
   from the table of contents' paraphrase.
3. Make each unit id the chapter's **filename stem**, so `unit accept`
   finds the prose where it already is.

One chapter is then one unit: a `####` section whose id is the filename,
under a `###` chapter entry with the same title. `book.tex` takes the
printed title from the chapter's own heading, so it prints once.

Say in the outline that it was retrofitted, and from what, and read it
before you sign it: a sign-off records a person's decision. An outline
with no Solutions page also needs a `- solutions: chapter-end` or `none`
line ([exercises and solutions](SOLUTIONS.md)).

A retrofitted book can take front and back matter like any other, by
adding [the reserved parts](OUTLINE.md#-front-matter-appendices-and-back-matter)
to its outline. From here the steps are the same as for any book
([step 3 on](CHAPTERS.md)).
