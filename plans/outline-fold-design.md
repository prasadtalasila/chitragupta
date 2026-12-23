# Folding the picks in an outline

Status: **direction, wireframes and stale-pick labels approved by the owner
2026-12-23.** One PR and one MINOR version.

**Written for** whoever builds or reviews that PR. **Assumed:** the
`outline.md` format in [docs/DOSSIER.md](../docs/DOSSIER.md). **Not covered
here:** anything under [Not in this PR](#not-in-this-pr).

## Why

A pick is a whole passage. Ten of them under one section push the next
sections off the screen, so the outline stops showing its own structure.

## What changes

| View | Folded by default | How it opens | Whole-section fold |
| --- | --- | --- | --- |
| Sections | Each section's picks | The pick count is a button | No: the heading chooses where picks land |
| Read | Each `picks:` list | The `picks: 10` button | An arrow beside the heading |
| Edit | Each `picks:` list | The gutter arrow, the count, or the keyboard | The gutter arrow |

- The count also says how many picks the ledger does not hold, folded or
  open: `10 picks · 1 not in the ledger`.
- An open pick the ledger does not hold has "Not in the ledger" beside its
  citekey, in every view. In Edit it is a decoration: never text, never saved.
- Folding changes the display only. It writes nothing.
- Folds are not remembered, and each view keeps its own.
- Going to a line inside a fold opens that fold.
- Only `outline.md` folds. Drafts and the other dossier files do not.

## Approaches

| Approach | Trade-off |
| --- | --- |
| **Fold the picks by default in all three views (chosen)** | Structure first; one click to a passage |
| Turn on CodeMirror's folding in Edit only | Smallest, but Read and Sections, where an outline is read, keep the problem |
| Hide picks from the outline and list them elsewhere | Loses which section a pick belongs to |

## How

- `frontend/src/outline/folds.ts` finds the headings and pick lists in the
  text, by the rules `core/draft/dossier/_outline.py` parses with. The page
  must do this itself, because Edit folds text that is not saved yet.
- Edit uses `@codemirror/language`'s own folding, already a dependency.
- Read folds the drawn blocks. A `picks:` label written straight under other
  text, with no blank line, is drawn as part of that text, so it stays open
  there. The pipeline always writes the blank line.
- `Ctrl+Alt+[` and `Ctrl+Alt+]`, CodeMirror's fold-all pair, are left
  unbound: on many European keyboards AltGr sends them to type a bracket.

- The initial-JS budget rises from 150,000 to 170,000 bytes gzipped, by the
  owner's decision of 2026-12-23. The folding itself loads with the outline
  and adds nothing to it.

## Not in this PR

- Folding in drafts, where the review cards are placed beside lines.
- Marking picks under a heading the draft no longer has. `dossier status`
  reports those.
