import type { UncitedCard, UncitedCardsPayload } from "@/api/generated/review/uncited-cards";

import { DRAFT, OPENED } from "./sources-data";

export const TEXT = [
  "# Digital Twins in Operation: a Short Survey of the Sample Corpus",
  "",
  "## 1. Introduction",
  "",
  "The phrase *digital twin* is applied to systems with very different",
  "levels of ambition, and the corpus surveyed here begins by fixing that",
  "vocabulary. A digital model exchanges data with its physical",
  "counterpart only through manual steps; a digital shadow adds an",
  "automatic flow in one direction; a digital twin closes the loop, with",
  "data flowing automatically both ways [@sample_dt_overview_2024]. The",
  "distinction is one of data flow rather than model sophistication, and",
  "holding it strictly keeps expectations honest: in one synthetic survey",
  "of forty deployments, twenty-eight systems described as twins were, by",
  "this definition, shadows [@sample_dt_overview_2024].",
  "",
  "This survey groups the sample corpus into three themes -- keeping the",
  "twin true to its asset, using its state stream, and integrating it with",
  "everything else -- and closes with the gaps the corpus leaves open.",
  "",
  "## 2. Keeping the twin true",
  "",
  "A twin is only as trustworthy as its last synchronisation. Comparing",
  "periodic pull, threshold push and event-driven flows across nine",
  "simulated production cells, event-driven synchronisation reduced",
  "transmitted volume by 71 percent against one-second polling while",
  "holding worst-case staleness under two seconds [@sample_dt_sync_2023].",
  "Threshold push matched that volume but produced the study's two worst",
  "staleness excursions, both during slow thermal drift that never crossed",
  "its configured delta [@sample_dt_sync_2023].",
  "",
  "Trust is behavioural as much as technical. Marking staleness explicitly",
  "-- a twin that knows it is stale must say so on every read -- roughly",
  "halved operator mistrust incidents in the same trials",
].join("\n");

export const CARDS: UncitedCard[] = [
  {
    id: "491fe09dcc87",
    line: 16,
    section: "1. Introduction",
    sentence: "This survey groups the sample corpus into three themes -- keeping the twin true to its asset, using its state stream, and integrating it with everything else -- and closes with the gaps the corpus leaves open.",
    span: {"from_line": 16, "from_col": 0, "to_line": 18, "to_col": 67},
    block_cites: false,
    state: "bare",
    search: "python -m chitragupta.draft retrieve search 'This survey groups the sample corpus into three themes -- keeping the twin true to its asset, using its state stream, and integrating it with everything else -- and closes with the gaps the corpus leaves open.' --unit passage",
    accept: "python -m chitragupta.review agenda content/drafts/dt-overview/survey.md --accept 491fe09dcc87",
  },
  {
    id: "91bd35436e62",
    line: 5,
    section: "1. Introduction",
    sentence: "The phrase *digital twin* is applied to systems with very different levels of ambition, and the corpus surveyed here begins by fixing that vocabulary.",
    span: {"from_line": 5, "from_col": 0, "to_line": 7, "to_col": 11},
    block_cites: true,
    state: "in-block",
    search: "python -m chitragupta.draft retrieve search 'The phrase *digital twin* is applied to systems with very different levels of ambition, and the corpus surveyed here begins by fixing that vocabulary.' --unit passage",
    accept: "python -m chitragupta.review agenda content/drafts/dt-overview/survey.md --accept 91bd35436e62",
  },
  {
    id: "89452ab2d5ad",
    line: 22,
    section: "2. Keeping the twin true",
    sentence: "A twin is only as trustworthy as its last synchronisation.",
    span: {"from_line": 22, "from_col": 0, "to_line": 22, "to_col": 58},
    block_cites: true,
    state: "in-block",
    search: "python -m chitragupta.draft retrieve search 'A twin is only as trustworthy as its last synchronisation.' --unit passage",
    accept: "python -m chitragupta.review agenda content/drafts/dt-overview/survey.md --accept 89452ab2d5ad",
  },
  {
    id: "7823f44ba5ae",
    line: 31,
    section: "2. Keeping the twin true",
    sentence: "Trust is behavioural as much as technical.",
    span: {"from_line": 31, "from_col": 0, "to_line": 31, "to_col": 42},
    block_cites: true,
    state: "in-block",
    search: "python -m chitragupta.draft retrieve search 'Trust is behavioural as much as technical.' --unit passage",
    accept: "python -m chitragupta.review agenda content/drafts/dt-overview/survey.md --accept 7823f44ba5ae",
  },
];

export const [BARE, OPENING, SYNCED, TRUST] = CARDS.map((card) => card.id) as [string, string, string, string];

export function uncited(fields: Partial<UncitedCardsPayload> = {}): UncitedCardsPayload {
  return {
    notice: "n",
    aid: "uncited",
    verb: "review uncited-cards",
    draft: DRAFT,
    command: "c",
    version: "1",
    genre: "survey",
    genre_source: "scope.md",
    standing: "exceptional",
    note: null,
    report: "current",
    fingerprint: OPENED,
    latex: false,
    cards: CARDS,
    refile_running: false,
    notes: [],
    ...fields,
  };
}

export const by = (id: string, fields: Partial<UncitedCard>): UncitedCard[] => CARDS.map((one) => (one.id === id ? { ...one, ...fields } : one));
