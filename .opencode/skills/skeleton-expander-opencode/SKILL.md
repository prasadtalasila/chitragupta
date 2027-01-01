---
name: skeleton-expander-opencode
description: Expands a skeleton the author has edited in content/drafts/ into the full survey, textbook chapter or thesis chapter -- keeps the author's order, never brings back a point they cut, writes the prose by the genre's own rules, then gates, renders and stamps it. Triggers when the user asks to expand the skeleton, or to write the full draft from the skeleton or its points ("expand the skeleton", "turn the points into prose", "expand content/drafts/x.md to a full draft" while its dossier is at stage skeleton or expanding). To lengthen or change a draft that is already prose use draft-reviser-opencode instead; to write a skeleton use skeleton-writer-opencode. Must pass `python -m chitragupta.draft gate` before presenting, and never invents a citekey or fills in the author's own results.
tags: [skeleton, points, drafting, citation]
---

# skeleton-expander-opencode

Writes the full draft from a skeleton that the author has cut and
reordered. The author's points and their order are the plan: this skill
adds the prose, not a plan of its own. Paths in this skill are from the
project root, not from this skill's own folder.

## When to invoke

| Situation | Action |
| --- | --- |
| A skeleton the author has edited, or an expansion that was interrupted | This skill |
| The draft is already prose, or has no `- stage:` line | `draft-reviser-opencode` |
| No skeleton yet (`- stage: skeleton-planned`, or no draft) | `skeleton-writer-opencode` |

If you cannot tell which draft is meant, ask. Do not open drafts to find
out: step 1 comes first.

## What the author's edits mean

- **A cut point is never written again**, in any words, even if an outline
  claim or the genre asks for it. Name what that leaves missing.
- **The order is the author's**, within a section and between sections,
  and it wins over `outline.md`. If a moved point now comes before one it
  depends on, repair the wording, not the order, and report the repair.
- **Every remaining point is in the prose, or named in your report** with
  the reason. Never merge one away.
- **`**Your result:**` stays exactly as it is.** It is a thesis author's
  own result: never fill it in, reword it or delete it.
- `**Not grounded:**` and `**Unused pick:**` lines are not written up.
  Delete them, and report each.
- `**Serves:**` lines say which objective a section is for. Delete them
  once the section does that.

## Process

1. **Save the author's skeleton, before you read or write anything else.**
   The expansion overwrites the file, and this command keeps the author's
   version:

   ```bash
   python -m chitragupta.draft dossier stage content/drafts/<path> expanding
   ```

   - **It says the draft is at `expanding`**: go on. If it says `already`,
     an earlier session began this: keep the sections already in prose,
     and carry on with those that still hold markers.
   - **It exits 1 and says the author's version is saved**: nothing else
     changed, and it lists what only the author can settle. Ask **once**,
     about the whole list: for each pair
     under "Reworded, or cut?", whether it is the same point or the old
     one was cut; for each paragraph under "Neither a point nor a one-line
     entry", whether it is a point or goes; and for each outline heading
     the draft lacks, whether to rename it there too. Never answer for
     them. If their answer is general and a pair plainly makes two
     different claims, ask about that pair. Make
     those paragraphs what the author said, changing nothing else, record
     each pair, and run the first command again:

     ```bash
     python -m chitragupta.draft dossier points content/drafts/<path> --settle <id> same --settle <id> cut
     ```

     If it then lists something new, ask about that alone.
   - **It refuses**: say why, change nothing, and hand over as "When to
     invoke" says.

   Done when the command says the draft is at `expanding`. Until then,
   write no prose.
2. **Read the dossier and the skeleton**: `scope.md` (genre, reader,
   scope, glossary, `collection:`), `steering.md`, which now lists the
   cuts, `evidence.md`, `rejected.md` and the draft. If there is an
   `outline.md`, read `.claude/skills-common/references/genre-steps.md` §4,
   then the outline for its `brief:` lines and its `picks:`. Do not run
   its queries again. If `scope.md` has a `- card:` line, follow
   `.claude/skills-common/references/writing-for-a-card.md`.
   If there is a `style.md`, follow
   `docs/writing-standards/styles/learnt-style.md`. Then run
   `python -m chitragupta.draft preferences list` and follow each "Write"
   and "Leave out" line it prints under `Preferences`. The writing standards
   win over them, and none of them supports a claim. Its other lines ask
   nothing of you: a finding not reported is still a fault, and a proposal
   is the user's to answer. Done when all are read and the preferences are
   listed.
