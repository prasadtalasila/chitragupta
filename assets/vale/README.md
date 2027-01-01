# The vendored prose style

What `python -m chitragupta.draft style` checks a draft against. Read
by `chitragupta/core/draft/style/check.py`; not meant to be run with a
bare `vale`, which would enable all three dialect rules at once and
report every draft as wrong in two directions.

## Provenance

- **Vale**, <https://vale.sh>,
  [vale-cli/vale](https://github.com/vale-cli/vale) (formerly
  errata-ai/vale), MIT. Pinned to **v3.26.0**;
  `scripts/install_full_pipeline.sh` fetches that exact release and
  verifies it against a recorded sha256.
- **The rules in `styles/chitragupta/` are original to this repository.**
  Each one implements a numbered section of
  [docs/WRITING-STANDARDS.md](../../docs/WRITING-STANDARDS.md) and names
  it in the finding's message, so a reader can always get from a finding
  back to the rule it came from. The phrase lists of the seven
  machine-prose rules (`BorrowedAuthority` to `Strawman` below) are
  drawn from [humanizer](https://github.com/blader/humanizer) v4.0.0,
  MIT, Copyright (c) 2025 Siqi Chen, whose licence is
  `styles/chitragupta/LICENSE-humanizer`; humanizer's patterns come from
  Wikipedia's "Signs of AI writing".
- **The rules in the other five directories are third-party**, copied
  byte-identical from pinned releases of four packages: see
  [Third-party rules](#third-party-rules) below.

Vendored rather than fetched with `vale sync`, for the reason
[assets/csl/README.md](../csl/README.md) gives about `ieee.csl`: a style
downloaded at run time is not the style that was reviewed, and a check
whose rules differ between two clones is not a check.

## The rules

| File | Implements | Level |
| --- | --- | --- |
| `DefectMarkers.yml` | §2 -- obviously, simply, of course, clearly, easy, undoubtedly (lower case; "Undoubtedly," is `EvaluativeOpener`), there is no question that | warning |
| `Just.yml` | §2 -- "just", separately | suggestion |
| `DialectGB.yml` | §8 -- en-US spellings in an en-GB draft | warning |
| `DialectUS.yml` | §8 -- en-GB spellings in an en-US draft | warning |
| `DialectIN.yml` | §8 -- Oxford `-ize` in an en-IN draft | warning |
| `Acronyms.yml` | §2 -- expansion at first use (see the exceptions note below) | suggestion |
| `BorrowedAuthority.yml` | §4 -- an unnamed authority ("experts argue") | suggestion |
| `DeepSaying.yml` | §4 -- a saying that only sounds deep ("at its core") | suggestion |
| `Inflated.yml` | §4 -- importance claimed, not shown ("plays a pivotal role") | suggestion |
| `KnowledgeLimit.yml` | §7 -- a knowledge limit, then a guess ("based on available information") | suggestion |
| `PlainVerbs.yml` | §4 -- "serves as" or "stands as" where "is" will do | suggestion |
| `RunUp.yml` | §4 -- a run-up before the point ("here's the thing") | suggestion |
| `Strawman.yml` | §4 -- an answer to an objection nobody raised ("this is not to say") | suggestion |
| `Metadiscourse.yml` | §4 -- "it is worth noting that" and four more forms ending in "that", ", I might add,"; deleted | warning |
| `EvaluativeOpener.yml` | §4 -- "Interestingly,", "Importantly,", "Notably,", "Undoubtedly," opening a sentence; deleted | warning |
| `Redundancy.yml` | §4 -- "each and every", "end result", "revert back" and four more; the one word kept | warning |
| `WordyPhrases.yml` | §4 -- "in the event that", "with the exception of" and two more; the short form ("prior to" is left to `Microsoft.Wordiness`) | warning |
| `LightVerbs.yml` | §4 -- "make a decision", "has an effect on" and three more, each tense listed; the verb | warning |
| `RangeWords.yml` | §4 -- "from 45–50", "between 45–50"; "to", "and" | warning |
| `EtcAfterExample.yml` | §4 -- "etc." after "such as", "including", "e.g."; deleted | warning |
| `AdverbHyphen.yml` | §4 -- "highly-cited"; the hyphen becomes a space | warning |
| `DecadeApostrophe.yml` | §4 -- "the 1990's"; the apostrophe dropped | warning |
| `ComprisedOf.yml` | §4 -- "is comprised of"; "comprises" | warning |
| `Amplifiers.yml` | §4 -- "substantially", "dramatically", "highly" and two more, where the number belongs | suggestion |
| `Qualifiers.yml` | §4 -- "somewhat", "kind of" as a hedge, "arguably", "surprisingly" and four more | suggestion |
| `AttributedMetadiscourse.yml` | §4 -- "It has been shown that" opening a sentence, "there is evidence that", with no citation in the sentence | suggestion |
| `GenericOpening.yml` | §4 -- "in recent years", "has received considerable attention", "this chapter discusses" and more | suggestion |
| `OpinionMarkers.yml` | §4 -- "In my opinion", "I think that" opening a sentence | suggestion |
| `EffectSize.yml` | §7 -- "significant" with a p-value but no other number; "no significant difference" | suggestion |
| `DashOveruse.yml` | §4 -- three or more em dashes in one sentence | suggestion |
| `BlockListColon.yml` | §4 -- "are:" before a displayed list | suggestion |
| `VagueGap.yml` | §7 -- "little is known", "remains poorly understood" and two more | suggestion |
| `LightVerbsGeneric.yml` | §4 -- "conducted an analysis of" and its kin, "is capable of" | suggestion |
| `LongWord.yml` | §4 -- assistance, remainder, utilization, numerous, facilitate | suggestion |
| `Agentless.yml` | §4 -- "a decision was made", "mistakes were made", "it was decided" | suggestion |
| `TrailingHedge.yml` | §4 -- ", however." and two more ending a sentence | suggestion |
| `DoubleNegative.yml` | §4 -- "not unlike", "not insignificant", "not without", "not fail to" | suggestion |
| `ObservedAtEnd.yml` | §4 -- "was observed." ending a sentence | suggestion |
| `ChainedWhich.yml` | §4 -- ", which ..., which" in one sentence | suggestion |
| `SentenceNumeral.yml` | §4 -- a sentence opening with a numeral | suggestion |
| `PositionalRef.yml` | §4 -- "the table below", "shown above", "see above" | suggestion |
| `Exclamation.yml` | §4 -- "!" in prose | suggestion |
| `EmptyAmplifiers.yml` | §4 -- "really", "certainly", unless it means "in fact" | suggestion |
| `InlineListColon.yml` | §4 -- "are: a, b" on one line, unless the colon opens a clause | suggestion |

`Just.yml` is separate from the other markers because
[§9](../../docs/WRITING-STANDARDS.md) says it is: the adverb ("just add
the flag") is a defect marker and the adjective ("a just outcome") is not,
and no string match separates them. It is reported for a human eye and
never auto-fixed, which is what the lower level encodes.

The seven machine-prose rules are never auto-fixed either
(`chitragupta/core/draft/style/_rules.py`'s `_ALWAYS_REVIEW`): each repair is a
rewrite of the sentence around its claim. Their lists keep only phrases
with no ordinary use in a draft. humanizer's §14 ("associated with"),
§25 ("the table below compares") and most of §18 ("features",
"represents") are left out, because a survey or a textbook uses them
correctly all the time, and §13 has to give the table its reference
sentence. Phrases that `ai-tells.PromotionalPuffery` or
`Microsoft.Wordiness` already lists were removed from `Inflated.yml`,
so no two files carry the same phrase.

The ten rules from `Metadiscourse` to `ComprisedOf` are the
opposite case: each has one fixed rewrite that cannot change what the
sentence claims, so each is `edit` and declares it as a Vale `action`
(`remove`, or `replace` with the one suggestion). Their patterns are
narrower than the phrase alone, and each exclusion is commented in its
file: "the event that triggered it" is a relative clause, "make a
decision tree" and "period of time series" are compounds, "an effect on
the order of 5%" is a size, and "from 2011-19" is a year range written
short. "prior to" is not in `WordyPhrases` at all: "prior" is also a
noun ("a horseshoe prior to the weights"), and distribution names are
an open class. Where a vendored rule reports the same words, `chitragupta/core/draft/style/_vendored.py`
records which finding is kept: `WordyPhrases` over `Microsoft.Wordiness`,
and every existing rule over `EmptyAmplifiers`.

The twenty-one rules from `Amplifiers` to `InlineListColon` report a
phrase the four references condemn whose repair needs a person: a number from
the evidence, a citation, a reordered sentence, or a judgement that the
phrase is a term here ("highly conserved", "the remainder" in division,
"not independent" as a statistical claim). `EmptyAmplifiers` and
`InlineListColon` are here for a different reason: their fix is a
deletion, but "really" can mean "in fact" and a colon after "is" can
open a clause, and no pattern tells the senses apart, so calibration
moved them from `edit`. Each is in `_ALWAYS_REVIEW` and has no
`action`. Three more need more than a line pattern and live in
`chitragupta/core/draft/style/_rules.py`'s Python checks
(`style/_argument.py`): `ResearchNarrative` ("First, we searched ...
Then we ...", silent in a tutorial), `CitationAsSubject` (two or more
sentences in one paragraph opening with a citation) and `WeakEnding`
("more research is needed" in the last section only). Where they meet
an existing rule on the same words, the existing rule's finding is
kept: `Journals.Significant` over `EffectSize`, `Microsoft.Wordiness`
over `LightVerbsGeneric`, `AdverbHyphen` over `Amplifiers` ("highly-cited"),
`proselint.Hyperbole` over `Exclamation` ("!!"), and `LightVerbs` and
`proselint.Cliches` over `LongWord`. `EffectSize` is not a duplicate of
`Journals.Significant`, so it is kept: that rule asks for the test where
the sentence has none, and this one fires only where a p-value is the
sentence's sole number ("significant (p < 0.01)"), which the vendored
rule passes.

**The four `profile` rules** (`styles/profile/`: `We`, `Passive`,
`SentenceCase`, `TitleCase`) are first-party and are not in
`VENDORED.sha256`. They only measure: they count first-person plural,
passive voice and heading case so a writing style learnt from example
papers can be compared with a draft. `draft style` never runs them,
because `style_language.rule_filter` excludes every `profile.` rule;
a separate Vale call selects them with `PROFILE_FILTER`.

**The dialect rules are mutually exclusive.**
`chitragupta/core/draft/style/check.py` enables exactly one set per
draft, chosen from the `language:` line in the draft's dossier
`scope.md`, using Vale's `--filter`. A draft with no recorded
dialect gets none of them and is told so.

`en-IN` is not an alias for `en-GB`. British English accepts both `-ise`
and Oxford `-ize`, so `DialectGB` cannot flag `-ize` without reporting
correct prose; Indian English prefers `-ise`, and `DialectIN` is that one
extra check layered on `DialectGB`.

### Calibration (2026-12)

Each rule added that month was run over parsed corpus text, where
the patterns occur, and over the owner's drafts: 638 parsed papers
(about 9.18 million words) and 28 drafts (about 297,000 words). The
script read private paths and is not committed, and no text from
either is quoted here. It ran Vale on the raw files, without
`draft style`'s quotation exemption or LaTeX blanking, so a draft hit
inside a quotation is counted although `draft style` drops it. About 30
hits per rule were read (all of them where there were fewer) and their
false positives sorted into classes. A class that an exclusion removes
was excluded, with a leave case in the rule's test. An `edit` rule left
with a class no exclusion removes moved to `review`, as
[§9](../../docs/WRITING-STANDARDS.md) requires. Rates are hits per
100,000 words after the change, with the rate before it in brackets
where it moved. "Corpus only" marks a class from PDF parsing that a
draft written by this pipeline cannot contain.

| Rule | Tier | Corpus | Drafts | False-positive classes | Action |
| --- | --- | --- | --- | --- | --- |
| `DefectMarkers` (the two new phrases) | edit | 0.5 | 0.0 | none found | kept |
| `Metadiscourse` | edit | 3.3 | 0.0 | none found | kept |
| `EvaluativeOpener` | edit | 3.0 | 0.7 | none found | kept |
| `Redundancy` | edit | 1.8 | 0.7 | none found; "period" alone read as the duration in every hit read | kept |
| `WordyPhrases` | edit | 1.9 | 0.3 | none found | kept |
| `LightVerbs` | edit | 0.2 | 0.0 | none found | kept |
| `RangeWords` | edit | 0.3 (0.4) | 0.0 | a year range written short; the first of a series of ranges; corpus only: an exponent lost in parsing | the first two excluded |
| `EtcAfterExample` | edit | 8.8 | 0.3 | none found | kept |
| `AdverbHyphen` | edit | 3.0 (3.2) | 2.0 | a hyphen standing for a lost dash before a function word; a run-together "-friendly" name; corpus only: a lost dash before a content word | the first two excluded |
| `DecadeApostrophe` | edit | 0.3 | 0.0 | none found | kept |
| `ComprisedOf` | edit | 0.5 | 0.3 | none found (the draft hit is a quotation) | kept |
| `EmptyAmplifiers` | review (was edit) | 2.6 | 5.7 | "really" meaning "in fact", set against an estimate or a belief, in 5 of the 13 draft hits; "certainly" as a graded answer beside "probably" | moved to `review`: no pattern separates the senses |
| `InlineListColon` | review (was edit) | 2.0 | 0.3 | after "is" or "are", an article opening a clause rather than a list; the same after a reference marker comment | moved to `review`: no pattern separates a clause from a list |
| `Amplifiers` | review | 18.7 | 6.4 | none: "highly likely" is a hedge the rule rightly asks about | none |
| `Qualifiers` | review | 2.9 | 1.3 | a survey's scale labels; "kind of" after an adjective naming a category | none |
| `AttributedMetadiscourse` | review | 0.1 | 0.0 | corpus only: a numbered citation | none |
| `GenericOpening` | review | 7.8 | 4.4 | none found | none |
| `OpinionMarkers` | review | 0.1 | 0.0 | interview transcripts, which a draft quotes | none |
| `EffectSize` | review | 0.1 (30.2) | 0.0 (2.7) | "significant" in a sentence with no p-value, which `Journals.Significant` already reports | a p-value in the sentence required |
| `DashOveruse` | review | 0.0 | 0.3 | none found (the draft hit is a quotation) | none |
| `BlockListColon` | review | 5.3 | 1.0 | none found | none |
| `VagueGap` | review | 0.1 | 0.0 | none found | none |
| `LightVerbsGeneric` | review | 1.8 | 0.0 | none found | none |
| `LongWord` | review | 41.1 (43.7) | 3.4 | the second half of a compound; "utilization" as a measured quantity; a life-cycle stage's name | the first two excluded |
| `Agentless` | review | 0.1 | 0.0 | none found | none |
| `TrailingHedge` | review | 0.0 | 0.7 | none found | none |
| `DoubleNegative` | review | 0.6 (0.8) | 1.0 | an "un" or "in" that is not a negating prefix ("under", "individual", "invertible") | excluded for the words found |
| `ObservedAtEnd` | review | 0.1 (0.2) | 0.0 | the verb ending a subordinate clause, not the sentence's news | excluded after "when", "where" and similar |
| `ChainedWhich` | review | 1.1 (1.7) | 2.7 (3.4) | two parallel clauses on nouns joined by "and" or "or"; an interrogative "which" before a noun; a parallel pair joined by "with" | the first excluded |
| `SentenceNumeral` | review | 121.7 (455.2) | 0.7 (26.9) | list items; lines wrapped before a numeral; an abbreviation's full stop ("Fig. 4"); a bold enumerated label; a line after a leading marker comment, which CommonMark starts as a new block; corpus only: page numbers, footnote and affiliation markers, section numbers | paragraph scope; abbreviations and enumerators excluded |
| `PositionalRef` | review | 1.2 | 0.7 | none found | none |
| `Exclamation` | review | 2.1 | 0.0 | corpus only: chat transcripts, a product name, an arrow lost in parsing | none |
| `ResearchNarrative` | review | 0.0 | 0.0 | no hits | none |
| `CitationAsSubject` | review | 0.7 | 1.0 | none found | none |
| `WeakEnding` | review | 0.0 | 0.0 | no hits; a paper whose last `##` section is an appendix or acknowledgements hides its conclusion (a missed finding, not a false one) | none |

### The `Acronyms` exceptions, and why they are grouped

This rule was written against *drafts*, where the reader is an outsider
to the field and an unexpanded acronym is a real defect. Run over this
repository's own `docs/` it reported **536 findings across 96 tokens** --
which is why `.github/workflows/ci.yml` says a prose lint of this
repository "would fail today" and does not run one.

Almost none of them were the defect the rule is for. Two changes took it
to **91 findings across 23 tokens** without weakening it:

- **`vale.ini` ignores Markdown document names as tokens.** `AGENTS.md`,
  `CODE-STANDARDS.md` and `SOUL.md` are filenames, not prose, and were
  119 findings on their own. Ignored there rather than in this rule's
  exceptions, so a genuine `CODE` or `DESIGN` elsewhere still reports.
- **The exceptions list gained three labelled groups**: literal config
  and status values (`INFO`, `NEVER`, `FAILED`), bare document-name stems
  (`README`, `SKILL`), and the general computing vocabulary this
  document set's reader already knows (`CI`, `CLI`, `LLM`, `POSIX`).
  That last group is the same judgement `CPU`, `JSON` and `URL` were
  already exempt on.

What still reports is what the rule is for: domain jargon a reader would
plausibly look up -- `GROBID`, `TEI`, `CJK`, `UMAP`, `ONNX`, `SBERT`,
`IDF`, `TATR`, `CSL`, `BCP`, `CPS`, `DF`, `VLM` -- and the venue and
project names (`PAN`, `NAACL`, `OVAL`, `STORM`, `MOSS`, `BAAI`). Those 91
are a backlog to work through, not noise to suppress.

## Third-party rules

**32 rules from four packages**, each file copied byte-identical from the
release below and switched on by its own line in `vale.ini`, at
`suggestion` whatever level the package ships. A package is never named
in `BasedOnStyles`, so a file added beside these runs nowhere until it
gets a line. `VENDORED.sha256` records every file's hash, and
`tests/core/draft/style/test_style_vendored.py` fails when a file, its `vale.ini` line,
its hash or its row in `chitragupta/core/draft/style/_vendored.py` disagree.

| Package | Release | Licence | Directory |
| --- | --- | --- | --- |
| [vale-cli/proselint](https://github.com/vale-cli/proselint) | v0.3.4 | BSD-3-Clause | `styles/proselint/` |
| [tbhb/vale-ai-tells](https://github.com/tbhb/vale-ai-tells) | v1.37.0 | MIT | `styles/ai-tells/` |
| [jdkato/journals](https://github.com/jdkato/journals) | v0.1.0 | MIT | `styles/Journals/`, and `styles/PLOS/` for one rule |
| [errata-ai/Microsoft](https://github.com/errata-ai/Microsoft) | v0.15.2 | MIT | `styles/Microsoft/` |

Each directory carries its package's `LICENSE` (and Journals' `NOTICE`).
proselint is pinned to v0.3.4, the release that was measured; v0.4.0
(2026-11-19) regenerates the rules from native proselint 0.16.0, whose
false positives were recorded too, and is a pin bump to measure first.

**Every finding is `review`**, so the review agenda never repairs one
unattended. Three rules were once meant to be the exception, and each
matches prose that is right as written: `ai-tells.SycophancyMarkers`
lists "absolutely" and "certainly" ("absolutely continuous", "almost
certainly holds"), `ai-tells.ClosingPleasantries` lists "If anything is
unclear", which a tutorial uses to point at a step, and
`proselint.Nonwords` swaps the noun "pettifogger" for a verb and offers
two meanings for some words.

**The section each rule implements is added to its message** by
`chitragupta/core/draft/style/_vendored.py` ("... (WRITING-STANDARDS.md §4)"), since
the packages' messages name none and the files are not edited.

| Rule | Catches | Section |
| --- | --- | --- |
| `proselint.Cliches` | stock phrases ("a far cry") | §4 |
| `proselint.Hedging` | three fixed hedges ("so to speak"); a modal is never flagged | §4 |
| `proselint.Hyperbole` | repeated `!` or `?` | §4 |
| `proselint.Malapropisms` | a wrong word for the right one | §4 |
| `proselint.Needless` | a needless variant ("abolishment" for "abolition") | §4 |
| `proselint.Nonwords` | a non-word ("analyzation") | §4 |
| `proselint.Oxymorons` | "increasingly less" | §4 |
| `proselint.RASSyndrome` | a redundant acronym ("ATM machine") | §4 |
| `proselint.Skunked` | a disputed word ("decimate", "hopefully") | §4 |
| `proselint.Uncomparables` | a degree on an absolute ("very unique") | §4 |
| `proselint.Very` | "very" | §4 |
| `ai-tells.ClosingPleasantries` | a chatbot sign-off ("I hope this helps") | §4 |
| `ai-tells.ConclusionMarkers` | "In conclusion", "To sum up" | §4 |
| `ai-tells.ContrastiveFormulas` | "it's not just X; it's Y" | §4 |
| `ai-tells.NegatedPair` | "with no setup and no config" | §4 |
| `ai-tells.PromotionalPuffery` | sales language ("nestled in", "a testament to") | §4 |
| `ai-tells.PseudoCleft` | "What we found is that ..." | §4 |
| `ai-tells.StackedHedges` | "could potentially" | §4 |
| `ai-tells.SycophancyMarkers` | "Great question" | §4 |
| `Journals.EtAl` | "et. al" for "et al." | §4 |
| `Journals.Hype` | "novel", "groundbreaking" | §4 |
| `Journals.PValueCase` | `p` and `P` in one draft | §4 |
| `Journals.PValueZero` | "p = 0.000" for "p < 0.001" | §4 |
| `Journals.Placeholder` | `TODO`, `FIXME`, `[cite]`, `??` left in | §7 |
| `Journals.Prove` | "proves" of a result | §7 |
| `Journals.Significant` | "significant" with no statistic in the sentence | §7 |
| `Journals.UnitSpacing` | "5ms" for "5 ms" | §4 |
| `Journals.UnitSymbols` | "secs" for "s", "ml" for "mL" | §4 |
| `PLOS.PValues` | "p < 0.05" where the exact value belongs | §4 |
| `Microsoft.Plurals` | "file(s)" | §4 |
| `Microsoft.Uppercase` | several words in capitals; also fires on two acronyms side by side ("OPC UA"), which a person dismisses | §4 |
| `Microsoft.Wordiness` | "in order to" for "to" | §4 |

### Two rules, one phrase

The packages were written independently, and some phrases sit in two of
them: "at the end of the day" is both a cliché and a conclusion marker.
The files cannot be edited, so `chitragupta/core/draft/style/_vendored.py`'s
`SHADOWED_BY` drops the second finding when two rules report overlapping
words on one line. The winner is the more specific check, or the one
that says what to write instead.

| Dropped | When it overlaps | Example |
| --- | --- | --- |
| `proselint.Cliches` | `ai-tells.ConclusionMarkers`, `Microsoft.Wordiness` | "at the end of the day", "this day and age" |
| `proselint.Needless` | `proselint.Nonwords` | "minimalize" |
| `proselint.Skunked` | `ai-tells.ClosingPleasantries` | "Hopefully this helps" |
| `proselint.Very` | `proselint.Uncomparables` | "very unique" |
| `Microsoft.Wordiness` | `ai-tells.ClosingPleasantries`, `ai-tells.ConclusionMarkers` | "let me know", "taking all of this into account" |
| `Journals.Prove` | `ai-tells.ClosingPleasantries` | "I hope this proves helpful" |
| `ai-tells.SycophancyMarkers` | `chitragupta.DefectMarkers`, `ai-tells.ClosingPleasantries` | "Of course", "happy to help" |
| `chitragupta.Strawman` | `ai-tells.ContrastiveFormulas` | "This isn't about speed; it's about trust" |

Overlaps that are two different checks keep both findings: an
unexpanded acronym inside a redundant one ("ATM machine"), a defect
marker inside a cliché ("easy as pie"), the case of a p-value and its
precision. `tests/core/draft/style/test_style_vendored.py` feeds every phrase of every
rule file to Vale and fails on an overlap that is in neither list, so a
pin bump that adds one has to be decided before it merges.

### Left out, and why

Each package was measured over two real drafts and the
choice recorded here; `bench/RESULTS.md` (2026-11-20) has this run.

| Left out | Why |
| --- | --- |
| `ai-tells.VerbTricolon` | 70 findings over the two drafts and the sample project, nearly all real three-item lists; §4 covers the forced triad in the drafting rules instead |
| `Microsoft.Adverbs` | 57 findings ("roughly", "deliberately", "separately"), field-blind, and it repeats `proselint.Very`, `ai-tells.StackedHedges` and `proselint.Skunked` |
| `proselint.Annotations` | `Journals.Placeholder` reports the same markers and more (`[cite]`, `??`) |
| `proselint.P-Value` | `Journals.PValueZero` reports the same "p = 0.000" with the correct repair |
| `proselint.Typography`, `Diacritical` | quotes and dashes are the typesetter's |
| `proselint.Archaisms` | reads the acronym "WoT" as an archaism |
| ai-tells' word lists, figurative verbs, `ColonUsage`, `DoubleHyphen`, `EmDashUsage` | field-blind ("granularity" as AI vocabulary), or fire on LaTeX's `--` and on proper nouns; they wait for calibration against example papers |
| Journals' citation rules and its Nature, CONSORT, PRISMA and other layers | misfire on `\cite` and `[@key]`, or are biomedical |
| `Microsoft.Contractions`, `We`, `FirstPerson`, `SentenceLength`, `Passive`, `Headings` | a software-documentation house style; "we" and the passive are a field's choice |
| Readability | an index is a trap ([HOUSE-STYLE.md](../../docs/HOUSE-STYLE.md)) |

**No heading rule is enabled.** Under `tex = md`, `\section{...}` is
not a Markdown heading, so a rule scoped to headings never sees a `.tex`
unit; none of the 32 is heading-scoped, and heading checks stay with
`chitragupta/core/draft/style/_headings.py`.

### Moving a pin

1. Copy the listed files from the new release over the old ones, and
   its `LICENSE`.
2. Regenerate `VENDORED.sha256` with the command in its header, and
   update the release and commit there, in the table above and in
   `THIRD-PARTY-NOTICES.md`.
3. Run `tests/core/draft/style/test_style_vendored.py`. A renamed or removed rule fails
   the tables; a new overlap fails the probe until it is added to
   `SHADOWED_BY` or recorded as two different checks.
4. Re-run the drafts in `bench/RESULTS.md`'s 2026-11-20 entry and
   compare.

## Word pairs deliberately left out

The dialect lists are tuned for precision, not coverage. A prose check
with false positives is one people learn to ignore, and this one cannot
compel anything -- it is advisory by design
([docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md), "Layer 4"), so its
only asset is being believed.

Omitted because **no string match can decide them**:

| Pair | Why |
| --- | --- |
| `licence` / `license` | part of speech: en-GB uses `licence` for the noun and `license` for the verb |
| `practice` / `practise` | same, in the same direction |
| `program` / `programme` | domain: en-GB uses `program` for software and `programme` for a broadcast or a plan |
| `meter` / `metre` | meaning: in en-GB a `meter` measures and a `metre` is a unit |
| `disc` / `disk` | domain, and inconsistent even within en-GB |

Omitted because they are **not instances of the suffix at all**, and a
naive `-ise`/`-ize` rule gets every one of them wrong:

- Always `-ise`, in every dialect: *advertise, advise, arise, chastise,
  comprise, compromise, despise, devise, disguise, enterprise, excise,
  exercise, franchise, improvise, incise, merchandise, revise, supervise,
  surmise, surprise, televise*.
- Always `-ize`: *capsize, prize, size*.
- `-yse` in en-GB even under Oxford spelling: *analyse, catalyse,
  paralyse* -- so they are listed explicitly rather than left to a suffix.
- The doubled `l` runs **both** ways: en-GB *travelled* but *fulfil*;
  en-US *traveled* but *fulfill*.

## What is not obvious about the config

**A quotation inside a sentence is exempted after Vale runs**, by
`chitragupta/core/draft/style/quotes.py`, not here, and so is a LaTeX `quote`,
`quotation` or `displayquote` environment. A Markdown block quotation is exempted
by `BlockIgnores` below, but a `TokenIgnores` pattern for `"..."`,
curly quotes or LaTeX's ``` ``...'' ``` has to span lines, and measured
on the bench drafts it lost three real findings outside any quote; it
also hid every expansion written inside a quotation from `Acronyms`,
which `style/quotes.py` leaves alone.

**A `.tex` draft reaches Vale with its LaTeX markup already blanked**, by
`chitragupta/core/draft/style/latex.py`, and on stdin rather than as a file.
`TokenIgnores` below still lists citation commands, `$...$` and command
names, but on a real 8.7k-word thesis chapter those entries lost
findings in long paragraphs: with a defect marker planted on every prose
line, Vale reported 636 of 839, and with the same spans blanked to
spaces of equal width first, all 839. Two ``` ``...'' ``` in one paragraph
also read as a Markdown code span, hiding the words between them; each
``` `` ``` is handed over as `""`. A `.md` draft still goes to Vale as a
file: the same probe on three Markdown drafts lost nothing outside the
References section, which `BlockIgnores` skips on purpose.

**`TokenIgnores` also skips LaTeX command names and the exercise
label**. `\centering` and `\begin{center}` were read as prose, and
`center` as an en-US spelling. One alternation covers both forms and must
stay one entry: split in two, it hid every finding beside a `\begin`
line. The label `**Exercise N (Objective M, easy|medium|hard).**` is
ignored whole, so its grade is not read as the marker "easy"; "easy" in
running prose is still reported.

**`[formats] tex = md` is load-bearing.** LaTeX is not one of Vale's
native markup formats. Without that mapping a `.tex` fragment is scanned
as plain text, `BlockIgnores` is silently not applied, and every word
inside a `verbatim` block is reported. `thesis-chapter-writer` emits
`.tex`, so this line is what makes one of the eight drafting skills
checkable at all.

**`BlockIgnores` is split on commas**, so no regex in it may contain one.
`\n{2,}` has to be written `\n\n+`; the first form fails to parse and
Vale refuses to run.

## Spelling has its own config

`spelling.ini` runs `Vale.Spelling` alone, for `draft style` and the
webapp's typing checks. It is apart from `vale.ini` so that a project's
`vale_config` cannot make a saved run and a typing run disagree. Its
`TokenIgnores` and `BlockIgnores` are `vale.ini`'s, plus a bare
`@citekey`. Accepted words are filtered out afterwards, by
`chitragupta/core/draft/style/spelling/`, so no vocabulary file is
vendored.

## Re-fetching or upgrading Vale

```bash
VALE_VERSION=3.26.0
curl -sLo vale.tar.gz \
  "https://github.com/vale-cli/vale/releases/download/v${VALE_VERSION}/vale_${VALE_VERSION}_Linux_64-bit.tar.gz"
sha256sum vale.tar.gz   # must match the pin in scripts/install_full_pipeline.sh
```

On an upgrade, re-run the checks over the shipped drafts and compare
against `bench/results/` before moving the pin: a Vale release can change
how a format is scoped, and the exemptions above are the part most likely
to move under you.
The last move, 3.9.1 to 3.26.0, is recorded in
`bench/RESULTS.md` (2026-11-10): no finding gained
or lost, seven more occurrences of existing ones, three placed better.
