---
name: skeleton-writer-opencode
description: Writes the skeleton of a new survey, textbook chapter or thesis chapter in content/drafts/ and stops there -- one short point per paragraph with a supporting sentence and its citekeys, for the author to cut and reorder before any prose exists. Triggers when the user asks for a skeleton of a draft, or for its points first ("write a survey skeleton", "give me a skeleton of a thesis chapter on X", "only the points, no prose yet"), or names a draft whose dossier is at stage skeleton-planned. Use it, not a genre skill, whenever a new draft is asked for as a skeleton. For a full draft in one go use survey-writer-opencode, textbook-chapter-writer-opencode or thesis-chapter-writer-opencode; to turn an edited skeleton into prose use skeleton-expander-opencode. Every citekey comes from content/ledger.sqlite via `python -m chitragupta.draft retrieve search`, never invented.
tags: [skeleton, outline, points, citation]
---

# skeleton-writer-opencode

Writes the points a draft will make, each with what supports it, for the
author to cut and reorder. **The run ends at the skeleton**:
`skeleton-expander-opencode` writes the prose, when the author asks for it.
Paths in this skill are from the project root, not from this skill's own
folder.

## Before you start

**The corpus is read-only: never run `python -m chitragupta.corpus sync`
or `python -m chitragupta.enrich`.** Before the first retrieval, read
`.claude/skills-common/references/genre-steps.md` §1. Then check:

```bash
python -m chitragupta.corpus ledger
```

If it reports nothing `parsed`, say so. For a survey or a thesis chapter,
stop, and tell the user to run
`.venv-full/bin/python -m chitragupta.corpus sync`. For a textbook
chapter, ask whether to go on uncited or to sync first, and wait.

## When to invoke

For anything but a skeleton of the three genres below, name the skill
that writes it, and stop:

| Asked for | Skill |
| --- | --- |
| A tutorial | `tutorial-writer-opencode` |
| A deep-research report | `deep-research-opencode` |
| A digest in the papers' own words | `review-digest-opencode` |
| A survey or chapter as finished prose | `survey-writer-opencode`, `textbook-chapter-writer-opencode` or `thesis-chapter-writer-opencode` |
| Prose from a skeleton that exists | `skeleton-expander-opencode` |

## The five words

| | What it is | Written by | In the draft |
| --- | --- | --- | --- |
| Brief | An instruction about a section: what to cover, stress or leave out | The author | Never. Obey it, do not quote it |
| Claim | Something the author wants the section to say. It is not evidence | The author | Reworded, and only with a source found for it |
| Query | Words to search the corpus with | The author | Never. Only what it finds can be used |
| Pick | A passage the author chose as evidence | The author | Through a point that cites its paper |
| Point | One thing the draft will say, with what supports it | You, then the author | It becomes the prose |

**A point stands on its sources alone.** It is valid when it cites a paper
and every key it cites has an `evidence.md` block. No link
from a point to a claim is recorded, and claims have no ids: add neither.

## The format

```markdown
## Why Twins Need Standards

**Point:** Interoperability has levels, and each level fails in its own way.
A construction study takes its levels from a cloud standard [@key].

**Figure idea:** The levels as a ladder, with one failure beside each.
```

- A **point** is a paragraph that opens with `**Point:**`: at most 20
  words, then one supporting sentence on the next line, with its keys.
- **One-line entries**: `**Figure idea:**`, `**Table idea:**`,
  `**Worked example:**`, `**Exercise:**`, `**Gap:**`.
- `**Your result:**` marks where a thesis author's own result belongs.
  Say what is needed there ("the measured drift"), never a result.
- `**Serves:** Objective 1` opens each teaching section of a textbook
  chapter. Each `**Exercise:**` names its objective too.
- `**Not grounded:**` is an outline claim with no source, in the author's
  words. `**Unused pick:**` is a pick that supports no point: its citekey,
  without `[@...]`, its page and a few of its words.
- A blank line separates entries, and text follows every marker. **Apart
  from headings and a textbook chapter's Before You Start, nothing else
  goes in the file**: the check in step 9 refuses any other paragraph.
- `(uncited)` ends a supporting sentence that has no source. Never in a
  survey. In a thesis chapter, never for a claim about the literature.
- In a thesis chapter's `.tex` the marker is `\textbf{Point:}`, headings
  are `\section{...}`, and citations are `\citep{key}` or `\citet{key}`.

| | Survey | Textbook chapter | Thesis chapter |
| --- | --- | --- | --- |
| Opening step | Group the kept sources into themes | Write 3 to 5 learning objectives | State the research question |
| Section order | Framing, a section a theme, gaps | Before You Start, teaching sections, exercises, summary | The order that answers the question |
| Citations | Every point | Only where a source helps | Every point about the literature |
| Entries | A table idea, gaps | Worked examples, exercises, figure ideas | Your results, figure ideas |
| File, `--genre` | `.md`, `survey` | `.md`, `textbook-chapter` | `.tex`, `thesis-chapter` |

## Process

1. **Settle the genre and the draft.** If the user names a draft that has
   a dossier, take the genre, and every field already filled, from its
   `scope.md`, and ask about none of them again. Otherwise take the genre
   from the request, or ask. Done when the genre is one of the three and
   the draft's path is settled with the user.
2. **Open the dossier.** Before running it, read
   `.claude/skills-common/references/genre-steps.md` §2 and §3. This
   command writes the dossier's files, so do not write them by hand. Run
   it also for a draft that is `skeleton-planned` or holds only headings:

   ```bash
   python -m chitragupta.draft dossier init content/drafts/<path> --genre <genre> --skeleton
   ```

   If it refuses, say why and stop: `skeleton-expander-opencode` takes a draft at
   `skeleton` or `expanding`, and `draft-reviser-opencode` one that holds prose.
   Then fill what `scope.md` lacks: the reader, the scope, the glossary
   and `language:`. For a survey or a thesis chapter, read the
   author's argument fields there and never write one. Done when `scope.md`
   says `- stage: skeleton-planned` and no needed field is empty.
