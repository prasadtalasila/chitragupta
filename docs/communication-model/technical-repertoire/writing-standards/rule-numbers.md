# The project's writing rules, numbered

Status: **reference.**

This page gives every writing rule of the project a number and one line, so that
a table can point to it. It is a guide to the rules and not a second copy: the
text that binds is in the files named below. It is part of the [repertoire of
writing techniques](../README.md).

## Where the numbers come from

- **§1 to §16** are the numbers of
  [WRITING-STANDARDS.md](../../../WRITING-STANDARDS.md). §10, §12, §13 and §14 are
  in its files on [figures](../../../writing-standards/figures.md),
  [mathematics](../../../writing-standards/mathematics.md),
  [tables](../../../writing-standards/tables.md) and [the
  page](../../../writing-standards/page.md).
- **Every number with a point, such as §4.8, is ours.** It follows the order of
  the file. §3, §5 and §15 hold one rule each and need none.
- **T1 to T20 are ours.** They come from the [textbook genre
  file](../../../writing-standards/genres/textbook-chapter.md) (T1 to T11) and from
  the textbook skill's own reference,
  `.claude/skills/textbook-chapter-writer/references/textbook.md` (T12 to T20).
  Neither numbers its rules.
- **C1 and C2 are ours.** They split the one rule that binds every task, on
  citekeys.
- The other genre files, such as
  [survey](../../../writing-standards/genres/survey.md) and [thesis
  chapter](../../../writing-standards/genres/thesis-chapter.md), are not numbered
  here. The catalogue names them in words.

There are 115 numbered rules. If the standards change, this list has to follow.

## What the checks do

- **Only the citation gate, `draft gate`, blocks a draft.** It fails on a
  citekey that the ledger does not hold as a parsed source.
- **`draft style` only reports.** (E) marks a finding that a tool may repair
  unattended, and (R) one that a person must decide. A named rule often covers
  only part of the idea.
- **`draft render` stops on three faults in a marked equation**: no row for it,
  no mapping file, or no block after the marker. It also stops where a figure
  needs a program that is missing. For other faults in the mathematics it warns.
- `figure check` and the `review` commands report. A dash means that no tool
  checks the rule.

## The rules

### Audience, scope and finish

| No. | Rule | Check |
| --- | --- | --- |
| §1.1 | Write down who the reader is and what they know, before drafting | – |
| §1.2 | Name one real kind of reader, not a category | – |
| §2.1 | Do not leave out the step that feels too obvious to state | – |
| §2.2 | Define each term once, at first use; one name per thing | – |
| §2.3 | Expand an acronym at first use, then use only the acronym | `Acronyms`, `AcronymDrift` (E); `AcronymRepeat`, `AcronymCase` (R) |
| §2.4 | Do not write "obviously", "simply", "just", "of course", "clearly", "easy", "undoubtedly" or "there is no question that" | `DefectMarkers` (E); `Just` (R) |
| §2.5 | Label a textbook exercise with its number, objective and grade | – |
| §3 | Say what is covered, what is not, and what the reader must know | `KeyTermsAbsent` (R), in part |

### Sentences and paragraphs

| No. | Rule | Check |
| --- | --- | --- |
| §4.1 | Put old information before new | `ObservedAtEnd` (R), in part |
| §4.2 | Put the main clause early; length is not the fault | `ChainedWhich` (R), in part |
| §4.3 | Prefer the active voice, with a named actor | `Agentless` (R), in part |
| §4.4 | Put a paragraph's point first or last | – |
| §4.5 | Use "however" or "therefore" only where the relation holds | – |
| §4.6 | State a claim affirmatively | `DoubleNegative` (R) |
| §4.7 | Keep one tense frame | – |
| §4.8 | Give a concrete case first, then generalise | – |
| §4.9 | Cut empty hedging; state real doubt once, precisely | `Hedging`, `StackedHedges`, `Qualifiers`, `TrailingHedge` (R) |
| §4.10 | Cut words that add only emphasis or length | `Redundancy`, `WordyPhrases` (E); `EmptyAmplifiers`, `PlainVerbs` and vendored rules (R) |
| §4.11 | Report a number as it was measured: exact p-values, spaced units, "et al." in its right form | `Journals.PValueZero`, `PValueCase`, `UnitSpacing`, `UnitSymbols`, `EtAl`, `PLOS.PValues` (R) |

### Habits of machine-written prose

