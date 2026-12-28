# ✅ Sign the outline off

**Webapp twin:** [Write a book in the webapp](../web/WRITING-A-BOOK.md).

Status: **tutorial**, step 2 of [Write a book](../WRITE-A-BOOK.md).

You need an outline that parses ([step 1](OUTLINE.md)). An outline
someone already signed has
[its own workflow](CHANGING-THE-OUTLINE.md).

## ▶ Step 2: sign the outline off

This is the first of the two human gates. `spec seed` and `unit accept`
refuse an unsigned outline, and an agent has to ask you before it can
run this:

```bash
chitragupta draft spec sign content/drafts/twins --by "Your Name"
chitragupta draft spec status content/drafts/twins
```

```text
content/specs/twins/spec.md: Composable Twins
  2 parts, 4 chapters, 4 sections
  signed off at digest f4e651439a8d.
```

**The first `sign` also dates your copyright page.** It writes the
current year over the `<year>` placeholder in
`content/specs/twins/copyright.tex`, and says so:

```text
Wrote the year 2026 into content/specs/twins/copyright.tex; change it there by hand from now on.
```

Later signings leave that file alone
([why](FRONT-MATTER.md#-the-copyright-page)).

`sign` writes two files beside `spec.md`. `signoff.md` holds a
twelve-hex digest of the outline
([why a separate file](DESIGN-NOTES.md#-why-sign-off-is-a-sibling-file))
and one digest per chapter. `spec.signed.md` keeps the text you signed.
`status` tells three states apart:

| State | Exit | Means |
| --- | --- | --- |
| signed off at digest `x` | 0 | the approved outline is the one on disk |
| not signed off | 1 | nobody has approved this outline yet |
| changed since sign-off | 1 | approved at one digest, now another |

That exit code is [not a gate](DESIGN-NOTES.md#-what-statuss-exit-code-is-and-is-not).

After a change, `status` names the chapters that moved. Here is a reword
of `ch-cost`'s brief:

```text
content/specs/twins/spec.md: Composable Twins
  2 parts, 4 chapters, 4 sections
  changed since sign-off: approved at f4e651439a8d, now 90aec8eb1351.
  chapters changed: ch-cost
```

The other chapters keep their approval, so revising one does not freeze
the rest ([why](DESIGN-NOTES.md#-why-sign-off-is-recorded-per-chapter)).

A chapter's digest covers only its own `###` span, so an edit to a part
(its `{#id}`, its heading or its brief), or moving a chapter into another
part, changes no chapter digest. `status` compares each chapter's part
with `spec.signed.md` instead, and names the chapters it affects:

```text
  chapters whose part changed: ch-cost
```

`unit accept` refuses those chapters, naming the part, until you sign
again. A chapter already accepted stays accepted. An outline signed
before `spec.signed.md` existed has nothing to compare, and `accept`
works as it did until the next `sign`.

`spec show --text` prints `spec.md` and, below it, what changed since
the text you signed; the webapp's Outline stage draws the same diff.
`spec write` replaces `spec.md` from stdin and never signs it:

```bash
chitragupta draft spec write content/drafts/twins < spec-edited.md
```

`status --pipeline` prints the whole book as five stops: the outline,
this sign-off, the chapters, assembly, and your final read. The last one
always says `unrecorded`, because no command records that you read the
book. Under a stop, `Next:` says what it needs next.

```bash
chitragupta draft spec status content/drafts/twins --pipeline
```

The webapp draws four stages: Outline, Chapters, Assemble and Read.

Next: [write and accept the chapters](CHAPTERS.md).