3. **Settle the collection**, unless `scope.md` has a `collection:` line:

   ```bash
   python -m chitragupta.corpus ledger --collections
   ```

   If it reports none, ask nothing and record
   `- collection: (whole corpus)`. Otherwise read
   `.claude/skills-common/references/collection-scoping.md` now and follow
   it. Only `corpus-reviser-opencode` may widen a shelf later. Done when `scope.md`
   has the line.
4. **Look for an outline.**

   ```bash
   python -m chitragupta.draft dossier outline content/drafts/<path> --check
   ```

   If it passes, read `.claude/skills-common/references/genre-steps.md` §4
   and then `outline.md` itself. Its title, and its sections in its order
   and with their headings word for word, become the skeleton's; the
   genre's own sections go around them. Never write `outline.md`.
   Done when you have read the outline, or know that there is none to
   follow.
5. **Retrieve, score and record.** With an outline, run each declared
   query word for word before any other search:

   ```bash
   python -m chitragupta.draft retrieve search "<declared query>" --k 15 --collection "<from scope.md>" --origin declared --log content/drafts/<path>
   ```

   Leave `--collection` out when `scope.md` says `(whole corpus)`.
   Search for each `claim:` they leave without a source, and for a thin
   section, with `--origin extended --section "<its heading>"` instead;
   for a section the outline lacks, with `--origin extended` alone.
   With no outline, break the topic into 2 to 4 sub-themes and search
   for each with neither option. If a result is thin, or two sources
   disagree, read
   `.claude/skills-common/references/genre-steps.md` §6.

   Before the first `evidence.md` block, read
   `.claude/skills-common/references/genre-steps.md` §5 and, for a
   textbook chapter,
   `.claude/skills/textbook-chapter-writer/references/textbook.md` §4.
   Every candidate goes into `evidence.md` or `rejected.md`. **Each pick's
   span is copied, unchanged, into its paper's block as a `quote:`.**
   Where a pick supports no point, its `relevance:` says so. Then:

   ```bash
   python -m chitragupta.draft dossier check-evidence content/drafts/<path>
   ```

   Done when every query ran with `--log`, every candidate and pick is
   recorded, and `check-evidence` has run.
6. **Take the genre's opening step** from the table above, after reading
   `docs/writing-standards/genres/<genre>.md`. Before writing objectives,
   read `.claude/skills/textbook-chapter-writer/references/textbook.md`
   §1. For a survey or a thesis chapter, also read
   `.claude/skills-common/references/genre-steps.md` §8 and write `## Arc`
   into `scope.md`, before `## Glossary`. Done when the themes, the
   objectives or the question are settled, and the arc is written where
   the genre has one.
7. **Write the points**, in the genre's section order. Take each
   supporting sentence from a `claim:` in `evidence.md`, in your own
   words, and cite only keys that have a block there. One point may
   answer several claims, and one claim may need several points; merge
   claims only when one sentence states them together. Never write a
   citekey you did not get from a retrieval result or a pick. A textbook
   chapter's Before You Start is ordinary text: a Background of at most
   150 words, then the objectives as a numbered list. What the genre rules
   put in a draft's opening (scope, exclusions, thin areas) goes in
   `scope.md`, `**Gap:**` lines and step 10's message instead. Done when
   every section has its points.
8. **Check the points against the outline.** With one, go through
   `outline.md` line by line:

   - each `claim:` is said by a point that cites a source for it, or is a
     `**Not grounded:**` line in that section. Never drop one in silence;
   - each pick's paper is cited by a point in that section, or the pick is
     an `**Unused pick:**` line there;
   - each `brief:` is obeyed, and printed nowhere.

   Done when every claim, pick and brief is checked, or there is none.
9. **Map, scan, and mark the skeleton ready.** Append what the user asked
   for in chat to `steering.md`, dated. Then rebuild the section map and
   scan:

   ```bash
   python -m chitragupta.draft dossier sections content/drafts/<path> --citekeys --write
   python -m chitragupta.review verbatim scan content/drafts/<path>
   ```

   Read `.claude/skills-common/references/verbatim-scan.md` now and follow
   it: the scan is never a condition of presenting. Then:

   ```bash
   python -m chitragupta.draft dossier stage content/drafts/<path> skeleton
   python -m chitragupta.draft tokens mark content/drafts/<path> --skill skeleton-writer
   ```

   Run each line as its own command. The first runs the citation gate and
   checks every point: if it refuses, fix the lines it names and run it
   again. Never write an `evidence.md` block for a paper you did not judge.
   The second records what this session spent. Done when the draft is at
   `skeleton` and the mark has run.
10. **Present the skeleton, and stop: the run is finished.** Do not go on
    to prose, a critique, a References section, a render, a prose check or
    a stamp, and do not offer to. Tell the author:

    - where the file is, how many points it has, and the scan's findings;
    - every `**Not grounded:**` and `**Unused pick:**` line, each
      sub-theme that stayed thin, and where sources disagree;
    - how to edit it: delete an entry's paragraph to cut it, move the
      paragraph to reorder it, and add a `**Point:**` with or without a
      source. Delete a `**Not grounded:**` or `**Unused pick:**` line, or
      turn it into a point; one left in stays out of the draft;
    - that "expand the skeleton" then writes the full draft.

    Done when the author has all four. Write nothing more.