| No. | Rule | Check |
| --- | --- | --- |
| §4.12 | No contrast that denies what nobody believed | ai-tells rules (R), fixed phrases only |
| §4.13 | No closing line that only repeats its paragraph; a section or document may end by restating | – |
| §4.14 | No run-up before the point, and no saying that only sounds deep | `RunUp`, `DeepSaying` (R) |
| §4.15 | Give no reply to an objection nobody raised. Answer one a reader holds, and the strongest above all | `Strawman` (R) |
| §4.16 | No three items for effect, and no run of sentences that open alike | ai-tells rules (R), in part |
| §4.17 | Show importance instead of claiming it; name the source behind an authority | `Inflated`, `BorrowedAuthority`, `AttributedMetadiscourse` (R) |
| §4.18 | Do not follow "not known" with a guess (written in §4; its check is filed under §7) | `KnowledgeLimit` (R) |
| §4.19 | Do not repeat a heading as the first sentence under it | – |

### Sentence rules that only the table in §9 states, filed there under §4

| No. | Rule | Check |
| --- | --- | --- |
| §4.20 | Do not announce the point ("it is worth noting that") | `Metadiscourse` (E) |
| §4.21 | Do not open with "Interestingly," or its kin | `EvaluativeOpener` (E) |
| §4.22 | Do not hide a verb in a noun ("make a decision") | `LightVerbs` (E); `LightVerbsGeneric` (R) |
| §4.23 | Keep small forms right: ranges in words, no "etc." after "such as", no hyphen after an -ly adverb, decades without an apostrophe, "comprises", colons before lists | `RangeWords`, `EtcAfterExample`, `AdverbHyphen`, `DecadeApostrophe`, `ComprisedOf` (E); `InlineListColon`, `BlockListColon` (R) |
| §4.24 | Give the number, not a size word ("substantially") | `Amplifiers` (R) |
| §4.25 | Do not open on a generality ("in recent years", "this chapter discusses") | `GenericOpening` (R) |
| §4.26 | Do not open a sentence with "I think that" | `OpinionMarkers` (R) |
| §4.27 | Order by the reader's logic, not by the order of the work | `ResearchNarrative` (R) |
| §4.28 | At most one pair of dashes in a sentence | `DashOveruse` (R) |
| §4.29 | Prefer the short word where it means the same | `LongWord` (R) |
| §4.30 | Do not open a sentence with a numeral | `SentenceNumeral` (R) |
| §4.31 | Refer to a table or figure by its id, not its position | `PositionalRef` (R) |
| §4.32 | No exclamation mark in prose | `Exclamation` (R) |

### Genre, reread, doubt and dialect

