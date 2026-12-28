import type { StyleRowPayload } from "@/api/generated/draft/dossier/style";

import features from "./features.json";

interface Feature {
  name: string;
  unit: string;
  // The core gives a share, from 0 to 1.
  percent?: boolean;
}

const FEATURES: Readonly<Record<string, Feature>> = features;
// The core gives a feature no range from fewer papers, and "-" in its place.
export const NEEDED = 3;
const NONE = "-";

function featureOf(id: string): Feature {
  return Object.hasOwn(FEATURES, id) ? FEATURES[id]! : { name: id, unit: "" };
}

// Also for a conflict, which names a feature or a pattern in the agent's words.
export function nameOf(id: string): string {
  return featureOf(id).name;
}

export function short(rows: readonly StyleRowPayload[]): boolean {
  return rows.some((row) => row.papers < NEEDED);
}

export function rangeOf(row: StyleRowPayload, papers: number): string {
  if (row.low === NONE || row.high === NONE) {
    return row.papers < NEEDED ? `Too few papers: ${row.papers} of ${papers} gave a value` : `The papers differ: ${row.values}`;
  }
  const { unit, percent } = featureOf(row.feature);
  // A bound edited by hand may be no number.
  const [low, high] = [row.low, row.high].map((bound) => (percent && Number.isFinite(Number(bound)) ? `${Math.round(Number(bound) * 100)}%` : bound));
  return `${low === high ? low : `${low} to ${high}`} ${unit}`.trim();
}
