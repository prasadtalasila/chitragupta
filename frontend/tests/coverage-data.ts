import type { CandidatesPayload, CoverageCard } from "@/api/generated/review/candidates";

import { ANOMALY, INTEROP, OVERVIEW } from "./corpus-data";
import { DRAFT } from "./sources-data";

export const Q1 = "staleness budget drift";
export const Q2 = "state stream detectors";
export const DIGEST = "d".repeat(64);

export function heading(fields: Partial<CoverageCard> = {}): CoverageCard {
  return {
    id: "h1",
    heading: "Twins",
    line: 1,
    queries: [{ query: Q1, method: "text" }],
    to_judge: [
      { citekey: ANOMALY, title: "Anomaly detection over state streams", best_rank: 2, queries: [{ query: Q1, rank: 2 }, { query: Q2, rank: 1 }], passage: { page: 13, index: 2, digest: DIGEST } },
      { citekey: OVERVIEW, title: "Overview", best_rank: 4, queries: [{ query: Q1, rank: 4 }], passage: null },
    ],
    rejected: [
      { citekey: INTEROP, reason: "off topic", query: Q1, by_card: false, date: null },
    ],
    ...fields,
  };
}

export function candidates(fields: Partial<CandidatesPayload> = {}): CandidatesPayload {
  return {
    notice: "Review aid, not a gate.",
    aid: "coverage",
    verb: "review candidates",
    draft: DRAFT,
    command: `python -m chitragupta.review candidates ${DRAFT}`,
    version: "9.24.0",
    report: "current",
    recorded_queries: 2,
    queries_total: 2,
    last_seconds: 29.4,
    cards: [heading(), heading({ id: "h6", heading: "Factories", line: 6, queries: [{ query: Q2, method: "outline" }], to_judge: [], rejected: [] })],
    coverage_running: false,
    notes: [],
    ...fields,
  };
}