3. **Settle a renamed heading.** If step 1 named an `outline.md` heading
   that the draft has under a new name, ask the author unless they have
   already said, and once they agree, run:

   ```bash
   python -m chitragupta.draft dossier rename-heading content/drafts/<path> --from "<old>" --to "<new>" --apply
   ```

   An approval prompt may ask them again; not every harness shows one, so
   it does not replace your question. If they decline, report
   the outline's section as unmatched. Never write `outline.md` yourself.
   Done when each is renamed or declined, or there was none.
4. **Read the genre's drafting rules.** Read
   `docs/WRITING-STANDARDS.md`, then open every file in the genre's row
   below. In the genre's skill, read only the steps named, by their bold
   titles, and do not run that skill or its other steps:

   | Genre | Read before writing |
   | --- | --- |
   | Survey | `docs/writing-standards/genres/survey.md`; `.claude/skills/survey-writer/references/survey.md` §2; in `.opencode/skills/survey-writer-opencode/SKILL.md`: **Draft**, **Add a figure only for what the table can't express**, **Read it once as the reader, and record any steering.** |
   | Textbook chapter | `docs/writing-standards/genres/textbook-chapter.md`; `.claude/skills-common/references/mathematical-prose.md`; `.claude/skills/textbook-chapter-writer/references/textbook.md` §1, §2, §3; `.claude/skills/textbook-chapter-writer/references/check-yourself.md`; in `.opencode/skills/textbook-chapter-writer-opencode/SKILL.md`: **Write the Background**, **Motivation: establish the need before the mechanism.**, **Diversify sources within a section -- the unit here is the section, not the paragraph.**, **Worked example(s), then faded ones.**, **Exercises.**, **Add a figure, if a worked example or concept earns one.**, **Check yourself blocks.**, **Close the loop.**, **Read it once as the student.** |
   | Thesis chapter | `docs/writing-standards/genres/thesis-chapter.md`; `.claude/skills-common/references/mathematical-prose.md`; `.claude/skills/thesis-chapter-writer/references/thesis.md` §1, §2; in `.opencode/skills/thesis-chapter-writer-opencode/SKILL.md`: **Write the arc, then draft.**, **Log provenance.**, **Add a figure only if the argument needs one**, **Read it once as the examiner, and record any steering.** |

   Done when every file in the row has been opened.
5. **Find a source for each point that needs one**: a new point that cites
   nothing, and each line step 1 put under "Without support". Look in
   `evidence.md` first. Never re-judge a paper listed in `rejected.md`.
   Then:

   ```bash
   python -m chitragupta.draft retrieve search "<the point's words>" --k 15 --collection "<from scope.md>" --origin extended --section "<its heading>" --log content/drafts/<path>
   ```

   Leave `--collection` out when `scope.md` says `(whole corpus)`.
   Before recording a source or a rejection, read
   `.claude/skills-common/references/genre-steps.md` §5; if the search is
   thin, §6. If a source supports only a
   weaker version, write that version and report it. If nothing supports
   the point, leave it out and report it. A
   textbook point, or a thesis author's own argument, may instead stay
   uncited; a claim about the literature may not. After any change to
   `evidence.md`:

   ```bash
   python -m chitragupta.draft dossier check-evidence content/drafts/<path>
   ```

   Done when each such point has a source, stays uncited by that rule, or
   is on your list to report.
6. **Write the prose, section by section, in the author's order.** Replace
   a whole section at a time, headings kept, so that the citation check
   runs on each. Obey the section's `brief:`; quote a pick only inside
   quotation marks, with its citation. A `**Table idea:**`,
   `**Worked example:**`, `**Exercise:**`, `**Figure idea:**` or
   `**Gap:**` becomes the thing itself, by the genre's rules, or is
   reported as left out. Cite only keys that have an `evidence.md` block:
   **never invent a citekey**.
   The genre's opening paragraph may be added, and makes no new point.
   The author's `**Table idea:**` decides the table's columns.
   Done when `**Your result:**` is the only skeleton marker left and
   every point is in the prose or on your list.
