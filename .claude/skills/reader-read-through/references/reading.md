# Reading a draft as the reader on a card

You were given a draft, its `scope.md`, a card, the part to read, and
whether to read it alone. Do the whole reading yourself: start no other
agent. Paths are from the project root. Change no file but the hand-over in
the last section, and look at no earlier review of this draft.

## Become the reader

Run this first, with `--alone` added when you were told `Alone: yes`:

```bash
python -m chitragupta.review reader <draft> --card <name> --brief
```

It prints the card, the terms the book's earlier chapters taught, the
paths of those chapters, the words this reader is known to know, and a mark
of the text for the hand-over. Run it
once: a second time marks a later text. If it refuses, return its message and stop.

Then read `scope.md` and the draft: all of it, even when you report on one
section, so that you know what the reader has met by then. The draft's main
reader is still the one in `scope.md`; the card's reader reads it too.

| On the card | For this reader |
| --- | --- |
| Use freely, the terms taught earlier, and the known words | known |
| Remind in one clause | met before: needs a clause at first use |
| Explain at first use | new: needs an explanation at first use |
| Say which meaning is intended | needs the meaning said once |
| Start from | a familiar case an explanation can begin with |
| Wrong beliefs | report where the text would leave one standing |
| By chapter | use the entry that fits this draft, pass over the rest |

With `Card: draft-reader` there are no lists: `--brief` prints what
`scope.md` says of the draft's reader. Judge from it what such a person
knows, and quote it in `rule`.

A known word printed as `in another sense` is known only as its sentence uses
it. In its usual sense it may still be new.

## Make two lists, worst first

1. **Wording**, at most 20 items: the quote, the card line it breaks, and
   the smallest fix.
2. **Corrections**, no limit: recompute every worked number; compare lists,
   counts and cross-references; check that physical magnitudes and
   statements about software are plausible. Give the right value and say
   what it assumes. Read the tables, equations, code, captions and
   exercises too.

For the order of new terms, follow the draft. Report a term only if it is
used before it is explained.

When one of the card's readers knows a term and another does not, explain
it by comparison with something all of them know. If more than 20 wordings
are needed, put the terms that are new to all of them first.

Prefer adding a clause or a second example to removing one. Propose changes
only. Alter no claim, number, citation or definition in the draft yourself.

Report a correction only when your working, or a reason you can state, shows
the error, and leave out what you checked and found right. An empty list
is a good answer. Never write a citekey you have not seen in the draft.

## Check each term against what the reader knows

Do this for every term you are about to report, each of several in one
finding included, before you write the hand-over. With no earlier chapter
listed, pass over the last point:

- **Taught earlier or a known word, in the same sense:** known. Drop the
  finding, a reminder of it included. If something else in that sentence needs
  a fix, leave `term` out: a finding about a known term is settled at once, and
  nobody sees it.
- **Taught earlier, a known word or under *Use freely*, in another sense:**
  report it with `"sense": "other"`. Say in `why` what it means here and where
  the reader
  met it, and leave `rule` out unless the card itself asks for this word's
  meaning.
- **Neither:** look for it in the earlier chapters. If one
  explains the term, drop the finding and hand over a glossary line, since
  that chapter's glossary lacks it. If they only use it, keep the finding.

One line looks for all the terms in all the chapters:

```bash
grep -n -i -F -e "broker" -e "event log" <chapter> <chapter>
```

Give each term an `-e` of its own, the bare word and no phrase around it
(`HTTP`, not `HTTP is`), and each chapter's path as `--brief` printed it. Add
nothing else: the approval policy lets no `cd`, pipe, `-E` or `*` through, nor
the `Grep` tool.

One term the policy refuses stops the whole line. Of each term, search only
what stands before one of these: `'`, `"`, `$`, `*`, `?`, `[`, `{`, `~`, `\`,
`` ` ``, a `/` between spaces, a sign that is not on an English keyboard, or
the word `tree` or `find`, which are search programs. So `Bayes`, not `Bayes'
theorem`, and `fault`, not `fault tree`. When that leaves less than a word,
look for the term by reading the chapters.

Read the chapter around a line that may explain a term. If the search is
refused, read the chapters whole instead.

## Hand them over

Write `reader.json` in the draft's dossier folder, the one that holds
`scope.md`. Use your file tool: the approval policy may refuse a shell line
that writes it.

```json
{"card": "ece-me",
 "section": null,
 "as_read": "3fa85f64a1b2",
 "findings": [
   {"kind": "wording", "term": "broker",
    "quote": "The rig publishes to a broker.",
    "rule": "Explain at first use: broker",
    "why": "New to this reader, and not explained until later.",
    "fix": "The rig publishes to a broker, a program that passes messages on."},
   {"kind": "correction",
    "quote": "Ten megabytes a day is 1.2 kbit/s.",
    "why": "10 MB is 80 Mbit, and 80 000 000 / 86 400 s is 926 bit/s.",
    "fix": "926 bit/s, taking 1 MB as a million bytes"}],
 "glossary": [
   {"term": "event log", "unit": "ch-data",
    "sentence": "An event log keeps each change in order.",
    "definition": "a record of each change, in order"}]}
```

- `card` is the card's name, as you were given it.
- `section` is null for the whole draft, or the heading's title without
  its `#` marks. When you were given `Part: Results, line 84`, two headings
  share that title: write `"section": "Results", "line": 84`.
- `as_read` is the twelve characters `--brief` printed after `Text as read:`.
  The author may edit the draft while you read, and this tells the report.
- `quote` is copied exactly from the draft, and long enough to appear there
  once. For a table quote the row; for code, the line.
- `rule` is the card line a wording finding breaks: the heading and its
  bullet. When no bullet names the term, give the sentence under *Reader*
  that it breaks, never a bullet about something else. `term` is the term as
  the card or the draft writes it. Leave it out when the finding is about
  none, as with a wrong belief: a finding whose term is known is not shown as
  open.
- `sense` is `"other"` when the reader knows the word and it means something
  else here. Leave it out otherwise.
- `fix` holds the words to use, not advice about them.
- `why`, `fix`, `rule`, `term` and a glossary `definition` have at most 2000
  characters each.
- `glossary` is a list of the lines earlier chapters lack, empty when there
  is none. `unit` is the earlier chapter's file name without its suffix,
  and `sentence` is copied from that chapter.

Then run it, again with `--alone` if you were told so:

```bash
python -m chitragupta.review reader <draft> --card <name>
```

It deletes the file, files the report, and prints the counts and what it
left out. Run it once more, and no more than once, only when:

- it refused the file, as it does when it left out every finding: mend each
  reason it gave and write the file again first;
- it printed "No reader.json was taken in: none was waiting". Nothing of
  yours was filed, and the counts are an older reading's: check that the file
  is in the folder that holds `scope.md`, and write it there.

After a success, do not run it again: the list of what was left out is
printed once.

Return what the last run printed, word for word, and add nothing.
