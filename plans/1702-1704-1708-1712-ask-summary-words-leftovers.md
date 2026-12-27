# Ask about topics, summary length, plain words, leftovers: design

**Status:** 2026-12-27, against `main` at e043d6615. One PR, one MINOR bump.
Built 2026-12-27.

**Wireframes for #1708:** <https://claude.ai/artifact/PUFkqvUq5ukuvmPbq3S7LG>

## Owner's decisions

- One PR for all four issues.
- Second-tab sign-in: no development. The token stays in `sessionStorage`; the
  URL printed in the terminal signs in any tab or browser, and nothing else
  does.
- #1708: a page and menu entry of its own under Topics, the answer in the
  space below the fields. The Nodes filter set on Topics applies here, and the
  page says so.
- Text from the core keeps "gate" and "ledger"; only the webapp's own text
  changes.

## Order, because of PR #1715

Planned as below. Later the same day the owner said not to wait, so all of
it was built at once, and whichever PR merges second takes in the other.

1. #1708, #1702 and the parts of #1712 that share no file with #1715.
2. After #1715 merges, take in `main`: #1704, the rest of #1712, docs,
   screenshots, version bump.

## #1708: Ask about topics

| Question | Fields | Request to `GET /api/corpus/discover` |
| --- | --- | --- |
| Which papers are about a subject? | a topic or any phrase | `phrase`, `origins`, `k` |
| What topics is a paper in? | a paper | `paper`, `origins` |
| What lies around a topic? | a topic; 1 step, 2 steps, all | `phrase`, `hops`, `origins` |
| What do two topics share? | two topics | `compare` twice, `origins` |
| How are two topics connected? | two topics; shared papers or meaning | `path` twice, `family` |
| Why are two topics not linked? | two topics | `why` twice, `origins` |

- **Address:** `/corpus/discover` stays, with the question and its fields in
  the query.
- **When it asks:** a field is complete on choosing a suggestion or pressing
  Enter, never per letter. Only the first question takes a phrase that is no
  topic. An incomplete question says what is missing.
- **Latest answer only:** through `stores/loaded.ts`, which drops an answer to
  an earlier request.
- **Filter from Topics:** `topics.settings.origins`, also kept in the address
  so a reload shows the same answer. While a class is hidden, a line above the
  answer names it and offers **Show all topics**. The core refuses `path` with
  `origins`, so a step through a hidden topic is marked, as on Topics › Path.
- **Answers:** `AnswerCard.vue` splits into the path answer and the why
  answer, used by both pages. Papers open in the popup as elsewhere. **Show in
  the graph** goes to Topics › Graph with the topics pinned or selected.
- **Save as Markdown:** under the first question only, and only when the
  answer is a topic.
- **A phrase read as another topic** says which one; one that matches no topic
  lists the papers found by search, with **Show more**.

Every option keeps a place: `--groups` on Topics, `--clusters` and
`--inflation` on Disagreements, `--compare` of three on the graph, `--hops`
with `--family` on Topics, the rest here.

## #1702: summary length

Design A, the owner's choice on 2026-12-27: a slider beside **Summarise with
agent**, 100 to 600 words by 50, 200 at first, the last choice remembered in
this browser. The core owns the range and the default and refuses anything
outside it; the CLI gets `--words`. A saved summary records its limit, and one
without a limit counts as 200. The page reads the limit from the payload.

## #1704: plain words

The issue's tables, plus `_routes/jobs.py` ("changes what the ledger keeps")
and the References confirmation where #1715 moves it (`draft_said.py`).
`plain-names.test.ts` also reads the strings in `.ts` files, and a Python test
covers the confirmations.

## #1712: leftovers

Everything in the issue except second-tab sign-in. A mouse click on a tinted
word names its author, as a tap does. Touching files of #1715, so second: the
pane handles, the arrow keys shared by `ViewBar.vue` and `DraftToolbar.vue`,
the tinted word, the docs.

## Approaches considered for #1708

| Approach | Result |
| --- | --- |
| Own page, sharing the answer parts with Topics › Path | Chosen |
| A fourth view on the Topics page | Loses the agreed menu entry |
| Keep the form and hide unused fields | Answers still go to the console |

## Checks

100% line and branch coverage; initial JS within 170,000 B; e2e at 390, 1024
and 1440 px in Chrome and Firefox, by mouse, keyboard and touch; from 320 px
wide. No citekey is generated or rewritten, and no gate is added.
