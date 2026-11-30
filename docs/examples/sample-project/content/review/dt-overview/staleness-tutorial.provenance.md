# Citation provenance: content/drafts/dt-overview/staleness-tutorial.md

> **Review aid, not a gate.** This report is evidence for a human judgement, never a verdict. A driver may read it back; no draft is blocked by what it says. See SOUL.md, and docs/ARCHITECTURE.md's "Layer 4: the review layer".

- Draft: `content/drafts/dt-overview/staleness-tutorial.md`
- Command: `python -m chitragupta.review provenance content/drafts/dt-overview/staleness-tutorial.md`
- chitragupta 7.3.40

## How to read this

Each entry pairs a citing sentence from the draft with the passage of
the cited paper that best matches it, scored by how many of the
sentence's distinctive words appear there. Entries are ordered
**worst match first**, so the ones worth checking come first.

This is a **review aid, not a gate**. A low score means *go look* --
it does not mean the citation is wrong. A claim correctly paraphrased
into different vocabulary scores low, and a claim that happens to
share wording with its source scores high while misrepresenting it.
The report tells you where to spend attention; it does not adjudicate.

Bands: **no support found** below 20%, **weak** below 50%, **supported** at or above 50%.

**Scores are comparable within a source kind, not across them.** A
quoted paragraph is a much smaller haystack than a whole page, so
the same quality of support scores lower against a paragraph than
against a page. On one real draft the identical citations banded as
8 weak / 5 supported page-level and 12 weak / 1 supported once
paragraphs were available -- the matches did not get worse, the
denominator got smaller. Compare entries with each other, and treat
the band as a rough reading order rather than a measurement.

## Summary

- 1 no support found
- 2 weak

## Findings

### No support found

#### Line 109 -- `[@sample_dt_factory_2022]` (19% match)

> Explicit staleness marking roughly halved operator mistrust incidents in a comparative study of synchronisation strategies, and the factory case study shows what silent staleness costs when it is not marked: both of its recorded failures were divergences nobody was told about.

Best match is on **page 2** of the source. The text for this citekey has no reading order (see chitragupta/core/draft/passages.py), so the page is reported without quoting from it.

### Weak

#### Line 107 -- `[@sample_dt_sync_2023]` (37% match)

> Explicit staleness marking roughly halved operator mistrust incidents in a comparative study of synchronisation strategies, and the factory case study shows what silent staleness costs when it is not marked: both of its recorded failures were divergences nobody was told about.

Best match is on **page 1** of the source. The text for this citekey has no reading order (see chitragupta/core/draft/passages.py), so the page is reported without quoting from it.

#### Line 111 -- `[@sample_dt_overview_2024]` (40% match)

> For the vocabulary of what you just built -- and why it is a shadow, not yet a twin -- see.

Best match is on **page 1** of the source. The text for this citekey has no reading order (see chitragupta/core/draft/passages.py), so the page is reported without quoting from it.
