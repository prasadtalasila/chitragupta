import { matchLine } from "@/corpus/labels";
import type { Pane } from "@/shell/panes";

// The papers the search found, then the marks in each pane that shows its result.
export type Counts = Readonly<{ papers: number | null } & Record<Pane, number | null>>;

const PLACES: Readonly<Record<Pane, string>> = { paper: "in the paper", agent: "in the conversation" };

export function marksLine(count: number): string {
  return count === 1 ? "1 match" : `${count} matches`;
}

export function stepLine(pane: Pane, index: number | null, total: number): string {
  return index === null ? `No match ${PLACES[pane]}` : `Match ${index + 1} of ${total} ${PLACES[pane]}`;
}

export function summaryLine(counts: Counts): string {
  const parts = [`${matchLine(counts.papers ?? 0)}.`];
  if (counts.paper !== null) parts.push(`${marksLine(counts.paper)} ${PLACES.paper}.`);
  if (counts.agent !== null) parts.push(`${marksLine(counts.agent)} ${PLACES.agent}.`);
  return parts.join(" ");
}