| No. | Rule | Check |
| --- | --- | --- |
| §5 | One document does one job; stop and say so when the material belongs to another genre | – |
| §6.1 | Reread the draft as the reader, before showing it | – |
| §6.2 | The opening words of a paragraph's sentences name what it is about | – |
| §6.3 | Each sentence links to the one before it | – |
| §6.4 | Show which words give the data and which give your inference | – |
| §7.1 | State a gap plainly; do not smooth it over | `VagueGap` (R) |
| §7.2 | Claim no more than the evidence shows; give a significant result its effect size, and a null result its power | `Prove`, `Significant`, `EffectSize` (R) |
| §7.3 | Leave no placeholder for a gap | `Placeholder` (R) |
| §7.4 | End on a concrete next question (stated in §9's table only) | `WeakEnding` (R) |
| §8.1 | Choose one dialect with the reader, record it, and keep to it | `DialectGB`, `DialectUS`, `DialectIN` (E, or R when in doubt) |
| §8.2 | Leave the spelling of quotations, titles and names alone | – |
| §8.3 | Record the venue's house style beside the dialect | – |
| §9.1 | Never write towards a score, such as a readability index | – |
| §9.2 | Checks skip quoted text (apart from acronyms, raw citekeys and maths delimiters) | – |
| §9.3 | Dismiss a wrong finding in its own sentence, and declare a term that is never a defect. A learnt preference stops a report and does not change the standard | `draft style dismiss`, `content/style/style_exceptions.toml` and `draft preferences` hold these choices |

### Figures, sources, mathematics, tables and page

| No. | Rule | Check |
| --- | --- | --- |
| §10.1 | Every figure is wholly original | – |
| §10.2 | The ASCII form uses plain 7-bit characters, about 70 columns wide | – |
| §10.3 | Every figure has two forms, as sibling files named by a marker (in a thesis chapter the TikZ stays inline) | `figure check`, in part |
| §10.4 | The figure can be read without its colours | – |
| §10.5 | No figure number and no citekey inside a figure file | `draft render` warns of a citekey |
| §10.6 | The drawing compiles before it is kept | `figure check` |
| §10.7 | Panels carry letters in both forms | `figure check` |
| §10.8 | The caption is in the draft; the renderer writes the number | `FigureNoCaption`, `FigureMalformedId`, `FigureDuplicateId` (E) |
| §10.9 | A caption describes and does not interpret; the scale does not mislead | `CaptionInterprets` (R), in part |
| §10.10 | A sentence refers to every captioned figure | `FigureUnreferenced`, `FigureUnknownRef`, `FigureRefOutsideSection` (E) |
| §11.1 | A unit draws on two or more sources where the evidence allows (a paragraph, a section or the whole document, by genre) | `review synthesis` counts |
| §11.2 | Do not run out one source before starting the next | – |
| §11.3 | Declare a unit that rests on one source | `review synthesis` lists |
| §11.4 | Do not make sources the subjects of a paragraph's sentences (stated in §9's table only) | `CitationAsSubject` (R) |
| §11.5 | Look at each sentence with no citation and ask whether it needs one (stated in §9's table only) | `review uncited` lists |
| §12.1 | Write a quantity as mathematics, never as code | `draft render` warns |
| §12.2 | Use one form of mathematics in a draft; the mapped form is preferred | – |
| §12.3 | Write `$…$` in Markdown, never `\(…\)` | `TexMathDelimiter` (E) |
| §12.4 | Mark a displayed equation; do not leave it in a code block | `draft render` **stops** on a marker with no row, no mapping file or no block after it, and otherwise warns |
| §12.5 | Display a matrix of two or more columns | – |
| §12.6 | Set a word in a subscript upright | – |
| §12.7 | Leave dates and versions out of maths, and escape a literal dollar sign | – |
| §12.8 | Give every symbol one recorded meaning | `draft render` warns, in part |
| §12.9 | Number an equation only if it stands alone, ends a derivation or is used again; never type the number | `EquationMalformedId`, `EquationDuplicateId`, `EquationOrphanMarker` (E) on the marker only |
| §12.10 | Refer to every numbered equation, and explain it | `EquationUnreferenced`, `EquationUnknownRef`, `EquationRefOutsideSection` (E), for the reference only |
| §12.11 | Define each symbol in its own sentence with its unit; name the condition checked before a result is applied; say what a derivation showed | – |
| §13.1 | Give a table a caption and an id | `TableNoCaption`, `TableNoId`, `TableMalformedId`, `TableDuplicateId` (E) |
| §13.2 | Never type a table's number | – |
| §13.3 | Introduce a table, then read a pattern off it | `TableUnreferenced`, `TableUnknownRef` (E); `TableNumberAbsent` (R) |
| §13.4 | Keep the reference beside the table | `TableRefOutsideSection` (E) |
| §13.5 | Do not repeat every row in prose | – |
| §13.6 | A table's caption describes and does not interpret | `CaptionInterprets` (R), in part |
| §14.1 | Link the text; do not print the URL | `BareUrl` (E) |
| §14.2 | Keep a code line within 76 columns | `WideCodeLine` (R) |
| §14.3 | Prefer a token that can break across lines | – |
| §15 | A heading does not state its own number | `ChapterSelfNumbered` (E), `.tex` units only |
| §16.1 | Write a citation as its marker, never as the bare key | `BareCitekey` (E, or R when in doubt) |
| §16.2 | Keep remarks about the corpus out of the draft | – |

### Textbook chapters: the genre file (T1 to T11), then the skill (T12 to T20)

| No. | Rule | Check |
| --- | --- | --- |
| T1 | Explain why: a digression into the reason is welcome in this genre | – |
| T2 | "Before You Start" holds only a Background of at most 150 words and the objectives | – |
| T3 | Give 3 to 5 objectives, each with a verb that an exercise can test; never "understand" or "appreciate" | – |
| T4 | Teach first the fact that all else needs; each section uses only what came earlier | – |
| T5 | Collect several examples, and keep the plainest and most instructive | – |
| T6 | Close a section that introduces a term with a Check yourself block: a short multiple-choice question with its answer straight after it | `SectionNoCheck` (R) |
| T7 | Each wrong answer in that block is one the section has just rebutted | – |
| T8 | Give a concrete case before the general rule (§4.8, held more strictly) | – |
| T9 | Put a worked instance beside each new symbol | – |
| T10 | Draw a figure only where it helps the text beside it, and do not redraw the standard one | – |
| T11 | In a worked example, number only the result | See §12.9 |
| T12 | Drop a section, example or exercise that serves no objective | – |
| T13 | Establish the need before the mechanism | – |
| T14 | Look for another source before using one a third time in a section | See §11.1 |
| T15 | Give the reason for each step of a worked example | – |
| T16 | Build an original example at the level of the course | – |
| T17 | Fade the support: a full example, one with a step left out, then a problem | – |
| T18 | Exercises serve a stated objective, not recall of the reading. Mix the difficulty, and cut any exercise that serves no objective | – |
| T19 | Give solutions or hints, and say which | – |
| T20 | Record the reader, scope and rejected examples, even with no citations | – |

### Citekeys: the rule that binds every task

| No. | Rule | Check |
| --- | --- | --- |
| C1 | Use a citekey only if it is in the author's own `.bib` export and a real parse of a real PDF put it in the ledger | `draft gate` **blocks** |
| C2 | Never invent, guess, generate or rewrite a citekey, in a draft, a test or an example | `draft gate` **blocks** an unknown key in a draft |
