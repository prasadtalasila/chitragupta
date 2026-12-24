# ✍ House style: the prose axis, and what persists across drafts

Status: **reference.**

Prose is the axis an unattended loop can improve best. This page
says why, what the objective function is, and which of a user's
preferences outlive the draft that prompted them.

[AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md) owns the loop's machinery,
[WRITING-STANDARDS.md](WRITING-STANDARDS.md) the standard being checked
against, and [DRAFT-ITERATION.md](DRAFT-ITERATION.md) the dossier. Why the
line falls where it does is
[AUTO-IMPROVEMENT-RATIONALE.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTO-IMPROVEMENT-RATIONALE.md).

## 🔑 The rule that decides everything

> **R3:** "An unattended item's check is **binary**. No continuous score
> is ever the thing being optimised."
>
> From [AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md#-the-requirements),
> which owns the wording.

A continuous score invites the loop to optimise the score instead of the
draft. A count of binary conformance failures is safe to drive to zero; a
quality score is not safe to maximise.

Applied to language, the rule cuts the axis in two. "Apply §2" is binary:
"obviously" is present or it is not. "Improve the readability" is not, and
no amount of care in the prompt makes it so.

## ⚠ Why a readability index is a trap

Flesch-Kincaid and its relatives look like the `val_bpb` this pipeline is
missing: one number, cheaply computed, comparable across revisions. They
are functions of sentence length and syllable count. A loop minimising
grade level will split sentences past the point where the argument
survives the break, and will replace precise technical vocabulary with
shorter, vaguer words, because to the metric a polysyllabic term is
indistinguishable from bad writing. The result scores better and reads
worse, and every one of those edits passes its own re-check.

An index may still be reported: a grade level that moves sharply between
revisions is worth a human's attention. It may never be the thing being
optimised.

## 🎯 The objective function already exists

[WRITING-STANDARDS.md](WRITING-STANDARDS.md) is the objective function.
Its §2 and §4 are conformance rules with a decidable answer. The
rule-by-rule triage is
[WRITING-STANDARDS.md §9](WRITING-STANDARDS.md#-9-what-is-checked-mechanically-and-what-is-not),
which names for each rule whether it is decidable and whether a machine
may act on it unattended.

The apparatus around it, none of which needs a model:

- **The recorded dialect.** A `language:` line in the dossier's
  `scope.md` (BCP-47: `en-GB`, `en-IN`, `en-US`) puts the target on disk
  instead of in chat. `draft-reviser` reads `scope.md` before any edit.
- **The copy-edit mode.** `draft-reviser`'s sanctioned path for a
  whole-document edit that touches no evidence.
- **The detector.** `python -m chitragupta.draft style` checks dialect
  consistency, §2's defect markers, §4's and §7's fixed phrases,
  acronyms, table, figure and equation ids and references, and what has
  to fit the page (§9 lists every rule). It exits 0 whatever it finds,
  and is a review aid, never a gate.
- **Automatic invocation.** A `PostToolUse` hook
  (`.claude/hooks/style_check_hook.py`) runs the detector on every write
  to a draft, and every drafting and revising skill runs it before
  presenting.

Every deterministic part of that loop costs zero tokens, which is why the
language half sits on the cheap rungs of
[the cost ladder](AUTO-IMPROVEMENT.md#-the-cost-ladder).

§2's list is English literals and §4's voice rules are an Anglophone
convention. A non-English draft needs them adapted, not transliterated,
so the multilingual track cannot reuse them as they are.

## ⚖ What is binary, and what only looks it

This is the inventory of everything an unattended loop might reach for,
most of which `WRITING-STANDARDS.md` never mentions. Where the two
overlap, **§9 is the one that governs**.

| Property | Binary? | Unattended? |
| --- | --- | --- |
| Dialect conformance against `scope.md`'s `language:` | yes | yes when the dialect comes from `scope.md` or `--language`; a person decides when it comes from `config.toml`, or when the word starts with a capital and may be a name |
| §2's defect markers other than "just" | yes | yes |
| "just" | no: the adjective ("a just outcome") is correct prose | no; a person decides |
| §4's fixed phrases with one rewrite that cannot change the claim: "it is worth noting that", "end result", "make a decision", "from 45–50" | yes, for a fixed list | yes |
| §4's and §7's other fixed phrases: clichés, hype, machine-prose habits, statistics reporting | yes, for a fixed list | no; a person decides |
| Acronym expanded at first use, and matching the vocabulary | yes | yes; a person decides about a second expansion, or one whose letter case differs from the vocabulary's |
| A plain term defined once and used consistently | yes, given the dossier glossary | not checked |
| Terminology and notation used consistently | yes, given a registry | no: the book-scale `registry check` reports for a person, and no agenda class carries it |
| Cross-references resolve | yes | no for a book's registries (as above); yes for table, figure and equation references inside one draft (`draft style`) |
| Duplicate or near-duplicate sentences across sections | yes, at a threshold | could be, since `chitragupta/core/overlap_index.py` indexes n-grams; only `review digest` checks it, for a sentence a digest copies twice |
| Reference-list consistency | yes | already deterministic (`chitragupta/core/draft/references.py`) |
| A section citing nothing at all | yes | surfaced; the fix is evidence, not wording |
| Sentence length, hedging density, passive-voice ratio | **no: these are scores** | surfaced only |
| Readability index | **no** | reported, never optimised |
| Whether a paragraph leads with its point | heuristic | surfaced |
| Whether a source supports a claim | no | never ([why](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTO-IMPROVEMENT-RATIONALE.md#-why-provenance-is-excluded)) |

## 🗄 What persists across drafts

A user writes many documents over years. A preference with nowhere on
disk to live is re-stated in chat every time, or silently reverts to the
model's default. Six preferences have that shape:

- **Dialect (built) and the rest of the house style (open).** The
  `language:` line is per-draft by design, because a thesis at an Indian
  university and an IEEE submission legitimately differ. `[style].language`
  in `config.toml` is a host's fallback for a draft that records none, and
  a dialect finding under it is for a person to decide. A serial comma or
  a caption form is still recorded draft by draft.
- **The glossary (acronyms built, plain terms open).** An author writing
  a thesis, a survey and a textbook chapter on one subject should not
  define "digital twin" three ways. `[style].acronyms` in `config.toml`
  gives a user's own expansions a per-host home (`content/acronyms.toml`,
  gitignored like the allowlist below), every genre skill drafts from it,
  `python -m chitragupta.draft style` reports when a draft's glossary has
  drifted from it (`chitragupta/core/draft/style_acronym_drift.py`), and
  `draft-reviser`'s acronym-realignment mode fixes what that reports. A
  plain term with no acronym still has no reconciliation.
- **The boilerplate allowlist (built).** `content/verbatim_allowlist.toml`
  is per-host, gitignored data on the same footing as `config.toml`. A
  phrase waved through once is not re-flagged in the next draft on the
  *same* host. "Auditable" means "in this host's own file," not "visible
  in the project's git history." See
  [PLAGIARISM.md](PLAGIARISM.md#-the-boilerplate-allowlist).
- **Terms no prose rule should report (built).**
  `content/style/style_exceptions.toml` holds them for every draft in the
  project
  ([WRITING-STANDARDS.md §9](WRITING-STANDARDS.md#-9-what-is-checked-mechanically-and-what-is-not)).
- **Style choices you keep making (built).** When you dismiss the same
  style finding, or apply the same fix, 5 times across 2 drafts,
  `draft preferences` proposes a preference. `content/style/preferences.json`
  holds those you accept, for every draft in the project
  ([CLI.md](CLI.md#-chitragupta-draft-preferences)).
- **Recurring refusals (open).** A user who declines the same kind of
  source in four drafts has a policy. `rejected.md` records each refusal
  with a reason, and `python -m chitragupta.draft dossier discover
  --verdict rejected` lists them across drafts; nothing turns them into a
  rule for the next one.

The loop proposes and the human accepts at this level too. A loop that
rewrote its own standards from its own accepted-edit statistics would be
a machine revising the terms of its own supervision.

So a cross-draft pass may *report* that `en-GB` was chosen four times out
of four, or that a term is defined three ways, and may offer the edit. It
may not write the preference file itself.
`python -m chitragupta.draft dossier acronyms-suggest --apply` follows
the same rule: it writes `content/acronyms.toml` only when a person types
`--apply` or confirms it in the webapp, for the draft they named, in that
one run, and never on a schedule, inside a revision loop or because a
threshold was crossed. The person's act is the acceptance.

`draft preferences` follows it too. Crossing the threshold only makes the
proposal. `accept` writes the preference file when a person types it, clicks
**Yes** in the webapp or approves the agent's request, each time. Only a
person's own dismissals and fixes are counted, so a loop cannot create a
proposal from its own edits. A silence hides only findings that wait for a
person, never one an unattended repair would have acted on, and every
report says how many it hid.

## 🗺 Relationship to the language roadmap

Three of the language roadmap's items serve this loop and are built: the
copy-edit mode, the recorded dialect, and the detector with its automatic
invocation, on which the prose class of
[the agenda](AUTO-IMPROVEMENT.md#-item-classes) rests. The
render-language items and multilingual corpus support are unrelated to
this loop.

The detector is decidable but not a gate, for a narrower reason than
"prose is soft": the gate is measured against the ledger, which is ground
truth, and a dialect check against a line someone typed, which can be
wrong or stale. See [ARCHITECTURE.md](ARCHITECTURE.md)'s "Layer 4".
