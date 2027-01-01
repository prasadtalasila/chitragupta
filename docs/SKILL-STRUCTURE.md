# 🧱 Skill structure

Status: **reference.**

This page describes the shape of the six genre skills, for anyone reading or
changing one. [GENRE.md](GENRE.md) says which skill to use; the skill files
and the references they cite are the source of truth.

Six skills write a new draft: `survey-writer`,
`thesis-chapter-writer`, `textbook-chapter-writer`, `tutorial-writer`,
`deep-research` and `review-digest`. `figure-drawer` draws the figures
they hand it, and the revisers (`draft-reviser`, `corpus-reviser`,
`agenda-reviser`) change a draft once it exists. `skeleton-writer` and
`skeleton-expander` write a survey or a chapter in two halves
([below](#-the-two-skeleton-skills)). `section-feedback`
comments on one section, or suggests new words for one passage, and never
edits the draft. `reader-card-writer` writes a reader card, and
`reader-read-through` has a separate agent read a draft as the reader on
one. A genre skill is never re-run to change its own output.

## 🗂 Four layers

A genre skill is spread across four layers, each read only when a step
points at it, so a skill's standing text is its steps and a procedure
every genre shares is written once.

| Layer | Where | What it holds |
| --- | --- | --- |
| The skill | `.claude/skills/<genre>/SKILL.md` | The numbered steps, each closing on a "Done when..." line |
| The genre reference | `.claude/skills/<genre>/references/<genre>.md` | The reasoning behind the steps, in numbered sections a step cites as "read §N" |
| The shared references | `.claude/skills-common/references/` | What every genre does the same way (listed below) |
| The writing standards | [WRITING-STANDARDS.md](WRITING-STANDARDS.md) and `docs/writing-standards/` | The prose rules: core, element and genre files |

The shared references are:

- `genre-steps.md` §1-8: the frame described below, from the read-only
  corpus to stamping and handing over, and the arc.
- `critique.md`: the repair loop against the evidence packet.
- `writing-for-a-card.md`: writing for the reader card that `scope.md` names,
  opened only when it names one.
- `render-and-references.md`: the References section, the render, and
  the evidence sidecar.
- `prose-check.md` and `verbatim-scan.md`: reading and reporting the two
  review aids.
- `mathematical-prose.md`, `collection-scoping.md`,
  `digest-copying.md`, and, for the revisers and the book track,
  `figures-tables-equations.md` and `book-steps.md`.

## 🔁 The frame every genre shares

### Before drafting

1. **The corpus is read-only.** No skill runs `corpus sync` or
   `enrich`. Each checks `python -m chitragupta.corpus ledger` first;
   the table below says what an empty ledger means per genre.
2. **Collection scoping**, except in `deep-research`, which always
   searches the whole corpus so that its perspectives can disagree.
3. **Open the dossier.** `draft dossier init <draft> --genre <genre>`
   creates `scope.md`: reader, scope, glossary and `language:`. A survey,
   a thesis chapter and a deep-research report also read the author's own
   argument fields there, and never write them. A dossier with a
   `style.md` has its learnt style checked and followed. Then `draft
   preferences list` gives the words this author prefers written or left
   out ([CLI.md](CLI.md#-chitragupta-draft-preferences)). The skill follows
   them, below the writing standards, and none supports a claim.
   `deep-research` hands them to its section writers. `review-digest` has no
   such step. `draft-reviser` and `corpus-reviser` list them before they
   edit.
4. **Retrieve and record.** A passing `outline.md` supplies declared
   queries (`--origin declared`); otherwise the skill over-fetches with
   `retrieve search ... --k 15 --log`. Every candidate lands in
   `evidence.md` (`relevance:`, `claim:`, optionally `quote:`) or in
   `rejected.md`, and `dossier check-evidence` confirms it.
5. **Write the arc** into `scope.md` (Opening, Challenge, Action,
   Resolution): the same three genres only.

### After drafting

1. **Critique against the evidence packet.** Up to five places where
   the prose outruns, omits or drifts from a kept `claim:`, then at
   most three repairs, each logged in `revisions.md`.
2. **Gate, then references.** `python -m chitragupta.draft gate` must
   report `OK` before the user sees anything.
3. **Render** tex, pdf and md, and the evidence sidecar where the genre
   wants one.
4. **Review aids, never conditions of presenting.** `draft style` is
   the prose check; `dossier sections --write` then `review verbatim
   scan` look for source wording. `steering.md` records what the user
   said in chat.
5. **Stamp and present.** `dossier stamp`, then `tokens mark`, which logs
   what the run spent, then hand over. Any later change goes through
   `draft-reviser`.

## 🎭 Where the genres differ

| Genre | Output | Citations | Empty ledger | What sets it apart |
| --- | --- | --- | --- | --- |
| `survey-writer` | `.md`, `[@key]` | Dense | Stop | A comparison table and a gap analysis are required; on a broad topic, step 2a gives each sub-theme its own subagent; sidecar in pdf and md |
| `thesis-chapter-writer` | `.tex` fragment, `\citep`/`\citet`, no preamble | Dense | Stop | Pins the research question at step 1; writes `provenance.json`; no References section; md and pdf previews only; sidecar in pdf |
| `textbook-chapter-writer` | `.md` | Optional, sparse | Ask | A "Before You Start" of a Background (at most 150 words) and 3-5 learning objectives, motivation, worked examples faded to posed ones, a boxed Check yourself question closing each section that introduces a glossary term, exercises labelled `(Objective M, easy/medium/hard)`, a closing summary tied to the objectives; sidecar in pdf |
| `tutorial-writer` | `.md` | Only in "Where to go next", no `quote:` lines | Ask | A task analysis first; imperative steps with real values; step 8 runs every command and records a `## Verified environment` in `scope.md`; no sidecar |
| `deep-research` | `.md` | Dense, whole corpus | Stop | Seven phases with quick, standard and deep presets; parallel interviewer, writer and peer-reviewer subagents; a contradiction map, a synthesis briefing and a peer-review scorecard; writes `provenance.json`; only the main run writes the dossier; sidecar in pdf and md |
| `review-digest` | `.md` | Copied runs closed by `[@key, p. N]` | Stop | Follows `survey-writer`'s steps; the drafter's own sentences close on `[see @a; @b]`; `<!-- own: why -->` declares a paragraph the drafter's; `review digest` replaces the verbatim scan; no sidecar; never a deliverable |

## 🦴 The two skeleton skills

`skeleton-writer` stops at one point per paragraph, and
`skeleton-expander` turns the points the author kept into prose
([GENRE.md](GENRE.md#-a-skeleton-first)). They serve three genres
(survey, textbook chapter, thesis chapter) and share the frame above
between them:

| | `skeleton-writer` | `skeleton-expander` |
| --- | --- | --- |
| Before drafting | all of it, with `init --skeleton` | reads the dossier; searches only for a point that lacks a source |
| Writes | points, in the skill's own format | the prose |
| After drafting | the section map, the verbatim scan, and `dossier stage <draft> skeleton`, which runs the gate | all of it, from the critique to the stamp |
| Ends on | `tokens mark`, and no stamp | `dossier stamp`, then `tokens mark` |

Neither copies a genre's rules. The writer keeps the genre differences in
one table and points at `genre-steps.md` and `collection-scoping.md`. The
expander has a table of what to read for each genre: the genre file under
`docs/writing-standards/genres/`, the genre skill's reference file, and
the drafting steps of its `SKILL.md`, **named by their bold titles** and
not by number. `tests/test_skill_skeleton.py` fails when a file or a title
in that table no longer exists, so rename a step in both places.

A skeleton skill is separate because a "stop here" step in each genre
skill would ask an agent to ignore the rest of a skill written to finish.
The genre skills change by one line each, in "When to invoke", which
sends a request for a skeleton across. This choice was argued and not
measured: neither skill has a `skill-bench` task.

## ✍ The writing standards

[WRITING-STANDARDS.md](WRITING-STANDARDS.md) is the core, from the
audience to dialect; its index names the file that holds each other
section: [figures](writing-standards/figures.md) (§10),
[mathematics](writing-standards/mathematics.md) (§12),
[tables](writing-standards/tables.md) (§13) and
[what fits the page](writing-standards/page.md) (§14). Each genre file under
[writing-standards/genres/](writing-standards/genres/README.md) says
what that genre owes its reader, how often it uses figures and
mathematics, and what its reread checks. Where two sources of guidance
disagree, the citekey invariant wins, then the venue, then the writing
standards.

§11's synthesis unit should close on two or more citekeys, or carry
`<!-- single-source: why -->` (`% single-source:` in LaTeX). The unit is
the section in a textbook chapter, the whole document in a tutorial, and
the paragraph in every other genre.

## 📐 Figures, tables and equations

A genre skill decides **whether** a figure is warranted, and absence is
the default. `figure-drawer` owns **how** it is drawn
([FIGURE-DRAWER.md](FIGURE-DRAWER.md)). A tutorial is the genre most free
to use figures; they are common in a textbook chapter, each one earned,
occasional in a thesis chapter, and rarest in a survey. A deep-research
report has none by design, and a digest shows only its sources' own.

Every genre that draws repeats the core rules in its figure step, so they
hold even when `figure-drawer` is never loaded: a figure is a
`figures/<name>.tex` and a 7-bit ASCII `figures/<name>.txt`; neither holds
a citekey, since the gate does not follow `\input`; nothing is redrawn
from a source; and the caption lives in the draft. If `kpsewhich tikz.sty`
finds nothing, the ASCII goes inline instead.

Tables (§13) and displayed equations (§12) carry id and reference
markers the same way; the thesis chapter uses real LaTeX floats and
`\label`s instead. Only a chosen few equations are numbered. The
textbook chapter carries the most mathematics, the tutorial the least,
and `deep-research` numbers equations only once the parallel writers'
sections are reconciled.

## 🧾 Reading a command's `--json` document

A skill or hook that runs a command with `--json`, or reads the `.json`
report such a command files, relies on the names of that document's
fields. Each field it names is a row in `ROWS` in
`tests/test_payload_fields_skills.py`: the file that reads it, the
verb, the field as a JSON path (`items[].unattended`,
`dossiers[0].renamed.*.same_pdf`, `*` for any key of a map), and, for
`review agenda` and `review digest`, the `view` it is read under
(`report`, or `recheck` for a `--baseline` run). The test resolves each
path through the verb's schema under `assets/schemas/`, so renaming or
removing a field a skill reads fails it.

Add the rows in the same change as the text that reads the field. The
test also scans `.claude/skills/`, `.claude/skills-common/`,
`.claude/hooks/`, `.claude/agents/`, `.agents/` and `.opencode/` for
`--json`, and fails on a file that has no row, or that runs a verb with
`--json` it has no row for. Each harness's copy of a skill is listed in
its own right. A file that mentions `--json` and names no field
(`figure-drawer`'s `check.md`) goes in `NAMES_NO_FIELD`, and a hook
that runs a script of this repository rather than a command goes in
`RUNS_A_SCRIPT_NOT_A_DOCUMENT`.
