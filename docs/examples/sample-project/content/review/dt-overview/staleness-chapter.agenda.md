# Agenda: content/drafts/dt-overview/staleness-chapter.md

> **Review aid, not a gate.** This report is evidence for a human judgement, never a verdict. A driver may read it back; no draft is blocked by what it says. See SOUL.md, and docs/ARCHITECTURE.md's "Layer 4: the review layer".

- Draft: `content/drafts/dt-overview/staleness-chapter.md`
- Command: `python -m chitragupta.review agenda content/drafts/dt-overview/staleness-chapter.md --json`
- chitragupta 9.60.0

## How to read this

This is a **review aid, not a gate**: every item below is evidence
for a human judgement, ranked by class and then severity, never a
verdict. `unattended` items are ones the `agenda-reviser` skill may
act on without asking first; every other item is surfaced for a
person to decide.

## Sources

- Citation provenance: read
- Verbatim scan: read
- Citation coverage: read
- Multi-source synthesis: read, no item class defined
- TikZ layout check: not run
- Uncited prose: read
- Quotation integrity: read
- Claim support: read
- Reader read-through: read
- Prose (style_check): read
- Dossier drift: read
- Recorded-but-uncited citekeys: read
- Accepted items: none recorded for this draft

## Summary

- 2 prose
- 1 reader-correction
- 4 unsupported-claim
- 7 reader-wording

## Findings

### prose

- `57bf7d57903b` [surfaced] (3.2 Definitions): chitragupta.SectionNoCheck: `3.2 Definitions` (1x)
- `44be99531d05` [surfaced] (Exercises): chitragupta.Just: `just` (1x)

### reader-correction

- `feff4b4a2711` [surfaced] (3.3 Worked example: one sensor, two decisions): `(The first is fresh by one second; th...: Read at 09:00:02 after a write at 09:0`

    *read as my-engineers*


### unsupported-claim

- `6e8823894243` [surfaced] (3.1 Motivation): `[@sample_dt_factory_2022]` scores weak: `Field studies report that the costly failures are precisely the quiet ones, wher`
- `05fea357e710` [surfaced] (3.1 Motivation): `[@sample_dt_sync_2023]` scores weak: `Field studies report that the costly failures are precisely the quiet ones, wher`
- `50c3bfa4ad00` [surfaced] (Summary): `[@sample_dt_factory_2022]` scores weak: `Staleness is the age of a value at the moment it is used; a budget turns a decis`
- `f180a83fa221` [surfaced] (Summary): `[@sample_dt_sync_2023]` scores weak: `Staleness is the age of a value at the moment it is used; a budget turns a decis`

### reader-wording

- `fb4c753565f5` [surfaced] (Learning objectives): `timestamped reading: 'Timestamp' is software vocabulary used in the objectives b`

    *read as my-engineers*

- `c3035cf3ebad` [surfaced] (3.1 Motivation): `digital twin: New to this reader, and the chapter's first sentence uses it witho`

    *read as my-engineers*

- `cbe12050d374` [surfaced] (3.1 Motivation): `dashboards: 'Dashboard' is not on the card and is assumed known.`

    *read as my-engineers*

- `2638c2122512` [surfaced] (3.1 Motivation): `publishers: 'Publisher' is software vocabulary from publish/subscribe and is nev`

    *read as my-engineers*

- `7182ff4506c6` [surfaced] (3.1 Motivation): `drift: The card lists drift as of a sensor, of a machine, or a mean wear rate; h`

    *read as my-engineers*

- `55214f533bc2` [surfaced] (3.2 Definitions): `reading: 'Written' and 'reader' mean a program putting a value into a store and `

    *read as my-engineers*

- `ea2a457b8424` [surfaced] (3.5 What a stale read must do): `Serve silently: 'Serve' is used in the software sense (a program handing a store`

    *read as my-engineers*

