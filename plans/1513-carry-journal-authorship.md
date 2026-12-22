# Carry journal reporting and carried authorship (#1513, #1545)

One PR, built on #1543. `docs/AUTHORSHIP.md` owns the formats and
`docs/CARRY-TEXT.md` what a person sees; this page keeps the choices.

## Recovery reporting (#1513)

| Choice | Why |
| --- | --- |
| Findings leave as notes on success and inside the refusal's message otherwise | A carry is often refused because recovery just changed a file its plan had read. The Undo route's refusals carry no notes |
| Only what recovery is about to forget is told | A file still unplaced keeps its journal, and the refusal already says what to do about it |
| Placement of a write is checked against the new bytes alone | The old bytes mean someone put the file back |

## Carried authorship (#1545)

| Choice | Why |
| --- | --- |
| `apply_carry` recovers before it plans the authorship files | An older carry's files placed later would replace this one's |
| The authorship lock is held from reading the record to placing it | The journal file is replaced whole, so an entry appended meanwhile would be lost |
| Nothing is recorded while an unfinished journal names the record | Same reason, after a crash |
| The place of insertion is known, never diffed | A diff would swap the authors of words repeated beside the carried text |
| Renamed equations and figures are matched without their names | The carry renames them to keep them unique |
| `inferred` is kept for each run of words, not each entry | One passage can mix observed and worked-out authors, and #1541 must reach only the second |

Left out: a carry recorded before this change keeps the person as its
author. #1541 has to reach carried runs marked worked out as well.