7. **Read it once as its reader**, by the genre's reread step from step 4.
   If the draft no longer fits the `## Arc` in `scope.md`, because the
   author cut or moved points, correct the arc and not the draft. Then
   rebuild the section map:

   ```bash
   python -m chitragupta.draft dossier sections content/drafts/<path> --citekeys --write
   ```

   A thesis chapter's `provenance.json` is written here too, because the
   author may have moved citations between sections. Done when each problem
   is fixed, the map is written and no citekey sits above the first
   heading.
8. **Critique against the evidence packet, before gating.** Skip this only
   if the draft cites nothing. Read the dossier's `evidence.md`, its
   `claim:`/`quote:` blocks, against the prose, section by section, and
   list in priority order up to five places where the prose claims more
   than its `claim:` supports, omits a kept `claim:` that a remaining
   point uses, or drifts from its wording. A claim whose point the author
   cut is not an omission.

   Read `.claude/skills-common/references/critique.md` now, before listing
   anything, and follow it with `content/drafts/<path>` as `<draft>`; make
   each edit with `edit`.
   **This step is not done until the loop the reference describes has
   run**: the baseline, then at most three repairs, each checked and
   logged in the dossier's `revisions.md`. It is never a condition of
   presenting. Done when the loop has returned and every attempt is
   logged, or you have said that nothing cleared the bar.
9. **Gate it:**

   ```bash
   python -m chitragupta.draft gate content/drafts/<path>
   ```

   On `FAIL`, correct the citekey or remove the claim, and run it again.
   Never show the user a draft that has not passed. Done when it reports
   `OK`.
10. **Build the references and render.** Follow
    `.claude/skills-common/references/render-and-references.md` for
    `content/drafts/<path>`:

    - survey: §1, §2 in tex, pdf and md, §3 in pdf and md;
    - textbook chapter: §1 if it cites anything, §2 in tex, pdf and md,
      §3 in pdf;
    - thesis chapter: no §1, §2 in md and pdf, §3 in pdf.

    Done when each command has run or its warning is on your list.
11. **Run the prose check:**

    ```bash
    python -m chitragupta.draft style content/drafts/<path>
    ```

    Read `.claude/skills-common/references/prose-check.md` now and follow
    it. Acting on a finding is `draft-reviser-opencode`'s job, if the user asks.
    Done when every finding is on your list.
12. **Run the verbatim scan**, rebuilding the section map first:

    ```bash
    python -m chitragupta.draft dossier sections content/drafts/<path> --citekeys --write
    python -m chitragupta.review verbatim scan content/drafts/<path>
    ```

    Read `.claude/skills-common/references/verbatim-scan.md` now and follow
    it. It is never a condition of presenting. Done when the findings are
    on your list.
13. **Log the pass, then stamp and present.** Append one entry to
    `revisions.md`: the date, that the skeleton was expanded, each point
    left out and why, each wording repaired after a move, each source
    added, and a closing `Sections:` line naming every section. Read
    `.claude/skills-common/references/genre-steps.md` §7, then:

    ```bash
    python -m chitragupta.draft dossier stamp content/drafts/<path>
    python -m chitragupta.draft tokens mark content/drafts/<path> --skill skeleton-expander
    ```

    Run each line as its own command. If the stamp names marker lines
    still in the draft, write each as prose or delete it, run the gate
    again, then stamp. The second records what this session spent.

    Present the draft as §7 says, with a short form of the `revisions.md`
    entry, every `**Your result:**` still to fill in, each objective that
    nothing serves any more, and the papers step 1 listed as no longer
    cited, which the user may prune. Name each pick in
    `outline.md` that no remaining point uses. Add nothing to fill a gap. Later
    changes go through `draft-reviser-opencode`. Done when the stage is `draft`,
    the mark has run and the user has the draft.

## Guardrails

- **Never run `python -m chitragupta.corpus sync` or
  `python -m chitragupta.enrich`**: they are the user's to run.
- **Never undo the author's cuts by rolling back**, or by reading the first
  skeleton: `skeleton-edited` is the author's version.
