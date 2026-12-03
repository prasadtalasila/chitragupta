import { matchLine } from "@/corpus/labels";
import type { Pane } from "@/shell/panes";

export type Counts = Readonly<Record<Pane, number | null>>;

const PLACES: Readonly<Record<Pane, string>> = { corpus: "in the list", paper: "in the paper", agent: "in the conversation" };

export function marksLine(count: number): string {
  return count === 1 ? "1 match" : `${count} matches`;
}

export function countLine(pane: Pane, count: number): string {
  return pane === "corpus" ? matchLine(count) : marksLine(count);
}

export function stepLine(pane: Pane, index: number | null, total: number): string {
  return index === null ? `No match ${PLACES[pane]}` : `Match ${index + 1} of ${total} ${PLACES[pane]}`;
}

export function summaryLine(counts: Counts): string {
  const parts = [`${matchLine(counts.corpus ?? 0)}.`];
  if (counts.paper !== null) parts.push(`${marksLine(counts.paper)} ${PLACES.paper}.`);
  if (counts.agent !== null) parts.push(`${marksLine(counts.agent)} ${PLACES.agent}.`);
  return parts.join(" ");
}
